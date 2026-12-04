"""Open the frozen films ballot on the shared UTP review page."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from utp_ballot import command


def checked_vote(payload, manifest):
    if not isinstance(payload, dict) or payload.get("freeze") != manifest["freeze"]:
        raise ValueError("Reload the review to vote on this version.")
    votes = payload.get("usability")
    if not isinstance(votes, dict) or set(votes) != {"A", "B"}:
        raise ValueError("Judge the usability of each result.")
    if any(v not in ("usable", "needs_revision", "unusable") for v in votes.values()):
        raise ValueError("Choose a usability result for both submissions.")
    if any(votes[k] == "usable" and not manifest["teams"][k].get("movie") for k in votes):
        raise ValueError("A missing movie cannot be marked usable.")
    preference = payload.get("preference")
    if preference not in ("A", "B", "tie", "neither"):
        raise ValueError("Choose a preference, tie or neither.")
    approach = payload.get("approach", "unrated")
    if approach not in ("A", "B", "both", "neither", "unrated"):
        raise ValueError("Choose an available approach or leave it unrated.")
    note = payload.get("note", "")
    if not isinstance(note, str) or len(note) > 2000:
        raise ValueError("The review note must fit in 2,000 characters.")
    return {"usability": votes, "preference": preference, "approach": approach, "note": note.strip()}



if __name__ == "__main__":
    command("films", checked_vote)
