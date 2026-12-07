"""Tests for bounded Observation Correction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from spec_eval.kernel.errors import (
    DEFECT_KEYS_DEGRADED_PUBLISH_CODES,
    OBSERVATION_POST_CORRECTION_WARNING_CODES,
    TypedError,
    compute_confidence,
    is_post_correction_warning,
)
from spec_eval.kernel.machine_contract import (
    build_aggregation_correction_machine_contract,
    build_correction_machine_contract,
)
from spec_eval.kernel.normalize import (
    NormalizationResult,
    normalize_aggregation_evidence_rows,
    rederive_aggregation_finding_ids,
)
from spec_eval.kernel.schema_gen import build_envelope_schema
from spec_eval.service.executors import contract as C
from spec_eval.service.pipeline.correction import (
    apply_deterministic_correction,
    apply_json_patch,
    coerce_allowed_value_shapes,
    evidence_catalog_map,
    is_deterministic_error,
    is_fatal_error,
    is_model_correction_error,
    resolve_typed_error_json_path,
    resolve_typed_error_json_paths,
    typed_error_json_path,
    uncovered_correction_paths,
    validate_patch_evidence_refs,
    validate_patch_scope,
    validate_patch_values,
)
from spec_eval.service.pipeline.aggregation_correction import (
    build_aggregation_correction_context,
)
from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
from spec_eval.service.pipeline.confidence_warnings import (
    load_post_correction_warning_records,
    load_post_correction_warnings,
    record_post_correction_warnings,
)


class CorrectionFlowTest(unittest.TestCase):
    def test_severity_floor_is_raised_deterministically(self) -> None:
        document = {
            "criterion_results": [{
                "criterion_id": "CORRECTNESS-SOURCE-SUPPORT",
                "findings": [{
                    "finding_id": "SEM-1",
                    "severity": "Major",
                }],
            }],
        }
        error = TypedError(
            "SEVERITY_BELOW_FLOOR",
            "aggregation.criterion_results[CORRECTNESS-SOURCE-SUPPORT].findings[].severity",
            entity_type="finding",
            entity_id="SEM-1",
            expected="severity >= Critical for conclusion CONTRADICTED",
            actual="Major",
        )

        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )

        self.assertFalse(unresolved)
        self.assertEqual(
            corrected["criterion_results"][0]["findings"][0]["severity"],
            "Critical",
        )
        self.assertTrue(changes)
        self.assertTrue(is_deterministic_error(error))
        self.assertFalse(is_model_correction_error(error))

    def test_severity_floor_repair_does_not_invoke_model_correction(self) -> None:
        class Executor:
            def __init__(self) -> None:
                self.calls = 0

            def execute(self, work, emit, cancel=None):
                self.calls += 1
                if work.prompt_extras.get("mode") == "correct":
                    raise AssertionError("severity repair must not invoke Correction")
                return C.ExecutionResult(
                    status=C.STATUS_COMPLETED,
                    observation={
                        "criterion_results": [{
                            "criterion_id": "CORRECTNESS-SOURCE-SUPPORT",
                            "findings": [{
                                "finding_id": "SEM-1",
                                "severity": "Major",
                            }],
                        }],
                    },
                )

        class Events:
            def __init__(self) -> None:
                self.rows = []

            def append(self, job_id, event_type, payload):
                self.rows.append((event_type, payload))

        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            (run_dir / "work-items.json").write_text(
                json.dumps({"items": []}), encoding="utf-8",
            )
            executor = Executor()
            events = Events()
            published = []
            work = C.WorkItemInput(
                job_id="job",
                func_id="01-01-01",
                run_id="run-1",
                work_item_id="aggregation:final",
                work_item={
                    "observation_type": "aggregation",
                    "observation_profile": "aggregation",
                    "input_resources": [],
                },
                run_dir=str(run_dir),
                input_paths=(),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir),
                skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={"payload_kind": "aggregation"},
            )

            def normalize(document):
                return NormalizationResult(document=document)

            def validate(document):
                severity = document["criterion_results"][0]["findings"][0][
                    "severity"
                ]
                if severity == "Critical":
                    return []
                return [TypedError(
                    "SEVERITY_BELOW_FLOOR",
                    "aggregation.criterion_results[CORRECTNESS-SOURCE-SUPPORT]"
                    ".findings[].severity",
                    entity_type="finding",
                    entity_id="SEM-1",
                    expected=(
                        "severity >= Critical for conclusion CONTRADICTED"
                    ),
                    actual=severity,
                )]

            flow = JudgmentFlow(
                ctx=SimpleNamespace(
                    run_dir=run_dir, job_id="job", run_id="run-1",
                ),
                executor=executor,
                jobs=SimpleNamespace(),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=normalize,
                validate=validate,
                base_contract=work.prompt_extras,
                on_publish=published.append,
                fingerprint="fingerprint",
                stage_event="aggregation_completed",
            )

        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(outcome.published)
        self.assertEqual(executor.calls, 1)
        self.assertEqual(
            published[0]["criterion_results"][0]["findings"][0]["severity"],
            "Critical",
        )
        self.assertIn(
            "candidate_deterministic_repaired",
            [event_type for event_type, _payload in events.rows],
        )

    def test_post_correction_warning_sidecar_is_idempotent(self) -> None:
        warnings = [
            TypedError(
                "UNIT_ROW_INVALID",
                "observation.claim_reviews[claim-1].unit_reviews",
                entity_type="claim",
                entity_id="claim-1",
                repairability="SERVICE_NORMALIZATION",
            ),
            TypedError(
                "UNIT_CLAIM_OUTCOME_CONFLICT",
                "observation.claim_reviews[claim-1].unit_reviews",
                entity_type="claim",
                entity_id="claim-1",
                repairability="SERVICE_NORMALIZATION",
            ),
            TypedError(
                "GAP_UNEXPECTED_FOR_NON_NV",
                "observation.claim_reviews[claim-1].verification_gap",
                entity_type="claim",
                entity_id="claim-1",
                repairability="SERVICE_NORMALIZATION",
            ),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            record_post_correction_warnings(run_dir, "function-global", warnings)
            record_post_correction_warnings(run_dir, "function-global", warnings)
            records = load_post_correction_warning_records(run_dir)
            typed = load_post_correction_warnings(run_dir)
            confidence = compute_confidence(typed)

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["work_item_id"], "function-global")
        self.assertEqual(
            [error.code for error in typed],
            ["UNIT_ROW_INVALID", "UNIT_CLAIM_OUTCOME_CONFLICT"],
        )
        self.assertEqual(confidence["confidence_score"], 75)
        self.assertEqual(confidence["deduction_total"], 25)

    def test_failed_publish_callback_does_not_mark_work_validated(self) -> None:
        class Executor:
            def execute(self, work, emit, cancel=None):
                return C.ExecutionResult(
                    status=C.STATUS_COMPLETED,
                    observation={"criterion_results": []},
                )

        class Events:
            def append(self, job_id, event_type, payload):
                pass

        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            (run_dir / "work-items.json").write_text(
                json.dumps({"items": []}), encoding="utf-8",
            )
            work = C.WorkItemInput(
                job_id="job", func_id="01-01-01", run_id="run-1",
                work_item_id="aggregation:final",
                work_item={"observation_type": "aggregation"},
                run_dir=str(run_dir), input_paths=(),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir), skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={"payload_kind": "aggregation"},
            )
            flow = JudgmentFlow(
                ctx=SimpleNamespace(
                    run_dir=run_dir, job_id="job", run_id="run-1",
                ),
                executor=Executor(), jobs=SimpleNamespace(), events=Events(),
            )

            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda document: NormalizationResult(document=document),
                validate=lambda document: [],
                base_contract=work.prompt_extras,
                on_publish=lambda document: False,
                fingerprint="fingerprint",
                stage_event="aggregation_completed",
            )

            run_state = json.loads(
                (run_dir / "run-state.json").read_text(encoding="utf-8")
            )

        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertFalse(outcome.published)
        self.assertNotEqual(
            run_state["pseudo_work_item_states"]["aggregation:final"],
            "VALIDATED",
        )

    def test_duplicate_finding_key_exposes_all_coordinated_patch_paths(self) -> None:
        document = {
            "criterion_results": [
                {"criterion_id": "C-1", "findings": [{"key": "dup"}]},
                {"criterion_id": "C-2", "findings": [{"key": "dup"}]},
            ],
            "defect_ownership": [
                {"defect_key": "d-1", "finding_keys": ["dup", "other"]},
            ],
        }
        paths = resolve_typed_error_json_paths(document, TypedError(
            "FINDING_KEY_DUPLICATE", "$.criterion_results",
            entity_type="finding", entity_id="dup",
        ))
        self.assertEqual(paths, [
            "/criterion_results/0/findings/0/key",
            "/criterion_results/1/findings/0/key",
            "/defect_ownership/0/finding_keys",
        ])

    def test_duplicate_observation_lists_are_repaired_without_model(self) -> None:
        document = {
            "observations": [{
                "criterion_ids": ["C-1", "C-1"],
                "check_ids": ["check-1", "check-1"],
                "claim_ids": ["claim-1", "claim-1"],
            }],
            "claim_reviews": [{
                "criterion_ids": ["C-1", "C-1"],
                "evidence_ids": ["EV-1", "EV-1"],
                "defect_keys": [],
                "unit_reviews": [{"evidence_ids": ["EV-1", "EV-1"]}],
            }],
        }
        paths = (
            "observation.observations[0].criterion_ids",
            "observation.observations[0].check_ids",
            "observation.observations[0].claim_ids",
            "observation.claim_reviews[0].criterion_ids",
            "observation.claim_reviews[0].evidence_ids",
            "observation.claim_reviews[0].unit_reviews[0].evidence_ids",
        )
        errors = [
            TypedError("OBSERVATION_FIELD_INVALID", path)
            for path in paths
        ]

        corrected, changes, unresolved = apply_deterministic_correction(
            document, errors
        )

        self.assertFalse(unresolved)
        self.assertEqual(corrected["observations"][0]["criterion_ids"], ["C-1"])
        self.assertEqual(corrected["observations"][0]["check_ids"], ["check-1"])
        self.assertEqual(corrected["observations"][0]["claim_ids"], ["claim-1"])
        self.assertEqual(corrected["claim_reviews"][0]["criterion_ids"], ["C-1"])
        self.assertEqual(corrected["claim_reviews"][0]["evidence_ids"], ["EV-1"])
        self.assertEqual(
            corrected["claim_reviews"][0]["unit_reviews"][0]["evidence_ids"],
            ["EV-1"],
        )
        self.assertEqual(len(changes), len(paths))

    def test_duplicate_repair_rejects_unowned_list_fields(self) -> None:
        document = {"observations": [{"notes": ["same", "same"]}]}
        error = TypedError(
            "OBSERVATION_FIELD_INVALID",
            "observation.observations[0].notes",
        )

        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )

        self.assertEqual(corrected, document)
        self.assertEqual(changes, [])
        self.assertEqual(unresolved, [error])

    def test_primary_criterion_is_added_to_observation_criteria_without_model(self) -> None:
        document = {
            "observations": [{
                "local_outcome": "MISSING",
                "criterion_ids": ["DESIGN-IMPACT-COVERAGE"],
                "defect_key": "missing.build_config_entry",
                "primary_criterion_id": "SPEC-TRACEABILITY",
            }],
        }
        error = TypedError(
            "DEFECT_KEYS_INVALID",
            "observation.observations[0].primary_criterion_id",
            entity_type="defect",
            entity_id="missing.build_config_entry",
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )
        self.assertFalse(unresolved)
        self.assertEqual(
            corrected["observations"][0]["criterion_ids"],
            ["DESIGN-IMPACT-COVERAGE", "SPEC-TRACEABILITY"],
        )
        self.assertTrue(changes)

    def test_defect_key_is_mapped_from_claim_owner_without_model(self) -> None:
        document = {
            "claim_reviews": [{
                "claim_id": "design/RISK-290",
                "local_outcome": "MISSING",
                "defect_keys": ["risk.cross-platform-mitigation-unbounded"],
            }],
            "observations": [{
                "claim_ids": ["design/RISK-290"],
                "local_outcome": "MISSING",
                "defect_key": "design.state-recovery-coverage-incomplete",
            }],
        }
        error = TypedError(
            "DEFECT_KEY_UNDEFINED",
            "observation.claim_reviews[0].defect_keys",
            entity_type="defect",
            entity_id="risk.cross-platform-mitigation-unbounded",
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )
        self.assertFalse(unresolved)
        self.assertEqual(
            corrected["claim_reviews"][0]["defect_keys"],
            ["design.state-recovery-coverage-incomplete"],
        )
        self.assertTrue(changes)

    def test_missing_observation_defect_fields_are_backfilled_without_model(self) -> None:
        # issue #97: SERVICE_NORMALIZATION promises a silent deterministic fix,
        # but the handler could only canonicalize existing values, so missing
        # defect fields were folded into the single model Correction turn and
        # 15 jobs died CORRECTION_INVALID_TERMINAL.  Backfill them instead.
        document = {
            "observations": [
                {
                    "observation_id": "OBS-1",
                    "local_outcome": "CONFLICT",
                    "criterion_ids": ["CORRECTNESS-SOURCE-SUPPORT"],
                    "defect_key": None,
                    "primary_criterion_id": None,
                },
                {
                    "observation_id": "OBS-2",
                    "local_outcome": "MISSING",
                    "criterion_ids": ["SPEC-TRACEABILITY"],
                    "defect_key": "   ",
                    "primary_criterion_id": "SPEC-TRACEABILITY",
                },
            ],
        }
        errors = [
            TypedError(
                "DEFECT_KEYS_INVALID",
                "observation.observations[0].defect_key",
                entity_type="observation", entity_id="OBS-1",
                expected="snake_case defect key for adverse outcome",
            ),
            TypedError(
                "DEFECT_KEYS_INVALID",
                "observation.observations[0].primary_criterion_id",
                entity_type="defect", entity_id="",
                expected="primary criterion for adverse outcome",
            ),
            TypedError(
                "DEFECT_KEYS_INVALID",
                "observation.observations[1].defect_key",
                entity_type="observation", entity_id="OBS-2",
                expected="snake_case defect key for adverse outcome",
            ),
        ]
        corrected, changes, unresolved = apply_deterministic_correction(
            document, errors
        )
        self.assertFalse(unresolved)
        self.assertEqual(
            corrected["observations"][0]["defect_key"],
            "unresolved-observation-obs-1",
        )
        self.assertEqual(
            corrected["observations"][0]["primary_criterion_id"],
            "CORRECTNESS-SOURCE-SUPPORT",
        )
        self.assertEqual(
            corrected["observations"][1]["defect_key"],
            "unresolved-observation-obs-2",
        )
        # A backfilled key must not be reshipped as the reserved prefix.
        self.assertFalse(
            corrected["observations"][0]["defect_key"].startswith("service.")
        )
        self.assertEqual(len(changes), 3)

    def test_missing_primary_backfill_requires_declared_criteria(self) -> None:
        document = {
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "CONFLICT",
                "criterion_ids": [],
                "defect_key": "conflict.no-criteria-declared",
                "primary_criterion_id": None,
            }],
        }
        error = TypedError(
            "DEFECT_KEYS_INVALID",
            "observation.observations[0].primary_criterion_id",
            entity_type="defect", entity_id="conflict.no-criteria-declared",
            expected="primary criterion for adverse outcome",
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )
        self.assertEqual(unresolved, [error])
        self.assertEqual(changes, [])
        self.assertIsNone(corrected["observations"][0]["primary_criterion_id"])

    def test_malformed_defect_key_stays_with_model_correction(self) -> None:
        # A non-empty key the model wrote is never replaced by the synthetic
        # backfill: canonicalize when possible, otherwise leave it to the
        # bounded Correction turn.
        document = {
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "CONFLICT",
                "criterion_ids": ["SPEC-TRACEABILITY"],
                "defect_key": "Spec Claims Conflict",
                "primary_criterion_id": "SPEC-TRACEABILITY",
            }],
        }
        error = TypedError(
            "DEFECT_KEYS_INVALID",
            "observation.observations[0].defect_key",
            entity_type="observation", entity_id="OBS-1",
            expected="snake_case defect key for adverse outcome",
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error]
        )
        self.assertEqual(unresolved, [error])
        self.assertEqual(changes, [])
        self.assertEqual(
            corrected["observations"][0]["defect_key"], "Spec Claims Conflict"
        )

    def test_uncovered_correction_paths_reports_missed_targets(self) -> None:
        document = {
            "observations": [
                {"observation_id": "OBS-1", "defect_key": None},
                {"observation_id": "OBS-2", "check_ids": ["claim_source_support"]},
            ],
        }
        errors = [{
            "code": "DEFECT_KEYS_INVALID",
            "path": "observation.observations[0].defect_key",
            "entity_type": "observation", "entity_id": "OBS-1",
        }]
        unrelated = [{
            "op": "replace",
            "path": "/observations/1/check_ids/-",
            "value": json.dumps("claim_source_consistent"),
        }]
        self.assertEqual(
            uncovered_correction_paths(document, errors, unrelated),
            ["/observations/0/defect_key"],
        )
        covering = [{
            "op": "replace",
            "path": "/observations/0/defect_key",
            "value": json.dumps("fixed.defect"),
        }]
        self.assertEqual(uncovered_correction_paths(document, errors, covering), [])

    def test_json_patch_decodes_transport_values(self) -> None:
        result = apply_json_patch(
            {"claim_reviews": [{"defect_keys": []}]},
            [{
                "op": "replace",
                "path": "/claim_reviews/0/defect_keys",
                "value": json.dumps(["defect.one"]),
            }],
        )
        self.assertEqual(result["claim_reviews"][0]["defect_keys"], ["defect.one"])

    def test_json_patch_preserves_plain_string_values(self) -> None:
        result = apply_json_patch(
            {"criterion_results": [{"findings": [{"severity": "Major"}]}]},
            [{
                "op": "replace",
                "path": "/criterion_results/0/findings/0/severity",
                "value": "Critical",
            }],
        )
        self.assertEqual(
            result["criterion_results"][0]["findings"][0]["severity"],
            "Critical",
        )

    def test_patch_scope_blocks_identity_changes(self) -> None:
        violations = validate_patch_scope(
            [{"op": "replace", "path": "/func_id", "value": json.dumps("x")}],
            allowed_paths=["/claim_reviews/0/defect_keys"],
            immutable_paths=["/func_id"],
        )
        self.assertTrue(violations)

    def test_patch_values_enforce_criterion_allowlist(self) -> None:
        path = "/observations/0/criterion_ids"
        self.assertEqual(
            validate_patch_values(
                [{"path": path, "value": json.dumps([
                    "CORRECTNESS-SOURCE-SUPPORT"
                ])}],
                allowed_values_by_path={
                    path: {
                        "field_type": "list",
                        "values": ["CORRECTNESS-SOURCE-SUPPORT"],
                    },
                },
            ),
            [],
        )
        self.assertTrue(
            validate_patch_values(
                [{"path": path, "value": json.dumps([
                    "SPEC-CROSS-DOC-CONSISTENCY"
                ])}],
                allowed_values_by_path={
                    path: {
                        "field_type": "list",
                        "values": ["CORRECTNESS-SOURCE-SUPPORT"],
                    },
                },
            )
        )

    def test_patch_values_accept_scalar_contract_fields(self) -> None:
        # issue #100: the ownership primary is a scalar field; the old
        # array-shaped constraint deadlocked the channel because no patch
        # value could satisfy both the value check and the field schema.
        path = "/defect_ownership/26/primary_criterion_id"
        allowed = {
            path: {
                "field_type": "scalar",
                "values": ["SPEC-RULE-COMPLETENESS", "SPEC-TRACEABILITY"],
            },
        }
        # The exact double-encoded transport value from job 61584665: one
        # JSON decode yields the bare id string.
        self.assertEqual(
            validate_patch_values(
                [{"path": path, "value": '"SPEC-RULE-COMPLETENESS"'}],
                allowed_values_by_path=allowed,
            ),
            [],
        )
        self.assertEqual(
            validate_patch_values(
                [{"path": path, "value": json.dumps("SPEC-TRACEABILITY")}],
                allowed_values_by_path=allowed,
            ),
            [],
        )
        self.assertEqual(
            validate_patch_values(
                [{"path": path, "value": json.dumps(["SPEC-TRACEABILITY"])}],
                allowed_values_by_path=allowed,
            ),
            [],
        )
        self.assertTrue(validate_patch_values(
            [{"path": path, "value": json.dumps([
                "SPEC-TRACEABILITY", "SPEC-RULE-COMPLETENESS",
            ])}],
            allowed_values_by_path=allowed,
        ))
        self.assertTrue(validate_patch_values(
            [{"path": path, "value": json.dumps("SPEC-SCOPE-BOUNDARY")}],
            allowed_values_by_path=allowed,
        ))

    def test_coerce_allowed_value_shapes_unwraps_scalar_arrays(self) -> None:
        document = {"defect_ownership": [
            {"defect_key": "k1", "primary_criterion_id": ["SPEC-TRACEABILITY"]},
            {"defect_key": "k2", "primary_criterion_id": "SPEC-RULE-COMPLETENESS"},
        ]}
        changes = coerce_allowed_value_shapes(
            document,
            {"/defect_ownership/0/primary_criterion_id": {
                "field_type": "scalar", "values": ["SPEC-TRACEABILITY"],
            }},
        )
        self.assertEqual(changes, [
            "/defect_ownership/0/primary_criterion_id: unwrapped "
            "single-element array",
        ])
        self.assertEqual(
            document["defect_ownership"][0]["primary_criterion_id"],
            "SPEC-TRACEABILITY",
        )
        self.assertEqual(
            document["defect_ownership"][1]["primary_criterion_id"],
            "SPEC-RULE-COMPLETENESS",
        )

    def test_defect_primary_missing_is_backfilled_from_owned_findings(self) -> None:
        # issue #100 (job 61584665): the ownership primary is derivable from
        # the criterion that owns the defect's findings when that ownership is
        # unambiguous; ambiguous or unowned defects stay with the model turn.
        document = {
            "criterion_results": [
                {"criterion_id": "SPEC-RULE-COMPLETENESS", "findings": [
                    {"finding_id": "SEM-c1758fa3c48b37dadc2aabee"},
                ]},
                {"criterion_id": "SPEC-TRACEABILITY", "findings": [
                    {"finding_id": "SEM-080a405a20e08bb73d2be989"},
                    {"finding_id": "SEM-shared00000000000000002"},
                ]},
                {"criterion_id": "DESIGN-DECISION-QUALITY", "findings": [
                    {"finding_id": "SEM-shared00000000000000001"},
                ]},
            ],
            "defect_ownership": [
                {"defect_key": "feat-04.animatemode-storage-path-conflict",
                 "primary_criterion_id": None,
                 "finding_ids": ["SEM-c1758fa3c48b37dadc2aabee"]},
                {"defect_key": "feat-05.missing.api-version-runtime-gate",
                 "primary_criterion_id": None,
                 "finding_ids": ["SEM-080a405a20e08bb73d2be989"]},
                {"defect_key": "feat-06.ambiguous-owner",
                 "primary_criterion_id": None,
                 "finding_ids": ["SEM-shared00000000000000001",
                                 "SEM-shared00000000000000002"]},
            ],
        }
        errors = [
            TypedError(
                "DEFECT_PRIMARY_MISSING",
                "aggregation.defect_ownership[0].primary_criterion_id",
                entity_type="defect",
                entity_id="feat-04.animatemode-storage-path-conflict",
            ),
            TypedError(
                "DEFECT_PRIMARY_MISSING",
                "aggregation.defect_ownership[1].primary_criterion_id",
                entity_type="defect",
                entity_id="feat-05.missing.api-version-runtime-gate",
            ),
            TypedError(
                "DEFECT_PRIMARY_MISSING",
                "aggregation.defect_ownership[2].primary_criterion_id",
                entity_type="defect",
                entity_id="feat-06.ambiguous-owner",
            ),
        ]
        corrected, changes, unresolved = apply_deterministic_correction(
            document, errors
        )
        self.assertEqual(
            corrected["defect_ownership"][0]["primary_criterion_id"],
            "SPEC-RULE-COMPLETENESS",
        )
        self.assertEqual(
            corrected["defect_ownership"][1]["primary_criterion_id"],
            "SPEC-TRACEABILITY",
        )
        self.assertIsNone(
            corrected["defect_ownership"][2]["primary_criterion_id"]
        )
        self.assertEqual(len(changes), 2)
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(unresolved[0].entity_id, "feat-06.ambiguous-owner")

    def test_rederive_aggregation_finding_ids(self) -> None:
        """Job 61cfc52 (04-05-04): the correction added findings with
        invented human-readable ids; the service re-derives canonical
        SEM-<sha256> ids without inventing content."""
        document = {
            "func_id": "04-05-04",
            "criterion_results": [
                {"criterion_id": "SPEC-TRACEABILITY",
                 "findings": [{
                     "finding_id": "SEM-pending-spec-traceability-1",
                     "severity": "Major",
                     "message": "The partial basis is documented.",
                     "evidence_ids": ["EV-1"],
                 }]},
                {"criterion_id": "SPEC-AC-TESTABILITY",
                 "findings": [{
                     "finding_id": "SEM-0123456789abcdef01234567",
                     "severity": "Minor",
                     "message": "Already canonical.",
                     "evidence_ids": ["EV-1"],
                 }]},
            ],
        }
        changes = rederive_aggregation_finding_ids(document)
        self.assertEqual(len(changes), 1)
        first = document["criterion_results"][0]["findings"][0]
        self.assertRegex(first["finding_id"], r"^SEM-[0-9a-f]{24}$")
        kept = document["criterion_results"][1]["findings"][0]
        self.assertEqual(kept["finding_id"], "SEM-0123456789abcdef01234567")
        self.assertIn("rederived", changes[0])

    def test_rederive_dedupes_identical_invented_ids(self) -> None:
        """Two findings with the same invented id get distinct canonical ids."""
        document = {
            "func_id": "04-05-04",
            "criterion_results": [
                {"criterion_id": "SPEC-TRACEABILITY",
                 "findings": [
                     {"finding_id": "SEM-pending-spec-traceability-1",
                      "severity": "Major", "message": "A", "evidence_ids": []},
                     {"finding_id": "SEM-pending-spec-traceability-1",
                      "severity": "Major", "message": "B", "evidence_ids": []},
                 ]},
            ],
        }
        changes = rederive_aggregation_finding_ids(document)
        findings = document["criterion_results"][0]["findings"]
        ids = [f["finding_id"] for f in findings]
        self.assertEqual(len(set(ids)), 2)
        for i in ids:
            self.assertRegex(i, r"^SEM-[0-9a-f]{24}$")

    def test_patch_evidence_refs_reject_fabricated_ids(self) -> None:
        """Issue #88: a correction fixing NV_INSPECTION_EVIDENCE_MISSING
        must cite declared evidence — inventing ids is rejected."""
        published = {
            "observations": [{
                "observation_id": "OBS-1",
                "evidence": [{
                    "evidence_id": "EV-1",
                    "type": "design_location",
                    "path": "specs/x/design.md",
                }],
            }],
            "claim_reviews": [{
                "claim_id": "Feat-01/C-1",
                "evidence_ids": ["EV-1"],
            }],
        }
        self.assertEqual(
            validate_patch_evidence_refs(
                [{"op": "replace", "path": "/claim_reviews/0/evidence_ids",
                  "value": json.dumps(["EV-1"])}],
                published,
            ),
            [],
        )
        violations = validate_patch_evidence_refs(
            [{"op": "replace", "path": "/claim_reviews/0/evidence_ids",
              "value": json.dumps(["EV-1", "EV-R1"])}],
            published,
        )
        self.assertTrue(violations)
        self.assertIn("EV-R1", violations[0])

    def test_patch_evidence_refs_accept_declared_additions(self) -> None:
        """A declaration-add patch introduces its key for later references;
        a published evidence-row add introduces its evidence_id."""
        raw_payload = {"evidence_declarations": [], "claim_reviews": []}
        self.assertEqual(
            validate_patch_evidence_refs(
                [
                    {"op": "add", "path": "/evidence_declarations/-",
                     "value": json.dumps({"key": "e9", "type": "review_record",
                                          "path": "inputs/x.cpp"})},
                    {"op": "add", "path": "/claim_reviews/0/evidence_refs",
                     "value": json.dumps(["e9"])},
                ],
                raw_payload,
            ),
            [],
        )
        published = {
            "observations": [{"observation_id": "OBS-1", "evidence": []}],
            "claim_reviews": [{"claim_id": "Feat-01/C-1"}],
        }
        self.assertEqual(
            validate_patch_evidence_refs(
                [
                    {"op": "add", "path": "/observations/0/evidence/-",
                     "value": json.dumps({"evidence_id": "EV-2",
                                          "type": "review_record"})},
                    {"op": "add", "path": "/claim_reviews/0/evidence_ids",
                     "value": json.dumps(["EV-2"])},
                ],
                published,
            ),
            [],
        )

    def test_patch_evidence_refs_accept_catalog_selection_for_aggregation(
        self) -> None:
        """Issue #89 follow-up (job 68d585a2 aggregation:final): the
        aggregation candidate's criterion_results carry no hosted evidence
        rows — that is why the correction is re-selecting evidence_ids from
        the correction context's catalog.  With the catalog passed as
        allowed_evidence_ids the honest selection passes; an id outside the
        catalog is still rejected."""
        aggregation_candidate = {
            "criterion_results": [
                {"criterion_id": "CORRECTNESS-SOURCE-SUPPORT",
                 "evidence": [], "evidence_ids": []},
                {"criterion_id": "SPEC-AC-TESTABILITY",
                 "evidence": [], "evidence_ids": []},
            ],
        }
        catalog = {"EV-daf1ad018434520528fd27a3", "EV-9118a3513fa134687b966715"}
        self.assertEqual(
            validate_patch_evidence_refs(
                [{"op": "replace",
                  "path": "/criterion_results/1/evidence_ids",
                  "value": json.dumps([
                      "EV-daf1ad018434520528fd27a3",
                      "EV-9118a3513fa134687b966715",
                  ])}],
                aggregation_candidate,
                allowed_evidence_ids=catalog,
            ),
            [],
        )
        violations = validate_patch_evidence_refs(
            [{"op": "replace", "path": "/criterion_results/1/evidence_ids",
              "value": json.dumps([
                  "EV-daf1ad018434520528fd27a3",
                  "EV-R1",
              ])}],
            aggregation_candidate,
            allowed_evidence_ids=catalog,
        )
        self.assertTrue(violations)
        self.assertIn("EV-R1", violations[0])

    def test_typed_error_path_becomes_json_pointer(self) -> None:
        self.assertEqual(
            typed_error_json_path("observation.claim_reviews[12].defect_keys"),
            "/claim_reviews/12/defect_keys",
        )
        self.assertEqual(
            typed_error_json_path("$.evidence_declarations[0].path"),
            "/evidence_declarations/0/path",
        )
        self.assertEqual(
            typed_error_json_path(
                "aggregation.criterion_results[FUNCTION-FEAT-COVERAGE].claim_ids"
            ),
            "/criterion_results/FUNCTION-FEAT-COVERAGE/claim_ids",
        )

    def test_named_criterion_path_resolves_and_applies_to_real_list(self) -> None:
        document = {
            "criterion_results": [
                {
                    "criterion_id": "OTHER",
                    "evidence_ids": ["EV-other"],
                },
                {
                    "criterion_id": "SPEC-SCOPE-BOUNDARY",
                    "evidence_ids": ["EV-old"],
                },
            ],
        }
        error = TypedError(
            "CRITERION_EVIDENCE_UNKNOWN",
            "aggregation.criterion_results[SPEC-SCOPE-BOUNDARY].evidence_ids",
            entity_type="criterion",
            entity_id="SPEC-SCOPE-BOUNDARY",
        )
        path = resolve_typed_error_json_path(document, error)
        self.assertEqual(path, "/criterion_results/1/evidence_ids")
        corrected = apply_json_patch(document, [{
            "op": "replace",
            "path": path,
            "value": json.dumps(["EV-new"]),
        }])
        self.assertEqual(
            corrected["criterion_results"][1]["evidence_ids"],
            ["EV-new"],
        )
        self.assertEqual(
            corrected["criterion_results"][0]["evidence_ids"],
            ["EV-other"],
        )

    def test_aggregation_correction_prompt_uses_resolved_numeric_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            candidate_path = run_dir / "aggregation.json.candidate"
            candidate_path.write_text(json.dumps({
                "criterion_results": [
                    {"criterion_id": "OTHER", "evidence_ids": []},
                    {
                        "criterion_id": "SPEC-SCOPE-BOUNDARY",
                        "evidence_ids": ["EV-unknown"],
                        "findings": [{
                            "key": "finding-1",
                            "evidence_ids": ["EV-unknown"],
                        }],
                    },
                ],
            }), encoding="utf-8")
            work = C.WorkItemInput(
                job_id="job",
                func_id="01-01-01",
                run_id="run-1",
                work_item_id="aggregation",
                work_item={
                    "observation_type": "aggregation",
                    "input_resources": [],
                },
                run_dir=str(run_dir),
                input_paths=(),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir),
                skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={"payload_kind": "aggregation"},
            )
            error = TypedError(
                "CRITERION_EVIDENCE_UNKNOWN",
                "aggregation.criterion_results[SPEC-SCOPE-BOUNDARY].evidence_ids",
                entity_type="criterion",
                entity_id="SPEC-SCOPE-BOUNDARY",
            ).to_dict()
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir),
                executor=None,
                jobs=None,
                events=None,
            )
            correction_work = flow._correct_work_input(
                work, candidate_path, [error], {"evidence_catalog": []},
            )
            expected = [
                "/criterion_results/1/evidence_ids",
                "/criterion_results/1/findings/0/evidence_ids",
            ]
            self.assertEqual(
                correction_work.prompt_extras["correction_contract"]["allowed_paths"],
                expected,
            )
            self.assertEqual(
                correction_work.prompt_extras["machine_contract"]["allowed_paths"],
                expected,
            )

    def test_aggregation_correction_context_keeps_only_target_refs(self) -> None:
        candidate = {
            "criterion_results": [
                {"criterion_id": "C-1", "findings": []},
                {"criterion_id": "C-2", "findings": []},
            ],
        }
        context = {
            "schema_version": 3,
            "criteria": [{
                "criterion_id": "C-1",
                "observation_refs": ["O-1"],
                "claim_refs": ["C-1-ref"],
                "unit_refs": ["U-1"],
                "evidence_ids": ["EV-1"],
            }, {
                "criterion_id": "C-2",
                "observation_refs": ["O-2"],
                "claim_refs": ["C-2-ref"],
                "unit_refs": ["U-2"],
                "evidence_ids": ["EV-2"],
            }],
            "observations": {
                "O-1": {"evidence_ids": ["EV-1"]},
                "O-2": {"evidence_ids": ["EV-2"]},
            },
            "claims": {
                "C-1-ref": {
                    "claim_id": "Feat-01/AC-1", "evidence_ids": ["EV-1"],
                },
                "C-2-ref": {
                    "claim_id": "Feat-02/AC-1", "evidence_ids": ["EV-2"],
                },
            },
            "units": {
                "U-1": {"evidence_ids": ["EV-1"]},
                "U-2": {"evidence_ids": ["EV-2"]},
            },
            "evidence_catalog": {
                "EV-1": {"evidence_id": "EV-1", "type": "source_citation"},
                "EV-2": {"evidence_id": "EV-2", "type": "source_citation"},
            },
            "valid_defect_keys": ["defect.one", "defect.two"],
        }
        error = TypedError(
            "MAPPING_CONCLUSION_FORBIDDEN",
            "aggregation.criterion_results[C-1]",
            entity_type="criterion",
            entity_id="C-1",
        ).to_dict()

        projected = build_aggregation_correction_context(
            context, candidate, [error]
        )

        self.assertEqual(projected["target_criterion_ids"], ["C-1"])
        self.assertEqual(
            [row["criterion_id"] for row in projected["criteria"]], ["C-1"]
        )
        self.assertEqual(set(projected["observations"]), {"O-1"})
        self.assertEqual(set(projected["claims"]), {"C-1-ref"})
        self.assertEqual(
            projected["criteria"][0]["allowed_claim_ids"], ["Feat-01/AC-1"]
        )
        self.assertEqual(set(projected["units"]), {"U-1"})
        self.assertEqual(set(projected["evidence_catalog"]), {"EV-1"})

    def test_aggregation_correction_work_uses_projected_context(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            candidate_path = run_dir / ".aggregation.json.candidate"
            candidate_path.write_text(json.dumps({
                "criterion_results": [{
                    "criterion_id": "C-1",
                    "evidence_ids": ["EV-bad"],
                    "findings": [{
                        "key": "f-1",
                        "evidence_ids": ["EV-bad"],
                    }],
                }, {
                    "criterion_id": "C-2",
                    "evidence_ids": ["EV-2"],
                    "findings": [],
                }],
            }), encoding="utf-8")
            context_path = run_dir / "aggregation-context.json"
            context_path.write_text(json.dumps({
                "schema_version": 3,
                "criteria": [{
                    "criterion_id": "C-1",
                    "observation_refs": [], "claim_refs": [], "unit_refs": [],
                    "evidence_ids": ["EV-1"],
                }, {
                    "criterion_id": "C-2",
                    "observation_refs": [], "claim_refs": [], "unit_refs": [],
                    "evidence_ids": ["EV-2"],
                }],
                "observations": {}, "claims": {}, "units": {},
                "evidence_catalog": {
                    "EV-1": {"evidence_id": "EV-1", "type": "source_citation"},
                    "EV-2": {"evidence_id": "EV-2", "type": "source_citation"},
                },
                "valid_defect_keys": [],
            }), encoding="utf-8")
            work = C.WorkItemInput(
                job_id="job", func_id="01-01-01", run_id="run-1",
                work_item_id="aggregation:final",
                work_item={
                    "observation_type": "aggregation",
                    "observation_profile": "aggregation",
                    "input_resources": [{
                        "path": str(context_path),
                        "role": "semantic_input", "citable": False,
                    }],
                },
                run_dir=str(run_dir), input_paths=(str(context_path),),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir), skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={
                    "payload_kind": "aggregation",
                    "machine_contract": {"valid_criterion_ids": ["C-1", "C-2"]},
                },
            )
            error = TypedError(
                "CRITERION_EVIDENCE_UNKNOWN",
                "aggregation.criterion_results[C-1].evidence_ids",
                entity_type="criterion", entity_id="C-1",
            ).to_dict()
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir),
                executor=None, jobs=None, events=None,
            )

            correction_work = flow._correct_work_input(
                work, candidate_path, [error], {"evidence_catalog": []},
            )

            projected_path = run_dir / "aggregation-correction-context.json"
            self.assertEqual(
                correction_work.input_paths,
                (str(candidate_path), str(projected_path)),
            )
            projected = json.loads(projected_path.read_text(encoding="utf-8"))
            self.assertEqual(projected["target_criterion_ids"], ["C-1"])
            self.assertEqual(projected["projection_profile"], "criterion_evidence")
            self.assertEqual(projected["observations"], {})
            self.assertEqual(projected["claims"], {})
            self.assertEqual(projected["units"], {})
            machine = correction_work.prompt_extras["machine_contract"]
            self.assertEqual(machine["observation_profile"], "aggregation")
            self.assertEqual(machine["target_criterion_ids"], ["C-1"])
            self.assertEqual(
                [row["evidence_id"] for row in machine["evidence_catalog"]],
                ["EV-1"],
            )
            self.assertIn(
                "CRITERION_EVIDENCE_UNKNOWN", machine["repair_recipes"]
            )

    def test_mapping_correction_context_resolves_claim_refs(self) -> None:
        candidate = {
            "criterion_results": [{
                "criterion_id": "C-1",
                "claim_ids": ["C:feature:Feat-01/Feat-01/AC-1"],
                "findings": [],
            }],
        }
        context = {
            "criteria": [{
                "criterion_id": "C-1",
                "claim_refs": ["C:feature:Feat-01/Feat-01/AC-1"],
                "observation_refs": [], "unit_refs": [], "evidence_ids": [],
            }],
            "claims": {
                "C:feature:Feat-01/Feat-01/AC-1": {
                    "claim_id": "Feat-01/AC-1",
                    "evidence_ids": [],
                },
            },
            "observations": {}, "units": {}, "evidence_catalog": {},
        }
        error = TypedError(
            "MAPPING_CLAIM_UNMAPPED",
            "aggregation.criterion_results[C-1].claim_ids",
            entity_type="criterion", entity_id="C-1",
        ).to_dict()

        projected = build_aggregation_correction_context(
            context, candidate, [error]
        )

        self.assertEqual(
            projected["criteria"][0]["allowed_claim_ids"], ["Feat-01/AC-1"]
        )
        machine = build_aggregation_correction_machine_contract(
            typed_errors=[error], target_criterion_ids=["C-1"],
        )
        recipe = " ".join(machine["repair_recipes"]["MAPPING_CLAIM_UNMAPPED"])
        self.assertIn("allowed_claim_ids", recipe)
        self.assertIn("must never be written directly", recipe)

    def test_modeling_basis_recipes_pin_contract_schema(self) -> None:
        """Job 3cfadb52: the correction invented a parallel modeling_basis
        structure (registered_features/scope_conflicts) instead of the
        contract schema, and the old downgrade policy published it into a
        preflight rejection.  The recipes must pin the exact issue_type enum
        and the required non-empty fields."""
        machine = build_aggregation_correction_machine_contract(
            typed_errors=[
                TypedError(
                    "MODELING_BASIS_MISSING", "$.observations[9]",
                    entity_type="observation", entity_id="OBS-10",
                ).to_dict(),
                TypedError(
                    "MODELING_BASIS_INVALID",
                    "$.observations[9].modeling_basis.issue_type",
                    entity_type="observation", entity_id="OBS-10",
                ).to_dict(),
            ],
            target_criterion_ids=["C-1"],
        )
        for code in ("MODELING_BASIS_MISSING", "MODELING_BASIS_INVALID"):
            recipe = " ".join(machine["repair_recipes"][code])
            self.assertIn("ambiguous_boundary", recipe)
            self.assertIn("unowned_capability", recipe)
            self.assertIn("non-empty", recipe)
            self.assertIn("Do not substitute alternative structures", recipe)

    def test_aggregation_duplicate_key_prompt_allows_keys_and_owner_refs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            candidate_path = run_dir / "aggregation.json.candidate"
            candidate_path.write_text(json.dumps({
                "criterion_results": [
                    {"criterion_id": "C-1", "findings": [{"key": "dup"}]},
                    {"criterion_id": "C-2", "findings": [{"key": "dup"}]},
                ],
                "defect_ownership": [
                    {"defect_key": "d-1", "finding_keys": ["dup"]},
                ],
            }), encoding="utf-8")
            work = C.WorkItemInput(
                job_id="job", func_id="01-01-01", run_id="run-1",
                work_item_id="aggregation",
                work_item={"observation_type": "aggregation", "input_resources": []},
                run_dir=str(run_dir), input_paths=(),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir), skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={"payload_kind": "aggregation"},
            )
            error = TypedError(
                "FINDING_KEY_DUPLICATE", "$.criterion_results",
                entity_type="finding", entity_id="dup",
            ).to_dict()
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir),
                executor=None, jobs=None, events=None,
            )

            correction_work = flow._correct_work_input(
                work, candidate_path, [error], {"evidence_catalog": []},
            )

            expected = [
                "/criterion_results/0/findings/0/key",
                "/criterion_results/1/findings/0/key",
                "/defect_ownership/0/finding_keys",
            ]
            self.assertEqual(
                correction_work.prompt_extras["correction_contract"]["allowed_paths"],
                expected,
            )

    def test_finding_wildcard_resolves_from_typed_error_entity(self) -> None:
        document = {
            "criterion_results": [{
                "criterion_id": "DESIGN-FEAT-RUNTIME-COVERAGE",
                "findings": [
                    {"finding_id": "F-1", "key": "first", "severity": "Minor"},
                    {"finding_id": "F-2", "key": "second", "severity": "Minor"},
                ],
            }],
        }
        path = resolve_typed_error_json_path(document, TypedError(
            "SEVERITY_BELOW_FLOOR",
            "aggregation.criterion_results[DESIGN-FEAT-RUNTIME-COVERAGE].findings[].severity",
            entity_type="finding",
            entity_id="F-2",
        ))
        self.assertEqual(path, "/criterion_results/0/findings/1/severity")

    def test_named_selector_resolution_is_fail_closed(self) -> None:
        error = TypedError(
            "CRITERION_EVIDENCE_UNKNOWN",
            "aggregation.criterion_results[MISSING].evidence_ids",
            entity_type="criterion",
            entity_id="MISSING",
        )
        with self.assertRaisesRegex(ValueError, "matched 0 rows"):
            resolve_typed_error_json_path(
                {"criterion_results": [{"criterion_id": "OTHER"}]},
                error,
            )
        with self.assertRaisesRegex(ValueError, "matched 2 rows"):
            resolve_typed_error_json_path(
                {"criterion_results": [
                    {"criterion_id": "MISSING"},
                    {"criterion_id": "MISSING"},
                ]},
                error,
            )

    def test_kernel_repairability_is_the_only_correction_router(self) -> None:
        self.assertTrue(is_model_correction_error({"code": "EVIDENCE_KEY_UNKNOWN"}))
        self.assertFalse(is_deterministic_error({"code": "EVIDENCE_KEY_UNKNOWN"}))
        self.assertTrue(is_model_correction_error({"code": "CRITERION_UNKNOWN"}))
        self.assertFalse(is_deterministic_error({"code": "CRITERION_UNKNOWN"}))
        self.assertTrue(is_deterministic_error({"code": "OBSERVATION_FIELD_INVALID"}))
        self.assertFalse(is_model_correction_error({"code": "OBSERVATION_FIELD_INVALID"}))
        self.assertTrue(is_model_correction_error({
            "code": "FINDING_CARDINALITY_VIOLATED",
        }))
        self.assertFalse(is_deterministic_error({
            "code": "FINDING_CARDINALITY_VIOLATED",
        }))
        self.assertTrue(is_deterministic_error({
            "code": "SEVERITY_BELOW_FLOOR",
        }))
        self.assertFalse(is_model_correction_error({
            "code": "SEVERITY_BELOW_FLOOR",
        }))
        # Unknown validator codes fail closed as fatal and are not silently
        # delegated to either correction path.
        unknown = {"code": "NEW_UNCLASSIFIED_CODE"}
        self.assertTrue(is_fatal_error(unknown))
        self.assertFalse(is_deterministic_error(unknown))
        self.assertFalse(is_model_correction_error(unknown))

    def test_issue_65_aggregation_errors_all_reach_model_correction(self) -> None:
        for code in (
            "FINDING_CARDINALITY_VIOLATED",
            "POLICY_BASIS_INVALID",
            "CONTRADICTION_BASIS_INVALID",
            "MAPPING_CLAIM_UNMAPPED",
            "MAPPING_CONCLUSION_FORBIDDEN",
            "MAPPING_NV_REQUIRED",
        ):
            with self.subTest(code=code):
                self.assertTrue(is_model_correction_error({"code": code}))
                self.assertFalse(is_deterministic_error({"code": code}))
                self.assertFalse(is_fatal_error({"code": code}))

    def test_observation_coverage_incomplete_routes_to_model_correction(
        self,
    ) -> None:
        # Attaching a missing expected Claim to a scenario Observation is a
        # semantic decision the deterministic normalizer cannot make (it can
        # drop extras but never invent coverage). Classifying this as
        # SERVICE_NORMALIZATION without a repair branch created a dead zone:
        # the error was neither service-repaired nor delegated to the model,
        # so the work item failed as CORRECTION_INVALID_TERMINAL even though
        # one bounded patch could add the missing claim_ids.
        error = TypedError(
            "OBSERVATION_CLAIM_COVERAGE_INCOMPLETE",
            "observation.observations",
            entity_type="document",
            actual="missing=['Feat-01/NFR-413'] extra=[]",
        )
        self.assertTrue(is_model_correction_error(error))
        self.assertFalse(is_deterministic_error(error))
        self.assertFalse(is_fatal_error(error))

        # The validator path must resolve to an executable scope the model can
        # patch. The old document-level path ".observations.claim_ids" raised
        # in the resolver (named selector on an unsupported list), so even a
        # MODEL_CORRECTION classification could not have produced a patch turn.
        document = {
            "observations": [
                {"observation_id": "OBS-1", "claim_ids": ["Feat-01/AC-1.1"]},
                {"observation_id": "OBS-2", "claim_ids": ["Feat-01/AC-2.1"]},
            ]
        }
        allowed_paths = resolve_typed_error_json_paths(document, error)
        self.assertEqual(allowed_paths, ["/observations"])

        # A bounded patch that attaches the missing claim to a scenario
        # Observation is in scope; immutable derived lists remain protected.
        add_missing = [{
            "op": "add",
            "path": "/observations/1/claim_ids/-",
            "value": "Feat-01/NFR-413",
        }]
        self.assertEqual(
            validate_patch_scope(
                add_missing,
                allowed_paths=allowed_paths,
                immutable_paths=[
                    "/expected_claim_ids", "/reviewed_claim_ids",
                    "/completed_checks", "/status",
                ],
            ),
            [],
        )

    def test_semantic_coverage_mapping_codes_are_model_owned(self) -> None:
        # Guard against the ea320fa-class regression: coverage/mapping errors
        # require model judgment to resolve (which Observation/Criterion owns a
        # claim). None of them can be silently reclassified as service-owned
        # without a matching deterministic repair, or they become dead zones.
        for code in (
            "OBSERVATION_CLAIM_COVERAGE_INCOMPLETE",
            "MAPPING_CLAIM_UNMAPPED",
        ):
            with self.subTest(code=code):
                self.assertTrue(is_model_correction_error({"code": code}))
                self.assertFalse(is_deterministic_error({"code": code}))
                self.assertFalse(is_fatal_error({"code": code}))

    def test_mapping_and_evidence_errors_share_one_model_correction(self) -> None:
        errors = [
            {
                "code": "MAPPING_CLAIM_UNMAPPED",
                "path": "aggregation.criterion_results[C].claim_ids",
            },
            {
                "code": "EVIDENCE_TYPE_MISSING",
                "path": "aggregation.criterion_results[C].evidence",
            },
        ]
        self.assertTrue(all(is_model_correction_error(error) for error in errors))
        self.assertFalse(any(is_deterministic_error(error) for error in errors))

    def test_unmapped_claim_downgrades_only_after_model_correction(self) -> None:
        error = TypedError(
            "MAPPING_CLAIM_UNMAPPED",
            "aggregation.criterion_results[C].claim_ids",
        )
        self.assertTrue(is_model_correction_error(error))
        self.assertTrue(is_post_correction_warning(error))
        self.assertFalse(is_post_correction_warning(TypedError(
            "MAPPING_CONCLUSION_FORBIDDEN",
            "aggregation.criterion_results[C].conclusion",
        )))

    def test_unmapped_claim_remains_warning_after_final_service_revalidation(
        self,
    ) -> None:
        class Executor:
            def execute(self, work, emit, cancel=None):
                if work.prompt_extras.get("mode") == "correct":
                    document = {
                        "criterion_results": [{
                            "criterion_id": "C",
                            "claim_ids": ["unmapped"],
                        }],
                        "observations": [{
                            "claim_ids": ["claim-1", "claim-1"],
                        }],
                    }
                else:
                    document = {
                        "criterion_results": [{
                            "criterion_id": "C",
                            "claim_ids": ["unmapped"],
                        }],
                        "observations": [{"claim_ids": ["claim-1"]}],
                    }
                return C.ExecutionResult(
                    status=C.STATUS_COMPLETED,
                    observation=document,
                )

        class Events:
            def __init__(self):
                self.rows = []

            def append(self, job_id, event_type, payload):
                self.rows.append((event_type, payload))

        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            (run_dir / "work-items.json").write_text(
                json.dumps({"items": []}), encoding="utf-8",
            )
            events = Events()
            published = []
            work = C.WorkItemInput(
                job_id="job",
                func_id="01-01-01",
                run_id="run-1",
                work_item_id="aggregation:final",
                work_item={
                    "observation_type": "aggregation",
                    "input_resources": [],
                },
                run_dir=str(run_dir),
                input_paths=(),
                executor_result_path=str(run_dir / "aggregation.result.json"),
                repo_root=str(run_dir),
                skill_version="0.3.0",
                protocol_version="0.2.0",
                prompt_extras={"payload_kind": "aggregation"},
            )

            def normalize(document):
                return NormalizationResult(document=document)

            def validate(document):
                errors = [TypedError(
                    "MAPPING_CLAIM_UNMAPPED",
                    "aggregation.criterion_results[C].claim_ids",
                    entity_type="criterion",
                    entity_id="C",
                )]
                # These are intentionally still present after the bounded
                # Correction turn: JudgmentFlow must publish the consumable
                # document and retain them as confidence-deducting warnings.
                errors.extend([
                    TypedError(
                        "MAPPING_NV_REQUIRED",
                        "aggregation.criterion_results[C]",
                        entity_type="criterion", entity_id="C",
                    ),
                    TypedError(
                        "FINDING_CARDINALITY_VIOLATED",
                        "aggregation.criterion_results[C].findings",
                        entity_type="criterion", entity_id="C",
                    ),
                ])
                claims = document.get("observations", [{}])[0].get("claim_ids")
                if claims == ["claim-1", "claim-1"]:
                    errors.append(TypedError(
                        "OBSERVATION_FIELD_INVALID",
                        "aggregation.observations[0].claim_ids",
                    ))
                return errors

            flow = JudgmentFlow(
                ctx=SimpleNamespace(
                    run_dir=run_dir, job_id="job", run_id="run-1",
                ),
                executor=Executor(),
                jobs=SimpleNamespace(),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=normalize,
                validate=validate,
                base_contract=work.prompt_extras,
                on_publish=published.append,
                fingerprint="fingerprint",
                stage_event="aggregation_completed",
            )

        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(outcome.published)
        self.assertEqual(
            published[0]["observations"][0]["claim_ids"],
            ["claim-1"],
        )
        warning_events = [
            payload for event_type, payload in events.rows
            if event_type == "correction_completed_with_warnings"
        ]
        self.assertEqual(len(warning_events), 1)
        self.assertEqual(len(warning_events[0]["warnings"]), 3)
        self.assertEqual(
            {warning["code"] for warning in warning_events[0]["warnings"]},
            {
                "MAPPING_CLAIM_UNMAPPED",
                "MAPPING_NV_REQUIRED",
                "FINDING_CARDINALITY_VIOLATED",
            },
        )

    def test_correction_schema_is_generated_and_compact(self) -> None:
        schema = build_envelope_schema("correction")
        payload = schema["$defs"]["correctionPayload"]
        self.assertEqual(payload["required"], ["patches", "notes"])
        self.assertEqual(
            schema["$defs"]["jsonPatch"]["properties"]["value"]["type"],
            "string",
        )

    def test_correction_machine_contract_does_not_expand_observation_contract(self) -> None:
        contract = build_correction_machine_contract(
            payload_kind="observation",
            typed_errors=[{"code": "DEFECT_KEY_UNDEFINED", "path": "/claim_reviews/0/defect_keys"}],
            allowed_paths=["/claim_reviews/0/defect_keys"],
            valid_criterion_ids=["CORRECTNESS-SOURCE-SUPPORT"],
        )
        self.assertEqual(contract["output_format"], "json_patch")
        self.assertNotIn("expected_claim_ids", contract)
        self.assertNotIn("required_checks", contract)
        self.assertEqual(
            contract["valid_criterion_ids"],
            ["CORRECTNESS-SOURCE-SUPPORT"],
        )

    def test_aggregation_correction_contract_is_scoped(self) -> None:
        contract = build_correction_machine_contract(
            payload_kind="aggregation",
            observation_profile="aggregation",
            typed_errors=[{
                "code": "CRITERION_EVIDENCE_UNKNOWN",
                "path": "aggregation.criterion_results[C].evidence_ids",
            }],
            allowed_paths=["/criterion_results/0/evidence_ids"],
        )
        self.assertIn(
            "Keep patches local to the named Aggregation Criterion/Policy/Finding paths.",
            contract["rules"],
        )
        self.assertIn(
            "Do not modify Observation source facts, non-target Criteria, or derived Finding IDs.",
            contract["rules"],
        )


class _Events:
    def __init__(self) -> None:
        self.rows: list[tuple[str, dict]] = []

    def append(self, job_id, event_type, payload):
        self.rows.append((event_type, payload))

    def types(self) -> list[str]:
        return [event_type for event_type, _ in self.rows]


class _FlowExecutor:
    """Minimal executor: records modes and returns a scripted correction patch."""

    def __init__(self, patches=None) -> None:
        self.calls: list[str] = []
        self._patches = patches or []

    def execute(self, work, emit, cancel=None):
        mode = work.prompt_extras.get("mode", "observe")
        self.calls.append(mode)
        if mode == "correct":
            return C.ExecutionResult(
                status=C.STATUS_COMPLETED,
                observation={"patches": list(self._patches)},
            )
        raise AssertionError("observe should be pre-seeded via candidate reuse")


class _FailingCorrectExecutor:
    """Correction executor that reports failure (e.g. no legal patch exists)."""

    def __init__(self, error: str = "no legal patch exists") -> None:
        self.calls: list[str] = []
        self._error = error

    def execute(self, work, emit, cancel=None):
        mode = work.prompt_extras.get("mode", "observe")
        self.calls.append(mode)
        if mode == "correct":
            return C.ExecutionResult(
                status=C.STATUS_FAILED, observation=None, error=self._error,
            )
        raise AssertionError("observe should be pre-seeded via candidate reuse")


def _aggregation_work(run_dir: Path) -> C.WorkItemInput:
    (run_dir / "work-items.json").write_text(
        json.dumps({"items": []}), encoding="utf-8",
    )
    return C.WorkItemInput(
        job_id="job",
        func_id="01-01-01",
        run_id="run-1",
        work_item_id="aggregation:final",
        work_item={
            "observation_type": "aggregation",
            "observation_profile": "aggregation",
            "input_resources": [],
        },
        run_dir=str(run_dir),
        input_paths=(),
        executor_result_path=str(run_dir / "aggregation.result.json"),
        repo_root=str(run_dir),
        skill_version="0.3.0",
        protocol_version="0.2.0",
        prompt_extras={"payload_kind": "aggregation"},
    )


class CorrectionRoutingDegradeTest(unittest.TestCase):
    """Dead-zone reclassification + degraded-publish for the correction flow."""

    def _seed_candidate(
        self, run_dir: Path, output_name: str, document: dict, errors: list[dict],
        candidate_kind: str = "published_candidate",
        work_item_id: str = "aggregation:final",
    ) -> None:
        # Reproduce a GENERATED_INVALID breakpoint: a stored candidate plus its
        # typed errors, so flow.run resumes straight into the correction path
        # without an observe turn.
        from spec_eval.kernel import staged_state as SS
        items_path = run_dir / "work-items.json"
        if not items_path.is_file():
            items_path.write_text(json.dumps({"items": []}), encoding="utf-8")
        out = run_dir / output_name
        (out.with_name(f".{out.name}.candidate")).write_text(
            json.dumps(document), encoding="utf-8",
        )
        (out.with_name(f".{out.name}.typed-errors.json")).write_text(
            json.dumps({
                "input_fingerprint": "fp",
                "candidate_kind": candidate_kind,
                "errors": errors,
            }),
            encoding="utf-8",
        )
        SS.set_work_item_state(run_dir, work_item_id, SS.GENERATED_INVALID)

    def test_raw_candidate_is_normalized_before_severity_repair(self) -> None:
        # Fix 1: a raw candidate carries a provisional finding key; the severity
        # error is keyed by canonical id.  Normalizing before the deterministic
        # repair lets it locate the finding and complete without a model turn.
        raw = {"criterion_results": [{
            "criterion_id": "DESIGN-ALGORITHM-DATA-STATE",
            "findings": [{"key": "f1", "finding_id": None, "severity": "Major"}],
        }]}
        normalized = {"criterion_results": [{
            "criterion_id": "DESIGN-ALGORITHM-DATA-STATE",
            "findings": [{"key": None, "finding_id": "SEM-x", "severity": "Major"}],
        }]}
        severity_error = {
            "code": "SEVERITY_BELOW_FLOOR",
            "path": "aggregation.criterion_results[DESIGN-ALGORITHM-DATA-STATE]"
                    ".findings[].severity",
            "entity_type": "finding",
            "entity_id": "SEM-x",
            "expected": "severity >= Critical for conclusion CONTRADICTED",
            "actual": "Major",
            "repairability": "SERVICE_NORMALIZATION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            self._seed_candidate(
                run_dir, "aggregation.json", raw, [severity_error],
                candidate_kind="raw_payload",
            )
            events = _Events()
            executor = _FlowExecutor()
            published: list[dict] = []

            def normalize(_payload):
                return NormalizationResult(document=normalized)

            def validate(document):
                sev = document["criterion_results"][0]["findings"][0]["severity"]
                if sev == "Critical":
                    return []
                return [TypedError.from_dict(severity_error)]

            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor, jobs=SimpleNamespace(), events=events,
            )
            outcome = flow.run(
                work=_aggregation_work(run_dir),
                output_path=run_dir / "aggregation.json",
                template={}, normalize=normalize, validate=validate,
                base_contract={"payload_kind": "aggregation"},
                on_publish=lambda d: published.append(d),
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
            )
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, [])  # no model turn needed
        self.assertEqual(
            published[0]["criterion_results"][0]["findings"][0]["severity"],
            "Critical",
        )

    def test_unresolvable_service_error_is_folded_into_model_turn(self) -> None:
        # Fix 2: a service error the deterministic repair cannot resolve is sent
        # to the single model turn alongside model-correctable errors instead of
        # terminating.  The model patch fixes it and the item completes.
        document = {"observations": [{"observation_id": "OBS-1", "claim_ids": []}]}
        empty_error = {
            "code": "OBSERVATION_CLAIM_IDS_EMPTY",
            "path": "observation.observations[0].claim_ids",
            "entity_type": "observation",
            "entity_id": "OBS-1",
            "repairability": "SERVICE_NORMALIZATION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            self._seed_candidate(run_dir, "aggregation.json", document, [empty_error])
            events = _Events()
            executor = _FlowExecutor(patches=[{
                "op": "add", "path": "/observations/0/claim_ids/-", "value": "C-1",
            }])
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor, jobs=SimpleNamespace(), events=events,
            )

            def normalize(payload):
                return NormalizationResult(document=payload)

            def validate(doc):
                if doc["observations"][0]["claim_ids"]:
                    return []
                return [TypedError.from_dict(empty_error)]

            outcome = flow.run(
                work=_aggregation_work(run_dir),
                output_path=run_dir / "aggregation.json",
                template={}, normalize=normalize, validate=validate,
                base_contract={"payload_kind": "aggregation"},
                on_publish=lambda d: True,
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
            )
        # The service error reached the model turn (it was not terminal first).
        self.assertIn("correct", executor.calls)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)

    def test_missing_defect_fields_backfill_completes_without_model_turn(self) -> None:
        # issue #97 job 086ebbf4: the candidate reported both missing defect
        # fields, the old flow spent the single Correction turn on half of
        # them and terminated.  The deterministic backfill must now complete
        # the work item without any executor call.
        document = {
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "CONFLICT",
                "criterion_ids": ["CORRECTNESS-SOURCE-SUPPORT"],
                "defect_key": None,
                "primary_criterion_id": None,
            }],
        }
        errors = [
            {
                "code": "DEFECT_KEYS_INVALID",
                "path": "observation.observations[0].defect_key",
                "entity_type": "observation", "entity_id": "OBS-1",
                "expected": "snake_case defect key for adverse outcome",
                "repairability": "SERVICE_NORMALIZATION",
            },
            {
                "code": "DEFECT_KEYS_INVALID",
                "path": "observation.observations[0].primary_criterion_id",
                "entity_type": "defect",
                "expected": "primary criterion for adverse outcome",
                "repairability": "SERVICE_NORMALIZATION",
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir)
            self._seed_candidate(
                run_dir, "Feat-01.json", document, errors,
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor()
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor, jobs=SimpleNamespace(), events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-01.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: [] if all(
                    isinstance(doc["observations"][0].get(field), str)
                    and doc["observations"][0][field]
                    for field in ("defect_key", "primary_criterion_id")
                ) else [TypedError.from_dict(error) for error in errors],
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="work_item_completed",
            )
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, [])
        self.assertEqual(
            published[0]["observations"][0]["defect_key"],
            "unresolved-observation-obs-1",
        )
        self.assertEqual(
            published[0]["observations"][0]["primary_criterion_id"],
            "CORRECTNESS-SOURCE-SUPPORT",
        )
        self.assertIn(
            "candidate_deterministic_repaired", events.types()
        )

    def test_defect_field_residual_degrades_instead_of_terminating(self) -> None:
        # issue #97: when even the deterministic backfill cannot derive the
        # fields (adverse observation with no criterion_ids) and the model
        # turn ignores the listed path, the observation must publish degraded
        # instead of dying CORRECTION_INVALID_TERMINAL.  Only the extended
        # observation allowlist enables that; the un-extended set still fails.
        document = {
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "CONFLICT",
                "criterion_ids": [],
                "defect_key": "conflict.no-criteria-declared",
                "primary_criterion_id": None,
            }],
        }
        errors = [{
            "code": "DEFECT_KEYS_INVALID",
            "path": "observation.observations[0].primary_criterion_id",
            "entity_type": "defect",
            "entity_id": "conflict.no-criteria-declared",
            "expected": "primary criterion for adverse outcome",
            "repairability": "SERVICE_NORMALIZATION",
        }]

        def run_once(degraded_publish_codes):
            with tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp)
                work = _observation_work(run_dir)
                self._seed_candidate(
                    run_dir, "Feat-01.json", document, errors,
                    work_item_id=work.work_item_id,
                )
                events = _Events()
                executor = _FlowExecutor(patches=[])
                published: list[dict] = []
                flow = JudgmentFlow(
                    ctx=SimpleNamespace(
                        run_dir=run_dir, job_id="job", run_id="run-1",
                    ),
                    executor=executor,
                    jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                    events=events,
                )
                outcome = flow.run(
                    work=work,
                    output_path=run_dir / "Feat-01.json",
                    template={},
                    normalize=lambda payload: NormalizationResult(document=payload),
                    validate=lambda _document: [
                        TypedError.from_dict(error) for error in errors
                    ],
                    base_contract=work.prompt_extras,
                    on_publish=lambda d: published.append(d) or True,
                    fingerprint="fp", stage_event="work_item_completed",
                    allow_degraded_publish=True,
                    degraded_publish_codes=degraded_publish_codes,
                )
                return outcome, events, published, executor

        outcome, events, published, executor = run_once(
            OBSERVATION_POST_CORRECTION_WARNING_CODES
            | DEFECT_KEYS_DEGRADED_PUBLISH_CODES
        )
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(published)
        # The model turn ignored the listed defect path: record the gap...
        self.assertIn("correct", executor.calls)
        self.assertIn("correction_paths_uncovered", events.types())
        self.assertEqual(
            events.rows[
                [t for t, _ in events.rows].index("correction_paths_uncovered")
            ][1]["uncovered_paths"],
            ["/observations/0/primary_criterion_id"],
        )
        # ...then still publish degraded.
        self.assertIn("correction_completed_degraded", events.types())

        terminal_outcome, terminal_events, terminal_published, _ = run_once(
            OBSERVATION_POST_CORRECTION_WARNING_CODES
        )
        self.assertEqual(terminal_outcome.status, C.STATUS_FAILED)
        self.assertFalse(terminal_published)
        self.assertNotIn(
            "correction_completed_degraded", terminal_events.types()
        )

    def test_claim_evidence_residual_publishes_and_reaches_sidecar(self) -> None:
        # issue #98: a completed claim whose non-NV outcome carries no evidence
        # after the bounded Correction turn publishes with the MAJOR deduction
        # and reaches the post-correction-warnings sidecar that the skill
        # preflight downgrades on — instead of dying CORRECTION_INVALID_TERMINAL.
        document = {
            "claim_reviews": [{
                "claim_id": "Feat-01/AC-1",
                "local_outcome": "SUPPORTED",
                "evidence_ids": [],
                "unit_reviews": [],
            }],
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "SUPPORTED",
                "criterion_ids": ["CORRECTNESS-SOURCE-SUPPORT"],
                "claim_ids": ["Feat-01/AC-1"],
                "evidence": [],
            }],
        }
        residual = {
            "code": "EVIDENCE_REQUIRED_MISSING",
            "path": "observation.claim_reviews[0].evidence_ids",
            "entity_type": "claim",
            "entity_id": "Feat-01/AC-1",
            "expected": "evidence for this outcome",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir)
            self._seed_candidate(
                run_dir, "Feat-01.json", document, [residual],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-01.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: [] if doc["claim_reviews"][0]["evidence_ids"] else [
                    TypedError.from_dict(residual)
                ],
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="work_item_completed",
                allow_degraded_publish=True,
                degraded_publish_codes=(
                    OBSERVATION_POST_CORRECTION_WARNING_CODES
                    | DEFECT_KEYS_DEGRADED_PUBLISH_CODES
                ),
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(published)
        self.assertEqual(executor.calls, ["correct"])
        self.assertIn("correction_completed_with_warnings", events.types())
        self.assertIn(
            "EVIDENCE_REQUIRED_MISSING",
            [record["error"]["code"] for record in records],
        )

    def test_malformed_evidence_rows_are_stripped_as_a_group(self) -> None:
        # issue #99: correction-fabricated evidence rows (no evidence_id, no
        # content_hash) must be stripped deterministically — including two in
        # the same array, where descending-order removal avoids index shifts.
        document = {
            "criterion_results": [{
                "criterion_id": "FUNCTION-FEAT-DECOMPOSITION",
                "evidence": [
                    {"evidence_id": "EV-1", "type": "spec_location",
                     "path": "specs/a.md", "content_hash": "sha256:" + "0" * 64},
                    {"type": "spec_location", "path": "specs/b.md",
                     "content_hash": None, "description": "fabricated"},
                    {"evidence_id": "EV-2", "type": "review_record",
                     "path": "dir", "content_hash": None},
                    {"type": "design_location", "path": "specs/c.md",
                     "content_hash": None},
                ],
            }],
        }
        errors = [
            TypedError(
                "EVIDENCE_ROW_INVALID",
                "aggregation.criterion_results[FUNCTION-FEAT-DECOMPOSITION]"
                ".evidence[1]",
                entity_type="evidence", expected="row",
            ),
            TypedError(
                "EVIDENCE_ROW_INVALID",
                "aggregation.criterion_results[FUNCTION-FEAT-DECOMPOSITION]"
                ".evidence[3]",
                entity_type="evidence", expected="row",
            ),
        ]
        corrected, changes, unresolved = apply_deterministic_correction(
            document, errors
        )
        self.assertFalse(unresolved)
        self.assertEqual(len(changes), 2)
        evidence = corrected["criterion_results"][0]["evidence"]
        self.assertEqual(
            [row.get("evidence_id") for row in evidence], ["EV-1", "EV-2"],
        )

    def test_empty_allowlist_menu_offers_required_types(self) -> None:
        # issue #99: a Criterion with an empty allowlist mapping received an
        # empty correction menu and fabricated raw evidence rows the final
        # schema rejected.  The menu must offer catalog rows of the required
        # types instead.
        context = {
            "criteria": [{
                "criterion_id": "FUNCTION-FEAT-DECOMPOSITION",
                "evidence_ids": [],
                "evidence_ids_by_type": {},
                "required_evidence_types": [
                    "registry_entry", "spec_location", "source_citation",
                ],
            }],
            "evidence_catalog": {
                "EV-s1": {"evidence_id": "EV-s1", "type": "spec_location"},
                "EV-s2": {"evidence_id": "EV-s2", "type": "spec_location"},
                "EV-c1": {"evidence_id": "EV-c1", "type": "source_citation"},
                "EV-t1": {"evidence_id": "EV-t1", "type": "test_evidence"},
            },
            "observations": {}, "claims": {}, "units": {},
        }
        projected = build_aggregation_correction_context(
            context,
            {"criterion_results": [
                {"criterion_id": "FUNCTION-FEAT-DECOMPOSITION"},
            ]},
            [{
                "code": "EVIDENCE_REQUIRED_MISSING",
                "entity_type": "criterion",
                "entity_id": "FUNCTION-FEAT-DECOMPOSITION",
                "path": "aggregation.criterion_results["
                        "FUNCTION-FEAT-DECOMPOSITION].evidence",
            }],
        )
        self.assertEqual(
            set(projected["evidence_catalog"]),
            {"EV-s1", "EV-s2", "EV-c1"},
        )

    def test_non_empty_allowlist_menu_stays_scoped(self) -> None:
        context = {
            "criteria": [{
                "criterion_id": "SPEC-TRACEABILITY",
                "evidence_ids": ["EV-t1"],
                "evidence_ids_by_type": {"test_evidence": ["EV-t1"]},
                "required_evidence_types": ["spec_location", "test_evidence"],
            }],
            "evidence_catalog": {
                "EV-s1": {"evidence_id": "EV-s1", "type": "spec_location"},
                "EV-t1": {"evidence_id": "EV-t1", "type": "test_evidence"},
            },
            "observations": {}, "claims": {}, "units": {},
        }
        projected = build_aggregation_correction_context(
            context,
            {"criterion_results": [{"criterion_id": "SPEC-TRACEABILITY"}]},
            [{
                "code": "EVIDENCE_TYPE_MISSING",
                "entity_type": "criterion",
                "entity_id": "SPEC-TRACEABILITY",
                "path": "aggregation.criterion_results[SPEC-TRACEABILITY].evidence",
            }],
        )
        self.assertEqual(set(projected["evidence_catalog"]), {"EV-t1"})

    def test_malformed_evidence_rows_stripped_then_degrade_publish(self) -> None:
        # issue #99 (job cad1bb43): a criterion whose only evidence rows are
        # malformed gets them stripped deterministically; the emptied
        # criterion falls to EVIDENCE_REQUIRED_MISSING, the model turn cannot
        # fix it, and the residual publishes with the MAJOR deduction instead
        # of dying at assemble_semantic_result.
        document = {
            "criterion_results": [{
                "criterion_id": "FUNCTION-FEAT-DECOMPOSITION",
                "evidence": [{
                    "type": "spec_location", "path": "specs/a.md",
                    "content_hash": None, "description": "fabricated",
                }],
            }],
        }
        row_error = {
            "code": "EVIDENCE_ROW_INVALID",
            "path": "aggregation.criterion_results[FUNCTION-FEAT-DECOMPOSITION]"
                    ".evidence[0]",
            "entity_type": "evidence",
            "expected": "row",
            "repairability": "SERVICE_NORMALIZATION",
        }
        empty_error = {
            "code": "EVIDENCE_REQUIRED_MISSING",
            "path": "aggregation.criterion_results[FUNCTION-FEAT-DECOMPOSITION]"
                    ".evidence",
            "entity_type": "criterion",
            "entity_id": "FUNCTION-FEAT-DECOMPOSITION",
            "expected": "at least one evidence item",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            self._seed_candidate(
                run_dir, "aggregation.json", document, [row_error],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: [] if doc["criterion_results"][0]["evidence"] else [
                    TypedError.from_dict(empty_error)
                ],
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        self.assertEqual(published[0]["criterion_results"][0]["evidence"], [])
        self.assertIn("candidate_deterministic_repaired", events.types())
        self.assertIn("correction_completed_with_warnings", events.types())
        self.assertIn(
            "EVIDENCE_REQUIRED_MISSING",
            [record["error"]["code"] for record in records],
        )

    def test_defect_primary_backfill_rescues_aggregation_correction(self) -> None:
        # issue #100 (job 61584665): an unambiguous ownership primary is
        # backfilled deterministically; an ambiguous one is folded into the
        # model turn with a shape-aware (scalar) value menu, the model patch
        # fixes it, and the contradiction residual publishes with the MINOR
        # deduction instead of dying in the patch-value deadlock.
        document = {
            "criterion_results": [
                {"criterion_id": "SPEC-RULE-COMPLETENESS", "findings": [
                    {"finding_id": "SEM-c1758fa3c48b37dadc2aabee"},
                ]},
                {"criterion_id": "SPEC-TRACEABILITY", "findings": [
                    {"finding_id": "SEM-080a405a20e08bb73d2be989"},
                    {"finding_id": "SEM-shared00000000000000002"},
                ]},
                {"criterion_id": "DESIGN-DECISION-QUALITY", "findings": [
                    {"finding_id": "SEM-shared00000000000000001"},
                ]},
            ],
            "defect_ownership": [
                {"defect_key": "feat-04.animatemode-storage-path-conflict",
                 "primary_criterion_id": None,
                 "finding_ids": ["SEM-c1758fa3c48b37dadc2aabee"]},
                {"defect_key": "feat-06.ambiguous-owner",
                 "primary_criterion_id": None,
                 "finding_ids": ["SEM-shared00000000000000001",
                                 "SEM-shared00000000000000002"]},
            ],
            "contradiction_bases": [{
                "criterion_id": "CONTRADICTED-X",
                "primary_defect_key": "feat-01.adr1-capi-modifier-stale",
            }],
        }
        primary_error = {
            "code": "DEFECT_PRIMARY_MISSING",
            "path": "aggregation.defect_ownership[0].primary_criterion_id",
            "entity_type": "defect",
            "entity_id": "feat-04.animatemode-storage-path-conflict",
            "expected": "primary criterion for the owned findings",
            "repairability": "SERVICE_NORMALIZATION",
        }
        ambiguous_error = {
            "code": "DEFECT_PRIMARY_MISSING",
            "path": "aggregation.defect_ownership[1].primary_criterion_id",
            "entity_type": "defect",
            "entity_id": "feat-06.ambiguous-owner",
            "expected": "primary criterion for the owned findings",
            "repairability": "SERVICE_NORMALIZATION",
        }
        contradiction_error = {
            "code": "CONTRADICTION_BASIS_INVALID",
            "path": "aggregation.contradiction_bases[0].primary_defect_key",
            "entity_type": "defect",
            "entity_id": "feat-01.adr1-capi-modifier-stale",
            "expected": "basis defects must cover every CONTRADICTED Criterion",
            "repairability": "MODEL_CORRECTION",
        }
        captured_menus: list[dict] = []

        class _MenuCapturingExecutor:
            def __init__(self) -> None:
                self.calls: list[str] = []

            def execute(self, work, emit, cancel=None):
                mode = work.prompt_extras.get("mode", "observe")
                self.calls.append(mode)
                if mode == "correct":
                    captured_menus.append(
                        work.prompt_extras.get("correction_contract", {}).get(
                            "allowed_values_by_path", {}
                        )
                    )
                    return C.ExecutionResult(
                        status=C.STATUS_COMPLETED,
                        observation={"patches": [{
                            "op": "replace",
                            "path": "/defect_ownership/1/primary_criterion_id",
                            "value": json.dumps("SPEC-TRACEABILITY"),
                        }]},
                    )
                raise AssertionError("observe should be pre-seeded")

        def _validate(doc):
            errors = [TypedError.from_dict(contradiction_error)]
            for index, row in enumerate(doc["defect_ownership"]):
                if not row["primary_criterion_id"]:
                    errors.append(TypedError.from_dict(
                        primary_error if index == 0 else ambiguous_error
                    ))
            return errors

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            from dataclasses import replace as _replace
            work = _replace(work, prompt_extras={
                **work.prompt_extras,
                "machine_contract": {
                    "valid_criterion_ids": [
                        "SPEC-RULE-COMPLETENESS", "SPEC-TRACEABILITY",
                    ],
                },
            })
            self._seed_candidate(
                run_dir, "aggregation.json", document,
                [primary_error, ambiguous_error, contradiction_error],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _MenuCapturingExecutor()
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=_validate,
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        self.assertEqual(
            published[0]["defect_ownership"][0]["primary_criterion_id"],
            "SPEC-RULE-COMPLETENESS",
        )
        self.assertEqual(
            published[0]["defect_ownership"][1]["primary_criterion_id"],
            "SPEC-TRACEABILITY",
        )
        self.assertEqual(
            captured_menus[0]["/defect_ownership/1/primary_criterion_id"][
                "field_type"
            ],
            "scalar",
        )
        self.assertIn("candidate_deterministic_repaired", events.types())
        self.assertIn("correction_completed_with_warnings", events.types())
        # CONTRADICTION_BASIS_INVALID is downgraded unconditionally by the
        # skill preflight's marker policy, so it never enters the kernel
        # sidecar; the warning stays visible in the completion event.
        warning_event = next(
            payload for event_type, payload in events.rows
            if event_type == "correction_completed_with_warnings"
        )
        self.assertIn(
            "CONTRADICTION_BASIS_INVALID",
            [warning["code"] for warning in warning_event["warnings"]],
        )

    def test_defect_keys_required_binds_from_sole_owning_observation(self) -> None:
        # issue #101: DEFECT_KEYS_REQUIRED shares the DEFECT_KEY_UNDEFINED
        # binding — fill the adverse claim's ownership when exactly one
        # observation-defined key covers it; ambiguous or unbacked claims
        # stay with the bounded model turn.
        error = TypedError(
            "DEFECT_KEYS_REQUIRED",
            "observation.claim_reviews[0].defect_keys",
            entity_type="claim", entity_id="Feat-02/NFR-346",
        )
        unambiguous = {
            "claim_reviews": [{
                "claim_id": "Feat-02/NFR-346",
                "local_outcome": "CONFLICT",
                "defect_keys": [],
            }],
            "observations": [{
                "claim_ids": ["Feat-02/NFR-346"],
                "local_outcome": "CONFLICT",
                "defect_key": "dumpinfo-missing-state-fields",
            }],
        }
        corrected, changes, unresolved = apply_deterministic_correction(
            unambiguous, [error]
        )
        self.assertFalse(unresolved)
        self.assertEqual(
            corrected["claim_reviews"][0]["defect_keys"],
            ["dumpinfo-missing-state-fields"],
        )
        self.assertTrue(changes)
        unbacked = {
            "claim_reviews": [unambiguous["claim_reviews"][0]],
            "observations": [{
                "claim_ids": ["Feat-02/AC-1"],
                "local_outcome": "SUPPORTED",
                "defect_key": None,
            }],
        }
        corrected2, changes2, unresolved2 = apply_deterministic_correction(
            unbacked, [error]
        )
        self.assertEqual(unresolved2, [error])
        self.assertEqual(changes2, [])
        self.assertEqual(corrected2["claim_reviews"][0]["defect_keys"], [])

    def test_cleared_adverse_claim_publishes_degraded_with_sidecar(self) -> None:
        # issue #101 (job 4635516e): after the bounded turn fails to
        # establish ownership for a CONFLICT claim, the residual publishes
        # degraded (MAJOR) and reaches the post-correction-warnings sidecar
        # that the skill preflight downgrades on — instead of dying at the
        # aggregation preflight after the whole run completed.
        document = {
            "claim_reviews": [{
                "claim_id": "Feat-02/NFR-346",
                "local_outcome": "CONFLICT",
                "defect_keys": [],
                "unit_reviews": [],
            }],
            "observations": [],
        }
        residual = {
            "code": "DEFECT_KEYS_REQUIRED",
            "path": "observation.claim_reviews[0].defect_keys",
            "entity_type": "claim",
            "entity_id": "Feat-02/NFR-346",
            "expected": "defect keys for conflict or missing claims",
            "repairability": "SERVICE_NORMALIZATION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir, feat_id="feature:Feat-02")
            self._seed_candidate(
                run_dir, "Feat-02.json", document, [residual],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-02.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: (
                    [] if doc["claim_reviews"][0]["defect_keys"] else [
                        TypedError.from_dict(residual)
                    ]
                ),
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="work_item_completed",
                allow_degraded_publish=True,
                degraded_publish_codes=(
                    OBSERVATION_POST_CORRECTION_WARNING_CODES
                    | DEFECT_KEYS_DEGRADED_PUBLISH_CODES
                ),
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        self.assertEqual(published[0]["claim_reviews"][0]["defect_keys"], [])
        self.assertIn("correction_completed_with_warnings", events.types())
        self.assertIn(
            "DEFECT_KEYS_REQUIRED",
            [record["error"]["code"] for record in records],
        )

    def test_unrecorded_post_correction_residual_now_reaches_sidecar(self) -> None:
        # issue #103 (jobs 81792106/deb7a6a5): post-correction residuals in
        # unregistered MODEL_CORRECTION codes (evidence cardinality, check
        # coverage) used to be dropped from the blocking set WITHOUT any
        # sidecar record, so the preflight rejected the published document
        # with no tolerance path.  Every dropped residual must be recorded.
        document = {
            "claim_reviews": [],
            "observations": [{
                "observation_id": "OBS-1",
                "local_outcome": "CONFLICT",
                "criterion_ids": ["CORRECTNESS-SOURCE-SUPPORT"],
                "check_ids": [],
                "claim_ids": ["Feat-01/AC-1"],
                "evidence": [],
            }],
        }
        residual = {
            "code": "EVIDENCE_CARDINALITY_VIOLATED",
            "path": "observation.observations[0].evidence",
            "entity_type": "observation", "entity_id": "OBS-1",
            "expected": ">= 1 evidence items for CONFLICT", "actual": "0",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir)
            self._seed_candidate(
                run_dir, "Feat-01.json", document, [residual],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-01.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: (
                    [] if doc["observations"][0]["evidence"] else [
                        TypedError.from_dict(residual)
                    ]
                ),
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="work_item_completed",
                allow_degraded_publish=True,
                degraded_publish_codes=(
                    OBSERVATION_POST_CORRECTION_WARNING_CODES
                    | DEFECT_KEYS_DEGRADED_PUBLISH_CODES
                ),
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        self.assertIn("correction_completed_with_warnings", events.types())
        self.assertIn(
            "EVIDENCE_CARDINALITY_VIOLATED",
            [record["error"]["code"] for record in records],
        )

    def test_correction_menu_rows_match_published_format(self) -> None:
        # issue #112 (job c3f7b3db): the model copies the menu row format
        # verbatim, so the menu must already match the published property
        # whitelist — catalog-only provenance fields must not be offered.
        context = {
            "criteria": [{
                "criterion_id": "CORRECTNESS-SDK-CONTRACT",
                "evidence_ids": [],
                "evidence_ids_by_type": {},
                "required_evidence_types": ["source_citation"],
            }],
            "evidence_catalog": {
                "EV-c1": {
                    "evidence_id": "EV-c1", "type": "source_citation",
                    "path": "frameworks/x.ts", "source_revision": "rev",
                    "content_hash": "sha256:" + "0" * 64,
                    "description": "menu row",
                    "source_work_item_id": "feature:Feat-01",
                    "source_evidence_id": "e18",
                },
            },
            "observations": {}, "claims": {}, "units": {},
        }
        projected = build_aggregation_correction_context(
            context,
            {"criterion_results": [{"criterion_id": "CORRECTNESS-SDK-CONTRACT"}]},
            [{
                "code": "EVIDENCE_REQUIRED_MISSING",
                "entity_type": "criterion",
                "entity_id": "CORRECTNESS-SDK-CONTRACT",
                "path": "aggregation.criterion_results["
                        "CORRECTNESS-SDK-CONTRACT].evidence",
            }],
        )
        menu_row = projected["evidence_catalog"]["EV-c1"]
        self.assertNotIn("source_work_item_id", menu_row)
        self.assertNotIn("source_evidence_id", menu_row)
        self.assertIn("content_hash", menu_row)
        self.assertIn("description", menu_row)

    def test_type_deficient_allowlist_menu_offers_required_types(self) -> None:
        # issue #104 (job 99131e31): a Criterion whose allowlist carries only
        # a wrong-type row received a menu with no legal citation and cleared
        # its evidence, leaving dangling finding references for the final
        # gate.  The menu must offer compliant-type catalog rows and reflect
        # them in the projected allowlist.
        context = {
            "criteria": [{
                "criterion_id": "CORRECTNESS-SDK-CONTRACT",
                "evidence_ids": ["EV-wrong"],
                "evidence_ids_by_type": {"design_location": ["EV-wrong"]},
                "required_evidence_types": [
                    "sdk_declaration", "source_citation",
                ],
            }],
            "evidence_catalog": {
                "EV-wrong": {"evidence_id": "EV-wrong", "type": "design_location"},
                "EV-c1": {"evidence_id": "EV-c1", "type": "source_citation"},
                "EV-c2": {"evidence_id": "EV-c2", "type": "source_citation"},
                "EV-d1": {"evidence_id": "EV-d1", "type": "design_location"},
            },
            "observations": {}, "claims": {}, "units": {},
        }
        projected = build_aggregation_correction_context(
            context,
            {"criterion_results": [{"criterion_id": "CORRECTNESS-SDK-CONTRACT"}]},
            [{
                "code": "EVIDENCE_TYPE_MISSING",
                "entity_type": "criterion",
                "entity_id": "CORRECTNESS-SDK-CONTRACT",
                "path": "aggregation.criterion_results["
                        "CORRECTNESS-SDK-CONTRACT].evidence",
            }],
        )
        self.assertEqual(
            set(projected["evidence_catalog"]),
            {"EV-wrong", "EV-c1", "EV-c2"},
        )
        row = projected["criteria"][0]
        self.assertIn("EV-c1", row["evidence_ids"])
        self.assertIn("EV-c1", row["evidence_ids_by_type"]["source_citation"])

    def test_compliant_allowlist_menu_stays_scoped(self) -> None:
        # A Criterion already citing a required-type row keeps its scoped
        # menu: the type-deficit supply must not over-offer.
        context = {
            "criteria": [{
                "criterion_id": "CORRECTNESS-SDK-CONTRACT",
                "evidence_ids": ["EV-c1"],
                "evidence_ids_by_type": {"source_citation": ["EV-c1"]},
                "required_evidence_types": [
                    "sdk_declaration", "source_citation",
                ],
            }],
            "evidence_catalog": {
                "EV-c1": {"evidence_id": "EV-c1", "type": "source_citation"},
                "EV-c2": {"evidence_id": "EV-c2", "type": "source_citation"},
            },
            "observations": {}, "claims": {}, "units": {},
        }
        projected = build_aggregation_correction_context(
            context,
            {"criterion_results": [{"criterion_id": "CORRECTNESS-SDK-CONTRACT"}]},
            [{
                "code": "EVIDENCE_TYPE_MISSING",
                "entity_type": "criterion",
                "entity_id": "CORRECTNESS-SDK-CONTRACT",
                "path": "aggregation.criterion_results["
                        "CORRECTNESS-SDK-CONTRACT].evidence",
            }],
        )
        self.assertEqual(set(projected["evidence_catalog"]), {"EV-c1"})

    def test_cleared_criterion_evidence_reconciles_dangling_finding_refs(self) -> None:
        # issue #104 (job 99131e31): a correction clearing a Criterion's
        # evidence left the finding's evidence_ids dangling; the kernel treats
        # that as a non-blocking warning while the assemble gate treats it as
        # hard.  The post-patch reconciliation must strip the dangling refs
        # and record the service-warning note so the skill tolerance chain
        # engages, with the emptied criterion degrading via its registered
        # residual.
        document = {
            "criterion_results": [{
                "criterion_id": "CORRECTNESS-SDK-CONTRACT",
                "conclusion": "PARTIALLY_SUPPORTED",
                "evidence": [{
                    "evidence_id": "EV-wrong", "type": "design_location",
                    "path": "specs/a.md", "content_hash": "sha256:" + "0" * 64,
                }],
                "findings": [{
                    "finding_id": "SEM-80a2cb26ffea5e0468affcf6",
                    "message": "SDK 契约与源码声明存在偏差，需补齐声明。",
                    "recommendation": "对照冻结源码补齐 sdk_declaration 引用。",
                    "severity": "Major",
                    "evidence_ids": ["EV-wrong"],
                }],
                "claim_ids": [],
            }],
        }
        type_error = {
            "code": "EVIDENCE_TYPE_MISSING",
            "path": "aggregation.criterion_results[CORRECTNESS-SDK-CONTRACT].evidence",
            "entity_type": "criterion",
            "entity_id": "CORRECTNESS-SDK-CONTRACT",
            "expected": "at least one evidence of type ['sdk_declaration', 'source_citation']",
            "repairability": "MODEL_CORRECTION",
        }
        empty_error = {
            "code": "EVIDENCE_REQUIRED_MISSING",
            "path": "aggregation.criterion_results[CORRECTNESS-SDK-CONTRACT].evidence",
            "entity_type": "criterion",
            "entity_id": "CORRECTNESS-SDK-CONTRACT",
            "expected": "at least one evidence item for PARTIALLY_SUPPORTED",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            self._seed_candidate(
                run_dir, "aggregation.json", document, [type_error],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[{
                "op": "replace",
                "path": "/criterion_results/0/evidence",
                "value": json.dumps([]),
            }])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: (
                    [] if doc["criterion_results"][0]["evidence"] else [
                        TypedError.from_dict(empty_error)
                    ]
                ),
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        criterion = published[0]["criterion_results"][0]
        self.assertEqual(criterion["evidence"], [])
        self.assertEqual(criterion["findings"][0]["evidence_ids"], [])
        notes = published[0].get("notes") or []
        self.assertTrue(
            any(n.startswith("service-warning:FINDING_EVIDENCE_UNKNOWN:")
                for n in notes)
        )
        self.assertIn("correction_finding_evidence_reconciled", events.types())
        self.assertIn("correction_completed_with_warnings", events.types())
        self.assertIn(
            "EVIDENCE_REQUIRED_MISSING",
            [record["error"]["code"] for record in records],
        )

    def test_malformed_appended_finding_drops_and_degrades(self) -> None:
        # issue #105 (job d18dea46): a correction appending a finding without
        # the schema fields (conclusion/recommendation/criterion_id) used to
        # reach assemble and hard-fail.  The reconciliation backfills the
        # derivable identity fields and drops the row whose model-owned
        # semantics cannot be invented; the FINDING_CARDINALITY residual then
        # degrades on the aggregation stage's unrestricted post-correction
        # policy, and the skill's own cardinality markers already downgrade
        # the matching final-gate errors.
        document = {
            "criterion_results": [{
                "criterion_id": "COMPATIBILITY-API-VERSION",
                "conclusion": "PARTIALLY_SUPPORTED",
                "findings": [],
                "claim_ids": [],
            }],
        }
        cardinality_error = {
            "code": "FINDING_CARDINALITY_VIOLATED",
            "path": "aggregation.criterion_results["
                    "COMPATIBILITY-API-VERSION].findings",
            "entity_type": "criterion",
            "entity_id": "COMPATIBILITY-API-VERSION",
            "expected": "at least one finding for PARTIALLY_SUPPORTED",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            self._seed_candidate(
                run_dir, "aggregation.json", document, [cardinality_error],
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[{
                "op": "replace",
                "path": "/criterion_results/0/findings",
                "value": json.dumps([{
                    "severity": "Major",
                    "message": "Tabs 容器实现路径差异导致部分支持。",
                    "evidence_ids": [],
                }]),
            }])
            published: list[dict] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: (
                    [] if doc["criterion_results"][0]["findings"] else [
                        TypedError.from_dict(cardinality_error)
                    ]
                ),
                base_contract=work.prompt_extras,
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="aggregation_completed",
                allow_degraded_publish=True,
                on_post_correction_warnings=lambda errors: (
                    record_post_correction_warnings(
                        run_dir, work.work_item_id, errors
                    )
                ),
            )
            records = load_post_correction_warning_records(run_dir)
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertEqual(executor.calls, ["correct"])
        criterion = published[0]["criterion_results"][0]
        self.assertEqual(criterion["findings"], [])
        self.assertIn("correction_finding_schema_reconciled", events.types())
        self.assertIn("correction_completed_with_warnings", events.types())
        # FINDING_CARDINALITY_VIOLATED rides the skill's marker downgrade
        # (FINDING_CARDINALITY_WARNING_MARKERS), not the sidecar — the
        # warning stays visible in the completion event.
        warning_event = next(
            payload for event_type, payload in events.rows
            if event_type == "correction_completed_with_warnings"
        )
        self.assertIn(
            "FINDING_CARDINALITY_VIOLATED",
            [warning["code"] for warning in warning_event["warnings"]],
        )

    def test_finding_contract_disclosed_for_cardinality_errors(self) -> None:
        # issue #105: the correction turn was asked to "add one finding" with
        # no field definition anywhere in its context; the contract must
        # disclose the finding schema.
        document = {
            "criterion_results": [{
                "criterion_id": "COMPATIBILITY-API-VERSION",
                "findings": [],
            }],
        }
        error = {
            "code": "FINDING_CARDINALITY_VIOLATED",
            "path": "aggregation.criterion_results["
                    "COMPATIBILITY-API-VERSION].findings",
            "entity_type": "criterion",
            "entity_id": "COMPATIBILITY-API-VERSION",
            "repairability": "MODEL_CORRECTION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            self._seed_candidate(
                run_dir, "aggregation.json", document, [error],
                work_item_id=work.work_item_id,
            )
            captured: list[dict] = []

            class _CaptureExecutor:
                def execute(self, work_, emit, cancel=None):
                    if work_.prompt_extras.get("mode") == "correct":
                        captured.append(work_.prompt_extras.get(
                            "correction_contract", {}
                        ))
                        return C.ExecutionResult(
                            status=C.STATUS_COMPLETED,
                            observation={"patches": []},
                        )
                    raise AssertionError("observe should be pre-seeded")

            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=_CaptureExecutor(),
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=_Events(),
            )
            flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda _doc: [TypedError.from_dict(error)],
                base_contract=work.prompt_extras,
                on_publish=lambda d: True,
                fingerprint="fp", stage_event="aggregation_completed",
            )
        rules = " ".join(captured[0].get("value_rules", []))
        self.assertIn("recommendation", rules)
        self.assertIn("conclusion", rules)
        self.assertIn("severity", rules)

    def test_conclusion_forbidden_paths_expose_conclusion_field(self) -> None:
        # issue #106: the validator path targets the Criterion row; the
        # bounded turn repairs the conclusion field.
        document = {"criterion_results": [
            {"criterion_id": "FUNCTION-FEAT-COVERAGE"},
            {"criterion_id": "DESIGN-FEAT-RUNTIME-COVERAGE"},
        ]}
        error = TypedError(
            "MAPPING_CONCLUSION_FORBIDDEN",
            "aggregation.criterion_results[FUNCTION-FEAT-COVERAGE]",
            entity_type="criterion", entity_id="FUNCTION-FEAT-COVERAGE",
        )
        paths = resolve_typed_error_json_paths(document, error)
        self.assertEqual(paths, [
            "/criterion_results/0",
            "/criterion_results/0/conclusion",
        ])
        patch = [{"op": "replace", "path": paths[1], "value": "PARTIALLY_SUPPORTED"}]
        self.assertEqual(
            validate_patch_scope(patch, allowed_paths=paths, immutable_paths=[]),
            [],
        )

    def test_conclusion_contract_disclosed_for_mapping_errors(self) -> None:
        # issue #106: the aggregation policy and the criterion's outcome
        # counts must be disclosed when a conclusion violation reaches the
        # bounded turn.
        document = {
            "criterion_results": [{
                "criterion_id": "FUNCTION-FEAT-COVERAGE",
                "conclusion": "SUPPORTED",
            }],
        }
        error = {
            "code": "MAPPING_CONCLUSION_FORBIDDEN",
            "path": "aggregation.criterion_results[FUNCTION-FEAT-COVERAGE]",
            "entity_type": "criterion",
            "entity_id": "FUNCTION-FEAT-COVERAGE",
            "expected": "conclusion not in forbidden_conclusions "
                        "['SUPPORTED', 'NOT_APPLICABLE']",
            "actual": "SUPPORTED",
            "repairability": "MODEL_CORRECTION",
        }
        captured: list[dict] = []

        class _CaptureExecutor:
            def execute(self, work, emit, cancel=None):
                if work.prompt_extras.get("mode") == "correct":
                    captured.append(work.prompt_extras.get(
                        "correction_contract", {}
                    ))
                    return C.ExecutionResult(
                        status=C.STATUS_COMPLETED,
                        observation={"patches": [{
                            "op": "replace",
                            "path": "/criterion_results/0/conclusion",
                            "value": json.dumps("PARTIALLY_SUPPORTED"),
                        }]},
                    )
                raise AssertionError("observe should be pre-seeded")

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _aggregation_work(run_dir)
            self._seed_candidate(
                run_dir, "aggregation.json", document, [error],
                work_item_id=work.work_item_id,
            )
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=_CaptureExecutor(),
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=_Events(),
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "aggregation.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda doc: (
                    [] if doc["criterion_results"][0]["conclusion"]
                    == "PARTIALLY_SUPPORTED" else [TypedError.from_dict(error)]
                ),
                base_contract=work.prompt_extras,
                on_publish=lambda d: True,
                fingerprint="fp", stage_event="aggregation_completed",
            )
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        rules = " ".join(captured[0].get("value_rules", []))
        self.assertIn("NOT_VERIFIABLE", rules)
        self.assertIn("SUPPORTED and NOT_APPLICABLE are forbidden", rules)
        self.assertIn(
            "/criterion_results/0/conclusion",
            captured[0].get("allowed_paths", []),
        )

    def test_evidence_row_backfilled_from_catalog_before_strip(self) -> None:
        # issue #108 (job 2e235c60): a correction transcribing an 8-row
        # evidence array dropped one hex char from an existing row's
        # content_hash.  The row's evidence_id exists in the canonical
        # catalog with the correct hash — repair it losslessly instead of
        # stripping, so the findings citing it never dangle.
        good_hash = "sha256:" + "0" * 64
        broken_hash = "sha256:" + "0" * 63
        document = {
            "criterion_results": [{
                "criterion_id": "DESIGN-VERIFICATION-PLAN",
                "evidence": [
                    {"evidence_id": "EV-1", "type": "spec_location",
                     "path": "specs/a.md", "content_hash": good_hash},
                    {"evidence_id": "EV-2", "type": "spec_location",
                     "path": "specs/b.md", "content_hash": broken_hash},
                ],
                "findings": [{
                    "finding_id": "SEM-1",
                    "evidence_ids": ["EV-2"],
                }],
            }],
        }
        catalog = evidence_catalog_map([
            {"evidence_id": "EV-1", "type": "spec_location",
             "path": "specs/a.md", "content_hash": good_hash},
            {"evidence_id": "EV-2", "type": "spec_location",
             "path": "specs/b.md", "content_hash": good_hash},
        ])
        error = TypedError(
            "EVIDENCE_ROW_INVALID",
            "aggregation.criterion_results[DESIGN-VERIFICATION-PLAN].evidence[1]",
            entity_type="evidence", entity_id="EV-2",
            expected="sha256 content hash", actual=broken_hash,
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error], evidence_catalog=catalog,
        )
        self.assertFalse(unresolved)
        self.assertEqual(len(changes), 1)
        self.assertIn("repaired from catalog", changes[0])
        evidence = corrected["criterion_results"][0]["evidence"]
        self.assertEqual(
            [e["evidence_id"] for e in evidence], ["EV-1", "EV-2"]
        )
        self.assertEqual(evidence[1]["content_hash"], good_hash)
        # The finding's citation stays intact — no dangling reconciliation.
        self.assertEqual(
            corrected["criterion_results"][0]["findings"][0]["evidence_ids"],
            ["EV-2"],
        )

    def test_uncataloged_evidence_row_strip_reconciles_findings(self) -> None:
        # The strip fallback must reconcile findings immediately (issue #108):
        # the #104 reconciliation ran before the strip and could not see the
        # dangling reference the strip creates.
        document = {
            "criterion_results": [{
                "criterion_id": "DESIGN-VERIFICATION-PLAN",
                "evidence": [
                    {"evidence_id": "EV-1", "type": "spec_location",
                     "path": "specs/a.md", "content_hash": "sha256:" + "0" * 64},
                    {"evidence_id": "EV-orphan", "type": "spec_location",
                     "path": "specs/x.md", "content_hash": "sha256:" + "0" * 63},
                ],
                "findings": [{
                    "finding_id": "SEM-2",
                    "evidence_ids": ["EV-orphan"],
                }],
            }],
        }
        error = TypedError(
            "EVIDENCE_ROW_INVALID",
            "aggregation.criterion_results[DESIGN-VERIFICATION-PLAN].evidence[1]",
            entity_type="evidence", entity_id="EV-orphan",
            expected="sha256 content hash", actual="broken",
        )
        corrected, changes, unresolved = apply_deterministic_correction(
            document, [error], evidence_catalog=evidence_catalog_map([]),
        )
        self.assertFalse(unresolved)
        evidence = corrected["criterion_results"][0]["evidence"]
        self.assertEqual([e["evidence_id"] for e in evidence], ["EV-1"])
        finding = corrected["criterion_results"][0]["findings"][0]
        self.assertEqual(finding["evidence_ids"], [])
        self.assertTrue(any("dangling" in c for c in changes))
        notes = corrected.get("notes") or []
        self.assertTrue(
            any(n.startswith("service-warning:FINDING_EVIDENCE_UNKNOWN:")
                for n in notes)
        )

    def test_observation_outcome_enum_canonicalized_or_folded(self) -> None:
        # issue #111: invented enum values that normalize to a legal
        # local_outcome are fixed deterministically; semantic inventions
        # (e.g. "PARTIAL") stay with the bounded Correction turn.
        document = {
            "observations": [
                {"observation_id": "OBS-1", "local_outcome": "supported",
                 "breadth": "FEAT_CORE"},
                {"observation_id": "OBS-2", "local_outcome": "PARTIAL",
                 "breadth": "feat_core"},
            ],
        }
        errors = [
            TypedError(
                "OBSERVATION_OUTCOME_INVALID",
                "observation.observations[0].local_outcome",
                entity_type="observation", entity_id="OBS-1",
                actual="supported",
            ),
            TypedError(
                "OBSERVATION_OUTCOME_INVALID",
                "observation.observations[0].breadth",
                entity_type="observation", entity_id="OBS-1",
                actual="FEAT_CORE",
            ),
            TypedError(
                "OBSERVATION_OUTCOME_INVALID",
                "observation.observations[1].local_outcome",
                entity_type="observation", entity_id="OBS-2",
                actual="PARTIAL",
            ),
        ]
        corrected, changes, unresolved = apply_deterministic_correction(
            document, errors
        )
        self.assertEqual(
            corrected["observations"][0]["local_outcome"], "SUPPORTED"
        )
        self.assertEqual(corrected["observations"][0]["breadth"], "feat_core")
        # "PARTIAL" is a semantic invention: unresolved for the model turn.
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(unresolved[0].entity_id, "OBS-2")
        self.assertEqual(
            corrected["observations"][1]["local_outcome"], "PARTIAL"
        )
        self.assertEqual(len(changes), 2)

    def test_appended_evidence_rows_trimmed_to_schema_whitelist(self) -> None:
        # issue #112 (job c3f7b3db): a correction row copied verbatim from
        # the evidence catalog carries the provenance fields
        # (source_work_item_id / source_evidence_id); the trim must strip
        # them losslessly and stay idempotent for conforming rows.
        document = {
            "criterion_results": [{
                "criterion_id": "CORRECTNESS-SDK-CONTRACT",
                "evidence": [
                    {
                        "evidence_id": "EV-1", "type": "source_citation",
                        "path": "frameworks/x.ts", "source_revision": "rev",
                        "content_hash": "sha256:" + "0" * 64,
                        "description": "hosted",
                        "source_work_item_id": "feature:Feat-01",
                        "source_evidence_id": "e1",
                    },
                ],
                "findings": [],
            }],
        }
        changes = normalize_aggregation_evidence_rows(document)
        row = document["criterion_results"][0]["evidence"][0]
        self.assertEqual(
            sorted(row.keys()),
            ["content_hash", "description", "evidence_id", "path",
             "source_revision", "type"],
        )
        self.assertEqual(len(changes), 1)
        self.assertIn("source_work_item_id", changes[0])
        # Idempotent: conforming rows produce no changes.
        self.assertEqual(normalize_aggregation_evidence_rows(document), [])

    def test_residual_non_hard_error_degrades_only_for_final_report(self) -> None:
        # A non-HARD service error the deterministic repair cannot resolve and
        # whose document-level path does not resolve to a patch target is not
        # foldable into a model turn.  With allow_degraded_publish the final
        # report is still published (degraded); without it the item terminates.
        # OBSERVATION_FIELD_INVALID is a service-owned, MINOR (non-HARD) code
        # with no deterministic handler and a non-resolvable document-level path.
        # (CHECK_COVERAGE_INCOMPLETE was previously used here but is now routed
        # MODEL_CORRECTION so a turn would run and the assertions no longer hold.)
        document = {"observations": [{"observation_id": "OBS-1", "unknown_field": "x"}]}
        residual = {
            "code": "OBSERVATION_FIELD_INVALID",
            "path": "aggregation.observations.unknown_field",
            "entity_type": "document",
            "repairability": "SERVICE_NORMALIZATION",
        }

        def run_once(allow: bool):
            with tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp)
                self._seed_candidate(
                    run_dir, "aggregation.json", document, [residual],
                )
                events = _Events()
                executor = _FlowExecutor(patches=[])
                published: list[dict] = []

                def normalize(payload):
                    return NormalizationResult(document=payload)

                def validate(_doc):
                    return [TypedError.from_dict(residual)]

                flow = JudgmentFlow(
                    ctx=SimpleNamespace(
                        run_dir=run_dir, job_id="job", run_id="run-1",
                    ),
                    executor=executor,
                    jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                    events=events,
                )
                outcome = flow.run(
                    work=_aggregation_work(run_dir),
                    output_path=run_dir / "aggregation.json",
                    template={}, normalize=normalize, validate=validate,
                    base_contract={"payload_kind": "aggregation"},
                    on_publish=lambda d: published.append(d) or True,
                    fingerprint="fp", stage_event="aggregation_completed",
                    allow_degraded_publish=allow,
                )
                return outcome, events, published

        degraded_outcome, degraded_events, degraded_published = run_once(True)
        self.assertEqual(degraded_outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(degraded_published)
        self.assertIn("correction_completed_degraded", degraded_events.types())
        # No model turn was consumed: the residual was non-foldable.
        self.assertNotIn("correct", _FlowExecutor().calls)

        terminal_outcome, _events, terminal_published = run_once(False)
        self.assertEqual(terminal_outcome.status, C.STATUS_FAILED)
        self.assertFalse(terminal_published)

    def test_observation_unit_residuals_publish_and_report_warnings(self) -> None:
        document = {
            "claim_reviews": [{
                "claim_id": "claim-1",
                "local_outcome": "NOT_VERIFIABLE",
                "reviewed_units": [],
                "unit_reviews": [],
            }],
        }
        residuals = [
            {
                "code": "UNIT_ROW_INVALID",
                "path": "observation.claim_reviews[0].unit_reviews",
                "entity_type": "claim",
                "entity_id": "claim-1",
                "repairability": "SERVICE_NORMALIZATION",
            },
            {
                "code": "UNIT_CLAIM_OUTCOME_CONFLICT",
                "path": "observation.claim_reviews[0].unit_reviews",
                "entity_type": "claim",
                "entity_id": "claim-1",
                "repairability": "SERVICE_NORMALIZATION",
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir)
            self._seed_candidate(
                run_dir,
                "Feat-01.json",
                document,
                residuals,
                work_item_id=work.work_item_id,
            )
            events = _Events()
            executor = _FlowExecutor(patches=[])
            published: list[dict] = []
            reported: list[TypedError] = []
            flow = JudgmentFlow(
                ctx=SimpleNamespace(
                    run_dir=run_dir, job_id="job", run_id="run-1",
                ),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )

            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-01.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda _document: [
                    TypedError.from_dict(error) for error in residuals
                ],
                base_contract={"payload_kind": "observation"},
                on_publish=lambda value: published.append(value) or True,
                fingerprint="fp",
                stage_event="work_item_completed",
                allow_degraded_publish=True,
                degraded_publish_codes=frozenset({
                    "UNIT_ROW_INVALID", "UNIT_CLAIM_OUTCOME_CONFLICT",
                }),
                on_post_correction_warnings=reported.extend,
            )

        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(published)
        self.assertIn("correct", executor.calls)
        self.assertEqual(
            {error.code for error in reported},
            {"UNIT_ROW_INVALID", "UNIT_CLAIM_OUTCOME_CONFLICT"},
        )
        self.assertIn("correction_completed_with_warnings", events.types())

    def test_observation_degradation_rejects_unregistered_residual(self) -> None:
        residual = {
            "code": "OBSERVATION_FIELD_INVALID",
            "path": "observation.observations.unknown_field",
            "entity_type": "document",
            "repairability": "SERVICE_NORMALIZATION",
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            work = _observation_work(run_dir)
            self._seed_candidate(
                run_dir,
                "Feat-01.json",
                {"observations": [{"unknown_field": "x"}]},
                [residual],
                work_item_id=work.work_item_id,
            )
            flow = JudgmentFlow(
                ctx=SimpleNamespace(
                    run_dir=run_dir, job_id="job", run_id="run-1",
                ),
                executor=_FlowExecutor(),
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=_Events(),
            )
            outcome = flow.run(
                work=work,
                output_path=run_dir / "Feat-01.json",
                template={},
                normalize=lambda payload: NormalizationResult(document=payload),
                validate=lambda _document: [TypedError.from_dict(residual)],
                base_contract={"payload_kind": "observation"},
                on_publish=lambda _value: True,
                fingerprint="fp",
                stage_event="work_item_completed",
                allow_degraded_publish=True,
                degraded_publish_codes=frozenset({
                    "UNIT_ROW_INVALID", "UNIT_CLAIM_OUTCOME_CONFLICT",
                }),
            )

        self.assertEqual(outcome.status, C.STATUS_FAILED)

    def test_failed_correction_executor_degrades_final_report(self) -> None:
        # The correction executor itself reports failure (e.g. no legal evidence
        # patch exists for a MISSING criterion).  The single correction turn is
        # still spent, so for the final report the structurally usable
        # pre-correction candidate is degraded to a published artifact when its
        # residual is non-HARD, instead of leaving the item stuck without a
        # report.  EVIDENCE_REQUIRED_MISSING is MODEL_CORRECTION / MAJOR /
        # non-HARD.
        document = {"criterion_results": [{
            "criterion_id": "DESIGN-FEAT-RUNTIME-COVERAGE",
            "conclusion": "MISSING", "evidence": [], "claim_ids": [], "findings": [],
        }]}
        residual = {
            "code": "EVIDENCE_REQUIRED_MISSING",
            "path": "aggregation.criterion_results[DESIGN-FEAT-RUNTIME-COVERAGE]"
                    ".evidence",
            "entity_type": "criterion",
            "entity_id": "DESIGN-FEAT-RUNTIME-COVERAGE",
            "repairability": "MODEL_CORRECTION",
        }

        def run_once(allow: bool):
            with tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp)
                self._seed_candidate(
                    run_dir, "aggregation.json", document, [residual],
                )
                events = _Events()
                executor = _FailingCorrectExecutor()
                published: list[dict] = []

                def normalize(payload):
                    return NormalizationResult(document=payload)

                def validate(doc):
                    cr = doc["criterion_results"][0]
                    return [] if cr.get("evidence") else [
                        TypedError.from_dict(residual)
                    ]

                flow = JudgmentFlow(
                    ctx=SimpleNamespace(
                        run_dir=run_dir, job_id="job", run_id="run-1",
                    ),
                    executor=executor,
                    jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                    events=events,
                )
                outcome = flow.run(
                    work=_aggregation_work(run_dir),
                    output_path=run_dir / "aggregation.json",
                    template={}, normalize=normalize, validate=validate,
                    base_contract={"payload_kind": "aggregation"},
                    on_publish=lambda d: published.append(d) or True,
                    fingerprint="fp", stage_event="aggregation_completed",
                    allow_degraded_publish=allow,
                )
                return outcome, events, published, executor

        degraded_outcome, degraded_events, degraded_published, degraded_exec = (
            run_once(True)
        )
        # The correction turn was attempted (executor failed) then degraded.
        self.assertIn("correct", degraded_exec.calls)
        self.assertEqual(degraded_outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(degraded_published)
        self.assertIn(
            "correction_executor_failed_degraded", degraded_events.types()
        )

        # Observation work items (allow_degraded_publish=False) still fail.
        terminal_outcome, _events, terminal_published, _exec = run_once(False)
        self.assertEqual(terminal_outcome.status, C.STATUS_FAILED)
        self.assertFalse(terminal_published)


def _observation_work(run_dir: Path, feat_id: str = "feature:Feat-01") -> C.WorkItemInput:
    """WorkItemInput for a feature-observation work item (mirrors _aggregation_work)."""
    (run_dir / "work-items.json").write_text(
        json.dumps({"items": []}), encoding="utf-8",
    )
    return C.WorkItemInput(
        job_id="job",
        func_id="03-03-01",
        run_id="run-1",
        work_item_id=feat_id,
        work_item={
            "observation_type": "feature",
            "observation_profile": "feature",
            "input_resources": [],
        },
        run_dir=str(run_dir),
        input_paths=(),
        executor_result_path=str(run_dir / "Feat-01.result.json"),
        repo_root=str(run_dir),
        skill_version="0.3.0",
        protocol_version="0.2.0",
        prompt_extras={"payload_kind": "observation"},
    )


class CheckCoverageIncompleteModelCorrectionTest(unittest.TestCase):
    """CHECK_COVERAGE_INCOMPLETE now routes MODEL_CORRECTION; tests the A→B cascade."""

    # Re-use the seed helper from the sibling class without inheritance
    def _seed_candidate(
        self, run_dir: Path, output_name: str, document: dict, errors: list[dict],
        work_item_id: str = "feature:Feat-01",
        candidate_kind: str = "published_candidate",
    ) -> None:
        from spec_eval.kernel import staged_state as SS
        items_path = run_dir / "work-items.json"
        if not items_path.is_file():
            items_path.write_text(json.dumps({"items": []}), encoding="utf-8")
        out = run_dir / output_name
        (out.with_name(f".{out.name}.candidate")).write_text(
            json.dumps(document), encoding="utf-8",
        )
        (out.with_name(f".{out.name}.typed-errors.json")).write_text(
            json.dumps({
                "input_fingerprint": "fp",
                "candidate_kind": candidate_kind,
                "errors": errors,
            }),
            encoding="utf-8",
        )
        SS.set_work_item_state(run_dir, work_item_id, SS.GENERATED_INVALID)

    def _check_coverage_error(self, missing: list[str]) -> dict:
        return {
            "code": "CHECK_COVERAGE_INCOMPLETE",
            "path": "observation.observations.check_ids",
            "entity_type": "document",
            "entity_id": "",
            "expected": f"exactly {sorted(missing + ['ac_testability'])}",
            "actual": f"missing={sorted(missing)} extra=[]",
            "repairability": "MODEL_CORRECTION",
        }

    def _make_flow(self, run_dir: Path, executor) -> "JudgmentFlow":
        from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
        return JudgmentFlow(
            ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
            executor=executor,
            jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
            events=_Events(),
        )

    def test_routing_reclassified_to_model_correction(self) -> None:
        """CHECK_COVERAGE_INCOMPLETE repairability must be MODEL_CORRECTION."""
        from spec_eval.kernel.errors import repairability_of, MODEL_CORRECTION, confidence_layer_of, LAYER_MINOR
        self.assertEqual(repairability_of("CHECK_COVERAGE_INCOMPLETE"), MODEL_CORRECTION)
        self.assertEqual(confidence_layer_of("CHECK_COVERAGE_INCOMPLETE"), LAYER_MINOR)

    def test_path_resolution_returns_append_and_per_entry_paths(self) -> None:
        """resolve_typed_error_json_paths returns /observations/- and per-entry check_ids."""
        from spec_eval.service.pipeline.correction import (
            resolve_typed_error_json_paths, validate_patch_scope,
        )
        from spec_eval.kernel.errors import TypedError
        document = {
            "observations": [
                {"observation_id": "OBS-1", "check_ids": ["ac_testability"]},
                {"observation_id": "OBS-2", "check_ids": ["boundary_state"]},
            ],
        }
        error = TypedError(
            code="CHECK_COVERAGE_INCOMPLETE",
            path="observation.observations.check_ids",
            entity_type="document", entity_id="",
            expected="exactly [...]", actual="missing=['feat_ownership'] extra=[]",
            repairability="MODEL_CORRECTION",
        )
        paths = resolve_typed_error_json_paths(document, error)
        self.assertIn("/observations/-", paths)
        self.assertIn("/observations/0/check_ids", paths)
        self.assertIn("/observations/1/check_ids", paths)

        # validate_patch_scope accepts append and per-entry check_ids writes
        violations = validate_patch_scope(
            [
                {"op": "add", "path": "/observations/-", "value": {}},
                {"op": "add", "path": "/observations/0/check_ids/-", "value": "feat_ownership"},
            ],
            allowed_paths=paths,
            immutable_paths=["/completed_checks", "/required_checks"],
        )
        self.assertEqual(violations, [], msg=f"unexpected violations: {violations}")

        # completed_checks is immutable
        immutable_violations = validate_patch_scope(
            [{"op": "replace", "path": "/completed_checks", "value": []}],
            allowed_paths=paths,
            immutable_paths=["/completed_checks", "/required_checks"],
        )
        self.assertTrue(immutable_violations)

    def test_a_model_turn_runs_and_fills_missing_checks(self) -> None:
        """A: model patches missing check_ids into existing obs → publish succeeds."""
        from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
        from spec_eval.kernel.errors import TypedError
        required = ["ac_testability", "boundary_state", "feat_ownership"]
        document = {
            "required_checks": required,
            "observations": [
                {"observation_id": "OBS-1", "check_ids": ["ac_testability", "boundary_state"]},
            ],
        }
        residual = self._check_coverage_error(["feat_ownership"])

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            self._seed_candidate(run_dir, "Feat-01.json", document, [residual])
            published: list[dict] = []

            def normalize(payload):
                return NormalizationResult(document=payload)

            def validate(doc):
                obs = doc.get("observations", [])
                covered = {c for e in obs for c in e.get("check_ids", [])}
                if set(required) <= covered:
                    return []
                return [TypedError.from_dict(residual)]

            # Script a patch that appends "feat_ownership" to entry 0's check_ids
            executor = _FlowExecutor(patches=[
                {"op": "add", "path": "/observations/0/check_ids/-", "value": "feat_ownership"},
            ])
            flow = self._make_flow(run_dir, executor)
            outcome = flow.run(
                work=_observation_work(run_dir),
                output_path=run_dir / "Feat-01.json",
                template={"required_checks": required},
                normalize=normalize, validate=validate,
                base_contract={"payload_kind": "observation"},
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="feature_observation_completed",
            )

        self.assertIn("correct", executor.calls,
                      "model correction turn must have been called")
        self.assertEqual(outcome.status, C.STATUS_COMPLETED)
        self.assertTrue(published, "document must have been published")
        published_checks = {
            c for e in published[0].get("observations", [])
            for c in e.get("check_ids", [])
        }
        self.assertGreaterEqual(published_checks, set(required))

    def test_b_residual_after_correction_turn_degrades_not_terminal(self) -> None:
        """B: model turn runs but coverage gap remains → publish as warning, not terminal."""
        from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
        from spec_eval.kernel.errors import TypedError
        required = ["ac_testability", "boundary_state", "feat_ownership"]
        document = {
            "required_checks": required,
            "observations": [
                {"observation_id": "OBS-1", "check_ids": ["ac_testability"]},
            ],
        }
        residual = self._check_coverage_error(["boundary_state", "feat_ownership"])

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            self._seed_candidate(run_dir, "Feat-01.json", document, [residual])
            published: list[dict] = []
            events = _Events()

            def normalize(payload):
                return NormalizationResult(document=payload)

            def validate(_doc):
                # Patch adds only "boundary_state"; "feat_ownership" still missing
                return [TypedError.from_dict(residual)]

            executor = _FlowExecutor(patches=[
                {"op": "add", "path": "/observations/0/check_ids/-", "value": "boundary_state"},
            ])
            from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
            flow = JudgmentFlow(
                ctx=SimpleNamespace(run_dir=run_dir, job_id="job", run_id="run-1"),
                executor=executor,
                jobs=SimpleNamespace(transition_status=lambda *a, **k: None),
                events=events,
            )
            outcome = flow.run(
                work=_observation_work(run_dir),
                output_path=run_dir / "Feat-01.json",
                template={"required_checks": required},
                normalize=normalize, validate=validate,
                base_contract={"payload_kind": "observation"},
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="feature_observation_completed",
            )

        self.assertIn("correct", executor.calls,
                      "model correction turn must have been called")
        self.assertEqual(outcome.status, C.STATUS_COMPLETED,
                         "residual MODEL_CORRECTION MINOR must NOT be terminal")
        self.assertTrue(published, "document must have been published despite residual")
        self.assertNotIn("CORRECTION_INVALID_TERMINAL", str(outcome),
                         "should not end in terminal state")

    def test_hard_residual_after_correction_remains_terminal(self) -> None:
        """A co-occurring HARD error must keep the work item terminal after correction."""
        from spec_eval.service.pipeline.judgment_flow import JudgmentFlow
        from spec_eval.kernel.errors import TypedError
        required = ["ac_testability", "boundary_state"]
        document = {
            "required_checks": required,
            "observations": [
                {"observation_id": "OBS-1", "check_ids": ["ac_testability"]},
            ],
        }
        coverage_residual = self._check_coverage_error(["boundary_state"])
        hard_residual = {
            "code": "TEMPLATE_MISSING_FIELD",
            "path": "observation.func_id",
            "entity_type": "document",
            "entity_id": "",
            "expected": "func_id present",
            "actual": "missing",
            "repairability": "FATAL_INPUT",
        }

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            self._seed_candidate(
                run_dir, "Feat-01.json", document,
                [coverage_residual, hard_residual],
            )
            published: list[dict] = []

            def normalize(payload):
                return NormalizationResult(document=payload)

            def validate(_doc):
                return [
                    TypedError.from_dict(coverage_residual),
                    TypedError.from_dict(hard_residual),
                ]

            executor = _FlowExecutor(patches=[])
            flow = self._make_flow(run_dir, executor)
            outcome = flow.run(
                work=_observation_work(run_dir),
                output_path=run_dir / "Feat-01.json",
                template={"required_checks": required},
                normalize=normalize, validate=validate,
                base_contract={"payload_kind": "observation"},
                on_publish=lambda d: published.append(d) or True,
                fingerprint="fp", stage_event="feature_observation_completed",
            )

        self.assertEqual(outcome.status, C.STATUS_FAILED,
                         "FATAL_INPUT co-error must keep work item terminal")
        self.assertFalse(published)


if __name__ == "__main__":
    unittest.main()
