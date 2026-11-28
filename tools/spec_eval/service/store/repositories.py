"""Repository layer: the only DB read/write API for the semantic service.

No other module imports ``sqlite3`` or touches the store connection. The
repositories own the row<->DTO mapping, including the ``None <-> ""`` mapping
for the nullable attempt key columns (service plan decision 3).
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from ..domain import states as S
from ..domain.errors import (
    CheckpointExistsError,
    DuplicateJobError,
    FreshnessPolicyError,
    JobNotFoundError,
    ReportConflictError,
    ReportPromotionError,
    SchedulerConfigError,
    SnapshotConflictError,
)
from ..domain.models import (
    Artifact,
    Attempt,
    CreateJobCommand,
    DependencySnapshot,
    EvaluationReportRecord,
    Event,
    FreshnessPolicy,
    FunctionReportHead,
    Job,
    JobStatistics,
    RefreshTarget,
    ReportDelta,
    SchedulerConfig,
    default_progress,
    make_job_id,
)
from .sqlite_store import SqliteStore, utc_now

AUTO_SCHEDULER_DISPATCHED_EVENT = "auto_scheduler_dispatched"
AUTO_SCHEDULER_FAILED_EVENT = "auto_scheduler_failed"


# --- row <-> DTO converters -------------------------------------------------

def _job_from_row(row: sqlite3.Row) -> Job:
    return Job(
        job_id=row["job_id"],
        func_id=row["func_id"],
        source_revision=row["source_revision"],
        run_count=int(row["run_count"]),
        selected_run_ids=tuple(json.loads(row["selected_run_ids"])),
        status=row["status"],
        stage=row["stage"] if "stage" in row.keys() else "preparing",
        progress=json.loads(row["progress_json"]),
        executor_config=json.loads(row["executor_config"]),
        protocol_version=row["protocol_version"],
        evaluator_version=row["evaluator_version"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _attempt_from_row(row: sqlite3.Row) -> Attempt:
    return Attempt(
        attempt_id=row["attempt_id"],
        job_id=row["job_id"],
        run_id=row["run_id"] or None,  # "" -> None
        feat_id=row["feat_id"] or None,
        stage=row["stage"],
        status=row["status"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        exit_code=row["exit_code"],
        artifact_dir=row["artifact_dir"],
    )


def _event_from_row(row: sqlite3.Row) -> Event:
    return Event(
        job_id=row["job_id"],
        seq=int(row["seq"]),
        event_type=row["event_type"],
        payload=json.loads(row["payload_json"]),
        created_at=row["created_at"],
    )


def _artifact_from_row(row: sqlite3.Row) -> Artifact:
    return Artifact(
        artifact_id=row["artifact_id"],
        job_id=row["job_id"],
        kind=row["kind"],
        path=row["path"],
        sha256=row["sha256"],
        size=int(row["size"]),
        created_at=row["created_at"],
    )


def _snapshot_from_row(row: sqlite3.Row) -> DependencySnapshot:
    return DependencySnapshot(
        job_id=row["job_id"],
        repo_name=row["repo_name"],
        branch=row["branch"],
        sha=row["sha"],
        status=row["status"],
        created_at=row["created_at"],
    )


def _report_from_row(row: sqlite3.Row) -> EvaluationReportRecord:
    return EvaluationReportRecord(
        report_id=row["report_id"],
        job_id=row["job_id"],
        func_id=row["func_id"],
        source_revision=row["source_revision"],
        revision_set=json.loads(row["revision_set_json"]),
        input_fingerprint=row["input_fingerprint"],
        evidence_fingerprint=row["evidence_fingerprint"],
        evaluator_version=row["evaluator_version"],
        protocol_version=row["protocol_version"],
        rubric_version=row["rubric_version"],
        selected_run_id=row["selected_run_id"],
        run_count=int(row["run_count"]),
        target_generation=int(row["target_generation"]),
        completed_at=row["completed_at"],
        archive_path=row["archive_path"],
        manifest_sha256=row["manifest_sha256"],
        summary=json.loads(row["summary_json"]),
    )


def _head_from_row(row: sqlite3.Row) -> FunctionReportHead:
    return FunctionReportHead(
        func_id=row["func_id"],
        current_report_id=row["current_report_id"],
        desired_generation=int(row["desired_generation"]),
        desired_revision=row["desired_revision"],
        desired_input_fingerprint=row["desired_input_fingerprint"],
        freshness=row["freshness"],
        stale_reasons=tuple(json.loads(row["stale_reasons_json"])),
        warn_at=row["warn_at"],
        expires_at=row["expires_at"],
        refresh_status=row["refresh_status"],
        active_job_id=row["active_job_id"],
        last_refresh_error=row["last_refresh_error"],
        updated_at=row["updated_at"],
    )


def _policy_from_row(row: sqlite3.Row) -> FreshnessPolicy:
    return FreshnessPolicy(
        scope_type=row["scope_type"],
        scope_key=row["scope_key"],
        max_age_days=int(row["max_age_days"]),
        warning_days=int(row["warning_days"]),
        version=int(row["version"]),
        updated_at=row["updated_at"],
    )


def _scheduler_config_from_row(row: sqlite3.Row) -> SchedulerConfig:
    quota = json.loads(row["executor_quota_json"])
    keys = row.keys()
    raw_params = json.loads(row["executor_params_json"]) if "executor_params_json" in keys else {}
    executor_params = {
        str(k): dict(v) if isinstance(v, dict) else {}
        for k, v in raw_params.items()
    }
    skip_ttl = (
        int(row["failure_skip_ttl_seconds"])
        if "failure_skip_ttl_seconds" in keys
        else 86_400
    )
    return SchedulerConfig(
        enabled=bool(row["enabled"]),
        start_times=tuple(json.loads(row["start_times_json"])),
        parallel_tasks=int(row["parallel_tasks"]),
        daily_failure_limit=int(row["daily_failure_limit"]),
        executor_priority=tuple(json.loads(row["executor_priority_json"])),
        executor_quota={str(k): int(v) for k, v in quota.items()},
        executor_params=executor_params,
        version=int(row["version"]),
        updated_at=row["updated_at"],
        failure_skip_ttl_seconds=skip_ttl,
    )


def _refresh_target_from_row(row: sqlite3.Row) -> RefreshTarget:
    return RefreshTarget(
        job_id=row["job_id"],
        func_id=row["func_id"],
        generation=int(row["generation"]),
        desired_revision=row["desired_revision"],
        revision_set=json.loads(row["revision_set_json"]),
        provisional_fingerprint=row["provisional_fingerprint"],
        input_fingerprint=row["input_fingerprint"],
        evidence_fingerprint=row["evidence_fingerprint"],
        dedupe_key=row["dedupe_key"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _report_delta_from_row(row: sqlite3.Row) -> ReportDelta:
    return ReportDelta(
        report_id=row["report_id"],
        previous_report_id=row["previous_report_id"],
        summary=json.loads(row["summary_json"]),
        details_path=row["details_path"],
    )


def _job_statistics_from_row(row: sqlite3.Row) -> JobStatistics:
    return JobStatistics(
        job_id=row["job_id"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        run_started_at=row["run_started_at"] if "run_started_at" in row.keys() else None,
        active_elapsed_ms=int(row["active_elapsed_ms"]) if "active_elapsed_ms" in row.keys() else 0,
        executor_invocations=int(row["executor_invocations"]),
        usage_reported_invocations=int(row["usage_reported_invocations"]),
        telemetry_reported_invocations=int(row["telemetry_reported_invocations"]),
        executor_elapsed_ms=int(row["executor_elapsed_ms"]),
        executor_tool_calls=int(row["executor_tool_calls"]),
        executor_command_calls=int(row["executor_command_calls"]),
        input_paths_accessed=int(row["input_paths_accessed"]),
        evidence_paths_accessed=int(row["evidence_paths_accessed"]),
        input_tokens=int(row["input_tokens"]),
        cached_input_tokens=int(row["cached_input_tokens"]),
        cache_write_input_tokens=int(row["cache_write_input_tokens"]),
        output_tokens=int(row["output_tokens"]),
        reasoning_output_tokens=int(row["reasoning_output_tokens"]),
        total_tokens=int(row["total_tokens"]),
        updated_at=row["updated_at"],
    )


# --- repositories -----------------------------------------------------------

class JobRepository:
    """jobs table access (create is idempotent by job_id)."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def create_job(
        self,
        cmd: CreateJobCommand,
        *,
        evaluator_version: str,
        executor_config: dict[str, Any] | None = None,
    ) -> Job:
        """Create a job, idempotently by ``cmd.job_id``.

        * If ``cmd.job_id`` is ``None`` a fresh id is minted (always a new job).
        * If a job with that id exists and the immutable fields match, the
          existing job is returned (idempotent success).
        * If a job with that id exists but immutable fields differ,
          :class:`DuplicateJobError` is raised.
        """
        executor_config = cmd.executor_config or executor_config or {}
        protocol_version = self._store.settings.protocol_version
        job_id = cmd.job_id or make_job_id()
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if existing is not None:
                job = _job_from_row(existing)
                if self._immutables_match(existing, cmd, executor_config, protocol_version):
                    return job
                raise DuplicateJobError(job_id, job)

            now = utc_now()
            progress = default_progress(S.QUEUED)
            self._conn.execute(
                "INSERT INTO jobs (job_id, func_id, source_revision, run_count, "
                "selected_run_ids, status, stage, progress_json, executor_config, "
                "protocol_version, evaluator_version, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job_id,
                    cmd.func_id,
                    cmd.source_revision,
                    cmd.run_count,
                    json.dumps(list(cmd.selected_run_ids)),
                    S.QUEUED,
                    S.STAGE_PREPARING,
                    json.dumps(progress, ensure_ascii=False),
                    json.dumps(executor_config, ensure_ascii=False),
                    protocol_version,
                    evaluator_version,
                    now,
                    now,
                ),
            )
            self._conn.execute(
                "INSERT INTO job_statistics (job_id, updated_at) VALUES (?, ?)",
                (job_id, now),
            )
            self._store._append_event(
                job_id,
                "job_created",
                {
                    "func_id": cmd.func_id,
                    "source_revision": cmd.source_revision,
                    "run_count": cmd.run_count,
                },
                now=now,
            )
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _job_from_row(row)

    @staticmethod
    def _immutables_match(
        row: sqlite3.Row,
        cmd: CreateJobCommand,
        executor_config: dict[str, Any],
        protocol_version: str,
    ) -> bool:
        same_run_ids = tuple(json.loads(row["selected_run_ids"])) == tuple(cmd.selected_run_ids)
        same_exec = json.loads(row["executor_config"]) == executor_config
        return (
            row["func_id"] == cmd.func_id
            and row["source_revision"] == cmd.source_revision
            and int(row["run_count"]) == cmd.run_count
            and row["protocol_version"] == protocol_version
            and same_run_ids
            and same_exec
        )

    def get_job(self, job_id: str) -> Job:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            return _job_from_row(row)

    def list_jobs(self, *, status: str | None = None, limit: int = 100) -> list[Job]:
        with self._store._tx():
            if status is None:
                rows = self._conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            return [_job_from_row(r) for r in rows]

    def mark_auto_scheduled(self, job_id: str, *, executor: str) -> None:
        """Persist that a job was dispatched by the unattended scheduler."""
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT 1 FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            marked = self._conn.execute(
                "SELECT 1 FROM events WHERE job_id = ? AND event_type = ?",
                (job_id, AUTO_SCHEDULER_DISPATCHED_EVENT),
            ).fetchone()
            if marked is None:
                self._store._append_event(
                    job_id,
                    AUTO_SCHEDULER_DISPATCHED_EVENT,
                    {"executor": executor},
                    now=utc_now(),
                )

    def auto_scheduled_failure_count_since(self, since: str) -> int:
        """Count breaker-budget failures among auto-scheduled jobs in a window.

        Only failures that reached model processing (at least one
        ``executor_calls`` row) count against the daily circuit breaker:
        pre-processing failures (evidence packaging, staged-run bootstrap,
        workspace prep) never invoked the executor, cost no tokens, and do not
        consume the budget. The derived failure event makes the daily count
        stable across retries and service restarts — its timestamp is the
        original terminal timestamp, so a restart after midnight cannot move
        yesterday's failures into today. Events derived before the
        model-reached rule existed are ignored at count time (the job has no
        executor calls), so no data backfill is needed.
        """
        with self._store._tx(immediate=True):
            rows = self._conn.execute(
                "SELECT jobs.job_id, "
                "COALESCE(job_statistics.finished_at, jobs.updated_at) AS failure_at "
                "FROM jobs LEFT JOIN job_statistics USING (job_id) "
                "WHERE jobs.status = ? "
                "AND COALESCE(job_statistics.finished_at, jobs.updated_at) >= ? "
                "AND EXISTS (SELECT 1 FROM events dispatched "
                "  WHERE dispatched.job_id = jobs.job_id "
                "  AND dispatched.event_type = ?) "
                "AND NOT EXISTS (SELECT 1 FROM events failed "
                "  WHERE failed.job_id = jobs.job_id "
                "  AND failed.event_type = ?) "
                "AND EXISTS (SELECT 1 FROM executor_calls model "
                "  WHERE model.job_id = jobs.job_id)",
                (
                    S.FAILED,
                    since,
                    AUTO_SCHEDULER_DISPATCHED_EVENT,
                    AUTO_SCHEDULER_FAILED_EVENT,
                ),
            ).fetchall()
            for row in rows:
                self._store._append_event(
                    row["job_id"],
                    AUTO_SCHEDULER_FAILED_EVENT,
                    {"status": S.FAILED},
                    now=row["failure_at"],
                )
            count = self._conn.execute(
                "SELECT COUNT(*) FROM events "
                "WHERE event_type = ? AND created_at >= ? "
                "AND EXISTS (SELECT 1 FROM executor_calls model "
                "  WHERE model.job_id = events.job_id)",
                (AUTO_SCHEDULER_FAILED_EVENT, since),
            ).fetchone()[0]
            return int(count)

    def auto_scheduled_pre_model_failure_count_since(self, since: str) -> int:
        """Count auto-scheduled failures that never reached model processing.

        Informational only (exposed via scheduler status): these jobs failed
        before any executor call — evidence packaging, staged-run bootstrap,
        workspace prep — and are excluded from the daily breaker budget. Not
        backed by derived events, so a retry that later reaches the model and
        fails again moves this job out of this count and into the billed one.
        """
        with self._store._tx():
            row = self._conn.execute(
                "SELECT COUNT(*) FROM jobs "
                "LEFT JOIN job_statistics USING (job_id) "
                "WHERE jobs.status = ? "
                "AND COALESCE(job_statistics.finished_at, jobs.updated_at) >= ? "
                "AND EXISTS (SELECT 1 FROM events dispatched "
                "  WHERE dispatched.job_id = jobs.job_id "
                "  AND dispatched.event_type = ?) "
                "AND NOT EXISTS (SELECT 1 FROM executor_calls model "
                "  WHERE model.job_id = jobs.job_id)",
                (S.FAILED, since, AUTO_SCHEDULER_DISPATCHED_EVENT),
            ).fetchone()
            return int(row[0])

    def transition_status(
        self,
        job_id: str,
        dst: str,
        *,
        event_type: str,
        payload: dict[str, Any] | None = None,
        stage: str | None = None,
    ) -> Job:
        """Validate the transition via the state matrix, update status/stage.

        ``stage`` advances the pipeline stage independently of the lifecycle
        status (running -> running transitions advance the stage); when
        omitted the persisted stage is left untouched (failures keep the
        stage that failed).
        """
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            src = row["status"]
            new = S.transition(src, dst)  # raises IllegalTransitionError if illegal
            now = utc_now()
            if stage is not None and stage in S.JOB_STAGES:
                self._conn.execute(
                    "UPDATE jobs SET status = ?, stage = ?, updated_at = ? "
                    "WHERE job_id = ?",
                    (new, stage, now, job_id),
                )
            else:
                self._conn.execute(
                    "UPDATE jobs SET status = ?, updated_at = ? WHERE job_id = ?",
                    (new, now, job_id),
                )
            if new == S.RUNNING and src != S.RUNNING:
                # Entering a fresh run segment: first start (queued -> running)
                # OR a retry resuming from a non-preparing stage (failed/cancelled
                # -> queued -> running). Set run_started_at every time so the live
                # active-duration counter resumes. started_at stays COALESCE so it
                # only records the very first start. A running -> running stage
                # advance keeps src == RUNNING and does NOT reset run_started_at,
                # preserving the in-progress segment's accumulated time.
                self._conn.execute(
                    "UPDATE job_statistics SET started_at = COALESCE(started_at, ?), "
                    "run_started_at = ?, finished_at = NULL, updated_at = ? WHERE job_id = ?",
                    (now, now, now, job_id),
                )
            elif new in S.TERMINAL_STATES:
                # Accumulate active elapsed time from the current run segment
                self._conn.execute(
                    "UPDATE job_statistics SET "
                    "active_elapsed_ms = active_elapsed_ms + CASE "
                    "  WHEN run_started_at IS NOT NULL THEN "
                    "    MAX(0, CAST((JULIANDAY(?) - JULIANDAY(run_started_at)) * 86400000 AS INTEGER)) "
                    "  ELSE 0 END, "
                    "run_started_at = NULL, finished_at = ?, updated_at = ? WHERE job_id = ?",
                    (now, now, now, job_id),
                )
            elif new == S.QUEUED:
                # Job is retrying: accumulate elapsed time from this run segment
                self._conn.execute(
                    "UPDATE job_statistics SET "
                    "active_elapsed_ms = active_elapsed_ms + CASE "
                    "  WHEN run_started_at IS NOT NULL THEN "
                    "    MAX(0, CAST((JULIANDAY(?) - JULIANDAY(run_started_at)) * 86400000 AS INTEGER)) "
                    "  ELSE 0 END, "
                    "run_started_at = NULL, finished_at = NULL, updated_at = ? WHERE job_id = ?",
                    (now, now, job_id),
                )
            event_payload = {"from": src, "to": new}
            if payload:
                event_payload.update(payload)
            self._store._append_event(job_id, event_type, event_payload, now=now)
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _job_from_row(row)

    def cancel(self, job_id: str, reason: str | None = None) -> Job:
        return self.transition_status(
            job_id, S.CANCELLED, event_type="cancelled", payload={"reason": reason}
        )

    def retry(self, job_id: str, reason: str | None = None) -> Job:
        # Only failed/cancelled may retry; the matrix enforces it.
        return self.transition_status(
            job_id, S.QUEUED, event_type="retry", payload={"reason": reason}
        )

    def update_progress(self, job_id: str, progress: dict[str, Any]) -> Job:
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            self._conn.execute(
                "UPDATE jobs SET progress_json = ?, updated_at = ? WHERE job_id = ?",
                (json.dumps(progress, ensure_ascii=False), utc_now(), job_id),
            )
            row = self._conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _job_from_row(row)


