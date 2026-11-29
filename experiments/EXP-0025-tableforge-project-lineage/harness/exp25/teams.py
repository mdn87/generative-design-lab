"""Create and check the two isolated team workspaces."""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
from pathlib import Path

from .bundle import verify_bundle
from .common import LAB_START, ROOT, load_json, sha256_file, utcnow, write_json, write_new_json
from .prompts import BUILDER

HOOK = Path(os.environ.get("EXP25_TUAN_HOOK", ROOT.parent / "lugos/plugins/lugos-toolset/scripts/tuan_acquire_hook.py"))
BRANCH = "integration"
INPUT_COMMIT_ENV = {
    "GIT_AUTHOR_NAME": "Relay kit coordinator", "GIT_AUTHOR_EMAIL": "coordinator@relay-kit.invalid",
    "GIT_AUTHOR_DATE": "2026-11-22T12:00:00+00:00", "GIT_COMMITTER_NAME": "Relay kit coordinator",
    "GIT_COMMITTER_EMAIL": "coordinator@relay-kit.invalid", "GIT_COMMITTER_DATE": "2026-11-22T12:00:00+00:00",
}
INPUT_MESSAGE = "chore: add the shared Relay review kit inputs\n"
BUILTIN_AGENTS = ["Explore", "Plan", "general-purpose", "claude", "claude-code-guide", "statusline-setup", "web-fetch"]
# Tools that reach outside the team: other local sessions, remote triggers, phone notifications,
# schedules and multi-agent workflows that would bypass the two-teammate ceiling.
OUTSIDE_TOOLS = ["Workflow", "RemoteTrigger", "PushNotification", "CronCreate", "CronDelete", "CronList",
                 "ScheduleWakeup", "DesignSync", "ListAgents"]
USER_INSTRUCTIONS = [str(Path.home() / ".claude" / "CLAUDE.md").replace("\\", "/"), "**/.claude/CLAUDE.md"]
DENY = (["WebFetch", "WebSearch"] + OUTSIDE_TOOLS
        + [f"Bash({p}:*)" for p in ("gh", "curl", "wget", "git push", "git fetch", "git pull", "git clone", "git remote", "git submodule")]
        + [f"{tool}({name})" for name in BUILTIN_AGENTS for tool in ("Agent", "Task")])
TORC_MARKERS = ("torc-claim-capsule", "torc_team.py", "torc lineage", "torc projection")


def git(repo: Path, *args, env=None, check=True) -> str:
    full = dict(os.environ, **(env or {}))
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=full, check=False)
    if check and result.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.strip()


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", older, newer],
                          capture_output=True).returncode == 0


def allocate(rng=None) -> dict:
    """Random lane names and method assignment. Methods never appear in a lane path."""
    rng = rng or random.SystemRandom()
    lanes = ["t" + "".join(rng.choice("0123456789abcdef") for _ in range(6)) for _ in range(2)]
    while lanes[0] == lanes[1]:
        lanes[1] = "t" + "".join(rng.choice("0123456789abcdef") for _ in range(6))
    methods = ["ordinary", "torc"]
    labels = ["A", "B"]
    rng.shuffle(methods)
    rng.shuffle(labels)
    rng.shuffle(lanes)
    return {"created_at": utcnow(), "launch_order": lanes,
            "lanes": {lane: {"method": m, "review_label": l} for lane, m, l in zip(lanes, methods, labels)}}


def lane_paths(team_root: Path, lane: str) -> dict:
    base = Path(team_root) / lane
    return {"base": base, "repo": base / "repo", "harness": base / "harness", "tmp": base / "tmp", "torc": base / "torc"}


def lane_settings(meter: Path) -> dict:
    command = f'py -3 "{HOOK}" --tool claude'
    hook = [{"hooks": [{"type": "command", "command": command, "timeout": 10}]}]
    return {"hooks": {"Stop": hook, "SubagentStop": hook}, "permissions": {"deny": DENY},
            "claudeMdExcludes": USER_INSTRUCTIONS, "cleanupPeriodDays": 3650, "env": {"TUAN_STORE": str(meter)}}


def qualify_meter(meter: Path, host: str = "4070pc", operator: str = "exp25-coordinator") -> dict:
    """A private Tuan store the hook launcher accepts; refuses to reuse a non-empty one."""
    meter = Path(meter)
    platform = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Lugos" / "tuan"
    if meter.resolve() == platform.resolve() or platform.resolve() in meter.resolve().parents:
        raise ValueError("A private meter inside the operational Tuan folder would repoint its store.path.")
    if (meter / "ledger.sqlite").exists():
        raise FileExistsError(f"{meter} already holds a ledger")
    pointer = platform / "store.path"
    before = pointer.read_bytes() if pointer.is_file() else None
    meter.mkdir(parents=True, exist_ok=True)
    from tuan.store import Policy, Store
    Store(meter, owned_namespaces={"exp25-" + meter.name},
          policy=Policy(compact_days=1095, refusal_days=1095, real_data_allowed=True))
    result = subprocess.run(["tuan", "qualify-host", "--store", str(meter), "--host", host, "--operator", operator],
                            capture_output=True, text=True)
    after = pointer.read_bytes() if pointer.is_file() else None
    if before != after:
        raise RuntimeError("tuan qualify-host changed the operational store pointer")
    if result.returncode or not (meter / "host_qualified.json").is_file():
        raise RuntimeError("tuan qualify-host failed: " + (result.stderr or result.stdout)[-800:])
    return {"store": str(meter), "qualified": True, "operational_pointer_unchanged": True,
            "stdout": result.stdout[-2000:]}


