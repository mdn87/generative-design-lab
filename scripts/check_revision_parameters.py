#!/usr/bin/env python3
"""Compare a revision with pinned family parameters; this is not geometry QA."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


def operations(spec):
    result = {}
    for item in spec["timeline"]:
        if item["id"] in result:
            raise ValueError("Duplicate operation ID: " + item["id"])
        result[item["id"]] = item
    return result


def bound_value(ops, binding):
    return ops[binding["operation_id"]][binding["field"]]


def check_parameters(family, baseline, candidate):
    original = operations(baseline)
    revision = operations(candidate)
    checks = []

    def add(name, expected, actual, passed):
        checks.append({"name": name, "expected": expected, "actual": actual, "passed": passed})

    for lock in family["locks"]:
        for binding in lock["bindings"]:
            expected = bound_value(original, binding)
            actual = bound_value(revision, binding)
            name = f"lock:{lock['logical_id']}:{binding['operation_id']}.{binding['field']}"
            add(name, expected, actual, actual == expected)
    for parameter in family["parameters"]:
        logical_id = parameter["logical_id"]
        # Freeze the intended baseline. Never derive the expectation from the
        # candidate: that would silently legitimize the seeded count defect.
        expected = family["baseline"]["values"][logical_id]
        if bound_value(original, parameter["binding"]) != expected:
            raise ValueError("Family baseline disagrees with pinned spec: " + logical_id)
        actual = bound_value(revision, parameter["binding"])
        valid_type = type(actual) is int if parameter["domain"]["kind"] == "int" else type(actual) in (int, float)
        add("parameter:" + logical_id, expected, actual, valid_type and actual == expected)
    for constraint in family["printability_bindings"]:
        minimum = family["manufacturing"][constraint["requirement"]]
        if type(minimum) not in (int, float) or not math.isfinite(minimum) or minimum <= 0:
            raise ValueError("Invalid family manufacturing minimum")
        actual = bound_value(revision, constraint["binding"])
        passed = type(actual) in (int, float) and math.isfinite(actual) and actual >= minimum
        add("printability:" + constraint["check_id"], {"minimum_mm": minimum}, actual, passed)
    if not checks:
        raise ValueError("Family supplied no parameter checks")
    return {"scope": "declared_parameters_only", "passed": all(c["passed"] for c in checks),
            "checks": checks,
            "limitations": ["No Fusion replay, topology, measured wall thickness, visual verdict or print validation is inferred."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", type=Path, required=True)
    parser.add_argument("--family-sha256", required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    try:
        family_bytes = args.family.read_bytes()
        baseline_bytes = args.baseline.read_bytes()
        candidate_bytes = args.candidate.read_bytes()
        if hashlib.sha256(family_bytes).hexdigest() != args.family_sha256:
            raise ValueError("Family SHA-256 does not match the frozen reference")
        family = json.loads(family_bytes)
        if hashlib.sha256(baseline_bytes).hexdigest() != family["template_spec"]["sha256"]:
            raise ValueError("Baseline SHA-256 does not match family.template_spec")
        report = check_parameters(family, json.loads(baseline_bytes), json.loads(candidate_bytes))
        report["candidate_sha256"] = hashlib.sha256(candidate_bytes).hexdigest()
        report["baseline_sha256"] = hashlib.sha256(baseline_bytes).hexdigest()
        report["family_sha256"] = args.family_sha256
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
