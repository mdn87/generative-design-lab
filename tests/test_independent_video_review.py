import importlib.util
from pathlib import Path
import unittest

path = next((Path(__file__).resolve().parents[1] / "experiments").glob("EXP-0024-*/serve_review.py"))
spec = importlib.util.spec_from_file_location("independent_video_review", path)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class IndependentVideoReviewTest(unittest.TestCase):
    def test_usability_film_preference_and_approach_are_independent(self):
        manifest = {"freeze": "test", "teams": {k: {"movie": k + ".mp4"} for k in "AB"}}
        vote = {"freeze": "test", "usability": {"A": "usable", "B": "usable"}, "preference": "B", "approach": "A"}
        result = review.checked_vote(vote, manifest)
        self.assertEqual(result["usability"], {"A": "usable", "B": "usable"})
        self.assertEqual(result["preference"], "B")
        self.assertEqual(result["approach"], "A")
        del manifest["teams"]["A"]["movie"]
        with self.assertRaisesRegex(ValueError, "missing movie"):
            review.checked_vote(vote, manifest)
