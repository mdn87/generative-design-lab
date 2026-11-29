#!/usr/bin/env python3
"""Validate Generative Design Lab records and cross-record policy.

The repository remains usable with the Python standard library. If the
``jsonschema`` package is installed, full JSON Schema validation also runs.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:  # pragma: no cover - the fallback is intentional
    Draft202012Validator = None
    FormatChecker = None

ROOT = Path(__file__).resolve().parents[1]

ID_PATTERNS = {
    "experiment": re.compile(r"^EXP-\d{4}$"),
    "run": re.compile(r"^RUN-\d{4}-\d{3}$"),
    "evaluation": re.compile(r"^EVAL-\d{4}-\d{3}$"),
    "technique": re.compile(r"^TECH-\d{4}$"),
    "capability": re.compile(r"^CAP-\d{4}$"),
    "benchmark": re.compile(r"^BM-\d{4}$"),
    "rubric": re.compile(r"^RUBRIC-[A-Z0-9-]+$"),
    "external_resource": re.compile(r"^RES-\d{4}$"),
    "style_direction": re.compile(r"^SD-\d{4}$"),
}

SCHEMA_FOR_RECORD = {
    "lab_manifest": "lab-manifest.schema.json",
    "experiment": "experiment.schema.json",
    "run": "run.schema.json",
    "evaluation": "evaluation.schema.json",
    "technique": "technique.schema.json",
    "capability": "capability.schema.json",
    "benchmark": "benchmark.schema.json",
    "rubric": "rubric.schema.json",
    "evidence_packet": "evidence-packet.schema.json",
    "observation": "observation.schema.json",
    "advisory_evaluation_request": "advisory-evaluation-request.schema.json",
    "external_resource": "external-resource.schema.json",
    "style_direction": "style-direction.schema.json",
}

CORE_GLOBS = {
    "experiment": ["experiments/*/experiment.json"],
    "run": ["experiments/*/runs/*/run.json", "experiments/*/runs/*.json"],
    "evaluation": ["experiments/*/evaluations/*.json"],
    "technique": ["techniques/*/technique.json"],
    "capability": ["capabilities/*/capability.json"],
    "benchmark": ["benchmarks/*/benchmark.json"],
    "rubric": ["rubrics/*.json"],
    "external_resource": ["resources/*/*/resource.json"],
    "style_direction": ["style-directions/*/style-direction.json"],
}

POSITIVE_VERDICTS = {"useful", "conditionally_useful"}


@dataclass(frozen=True)
class Finding:
    severity: str
    path: str
    message: str

    def render(self) -> str:
        return f"[{self.severity.upper()}] {self.path}: {self.message}"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def iter_paths(root: Path, patterns: Iterable[str]) -> Iterable[Path]:
    seen: set[Path] = set()
    for pattern in patterns:
        for path in root.glob(pattern):
            if path.is_file() and path not in seen:
                seen.add(path)
                yield path


def collect_records(root: Path) -> tuple[dict[str, list[tuple[Path, dict[str, Any]]]], list[Finding]]:
    records: dict[str, list[tuple[Path, dict[str, Any]]]] = {key: [] for key in CORE_GLOBS}
    findings: list[Finding] = []

    for record_type, patterns in CORE_GLOBS.items():
        for path in iter_paths(root, patterns):
            try:
                data = load_json(path)
            except (OSError, json.JSONDecodeError) as exc:
                findings.append(Finding("error", relative(path, root), f"Cannot parse JSON: {exc}"))
                continue
            if not isinstance(data, dict):
                findings.append(Finding("error", relative(path, root), "Core record must be a JSON object."))
                continue
            if data.get("record_type") != record_type:
                findings.append(
                    Finding(
                        "error",
                        relative(path, root),
                        f"Expected record_type {record_type!r}, found {data.get('record_type')!r}.",
                    )
                )
            records[record_type].append((path, data))
    return records, findings


def validate_all_json_syntax(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for path in root.rglob("*.json"):
        if ".git" in path.parts:
            continue
        try:
            load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(Finding("error", relative(path, root), f"Cannot parse JSON: {exc}"))
    return findings


def validate_schema_documents(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    if Draft202012Validator is None:
        findings.append(
            Finding(
                "warning",
                "schemas/",
                "jsonschema is not installed. Structural and cross-record checks still ran, but full schema validation was skipped.",
            )
        )
        return findings

    for path in sorted((root / "schemas").glob("*.schema.json")):
        try:
            Draft202012Validator.check_schema(load_json(path))
        except Exception as exc:  # jsonschema raises several validation subclasses
            findings.append(Finding("error", relative(path, root), f"Invalid JSON Schema: {exc}"))
    return findings


def validate_record_against_schema(
    root: Path,
    path: Path,
    data: dict[str, Any],
) -> list[Finding]:
    if Draft202012Validator is None:
        return []
    record_type = data.get("record_type")
    schema_name = SCHEMA_FOR_RECORD.get(record_type)
    if not schema_name:
        return []
    schema_path = root / "schemas" / schema_name
    if not schema_path.exists():
        return [Finding("error", relative(path, root), f"Missing schema {schema_name}.")]

    schema = load_json(schema_path)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    findings: list[Finding] = []
    for error in sorted(validator.iter_errors(data), key=lambda item: list(item.absolute_path)):
        location = ".".join(str(part) for part in error.absolute_path)
        prefix = f"{location}: " if location else ""
        findings.append(Finding("error", relative(path, root), f"{prefix}{error.message}"))
    return findings


def validate_integration_examples(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for path in sorted((root / "integrations").rglob("*.json")):
        try:
            data = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and data.get("record_type") in SCHEMA_FOR_RECORD:
            findings.extend(validate_record_against_schema(root, path, data))
    return findings


def build_id_index(
    records: dict[str, list[tuple[Path, dict[str, Any]]]],
    root: Path,
) -> tuple[dict[str, dict[str, tuple[Path, dict[str, Any]]]], list[Finding]]:
    index: dict[str, dict[str, tuple[Path, dict[str, Any]]]] = {key: {} for key in records}
    findings: list[Finding] = []

    for record_type, entries in records.items():
        pattern = ID_PATTERNS.get(record_type)
        for path, data in entries:
            record_id = data.get("id")
            if not isinstance(record_id, str):
                findings.append(Finding("error", relative(path, root), "Record id is missing or not a string."))
                continue
            if pattern and not pattern.fullmatch(record_id):
                findings.append(Finding("error", relative(path, root), f"Invalid {record_type} id {record_id!r}."))
            if record_id in index[record_type]:
                prior_path = relative(index[record_type][record_id][0], root)
                findings.append(Finding("error", relative(path, root), f"Duplicate id {record_id}; first seen in {prior_path}."))
            else:
                index[record_type][record_id] = (path, data)
    return index, findings


def check_asset_refs(root: Path, owner_path: Path, refs: Iterable[dict[str, Any]]) -> list[Finding]:
    findings: list[Finding] = []
    for position, asset in enumerate(refs):
        status = asset.get("status")
        asset_path = asset.get("path")
        if status == "available":
            if not asset_path:
                findings.append(Finding("error", relative(owner_path, root), f"Available asset {position} has no path."))
                continue
            candidate = root / asset_path
            if not candidate.exists():
                findings.append(Finding("error", relative(owner_path, root), f"Available asset does not exist: {asset_path}"))
        if status == "external" and not asset.get("external_location"):
            findings.append(Finding("error", relative(owner_path, root), f"External asset {position} has no external_location."))
        if status in {"available", "external"} and not asset.get("sha256"):
            findings.append(Finding("warning", relative(owner_path, root), f"Evidence asset {position} has no SHA-256 hash."))
    return findings


def validate_evaluation_policy(data: dict[str, Any], path: str = "<evaluation>") -> list[Finding]:
    findings: list[Finding] = []
    evaluator_type = data.get("evaluator", {}).get("type")
    if evaluator_type and evaluator_type != "human" and data.get("advisory_only") is not True:
        findings.append(Finding("error", path, "Nonhuman evaluations must set advisory_only to true."))
    if evaluator_type == "aire_observer" and data.get("rubric_id") != "RUBRIC-PROCESS-OBSERVATION":
        findings.append(
            Finding(
                "error",
                path,
                "Aire observer evaluations must use RUBRIC-PROCESS-OBSERVATION and remain process evidence.",
            )
        )
    if "final_verdict" in data:
        findings.append(Finding("error", path, "Evaluation records may not contain final_verdict."))
    overall = data.get("overall")
    if isinstance(overall, dict) and "final_verdict" in overall:
        findings.append(Finding("error", path, "Evaluation overall may not contain final_verdict."))
    return findings


def experiment_number(record_id: str) -> str:
    return record_id.split("-")[1]


# Publication check. The repository is public, so new records must not carry
# account, machine or credential detail. docs/publication-redactions.md explains
# each rule. A finding names the rule and a line number and never repeats the
# matched text, because this output is printed in public CI logs.

PUBLICATION_DOC = "docs/publication-redactions.md"
PUBLICATION_DENYLIST = Path(".vol") / "publication-denylist.txt"
PUBLICATION_SKIP_DIRS = {
    ".git",
    ".vol",
    ".venv",
    ".claude",
    ".Codex",
    ".autowork",
    ".lugos-audit",
    ".lugos-wip",
    ".pytest_cache",
    "__pycache__",
    "_seeds",
    "node_modules",
}
PLACEHOLDER_USER_NAMES = {"user", "public", "default", "runner", "runneradmin", "ubuntu", "vscode", "node", "app"}

_BACKSLASH = re.escape(chr(92))
_SEP = rf"(?:(?:{_BACKSLASH})+|/)"
_QUOTE = rf'(?:{_BACKSLASH})?"'
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"

_USER_PATH = re.compile(
    rf"[A-Za-z]:{_SEP}Users{_SEP}([A-Za-z0-9._-]+)"
    r"|(?<![A-Za-z0-9:.])/(?:Users|home)/([A-Za-z0-9._-]+)"
    r"|[A-Za-z]--Users-([A-Za-z0-9]+)-"
)
_SESSION_ID = re.compile(
    rf"{_QUOTE}(?:session_id|parent_id|thread_id|native_session_id){_QUOTE}\s*:\s*{_QUOTE}{_UUID}"
)
_PRIVATE_ADDRESS = re.compile(
    r"(?<![0-9.])(?:10\.[0-9]{1,3}|192\.168|172\.(?:1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}(?![0-9.])"
)
# Anchored on "@": an unbounded local part in front would rescan long unbroken
# strings (hashes, encoded payloads) from every position.
_PERSONAL_MAIL = re.compile(
    r"(?<=[A-Za-z0-9._%+-])@(?:gmail|googlemail|outlook|hotmail|live|yahoo|icloud|proton|protonmail)"
    r"\.[A-Za-z]{2,3}(?:\.[A-Za-z]{2})?\b",
    re.IGNORECASE,
)
_USAGE_STATE = re.compile(rf"{_QUOTE}type{_QUOTE}\s*:\s*{_QUOTE}rate_limit_event")
_SECRET = re.compile(
    r"(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{32,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|hf_[A-Za-z0-9]{30,}|rpa_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16})"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def _real_user_name(match: re.Match[str], line: str) -> bool:
    name = next(group for group in match.groups() if group)
    return name.lower() not in PLACEHOLDER_USER_NAMES


def _not_redacted(match: re.Match[str], line: str) -> bool:
    return "redacted" not in line


PUBLICATION_RULES = (
    ("user name in a path", _USER_PATH, _real_user_name, "Replace the name with 'user'."),
    ("session identifier", _SESSION_ID, None, "Replace it with 'sha256:' followed by its SHA-256."),
    ("private network address", _PRIVATE_ADDRESS, None, "Replace the host with a placeholder."),
    ("personal mail address", _PERSONAL_MAIL, None, "Remove it or use a no-reply address."),
    ("account usage state", _USAGE_STATE, _not_redacted, "Replace the line with a redacted event."),
    ("secret-shaped value", _SECRET, None, "Remove it and rotate the credential."),
)


def publication_files(root: Path) -> list[Path]:
    """Files that are or could be committed: tracked plus untracked-but-not-ignored."""
    if (root / ".git").exists():
        try:
            listed = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True,
                check=True,
            ).stdout.decode("utf-8", errors="replace")
            return [root / name for name in listed.split("\0") if name and (root / name).is_file()]
        except (OSError, subprocess.CalledProcessError):
            pass
    return [
        path
        for path in sorted(root.rglob("*"))
        if path.is_file() and not PUBLICATION_SKIP_DIRS.intersection(path.relative_to(root).parts[:-1])
    ]


def validate_publication_hygiene(root: Path = ROOT) -> list[Finding]:
    root = root.resolve()
    findings: list[Finding] = []
    denylist: list[str] = []
    denylist_path = root / PUBLICATION_DENYLIST
    if denylist_path.is_file():
        for raw in denylist_path.read_text(encoding="utf-8", errors="replace").splitlines():
            entry = raw.strip().lower()
            if entry and not entry.startswith("#"):
                denylist.append(entry)

    for path in publication_files(root):
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in data[:8000]:
            continue
        text = data.decode("utf-8", errors="replace")

        def report(rule: str, positions: list[int], advice: str) -> None:
            first_line = text.count("\n", 0, positions[0]) + 1
            findings.append(
                Finding(
                    "error",
                    relative(path, root),
                    f"Publication check: {rule} ({len(positions)} match(es), first on line {first_line}). "
                    f"{advice} See {PUBLICATION_DOC}.",
                )
            )

        for rule, pattern, accept, advice in PUBLICATION_RULES:
            positions: list[int] = []
            for match in pattern.finditer(text):
                if accept is not None:
                    line_start = text.rfind("\n", 0, match.start()) + 1
                    line_end = text.find("\n", match.end())
                    line = text[line_start : len(text) if line_end == -1 else line_end]
                    if not accept(match, line):
                        continue
                positions.append(match.start())
            if positions:
                report(rule, positions, advice)

        if denylist:
            lowered = text.lower()
            for number, entry in enumerate(denylist, start=1):
                positions = [found.start() for found in re.finditer(re.escape(entry), lowered)]
                if positions:
                    report(f"local deny-list entry {number}", positions, "Replace it with a placeholder.")

    return findings


def validate_repository(root: Path = ROOT) -> list[Finding]:
    root = root.resolve()
    findings: list[Finding] = []

    findings.extend(validate_all_json_syntax(root))
    findings.extend(validate_schema_documents(root))

    lab_path = root / "lab.json"
    if not lab_path.exists():
        findings.append(Finding("error", "lab.json", "Missing lab manifest."))
    else:
        try:
            lab = load_json(lab_path)
            findings.extend(validate_record_against_schema(root, lab_path, lab))
            if lab.get("human_final_authority") is not True:
                findings.append(Finding("error", "lab.json", "human_final_authority must remain true."))
        except (OSError, json.JSONDecodeError):
            pass

    records, collect_findings = collect_records(root)
    findings.extend(collect_findings)
    index, index_findings = build_id_index(records, root)
    findings.extend(index_findings)

    for entries in records.values():
        for path, data in entries:
            findings.extend(validate_record_against_schema(root, path, data))

    findings.extend(validate_integration_examples(root))

    experiment_ids = set(index["experiment"])
    run_ids = set(index["run"])
    evaluation_ids = set(index["evaluation"])
    technique_ids = set(index["technique"])
    capability_ids = set(index["capability"])
    benchmark_ids = set(index["benchmark"])
    rubric_ids = set(index["rubric"])
    resource_ids = set(index["external_resource"])
    style_direction_ids = set(index["style_direction"])

    # Experiments
    for exp_id, (path, data) in index["experiment"].items():
        rel = relative(path, root)
        folder_name = path.parent.name
        if not folder_name.startswith(f"{exp_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {exp_id}-."))
        conclusion = root / data.get("conclusion_file", "")
        if not conclusion.is_file():
            findings.append(Finding("error", rel, f"Conclusion file does not exist: {data.get('conclusion_file')}"))
        if data.get("status") == "concluded" and data.get("human_verdict") is None:
            findings.append(Finding("error", rel, "Concluded experiment requires a human_verdict."))
        if data.get("status") != "concluded" and data.get("human_verdict") is not None:
            findings.append(Finding("warning", rel, "Experiment has a human_verdict but is not concluded."))
        for capability_id in data.get("linked_capability_ids", []):
            if capability_id not in capability_ids:
                findings.append(Finding("error", rel, f"Unknown linked capability {capability_id}."))
        for style_direction_id in data.get("style_direction_ids", []):
            if style_direction_id not in style_direction_ids:
                findings.append(Finding("error", rel, f"Unknown style direction {style_direction_id}."))
        benchmark_id = data.get("benchmark_id")
        if benchmark_id is not None and benchmark_id not in benchmark_ids:
            findings.append(Finding("error", rel, f"Unknown benchmark {benchmark_id}."))
        for technique_id in data.get("technique_candidates", []):
            if technique_id not in technique_ids:
                findings.append(Finding("error", rel, f"Unknown technique candidate {technique_id}."))
        findings.extend(check_asset_refs(root, path, data.get("source_assets", [])))
        baseline = data.get("baseline", {})
        findings.extend(check_asset_refs(root, path, baseline.get("artifact_refs", [])))
        criterion_ids = [item.get("id") for item in data.get("success_criteria", [])]
        if len(criterion_ids) != len(set(criterion_ids)):
            findings.append(Finding("error", rel, "Success criterion ids must be unique within an experiment."))
        sequences = [item.get("sequence") for item in data.get("planned_runs", [])]
        if sequences and sequences != sorted(set(sequences)):
            findings.append(Finding("error", rel, "Planned run sequence numbers must be unique and ascending."))

    # Runs
    seen_iterations: dict[str, set[int]] = {}
    for run_id, (path, data) in index["run"].items():
        rel = relative(path, root)
        exp_id = data.get("experiment_id")
        if exp_id not in experiment_ids:
            findings.append(Finding("error", rel, f"Unknown experiment {exp_id}."))
        elif experiment_number(run_id) != experiment_number(exp_id):
            findings.append(Finding("error", rel, f"Run id {run_id} does not match experiment {exp_id}."))
        iteration = data.get("iteration")
        if isinstance(iteration, int):
            used = seen_iterations.setdefault(exp_id, set())
            if iteration in used:
                findings.append(Finding("error", rel, f"Duplicate iteration {iteration} for {exp_id}."))
            used.add(iteration)
            if iteration > 1 and data.get("changed_variable", {}).get("name") == "initial_conditions":
                findings.append(Finding("error", rel, "Iterations after the first must identify the changed variable."))
        if data.get("status") == "completed" and not data.get("output_assets"):
            findings.append(Finding("error", rel, "Completed run requires at least one output asset."))
        if data.get("source_system") == "fusionai" and data.get("source_record") is None:
            findings.append(Finding("warning", rel, "FusionAI run should preserve an immutable source_record."))
        findings.extend(check_asset_refs(root, path, data.get("input_assets", [])))
        findings.extend(check_asset_refs(root, path, data.get("output_assets", [])))

    # Evaluations
    for eval_id, (path, data) in index["evaluation"].items():
        rel = relative(path, root)
        exp_id = data.get("experiment_id")
        run_id = data.get("run_id")
        if exp_id not in experiment_ids:
            findings.append(Finding("error", rel, f"Unknown experiment {exp_id}."))
        if run_id not in run_ids:
            findings.append(Finding("error", rel, f"Unknown run {run_id}."))
        elif index["run"][run_id][1].get("experiment_id") != exp_id:
            findings.append(Finding("error", rel, f"Run {run_id} belongs to another experiment."))
        if experiment_number(eval_id) != experiment_number(exp_id):
            findings.append(Finding("error", rel, f"Evaluation id {eval_id} does not match experiment {exp_id}."))
        if data.get("rubric_id") not in rubric_ids:
            findings.append(Finding("error", rel, f"Unknown rubric {data.get('rubric_id')}."))
        findings.extend(validate_evaluation_policy(data, rel))

    # Techniques
    for tech_id, (path, data) in index["technique"].items():
        rel = relative(path, root)
        if not path.parent.name.startswith(f"{tech_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {tech_id}-."))
        evidence = data.get("evidence", {})
        evidence_exp_ids = evidence.get("experiment_ids", [])
        evidence_run_ids = evidence.get("run_ids", [])
        evidence_eval_ids = evidence.get("evaluation_ids", [])
        for exp_id in evidence_exp_ids:
            if exp_id not in experiment_ids:
                findings.append(Finding("error", rel, f"Unknown evidence experiment {exp_id}."))
        for run_id in evidence_run_ids:
            if run_id not in run_ids:
                findings.append(Finding("error", rel, f"Unknown evidence run {run_id}."))
        for eval_id in evidence_eval_ids:
            if eval_id not in evaluation_ids:
                findings.append(Finding("error", rel, f"Unknown evidence evaluation {eval_id}."))
        status = data.get("status")
        positive_concluded = []
        for exp_id in evidence_exp_ids:
            exp = index["experiment"].get(exp_id, (None, {}))[1]
            verdict = (exp.get("human_verdict") or {}).get("verdict")
            if exp.get("status") == "concluded" and verdict in POSITIVE_VERDICTS:
                positive_concluded.append(exp_id)
        if status in {"provisional", "reproducible", "production_useful"} and not positive_concluded:
            findings.append(Finding("error", rel, f"Technique status {status} requires a positive concluded experiment."))
        if status == "reproducible" and len(evidence_exp_ids) < 2 and len(evidence_run_ids) < 2:
            findings.append(Finding("error", rel, "Reproducible technique requires evidence from at least two experiments or two distinct runs."))
        if status == "production_useful":
            if data.get("human_approved") is not True:
                findings.append(Finding("error", rel, "Production-useful technique requires human_approved true."))
            if not data.get("last_verified"):
                findings.append(Finding("error", rel, "Production-useful technique requires last_verified."))
            measured_baseline = any(
                index["experiment"][exp_id][1].get("baseline", {}).get("measured") is True
                for exp_id in evidence_exp_ids
                if exp_id in experiment_ids
            )
            if not measured_baseline:
                findings.append(Finding("error", rel, "Production-useful technique requires evidence with a measured baseline."))
        if status != "candidate" and not data.get("model_agnostic_principle"):
            findings.append(Finding("error", rel, "Promoted technique requires a model_agnostic_principle."))
        notes_file = root / data.get("notes_file", "")
        if not notes_file.is_file():
            findings.append(Finding("error", rel, f"Technique notes file does not exist: {data.get('notes_file')}"))

    # Capabilities
    for cap_id, (path, data) in index["capability"].items():
        rel = relative(path, root)
        if not path.parent.name.startswith(f"{cap_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {cap_id}-."))
        for prereq in data.get("prerequisite_ids", []):
            if prereq not in capability_ids:
                findings.append(Finding("error", rel, f"Unknown prerequisite {prereq}."))
            if prereq == cap_id:
                findings.append(Finding("error", rel, "Capability cannot depend on itself."))
        evidence = data.get("evidence", {})
        exp_refs = evidence.get("experiment_ids", [])
        benchmark_refs = evidence.get("benchmark_ids", [])
        for exp_id in exp_refs:
            if exp_id not in experiment_ids:
                findings.append(Finding("error", rel, f"Unknown evidence experiment {exp_id}."))
        for benchmark_id in benchmark_refs:
            if benchmark_id not in benchmark_ids:
                findings.append(Finding("error", rel, f"Unknown evidence benchmark {benchmark_id}."))
        concluded_refs = [
            exp_id for exp_id in exp_refs
            if exp_id in experiment_ids and index["experiment"][exp_id][1].get("status") == "concluded"
        ]
        evidence_notes = evidence.get("notes", "").lower()
        if concluded_refs and "planned evidence until the experiment is concluded" in evidence_notes:
            findings.append(
                Finding(
                    "error",
                    rel,
                    f"Capability evidence notes still describe concluded experiment(s) as planned: {', '.join(concluded_refs)}.",
                )
            )
        status = data.get("status")
        if status in {"demonstrated", "retained"}:
            concluded = [
                exp_id for exp_id in exp_refs
                if exp_id in experiment_ids and index["experiment"][exp_id][1].get("status") == "concluded"
            ]
            if not concluded:
                findings.append(Finding("error", rel, f"Capability status {status} requires a concluded experiment."))
        if status == "retained" and not data.get("last_practiced"):
            findings.append(Finding("error", rel, "Retained capability requires last_practiced."))

    # Benchmarks
    for benchmark_id, (path, data) in index["benchmark"].items():
        rel = relative(path, root)
        if not path.parent.name.startswith(f"{benchmark_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {benchmark_id}-."))
        for capability_id in data.get("capability_ids", []):
            if capability_id not in capability_ids:
                findings.append(Finding("error", rel, f"Unknown capability {capability_id}."))
        for rubric_id in data.get("rubric_ids", []):
            if rubric_id not in rubric_ids:
                findings.append(Finding("error", rel, f"Unknown rubric {rubric_id}."))
        ref_exp = data.get("baseline", {}).get("reference_experiment_id")
        if ref_exp is not None and ref_exp not in experiment_ids:
            findings.append(Finding("error", rel, f"Unknown baseline experiment {ref_exp}."))
        fixed_inputs = data.get("fixed_inputs", [])
        findings.extend(check_asset_refs(root, path, fixed_inputs))
        if data.get("status") == "active":
            incomplete = [asset for asset in fixed_inputs if asset.get("status") != "available" or not asset.get("sha256")]
            if incomplete:
                findings.append(Finding("error", rel, "Active benchmark requires available, hashed fixed inputs."))

    # External resources
    for resource_id, (path, data) in index["external_resource"].items():
        rel = relative(path, root)
        if not path.parent.name.startswith(f"{resource_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {resource_id}-."))
        if not data.get("links"):
            findings.append(Finding("error", rel, "External resource requires at least one source link."))
        verification = data.get("verification", {})
        if data.get("status") in {"planned-test", "testing", "tested", "adopted"}:
            if verification.get("status") == "unverified":
                findings.append(Finding("error", rel, f"Resource status {data.get('status')} requires source verification."))
            if not verification.get("last_checked"):
                findings.append(Finding("error", rel, f"Resource status {data.get('status')} requires last_checked."))
        if data.get("status") == "adopted" and data.get("licensing", {}).get("requires_review") is True:
            findings.append(Finding("error", rel, "Adopted resource cannot retain an unresolved license review flag."))
        for fit in data.get("experiment_fit", []):
            exp_id = fit.get("experiment_id")
            if exp_id not in experiment_ids:
                findings.append(Finding("error", rel, f"Unknown experiment fit {exp_id}."))

    # Style directions
    for direction_id, (path, data) in index["style_direction"].items():
        rel = relative(path, root)
        if not path.parent.name.startswith(f"{direction_id}-"):
            findings.append(Finding("error", rel, f"Folder must begin with {direction_id}-."))
        design_file = path.parent / "DESIGN.md"
        if not design_file.is_file():
            findings.append(Finding("error", rel, "Style direction requires DESIGN.md."))
        for resource_id in data.get("source_resource_ids", []):
            if resource_id not in resource_ids:
                findings.append(Finding("error", rel, f"Unknown source resource {resource_id}."))
        for exp_id in data.get("linked_experiment_ids", []):
            if exp_id not in experiment_ids:
                findings.append(Finding("error", rel, f"Unknown linked experiment {exp_id}."))
            elif direction_id not in index["experiment"][exp_id][1].get("style_direction_ids", []):
                findings.append(Finding("warning", rel, f"{exp_id} does not link back to {direction_id}."))
        capture = data.get("reference_capture", {})
        if capture.get("status") == "complete":
            for required_file in capture.get("required_files", []):
                candidate = path.parent / required_file
                if not candidate.is_file():
                    findings.append(Finding("error", rel, f"Complete reference capture is missing {required_file}."))

    # Community research references
    reddit_path = root / "research" / "community" / "reddit" / "threads.json"
    if reddit_path.exists():
        try:
            reddit = load_json(reddit_path)
            if reddit.get("authority") != "community-signal-only":
                findings.append(Finding("error", relative(reddit_path, root), "Reddit research must remain community-signal-only."))
            thread_ids: set[str] = set()
            for thread in reddit.get("threads", []):
                thread_id = thread.get("id")
                if not isinstance(thread_id, str) or not re.fullmatch(r"RDT-\d{4}", thread_id):
                    findings.append(Finding("error", relative(reddit_path, root), f"Invalid Reddit thread id {thread_id!r}."))
                elif thread_id in thread_ids:
                    findings.append(Finding("error", relative(reddit_path, root), f"Duplicate Reddit thread id {thread_id}."))
                else:
                    thread_ids.add(thread_id)
                for resource_id in thread.get("related_resource_ids", []):
                    if resource_id not in resource_ids:
                        findings.append(Finding("error", relative(reddit_path, root), f"Unknown related resource {resource_id}."))
        except (OSError, json.JSONDecodeError):
            pass

    # Curriculum
    curriculum_path = root / "curriculum" / "curriculum.json"
    if not curriculum_path.exists():
        findings.append(Finding("error", relative(curriculum_path, root), "Missing curriculum."))
    else:
        try:
            curriculum = load_json(curriculum_path)
            items = curriculum.get("items", [])
            sequences = [item.get("sequence") for item in items]
            if sequences != list(range(1, len(items) + 1)):
                findings.append(Finding("error", relative(curriculum_path, root), "Curriculum sequence must be contiguous from 1."))
            for item in items:
                for capability_id in item.get("capability_ids", []):
                    if capability_id not in capability_ids:
                        findings.append(Finding("error", relative(curriculum_path, root), f"Unknown capability {capability_id}."))
                exp_id = item.get("experiment_id")
                if exp_id is not None and exp_id not in experiment_ids:
                    findings.append(Finding("error", relative(curriculum_path, root), f"Unknown experiment {exp_id}."))
                elif exp_id is not None:
                    experiment_status = index["experiment"][exp_id][1].get("status")
                    curriculum_status = item.get("status")
                    if experiment_status == "concluded" and curriculum_status != "concluded":
                        findings.append(
                            Finding(
                                "error",
                                relative(curriculum_path, root),
                                f"Curriculum item {item.get('sequence')} links concluded {exp_id} but has status {curriculum_status!r}.",
                            )
                        )
                    if curriculum_status == "concluded" and experiment_status != "concluded":
                        findings.append(
                            Finding(
                                "error",
                                relative(curriculum_path, root),
                                f"Curriculum item {item.get('sequence')} is concluded but {exp_id} has status {experiment_status!r}.",
                            )
                        )
        except (OSError, json.JSONDecodeError):
            pass

    findings.extend(validate_publication_hygiene(root))
    return findings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root. Defaults to the parent of scripts/.")
    parser.add_argument("--warnings-as-errors", action="store_true", help="Return failure when warnings are present.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    findings = validate_repository(args.root)
    for finding in findings:
        print(finding.render())

    errors = [finding for finding in findings if finding.severity == "error"]
    warnings = [finding for finding in findings if finding.severity == "warning"]
    print(f"Validation complete: {len(errors)} error(s), {len(warnings)} warning(s).")

    if errors or (args.warnings_as_errors and warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
