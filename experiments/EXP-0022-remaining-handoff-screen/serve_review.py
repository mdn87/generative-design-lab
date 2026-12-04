"""Open the frozen screen ballot on the shared UTP review page."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from utp_ballot import command


CHOICES = {"A", "B", "tie", "neither", "skip"}


def validate_ballot(value, manifest):
    if not isinstance(value, dict) or value.get("freeze") != manifest["freeze"]:
        raise ValueError("The review version changed. Reload before saving.")
    ballot = value.get("ballot")
    ids = {c["id"] for c in manifest["cases"]}
    if not isinstance(ballot, dict) or set(ballot) != ids:
        raise ValueError("Choose a judgment or Skip for every available pair.")
    clean = {}
    for key in sorted(ids):
        item = ballot[key]
        if not isinstance(item, dict) or item.get("choice") not in CHOICES:
            raise ValueError("A judgment is missing.")
        again, note = item.get("again"), item.get("note", "")
        if not isinstance(again, bool) or not isinstance(note, str) or len(note) > 1500:
            raise ValueError("Invalid retest selection or note.")
        clean[key] = {"choice": item["choice"], "again": again, "note": note.strip()}
    return clean



if __name__ == "__main__":
    command("screen", validate_ballot)