class JobStatisticsRepository:
    """Durable job timing and aggregate Codex usage counters."""

    _TOKEN_FIELDS = (
        "input_tokens",
        "cached_input_tokens",
        "cache_write_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
        "total_tokens",
    )

    def __init__(self, store: SqliteStore) -> None:
        self.store = store
        self._conn = store._conn

    def get(self, job_id: str) -> JobStatistics:
        with self.store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT * FROM job_statistics WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                job = self._conn.execute(
                    "SELECT updated_at FROM jobs WHERE job_id = ?", (job_id,)
                ).fetchone()
                if job is None:
                    raise JobNotFoundError(job_id)
                self._conn.execute(
                    "INSERT INTO job_statistics (job_id, updated_at) VALUES (?, ?)",
                    (job_id, job["updated_at"]),
                )
                row = self._conn.execute(
                    "SELECT * FROM job_statistics WHERE job_id = ?", (job_id,)
                ).fetchone()
            return _job_statistics_from_row(row)

    def list_all(self) -> list[JobStatistics]:
        with self.store._tx():
            rows = self._conn.execute(
                "SELECT * FROM job_statistics ORDER BY job_id"
            ).fetchall()
            return [_job_statistics_from_row(row) for row in rows]

    def record_executor_result(
        self,
        job_id: str,
        *,
        elapsed_seconds: float,
        token_usage: dict[str, int] | None,
        usage_reported: bool,
        telemetry: dict[str, int] | None = None,
        telemetry_reported: bool = False,
    ) -> JobStatistics:
        usage = token_usage or {}
        values = []
        for name in self._TOKEN_FIELDS:
            raw = usage.get(name, 0)
            values.append(
                raw
                if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0
                else 0
            )
        elapsed_ms = max(0, int(round(float(elapsed_seconds) * 1000.0)))
        telemetry_values = []
        telemetry = telemetry or {}
        for name in (
            "tool_calls",
            "command_calls",
            "input_paths_accessed",
            "evidence_paths_accessed",
        ):
            raw = telemetry.get(name, 0)
            telemetry_values.append(
                raw
                if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0
                else 0
            )
        with self.store._tx(immediate=True):
            self.get(job_id)
            now = utc_now()
            self._conn.execute(
                "UPDATE job_statistics SET executor_invocations = executor_invocations + 1, "
                "usage_reported_invocations = usage_reported_invocations + ?, "
                "telemetry_reported_invocations = telemetry_reported_invocations + ?, "
                "executor_elapsed_ms = executor_elapsed_ms + ?, "
                "executor_tool_calls = executor_tool_calls + ?, "
                "executor_command_calls = executor_command_calls + ?, "
                "input_paths_accessed = input_paths_accessed + ?, "
                "evidence_paths_accessed = evidence_paths_accessed + ?, "
                "input_tokens = input_tokens + ?, cached_input_tokens = cached_input_tokens + ?, "
                "cache_write_input_tokens = cache_write_input_tokens + ?, "
                "output_tokens = output_tokens + ?, "
                "reasoning_output_tokens = reasoning_output_tokens + ?, "
                "total_tokens = total_tokens + ?, updated_at = ? WHERE job_id = ?",
                (
                    1 if usage_reported else 0,
                    1 if telemetry_reported else 0,
                    elapsed_ms,
                    *telemetry_values,
                    *values,
                    now,
                    job_id,
                ),
            )
            row = self._conn.execute(
                "SELECT * FROM job_statistics WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _job_statistics_from_row(row)


class AttemptRepository:
    """attempts table access; checkpoint record is idempotent on the UNIQUE key."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def record_checkpoint(self, attempt: Attempt) -> Attempt:
        run_id = attempt.run_id or ""
        feat_id = attempt.feat_id or ""
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM attempts WHERE job_id = ? AND run_id = ? "
                "AND feat_id = ? AND stage = ?",
                (attempt.job_id, run_id, feat_id, attempt.stage),
            ).fetchone()
            if existing is not None:
                # Idempotent only when re-asserting the same completed checkpoint
                # (same status, and artifact_dir absent or matching). A different
                # status or artifact_dir for the same key is a genuine conflict.
                same_status = existing["status"] == attempt.status
                same_dir = attempt.artifact_dir is None or existing["artifact_dir"] == attempt.artifact_dir
                if (
                    existing["status"] == S.ATTEMPT_COMPLETED
                    and same_status
                    and same_dir
                ):
                    return _attempt_from_row(existing)
                raise CheckpointExistsError(
                    attempt.job_id, attempt.stage, attempt.run_id, attempt.feat_id
                )
            self._conn.execute(
                "INSERT INTO attempts (attempt_id, job_id, run_id, feat_id, stage, "
                "status, started_at, finished_at, exit_code, artifact_dir) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    attempt.attempt_id,
                    attempt.job_id,
                    run_id,
                    feat_id,
                    attempt.stage,
                    attempt.status,
                    attempt.started_at,
                    attempt.finished_at,
                    attempt.exit_code,
                    attempt.artifact_dir,
                ),
            )
            return attempt

    def get_checkpoint(
        self, job_id: str, run_id: str | None, feat_id: str | None, stage: str
    ) -> Attempt | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM attempts WHERE job_id = ? AND run_id = ? "
                "AND feat_id = ? AND stage = ?",
                (job_id, run_id or "", feat_id or "", stage),
            ).fetchone()
            return _attempt_from_row(row) if row is not None else None

    def list_for_job(self, job_id: str, *, stage: str | None = None) -> list[Attempt]:
        with self._store._tx():
            if stage is None:
                rows = self._conn.execute(
                    "SELECT * FROM attempts WHERE job_id = ? ORDER BY started_at",
                    (job_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM attempts WHERE job_id = ? AND stage = ? ORDER BY started_at",
                    (job_id, stage),
                ).fetchall()
            return [_attempt_from_row(r) for r in rows]


class ProjectionRepository:
    """Asynchronous projection outbox (protocol 0.2.0 S3, design R6/D2).

    One row per completed job; ``report_id`` is the idempotency key. A
    projection failure is recorded here and never changes the completed
    job's terminal state.
    """

    def __init__(self, store: "SqliteStore") -> None:
        self._store = store

    def enqueue(
        self,
        *,
        job_id: str,
        report_id: str,
        archive_dir: str,
        aggregate_dir: str,
        selected_run_id: str,
    ) -> None:
        now = utc_now()
        with self._store._tx() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO projection_requests (
                    job_id, report_id, status, attempts, requested_at,
                    archive_dir, aggregate_dir, selected_run_id
                ) VALUES (?, ?, 'pending', 0, ?, ?, ?, ?)
                """,
                (job_id, report_id, now, archive_dir, aggregate_dir, selected_run_id),
            )

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._store._tx() as conn:
            row = conn.execute(
                "SELECT * FROM projection_requests WHERE job_id = ?", (job_id,)
            ).fetchone()
        return dict(row) if row is not None else None

    def mark_running(self, job_id: str) -> None:
        with self._store._tx() as conn:
            conn.execute(
                "UPDATE projection_requests SET status = 'running', "
                "attempts = attempts + 1, last_error = NULL WHERE job_id = ?",
                (job_id,),
            )

    def mark_completed(self, job_id: str) -> None:
        with self._store._tx() as conn:
            conn.execute(
                "UPDATE projection_requests SET status = 'completed', "
                "finished_at = ? WHERE job_id = ?",
                (utc_now(), job_id),
            )

    def mark_failed(self, job_id: str, error: str) -> None:
        with self._store._tx() as conn:
            conn.execute(
                "UPDATE projection_requests SET status = 'failed', "
                "last_error = ?, finished_at = ? WHERE job_id = ?",
                (error, utc_now(), job_id),
            )

    def requeue_failed(self, job_id: str) -> None:
        with self._store._tx() as conn:
            conn.execute(
                "UPDATE projection_requests SET status = 'pending', "
                "last_error = NULL, finished_at = NULL WHERE job_id = ?",
                (job_id,),
            )

    def list_by_status(self, status: str) -> list[dict[str, Any]]:
        with self._store._tx() as conn:
            rows = conn.execute(
                "SELECT * FROM projection_requests WHERE status = ? "
                "ORDER BY requested_at",
                (status,),
            ).fetchall()
        return [dict(row) for row in rows]


