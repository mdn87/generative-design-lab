import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_revision_parameters import check_parameters

SOURCE = ROOT / "experiments/EXP-0018-agent-visual-revision-loop-kiln-comparison/assets/windows-preflight-20261013/pinned-source"


class RevisionParameterTests(unittest.TestCase):
    def setUp(self):
        self.family = json.loads((SOURCE / "registry/families/halo-fin-ladder.v1.json").read_text())
        self.spec = json.loads((SOURCE / "incubators/shade-reference/candidates/halo-stacking/halo-stacking.profiled-fin-48.json").read_text())

    def test_original_passes_with_limited_claim(self):
        report = check_parameters(self.family, self.spec, self.spec)
        self.assertTrue(report["passed"])
        self.assertEqual(report["scope"], "declared_parameters_only")

    def test_seeded_count_cannot_redefine_its_expectation(self):
        candidate = copy.deepcopy(self.spec)
        candidate["timeline"][2]["count"] = 44
        report = check_parameters(self.family, self.spec, candidate)
        failed = [c for c in report["checks"] if not c["passed"]]
        self.assertEqual([(c["name"], c["expected"], c["actual"]) for c in failed], [("parameter:param:fin_count", 48, 44)])

    def test_shell_seed_fails_lock_and_printability(self):
        candidate = copy.deepcopy(self.spec)
        candidate["timeline"][1]["thickness"] = 0.6
        failed = [c["name"] for c in check_parameters(self.family, self.spec, candidate)["checks"] if not c["passed"]]
        self.assertEqual(failed, ["lock:param:wall_mm:shade.thickness", "printability:shade_shell_wall"])

    def test_visual_candidate_is_not_mislabeled_as_verified_geometry(self):
        candidate = copy.deepcopy(self.spec)
        candidate["timeline"][2]["template"][1]["theta_degrees"] = 30
        self.assertTrue(check_parameters(self.family, self.spec, candidate)["passed"])

    def test_missing_or_duplicate_operations_fail_closed(self):
        for timeline in (self.spec["timeline"][:-1], self.spec["timeline"] + [self.spec["timeline"][0]]):
            with self.subTest(timeline=timeline), self.assertRaises((KeyError, ValueError)):
                check_parameters(self.family, self.spec, {"timeline": timeline})

    def test_boolean_or_nonfinite_wall_is_not_a_measurement(self):
        for value in (True, float("inf"), float("nan"), "0.8"):
            with self.subTest(value=value):
                candidate = copy.deepcopy(self.spec)
                candidate["timeline"][2]["profile_width"] = value
                self.assertFalse(check_parameters(self.family, self.spec, candidate)["passed"])