def create_lane(team_root: Path, lane: str, method: str, bundle: Path, meter: Path, lab: Path = ROOT) -> dict:
    paths = lane_paths(team_root, lane)
    if paths["base"].exists():
        raise FileExistsError(f"{paths['base']} already exists")
    repo = paths["repo"]
    for key in ("repo", "harness", "tmp"):
        paths[key].mkdir(parents=True)
    git(repo, "init", "-q", "-b", BRANCH)
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "core.longpaths", "true")
    git(repo, "config", "user.name", "Relay kit team")
    git(repo, "config", "user.email", "team@relay-kit.invalid")
    (repo / ".git/info/attributes").write_text("inputs/** -text\n", encoding="utf-8")
    git(repo, "fetch", "-q", "--no-tags", str(lab), LAB_START)
    git(repo, "reset", "-q", "--hard", LAB_START)
    shutil.copytree(bundle, repo / "inputs")
    git(repo, "add", "inputs")
    git(repo, "commit", "-q", "-m", INPUT_MESSAGE, env=INPUT_COMMIT_ENV)
    for ref in git(repo, "for-each-ref", "--format=%(refname)").splitlines():
        if ref != f"refs/heads/{BRANCH}":
            git(repo, "update-ref", "-d", ref)
    git(repo, "reflog", "expire", "--expire=now", "--all")
    git(repo, "gc", "-q", "--prune=now")
    for name in ("FETCH_HEAD", "ORIG_HEAD"):  # FETCH_HEAD names the coordinator checkout
        (repo / ".git" / name).unlink(missing_ok=True)
    with (repo / ".git/info/exclude").open("a", encoding="utf-8") as stream:
        stream.write(".claude/worktrees/\n")
    write_json(paths["harness"] / "settings.json", lane_settings(meter))
    write_json(paths["harness"] / "agents.json", BUILDER)
    write_json(paths["harness"] / "mcp.json", {"mcpServers": {}})
    if method == "torc":
        paths["torc"].mkdir()
        here = Path(__file__).resolve().parent
        shutil.copy2(here / "torc_team.py", paths["torc"] / "torc_team.py")
        shutil.copy2(here / "torc_readme.md", paths["torc"] / "README.md")
    return {"lane": lane, "method": method, "paths": {k: str(v) for k, v in paths.items()},
            "input_commit": git(repo, "rev-parse", "HEAD"), "meter": str(meter), "created_at": utcnow()}


def check_lane(info: dict, manifest: dict) -> dict:
    """Facts a coordinator can re-check at any time without touching the team's work."""
    repo = Path(info["paths"]["repo"])
    torc_dir = Path(info["paths"]["torc"])
    refs = git(repo, "for-each-ref", "--format=%(refname)").splitlines()
    remotes = git(repo, "remote").splitlines()
    first = git(repo, "rev-list", "--max-parents=0", "HEAD").splitlines()
    has_start = is_ancestor(repo, LAB_START, "HEAD")
    inputs = verify_bundle(repo / "inputs", manifest)
    torc_present = torc_dir.exists()
    leaked = []
    if info["method"] != "torc":
        for path in repo.rglob("*"):
            if ".git" in path.parts or not path.is_file() or path.stat().st_size > 2_000_000:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if "torc-claim-capsule" in text or "torc_team.py" in text:
                leaked.append(path.relative_to(repo).as_posix())
    settings = load_json(Path(info["paths"]["harness"]) / "settings.json")
    return {
        "lane": info["lane"], "refs": refs, "remotes": remotes, "root_commits": first, "starts_from_lab": has_start,
        "input_commit_present": is_ancestor(repo, info["input_commit"], "HEAD"),
        "inputs": inputs, "torc_folder_present": torc_present, "torc_expected": info["method"] == "torc",
        "torc_material_in_repo": leaked, "hook_script_sha256": sha256_file(HOOK) if HOOK.is_file() else None,
        "settings_meter": settings["env"]["TUAN_STORE"] == info["meter"],
        "ok": not remotes and has_start and inputs["ok"] and torc_present == (info["method"] == "torc") and not leaked,
    }


def prepare(private: Path, team_root: Path, meter_root: Path, bundle: Path, manifest: dict, rng=None) -> dict:
    allocation_path = Path(private) / "allocation.json"
    if allocation_path.exists():
        raise FileExistsError("Teams are already allocated; re-allocation would break the random assignment.")
    allocation = allocate(rng)
    lanes = {}
    for lane in allocation["launch_order"]:
        meter = Path(meter_root) / lane
        method = allocation["lanes"][lane]["method"]
        lanes[lane] = dict(create_lane(team_root, lane, method, bundle, meter), meter_qualification=qualify_meter(meter))
    commits = {v["input_commit"] for v in lanes.values()}
    if len(commits) != 1:
        raise RuntimeError("The two input commits differ; the starting histories are not identical.")
    checks = {lane: check_lane(info, manifest) for lane, info in lanes.items()}
    write_new_json(allocation_path, allocation)
    record = {"prepared_at": utcnow(), "input_commit": commits.pop(), "lanes": lanes, "checks": checks}
    write_new_json(Path(private) / "teams.json", record)
    return record


def neutral_view(record: dict) -> str:
    return json.dumps({lane: {"repo": v["paths"]["repo"], "ok": record["checks"][lane]["ok"]} for lane, v in record["lanes"].items()}, indent=2)