class ExecutorCallRepository:
    """Per-executor-call invocations (protocol 0.2.0, design R6).

    One row per executor call (observe/correct) with executor identity,
    duration and normalized usage/telemetry payloads. The legacy ``attempts``
    table remains the stage-level checkpoint record.
    """

    def __init__(self, store: "SqliteStore") -> None:
        self._store = store

    def record_call(
        self,
        *,
        job_id: str,
        run_id: str | None,
        work_item_id: str,
        attempt_type: str,
        executor: str,
        status: str,
        duration_ms: int,
        usage: dict[str, Any],
        telemetry: dict[str, Any],
    ) -> int:
        now = utc_now()
        with self._store._tx() as conn:
            cursor = conn.execute(
                """
                INSERT INTO executor_calls (
                    job_id, run_id, work_item_id, attempt_type, executor,
                    status, started_at, duration_ms, usage_json, telemetry_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id, run_id or "", work_item_id, attempt_type, executor,
                    status, now, max(0, int(duration_ms)),
                    json.dumps(usage, ensure_ascii=False, sort_keys=True),
                    json.dumps(telemetry, ensure_ascii=False, sort_keys=True),
                ),
            )
            return int(cursor.lastrowid or 0)

    def usage_by_executor_since(self, since_iso: str) -> dict[str, int]:
        """Sum ``total_tokens`` per executor for calls started at/after ``since_iso``.

        Powers the auto-scheduler's daily per-executor token quota. Keys are the
        stored executor identity (e.g. ``codex-cli`` / ``claude-cli``). Malformed
        or absent ``total_tokens`` contribute 0 via ``json_extract``/COALESCE.
        """
        with self._store._tx() as conn:
            rows = conn.execute(
                """
                SELECT executor,
                       COALESCE(SUM(CAST(
                           json_extract(usage_json, '$.total_tokens') AS INTEGER
                       )), 0) AS tokens
                FROM executor_calls
                WHERE started_at >= ?
                GROUP BY executor
                """,
                (since_iso,),
            ).fetchall()
        return {row["executor"]: int(row["tokens"] or 0) for row in rows}

    def total_since(self, since_iso: str) -> int:
        """Sum ``total_tokens`` across all executors since ``since_iso``."""
        return sum(self.usage_by_executor_since(since_iso).values())

    def list_for_job(self, job_id: str) -> list[dict[str, Any]]:
        with self._store._tx() as conn:
            rows = conn.execute(
                """
                SELECT call_id, run_id, work_item_id, attempt_type, executor,
                       status, started_at, duration_ms, usage_json, telemetry_json
                FROM executor_calls WHERE job_id = ? ORDER BY call_id
                """,
                (job_id,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            for key in ("usage_json", "telemetry_json"):
                try:
                    item[key[:-5]] = json.loads(item.pop(key) or "{}")
                except json.JSONDecodeError:
                    item[key[:-5]] = {}
            result.append(item)
        return result


class EventRepository:
    """events table access; append produces a monotonic seq."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def append(self, job_id: str, event_type: str, payload: dict[str, Any]) -> Event:
        with self._store._tx(immediate=True):
            now = utc_now()
            seq = self._store._append_event(job_id, event_type, payload, now=now)
            return Event(
                job_id=job_id,
                seq=seq,
                event_type=event_type,
                payload=payload,
                created_at=now,
            )

    def list_for_job(
        self,
        job_id: str,
        *,
        since_seq: int = 0,
        limit: int | None = None,
        tail: bool = False,
    ) -> list[Event]:
        if since_seq < 0:
            raise ValueError("since_seq must be non-negative")
        if limit is not None and limit < 0:
            raise ValueError("limit must be non-negative or None")
        with self._store._tx():
            query = (
                "SELECT * FROM events WHERE job_id = ? AND seq > ? "
                f"ORDER BY seq {'DESC' if tail and limit is not None else 'ASC'}"
            )
            params: tuple[Any, ...] = (job_id, since_seq)
            if limit is not None:
                query += " LIMIT ?"
                params += (limit,)
            rows = self._conn.execute(query, params).fetchall()
            events = [_event_from_row(r) for r in rows]
            if tail and limit is not None:
                events.reverse()
            return events


class ArtifactRepository:
    """artifacts table access; same (job_id, kind) always points at the latest."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def record(self, artifact: Artifact) -> Artifact:
        with self._store._tx(immediate=True):
            self._conn.execute(
                "INSERT INTO artifacts (artifact_id, job_id, kind, path, sha256, size, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(job_id, kind) DO UPDATE SET "
                "artifact_id = excluded.artifact_id, path = excluded.path, "
                "sha256 = excluded.sha256, size = excluded.size, "
                "created_at = excluded.created_at",
                (
                    artifact.artifact_id,
                    artifact.job_id,
                    artifact.kind,
                    artifact.path,
                    artifact.sha256,
                    artifact.size,
                    artifact.created_at,
                ),
            )
            return artifact

    def get(self, job_id: str, kind: str) -> Artifact | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM artifacts WHERE job_id = ? AND kind = ?", (job_id, kind)
            ).fetchone()
            return _artifact_from_row(row) if row is not None else None

    def list_for_job(self, job_id: str) -> list[Artifact]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM artifacts WHERE job_id = ? ORDER BY kind", (job_id,)
            ).fetchall()
            return [_artifact_from_row(r) for r in rows]


class DependencySnapshotRepository:
    """dependency_snapshots access; PK (job_id, repo_name) = task-level freeze."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def freeze(self, snapshot: DependencySnapshot) -> DependencySnapshot:
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM dependency_snapshots WHERE job_id = ? AND repo_name = ?",
                (snapshot.job_id, snapshot.repo_name),
            ).fetchone()
            if existing is not None:
                frozen = _snapshot_from_row(existing)
                if (
                    frozen.branch == snapshot.branch
                    and frozen.sha == snapshot.sha
                    and frozen.status == snapshot.status
                ):
                    return frozen
                raise SnapshotConflictError(snapshot.job_id, snapshot.repo_name)
            self._conn.execute(
                "INSERT INTO dependency_snapshots (job_id, repo_name, branch, sha, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    snapshot.job_id,
                    snapshot.repo_name,
                    snapshot.branch,
                    snapshot.sha,
                    snapshot.status,
                    snapshot.created_at,
                ),
            )
            return snapshot

    def refresh(self, snapshot: DependencySnapshot) -> DependencySnapshot:
        """Apply an explicit workspace-revision refresh to an existing snapshot.

        Normal retries must use :meth:`freeze` and remain immutable.  The
        latest-specs retry action is the sole controlled exception and records
        the new revision before the worker resumes the staged run.
        """
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM dependency_snapshots WHERE job_id = ? AND repo_name = ?",
                (snapshot.job_id, snapshot.repo_name),
            ).fetchone()
            if existing is None:
                self._conn.execute(
                    "INSERT INTO dependency_snapshots (job_id, repo_name, branch, sha, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        snapshot.job_id, snapshot.repo_name, snapshot.branch,
                        snapshot.sha, snapshot.status, snapshot.created_at,
                    ),
                )
            else:
                self._conn.execute(
                    "UPDATE dependency_snapshots SET branch = ?, sha = ?, status = ? "
                    "WHERE job_id = ? AND repo_name = ?",
                    (
                        snapshot.branch, snapshot.sha, snapshot.status,
                        snapshot.job_id, snapshot.repo_name,
                    ),
                )
            row = self._conn.execute(
                "SELECT * FROM dependency_snapshots WHERE job_id = ? AND repo_name = ?",
                (snapshot.job_id, snapshot.repo_name),
            ).fetchone()
            return _snapshot_from_row(row)

    def get(self, job_id: str, repo_name: str) -> DependencySnapshot | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM dependency_snapshots WHERE job_id = ? AND repo_name = ?",
                (job_id, repo_name),
            ).fetchone()
            return _snapshot_from_row(row) if row is not None else None

    def list_for_job(self, job_id: str) -> list[DependencySnapshot]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM dependency_snapshots WHERE job_id = ? ORDER BY repo_name",
                (job_id,),
            ).fetchall()
            return [_snapshot_from_row(r) for r in rows]


