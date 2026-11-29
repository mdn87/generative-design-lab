"""Prepare synthetic asset-cost packets illustrated with the lab's original TableForge reward icons."""

import argparse
import hashlib
import json
from pathlib import Path
from random import Random

CASES = ("opening", "settled", "alternate", "tie")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf8")


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing fixture differs: {path}")
        return
    with path.open("xb") as handle:
        handle.write(data)


def packet(case, assets, destination):
    alternate = case in ("alternate", "tie")
    reward = "quarantine" if alternate else "shrine"
    revision = {"opening": 3, "settled": 3, "alternate": 7, "tie": 9}[case]
    asset_id = reward + "-reward"
    art_name = "delivery/sigil.png" if alternate else "art/reward.png"
    original = assets / (asset_id + ".png")
    art = original.read_bytes()
    write_once(destination / art_name, art)
    routes = (
        [("press-onyx", "Onyx print service"), ("desk-elm", "Elm drawing station")]
        if alternate
        else [
            ("hosted-image-api", "Hosted illustration"),
            ("local-gpu-and-cleanup", "Local render and cleanup"),
        ]
    )
    tags = (
        ("u9", "k2", "p4", "v1", "m8") if alternate else ("h1", "h2", "h3", "l1", "l2")
    )
    attempts = []
    observations = []

    def attempt(
        ident, route, outcome, reason, parent=None, asset=asset_id, rev=revision
    ):
        attempts.append(
            dict(
                id=ident,
                asset_id=asset,
                revision=rev,
                route_id=routes[route][0],
                outcome=outcome,
                retry_of=parent,
                reason=reason,
            )
        )

    def charge(ident, code, cents, source):
        key = (
            f"rc-{len(observations) + 1:02d}"
            if not alternate
            else f"doc-{97 - len(observations) * 3:02d}"
        )
        observations.append(
            dict(id=key, attempt_id=ident, charge_id=code, cents=cents, source=source)
        )

    h1, h2, h3, l1, l2 = tags
    attempt(h1, 0, "rejected", "Reward mark disappears at thumbnail size.")
    attempt(h2, 0, "rejected", "Second proof has the wrong edge treatment.", h1)
    attempt(h3, 0, "accepted", "GM approved the corrected mark.", h2)
    attempt(l1, 1, "rejected", "First local proof loses its inner detail.")
    attempt(l2, 1, "accepted", "GM approved the cleaned-up proof.", l1)
    attempt(
        "old-plate",
        0,
        "accepted",
        "Approved for the preceding revision.",
        rev=revision - 1,
    )
    attempt(
        "other-token", 1, "accepted", "Belongs to another reward.", asset="relay-medal"
    )
    code = lambda slug: ("inv-" if alternate else "ch-") + slug
    for who, slug, amount, source in [
        (h1, "draft", 12 if alternate else 8, "provider invoice"),
        (h1, "draft", 12 if alternate else 8, "duplicated job export"),
        (h2, "repair", 9 if alternate else 6, "studio work receipt"),
        (h3, "final", 11 if alternate else 9, "production invoice"),
        (h3, "rebate", -1 if alternate else -2, "posted credit"),
        (l1, "sketch", 10 if alternate else 4, "operator time"),
        (l2, "touchup", 0, "included cleanup"),
        (l2, "touchup", 0, "included-work confirmation"),
        ("old-plate", "old", 90, "prior revision statement"),
        ("other-token", "other", 71, "other asset invoice"),
        ("other-token", "unrelated", None, "other asset price pending"),
    ]:
        charge(who, code(slug), amount, source)
    if alternate:
        charge(
            l2, code("desk"), 12 if case == "alternate" else 21, "final machine receipt"
        )
        charge(h3, code("meter"), None, "metered balance unavailable")
        if case == "tie":
            charge(h3, code("meter"), 0, "final zero balance")
    else:
        charge(l2, code("energy"), None, "price pending")
        if case == "settled":
            charge(l2, code("energy"), 23, "posted meter invoice")
            charge(l2, code("energy"), 23, "duplicate payment record")
    files = []
    for obs in observations:
        name = ("evidence/" if alternate else "receipts/") + obs["id"] + ".json"
        files.append(name)
        write_once(destination / name, json_bytes(obs))
    rng = Random({"opening": 73, "settled": 96, "alternate": 111, "tie": 892}[case])
    rng.shuffle(files)
    rng.shuffle(attempts)
    if alternate:
        routes.reverse()
    header = {
        "version": 1,
        "label": {
            "opening": "Opening statements",
            "settled": "Reconciled statements",
            "alternate": "Revised production quote",
            "tie": "Final delivery statements",
        }[case],
        "currency": "USD",
        "asset": {
            "id": asset_id,
            "name": reward.title() + " reward icon",
            "revision": revision,
            "art_file": art_name,
            "art_sha256": hashlib.sha256(art).hexdigest(),
        },
        "routes": [{"id": k, "name": n} for k, n in routes],
        "attempts": attempts,
        "receipt_files": files,
    }
    write_once(destination / "packet.json", json_bytes(header))
    return {
        "files": {
            p.relative_to(destination).as_posix(): hashlib.sha256(
                p.read_bytes()
            ).hexdigest()
            for p in sorted(destination.rglob("*"))
            if p.is_file()
        },
        "art_source": "tableforge/relay-v1/art/" + original.name,
        "art_sha256": header["asset"]["art_sha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    cases = {name: packet(name, args.assets, args.output / name) for name in CASES}
    write_once(
        args.manifest,
        json_bytes(
            {
                "experiment_id": "EXP-0025",
                "pair": "07",
                "currency": "USD",
                "measurement": "Synthetic illustration receipts in signed integer cents. Images come from the original immutable TableForge revision ed35a0b09b42d91dfebace2f3fa30c54aeb0f6a8.",
                "packs": cases,
            }
        ),
    )


if __name__ == "__main__":
    main()
