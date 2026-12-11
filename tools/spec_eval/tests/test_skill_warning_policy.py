"""Two-stack contract tests for the skill warning policy (issue #98).

The kernel publishes post-correction residuals with
``record_post_correction_warnings``; the skill preflight
(``validate_staged_run.py``) must downgrade the matching checkpoint errors
via ``aggregation_warning_policy.split_observation_warnings``.  These tests
pin that contract for the claim/unit empty-citation rule.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_SCRIPTS = (
    Path(__file__).resolve().parents[3]
    / "skills" / "ohos-design-arkui-spec-evaluator" / "scripts"
)
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

from aggregation_warning_policy import (  # noqa: E402
    OBSERVATION_WARNING_MARKERS,
    split_observation_warnings,
)

CLAIM_ERROR = (
    "observation[feature:Feat-01].claim_reviews[27].evidence_ids: "
    "evidence is required for this outcome"
)
UNIT_ERROR = (
    "observation[feature:Feat-01].claim_reviews[27].unit_reviews[0]"
    ".evidence_ids: evidence is required"
)
NV_ERROR = (
    "observation[feature:Feat-01].claim_reviews[28].evidence_ids: "
    "inspection evidence is required for NOT_VERIFIABLE"
)
DEFECT_KEYS_ERROR = (
    "observation[feature:Feat-02].claim_reviews[48].defect_keys: "
    "required for conflict or missing claims"
)


class EvidenceRequiredWarningPolicyTest(unittest.TestCase):
    def test_evidence_required_marker_is_registered(self) -> None:
        self.assertIn("EVIDENCE_REQUIRED_MISSING", OBSERVATION_WARNING_MARKERS)
        # issue #101: the kernel's adverse-claim ownership residual must map
        # to the matching preflight checkpoint error.
        self.assertIn("DEFECT_KEYS_REQUIRED", OBSERVATION_WARNING_MARKERS)

    def test_claim_and_unit_errors_downgrade_via_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "post-correction-warnings.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "warnings": [{
                        "work_item_id": "feature:Feat-01",
                        "error": {"code": "EVIDENCE_REQUIRED_MISSING"},
                    }],
                }),
                encoding="utf-8",
            )
            blocking, warnings = split_observation_warnings(
                run_dir, [CLAIM_ERROR, UNIT_ERROR, NV_ERROR]
            )
        self.assertEqual(blocking, [NV_ERROR])
        self.assertEqual(warnings, [CLAIM_ERROR, UNIT_ERROR])

    def test_unregistered_work_item_stays_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "post-correction-warnings.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "warnings": [{
                        "work_item_id": "feature:Feat-02",
                        "error": {"code": "EVIDENCE_REQUIRED_MISSING"},
                    }],
                }),
                encoding="utf-8",
            )
            blocking, warnings = split_observation_warnings(
                run_dir, [CLAIM_ERROR]
            )
        self.assertEqual(blocking, [CLAIM_ERROR])
        self.assertEqual(warnings, [])

    def test_adverse_claim_defect_gap_downgrades_via_sidecar(self) -> None:
        # issue #101 (job 4635516e): the exact preflight error that rejected
        # the job must become a downgrade when the kernel sidecar carries the
        # DEFECT_KEYS_REQUIRED residual for the same work item.
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "post-correction-warnings.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "warnings": [{
                        "work_item_id": "feature:Feat-02",
                        "error": {"code": "DEFECT_KEYS_REQUIRED"},
                    }],
                }),
                encoding="utf-8",
            )
            blocking, warnings = split_observation_warnings(
                run_dir, [DEFECT_KEYS_ERROR, NV_ERROR]
            )
        self.assertEqual(blocking, [NV_ERROR])
        self.assertEqual(warnings, [DEFECT_KEYS_ERROR])

    def test_correction_appended_observation_errors_downgrade(self) -> None:
        # issue #103 (jobs 81792106/deb7a6a5): the exact preflight errors —
        # missing observation evidence and an unregistered check id — must
        # downgrade when the kernel sidecar carries the matching residuals.
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "post-correction-warnings.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "warnings": [
                        {"work_item_id": "function-global",
                         "error": {"code": "EVIDENCE_CARDINALITY_VIOLATED"}},
                        {"work_item_id": "function-global",
                         "error": {"code": "CHECK_COVERAGE_INCOMPLETE"}},
                    ],
                }),
                encoding="utf-8",
            )
            evidence_error = (
                "observation[function-global].observations[20].evidence: "
                "evidence is required for this local outcome"
            )
            check_error = (
                "observation[function-global].observations.check_ids: "
                "missing=[] extra=['verification_and_regression_plan']"
            )
            blocking, warnings = split_observation_warnings(
                run_dir, [evidence_error, check_error]
            )
        self.assertEqual(blocking, [])
        self.assertEqual(len(warnings), 2)

    def test_invented_outcome_enum_downgrades_via_sidecar(self) -> None:
        # issue #111 (job c3f7b3db): the exact preflight errors — an
        # invented local_outcome / breadth value — must downgrade when the
        # kernel sidecar carries the OBSERVATION_OUTCOME_INVALID residual.
        from aggregation_warning_policy import OBSERVATION_WARNING_MARKERS
        self.assertIn(
            "OBSERVATION_OUTCOME_INVALID", OBSERVATION_WARNING_MARKERS
        )
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "post-correction-warnings.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "warnings": [{
                        "work_item_id": "feature:Feat-02",
                        "error": {"code": "OBSERVATION_OUTCOME_INVALID"},
                    }],
                }),
                encoding="utf-8",
            )
            outcome_error = (
                "observation[feature:Feat-02].observations[17].local_outcome: "
                "unsupported value"
            )
            breadth_error = (
                "observation[feature:Feat-02].observations[17].breadth: "
                "unsupported value"
            )
            blocking, warnings = split_observation_warnings(
                run_dir, [outcome_error, breadth_error]
            )
        self.assertEqual(blocking, [])
        self.assertEqual(len(warnings), 2)

    def test_conclusion_aggregation_errors_downgrade(self) -> None:
        # issue #106 (job af50dc4e): the exact assemble error — a conclusion
        # contradicting mapped adverse units — must downgrade in both the
        # aggregation and final-candidate gates so a post-Correction residual
        # yields a degraded report instead of discarding the run.
        from aggregation_warning_policy import (
            split_aggregation_warnings,
            split_final_candidate_warnings,
        )
        error = (
            "aggregation.criterion_results[FUNCTION-FEAT-COVERAGE]: mapped "
            "adverse units ['claim:feature:Feat-01:Feat-01/AC-1.1=MISSING'] "
            "may not aggregate to SUPPORTED"
        )
        nv_error = (
            "aggregation.criterion_results[SPEC-AC-TESTABILITY]: mapped "
            "NOT_VERIFIABLE units ['u1'] require NOT_VERIFIABLE when no "
            "adverse unit is mapped, got SUPPORTED"
        )
        blocking, warnings = split_aggregation_warnings([error, nv_error])
        self.assertEqual(blocking, [])
        self.assertEqual(len(warnings), 2)
        final_blocking, final_warnings = split_final_candidate_warnings([error])
        self.assertEqual(final_blocking, [])
        self.assertEqual(final_warnings, [error])


if __name__ == "__main__":
    unittest.main()
