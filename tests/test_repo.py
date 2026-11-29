from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_index import build_index
from scripts.new_resource import validate_verification
from scripts.new_run import validate_changed_variable
from scripts.reconcile_advisory_reviews import build_consensus
from scripts.validate_repo import ROOT, validate_evaluation_policy, validate_repository


class RepositoryValidationTests(unittest.TestCase):
    def test_seed_repository_has_no_validation_errors(self) -> None:
        findings = validate_repository(ROOT)
        errors = [finding.render() for finding in findings if finding.severity == "error"]
        self.assertEqual([], errors, "\n".join(errors))

    def test_nonhuman_evaluation_cannot_claim_final_authority(self) -> None:
        evaluation = {
            "evaluator": {"type": "advisory_ai"},
            "advisory_only": False,
            "overall": {"final_verdict": "useful"},
        }
        findings = validate_evaluation_policy(evaluation)
        messages = [finding.message for finding in findings]
        self.assertIn("Nonhuman evaluations must set advisory_only to true.", messages)
        self.assertIn("Evaluation overall may not contain final_verdict.", messages)

    def test_aire_observation_cannot_be_relabelled_as_design_review(self) -> None:
        evaluation = {
            "rubric_id": "RUBRIC-STILL-IMAGE",
            "evaluator": {"type": "aire_observer"},
            "advisory_only": True,
            "overall": {},
        }
        findings = validate_evaluation_policy(evaluation)
        messages = [finding.message for finding in findings]
        self.assertIn(
            "Aire observer evaluations must use RUBRIC-PROCESS-OBSERVATION and remain process evidence.",
            messages,
        )

    def test_dashboard_index_is_deterministic(self) -> None:
        first = json.dumps(build_index(), sort_keys=True)
        second = json.dumps(build_index(), sort_keys=True)
        self.assertEqual(first, second)

    def test_lab_manifest_keeps_human_final_authority(self) -> None:
        lab = json.loads((ROOT / "lab.json").read_text(encoding="utf-8"))
        self.assertIs(lab["human_final_authority"], True)

    def test_external_resource_catalog_is_populated(self) -> None:
        resources = sorted(ROOT.glob("resources/*/RES-????-*/resource.json"))
        self.assertEqual(30, len(resources))
        ids = [json.loads(path.read_text(encoding="utf-8"))["id"] for path in resources]
        self.assertEqual(len(ids), len(set(ids)))

    def test_style_directions_reference_known_resources(self) -> None:
        resource_ids = {
            json.loads(path.read_text(encoding="utf-8"))["id"]
            for path in ROOT.glob("resources/*/RES-????-*/resource.json")
        }
        directions = list(ROOT.glob("style-directions/SD-????-*/style-direction.json"))
        self.assertEqual(6, len(directions))
        for path in directions:
            record = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(set(record["source_resource_ids"]).issubset(resource_ids))

    def test_first_experiment_links_seed_style_directions(self) -> None:
        experiment = json.loads(
            (ROOT / "experiments" / "EXP-0001-layout-preserving-restyle" / "experiment.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            ["SD-0001", "SD-0003", "SD-0004", "SD-0005"],
            experiment["style_direction_ids"],
        )

    def test_reddit_scan_remains_community_signal_only(self) -> None:
        scan = json.loads(
            (ROOT / "research" / "community" / "reddit" / "threads.json").read_text(encoding="utf-8")
        )
        self.assertEqual("community-signal-only", scan["authority"])
        self.assertGreaterEqual(len(scan["threads"]), 10)

    def test_dashboard_includes_resources_and_style_directions(self) -> None:
        index = build_index()
        self.assertEqual(30, index["summary"]["resources_total"])
        self.assertEqual(6, index["summary"]["style_directions_total"])
        self.assertEqual(12, index["summary"]["community_signals_total"])

    def test_later_run_rejects_initial_conditions_before_scaffolding(self) -> None:
        with self.assertRaises(SystemExit):
            validate_changed_variable(2, "initial_conditions")
        validate_changed_variable(1, "initial_conditions")
        validate_changed_variable(2, "prompt_control_method")

    def test_planned_resource_requires_verification(self) -> None:
        with self.assertRaises(SystemExit):
            validate_verification("planned-test", "unverified")
        validate_verification("planned-test", "official-source-checked")

    def test_advisory_consensus_remains_advisory(self) -> None:
        base = {
            "experiment_id": "EXP-0003",
            "run_id": "RUN-0003-001",
            "rubric_id": "RUBRIC-STILL-IMAGE",
            "rubric_version": "1.0.0",
            "criteria": [{
                "criterion_id": "intent-match",
                "score": 3,
                "verdict": "pass",
                "observations": [],
                "evidence_refs": ["artifact.png"],
                "confidence": 0.8,
            }],
            "overall": {
                "recommendation": "advance",
                "confidence": 0.8,
                "blocking_failures": [],
            },
            "source_evidence": ["artifact.png"],
            "advisory_only": True,
        }
        first = {
            **base,
            "id": "EVAL-0003-001",
            "evaluator": {"name": "reviewer-one", "provider": "test", "model": "one"},
        }
        second = {
            **base,
            "id": "EVAL-0003-002",
            "evaluator": {"name": "reviewer-two", "provider": "test", "model": "two"},
        }
        consensus = build_consensus([first, second], "EVAL-0003-003")
        self.assertTrue(consensus["advisory_only"])
        self.assertEqual("advisory_ai", consensus["evaluator"]["type"])
        self.assertNotIn("human_verdict", consensus)
        duplicate = {**second, "evaluator": first["evaluator"]}
        with self.assertRaises(ValueError):
            build_consensus([first, duplicate], "EVAL-0003-004")


if __name__ == "__main__":
    unittest.main()
