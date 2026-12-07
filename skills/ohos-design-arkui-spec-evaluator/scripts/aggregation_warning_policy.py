"""Shared non-blocking aggregation warning policy for assemble/final stages."""

from __future__ import annotations

import json
from pathlib import Path


# These are bounded semantic-quality warnings rather than structural damage.
# The report remains consumable because Criterion findings, evidence, and the
# final schema are intact. Keep all other aggregation validation errors
# blocking.
OWNERSHIP_WARNING_MARKERS = (
    "one defect may produce at most one Critical Finding",
    "a Critical Finding must belong to the primary Criterion",
    # A correction may retain a non-empty primary Criterion that does not
    # occur among the Finding rows.  The report still has complete Findings;
    # preserve the ownership inconsistency as a bounded warning.
    "must own one mapped Finding",
    "expected one of observation owners",
    # A Finding whose defect_key has no entry in defect_ownership (or the entry
    # maps to zero/multiple owners).  The Findings and their Criterion results
    # are still intact; the ownership gap is bounded.
    "must have exactly one owner",
)
OWNERSHIP_WARNING_CODE = "OWNERSHIP_CRITICALITY"
OWNERSHIP_WARNING_DEDUCTION = 20
MAPPING_WARNING_MARKER = ".claim_ids: not mapped to Criterion:"
MAPPING_WARNING_CODE = "MAPPING_CLAIM_UNMAPPED"
MAPPING_WARNING_DEDUCTION = 5
FINDING_EVIDENCE_WARNING_MARKER = (
    "service-warning:FINDING_EVIDENCE_UNKNOWN:"
)
FINDING_EVIDENCE_WARNING_CODE = "FINDING_EVIDENCE_UNKNOWN"
FINDING_EVIDENCE_WARNING_DEDUCTION = 20
CONTRADICTION_BASIS_WARNING_MARKERS = (
    "basis defects must cover every CONTRADICTED Criterion",
    # A model correction can assign the same root defect to two basis rows.
    # This is representational duplication, not loss of Criterion evidence.
    "primary_defect_key: duplicate contradiction basis",
    # An unresolved root-defect mapping does not invalidate the Criterion
    # results or their Findings; retain it as a bounded quality warning after
    # the single Correction turn.
    "primary_defect_key: unknown defect",
    "primary_defect_key: defect does not affect any CONTRADICTED Criterion",
)
CONTRADICTION_BASIS_WARNING_CODE = "CONTRADICTION_BASIS_INVALID"
CONTRADICTION_BASIS_WARNING_DEDUCTION = 5
# A Criterion whose evidence is present but of the wrong type for its required
# evidence types is a bounded data-quality gap, not structural damage. The model
# cannot fabricate a compliant evidence type without violating the evidence
# allowlist, and the kernel classifies EVIDENCE_TYPE_MISSING as a non-blocking
# (MAJOR) confidence deduction. Downgrade the final-gate error so the report can
# still be published with reduced confidence instead of terminating.
EVIDENCE_TYPE_WARNING_MARKER = "evidence must include one of"
EVIDENCE_TYPE_WARNING_CODE = "EVIDENCE_TYPE_MISSING"
EVIDENCE_TYPE_WARNING_DEDUCTION = 20
# A claim published with empty ``criterion_ids`` means no observation mapped a
# Criterion onto it.  The Criterion results and Findings are still intact — this
# is a bounded coverage gap, semantically identical to the aggregation-side
# ``MAPPING_CLAIM_UNMAPPED`` (an unmapped Claim), so it warrants the same MINOR
# deduction rather than terminating the whole job at the aggregation preflight.
# Unlike the unit-review markers below, this error is emitted by the skill
# validator itself and is never pre-registered in post-correction-warnings.json,
# so it is downgraded unconditionally (see split_claim_coverage_warnings).
CLAIM_COVERAGE_WARNING_MARKER = "criterion_ids: at least one Criterion is required"
CLAIM_COVERAGE_WARNING_CODE = "OBSERVATION_CLAIM_COVERAGE"
CLAIM_COVERAGE_WARNING_DEDUCTION = 5
# A NOT_VERIFIABLE row that references no review_record evidence means the
# model could not locate an existing inspection record to cite.  The correction
# model is also unable to fabricate one.  The observation conclusion is still
# semantically valid; downgrade unconditionally (MINOR -5) rather than blocking
# the whole job.  The claim_review and unit_review paths emit "must reference"
# (staged_run_support claim/unit checks) and the observation path emits
# "requires" (staged_run_support observation evidence check); both spellings
# describe the same bounded gap, so one marker per spelling covers all three.
NV_INSPECTION_WARNING_MARKERS = (
    "NOT_VERIFIABLE must reference review_record inspection evidence",
    "NOT_VERIFIABLE requires review_record inspection evidence",
)
NV_INSPECTION_WARNING_CODE = "NV_INSPECTION_EVIDENCE_MISSING"
NV_INSPECTION_WARNING_DEDUCTION = 5
# A correction patch can add a raw evidence row (e.g. review_record) directly
# into observation.evidence without assigning a canonical evidence_id or path,
# bypassing the EV-* resolution path.  The row is structurally incomplete, but
# the rest of the observation and its claim mappings are intact.  Downgrade
# unconditionally (MINOR -5) so the preflight does not terminate the whole job.
EVIDENCE_FIELD_WARNING_MARKERS = (
    ".evidence_id: expected a non-empty string",
    ".path: expected a non-empty string",
)
EVIDENCE_FIELD_WARNING_CODE = "OBSERVATION_EVIDENCE_FIELD_INVALID"
EVIDENCE_FIELD_WARNING_DEDUCTION = 5
# A criterion concluded PARTIALLY_SUPPORTED / CONTRADICTED / MISSING without
# its evidence-backed finding (issue #89 follow-up, job 8f707229): the
# conclusion itself is honest and the finding bookkeeping is the gap.  The
# single Correction turn already ran; re-blocking the report at the final
# gate would only discard it.  Publish with a MAJOR confidence deduction.
FINDING_CARDINALITY_WARNING_MARKERS = (
    "requires an evidence-backed finding",  # protocol_validator final gate
    "at least one finding for",             # kernel aggregation gate
)
FINDING_CARDINALITY_WARNING_CODE = "FINDING_CARDINALITY_VIOLATED"
FINDING_CARDINALITY_WARNING_DEDUCTION = 20
# Issue #106 (job af50dc4e): a Criterion conclusion that contradicts its
# mapped unit outcomes (e.g. SUPPORTED despite mapped adverse rows) is a
# bounded evaluation-quality gap.  After the one Correction turn — whose
# contract now discloses the aggregation policy and the criterion's outcome
# counts — a residual means the model judged the aggregate differently;
# the report stays consumable with a MAJOR deduction, so downgrade the
# matching final-gate error instead of discarding the whole run.
CONCLUSION_AGGREGATION_WARNING_MARKERS = (
    "may not aggregate to",
    "require NOT_VERIFIABLE when no adverse",
    "may not aggregate to NOT_APPLICABLE",
)
CONCLUSION_AGGREGATION_WARNING_CODE = "MAPPING_CONCLUSION_FORBIDDEN"
CONCLUSION_AGGREGATION_WARNING_DEDUCTION = 20
POST_CORRECTION_WARNING_FILE = "post-correction-warnings.json"
OBSERVATION_WARNING_MARKERS = {
    "UNIT_ROW_INVALID": (
        ".unit_reviews: expected at least one atomic unit review",
        ".reviewed_units: enumerate the checked scope units",
        ".unit_reviews: unit IDs must exactly match reviewed_units in order",
    ),
    "UNIT_CLAIM_OUTCOME_CONFLICT": (
        ".unit_reviews: at least one unit must carry claim outcome",
        ".unit_reviews: a supported claim requires all units supported",
        ".unit_reviews: an inapplicable claim requires all units inapplicable",
    ),
    # Issue #92 (job 3cfadb52): a Function modeling defect whose
    # modeling_basis is missing or structurally invalid — the conclusion and
    # its prose analysis are preserved; the malformed structured basis is a
    # MAJOR confidence deduction, not a report blocker.
    "MODELING_BASIS_MISSING": (
        ".modeling_basis: required for Function modeling defects",
        ".modeling_basis: modeling_basis object required",
    ),
    "MODELING_BASIS_INVALID": (
        ".modeling_basis.issue_type:",
        ".modeling_basis.capability:",
        ".modeling_basis.why_dependency_or_detail_is_insufficient:",
        ".modeling_basis.feat_roles:",
    ),
    # Issue #98 (job 17a7dab3): a completed Claim or atomic unit whose outcome
    # is not NOT_VERIFIABLE carries an empty evidence_ids list after the
    # bounded Correction turn (the correction may only clear an unknown
    # reference, never fabricate one).  The conclusion and its prose reason
    # are preserved; the kernel registers the residual as a MAJOR deduction,
    # so downgrade the matching checkpoint errors via the sidecar instead of
    # rejecting the job at the aggregation preflight.
    "EVIDENCE_REQUIRED_MISSING": (
        ".evidence_ids: evidence is required for this outcome",
        ".evidence_ids: evidence is required",
    ),
    # Issue #101 (job 4635516e): a CONFLICT/MISSING claim whose defect_keys
    # the bounded turn could not map to an observation-defined key.  The
    # kernel registers the residual as a MAJOR deduction, so downgrade the
    # matching checkpoint error via the sidecar instead of rejecting the job
    # at the aggregation preflight.
    "DEFECT_KEYS_REQUIRED": (
        ".defect_keys: required for conflict or missing claims",
    ),
    # Issue #111 (job c3f7b3db): a correction-appended observation whose
    # local_outcome / breadth stayed an invented enum value after the
    # bounded turn (the model judged the aggregate differently than any
    # legal enum).  The kernel registers the residual as a MAJOR deduction,
    # so downgrade the matching checkpoint errors via the sidecar instead
    # of rejecting the job at the aggregation preflight.
    "OBSERVATION_OUTCOME_INVALID": (
        ".local_outcome: unsupported value",
        ".breadth: unsupported value",
    ),
    # Issue #103 (jobs 81792106/deb7a6a5): correction-appended observations
    # whose evidence the service could not materialize, and check ids outside
    # the work item's registered checks.  The kernel registers both residuals
    # (EVIDENCE_CARDINALITY_VIOLATED / CHECK_COVERAGE_INCOMPLETE) after the
    # bounded turn, so downgrade the matching checkpoint errors via the
    # sidecar instead of rejecting the job at the aggregation preflight.
    "EVIDENCE_CARDINALITY_VIOLATED": (
        ".evidence: evidence is required for this local outcome",
    ),
    "CHECK_COVERAGE_INCOMPLETE": (
        ".check_ids: unknown checks",
        "observations.check_ids: missing=",
    ),
}