class EvaluationReportRepository:
    """Immutable evaluation report index."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    @property
    def store(self) -> SqliteStore:
        """Return the backing store for composing service-level operations."""
        return self._store

    def insert(self, report: EvaluationReportRecord) -> EvaluationReportRecord:
        values = (
            report.report_id, report.job_id, report.func_id, report.source_revision,
            json.dumps(report.revision_set, ensure_ascii=False, sort_keys=True),
            report.input_fingerprint, report.evidence_fingerprint,
            report.evaluator_version, report.protocol_version, report.rubric_version,
            report.selected_run_id, report.run_count, report.target_generation,
            report.completed_at, report.archive_path, report.manifest_sha256,
            json.dumps(report.summary, ensure_ascii=False, sort_keys=True),
        )
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM evaluation_reports WHERE report_id = ? OR job_id = ?",
                (report.report_id, report.job_id),
            ).fetchone()
            if existing is not None:
                frozen = _report_from_row(existing)
                if frozen == report:
                    return frozen
                raise ReportConflictError(
                    f"immutable report conflict: report_id={report.report_id!r} job_id={report.job_id!r}"
                )
            self._conn.execute(
                "INSERT INTO evaluation_reports (report_id, job_id, func_id, source_revision, "
                "revision_set_json, input_fingerprint, evidence_fingerprint, evaluator_version, "
                "protocol_version, rubric_version, selected_run_id, run_count, target_generation, "
                "completed_at, archive_path, manifest_sha256, summary_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                values,
            )
            return report

    def get(self, report_id: str) -> EvaluationReportRecord | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM evaluation_reports WHERE report_id = ?", (report_id,)
            ).fetchone()
            return _report_from_row(row) if row is not None else None

    def get_for_job(self, job_id: str) -> EvaluationReportRecord | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM evaluation_reports WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _report_from_row(row) if row is not None else None

    def latest_for_target(
        self, func_id: str, *, target_generation: int, input_fingerprint: str
    ) -> EvaluationReportRecord | None:
        """Return the newest immutable report matching one exact refresh target."""
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM evaluation_reports "
                "WHERE func_id = ? AND target_generation = ? AND input_fingerprint = ? "
                "ORDER BY completed_at DESC, report_id DESC LIMIT 1",
                (func_id, target_generation, input_fingerprint),
            ).fetchone()
            return _report_from_row(row) if row is not None else None

    def list_for_func(self, func_id: str, *, limit: int = 100) -> list[EvaluationReportRecord]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM evaluation_reports WHERE func_id = ? "
                "ORDER BY completed_at DESC, report_id DESC LIMIT ?",
                (func_id, limit),
            ).fetchall()
            return [_report_from_row(row) for row in rows]


class FunctionReportHeadRepository:
    """Function current pointer, desired target, and freshness projection."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def ensure(self, func_id: str) -> FunctionReportHead:
        with self._store._tx(immediate=True):
            now = utc_now()
            self._conn.execute(
                "INSERT OR IGNORE INTO function_report_heads (func_id, updated_at) VALUES (?, ?)",
                (func_id, now),
            )
            return _head_from_row(self._get_row(func_id))

    def get(self, func_id: str) -> FunctionReportHead | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM function_report_heads WHERE func_id = ?", (func_id,)
            ).fetchone()
            return _head_from_row(row) if row is not None else None

    def list_all(self) -> list[FunctionReportHead]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM function_report_heads ORDER BY func_id"
            ).fetchall()
            return [_head_from_row(row) for row in rows]

    def set_desired_target(
        self,
        func_id: str,
        *,
        revision: str,
        input_fingerprint: str,
        active_job_id: str | None,
        stale_reasons: tuple[str, ...] = (),
    ) -> FunctionReportHead:
        with self._store._tx(immediate=True):
            self.ensure(func_id)
            row = self._get_row(func_id)
            generation = int(row["desired_generation"]) + 1
            freshness = "MISSING" if row["current_report_id"] is None else "STALE_INPUT"
            self._conn.execute(
                "UPDATE function_report_heads SET desired_generation = ?, desired_revision = ?, "
                "desired_input_fingerprint = ?, freshness = ?, stale_reasons_json = ?, "
                "refresh_status = ?, active_job_id = ?, last_refresh_error = NULL, updated_at = ? "
                "WHERE func_id = ?",
                (
                    generation, revision, input_fingerprint, freshness,
                    json.dumps(list(stale_reasons), ensure_ascii=False),
                    "REFRESHING" if active_job_id else "IDLE", active_job_id, utc_now(), func_id,
                ),
            )
            return _head_from_row(self._get_row(func_id))

    def promote(
        self,
        report: EvaluationReportRecord,
        *,
        freshness: str,
        warn_at: str,
        expires_at: str,
    ) -> FunctionReportHead:
        with self._store._tx(immediate=True):
            row = self._get_row(report.func_id)
            if int(row["desired_generation"]) != report.target_generation:
                raise ReportPromotionError("SUPERSEDED_ON_ARRIVAL: desired generation changed")
            if row["desired_input_fingerprint"] != report.input_fingerprint:
                raise ReportPromotionError("SUPERSEDED_ON_ARRIVAL: desired input fingerprint changed")
            if row["active_job_id"] != report.job_id:
                raise ReportPromotionError("SUPERSEDED_ON_ARRIVAL: active Job changed")
            self._conn.execute(
                "UPDATE function_report_heads SET current_report_id = ?, freshness = ?, "
                "stale_reasons_json = '[]', warn_at = ?, expires_at = ?, refresh_status = 'IDLE', "
                "active_job_id = NULL, last_refresh_error = NULL, updated_at = ? WHERE func_id = ?",
                (report.report_id, freshness, warn_at, expires_at, utc_now(), report.func_id),
            )
            return _head_from_row(self._get_row(report.func_id))

    def promote_orphan(
        self,
        report: EvaluationReportRecord,
        *,
        expected_current_report_id: str | None,
        freshness: str,
        warn_at: str,
        expires_at: str,
    ) -> FunctionReportHead | None:
        """Promote a recovered report while the observed head is unchanged.

        This compare-and-set repair supports both a missing pointer and a stale
        pointer to an older report.  The observed current pointer, target
        generation and fingerprint are checked in the same write transaction
        so a startup scan cannot race a new refresh or overwrite a newer report.
        """
        with self._store._tx(immediate=True):
            row = self._get_row(report.func_id)
            active_job_id = row["active_job_id"]
            if row["current_report_id"] != expected_current_report_id:
                return None
            if row["current_report_id"] == report.report_id:
                return None
            if int(row["desired_generation"]) != report.target_generation:
                return None
            if row["desired_input_fingerprint"] != report.input_fingerprint:
                return None
            if active_job_id not in (None, report.job_id):
                return None
            self._conn.execute(
                "UPDATE function_report_heads SET current_report_id = ?, freshness = ?, "
                "stale_reasons_json = '[]', warn_at = ?, expires_at = ?, "
                "refresh_status = 'IDLE', active_job_id = NULL, "
                "last_refresh_error = NULL, updated_at = ? "
                "WHERE func_id = ? AND current_report_id IS ? "
                "AND desired_generation = ? AND desired_input_fingerprint = ? "
                "AND (active_job_id IS NULL OR active_job_id = ?)",
                (
                    report.report_id,
                    freshness,
                    warn_at,
                    expires_at,
                    utc_now(),
                    report.func_id,
                    expected_current_report_id,
                    report.target_generation,
                    report.input_fingerprint,
                    report.job_id,
                ),
            )
            if self._conn.execute("SELECT changes()").fetchone()[0] != 1:
                return None
            return _head_from_row(self._get_row(report.func_id))

    def update_freshness(
        self,
        func_id: str,
        *,
        freshness: str,
        stale_reasons: tuple[str, ...],
        warn_at: str | None,
        expires_at: str | None,
    ) -> FunctionReportHead:
        with self._store._tx(immediate=True):
            self._conn.execute(
                "UPDATE function_report_heads SET freshness = ?, stale_reasons_json = ?, "
                "warn_at = ?, expires_at = ?, updated_at = ? WHERE func_id = ?",
                (
                    freshness, json.dumps(list(stale_reasons), ensure_ascii=False),
                    warn_at, expires_at, utc_now(), func_id,
                ),
            )
            return _head_from_row(self._get_row(func_id))

    def mark_refresh_failed(self, func_id: str, job_id: str, error: str) -> FunctionReportHead:
        with self._store._tx(immediate=True):
            self._conn.execute(
                "UPDATE function_report_heads SET refresh_status = 'REFRESH_FAILED', "
                "active_job_id = NULL, last_refresh_error = ?, updated_at = ? "
                "WHERE func_id = ? AND active_job_id = ?",
                (error[:1000], utc_now(), func_id, job_id),
            )
            return _head_from_row(self._get_row(func_id))

    def bind_fingerprint(
        self,
        func_id: str,
        *,
        generation: int,
        job_id: str,
        input_fingerprint: str,
        stale_reasons: tuple[str, ...],
    ) -> FunctionReportHead:
        """Replace a provisional target only when this Job still owns the head."""
        with self._store._tx(immediate=True):
            row = self._get_row(func_id)
            if int(row["desired_generation"]) == generation and row["active_job_id"] == job_id:
                freshness = "MISSING" if row["current_report_id"] is None else "STALE_INPUT"
                self._conn.execute(
                    "UPDATE function_report_heads SET desired_input_fingerprint = ?, freshness = ?, "
                    "stale_reasons_json = ?, updated_at = ? WHERE func_id = ?",
                    (
                        input_fingerprint, freshness,
                        json.dumps(list(stale_reasons), ensure_ascii=False), utc_now(), func_id,
                    ),
                )
            return _head_from_row(self._get_row(func_id))

    def _get_row(self, func_id: str) -> sqlite3.Row:
        row = self._conn.execute(
            "SELECT * FROM function_report_heads WHERE func_id = ?", (func_id,)
        ).fetchone()
        if row is None:
            raise ReportPromotionError(f"Function head not found: {func_id}")
        return row


