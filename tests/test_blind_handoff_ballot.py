import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "experiments/EXP-0022-remaining-handoff-screen/serve_review.py"
spec = importlib.util.spec_from_file_location("handoff_review", MODULE)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class BlindHandoffBallotTests(unittest.TestCase):
    def test_freeze_every_pair_retest_and_note_are_validated(self):
        manifest = {"freeze": "test", "cases": [{"id": "one"}]}
        item = {"choice": "skip", "again": False, "note": " reason "}
        vote = {"freeze": "test", "ballot": {"one": item}}
        self.assertEqual(review.validate_ballot(vote, manifest)["one"]["note"], "reason")
        for bad in (dict(vote, freeze="other"), dict(vote, ballot={}),
                    dict(vote, ballot={"one": dict(item, again=0)}),
                    dict(vote, ballot={"one": dict(item, note="x" * 1501)})):
            with self.assertRaises(ValueError):
                review.validate_ballot(bad, manifest)
