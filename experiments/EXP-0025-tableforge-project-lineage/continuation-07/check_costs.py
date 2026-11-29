"""Independent accounting for the offline TableForge cost review."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path


def load_json(path):
    return json.loads(path.read_bytes())


def equal_json(actual, expected):
    """JSON's boolean and numeric types must stay distinct for zero and null."""
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def id_list(actual, expected):
    return (
        isinstance(actual, list)
        and all(isinstance(item, str) for item in actual)
        and sorted(actual) == sorted(expected)
    )


def route_decision(routes):
    left, right = routes
    left_id, a = left
    right_id, b = right
    x, y = a["known_cents"], b["known_cents"]
    if not a["unpriced_charge_ids"] and not b["unpriced_charge_ids"]:
        if x == y:
            return {"kind": "tie", "winner_route": None, "gap_cents": 0}
        return {
            "kind": "exact",
            "winner_route": left_id if x < y else right_id,
            "gap_cents": abs(x - y),
        }
    if not a["unpriced_charge_ids"] and x < y:
        return {"kind": "bounded", "winner_route": left_id, "gap_cents": None}
    if not b["unpriced_charge_ids"] and y < x:
        return {"kind": "bounded", "winner_route": right_id, "gap_cents": None}
    return {"kind": "indeterminate", "winner_route": None, "gap_cents": None}


def expected(pack):
    packet = load_json(pack / "packet.json")
    asset = packet["asset"]
    assert (
        sha256((pack / asset["art_file"]).read_bytes()).hexdigest()
        == asset["art_sha256"]
    )
    attempts = {
        a["id"]: a
        for a in packet["attempts"]
        if (a["asset_id"], a["revision"]) == (asset["id"], asset["revision"])
    }
    sources = {}
    entries = defaultdict(list)
    for filename in packet["receipt_files"]:
        receipt = load_json(pack / filename)
        if receipt["attempt_id"] in attempts:
            assert receipt["id"] not in sources
            sources[receipt["id"]] = {"file": filename, "data": receipt}
            entries[receipt["attempt_id"]].append(receipt)
    routes = {}
    for route in packet["routes"]:
        target = {
            "known_cents": 0,
            "accepted_cents": 0,
            "rejected_cents": 0,
            "unpriced_charge_ids": [],
            "attempts": {},
        }
        for key, item in attempts.items():
            if item["route_id"] != route["id"]:
                continue
            charges = defaultdict(set)
            for record in entries[key]:
                value = record["cents"]
                if value is not None:
                    assert type(value) is int
                charges[record["charge_id"]].add(value)
            subtotal = 0
            for charge, observations in charges.items():
                priced = observations - {None}
                assert len(priced) <= 1, (
                    "Conflicting priced observations in the source fixture"
                )
                if priced:
                    subtotal += priced.pop()
                else:
                    target["unpriced_charge_ids"].append(charge)
            target["known_cents"] += subtotal
            target[item["outcome"] + "_cents"] += subtotal
            target["attempts"][key] = {
                "outcome": item["outcome"],
                "retry_of": item["retry_of"],
                "known_cents": subtotal,
                "charge_ids": sorted(charges),
                "receipt_ids": sorted(r["id"] for r in entries[key]),
            }
        target["unpriced_charge_ids"].sort()
        routes[route["id"]] = target
    assert len(routes) == 2
    summary = {
        "asset_id": asset["id"],
        "revision": asset["revision"],
        "art_sha256": asset["art_sha256"],
        "routes": routes,
        "decision": route_decision(list(routes.items())),
    }
    return {
        "summary": summary,
        "asset": asset,
        "attempts": attempts,
        "receipts": sources,
        "route_names": {r["id"]: r["name"] for r in packet["routes"]},
    }


def has_fields(actual, reference, fields):
    return isinstance(actual, dict) and all(
        k in actual and equal_json(actual[k], reference[k]) for k in fields
    )


def grade_report(actual, truth):
    reference = truth["summary"]
    actual = actual if isinstance(actual, dict) else {}
    shown = actual.get("routes")
    groups_ok = isinstance(shown, dict) and set(shown) == set(reference["routes"])
    grades = {
        "identity": has_fields(
            actual, reference, ("asset_id", "revision", "art_sha256")
        ),
        "attempts": groups_ok,
        "charges": groups_ok,
        "amounts": groups_ok,
        "outcomes": groups_ok,
        "missing": groups_ok,
        "decision": has_fields(
            actual.get("decision"),
            reference["decision"],
            ("kind", "winner_route", "gap_cents"),
        ),
    }
    if not groups_ok:
        return grades
    for key, want in reference["routes"].items():
        row = shown[key] if isinstance(shown[key], dict) else {}
        grades["outcomes"] &= has_fields(
            row, want, ("known_cents", "accepted_cents", "rejected_cents")
        )
        grades["missing"] &= id_list(
            row.get("unpriced_charge_ids"), want["unpriced_charge_ids"]
        )
        attempts = row.get("attempts")
        if not isinstance(attempts, dict) or set(attempts) != set(want["attempts"]):
            grades["attempts"] = grades["charges"] = grades["amounts"] = False
            continue
        for ident, expected_row in want["attempts"].items():
            item = attempts[ident] if isinstance(attempts[ident], dict) else {}
            grades["attempts"] &= has_fields(
                item, expected_row, ("outcome", "retry_of")
            )
            grades["amounts"] &= has_fields(item, expected_row, ("known_cents",))
            grades["charges"] &= all(
                id_list(item.get(field), expected_row[field])
                for field in ("charge_ids", "receipt_ids")
            )
    return grades


def inspect_report(folder, truth):
    path = Path(folder) / "comparison.json"
    report, error, digest = None, None, None
    if path.is_file():
        payload = path.read_bytes()
        digest = sha256(payload).hexdigest()
        try:
            report = json.loads(payload)
        except (UnicodeError, ValueError) as exc:
            error = str(exc)
    else:
        error = "comparison.json missing"
    return {
        "grades": grade_report(report, truth),
        "report": report,
        "sha256": digest,
        "error": error,
    }
