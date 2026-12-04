"""Focused checks for the portfolio design pilot (scripts/design_review.py). Standard library only."""

import importlib.util, json, re, shutil, subprocess, sys, tempfile, unittest  # noqa: E401
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "design_review", ROOT / "scripts" / "design_review.py"
)
dr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dr)
SPEC = json.loads(dr.SPEC.read_text(encoding="utf-8"))
STABLE_IDS = [
    "exp0010-input-hashes",
    "exp0010-registered-replay",
    "exp0010-originals-read-only",
    "exp0010-evidence-preserved",
    "fit-specimen-rights",
    "bm0002-rights-restriction",
    "lab-human-verdict-null",
    "fit-conventional-geometry",
    "fit-candidate-geometry",
    "fit-printable-mesh",
    "fit-mesh-qa-crosscheck",
    "fit-runtime-cost-provenance",
    "fit-reproducibility",
    "fit-safe-export-rollback",
    "fit-physical-fit",
    "fit-print-quality-and-taste",
]
ALWAYS_PASS = STABLE_IDS[4:10] + STABLE_IDS[11:14]


class PortfolioDesignPilot(unittest.TestCase):
    def scratch(self) -> Path:
        base = (
            dr.default_scratch().parent
        )  # system temp, or a home cache when temp is inside MyDocs
        base.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="test-", dir=base))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        return tmp

    def coupon(self, tmp: Path, variant: str, tris=None) -> dict:
        path = tmp / f"{variant}-{len(list(tmp.iterdir()))}.stl"
        dr.write_stl(
            tris if tris is not None else dr.build_coupon(SPEC, variant), path, variant
        )
        return dr.analyze_stl(path)

    def test_both_variants_measure_as_specified(self):
        tmp = self.scratch()
        for name in dr.VARIANTS:
            report = self.coupon(tmp, name)
            self.assertEqual(
                (
                    report["watertight"],
                    report["winding"],
                    report["degenerate"],
                    len(report["bodies"]),
                ),
                (True, True, 0, 2),
            )
            measured = dr.measure_coupon(report)
            for value in measured["clearance"]:
                self.assertAlmostEqual(
                    value,
                    SPEC["variants"][name]["clearance_per_side_mm"],
                    delta=SPEC["tolerance_mm"],
                )
            self.assertEqual(dr.geometry_case(SPEC, name, measured)["verdict"], "pass")

    def test_independent_check_catches_wrong_geometry(self):
        tmp = self.scratch()
        tris = dr.build_coupon(SPEC, "conventional")
        self.assertFalse(self.coupon(tmp, "open", tris[:-1])["watertight"])
        flipped = self.coupon(tmp, "inside-out", [(a, c, b) for a, b, c in tris])
        self.assertTrue(all(body["volume"] < 0 for body in flipped["bodies"]))
        self.assertEqual(
            dr.printable_case(SPEC, {"x": flipped}, {"x": dr.measure_coupon(flipped)})[
                "verdict"
            ],
            "fail",
        )
        candidate = dr.measure_coupon(self.coupon(tmp, "candidate"))
        self.assertEqual(
            dr.geometry_case(SPEC, "conventional", candidate)["verdict"], "fail"
        )
        self.assertEqual(
            dr.geometry_case(SPEC, "conventional", None)["verdict"], "fail"
        )

    def test_safe_export_rollback_and_refusals(self):
        tmp = self.scratch()
        first, second, target = tmp / "a.stl", tmp / "b.stl", tmp / "out" / "coupon.stl"
        first.write_bytes(b"first")
        second.write_bytes(b"second")
        self.assertEqual(dr.safe_export(first, target), dr.sha256_file(first))
        dr.safe_export(second, target)
        self.assertEqual(target.read_bytes(), b"second")
        self.assertEqual(dr.rollback(target), dr.sha256_file(first))
        self.assertRaises(FileNotFoundError, dr.rollback, target)
        self.assertRaises(PermissionError, dr.safe_export, first, ROOT / "coupon.stl")
        self.assertFalse((ROOT / "coupon.stl").exists())
        self.assertRaises(ValueError, dr.guard_scratch, ROOT / "scratch")
        self.assertTrue(dr._outside_private_tree(dr.default_scratch()))

    def test_mismatched_or_missing_inputs_never_pass(self):
        tmp = self.scratch()
        for rel in (dr.SOURCE_REL, dr.VARIANT_REL):
            (tmp / "lab" / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp / "lab" / rel).write_bytes(b"not the original")
        cases = {c["id"]: c for c in dr.exp0010_cases(None, tmp, bases=[tmp / "lab"])}
        self.assertEqual(cases["exp0010-input-hashes"]["verdict"], "fail")
        self.assertEqual(
            (
                cases["exp0010-registered-replay"]["verdict"],
                cases["exp0010-registered-replay"]["exercised"],
            ),
            ("incomplete", 0),
        )
        self.assertEqual(
            (tmp / "lab" / dr.SOURCE_REL).read_bytes(), b"not the original"
        )
        missing = {
            c["id"]: c["verdict"]
            for c in dr.exp0010_cases(None, tmp, bases=[tmp / "absent"])
        }
        self.assertEqual(
            (missing["exp0010-input-hashes"], missing["exp0010-originals-read-only"]),
            ("incomplete", "incomplete"),
        )

    def test_pass_requires_execution_and_paths_are_redacted(self):
        self.assertEqual(dr.case("x", "pass", "e", "o", 0)["verdict"], "incomplete")
        self.assertIn(
            "redacted",
            dr.case("x", "fail", "e", "C:/Users/user/file.png", 1)["observed"],
        )
        self.assertRaises(ValueError, dr.case, "x", "maybe", "e", "o", 1)

    def test_cli_emits_one_project_checks_object(self):
        tmp = self.scratch()
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "design_review.py"),
                "--source-root",
                str(tmp / "absent"),
                "--scratch",
                str(tmp / "run"),
            ],
            capture_output=True,
            text=True,
            timeout=900,
        )
        doc = json.loads(proc.stdout)
        self.assertEqual(
            (sorted(doc), doc["schema"], doc["project"]),
            (
                ["cases", "project", "revision", "schema"],
                "project-checks/v1",
                "generative-design-lab",
            ),
        )
        self.assertRegex(doc["revision"], r"^(?:[0-9a-f]{40,64}|unknown)$")
        self.assertEqual([c["id"] for c in doc["cases"]], STABLE_IDS)
        by_id = {c["id"]: c for c in doc["cases"]}
        for item in doc["cases"]:
            self.assertEqual(
                sorted(item), ["exercised", "expected", "id", "observed", "verdict"]
            )
            self.assertIn(item["verdict"], dr.VERDICTS)
            self.assertGreaterEqual(
                item["exercised"], 1 if item["verdict"] == "pass" else 0
            )
        for cid in ALWAYS_PASS:
            self.assertEqual(by_id[cid]["verdict"], "pass", by_id[cid])
        self.assertIn(
            by_id["fit-mesh-qa-crosscheck"]["verdict"],
            {"pass", "incomplete"},
            by_id["fit-mesh-qa-crosscheck"],
        )
        self.assertEqual(
            [by_id[c]["verdict"] for c in STABLE_IDS[-2:]],
            ["human_required", "human_required"],
        )
        self.assertEqual(
            proc.returncode,
            1 if any(c["verdict"] == "fail" for c in doc["cases"]) else 2,
        )
        self.assertNotIn("MyDocs", proc.stdout)
        self.assertIsNone(re.search(r"[A-Za-z]:[\\/]", proc.stdout))
        provenance = json.loads(
            (tmp / "run" / "fit" / "provenance.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            (provenance["human_verdict"], provenance["cost"]["amount"]), (None, 0)
        )


if __name__ == "__main__":
    unittest.main()
