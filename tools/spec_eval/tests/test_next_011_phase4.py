"""Host unit tests for the Phase 4 stages (TASK-011-07 / TASK-011-08).

* report_stage: orchestration (argv + outputs + failure) via a fake runner; the
  real determinism of score/stability/report is already covered by the
  test_next_008_* suite.
* archive_stage: REAL atomic write + SHA-256 manifest + idempotency.
* site_history_stage: REAL snapshot + automated-namespace isolation (confirmed
  review/history bytes unchanged).
* aggregation_stage + driver: orchestration via FakeExecutor/FakeScriptRunner,
  ending in COMPLETED with an archive.

    python3 -m unittest spec_eval.tests.test_next_011_phase4 -v
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from spec_eval.service.domain import states as S
from spec_eval.service.domain.models import Attempt, CreateJobCommand, Job, make_job_id, default_progress
from spec_eval.service.executors import contract as C
from spec_eval.service.pipeline import aggregation_stage, archive_stage, projector, report_stage, site_history_stage
from spec_eval.service.pipeline.context import RunContext
from spec_eval.service.pipeline.semantic_stage import run_job_pipeline
from spec_eval.service.settings import ServiceSettings
from spec_eval.service.store.repositories import (
    ArtifactRepository,
    AttemptRepository,
    DependencySnapshotRepository,
    EvaluationReportRepository,
    EventRepository,
    FindingLedgerRepository,
    FunctionReportHeadRepository,
    JobRepository,
    ProjectionRepository,
    RefreshTargetRepository,
    ReportDeltaRepository,
)
from spec_eval.service.store.sqlite_store import SqliteStore, utc_now
from spec_eval.service.workspace.models import EvaluationWorkspace

EVALUATOR_VERSION = "skill:ohos-design-arkui-spec-evaluator@0.3.0"


def _policy_judgments() -> list[dict]:
    from spec_eval.kernel.normalize import OUTCOME_POLICY_BASIS_CRITERIA
    return [
        {
            "criterion_id": criterion_id,
            "content_status": "PRESENT",
            "evidence_status": "VERIFIED",
            "conflict_scope": "NONE",
            "reason": "Synthetic content and evidence are complete.",
        }
        for criterion_id in OUTCOME_POLICY_BASIS_CRITERIA
    ]


# --- fakes ------------------------------------------------------------------

class _FakeExecutor:
    """Handles observation work items and the aggregation:final item."""

    def __init__(self, *, fail_aggregation: bool = False) -> None:
        self.fail_aggregation = fail_aggregation
        self.calls: list[str] = []
        self.works: list[C.WorkItemInput] = []

    def is_available(self) -> bool:
        return True

    def describe(self) -> dict:
        return {"type": "fake"}

    def execute(self, work: C.WorkItemInput, emit, cancel=None) -> C.ExecutionResult:
        self.calls.append(work.work_item_id)
        self.works.append(work)
        emit(C.ExecutionEvent(kind="command", message="fake"))
        if work.work_item_id == "aggregation:final" and self.fail_aggregation:
            return C.ExecutionResult(status=C.STATUS_FAILED, error="injected aggregation failure")
        body = (
            {
                "cross_feat_contracts_reviewed": True,
                "contradiction_bases": [],
                "defect_ownership": [],
                "outcome_policy_bases": _policy_judgments(),
                "criterion_results": [],
                "notes": [],
            }
            if work.work_item_id == "aggregation:final"
            else {
                "evidence_declarations": [],
                "claim_reviews": [],
                "observations": [],
                "open_questions": [],
                "notes": [],
            }
        )
        Path(work.executor_result_path).parent.mkdir(parents=True, exist_ok=True)
        Path(work.executor_result_path).write_text(
            json.dumps({
                "schema_version": 2,
                "work_item_id": work.work_item_id,
                "status": "completed",
                "observation_json": json.dumps(body),
                "notes": [],
                "error": None,
            }),
            encoding="utf-8",
        )
        return C.ExecutionResult(
            status=C.STATUS_COMPLETED,
            exit_code=0,
            executor_result_path=work.executor_result_path,
            observation=body,
        )


class _FakeScriptRunner:
    """Handles skill scripts AND spec_eval score/stability/report argv."""

    def __init__(self, work_items: list[dict]) -> None:
        self.work_items = list(work_items)
        self.calls: list[list[str]] = []

    def __call__(self, argv, *, cwd, timeout):
        self.calls.append(list(argv))
        joined = " ".join(argv)
        if "initialize_staged_run.py" in joined:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if "show_next_work_item.py" in joined:
            if self.work_items:
                item = self.work_items.pop(0)
                return subprocess.CompletedProcess(argv, 0, json.dumps({"work_item": item}), "")
            return subprocess.CompletedProcess(argv, 0, json.dumps({"next_action": "done"}), "")
        if "validate_staged_run.py" in joined:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if "assemble_semantic_result.py" in joined:
            # write the semantic-result.json the assembler would produce
            run_dir = _argv_value(argv, "--run-dir")
            if run_dir:
                aggregation = json.loads(
                    Path(run_dir, "aggregation.json").read_text(encoding="utf-8")
                )
                Path(run_dir, "semantic-result.json").write_text(
                    json.dumps({
                        "func_id": aggregation["func_id"],
                        "source_revision": aggregation["source_revision"],
                        "run_id": aggregation["run_id"],
                    }),
                    encoding="utf-8",
                )
            return subprocess.CompletedProcess(argv, 0, "", "")
        # spec_eval score/stability/report: write dummy outputs to --*/write paths
        for flag in ("--write", "--analysis-write", "--json-write", "--markdown-write"):
            value = _argv_value(argv, flag)
            if value:
                Path(value).parent.mkdir(parents=True, exist_ok=True)
                content = b"{}\n" if value.endswith(".json") else b"# report\n"
                Path(value).write_bytes(content)
        return subprocess.CompletedProcess(argv, 0, "", "")


def _argv_value(argv: list[str], flag: str) -> str | None:
    for i, token in enumerate(argv):
        if token == flag and i + 1 < len(argv):
            return argv[i + 1]
    return None


def _make_job(job_id: str = "p" * 40, func_id: str = "04-01-01", run_count: int = 1) -> Job:
    now = utc_now()
    return Job(
        job_id=job_id, func_id=func_id, source_revision="rev-" + func_id,
        run_count=run_count, selected_run_ids=(), status=S.COMPLETED,
        stage=S.STAGE_PROJECTION,
        progress=default_progress(S.COMPLETED), executor_config={},
        protocol_version="0.1.0", evaluator_version=EVALUATOR_VERSION,
        created_at=now, updated_at=now,
    )


# --- report_stage -----------------------------------------------------------

class ReportStageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.store = SqliteStore(self.settings)
        job = JobRepository(self.store).create_job(
            CreateJobCommand(func_id="04-01-01", source_revision="rev", run_count=1, job_id="p" * 40),
            evaluator_version=EVALUATOR_VERSION,
        )
        self.ctx = RunContext.for_run(
            self.settings, job_id=job.job_id, func_id=job.func_id,
            source_revision=job.source_revision, run_id="run-1", evaluator_version=EVALUATOR_VERSION,
        )
        self.ctx.input_dir.mkdir(parents=True, exist_ok=True)
        identity = {"func_id": self.ctx.func_id, "source_revision": self.ctx.source_revision}
        (self.ctx.input_dir / "static-result.json").write_text(
            json.dumps(identity), encoding="utf-8"
        )
        (self.ctx.input_dir / "evidence-manifest.json").write_text(
            json.dumps(identity), encoding="utf-8"
        )
        self.semantic_result = self.ctx.run_dir / "semantic-result.json"
        self.semantic_result.parent.mkdir(parents=True, exist_ok=True)
        self.semantic_result.write_text(
            json.dumps({**identity, "run_id": "run-1"}), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_orchestrates_score_stability_report(self) -> None:
        runner = _FakeScriptRunner([])
        outputs = report_stage.run_report(
            self.ctx, semantic_results={"run-1": self.semantic_result},
            selected_run_id="run-1", runner=runner,
        )
        for key in ("score", "analysis", "stability", "report_json", "report_md"):
            self.assertTrue(outputs[key].is_file(), key)
        stability = json.loads(outputs["stability"].read_text(encoding="utf-8"))
        self.assertEqual(stability["status"], "insufficient_runs")
        self.assertFalse(any(" stability " in f" {' '.join(call)} " for call in runner.calls))

    def test_three_runs_use_strict_stability_command(self) -> None:
        semantic_results = {"run-1": self.semantic_result}
        identity = {"func_id": self.ctx.func_id, "source_revision": self.ctx.source_revision}
        for run_id in ("run-2", "run-3"):
            path = self.ctx.run_dir.parent / run_id / "semantic-result.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({**identity, "run_id": run_id}), encoding="utf-8")
            semantic_results[run_id] = path
        runner = _FakeScriptRunner([])
        report_stage.run_report(
            self.ctx,
            semantic_results=semantic_results,
            selected_run_id="run-1",
            runner=runner,
        )
        self.assertTrue(any(" stability " in f" {' '.join(call)} " for call in runner.calls))

    def test_unknown_selected_run_raises(self) -> None:
        with self.assertRaises(report_stage.ReportStageError):
            report_stage.run_report(
                self.ctx, semantic_results={"run-1": self.semantic_result},
                selected_run_id="run-9", runner=_FakeScriptRunner([]),
            )

    def test_command_failure_propagates(self) -> None:
        def failing_runner(argv, *, cwd, timeout):
            return subprocess.CompletedProcess(argv, 3, "", "boom")
        with self.assertRaises(report_stage.ReportStageError):
            report_stage.run_report(
                self.ctx, semantic_results={"run-1": self.semantic_result},
                selected_run_id="run-1", runner=failing_runner,
            )


# --- archive_stage (real) ---------------------------------------------------

class ArchiveStageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _artifacts(self, job_root: Path) -> tuple[dict[str, Path], dict[str, Path], Path]:
        sr = job_root / "semantic-result-run-1.json"
        sr.write_text('{"semantic": true}', encoding="utf-8")
        agg = {
            "score": job_root / "score-result.json",
            "analysis": job_root / "function-analysis.json",
            "stability": job_root / "stability-result.json",
            "report_json": job_root / "evaluation-report.json",
            "report_md": job_root / "function-report.md",
        }
        for p in agg.values():
            p.write_text('{"x":1}', encoding="utf-8") if p.suffix == ".json" else p.write_text("# md", encoding="utf-8")
        snapshot = job_root / "site-history-snapshot.json"
        snapshot.write_text('{"ns":"automated"}', encoding="utf-8")
        return {"run-1": sr}, agg, snapshot

    def test_manifest_has_sha256_and_atomic_publish(self) -> None:
        job = _make_job()
        job_root = self.settings.jobs_root / job.job_id
        job_root.mkdir(parents=True)
        sr, agg, snap = self._artifacts(job_root)
        aggregation_context = job_root / "aggregation-context.json"
        aggregation_context.write_text('{"schema_version":1}', encoding="utf-8")
        archive_dir = archive_stage.write_archive(
            self.settings, job, semantic_results=sr, aggregate_outputs=agg,
            run_ids=["run-1"], selected_run_id="run-1", site_snapshot_path=snap,
            aggregation_contexts={"run-1": aggregation_context},
        )
        self.assertTrue(archive_dir.is_dir())
        self.assertTrue((archive_dir / "aggregation-context-run-1.json").is_file())
        manifest = json.loads((archive_dir / "archive-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["namespace"], "automated")
        self.assertEqual(manifest["func_id"], job.func_id)
        # every recorded file has a valid sha256 + matching size
        for entry in manifest["files"]:
            self.assertTrue(entry["sha256"].startswith("sha256:"))
            data = (archive_dir / entry["path"]).read_bytes()
            self.assertEqual(entry["sha256"], "sha256:" + hashlib.sha256(data).hexdigest())
            self.assertEqual(entry["size"], len(data))
        # no temp dir left behind
        self.assertFalse(any(p.name.startswith(archive_dir.name + ".tmp") for p in archive_dir.parent.iterdir()))

    def test_confidence_result_archived_as_sibling(self) -> None:
        job = _make_job()
        job_root = self.settings.jobs_root / job.job_id
        job_root.mkdir(parents=True)
        sr, agg, snap = self._artifacts(job_root)
        confidence = job_root / "confidence-result.json"
        confidence.write_text('{"confidence_score": 80, "confidence_level": "HIGH"}', encoding="utf-8")
        archive_dir = archive_stage.write_archive(
            self.settings, job, semantic_results=sr, aggregate_outputs=agg,
            run_ids=["run-1"], selected_run_id="run-1", site_snapshot_path=snap,
            confidence_result_path=confidence,
        )
        archived = archive_dir / "confidence-result.json"
        self.assertTrue(archived.is_file())
        self.assertEqual(json.loads(archived.read_text(encoding="utf-8"))["confidence_score"], 80)
        manifest = json.loads((archive_dir / "archive-manifest.json").read_text(encoding="utf-8"))
        self.assertIn("confidence-result.json", [entry["path"] for entry in manifest["files"]])

    def test_missing_confidence_result_is_tolerated(self) -> None:
        job = _make_job()
        job_root = self.settings.jobs_root / job.job_id
        job_root.mkdir(parents=True)
        sr, agg, snap = self._artifacts(job_root)
        archive_dir = archive_stage.write_archive(
            self.settings, job, semantic_results=sr, aggregate_outputs=agg,
            run_ids=["run-1"], selected_run_id="run-1", site_snapshot_path=snap,
            confidence_result_path=job_root / "confidence-result.json",  # does not exist
        )
        self.assertFalse((archive_dir / "confidence-result.json").is_file())

    def test_re_archive_is_idempotent(self) -> None:
        job = _make_job()
        job_root = self.settings.jobs_root / job.job_id
        job_root.mkdir(parents=True)
        sr, agg, snap = self._artifacts(job_root)
        kwargs = dict(semantic_results=sr, aggregate_outputs=agg, run_ids=["run-1"],
                      selected_run_id="run-1", site_snapshot_path=snap)
        first = archive_stage.write_archive(self.settings, job, **kwargs)
        before = (first / "aggregate-score-score-result.json").read_bytes()
        agg["score"].write_text('{"x":2}', encoding="utf-8")
        second = archive_stage.write_archive(self.settings, job, **kwargs)
        self.assertEqual(first, second)
        self.assertTrue((first / "archive-manifest.json").is_file())
        self.assertEqual((first / "aggregate-score-score-result.json").read_bytes(), before)

    def test_namespace_is_under_archives_automated(self) -> None:
        job = _make_job()
        d = archive_stage.archive_dir_for(self.settings, job)
        self.assertEqual(d, self.settings.archives_root / job.source_revision / job.func_id / job.job_id)


# --- site_history_stage (real, isolation) -----------------------------------

class SiteHistoryStageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.confirmed_history = self.settings.specs_root / ".evaluator" / "site-evaluation-history.json"
        self.confirmed_hash_before = (
            hashlib.sha256(self.confirmed_history.read_bytes()).hexdigest()
            if self.confirmed_history.is_file() else None
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_snapshot_written_and_isolated(self) -> None:
        job = _make_job()
        aggregate_dir = self.settings.jobs_root / job.job_id / "aggregate"
        aggregate_dir.mkdir(parents=True)
        (aggregate_dir / "score-result.json").write_text('{"score": 80}', encoding="utf-8")
        (aggregate_dir / "evaluation-report.json").write_text(
            '{"findings": [{"finding_id": "SEM-x", "severity": "Major"}]}', encoding="utf-8"
        )
        snap = site_history_stage.write_site_history_snapshot(
            self.settings, job, aggregate_dir, selected_run_id="run-1", run_ids=["run-1"],
        )
        self.assertTrue(snap.is_file())
        doc = json.loads(snap.read_text(encoding="utf-8"))
        self.assertEqual(doc["namespace"], "automated")
        self.assertEqual(doc["finding_summary"]["total"], 1)
        # protocol 0.2.0 S3: the JSONL append moved to projection (projector);
        # verify append_automated_history separately
        site_history_stage.append_automated_history(self.settings, snap)
        auto_log = site_history_stage.automated_history_path(self.settings)
        self.assertTrue(auto_log.is_file())
        self.assertTrue(str(auto_log).startswith(str(self.settings.data_root)))
        # idempotency: second call does not duplicate
        self.assertFalse(site_history_stage.append_automated_history(self.settings, snap))
        lines = auto_log.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 1)
        # confirmed review/history file is byte-for-byte unchanged
        if self.confirmed_hash_before is not None:
            self.assertEqual(
                hashlib.sha256(self.confirmed_history.read_bytes()).hexdigest(),
                self.confirmed_hash_before,
            )


# --- aggregation_stage + driver (orchestration) -----------------------------

class _DriverTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = ServiceSettings.discover(data_root=Path(self.tmp.name))
        self.store = SqliteStore(self.settings)
        self.jobs = JobRepository(self.store)
        self.attempts = AttemptRepository(self.store)
        self.events = EventRepository(self.store)
        self.artifacts = ArtifactRepository(self.store)
        self.snapshots = DependencySnapshotRepository(self.store)
        self.job = self.jobs.create_job(
            CreateJobCommand(func_id="04-01-01", source_revision="rev", run_count=1, job_id="d" * 40),
            evaluator_version=EVALUATOR_VERSION,
        )
        self.ctx = RunContext.for_run(
            self.settings, job_id=self.job.job_id, func_id=self.job.func_id,
            source_revision=self.job.source_revision, run_id="run-1", evaluator_version=EVALUATOR_VERSION,
        )
        # pre-seed evidence so the real evidence build is skipped
        self.ctx.input_dir.mkdir(parents=True, exist_ok=True)
        evidence = {"func_id": self.job.func_id, "source_revision": self.job.source_revision}
        for name in ("function-context.json", "static-result.json", "evidence-manifest.json"):
            (self.ctx.input_dir / name).write_text(json.dumps(evidence), encoding="utf-8")
        self.ctx.run_dir.mkdir(parents=True, exist_ok=True)
        self._write_aggregation_template([])

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def _work_items(self) -> list[dict]:
        obs = self.ctx.run_dir.parent / "obs"
        obs.mkdir(parents=True, exist_ok=True)
        output_path = obs / "feature_Feat-01.json"
        item = {
            "id": "feature:Feat-01", "type": "feature", "feat_id": "Feat-01",
            "input_paths": [], "output_path": str(output_path),
            "expected_claim_ids": [], "required_checks": [],
        }
        output_path.write_text(
            json.dumps({
                "schema_version": 2,
                "evaluator_version": EVALUATOR_VERSION,
                "func_id": self.ctx.func_id,
                "source_revision": self.ctx.source_revision,
                "run_id": self.ctx.run_id,
                "observation_id": item["id"],
                "observation_type": item["type"],
                "status": "pending",
                "input_paths": [],
                "expected_claim_ids": [],
                "reviewed_claim_ids": [],
                "claim_reviews": [],
                "completed_checks": [],
                "observations": [],
                "open_questions": [],
                "notes": [],
            }),
            encoding="utf-8",
        )
        self._write_aggregation_template([item])
        return [item]

    def _write_aggregation_template(self, items: list[dict]) -> None:
        (self.ctx.run_dir / "work-items.json").write_text(
            json.dumps({"items": items}), encoding="utf-8"
        )
        (self.ctx.run_dir / "aggregation.json").write_text(
            json.dumps({
                "schema_version": 2,
                "evaluator_version": EVALUATOR_VERSION,
                "func_id": self.ctx.func_id,
                "source_revision": self.ctx.source_revision,
                "run_id": self.ctx.run_id,
                "status": "pending",
                "source_observation_ids": [],
                "cross_feat_contracts_reviewed": False,
                "contradiction_bases": [],
                "defect_ownership": [],
                "outcome_policy_bases": [],
                "criterion_results": [],
                "notes": [],
            }),
            encoding="utf-8",
        )


class AggregationStageTest(_DriverTestBase):
    def test_aggregation_input_embeds_only_context_and_phase_references(self) -> None:
        context_path = self.ctx.run_dir / "aggregation-context.json"
        context_path.write_text('{"schema_version":3}', encoding="utf-8")
        work = aggregation_stage._build_aggregation_input(
            self.ctx,
            context_path,
            ("CORRECTNESS-SOURCE-SUPPORT",),
        )
        references = work.prompt_extras["phase_references"]
        self.assertEqual(
            [reference["name"] for reference in references],
            ["aggregation-contract", "aggregation-guide"],
        )
        self.assertTrue(all(reference["content"] for reference in references))
        self.assertTrue(all(
            reference["content_hash"].startswith("sha256:")
            for reference in references
        ))
        self.assertEqual(work.prompt_extras["observation_profile"], "aggregation")
        self.assertEqual(
            work.prompt_extras["machine_contract"]["observation_profile"],
            "aggregation",
        )
        self.assertEqual(len(work.input_paths), 3)
        self.assertEqual(Path(work.input_paths[0]), context_path)
        self.assertFalse(any(
            Path(path).name in {
                "aggregation.json", "output-contract.json", "work-items.json",
                "semantic-template.json", "rubric.yaml", "aggregation-workflow.md",
                "criterion-guide.md", "staged-run-contract.md",
            }
            for path in work.input_paths
        ))
        resources = work.work_item["input_resources"]
        self.assertEqual(resources[0]["role"], "semantic_input")
        self.assertEqual(
            [resource.get("embedded", False) for resource in resources],
            [False, True, True],
        )

    def test_aggregation_input_includes_history_context_file(self) -> None:
        history_path = self.ctx.run_dir / "history-context.json"
        history_path.write_text(
            json.dumps({"active_findings": [], "pending_questions": []}),
            encoding="utf-8",
        )
        work = aggregation_stage._build_aggregation_input(
            self.ctx,
            None,
            (),
            history_context_path=history_path,
        )
        self.assertIn(str(history_path), work.input_paths)
        resources = work.work_item["input_resources"]
        history_rows = [
            resource for resource in resources
            if resource["role"] == "history_context"
        ]
        self.assertEqual(len(history_rows), 1)
        self.assertFalse(history_rows[0]["citable"])
        machine_contract = work.prompt_extras["machine_contract"]
        self.assertEqual(
            machine_contract["history_context_path"], str(history_path)
        )

    def test_run_aggregation_injects_ledger_history_and_sidecar(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        ledger = FindingLedgerRepository(self.store)
        prior_id = "SEM-" + "a" * 24
        ledger.upsert_finding(
            finding_id=prior_id, func_id=self.ctx.func_id,
            criterion_id="C1", severity="Major", message="prior finding",
            run_id="run-0", executor="codex",
        )
        executor = _FakeExecutor()
        outcome, _ = aggregation_stage.run_aggregation(
            self.ctx, executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, ledger=ledger, runner=_FakeScriptRunner([]),
        )
        self.assertEqual(outcome, C.STATUS_COMPLETED)
        history_path = self.ctx.run_dir / "history-context.json"
        self.assertTrue(history_path.is_file())
        history = json.loads(history_path.read_text(encoding="utf-8"))
        self.assertEqual(
            [row["finding_id"] for row in history["active_findings"]], [prior_id]
        )
        final_work = next(
            work for work in executor.works
            if work.work_item_id == "aggregation:final"
        )
        self.assertIn(str(history_path), final_work.input_paths)
        sidecar = self.ctx.run_dir / "history-dispositions.json"
        self.assertTrue(sidecar.is_file())
        self.assertEqual(json.loads(sidecar.read_text(encoding="utf-8")), [])
        event_types = [e.event_type for e in self.events.list_for_job(self.job.job_id)]
        self.assertIn("aggregation_history_context_injected", event_types)

    def test_run_aggregation_without_ledger_skips_history_injection(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        outcome, _ = aggregation_stage.run_aggregation(
            self.ctx, _FakeExecutor(), jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=_FakeScriptRunner([]),
        )
        self.assertEqual(outcome, C.STATUS_COMPLETED)
        self.assertFalse((self.ctx.run_dir / "history-context.json").is_file())

    def test_observation_preflight_rejects_before_executor(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        executor = _FakeExecutor()
        base_runner = _FakeScriptRunner([])

        def runner(argv, *, cwd, timeout):
            joined = " ".join(argv)
            if "validate_staged_run.py" in joined and "--stage observations" in joined:
                return subprocess.CompletedProcess(
                    argv, 1, "", "ERROR: observation preflight rejected"
                )
            return base_runner(argv, cwd=cwd, timeout=timeout)

        outcome, result = aggregation_stage.run_aggregation(
            self.ctx, executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        self.assertEqual(outcome, C.STATUS_FAILED)
        self.assertIsNone(result)
        self.assertEqual(executor.calls, [])
        event_types = [event.event_type for event in self.events.list_for_job(self.job.job_id)]
        self.assertIn("aggregation_preflight_rejected", event_types)

    def test_orchestration_produces_semantic_result(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        executor = _FakeExecutor()
        outcome, sr = aggregation_stage.run_aggregation(
            self.ctx, executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=_FakeScriptRunner([]),
        )
        self.assertEqual(outcome, C.STATUS_COMPLETED)
        self.assertTrue(sr is not None and sr.is_file())
        # aggregation checkpoint recorded
        self.assertTrue(self.attempts.list_for_job(self.job.job_id, stage=S.ATTEMPT_STAGE_AGGREGATION))
        self.assertEqual(executor.works[0].prompt_extras["observation_profile"], "aggregation")

    def test_reuses_existing_validated_semantic_result_without_executor(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        runner = _FakeScriptRunner([])
        first_executor = _FakeExecutor()
        first_outcome, first_result = aggregation_stage.run_aggregation(
            self.ctx, first_executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        self.assertEqual(first_outcome, C.STATUS_COMPLETED)
        retry_executor = _FakeExecutor(fail_aggregation=True)
        retry_outcome, retry_result = aggregation_stage.run_aggregation(
            self.ctx, retry_executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        self.assertEqual(retry_outcome, C.STATUS_COMPLETED)
        self.assertEqual(retry_result, first_result)
        self.assertEqual(retry_executor.calls, [])
        event_types = [event.event_type for event in self.events.list_for_job(self.job.job_id)]
        self.assertIn("aggregation_reused", event_types)

    def test_invalid_existing_semantic_result_is_reaggregated(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        initial_runner = _FakeScriptRunner([])
        aggregation_stage.run_aggregation(
            self.ctx, _FakeExecutor(), jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=initial_runner,
        )
        fallback_runner = _FakeScriptRunner([])
        rejected_once = False

        def runner(argv, *, cwd, timeout):
            nonlocal rejected_once
            joined = " ".join(argv)
            if (
                "validate_staged_run.py" in joined
                and "--stage final" in joined
                and not rejected_once
            ):
                rejected_once = True
                return subprocess.CompletedProcess(
                    argv, 1, "", "ERROR: semantic-result.json is stale"
                )
            return fallback_runner(argv, cwd=cwd, timeout=timeout)

        retry_executor = _FakeExecutor()
        outcome, result = aggregation_stage.run_aggregation(
            self.ctx, retry_executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        self.assertEqual(outcome, C.STATUS_COMPLETED)
        self.assertTrue(result is not None and result.is_file())
        self.assertEqual(retry_executor.calls, [])
        event_types = [event.event_type for event in self.events.list_for_job(self.job.job_id)]
        self.assertIn("aggregation_reuse_rejected", event_types)
        self.assertIn("aggregation_reused_document", event_types)

    def test_invalid_cached_executor_result_is_rejected_and_reexecuted(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        runner = _FakeScriptRunner([])
        first_outcome, _ = aggregation_stage.run_aggregation(
            self.ctx, _FakeExecutor(), jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        self.assertEqual(first_outcome, C.STATUS_COMPLETED)
        (self.ctx.run_dir / "semantic-result.json").unlink()
        result_path = self.ctx.run_dir / "aggregation.executor-result.json"
        result_path.write_text(
            json.dumps({
                "schema_version": 2,
                "work_item_id": "aggregation:wrong",
                "status": "completed",
                "observation_json": "{}",
                "error": None,
            }),
            encoding="utf-8",
        )
        retry_executor = _FakeExecutor()
        retry_outcome, _ = aggregation_stage.run_aggregation(
            self.ctx, retry_executor, jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=runner,
        )
        # 0.2.0 (design D2): the stale executor-result cache is irrelevant;
        # the already-validated published aggregation document is re-assembled
        # without any new executor call
        self.assertEqual(retry_outcome, C.STATUS_COMPLETED)
        self.assertEqual(retry_executor.calls, [])
        event_types = [event.event_type for event in self.events.list_for_job(self.job.job_id)]
        self.assertIn("aggregation_reused_document", event_types)
        self.assertNotIn("aggregation_executor_result_rejected", event_types)

    def test_aggregation_failure_fails_job(self) -> None:
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_PREPARING, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_EVIDENCE, event_type="x")
        self.jobs.transition_status(self.job.job_id, S.RUNNING, stage=S.STAGE_OBSERVATION, event_type="x")
        outcome, sr = aggregation_stage.run_aggregation(
            self.ctx, _FakeExecutor(fail_aggregation=True), jobs=self.jobs, attempts=self.attempts,
            events=self.events, runner=_FakeScriptRunner([]),
        )
        self.assertEqual(outcome, C.STATUS_FAILED)
        self.assertEqual(self.jobs.get_job(self.job.job_id).status, S.FAILED)


class FindingLedgerProjectionTest(_DriverTestBase):
    """0.2.1 S4 end-to-end: projector merges dispositions and regenerates context."""

    PRIOR_ID = "SEM-" + "a" * 24
    NEW_ID = "SEM-" + "b" * 24

    def _seed_archive(self, *, run_id: str) -> tuple[Path, Path]:
        aggregate_dir = self.ctx.job_root / "aggregate"
        archive_dir = self.ctx.job_root / "archive"
        aggregate_dir.mkdir(parents=True, exist_ok=True)
        archive_dir.mkdir(parents=True, exist_ok=True)
        semantic = {
            "criterion_results": [{
                "criterion_id": "C1",
                "findings": [{
                    "finding_id": self.NEW_ID,
                    "severity": "Major",
                    "message": "new finding",
                }],
            }],
        }
        (archive_dir / f"semantic-result-{run_id}.json").write_text(
            json.dumps(semantic), encoding="utf-8"
        )
        return aggregate_dir, archive_dir

    def _enqueue(self, aggregate_dir: Path, archive_dir: Path, run_id: str) -> None:
        ProjectionRepository(self.store).enqueue(
            job_id=self.job.job_id,
            report_id=f"report-{self.job.job_id}",
            archive_dir=str(archive_dir),
            aggregate_dir=str(aggregate_dir),
            selected_run_id=run_id,
        )

    def _seed_prior_finding(self) -> FindingLedgerRepository:
        ledger = FindingLedgerRepository(self.store)
        ledger.upsert_finding(
            finding_id=self.PRIOR_ID, func_id=self.ctx.func_id,
            criterion_id="C1", severity="Major", message="prior finding",
            run_id="run-0", executor="codex",
        )
        return ledger

    def test_projection_applies_dispositions_and_regenerates_history(self) -> None:
        run_id = "run-1"
        aggregate_dir, archive_dir = self._seed_archive(run_id=run_id)
        self._seed_prior_finding()
        (archive_dir / "history-dispositions.json").write_text(
            json.dumps([{
                "finding_ref": self.PRIOR_ID,
                "disposition": "refuted",
                "basis": "contradicted by current evidence",
                "evidence_ids": ["EV-1"],
            }]),
            encoding="utf-8",
        )
        self._enqueue(aggregate_dir, archive_dir, run_id)

        self.assertTrue(projector.run_projection(
            self.settings, job=self.job, events=self.events,
        ))

        ledger = FindingLedgerRepository(self.store)
        rows = {
            row["finding_id"]: row for row in ledger.get_all(self.ctx.func_id)
        }
        self.assertEqual(rows[self.PRIOR_ID]["status"], "refuted")
        self.assertEqual(rows[self.NEW_ID]["status"], "active")
        history = json.loads(
            (aggregate_dir / "history-context.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            [row["finding_id"] for row in history["active_findings"]],
            [self.NEW_ID],
        )
        events = [
            event.payload for event in self.events.list_for_job(self.job.job_id)
            if event.event_type == "finding_ledger_updated"
        ]
        self.assertEqual(events[-1]["dispositions_applied"], {"accepted": 1, "rejected": 0})

    def test_projection_rejects_unevidenced_refutation(self) -> None:
        run_id = "run-1"
        aggregate_dir, archive_dir = self._seed_archive(run_id=run_id)
        self._seed_prior_finding()
        (archive_dir / "history-dispositions.json").write_text(
            json.dumps([{
                "finding_ref": self.PRIOR_ID,
                "disposition": "refuted",
                "basis": "no evidence cited",
                "evidence_ids": [],
            }]),
            encoding="utf-8",
        )
        self._enqueue(aggregate_dir, archive_dir, run_id)

        self.assertTrue(projector.run_projection(
            self.settings, job=self.job, events=self.events,
        ))

        ledger = FindingLedgerRepository(self.store)
        rows = {
            row["finding_id"]: row for row in ledger.get_all(self.ctx.func_id)
        }
        # The deterministic guard rejects the unevidenced refuted status; the
        # finding is not re-discovered this run, so the server-authoritative
        # lifecycle resolves it instead of honoring the invalid disposition.
        self.assertEqual(rows[self.PRIOR_ID]["status"], "resolved")
        self.assertEqual(rows[self.NEW_ID]["status"], "active")


class DriverCompletionTest(_DriverTestBase):
    def test_pipeline_runs_to_completed_with_archive(self) -> None:
        runner = _FakeScriptRunner(self._work_items())
        result = run_job_pipeline(
            self.job.job_id,
            settings=self.settings, jobs=self.jobs, attempts=self.attempts,
            events=self.events, artifacts=self.artifacts, snapshots=self.snapshots,
            executor=_FakeExecutor(),
            workspace_provider=lambda job: EvaluationWorkspace.control_checkout(
                self.settings, job.source_revision
            ),
            runner=runner,
        )
        self.assertEqual(result.outcome, C.STATUS_COMPLETED)
        job = self.jobs.get_job(self.job.job_id)
        self.assertEqual(job.status, S.COMPLETED)
        # archive exists in the automated namespace
        archive_dir = self.settings.archives_root / job.source_revision / job.func_id / job.job_id
        self.assertTrue((archive_dir / "archive-manifest.json").is_file())
        archived_stability = json.loads(
            (archive_dir / "aggregate-stability-stability-result.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(archived_stability["status"], "insufficient_runs")
        types = [e.event_type for e in self.events.list_for_job(self.job.job_id)]
        self.assertIn("job_completed", types)
        self.assertIn("stability_insufficient_runs", types)

    def test_report_failure_is_recorded_without_worker_crash_semantics(self) -> None:
        base_runner = _FakeScriptRunner(self._work_items())

        def runner(argv, *, cwd, timeout):
            joined = " ".join(argv)
            if "cli.py report" in joined:
                return subprocess.CompletedProcess(argv, 2, "", "injected report failure")
            return base_runner(argv, cwd=cwd, timeout=timeout)

        result = run_job_pipeline(
            self.job.job_id,
            settings=self.settings, jobs=self.jobs, attempts=self.attempts,
            events=self.events, artifacts=self.artifacts, snapshots=self.snapshots,
            executor=_FakeExecutor(),
            workspace_provider=lambda job: EvaluationWorkspace.control_checkout(
                self.settings, job.source_revision
            ),
            runner=runner,
        )
        self.assertEqual(result.outcome, C.STATUS_FAILED)
        self.assertEqual(self.jobs.get_job(self.job.job_id).status, S.FAILED)
        event_types = [event.event_type for event in self.events.list_for_job(self.job.job_id)]
        self.assertIn("report_failed", event_types)
        self.assertNotIn("worker_crashed", event_types)

    def test_manual_refresh_pipeline_registers_and_promotes_report(self) -> None:
        targets = RefreshTargetRepository(self.store)
        _, created = targets.create_active(
            job_id=self.job.job_id,
            func_id=self.job.func_id,
            desired_revision=self.job.source_revision,
            revision_set={"ace_engine": self.job.source_revision, "specs": "s" * 40},
            provisional_fingerprint="sha256:" + "p" * 64,
            dedupe_key="sha256:" + "d" * 64,
            stale_reasons=("DEPENDENCY_SNAPSHOT_CHANGED",),
        )
        self.assertTrue(created)
        result = run_job_pipeline(
            self.job.job_id,
            settings=self.settings, jobs=self.jobs, attempts=self.attempts,
            events=self.events, artifacts=self.artifacts, snapshots=self.snapshots,
            executor=_FakeExecutor(),
            workspace_provider=lambda job: EvaluationWorkspace.control_checkout(
                self.settings, job.source_revision
            ),
            refresh_targets=targets,
            runner=_FakeScriptRunner(self._work_items()),
        )
        self.assertEqual(result.outcome, C.STATUS_COMPLETED)
        stored = targets.get(self.job.job_id)
        self.assertEqual(stored.status, "COMPLETED")  # type: ignore[union-attr]
        report = EvaluationReportRepository(self.store).get_for_job(self.job.job_id)
        self.assertIsNotNone(report)
        head = FunctionReportHeadRepository(self.store).get(self.job.func_id)
        self.assertEqual(head.current_report_id, report.report_id)  # type: ignore[union-attr]
        self.assertIsNotNone(ReportDeltaRepository(self.store).get(report.report_id))


if __name__ == "__main__":
    unittest.main()