def split_observation_warnings(
    run_dir: Path,
    errors: list[str],
) -> tuple[list[str], list[str]]:
    """Downgrade only observation errors recorded after bounded Correction."""
    try:
        document = json.loads(
            (run_dir / POST_CORRECTION_WARNING_FILE).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return list(errors), []
    records = document.get("warnings") if isinstance(document, dict) else None
    if not isinstance(records, list):
        return list(errors), []
    eligible: set[tuple[str, str]] = set()
    for record in records:
        if not isinstance(record, dict):
            continue
        work_item_id = record.get("work_item_id")
        typed = record.get("error")
        code = typed.get("code") if isinstance(typed, dict) else None
        if (
            isinstance(work_item_id, str)
            and work_item_id
            and code in OBSERVATION_WARNING_MARKERS
        ):
            eligible.add((work_item_id, code))
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        downgraded = any(
            error.startswith(f"observation[{work_item_id}]")
            and any(marker in error for marker in OBSERVATION_WARNING_MARKERS[code])
            for work_item_id, code in eligible
        )
        (warnings if downgraded else blocking).append(error)
    return blocking, warnings


def split_evidence_field_warnings(
    errors: list[str],
) -> tuple[list[str], list[str]]:
    """Downgrade evidence-row missing-field errors unconditionally.

    A correction patch can add a raw evidence row (e.g. review_record) directly
    into observation.evidence without a canonical evidence_id or path.  The rest
    of the observation and its claim mappings remain intact, so downgrade
    unconditionally (MINOR -5) rather than terminating the whole job.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        (
            warnings if any(m in error for m in EVIDENCE_FIELD_WARNING_MARKERS)
            else blocking
        ).append(error)
    return blocking, warnings


def split_nv_inspection_warnings(
    errors: list[str],
) -> tuple[list[str], list[str]]:
    """Downgrade NOT_VERIFIABLE missing-inspection-evidence errors unconditionally.

    A NOT_VERIFIABLE claim, unit, or observation that references no
    review_record evidence means no inspection record was ever declared — a
    bounded quality gap the model cannot fix after the fact.  Downgrade
    unconditionally (MINOR -5) so the job can still produce a report.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        (
            warnings
            if any(marker in error for marker in NV_INSPECTION_WARNING_MARKERS)
            else blocking
        ).append(error)
    return blocking, warnings


def split_claim_coverage_warnings(
    errors: list[str],
) -> tuple[list[str], list[str]]:
    """Downgrade observation claim-coverage errors unconditionally.

    An empty-``criterion_ids`` claim review is a bounded coverage gap, not
    structural damage: every Criterion result and Finding is intact.  Because
    the skill validator raises this error directly (it is never recorded in
    ``post-correction-warnings.json``), it cannot be gated by the eligibility
    check in :func:`split_observation_warnings`; it is downgraded whenever the
    marker appears.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        (warnings if CLAIM_COVERAGE_WARNING_MARKER in error else blocking).append(
            error
        )
    return blocking, warnings


def split_aggregation_warnings(errors: list[str]) -> tuple[list[str], list[str]]:
    """Return ``(blocking_errors, downgraded_warnings)`` for report policy."""
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        if (
            any(marker in error for marker in OWNERSHIP_WARNING_MARKERS)
            or MAPPING_WARNING_MARKER in error
            or FINDING_EVIDENCE_WARNING_MARKER in error
            or any(
                marker in error
                for marker in CONTRADICTION_BASIS_WARNING_MARKERS
            )
            or EVIDENCE_TYPE_WARNING_MARKER in error
            or any(
                marker in error
                for marker in FINDING_CARDINALITY_WARNING_MARKERS
            )
            or any(
                marker in error
                for marker in CONCLUSION_AGGREGATION_WARNING_MARKERS
            )
        ):
            warnings.append(error)
        else:
            blocking.append(error)
    return blocking, warnings


def split_final_candidate_warnings(
    errors: list[str],
) -> tuple[list[str], list[str]]:
    """Return ``(blocking_errors, downgraded_warnings)`` for the final gate.

    The final-candidate protocol validator re-checks required evidence types
    and finding cardinality.  Both are bounded data-quality gaps the kernel
    treats as non-blocking confidence deductions: a Criterion carrying
    evidence of the wrong type cannot be fixed by fabricating a compliant
    type, and a Criterion concluded PARTIALLY_SUPPORTED / CONTRADICTED /
    MISSING without its evidence-backed finding already ran its single
    Correction turn.  Downgrade both so a report that passed the aggregation
    gate is not re-blocked here for gaps that only warrant reduced
    confidence.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    for error in errors:
        if (
            EVIDENCE_TYPE_WARNING_MARKER in error
            or any(
                marker in error
                for marker in FINDING_CARDINALITY_WARNING_MARKERS
            )
            or any(
                marker in error
                for marker in CONCLUSION_AGGREGATION_WARNING_MARKERS
            )
        ):
            warnings.append(error)
        else:
            blocking.append(error)
    return blocking, warnings


def record_aggregation_warnings(run_dir: Path, warnings: list[str]) -> None:
    """Idempotently apply confidence deductions for downgraded warnings."""
    ownership_warnings = [
        warning for warning in warnings
        if any(marker in warning for marker in OWNERSHIP_WARNING_MARKERS)
    ]
    mapping_warnings = [
        warning for warning in warnings
        if MAPPING_WARNING_MARKER in warning
    ]
    record_ownership_warning(run_dir, ownership_warnings)
    record_mapping_warning(run_dir, mapping_warnings)
    record_finding_evidence_warning(run_dir, [
        warning for warning in warnings
        if FINDING_EVIDENCE_WARNING_MARKER in warning
    ])
    record_contradiction_basis_warning(run_dir, [
        warning for warning in warnings
        if any(
            marker in warning
            for marker in CONTRADICTION_BASIS_WARNING_MARKERS
        )
    ])
    record_evidence_type_warning(run_dir, [
        warning for warning in warnings
        if EVIDENCE_TYPE_WARNING_MARKER in warning
    ])
    record_finding_cardinality_warning(run_dir, [
        warning for warning in warnings
        if any(
            marker in warning
            for marker in FINDING_CARDINALITY_WARNING_MARKERS
        )
    ])
    record_conclusion_aggregation_warning(run_dir, [
        warning for warning in warnings
        if any(
            marker in warning
            for marker in CONCLUSION_AGGREGATION_WARNING_MARKERS
        )
    ])


def record_conclusion_aggregation_warning(
    run_dir: Path, warnings: list[str]
) -> None:
    """Deduct confidence for conclusions contradicting mapped unit outcomes."""
    _record_confidence_warning(
        run_dir, warnings,
        code=CONCLUSION_AGGREGATION_WARNING_CODE,
        layer="MAJOR",
        deduction=CONCLUSION_AGGREGATION_WARNING_DEDUCTION,
        message=(
            "aggregation retains a criterion conclusion that contradicts "
            "its mapped unit outcomes"
        ),
        warning_path="aggregation.criterion_results[].conclusion",
    )


def record_finding_cardinality_warning(
    run_dir: Path, warnings: list[str]
) -> None:
    """Deduct confidence for criteria concluded without required findings."""
    _record_confidence_warning(
        run_dir, warnings,
        code=FINDING_CARDINALITY_WARNING_CODE,
        layer="MAJOR",
        deduction=FINDING_CARDINALITY_WARNING_DEDUCTION,
        message=(
            "aggregation retains a criterion concluded "
            "PARTIALLY_SUPPORTED/CONTRADICTED/MISSING whose evidence-backed "
            "finding is missing"
        ),
        warning_path="aggregation.criterion_results[].findings",
    )


def record_ownership_warning(run_dir: Path, warnings: list[str]) -> None:
    """Apply one bounded confidence deduction for ownership-quality warnings."""
    _record_confidence_warning(
        run_dir, warnings,
        code=OWNERSHIP_WARNING_CODE,
        layer="MAJOR",
        deduction=OWNERSHIP_WARNING_DEDUCTION,
        message=(
            "defect ownership contains non-structural cross-Criterion "
            "inconsistencies"
        ),
        warning_path="aggregation.defect_ownership",
    )


def record_mapping_warning(run_dir: Path, warnings: list[str]) -> None:
    """Apply one bounded deduction for post-Correction unmapped Claims."""
    _record_confidence_warning(
        run_dir, warnings,
        code=MAPPING_WARNING_CODE,
        layer="MINOR",
        deduction=MAPPING_WARNING_DEDUCTION,
        message="aggregation retains Claim IDs outside the Criterion mapping",
        warning_path="aggregation.criterion_results[].claim_ids",
    )


def record_claim_coverage_warning(run_dir: Path, warnings: list[str]) -> None:
    """Deduct confidence for claims left without a mapped Criterion."""
    _record_confidence_warning(
        run_dir, warnings,
        code=CLAIM_COVERAGE_WARNING_CODE,
        layer="MINOR",
        deduction=CLAIM_COVERAGE_WARNING_DEDUCTION,
        message=(
            "observation retains a Claim not covered by any Criterion "
            "(empty criterion_ids)"
        ),
        warning_path="observation.claim_reviews[].criterion_ids",
    )


def record_nv_inspection_warning(run_dir: Path, warnings: list[str]) -> None:
    """Deduct confidence when a NOT_VERIFIABLE row lacks review_record evidence."""
    observation_variant = any(
        "requires review_record inspection evidence" in warning
        for warning in warnings
    )
    _record_confidence_warning(
        run_dir, warnings,
        code=NV_INSPECTION_WARNING_CODE,
        layer="MINOR",
        deduction=NV_INSPECTION_WARNING_DEDUCTION,
        message=(
            "NOT_VERIFIABLE claim/observation references no review_record "
            "inspection evidence; no inspection record was declared"
        ),
        warning_path=(
            "observation.observations[].evidence"
            if observation_variant
            else "observation.claim_reviews[].evidence_ids"
        ),
    )


def record_evidence_field_warning(run_dir: Path, warnings: list[str]) -> None:
    """Deduct confidence for evidence rows missing required fields."""
    _record_confidence_warning(
        run_dir, warnings,
        code=EVIDENCE_FIELD_WARNING_CODE,
        layer="MINOR",
        deduction=EVIDENCE_FIELD_WARNING_DEDUCTION,
        message=(
            "observation evidence row is missing evidence_id or path "
            "(injected by correction without canonical resolution)"
        ),
        warning_path="observation.observations[].evidence[]",
    )


def record_finding_evidence_warning(
    run_dir: Path, warnings: list[str]
) -> None:
    """Deduct confidence after removing unknown Finding evidence refs."""
    _record_confidence_warning(
        run_dir, warnings,
        code=FINDING_EVIDENCE_WARNING_CODE,
        layer="MAJOR",
        deduction=FINDING_EVIDENCE_WARNING_DEDUCTION,
        message=(
            "service removed Finding evidence references absent from the "
            "frozen Criterion catalog"
        ),
        warning_path="aggregation.criterion_results[].findings[].evidence_ids",
    )


def record_evidence_type_warning(run_dir: Path, warnings: list[str]) -> None:
    """Deduct confidence when a Criterion lacks its required evidence types."""
    _record_confidence_warning(
        run_dir, warnings,
        code=EVIDENCE_TYPE_WARNING_CODE,
        layer="MAJOR",
        deduction=EVIDENCE_TYPE_WARNING_DEDUCTION,
        message=(
            "aggregation retains a Criterion whose evidence does not include a "
            "required evidence type"
        ),
        warning_path="aggregation.criterion_results[].evidence",
    )


def record_contradiction_basis_warning(
    run_dir: Path, warnings: list[str]
) -> None:
    """Deduct confidence when root-defect basis coverage is incomplete."""
    _record_confidence_warning(
        run_dir, warnings,
        code=CONTRADICTION_BASIS_WARNING_CODE,
        layer="MINOR",
        deduction=CONTRADICTION_BASIS_WARNING_DEDUCTION,
        message=(
            "contradiction root-defect basis does not cover every contradicted "
            "Criterion"
        ),
        warning_path="aggregation.contradiction_bases",
    )


def _record_confidence_warning(
    run_dir: Path,
    warnings: list[str],
    *,
    code: str,
    layer: str,
    deduction: int,
    message: str,
    warning_path: str,
) -> None:
    """Idempotently add one confidence warning entry."""
    if not warnings:
        return
    confidence_path = run_dir / "confidence-result.json"
    try:
        confidence = (
            json.loads(confidence_path.read_text(encoding="utf-8"))
            if confidence_path.is_file() else {}
        )
    except (OSError, ValueError):
        confidence = {}
    if not isinstance(confidence, dict):
        confidence = {}
    target_key = "major_violations" if layer == "MAJOR" else "minor_violations"
    target = confidence.get(target_key)
    if not isinstance(target, list):
        target = []
    if any(
        isinstance(item, dict) and item.get("code") == code
        for item in target
    ):
        return
    target.append({
        "layer": layer,
        "code": code,
        "criterion_id": "",
        "deduction": deduction,
        "message": f"{message}; {len(warnings)} check(s) downgraded to warnings",
        "path": warning_path,
    })
    confidence[target_key] = target
    confidence["hard_errors"] = (
        confidence.get("hard_errors")
        if isinstance(confidence.get("hard_errors"), list) else []
    )
    major = confidence.get("major_violations")
    if not isinstance(major, list):
        major = []
    confidence["major_violations"] = major
    minor = confidence.get("minor_violations")
    if not isinstance(minor, list):
        minor = []
    confidence["minor_violations"] = minor
    confidence["deduction_total"] = sum(
        int(item.get("deduction", 0))
        for item in [*confidence["hard_errors"], *major, *minor]
        if isinstance(item, dict)
    )
    confidence["confidence_score"] = max(0, 100 - confidence["deduction_total"])
    score = confidence["confidence_score"]
    confidence["confidence_level"] = (
        "HIGH" if score >= 80 else "MEDIUM" if score >= 50 else "LOW"
    )
    confidence["total_checks_failed"] = sum(
        [len(confidence["hard_errors"]), len(major), len(minor)]
    )
    try:
        confidence_path.write_text(
            json.dumps(confidence, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        # Confidence is advisory; inability to persist it must not prevent the
        # already-valid semantic report from being assembled or finalized.
        pass