class FreshnessPolicyRepository:
    """Versioned global and FuncID-specific freshness policies."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def ensure_default(self) -> FreshnessPolicy:
        with self._store._tx(immediate=True):
            now = utc_now()
            self._conn.execute(
                "INSERT OR IGNORE INTO freshness_policies "
                "(scope_type, scope_key, max_age_days, warning_days, version, updated_at) "
                "VALUES ('global', '*', 30, 7, 1, ?)",
                (now,),
            )
            row = self._conn.execute(
                "SELECT * FROM freshness_policies WHERE scope_type = 'global' AND scope_key = '*'"
            ).fetchone()
            return _policy_from_row(row)

    def set(self, policy: FreshnessPolicy) -> FreshnessPolicy:
        if policy.scope_type not in {"global", "func"}:
            raise FreshnessPolicyError(f"invalid policy scope: {policy.scope_type}")
        if policy.max_age_days <= 0 or not 0 <= policy.warning_days < policy.max_age_days:
            raise FreshnessPolicyError("policy requires 0 <= warning_days < max_age_days")
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT * FROM freshness_policies WHERE scope_type = ? AND scope_key = ?",
                (policy.scope_type, policy.scope_key),
            ).fetchone()
            if row is not None and policy.version <= int(row["version"]):
                raise FreshnessPolicyError("policy version must increase")
            self._conn.execute(
                "INSERT INTO freshness_policies (scope_type, scope_key, max_age_days, "
                "warning_days, version, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(scope_type, scope_key) DO UPDATE SET "
                "max_age_days = excluded.max_age_days, warning_days = excluded.warning_days, "
                "version = excluded.version, updated_at = excluded.updated_at",
                (
                    policy.scope_type, policy.scope_key, policy.max_age_days,
                    policy.warning_days, policy.version, policy.updated_at,
                ),
            )
            return policy

    def get(self, scope_type: str, scope_key: str) -> FreshnessPolicy | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM freshness_policies WHERE scope_type = ? AND scope_key = ?",
                (scope_type, scope_key),
            ).fetchone()
            return _policy_from_row(row) if row is not None else None

    def effective_for(self, func_id: str) -> FreshnessPolicy | None:
        return self.get("func", func_id) or self.get("global", "*")

    def list_all(self) -> list[FreshnessPolicy]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM freshness_policies ORDER BY scope_type, scope_key"
            ).fetchall()
            return [_policy_from_row(row) for row in rows]


class SchedulerConfigRepository:
    """Singleton auto-scheduler configuration (schema v11).

    One row keyed by ``id = 1``. Validates structural invariants; whether an
    executor id is actually registered is checked by the app layer (which owns
    the executor registry). Updates require a strictly increasing ``version``.
    """

    _TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def ensure_default(self) -> SchedulerConfig:
        with self._store._tx(immediate=True):
            # Pre-v11 databases: add the failure-skip TTL column in place
            # (same in-place policy as the executor_params_json v11 migration).
            cols = {
                row["name"]
                for row in self._conn.execute(
                    "PRAGMA table_info(scheduler_config)"
                ).fetchall()
            }
            if "executor_params_json" not in cols:
                self._conn.execute(
                    "ALTER TABLE scheduler_config "
                    "ADD COLUMN executor_params_json TEXT NOT NULL DEFAULT '{}'"
                )
            if "failure_skip_ttl_seconds" not in cols:
                self._conn.execute(
                    "ALTER TABLE scheduler_config "
                    "ADD COLUMN failure_skip_ttl_seconds INTEGER NOT NULL DEFAULT 86400 "
                    "CHECK (failure_skip_ttl_seconds >= 0)"
                )
            self._conn.execute(
                "INSERT OR IGNORE INTO scheduler_config "
                "(id, enabled, start_times_json, parallel_tasks, daily_failure_limit, "
                "executor_priority_json, executor_quota_json, executor_params_json, "
                "failure_skip_ttl_seconds, version, updated_at) "
                "VALUES (1, 0, '[]', 1, 10, '[]', '{}', '{}', 86400, 1, ?)",
                (utc_now(),),
            )
            row = self._conn.execute(
                "SELECT * FROM scheduler_config WHERE id = 1"
            ).fetchone()
            return _scheduler_config_from_row(row)

    def get(self) -> SchedulerConfig:
        return self.ensure_default()

    def set(self, config: SchedulerConfig) -> SchedulerConfig:
        self._validate(config)
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT version FROM scheduler_config WHERE id = 1"
            ).fetchone()
            if row is not None and config.version <= int(row["version"]):
                raise SchedulerConfigError("scheduler config version must increase")
            self._conn.execute(
                "INSERT INTO scheduler_config (id, enabled, start_times_json, "
                "parallel_tasks, daily_failure_limit, executor_priority_json, "
                "executor_quota_json, executor_params_json, "
                "failure_skip_ttl_seconds, version, updated_at) "
                "VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET enabled = excluded.enabled, "
                "start_times_json = excluded.start_times_json, "
                "parallel_tasks = excluded.parallel_tasks, "
                "daily_failure_limit = excluded.daily_failure_limit, "
                "executor_priority_json = excluded.executor_priority_json, "
                "executor_quota_json = excluded.executor_quota_json, "
                "executor_params_json = excluded.executor_params_json, "
                "failure_skip_ttl_seconds = excluded.failure_skip_ttl_seconds, "
                "version = excluded.version, updated_at = excluded.updated_at",
                (
                    1 if config.enabled else 0,
                    json.dumps(list(config.start_times), ensure_ascii=False),
                    config.parallel_tasks,
                    config.daily_failure_limit,
                    json.dumps(list(config.executor_priority), ensure_ascii=False),
                    json.dumps(config.executor_quota, ensure_ascii=False, sort_keys=True),
                    json.dumps(config.executor_params, ensure_ascii=False, sort_keys=True),
                    config.failure_skip_ttl_seconds,
                    config.version,
                    config.updated_at,
                ),
            )
            return config

    def _validate(self, config: SchedulerConfig) -> None:
        if config.parallel_tasks < 1:
            raise SchedulerConfigError("parallel_tasks must be >= 1")
        if (
            isinstance(config.daily_failure_limit, bool)
            or not isinstance(config.daily_failure_limit, int)
            or config.daily_failure_limit < 1
        ):
            raise SchedulerConfigError("daily_failure_limit must be a positive integer")
        if (
            isinstance(config.failure_skip_ttl_seconds, bool)
            or not isinstance(config.failure_skip_ttl_seconds, int)
            or config.failure_skip_ttl_seconds < 0
        ):
            raise SchedulerConfigError(
                "failure_skip_ttl_seconds must be a non-negative integer"
            )
        for value in config.start_times:
            if not isinstance(value, str) or not self._TIME_RE.match(value):
                raise SchedulerConfigError(f"invalid start time (want HH:MM): {value!r}")
        seen: set[str] = set()
        for name in config.executor_priority:
            if not isinstance(name, str) or not name:
                raise SchedulerConfigError("executor_priority entries must be non-empty strings")
            if name in seen:
                raise SchedulerConfigError(f"duplicate executor in priority chain: {name!r}")
            seen.add(name)
        for name, quota in config.executor_quota.items():
            if isinstance(quota, bool) or not isinstance(quota, int) or quota < 0:
                raise SchedulerConfigError(f"quota for {name!r} must be a non-negative integer")
        if not isinstance(config.executor_params, dict):
            raise SchedulerConfigError("executor_params must be a mapping")
        for name, params in config.executor_params.items():
            if not isinstance(name, str) or not name:
                raise SchedulerConfigError(
                    "executor_params keys must be non-empty strings"
                )
            if not isinstance(params, dict):
                raise SchedulerConfigError(
                    f"executor_params for {name!r} must be a mapping"
                )
            for key, value in params.items():
                if not isinstance(key, str) or not key:
                    raise SchedulerConfigError(
                        f"executor_params[{name!r}] keys must be non-empty strings"
                    )
                if isinstance(value, (dict, list)):
                    raise SchedulerConfigError(
                        f"executor_params[{name!r}][{key!r}] must be a scalar"
                    )


class RefreshTargetRepository:
    """Manual-refresh generation and deduplication state."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    @property
    def store(self) -> SqliteStore:
        return self._store

    def create_active(
        self,
        *,
        job_id: str,
        func_id: str,
        desired_revision: str,
        revision_set: dict[str, str],
        provisional_fingerprint: str,
        dedupe_key: str,
        stale_reasons: tuple[str, ...],
    ) -> tuple[RefreshTarget, bool]:
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE dedupe_key = ? AND status = 'ACTIVE'",
                (dedupe_key,),
            ).fetchone()
            if existing is not None:
                return _refresh_target_from_row(existing), False
            now = utc_now()
            self._conn.execute(
                "INSERT OR IGNORE INTO function_report_heads (func_id, updated_at) VALUES (?, ?)",
                (func_id, now),
            )
            head = self._conn.execute(
                "SELECT * FROM function_report_heads WHERE func_id = ?", (func_id,)
            ).fetchone()
            generation = int(head["desired_generation"]) + 1
            freshness = "MISSING" if head["current_report_id"] is None else "STALE_INPUT"
            self._conn.execute(
                "UPDATE function_report_heads SET desired_generation = ?, desired_revision = ?, "
                "desired_input_fingerprint = ?, freshness = ?, stale_reasons_json = ?, "
                "refresh_status = 'REFRESHING', active_job_id = ?, last_refresh_error = NULL, "
                "updated_at = ? WHERE func_id = ?",
                (
                    generation, desired_revision, provisional_fingerprint, freshness,
                    json.dumps(list(stale_reasons), ensure_ascii=False), job_id, now, func_id,
                ),
            )
            self._conn.execute(
                "INSERT INTO refresh_targets (job_id, func_id, generation, desired_revision, "
                "revision_set_json, provisional_fingerprint, input_fingerprint, evidence_fingerprint, "
                "dedupe_key, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?, 'ACTIVE', ?, ?)",
                (
                    job_id, func_id, generation, desired_revision,
                    json.dumps(revision_set, ensure_ascii=False, sort_keys=True),
                    provisional_fingerprint, dedupe_key, now, now,
                ),
            )
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _refresh_target_from_row(row), True

    def get(self, job_id: str) -> RefreshTarget | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _refresh_target_from_row(row) if row is not None else None

    def get_active_by_dedupe(self, dedupe_key: str) -> RefreshTarget | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE dedupe_key = ? AND status = 'ACTIVE'",
                (dedupe_key,),
            ).fetchone()
            return _refresh_target_from_row(row) if row is not None else None

    def bind_fingerprints(
        self, job_id: str, *, input_fingerprint: str, evidence_fingerprint: str
    ) -> RefreshTarget:
        with self._store._tx(immediate=True):
            self._conn.execute(
                "UPDATE refresh_targets SET input_fingerprint = ?, evidence_fingerprint = ?, "
                "updated_at = ? WHERE job_id = ? AND status = 'ACTIVE'",
                (input_fingerprint, evidence_fingerprint, utc_now(), job_id),
            )
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            return _refresh_target_from_row(row)

    def update_revision_set(
        self, job_id: str, revision_set: dict[str, str]
    ) -> RefreshTarget:
        """Persist an explicit workspace revision refresh for report metadata."""
        with self._store._tx(immediate=True):
            self._conn.execute(
                "UPDATE refresh_targets SET revision_set_json = ?, updated_at = ? "
                "WHERE job_id = ?",
                (
                    json.dumps(revision_set, ensure_ascii=False, sort_keys=True),
                    utc_now(), job_id,
                ),
            )
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(job_id)
            return _refresh_target_from_row(row)

    def reactivate_for_retry(self, job_id: str) -> RefreshTarget | None:
        """Restore refresh ownership when retrying the same unsuperseded target.

        A failed target may be reactivated only while its generation, revision
        and effective fingerprint still describe the Function head and no
        different Job owns that head.  The target and head updates share one
        transaction so retry cannot overwrite a newer manual refresh.
        """
        with self._store._tx(immediate=True):
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            if row is None or row["status"] not in {"ACTIVE", "FAILED"}:
                return None
            job = self._conn.execute(
                "SELECT status FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            if job is None or job["status"] != "queued":
                return None
            head = self._conn.execute(
                "SELECT * FROM function_report_heads WHERE func_id = ?", (row["func_id"],)
            ).fetchone()
            effective_fingerprint = row["input_fingerprint"] or row["provisional_fingerprint"]
            if (
                head is None
                or int(head["desired_generation"]) != int(row["generation"])
                or head["desired_revision"] != row["desired_revision"]
                or head["desired_input_fingerprint"] != effective_fingerprint
                or head["active_job_id"] not in (None, job_id)
            ):
                return None
            self._conn.execute(
                "UPDATE refresh_targets SET status = 'ACTIVE', updated_at = ? "
                "WHERE job_id = ? AND status IN ('ACTIVE', 'FAILED')",
                (utc_now(), job_id),
            )
            self._conn.execute(
                "UPDATE function_report_heads SET refresh_status = 'REFRESHING', "
                "active_job_id = ?, last_refresh_error = NULL, updated_at = ? "
                "WHERE func_id = ? AND desired_generation = ? "
                "AND desired_revision = ? AND desired_input_fingerprint = ? "
                "AND (active_job_id IS NULL OR active_job_id = ?)",
                (
                    job_id,
                    utc_now(),
                    row["func_id"],
                    row["generation"],
                    row["desired_revision"],
                    effective_fingerprint,
                    job_id,
                ),
            )
            if self._conn.execute("SELECT changes()").fetchone()[0] != 1:
                return None
            refreshed = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _refresh_target_from_row(refreshed)

    def finish(self, job_id: str, *, status: str) -> RefreshTarget | None:
        if status not in {"COMPLETED", "FAILED"}:
            raise ValueError(f"invalid refresh target terminal status: {status}")
        with self._store._tx(immediate=True):
            self._conn.execute(
                "UPDATE refresh_targets SET status = ?, updated_at = ? "
                "WHERE job_id = ? AND status = 'ACTIVE'",
                (status, utc_now(), job_id),
            )
            row = self._conn.execute(
                "SELECT * FROM refresh_targets WHERE job_id = ?", (job_id,)
            ).fetchone()
            return _refresh_target_from_row(row) if row is not None else None


class ReportDeltaRepository:
    """Immutable per-report delta index."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def insert(self, delta: ReportDelta) -> ReportDelta:
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM report_deltas WHERE report_id = ?", (delta.report_id,)
            ).fetchone()
            if existing is not None:
                frozen = _report_delta_from_row(existing)
                if frozen == delta:
                    return frozen
                raise ReportConflictError(f"report delta conflict: {delta.report_id}")
            self._conn.execute(
                "INSERT INTO report_deltas (report_id, previous_report_id, summary_json, details_path) "
                "VALUES (?, ?, ?, ?)",
                (
                    delta.report_id, delta.previous_report_id,
                    json.dumps(delta.summary, ensure_ascii=False, sort_keys=True), delta.details_path,
                ),
            )
            return delta

    def get(self, report_id: str) -> ReportDelta | None:
        with self._store._tx():
            row = self._conn.execute(
                "SELECT * FROM report_deltas WHERE report_id = ?", (report_id,)
            ).fetchone()
            return _report_delta_from_row(row) if row is not None else None


class FindingLedgerRepository:
    """Per-FuncID Finding lifecycle tracking (0.2.1 S3)."""

    # Mirrors kernel.contracts.HISTORY_DISPOSITION_EXIT_ACTIONS; the store
    # layer intentionally stays free of kernel imports.
    EXIT_ACTIONS = frozenset({"refuted", "superseded", "out_of_scope"})

    def __init__(self, store: SqliteStore) -> None:
        self._store = store
        self._conn = store._conn

    def get_active(self, func_id: str) -> list[dict[str, Any]]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM finding_ledger WHERE func_id = ? AND status = 'active' "
                "ORDER BY first_seen_at",
                (func_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_all(self, func_id: str) -> list[dict[str, Any]]:
        with self._store._tx():
            rows = self._conn.execute(
                "SELECT * FROM finding_ledger WHERE func_id = ? ORDER BY first_seen_at",
                (func_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def upsert_finding(
        self,
        *,
        finding_id: str,
        func_id: str,
        criterion_id: str,
        severity: str,
        message: str,
        run_id: str,
        executor: str,
    ) -> None:
        now = utc_now()
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM finding_ledger WHERE finding_id = ?",
                (finding_id,),
            ).fetchone()
            if existing is None:
                self._conn.execute(
                    "INSERT INTO finding_ledger "
                    "(finding_id, func_id, criterion_id, severity, message, status, "
                    " first_seen_run_id, first_seen_at, last_confirmed_run_id, "
                    " last_confirmed_at, confirmation_count, executor_set) "
                    "VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, 1, ?)",
                    (
                        finding_id, func_id, criterion_id, severity, message,
                        run_id, now, run_id, now,
                        json.dumps([executor]),
                    ),
                )
            else:
                executor_set = json.loads(existing["executor_set"] or "[]")
                if executor not in executor_set:
                    executor_set.append(executor)
                # Projection retries re-run the same selected run; without this
                # guard a retried projection would double-count confirmations.
                if existing["last_confirmed_run_id"] == run_id:
                    self._conn.execute(
                        "UPDATE finding_ledger SET "
                        "  executor_set = ?, "
                        "  status = 'active', "
                        "  severity = ?, "
                        "  message = ? "
                        "WHERE finding_id = ?",
                        (
                            json.dumps(executor_set),
                            severity, message, finding_id,
                        ),
                    )
                else:
                    self._conn.execute(
                        "UPDATE finding_ledger SET "
                        "  last_confirmed_run_id = ?, "
                        "  last_confirmed_at = ?, "
                        "  confirmation_count = confirmation_count + 1, "
                        "  executor_set = ?, "
                        "  status = 'active', "
                        "  severity = ?, "
                        "  message = ? "
                        "WHERE finding_id = ?",
                        (
                            run_id, now, json.dumps(executor_set),
                            severity, message, finding_id,
                        ),
                    )

    def apply_disposition(
        self,
        *,
        finding_id: str,
        action: str,
        run_id: str,
        basis: str = "",
    ) -> bool:
        """Apply one model history disposition to a ledger row (0.2.1 S4).

        Exit actions (``refuted`` / ``superseded`` / ``out_of_scope``) move the
        row out of the active set; ``confirmed`` / ``pending`` only append the
        audit entry. Every action lands in ``disposition_history`` so the
        convergence metrics can observe flips. Re-projecting the same run does
        not duplicate entries. Returns True when a row was updated.
        """
        now = utc_now()
        exit_actions = self.EXIT_ACTIONS
        with self._store._tx(immediate=True):
            existing = self._conn.execute(
                "SELECT * FROM finding_ledger WHERE finding_id = ?",
                (finding_id,),
            ).fetchone()
            if existing is None:
                return False
            try:
                history = json.loads(existing["disposition_history"] or "[]")
            except json.JSONDecodeError:
                history = []
            if any(
                isinstance(entry, dict)
                and entry.get("run_id") == run_id
                and entry.get("action") == action
                for entry in history
            ):
                return False
            entry = {
                "run_id": run_id, "action": action, "basis": basis, "at": now,
            }
            if action in exit_actions:
                self._conn.execute(
                    "UPDATE finding_ledger SET status = ?, "
                    "disposition_history = json_insert(disposition_history, "
                    "'$[#]', json(?)) "
                    "WHERE finding_id = ?",
                    (action, json.dumps(entry), finding_id),
                )
            else:
                self._conn.execute(
                    "UPDATE finding_ledger SET "
                    "disposition_history = json_insert(disposition_history, "
                    "'$[#]', json(?)) "
                    "WHERE finding_id = ?",
                    (json.dumps(entry), finding_id),
                )
            return True

    def mark_resolved(self, func_id: str, active_finding_ids: set[str], run_id: str) -> int:
        """Mark active findings NOT in the current run as resolved. Returns count."""
        now = utc_now()
        with self._store._tx(immediate=True):
            rows = self._conn.execute(
                "SELECT finding_id FROM finding_ledger "
                "WHERE func_id = ? AND status = 'active'",
                (func_id,),
            ).fetchall()
            resolved_count = 0
            for row in rows:
                if row["finding_id"] not in active_finding_ids:
                    disposition = json.dumps({
                        "run_id": run_id, "action": "resolved", "at": now,
                    })
                    self._conn.execute(
                        "UPDATE finding_ledger SET status = 'resolved', "
                        "disposition_history = json_insert(disposition_history, "
                        "'$[#]', json(?)) "
                        "WHERE finding_id = ?",
                        (disposition, row["finding_id"]),
                    )
                    resolved_count += 1
            return resolved_count
