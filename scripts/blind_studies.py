"""Translate the three frozen lab forms to UTP choices using their original anonymous labels."""
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAMES = {"screen": "Blind pairs", "films": "Blind film review", "kits": "Blind kit review"}
MANIFESTS = {"screen": "cases.json", "films": "manifest.json", "kits": "manifest.json"}
PICKS = {"A": "A", "B": "B", "tie": "Tie", "neither": "Neither"}
# Only digests are public. They prevent another ballot when a closed package is moved to a new checkout.
HISTORICAL = {
    ("screen", "336ae472112b4ec9035b444e8b2785a4786de6474f3a21d54789da2fb44c01db"):
        "cbb2779caea9ff2cb47981142a5b32de0b5657101f23e57a57ca9535ffc8ed8d",
    ("films", "a2f099b05614bf390ad35b944bff7e018d13466cb352b2b51eb03b05ce900eca"):
        "58dc99b05f4cb28b41f439b473ec30dc9e3df70579b53b617e4cd7f249fa9bd1",
}


def public_file(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("Expected a file relative to the anonymous review package.")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Missing or out-of-package review file: {name}")
    return path


def choose(key, question, why, choices, evidence=(), note_limit=0):
    return {"id": key, "kind": "choose", "category": "design", "question": question, "why_now": why,
            "stakes": {"reversibility": "one_way"}, "level": 3,
            "level_reason": "Only the reviewer can judge the frozen submissions.", "sealed_ballot": {"note_limit": note_limit},
            "options": [{"id": value, "label": label, "consequence": f"Record “{label}” on the study ballot."}
                        for value, label in choices.items()], "evidence": list(evidence)}


def screen_cards(manifest, root, attach):
    cards = []
    for i, pair in enumerate(manifest["cases"]):
        evidence = []
        for side in "AB":
            entry = pair.get(side) or {}
            name = entry.get("video") or entry.get("image")
            if name:
                evidence.append(attach(f"Submission {side}", public_file(root, name)))
        for side in "AB":
            entry = pair.get(side) or {}
            if entry.get("full"):
                evidence.append(attach(f"Full-resolution {side}", public_file(root, entry["full"])))
            if entry.get("video") and entry.get("image"):
                evidence.append(attach(f"Still from {side}", public_file(root, entry["image"])))
        if pair.get("reference"):
            evidence.append(attach("Shared reference", public_file(root, pair["reference"])))
        why = pair["instruction"] + " Add an optional reason of up to 1,500 characters."
        for side in "AB":
            if not any((pair.get(side) or {}).get(k) for k in ("image", "video")):
                why += f" No viewable first submission for {side}."
        cards.append(choose(f"pair-{i}", f"{pair['title']} — which result do you prefer?", why,
                            {**PICKS, "skip": "Skip this pair"}, evidence, note_limit=1500))
        cards[-1]["sealed_ballot"]["repeat_test"] = True
        if "ID" in pair["title"].split() or "ID" in pair["instruction"]:
            cards[-1]["glossary"] = {"ID": "Identifier."}
    return cards


def film_cards(manifest, root, attach):
    teams = manifest["teams"]
    missing = [side for side in "AB" if not teams[side].get("movie")]
    context = "Compare the submitted films. Add an optional reason of up to 2,000 characters."
    if missing:
        context += " No finished movie was returned for " + ", ".join(missing) + "."
    evidence = [attach("Film " + side, public_file(root, teams[side]["movie"])) for side in "AB" if side not in missing]
    for name, label in (("reference", "Approved reference"), ("baseline", "Earlier shared motion")):
        if manifest.get(name):
            evidence.append(attach(label, public_file(root, manifest[name])))
    cards = [choose("preference", "Which finished film do you prefer?", context, PICKS, evidence, note_limit=2000)]
    for side in "AB":
        team = teams[side]
        evidence = [attach(attempt["title"], public_file(root, attempt["url"])) for attempt in team.get("attempts", [])]
        if team.get("movie"):
            evidence.insert(0, attach(f"Finished film {side}", public_file(root, team["movie"])))
        if team.get("poster"):
            evidence.append(attach("Submitted still", public_file(root, team["poster"])))
        opts = {"usable": "Usable", "needs_revision": "Needs revision", "unusable": "Unusable"}
        if side in missing:
            del opts["usable"]
        cards.append(choose("usability-" + side, f"Would you use film {side}?",
                            "Judge the submitted movie. Earlier cuts are available here.", opts, evidence))
    approach = choose("approach", "Which approach would you try again?", "Read the teams’ accounts before choosing.",
                      {"A": "Team A", "B": "Team B", "both": "Both", "neither": "Neither", "unrated": "Leave unrated"})
    approach["previews"] = [{"label": "Team " + side, "text": "\n\n".join(teams[side]["process"])}
                           for side in "AB" if teams[side].get("process")]
    return [*cards, approach]


def kit_files(manifest, root, scratch, attach):
    # The field release has a separately verified portable archive with both apps, replays and rebuild evidence.
    receipt_path = ROOT / "experiments/EXP-0025-tableforge-project-lineage/evidence/reviewer-handoff.json"
    receipt = json.loads(receipt_path.read_bytes())
    if receipt["review_freeze"] == manifest["freeze"]:
        result = []
        for kind, label in (("pdf", "Illustrated review guide"), ("zip", "Both offline apps, replays and source evidence")):
            record = receipt["files"][kind]
            path = public_file(root, "reviewer-files/" + Path(record["path"]).name)
            if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError("The portable review file differs from its frozen receipt.")
            result.append(attach(label, path))
        return result
    result = []
    for side in manifest["order"]:
        kit = manifest["kits"][side]
        entries = [kit["entry"]] + ([kit["replay_entry"]] if kit.get("replay_entry") else [])
        prefixes = [Path(side), Path("changed") / side]
        for name, prefix in zip(entries, prefixes):
            if not public_file(root, name).relative_to(root).is_relative_to(prefix):
                raise ValueError("A kit entry points outside its anonymous submission.")
        dest = scratch / f"Kit-{side}.zip"
        with ZipFile(dest, "w", compression=ZIP_DEFLATED) as archive:
            def add(name, data):
                # Stable bytes let an interrupted upload address the same evidence on retry.
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
            add("Start.txt", ("Extract this archive. Open these pages in your browser:\n" + "\n".join(entries)).encode())
            for prefix in prefixes[:len(entries)]:
                for file in sorted((root / prefix).rglob("*")):
                    if file.is_symlink():
                        raise ValueError("A portable kit cannot include a symbolic link.")
                    if file.is_file():
                        member = file.relative_to(root).as_posix()
                        add(member, public_file(root, member).read_bytes())
        result.append(attach(f"Kit {side} offline app and source files", dest))
    return result


def kit_cards(manifest, root, scratch, attach):
    if sorted(manifest["order"]) != ["A", "B"] or set(manifest["kits"]) != {"A", "B"}:
        raise ValueError("Expected two frozen, anonymous kits.")
    evidence = kit_files(manifest, root, scratch, attach)
    cards = []
    for side in manifest["order"]:
        for i, task in enumerate(manifest["tasks"]):
            cards.append(choose(f"task-{side}-{i}", f"Did kit {side} pass task {i + 1}?",
                                "Open the offline apps and use the submitted and changed inputs. Leave the question open if you have not tried it.",
                                {"pass": "Pass", "fail": "Fail", "unclear": "Unclear"}, evidence))
            cards[-1]["summary"] = task["prompt"]
            if "GM" in task["prompt"]:
                cards[-1]["glossary"] = {"GM": "Game master."}
        why = "Judge whether this kit is fit for use after trying its tasks."
        if side == manifest["order"][0]:
            why += " Use the optional note for interventions or repairs (up to 2,000 characters)."
        cards.append(choose("fitness-" + side, f"How well does kit {side} fit the intended use?", why,
                            {"fit": "Fit", "fit_with_revisions": "Fit with revisions", "not_fit": "Not fit"},
                            evidence, note_limit=2000 if side == manifest["order"][0] else 0))
    cards.append(choose("preference", "Which kit do you prefer after testing both?",
                        "This records your overall preference. Add an optional reason of up to 4,000 characters.", PICKS, evidence, note_limit=4000))
    return cards


def make_cards(study, manifest, root, scratch, attach):
    if study == "screen":
        return screen_cards(manifest, root, attach)
    if study == "films":
        return film_cards(manifest, root, attach)
    return kit_cards(manifest, root, scratch, attach)


def payload(study, manifest, answers):
    def value(key):
        return answers[key]["value"]

    def note(key):
        return answers[key].get("note") or ""

    body = {"freeze": manifest["freeze"]}
    if study == "screen":
        body["ballot"] = {pair["id"]: {"choice": value(f"pair-{i}"), "again": answers[f"pair-{i}"].get("repeat_test", False),
                                      "note": note(f"pair-{i}")} for i, pair in enumerate(manifest["cases"])}
    elif study == "films":
        body.update(usability={s: value("usability-" + s) for s in "AB"}, preference=value("preference"),
                    approach=value("approach"), note=note("preference"))
    else:
        body.update(tasks={s: {t["id"]: value(f"task-{s}-{i}") for i, t in enumerate(manifest["tasks"])} for s in "AB"},
                    fitness={s: value("fitness-" + s) for s in "AB"}, preference=value("preference"),
                    interventions="\n".join(n for s in manifest["order"] if (n := note("fitness-" + s))), note=note("preference"))
    return body
