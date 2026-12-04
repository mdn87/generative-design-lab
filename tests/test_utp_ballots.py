"""Source ballots survive migration, including the historical closed freezes."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCREEN = next((ROOT / "experiments").glob("EXP-0022-*/serve_review.py"))
FILMS = next((ROOT / "experiments").glob("EXP-0024-*/serve_review.py"))
KITS = next((ROOT / "experiments").glob("EXP-0025-*/harness/exp25/review.py"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BlindStudyMigrationTests(unittest.TestCase):
    def test_normal_entrypoint_returns_first_sealed_ballot_without_starting_a_service(self):
        with tempfile.TemporaryDirectory() as folder:
            public, private = (Path(folder) / n for n in ("review", "control"))
            public.mkdir()
            private.mkdir()
            manifest = {"freeze": "fixture", "teams": {"A": {"movie": "a.mp4"}, "B": {}}}
            ballot = {"freeze": "fixture", "vote": {"usability": {"A": "usable", "B": "unusable"},
                      "preference": "A", "approach": "unrated", "note": "First response"}}
            (public / "manifest.json").write_text(json.dumps(manifest))
            path = private / "human-review.json"
            original = json.dumps(ballot).encode()
            path.write_bytes(original)
            result = subprocess.run([sys.executable, str(FILMS), str(public), str(private), "--once"],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "sealed")
            self.assertEqual(path.read_bytes(), original)
            self.assertFalse((private / "utp-review.json").exists())


    def test_all_three_forms_return_source_validated_ballots(self):
        from ballot_fixture import FixtureUTP
        import io
        from zipfile import ZipFile
        screen = load("screen_ballot", SCREEN)
        films = load("film_ballot", FILMS)
        kits = load("kit_ballot", KITS)
        from utp_ballot import review

        with tempfile.TemporaryDirectory() as folder:
            for study, validator in (("screen", screen.validate_ballot), ("films", films.checked_vote), ("kits", kits.checked_vote)):
                with self.subTest(study=study):
                    root = Path(folder) / study
                    public, private = root / "public", root / "private"
                    public.mkdir(parents=True)
                    private.mkdir()
                    freeze = "fixture-" + study
                    (public / "left.png").write_bytes(b"same public proof")
                    (public / "right.png").write_bytes(b"same public proof")
                    if study == "screen":
                        manifest = {"freeze": freeze, "cases": [{"id": "one", "title": "Detail", "instruction": "Inspect both.",
                                    "A": {"image": "left.png"}, "B": {"image": "right.png"}}]}
                        values = {"pair-0": ("skip", "identical")}
                        hidden = {"cases": {"one": {"A": {"method": "private method"}, "B": {"method": "another method"}}}}
                        expected = {"one": {"choice": "skip", "again": False, "note": "identical"}}
                    elif study == "films":
                        (public / "final.mp4").write_bytes(b"example movie")
                        (public / "early.mp4").write_bytes(b"example earlier cut")
                        manifest = {"freeze": freeze, "teams": {"A": {"movie": "final.mp4", "process": ["First cut."],
                                    "attempts": [{"title": "Early cut", "url": "early.mp4"}]}, "B": {"process": ["No submission."]}}}
                        values = {"preference": ("tie", "Motion"), "usability-A": ("usable", ""),
                                  "usability-B": ("unusable", ""), "approach": ("unrated", "")}
                        hidden = {"teams": {s: {"method": "private method"} for s in "AB"}}
                        expected = {"usability": {"A": "usable", "B": "unusable"},
                                    "preference": "tie", "approach": "unrated", "note": "Motion"}
                    else:
                        tasks = [{"id": f"t{i}", "prompt": "Check requirement " + str(i)} for i in range(7)]
                        manifest = {"freeze": freeze, "order": ["B", "A"], "tasks": tasks,
                                    "kits": {s: {"entry": f"{s}/home.html", "replay_entry": f"changed/{s}/home.html"} for s in "AB"}}
                        for kit in manifest["kits"].values():
                            for name in kit.values():
                                path = public / name
                                path.parent.mkdir(parents=True, exist_ok=True)
                                path.write_text("<p>Anonymous app</p>")
                        values = {f"task-{s}-{i}": ("unclear" if s == "B" else "pass", "") for s in "AB" for i in range(7)}
                        values.update({"fitness-A": ("fit", ""), "fitness-B": ("fit_with_revisions", "Repaired input"),
                                       "preference": ("neither", "Keep looking")})
                        hidden = {"kits": {s: {"method": "private method"} for s in "AB"}}
                        expected = {"tasks": {s: {t["id"]: "unclear" if s == "B" else "pass" for t in tasks} for s in "AB"},
                                    "fitness": {"A": "fit", "B": "fit_with_revisions"}, "preference": "neither",
                                    "interventions": "Repaired input", "note": "Keep looking"}
                    (public / ("cases.json" if study == "screen" else "manifest.json")).write_text(json.dumps(manifest))
                    (private / ("reveal-view.json" if study == "screen" else "reveal.json")).write_text(json.dumps(hidden))
                    transport = FixtureUTP()
                    def step():
                        return review(study, public, private, validator, client=transport, once=True)
                    first = step()
                    self.assertEqual(first["status"], "waiting")
                    self.assertNotIn("private method", json.dumps(transport.batch))
                    self.assertIsNone(transport.notice)
                    self.assertEqual(transport.calls.count("stage"), 1)
                    if study == "kits":
                        for raw in transport.uploads.values():
                            with ZipFile(io.BytesIO(raw)) as archive:
                                self.assertIn("Start.txt", archive.namelist())
                                self.assertEqual(len([n for n in archive.namelist() if n.endswith("home.html")]), 2)
                                self.assertNotIn("reveal.json", archive.namelist())
                    if study == "screen":
                        evidence = transport.rows[0]["body"]["evidence"]
                        self.assertEqual(len(evidence), 2)
                        self.assertEqual(evidence[0]["source"], evidence[1]["source"])
                    for key, (choice, note) in list(values.items())[:-1]:
                        transport.answer(key, choice, note)
                    self.assertEqual(step()["status"], "waiting")
                    self.assertFalse((private / "human-review.json").exists())
                    self.assertIsNone(transport.notice)
                    key, (choice, note) = list(values.items())[-1]
                    transport.answer(key, choice, note)
                    original = transport.rows[0]["answer"].copy()
                    transport.rows[0]["answer"]["verified"] = "none"
                    with self.assertRaisesRegex(ValueError, "verified"):
                        step()
                    transport.rows[0]["answer"] = original
                    transport.rows[0]["revision"] += 1
                    with self.assertRaisesRegex(ValueError, "revisions"):
                        step()
                    transport.rows[0]["revision"] -= 1
                    self.assertEqual(step()["status"], "sealed")
                    file = private / "human-review.json"
                    data = file.read_bytes()
                    self.assertEqual(json.loads(data)["ballot" if study == "screen" else "vote"], expected)
                    self.assertIn("private method", transport.notice["notes"])
                    self.assertEqual(step()["status"], "sealed")
                    self.assertEqual(file.read_bytes(), data)
                    self.assertEqual(transport.calls.count("stage"), 1)
                    self.assertEqual(transport.calls.count("ask"), 1)

    def test_moved_historical_freeze_cannot_reopen_or_import_different_bytes(self):
        module = load("film_archive", FILMS)
        from utp_ballot import HISTORICAL, review
        freeze = next(f for (s, f) in HISTORICAL if s == "films")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            public, private = root / "public", root / "private"
            public.mkdir()
            private.mkdir()
            (public / "manifest.json").write_text(json.dumps({"freeze": freeze, "teams": {}}))
            self.assertEqual(review("films", public, private, module.checked_vote)["status"], "archived")
            candidate = root / "wrong.json"
            candidate.write_text(json.dumps({"freeze": freeze, "vote": {}}))
            with self.assertRaisesRegex(ValueError, "receipt"):
                review("films", public, private, module.checked_vote, restore=candidate)
            self.assertFalse((private / "human-review.json").exists())


if __name__ == "__main__":
    unittest.main()
