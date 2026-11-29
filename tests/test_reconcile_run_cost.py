"""Tests for the run-cost reconciliation logic."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from reconcile_run_cost import reconcile  # noqa: E402


class ReconcileTests(unittest.TestCase):
    def test_overhead_apportioned_by_duration(self) -> None:
        runs = [
            {"run_id": "RUN-0017-001", "amount": 0.10, "duration_seconds": 30.0},
            {"run_id": "RUN-0017-002", "amount": 0.30, "duration_seconds": 90.0},
        ]
        # Session cost 1.00; compute total 0.40; overhead 0.60 split 25%/75% by duration.
        result = reconcile(runs, 1.00)
        self.assertAlmostEqual(0.10 + 0.15, result[0]["reconciled_amount"])
        self.assertAlmostEqual(0.30 + 0.45, result[1]["reconciled_amount"])

    def test_reconciled_sums_to_session_cost(self) -> None:
        runs = [
            {"run_id": "a", "amount": 0.11, "duration_seconds": 12.0},
            {"run_id": "b", "amount": 0.22, "duration_seconds": 33.0},
            {"run_id": "c", "amount": 0.05, "duration_seconds": 5.0},
        ]
        result = reconcile(runs, 2.50)
        self.assertAlmostEqual(2.50, sum(r["reconciled_amount"] for r in result), places=2)

    def test_no_durations_splits_evenly(self) -> None:
        runs = [
            {"run_id": "a", "amount": None, "duration_seconds": None},
            {"run_id": "b", "amount": None, "duration_seconds": None},
        ]
        result = reconcile(runs, 1.00)
        self.assertAlmostEqual(0.50, result[0]["reconciled_amount"])
        self.assertAlmostEqual(0.50, result[1]["reconciled_amount"])

    def test_zero_overhead_keeps_compute(self) -> None:
        runs = [{"run_id": "a", "amount": 0.40, "duration_seconds": 40.0}]
        result = reconcile(runs, 0.40)
        self.assertAlmostEqual(0.40, result[0]["reconciled_amount"])
        self.assertAlmostEqual(0.0, result[0]["overhead_share"])


if __name__ == "__main__":
    unittest.main()
