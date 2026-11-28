"""Tests for Finding Ledger and convergence metrics (0.2.1 S3-S5, #48)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from spec_eval.service.settings import ServiceSettings
from spec_eval.service.store.repositories import FindingLedgerRepository
from spec_eval.service.store.sqlite_store import SqliteStore
from spec_eval.service.pipeline.convergence import compute_convergence


class FindingLedgerRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.store = SqliteStore(self.settings)
        self.ledger = FindingLedgerRepository(self.store)

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_upsert_new_finding_creates_active_entry(self):
        self.ledger.upsert_finding(
            finding_id="SEM-abc123",
            func_id="01-01-01",
            criterion_id="CORRECTNESS-SOURCE-SUPPORT",
            severity="Major",
            message="test finding",
            run_id="run-1",
            executor="claude",
        )
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["finding_id"], "SEM-abc123")
        self.assertEqual(active[0]["status"], "active")
        self.assertEqual(active[0]["confirmation_count"], 1)
        self.assertEqual(json.loads(active[0]["executor_set"]), ["claude"])

    def test_upsert_existing_increments_confirmation(self):
        self.ledger.upsert_finding(
            finding_id="SEM-abc123", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f1",
            run_id="run-1", executor="claude",
        )
        self.ledger.upsert_finding(
            finding_id="SEM-abc123", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f1",
            run_id="run-2", executor="codex",
        )
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["confirmation_count"], 2)
        self.assertEqual(
            sorted(json.loads(active[0]["executor_set"])),
            ["claude", "codex"],
        )
        self.assertEqual(active[0]["last_confirmed_run_id"], "run-2")

    def test_mark_resolved_removes_absent_findings(self):
        self.ledger.upsert_finding(
            finding_id="SEM-keep", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="keep",
            run_id="run-1", executor="claude",
        )
        self.ledger.upsert_finding(
            finding_id="SEM-gone", func_id="01-01-01",
            criterion_id="C2", severity="Minor", message="gone",
            run_id="run-1", executor="claude",
        )
        resolved = self.ledger.mark_resolved(
            "01-01-01", {"SEM-keep"}, "run-2",
        )
        self.assertEqual(resolved, 1)
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["finding_id"], "SEM-keep")
        all_findings = self.ledger.get_all("01-01-01")
        resolved_entry = next(f for f in all_findings if f["finding_id"] == "SEM-gone")
        self.assertEqual(resolved_entry["status"], "resolved")

    def test_get_active_filters_by_func_id(self):
        self.ledger.upsert_finding(
            finding_id="SEM-a", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="a",
            run_id="r1", executor="claude",
        )
        self.ledger.upsert_finding(
            finding_id="SEM-b", func_id="05-01-02",
            criterion_id="C1", severity="Major", message="b",
            run_id="r1", executor="claude",
        )
        self.assertEqual(len(self.ledger.get_active("01-01-01")), 1)
        self.assertEqual(len(self.ledger.get_active("05-01-02")), 1)
        self.assertEqual(len(self.ledger.get_active("99-99-99")), 0)


class FindingDispositionTest(unittest.TestCase):
    """0.2.1 S4: model history dispositions applied to the Ledger."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.store = SqliteStore(self.settings)
        self.ledger = FindingLedgerRepository(self.store)
        self.ledger.upsert_finding(
            finding_id="SEM-abc123", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f1",
            run_id="run-1", executor="claude",
        )

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_refuted_moves_finding_out_of_active(self):
        applied = self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="refuted",
            run_id="run-2", basis="Evidence contradicts the claim.",
        )
        self.assertTrue(applied)
        self.assertEqual(self.ledger.get_active("01-01-01"), [])
        row = self.ledger.get_all("01-01-01")[0]
        self.assertEqual(row["status"], "refuted")
        history = json.loads(row["disposition_history"])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["run_id"], "run-2")
        self.assertEqual(history[0]["action"], "refuted")
        self.assertIn("basis", history[0])

    def test_superseded_and_out_of_scope_exit_too(self):
        self.ledger.upsert_finding(
            finding_id="SEM-old", func_id="01-01-01",
            criterion_id="C2", severity="Minor", message="old",
            run_id="run-1", executor="claude",
        )
        self.ledger.apply_disposition(
            finding_id="SEM-old", action="superseded",
            run_id="run-2", basis="replaced by a stricter contract",
        )
        self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="out_of_scope",
            run_id="run-2", basis="not part of this FuncID",
        )
        statuses = {
            row["finding_id"]: row["status"]
            for row in self.ledger.get_all("01-01-01")
        }
        self.assertEqual(
            statuses, {"SEM-old": "superseded", "SEM-abc123": "out_of_scope"}
        )

    def test_confirmed_and_pending_only_record_audit(self):
        self.assertTrue(self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="confirmed",
            run_id="run-2", basis="re-found in this run",
        ))
        self.assertTrue(self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="pending",
            run_id="run-2", basis="deferred",
        ))
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(len(active), 1)
        history = json.loads(active[0]["disposition_history"])
        self.assertEqual(
            [entry["action"] for entry in history], ["confirmed", "pending"]
        )

    def test_same_run_action_is_idempotent(self):
        self.assertTrue(self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="refuted",
            run_id="run-2", basis="first",
        ))
        self.assertFalse(self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="refuted",
            run_id="run-2", basis="projection retry",
        ))
        row = self.ledger.get_all("01-01-01")[0]
        self.assertEqual(len(json.loads(row["disposition_history"])), 1)

    def test_unknown_finding_returns_false(self):
        self.assertFalse(self.ledger.apply_disposition(
            finding_id="SEM-missing", action="refuted",
            run_id="run-2", basis="n/a",
        ))

    def test_upsert_resurrects_refuted_finding(self):
        self.ledger.apply_disposition(
            finding_id="SEM-abc123", action="refuted",
            run_id="run-2", basis="contradicted",
        )
        # A later run re-discovers the defect: the row returns to active.
        self.ledger.upsert_finding(
            finding_id="SEM-abc123", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f1",
            run_id="run-3", executor="codex",
        )
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["confirmation_count"], 2)

    def test_upsert_same_run_does_not_double_count(self):
        # Projection retries re-run the same selected run.
        self.ledger.upsert_finding(
            finding_id="SEM-abc123", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f1",
            run_id="run-1", executor="claude",
        )
        active = self.ledger.get_active("01-01-01")
        self.assertEqual(active[0]["confirmation_count"], 1)
        self.assertEqual(active[0]["last_confirmed_run_id"], "run-1")


class ConvergenceMetricsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.store = SqliteStore(self.settings)
        self.ledger = FindingLedgerRepository(self.store)

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_empty_ledger_is_volatile(self):
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-1",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="abc123",
        )
        self.assertEqual(result["convergence_level"], "volatile")
        self.assertEqual(result["finding_summary"]["active"], 0)

    def test_single_run_is_volatile(self):
        self.ledger.upsert_finding(
            finding_id="SEM-1", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f",
            run_id="run-1", executor="claude",
        )
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-1",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="abc123",
        )
        self.assertEqual(result["convergence_level"], "volatile")
        self.assertEqual(result["finding_summary"]["active"], 1)
        self.assertEqual(result["finding_summary"]["new_this_run"], 1)

    def test_multi_run_converging(self):
        for run in ("run-1", "run-2"):
            self.ledger.upsert_finding(
                finding_id="SEM-1", func_id="01-01-01",
                criterion_id="C1", severity="Major", message="f",
                run_id=run, executor="claude",
            )
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-2",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="abc123",
        )
        self.assertEqual(result["convergence_level"], "converging")

    def test_stable_after_three_confirmations_low_change(self):
        for run in ("run-1", "run-2", "run-3"):
            self.ledger.upsert_finding(
                finding_id="SEM-1", func_id="01-01-01",
                criterion_id="C1", severity="Major", message="f",
                run_id=run, executor="claude",
            )
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-4",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="abc123",
        )
        self.assertEqual(result["convergence_level"], "stable")
        self.assertEqual(result["finding_summary"]["new_this_run"], 0)

    def test_epoch_includes_revision_and_rubric(self):
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-1",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="d91b4e4",
        )
        self.assertIn("d91b4e4", result["epoch"])
        self.assertIn("0.3.0", result["epoch"])

    def test_disposition_exits_are_counted(self):
        self.ledger.upsert_finding(
            finding_id="SEM-1", func_id="01-01-01",
            criterion_id="C1", severity="Major", message="f",
            run_id="run-1", executor="claude",
        )
        self.ledger.upsert_finding(
            finding_id="SEM-2", func_id="01-01-01",
            criterion_id="C1", severity="Minor", message="g",
            run_id="run-1", executor="claude",
        )
        self.ledger.apply_disposition(
            finding_id="SEM-2", action="refuted",
            run_id="run-2", basis="contradicted",
        )
        result = compute_convergence(
            self.store, func_id="01-01-01", run_id="run-2",
            evaluator_version="0.2.1", rubric_version="0.3.0",
            source_revision="abc123",
        )
        self.assertEqual(result["finding_summary"]["active"], 1)
        self.assertEqual(result["finding_summary"]["refuted"], 1)


if __name__ == "__main__":
    unittest.main()
