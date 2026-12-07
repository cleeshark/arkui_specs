"""Typed validator for evaluator protocol 0.2.0 (design L3).

Validates the *published* documents produced by :mod:`.normalize` plus the
frozen aggregation context. Structure, ID patterns, hashes and ordering are
owned by the normalizer and are not re-checked here; this layer enforces the
semantic rules the structured-output schema cannot express, and reports every
failure as a :class:`~spec_eval.kernel.errors.TypedError` with a registered
code and closed repairability.

The degenerate-output quality gate (issue #22 successor) is folded in as
``QUALITY_*`` codes instead of a separate retry mode.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, Iterable

from . import contracts as K
from .errors import (
    MODEL_CORRECTION,
    SERVICE_NORMALIZATION,
    TypedError,
    repairability_of,
)
from .normalize import (
    DEFECT_KEY,
    FINDING_EVIDENCE_WARNING_PREFIX,
    NV_MISSING_EVIDENCE_WARNING_PREFIX,
    OWNERSHIP_CRITICALITY_WARNING_PREFIX,
    OUTCOME_POLICY_BASIS_CRITERIA,
    is_service_ownership_defect_key,
)
from .aggregation_context import criteria_by_id, mapped_claim_ids as context_mapped_claim_ids

# Quality gate thresholds (carried over from the 0.1.18 degenerate detector).
_MIN_CLAIMS = 10
_HIGH_NV_RATIO = 0.60
_EVIDENCE_COLLAPSE_RATIO = 0.80
_MIN_INSPECTION_COVERAGE = 0.20
_REPETITIVE_TEXT_RATIO = 0.50


def _err(code: str, path: str, **kwargs: Any) -> TypedError:
    kwargs.setdefault("repairability", repairability_of(code))
    return TypedError(code=code, path=path, **kwargs)


def _rows(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item]


def _validate_unique_strings(
    value: Any,
    path: str,
    errors: list[TypedError],
    *,
    entity_type: str,
    entity_id: str,
) -> None:
    seen: set[str] = set()
    duplicates: list[str] = []
    for item in _strings(value):
        if item in seen and item not in duplicates:
            duplicates.append(item)
        seen.add(item)
    if duplicates:
        errors.append(_err(
            "OBSERVATION_FIELD_INVALID",
            path,
            entity_type=entity_type,
            entity_id=entity_id,
            expected="unique string values",
            actual=f"duplicate values={duplicates}",
        ))


def _is_low_information(text: Any) -> bool:
    if not isinstance(text, str):
        return True
    normalized = re.sub(r"[\W_]+", "", text, flags=re.UNICODE).casefold()
    return normalized in K.LOW_INFORMATION_REVIEW_TEXT


def _validate_modeling_basis(
    basis: dict[str, Any], obs_label: str, errors: list[TypedError],
) -> None:
    """Validate all sub-fields of modeling_basis for Function modeling defects."""
    issue_type = basis.get("issue_type")
    if issue_type not in K.MODELING_ISSUE_TYPES:
        errors.append(_err(
            "MODELING_BASIS_INVALID", f"{obs_label}.modeling_basis.issue_type",
            entity_type="observation",
            expected=f"one of {sorted(K.MODELING_ISSUE_TYPES)}",
            actual=str(issue_type),
        ))
    for field in ("capability", "why_dependency_or_detail_is_insufficient"):
        value = basis.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(_err(
                "MODELING_BASIS_INVALID", f"{obs_label}.modeling_basis.{field}",
                entity_type="observation",
                expected="non-empty string",
            ))
    roles = basis.get("feat_roles")
    if not isinstance(roles, list) or not roles:
        errors.append(_err(
            "MODELING_BASIS_INVALID", f"{obs_label}.modeling_basis.feat_roles",
            entity_type="observation",
            expected="non-empty list of {feat_id, role, acceptance_claim_ids}",
        ))
        return
    owner_count = 0
    for role_index, role in enumerate(roles):
        role_label = f"{obs_label}.modeling_basis.feat_roles[{role_index}]"
        if not isinstance(role, dict):
            errors.append(_err(
                "MODELING_BASIS_INVALID", role_label,
                entity_type="observation", expected="object",
            ))
            continue
        if not isinstance(role.get("feat_id"), str) or not role.get("feat_id"):
            errors.append(_err(
                "MODELING_BASIS_INVALID", f"{role_label}.feat_id",
                entity_type="observation", expected="non-empty string",
            ))
        if role.get("role") not in K.MODELING_FEAT_ROLES:
            errors.append(_err(
                "MODELING_BASIS_INVALID", f"{role_label}.role",
                entity_type="observation",
                expected=f"one of {sorted(K.MODELING_FEAT_ROLES)}",
                actual=str(role.get("role")),
            ))
        if role.get("role") == "owner":
            owner_count += 1
    if issue_type in {"ownership_overlap", "ambiguous_boundary"} and owner_count < 2:
        errors.append(_err(
            "MODELING_BASIS_INVALID",
            f"{obs_label}.modeling_basis.feat_roles",
            entity_type="observation",
            expected="at least two owner roles for overlap/ambiguous_boundary",
            actual=f"{owner_count} owner(s)",
        ))


def validate_observation_document(
    document: dict[str, Any],
    *,
    valid_criterion_ids: Iterable[str],
    required_checks: Iterable[str] | None = None,
) -> list[TypedError]:
    """Validate one published observation document against protocol 0.2.0.

    ``required_checks`` comes from the work item; when omitted the document's
    own field is used (CLI checks on published documents).
    """
    errors: list[TypedError] = []
    label = "observation"
    expected_claims = _strings(document.get("expected_claim_ids"))
    required_checks = (
        list(required_checks)
        if required_checks is not None
        else _strings(document.get("required_checks"))
    )
    known_criteria = set(valid_criterion_ids)

    claim_rows = _rows(document.get("claim_reviews"))
    claim_ids = [
        row.get("claim_id") for row in claim_rows
        if isinstance(row.get("claim_id"), str)
    ]
    if claim_ids != expected_claims:
        missing = sorted(set(expected_claims) - set(claim_ids))
        extra = sorted(set(claim_ids) - set(expected_claims))
        errors.append(_err(
            "CLAIM_SET_MISMATCH", f"{label}.claim_reviews",
            entity_type="document",
            expected=f"exactly {expected_claims}",
            actual=f"missing={missing} extra={extra} pending_rows="
            f"{sum(1 for row in claim_rows if row.get('status') != 'complete')}",
        ))
        return errors

    observations = _rows(document.get("observations"))
    defined_evidence_ids = {
        evidence.get("evidence_id")
        for entry in observations
        for evidence in _rows(entry.get("evidence"))
        if isinstance(evidence.get("evidence_id"), str)
    }
    inspection_evidence_ids = {
        evidence.get("evidence_id")
        for entry in observations
        for evidence in _rows(entry.get("evidence"))
        if evidence.get("type") == K.REVIEW_RECORD
        and isinstance(evidence.get("evidence_id"), str)
    }
    defined_defects: dict[str, str] = {}
    observed_claims: set[str] = set()

    for obs_index, entry in enumerate(observations):
        obs_label = f"{label}.observations[{obs_index}]"
        observation_id = str(entry.get("observation_id"))
        for field in ("criterion_ids", "check_ids", "claim_ids"):
            _validate_unique_strings(
                entry.get(field),
                f"{obs_label}.{field}",
                errors,
                entity_type="observation",
                entity_id=observation_id,
            )
        outcome = entry.get("local_outcome")
        # Mirror of the skill checkpoint rule (issue #111): an invented enum
        # value (e.g. "PARTIAL") used to sail through the kernel gate and was
        # rejected by the preflight after the whole run.  The claim rows
        # already carry the symmetric CLAIM_OUTCOME_INVALID check.
        if outcome not in K.LOCAL_OUTCOMES:
            errors.append(_err(
                "OBSERVATION_OUTCOME_INVALID", f"{obs_label}.local_outcome",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                actual=str(outcome),
            ))
        breadth = entry.get("breadth")
        if breadth is not None and breadth not in K.BREADTHS:
            errors.append(_err(
                "OBSERVATION_OUTCOME_INVALID", f"{obs_label}.breadth",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                actual=str(breadth),
            ))
        observation_claim_ids = _strings(entry.get("claim_ids"))
        if expected_claims and not observation_claim_ids:
            errors.append(_err(
                "OBSERVATION_CLAIM_IDS_EMPTY", f"{obs_label}.claim_ids",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                expected="at least one expected claim ID",
            ))
        evidence_count = len(_rows(entry.get("evidence")))
        minimum = K.OBSERVATION_EVIDENCE_MIN_ITEMS.get(outcome)
        if minimum is not None and evidence_count < minimum:
            errors.append(_err(
                "EVIDENCE_CARDINALITY_VIOLATED", f"{obs_label}.evidence",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                expected=f">= {minimum} evidence items for {outcome}",
                actual=f"{evidence_count}",
            ))
        if outcome == K.NOT_VERIFIABLE and not (
            {e.get("evidence_id") for e in _rows(entry.get("evidence"))}
            & inspection_evidence_ids
        ):
            errors.append(_err(
                "NV_INSPECTION_EVIDENCE_MISSING", f"{obs_label}.evidence",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                expected="review_record inspection evidence",
            ))
        observation_criterion_ids = _strings(entry.get("criterion_ids"))
        unknown_criteria = sorted(
            set(observation_criterion_ids) - known_criteria
        )
        if unknown_criteria:
            errors.append(_err(
                "CRITERION_UNKNOWN", f"{obs_label}.criterion_ids",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                actual=str(unknown_criteria),
            ))
        for claim_id in observation_claim_ids:
            if claim_id not in expected_claims:
                errors.append(_err(
                    "OBSERVATION_CLAIM_UNEXPECTED", f"{obs_label}.claim_ids",
                    entity_type="claim", entity_id=claim_id,
                ))
            else:
                observed_claims.add(claim_id)
        defect_key = entry.get("defect_key")
        primary = entry.get("primary_criterion_id")
        if outcome in {"CONFLICT", "MISSING"}:
            defect_key_ok = (
                isinstance(defect_key, str) and bool(DEFECT_KEY.fullmatch(defect_key))
            )
            if not defect_key_ok:
                errors.append(_err(
                    "DEFECT_KEYS_INVALID", f"{obs_label}.defect_key",
                    entity_type="observation", entity_id=str(entry.get("observation_id")),
                    expected="snake_case defect key for adverse outcome",
                ))
            # Independent of the defect key result (issue #97): the previous
            # elif masked a missing primary until a repair round filled the
            # defect key, and the single bounded Correction turn can no longer
            # fix a violation it was never shown.
            if not isinstance(primary, str) or not primary:
                errors.append(_err(
                    "DEFECT_KEYS_INVALID", f"{obs_label}.primary_criterion_id",
                    entity_type="defect",
                    entity_id=defect_key if defect_key_ok else "",
                    expected="primary criterion for adverse outcome",
                ))
            elif defect_key_ok:
                if primary not in observation_criterion_ids:
                    errors.append(_err(
                        "DEFECT_KEYS_INVALID",
                        f"{obs_label}.primary_criterion_id",
                        entity_type="defect", entity_id=defect_key,
                        expected=(
                            "primary criterion must be included in the "
                            "observation criterion_ids"
                        ),
                        actual=primary,
                        repairability=SERVICE_NORMALIZATION,
                    ))
                conflict = defined_defects.get(defect_key)
                if conflict is not None and conflict != primary:
                    # Same defect observed from different criterion dimensions;
                    # aggregation selects the final primary (issue #53).
                    pass
                else:
                    defined_defects[defect_key] = primary
        elif defect_key is not None or primary is not None:
            errors.append(_err(
                "DEFECT_KEYS_INVALID", f"{obs_label}.defect_key",
                entity_type="observation", entity_id=str(entry.get("observation_id")),
                expected="defect_key and primary_criterion_id must be null for non-adverse outcome",
                actual=f"defect_key={defect_key}, primary={primary}",
                repairability=SERVICE_NORMALIZATION,
            ))
        # Function modeling basis validation (issue #59)
        criterion_ids = set(_strings(entry.get("criterion_ids")))
        if (
            outcome in {"CONFLICT", "MISSING"}
            and criterion_ids & K.FUNCTION_MODELING_CRITERIA
        ):
            basis = entry.get("modeling_basis")
            if not isinstance(basis, dict):
                errors.append(_err(
                    "MODELING_BASIS_MISSING", f"{obs_label}.modeling_basis",
                    entity_type="observation",
                    entity_id=str(entry.get("observation_id")),
                    expected=(
                        "modeling_basis object required for Function modeling "
                        "criteria (FUNCTION-FEAT-*) with CONFLICT/MISSING outcome"
                    ),
                ))
            else:
                _validate_modeling_basis(basis, obs_label, errors)

    if expected_claims and observed_claims != set(expected_claims):
        errors.append(_err(
            "OBSERVATION_CLAIM_COVERAGE_INCOMPLETE", f"{label}.observations",
            entity_type="document",
            expected=f"exactly {expected_claims}",
            actual=f"missing={sorted(set(expected_claims) - observed_claims)} "
            f"extra={sorted(observed_claims - set(expected_claims))}",
        ))

    mapped_checks: set[str] = set()
    for entry in observations:
        mapped_checks.update(_strings(entry.get("check_ids")))
    if mapped_checks != set(required_checks):
        errors.append(_err(
            "CHECK_COVERAGE_INCOMPLETE", f"{label}.observations.check_ids",
            entity_type="document",
            expected=f"exactly {sorted(required_checks)}",
            actual=f"missing={sorted(set(required_checks) - mapped_checks)} "
            f"extra={sorted(mapped_checks - set(required_checks))}",
        ))

    for index, row in enumerate(claim_rows):
        claim_id = str(row.get("claim_id"))
        row_label = f"{label}.claim_reviews[{index}]"
        for field in ("criterion_ids", "evidence_ids", "defect_keys"):
            _validate_unique_strings(
                row.get(field),
                f"{row_label}.{field}",
                errors,
                entity_type="claim",
                entity_id=claim_id,
            )
        outcome = row.get("local_outcome")
        if outcome not in K.LOCAL_OUTCOMES:
            errors.append(_err(
                "CLAIM_OUTCOME_INVALID", f"{row_label}.local_outcome",
                entity_type="claim", entity_id=claim_id, actual=str(outcome),
            ))
        unknown = sorted(set(_strings(row.get("evidence_ids"))) - defined_evidence_ids)
        if unknown:
            errors.append(_err(
                "EVIDENCE_KEY_UNKNOWN", f"{row_label}.evidence_ids",
                entity_type="claim", entity_id=claim_id, actual=str(unknown),
            ))
        # Mirror the skill checkpoint rule (issue #98): a completed claim whose
        # outcome is not NOT_VERIFIABLE must cite at least one evidence row,
        # otherwise the correction loop can trade an unknown reference for an
        # empty citation list that only the preflight would reject.
        if outcome != K.NOT_VERIFIABLE and not _strings(row.get("evidence_ids")):
            errors.append(_err(
                "EVIDENCE_REQUIRED_MISSING", f"{row_label}.evidence_ids",
                entity_type="claim", entity_id=claim_id,
                expected="evidence for this outcome",
            ))
        reason = row.get("reason")
        if not isinstance(reason, str) or not reason.strip() or K.PLACEHOLDER_TEXT in reason:
            errors.append(_err(
                "REASON_PLACEHOLDER", f"{row_label}.reason",
                entity_type="claim", entity_id=claim_id,
            ))
        elif _is_low_information(reason):
            errors.append(_err(
                "REASON_LOW_INFORMATION", f"{row_label}.reason",
                entity_type="claim", entity_id=claim_id,
            ))
        gap = row.get("verification_gap")
        if outcome == K.NOT_VERIFIABLE:
            if not isinstance(gap, dict):
                errors.append(_err(
                    "GAP_MISSING_FOR_NV", f"{row_label}.verification_gap",
                    entity_type="claim", entity_id=claim_id,
                    expected="checked_scope, missing_evidence, consequence",
                ))
            else:
                for field, value in gap.items():
                    if field not in K.VERIFICATION_GAP_FIELDS:
                        continue
                    if isinstance(value, list) and not value:
                        errors.append(_err(
                            "GAP_FIELD_INSUFFICIENT",
                            f"{row_label}.verification_gap.{field}",
                            entity_type="claim", entity_id=claim_id,
                            expected="at least one entry",
                        ))
                    elif isinstance(value, str) and not value.strip():
                        errors.append(_err(
                            "GAP_FIELD_INSUFFICIENT",
                            f"{row_label}.verification_gap.{field}",
                            entity_type="claim", entity_id=claim_id,
                        ))
            if not (set(_strings(row.get("evidence_ids"))) & inspection_evidence_ids):
                errors.append(_err(
                    "NV_INSPECTION_EVIDENCE_MISSING", f"{row_label}.evidence_ids",
                    entity_type="claim", entity_id=claim_id,
                    expected="review_record inspection evidence",
                ))
        elif gap is not None:
            errors.append(_err(
                "GAP_UNEXPECTED_FOR_NON_NV", f"{row_label}.verification_gap",
                entity_type="claim", entity_id=claim_id,
                repairability=SERVICE_NORMALIZATION,
            ))
        defect_keys = _strings(row.get("defect_keys"))
        if outcome not in {"CONFLICT", "MISSING"} and defect_keys:
            errors.append(_err(
                "DEFECT_KEYS_INVALID", f"{row_label}.defect_keys",
                entity_type="claim", entity_id=claim_id,
                expected="empty for non-adverse outcome",
            ))
        for defect_key in defect_keys:
            if defect_key not in defined_defects:
                errors.append(_err(
                    "DEFECT_KEY_UNDEFINED", f"{row_label}.defect_keys",
                    entity_type="defect", entity_id=defect_key,
                    expected="defined by a CONFLICT/MISSING observation",
                ))
        if outcome in {"CONFLICT", "MISSING"} and not defect_keys:
            # Mirror of the skill checkpoint rule (issue #101): an adverse
            # claim must keep defect ownership.  Without this half of the
            # invariant the kernel published a claim whose keys a correction
            # turn had cleared, and the preflight rejected the whole job
            # after every observation had completed.
            errors.append(_err(
                "DEFECT_KEYS_REQUIRED", f"{row_label}.defect_keys",
                entity_type="claim", entity_id=claim_id,
                expected="defect keys for conflict or missing claims",
            ))

        units = _rows(row.get("unit_reviews"))
        reviewed_units = _strings(row.get("reviewed_units"))
        unit_ids = [
            unit.get("unit_id") for unit in units
            if isinstance(unit.get("unit_id"), str)
        ]
        if not units:
            errors.append(_err(
                "UNIT_ROW_INVALID", f"{row_label}.unit_reviews",
                entity_type="claim", entity_id=claim_id,
                expected="at least one atomic unit review",
            ))
        if not reviewed_units:
            errors.append(_err(
                "UNIT_ROW_INVALID", f"{row_label}.reviewed_units",
                entity_type="claim", entity_id=claim_id,
                expected="non-empty ordered unit IDs",
            ))
        elif unit_ids != reviewed_units:
            errors.append(_err(
                "UNIT_ROW_INVALID", f"{row_label}.unit_reviews",
                entity_type="claim", entity_id=claim_id,
                expected="unit IDs exactly match reviewed_units in order",
                actual=str(unit_ids),
            ))
        unit_outcomes = [unit.get("local_outcome") for unit in units]
        if outcome in {"CONFLICT", "MISSING", K.NOT_VERIFIABLE}:
            if outcome not in unit_outcomes:
                errors.append(_err(
                    "UNIT_CLAIM_OUTCOME_CONFLICT", f"{row_label}.unit_reviews",
                    entity_type="claim", entity_id=claim_id,
                    expected=f"at least one unit carries {outcome}",
                ))
        elif outcome == "SUPPORTED" and any(o != "SUPPORTED" for o in unit_outcomes):
            errors.append(_err(
                "UNIT_CLAIM_OUTCOME_CONFLICT", f"{row_label}.unit_reviews",
                entity_type="claim", entity_id=claim_id,
                expected="all units supported",
            ))
        elif outcome == "NOT_APPLICABLE" and any(
            o != "NOT_APPLICABLE" for o in unit_outcomes
        ):
            errors.append(_err(
                "UNIT_CLAIM_OUTCOME_CONFLICT", f"{row_label}.unit_reviews",
                entity_type="claim", entity_id=claim_id,
                expected="all units inapplicable",
            ))
        for unit_index, unit in enumerate(units):
            unit_label = f"{row_label}.unit_reviews[{unit_index}]"
            unit_id = str(unit.get("unit_id"))
            _validate_unique_strings(
                unit.get("evidence_ids"),
                f"{unit_label}.evidence_ids",
                errors,
                entity_type="unit",
                entity_id=unit_id,
            )
            unknown = sorted(
                set(_strings(unit.get("evidence_ids"))) - defined_evidence_ids
            )
            if unknown:
                errors.append(_err(
                    "EVIDENCE_KEY_UNKNOWN", f"{unit_label}.evidence_ids",
                    entity_type="unit", entity_id=unit_id, actual=str(unknown),
                ))
            unit_outcome = unit.get("local_outcome")
            # Mirror of the claim-level rule at unit granularity (issue #98).
            if (
                unit_outcome != K.NOT_VERIFIABLE
                and not _strings(unit.get("evidence_ids"))
            ):
                errors.append(_err(
                    "EVIDENCE_REQUIRED_MISSING", f"{unit_label}.evidence_ids",
                    entity_type="unit", entity_id=unit_id,
                    expected="evidence for this outcome",
                ))
            fact = unit.get("fact")
            if not isinstance(fact, str) or not fact.strip() or K.PLACEHOLDER_TEXT in fact:
                errors.append(_err(
                    "REASON_PLACEHOLDER", f"{unit_label}.fact",
                    entity_type="unit", entity_id=unit_id,
                ))
            elif _is_low_information(fact):
                errors.append(_err(
                    "REASON_LOW_INFORMATION", f"{unit_label}.fact",
                    entity_type="unit", entity_id=unit_id,
                ))
            unit_gap = unit.get("verification_gap")
            if unit_outcome == K.NOT_VERIFIABLE:
                if not isinstance(unit_gap, dict):
                    errors.append(_err(
                        "GAP_MISSING_FOR_NV", f"{unit_label}.verification_gap",
                        entity_type="unit", entity_id=unit_id,
                    ))
                if not (
                    set(_strings(unit.get("evidence_ids"))) & inspection_evidence_ids
                ):
                    errors.append(_err(
                        "NV_INSPECTION_EVIDENCE_MISSING",
                        f"{unit_label}.evidence_ids", entity_type="unit",
                        entity_id=unit_id,
                    ))

    errors.extend(_quality_gate(claim_rows, observations))
    return errors


def _quality_gate(
    claim_rows: list[dict[str, Any]], observations: list[dict[str, Any]]
) -> list[TypedError]:
    """Fold the issue #22 degenerate detector into typed QUALITY_* errors."""
    nv_claims = [row for row in claim_rows if row.get("local_outcome") == K.NOT_VERIFIABLE]
    claim_count = len(claim_rows)
    nv_count = len(nv_claims)
    inspection_ids = {
        evidence.get("evidence_id")
        for entry in observations
        for evidence in _rows(entry.get("evidence"))
        if evidence.get("type") == K.REVIEW_RECORD
        and isinstance(evidence.get("evidence_id"), str)
    }
    inspected = sum(
        bool(set(_strings(row.get("evidence_ids"))) & inspection_ids)
        for row in nv_claims
    )
    texts = [
        text for text in (
            *[row.get("reason") for row in nv_claims],
            *[
                unit.get("fact")
                for row in nv_claims
                for unit in _rows(row.get("unit_reviews"))
                if unit.get("local_outcome") == K.NOT_VERIFIABLE
            ],
        ) if isinstance(text, str) and text.strip()
    ]
    normalized = [
        re.sub(r"[\W_]+", "", text, flags=re.UNICODE).casefold()
        for text in texts
    ]
    normalized = [value for value in normalized if value]
    repeated_ratio = (
        max(Counter(normalized).values()) / len(normalized) if normalized else 0.0
    )
    decisive = sum(
        row.get("local_outcome") in {"SUPPORTED", "CONFLICT"} for row in claim_rows
    )
    nv_ratio = nv_count / claim_count if claim_count else 0.0
    coverage = inspected / nv_count if nv_count else 0.0

    quality: list[TypedError] = []
    high_nv = claim_count >= _MIN_CLAIMS and nv_ratio >= _HIGH_NV_RATIO
    evidence_collapse = (
        coverage < _MIN_INSPECTION_COVERAGE if nv_count else False
    )
    corroborating = (
        (repeated_ratio >= _REPETITIVE_TEXT_RATIO)
        or (claim_count > 0 and decisive == 0)
        or (claim_count >= _MIN_CLAIMS and len(observations) <= max(5, claim_count // 10))
    )
    if high_nv and evidence_collapse and corroborating:
        if repeated_ratio >= _REPETITIVE_TEXT_RATIO:
            quality.append(_err(
                "QUALITY_DUPLICATE_TEXT", "$.claim_reviews",
                entity_type="document",
                actual=f"repeated_review_text_ratio={repeated_ratio:.4f}",
            ))
        if claim_count >= _MIN_CLAIMS and len(observations) <= max(5, claim_count // 10):
            quality.append(_err(
                "QUALITY_OBSERVATION_DENSITY", "$.observations",
                entity_type="document",
                actual=f"observation_count={len(observations)} claims={claim_count}",
            ))
        if not quality:
            quality.append(_err(
                "QUALITY_HIGH_NV_RATIO", "$.claim_reviews",
                entity_type="document",
                actual=f"nv_ratio={nv_ratio:.4f} inspection_coverage={coverage:.4f}",
            ))
    return quality


def validate_aggregation_document(
    document: dict[str, Any],
    *,
    criterion_order: list[str],
    aggregation_context: dict[str, Any] | None = None,
    history_context: dict[str, Any] | None = None,
) -> list[TypedError]:
    """Validate one published aggregation document against protocol 0.2.1."""
    errors: list[TypedError] = []
    label = "aggregation"
    results = _rows(document.get("criterion_results"))
    actual_order = [
        row.get("criterion_id") for row in results
        if isinstance(row.get("criterion_id"), str)
    ]
    if actual_order != criterion_order:
        errors.append(_err(
            "CRITERION_SET_MISMATCH", f"{label}.criterion_results",
            entity_type="document", expected=str(criterion_order),
            actual=str(actual_order),
        ))
    if document.get("cross_feat_contracts_reviewed") is not True:
        errors.append(_err(
            "CROSS_FEAT_NOT_REVIEWED", f"{label}.cross_feat_contracts_reviewed",
            entity_type="document", expected="true",
        ))
    notes = document.get("notes")
    evidence_recovery_notes = [
        note for note in (notes if isinstance(notes, list) else [])
        if isinstance(note, str)
        and note.startswith(FINDING_EVIDENCE_WARNING_PREFIX)
    ]
    recovered_finding_ids: set[str] = set()
    for note in evidence_recovery_notes:
        try:
            recovery = json.loads(note[len(FINDING_EVIDENCE_WARNING_PREFIX):])
        except (TypeError, ValueError):
            continue
        for recovered in _rows(recovery.get("findings")):
            finding_id = recovered.get("finding_id")
            if isinstance(finding_id, str) and finding_id:
                recovered_finding_ids.add(finding_id)
    if evidence_recovery_notes:
        errors.append(_err(
            "FINDING_EVIDENCE_UNKNOWN", f"{label}.notes",
            entity_type="document",
            expected=(
                "unknown Finding evidence references removed by service; "
                "publish with reduced confidence"
            ),
            actual=evidence_recovery_notes[0],
        ))
    missing_evidence_recovery_notes = [
        note for note in (notes if isinstance(notes, list) else [])
        if isinstance(note, str)
        and note.startswith(NV_MISSING_EVIDENCE_WARNING_PREFIX)
    ]
    if missing_evidence_recovery_notes:
        errors.append(_err(
            "NV_MISSING_EVIDENCE_RECOVERED", f"{label}.notes",
            entity_type="document",
            expected=(
                "policy-derived missing_evidence restored by service; "
                "publish with reduced confidence"
            ),
            actual=missing_evidence_recovery_notes[0],
        ))
    ownership_recovery_notes = [
        note for note in (notes if isinstance(notes, list) else [])
        if isinstance(note, str)
        and note.startswith(OWNERSHIP_CRITICALITY_WARNING_PREFIX)
    ]

    findings_by_id: dict[str, dict[str, Any]] = {}
    contradicted_criteria: list[str] = []
    results_by_id = {row.get("criterion_id"): row for row in results}
    for index, result in enumerate(results):
        row_label = f"{label}.criterion_results[{index}]"
        criterion_id = str(result.get("criterion_id"))
        conclusion = result.get("conclusion")
        findings = _rows(result.get("findings"))
        if (
            conclusion == K.NOT_VERIFIABLE
            and not str(result.get("missing_evidence") or "").strip()
        ):
            errors.append(_err(
                "GAP_MISSING_FOR_NV", f"{row_label}.missing_evidence",
                entity_type="criterion", entity_id=criterion_id,
                expected="non-empty missing_evidence for NOT_VERIFIABLE",
            ))
        if conclusion in K.FINDING_REQUIRED_CONCLUSIONS and not findings:
            errors.append(_err(
                "FINDING_CARDINALITY_VIOLATED", f"{row_label}.findings",
                entity_type="criterion", entity_id=criterion_id,
                expected=f"at least one finding for {conclusion}",
            ))
        if conclusion in K.FINDING_FORBIDDEN_CONCLUSIONS and findings:
            errors.append(_err(
                "FINDING_CARDINALITY_VIOLATED", f"{row_label}.findings",
                entity_type="criterion", entity_id=criterion_id,
                expected=f"no findings for {conclusion}",
            ))
        if conclusion == "CONTRADICTED":
            contradicted_criteria.append(criterion_id)
        if K.PLACEHOLDER_TEXT in str(result.get("reason", "")):
            errors.append(_err(
                "REASON_PLACEHOLDER", f"{row_label}.reason",
                entity_type="criterion", entity_id=criterion_id,
            ))
        criterion_evidence = {
            evidence.get("evidence_id")
            for evidence in _rows(result.get("evidence"))
            if isinstance(evidence.get("evidence_id"), str)
        }
        for finding_index, finding in enumerate(findings):
            finding_label = f"{row_label}.findings[{finding_index}]"
            missing = sorted(
                set(_strings(finding.get("evidence_ids"))) - criterion_evidence
            )
            if missing:
                errors.append(_err(
                    "FINDING_EVIDENCE_UNKNOWN", f"{finding_label}.evidence_ids",
                    entity_type="finding",
                    entity_id=str(finding.get("finding_id") or finding.get("key")),
                    expected=f"subset of Criterion evidence IDs {sorted(criterion_evidence)}",
                    actual=str(missing),
                ))
            if (
                conclusion in K.FINDING_REQUIRED_CONCLUSIONS
                and not _strings(finding.get("evidence_ids"))
                and finding.get("finding_id") not in recovered_finding_ids
            ):
                errors.append(_err(
                    "FINDING_EVIDENCE_UNKNOWN", f"{finding_label}.evidence_ids",
                    entity_type="finding",
                    entity_id=str(finding.get("finding_id") or finding.get("key")),
                    expected="at least one evidence ID",
                ))
            finding_id = finding.get("finding_id")
            if not isinstance(finding_id, str) or not finding_id:
                errors.append(_err(
                    "FINDING_ID_MISSING", f"{finding_label}.finding_id",
                    entity_type="finding",
                    entity_id=str(finding.get("key") or ""),
                    expected="non-empty canonical SEM Finding ID",
                    actual=str(finding_id),
                ))
            else:
                if finding_id in findings_by_id:
                    errors.append(_err(
                        "FINDING_MULTI_OWNED", f"{finding_label}.finding_id",
                        entity_type="finding", entity_id=finding_id,
                        expected="unique finding identity", actual="duplicate",
                    ))
                else:
                    findings_by_id[finding_id] = finding

        # Criterion evidence rows must be consumable by the final semantic
        # schema (issue #99): the assembler is the only later enforcement
        # point, so a malformed row published here dies there after the whole
        # aggregation spend.  The deterministic corrector strips flagged rows;
        # review_record rows are hash-exempt by design (directory-anchored
        # inspections).
        evidence_rows = result.get("evidence")
        for evidence_index, evidence_row in enumerate(
            evidence_rows if isinstance(evidence_rows, list) else []
        ):
            row_label = (
                f"{label}.criterion_results[{criterion_id}]"
                f".evidence[{evidence_index}]"
            )
            if not isinstance(evidence_row, dict):
                errors.append(_err(
                    "EVIDENCE_ROW_INVALID", row_label,
                    entity_type="evidence", entity_id="",
                    expected="an evidence object",
                ))
                continue
            evidence_id = evidence_row.get("evidence_id")
            content_hash = evidence_row.get("content_hash")
            hash_exempt = evidence_row.get("type") in K.HASH_EXEMPT_EVIDENCE_TYPES
            row_ok = (
                isinstance(evidence_id, str) and bool(evidence_id)
                and (
                    hash_exempt
                    or (
                        isinstance(content_hash, str)
                        and bool(re.fullmatch(
                            K.EVIDENCE_CONTENT_HASH_PATTERN, content_hash,
                        ))
                    )
                )
            )
            if not row_ok:
                errors.append(_err(
                    "EVIDENCE_ROW_INVALID", row_label,
                    entity_type="evidence", entity_id=str(evidence_id or ""),
                    expected=(
                        "non-empty evidence_id and a sha256 content_hash for "
                        "non hash-exempt evidence types"
                    ),
                    actual=str(content_hash) if evidence_id else "",
                ))
            extra_keys = sorted(set(evidence_row) - K.EVIDENCE_FIELDS)
            if extra_keys:
                # additionalProperties mirror (issue #112): the final schema
                # rejects rows carrying non-schema fields; the deterministic
                # corrector repairs them from the catalog or trims.
                errors.append(_err(
                    "EVIDENCE_ROW_INVALID", row_label,
                    entity_type="evidence", entity_id=str(evidence_id or ""),
                    expected=f"only the published evidence fields "
                             f"{sorted(K.EVIDENCE_FIELDS)}",
                    actual=f"unexpected fields {extra_keys}",
                ))

    if aggregation_context is not None:
        mappings_by_id = criteria_by_id(aggregation_context)
        for result in results:
            criterion_id = str(result.get("criterion_id"))
            conclusion = result.get("conclusion")
            mapping = mappings_by_id.get(criterion_id)
            if not isinstance(mapping, dict):
                continue
            constraints = mapping.get("constraints", {})
            mapped_claim_ids = set(context_mapped_claim_ids(aggregation_context, mapping))
            unmapped = sorted(
                claim_id for claim_id in _strings(result.get("claim_ids"))
                if claim_id not in mapped_claim_ids
            )
            if unmapped:
                errors.append(_err(
                    "MAPPING_CLAIM_UNMAPPED",
                    f"{label}.criterion_results[{criterion_id}].claim_ids",
                    entity_type="criterion", entity_id=criterion_id,
                    actual=str(unmapped),
                ))
            required = constraints.get("required_conclusion_when_no_adverse")
            forbidden = constraints.get("forbidden_conclusions", [])
            if required and conclusion != required:
                errors.append(_err(
                    "MAPPING_NV_REQUIRED",
                    f"{label}.criterion_results[{criterion_id}]",
                    entity_type="criterion", entity_id=criterion_id,
                    expected=required, actual=str(conclusion),
                ))
            elif conclusion in forbidden:
                errors.append(_err(
                    "MAPPING_CONCLUSION_FORBIDDEN",
                    f"{label}.criterion_results[{criterion_id}]",
                    entity_type="criterion", entity_id=criterion_id,
                    expected=f"conclusion not in forbidden_conclusions {forbidden}",
                    actual=str(conclusion),
                ))
            # Check allow_not_applicable constraint (issue #50)
            if conclusion == "NOT_APPLICABLE" and not mapping.get("allow_not_applicable"):
                errors.append(_err(
                    "NOT_APPLICABLE_FORBIDDEN",
                    f"{label}.criterion_results[{criterion_id}].conclusion",
                    entity_type="criterion", entity_id=criterion_id,
                    expected="allow_not_applicable is false; use SUPPORTED, PARTIALLY_SUPPORTED, CONTRADICTED, MISSING, or NOT_VERIFIABLE",
                    actual="NOT_APPLICABLE",
                ))
            # Check severity floor constraint (issue #50)
            outcomes = mapping.get("outcomes", {})
            if isinstance(outcomes, dict) and conclusion in outcomes:
                outcome_constraint = outcomes.get(conclusion, {})
                expected_severity = outcome_constraint.get("severity_floor")
                if expected_severity:
                    severity_rank = {"Info": 0, "Minor": 1, "Major": 2, "Critical": 3}
                    findings = _rows(result.get("findings"))
                    for finding in findings:
                        finding_severity = finding.get("severity")
                        if severity_rank.get(finding_severity, -1) < severity_rank.get(expected_severity, 0):
                            errors.append(_err(
                                "SEVERITY_BELOW_FLOOR",
                                f"{label}.criterion_results[{criterion_id}].findings[].severity",
                                entity_type="finding",
                                entity_id=str(finding.get("finding_id") or finding.get("key")),
                                expected=f"severity >= {expected_severity} for conclusion {conclusion}",
                                actual=str(finding_severity),
                            ))
            # Check required_evidence_types constraint (issue #52)
            required_evidence_types = mapping.get("required_evidence_types", [])
            if (
                required_evidence_types
                and conclusion in {"SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "MISSING"}
            ):
                criterion_evidence = _rows(result.get("evidence"))
                if not criterion_evidence:
                    errors.append(_err(
                        "EVIDENCE_REQUIRED_MISSING",
                        f"{label}.criterion_results[{criterion_id}].evidence",
                        entity_type="criterion", entity_id=criterion_id,
                        expected=f"at least one evidence item for {conclusion}",
                        actual="empty",
                    ))
                else:
                    actual_types = {ev.get("type") for ev in criterion_evidence if isinstance(ev.get("type"), str)}
                    if set(required_evidence_types).isdisjoint(actual_types):
                        errors.append(_err(
                            "EVIDENCE_TYPE_MISSING",
                            f"{label}.criterion_results[{criterion_id}].evidence",
                            entity_type="criterion", entity_id=criterion_id,
                            expected=f"at least one evidence of type {required_evidence_types}",
                            actual=str(sorted(actual_types)),
                        ))

    policy_bases = _rows(document.get("outcome_policy_bases"))
    policy_order = [
        row.get("criterion_id") for row in policy_bases
        if isinstance(row.get("criterion_id"), str)
    ]
    if policy_order != list(OUTCOME_POLICY_BASIS_CRITERIA):
        errors.append(_err(
            "POLICY_BASIS_INVALID", f"{label}.outcome_policy_bases",
            entity_type="document", expected=str(list(OUTCOME_POLICY_BASIS_CRITERIA)),
            actual=str(policy_order),
        ))
    for index, basis in enumerate(policy_bases):
        row_label = f"{label}.outcome_policy_bases[{index}]"
        criterion_id = str(basis.get("criterion_id"))
        content_status = basis.get("content_status")
        evidence_status = basis.get("evidence_status")
        conflict_scope = basis.get("conflict_scope")
        if (
            content_status not in K.POLICY_CONTENT_STATUSES
            or evidence_status not in K.POLICY_EVIDENCE_STATUSES
            or conflict_scope not in K.POLICY_CONFLICT_SCOPES
        ):
            errors.append(_err(
                "POLICY_BASIS_INVALID", row_label,
                entity_type="policy_basis", entity_id=criterion_id,
            ))
            continue
        reason = basis.get("reason")
        if not isinstance(reason, str) or not reason.strip() or K.PLACEHOLDER_TEXT in reason:
            errors.append(_err(
                "REASON_PLACEHOLDER", f"{row_label}.reason",
                entity_type="policy_basis", entity_id=criterion_id,
            ))
        expected_conclusion = K.expected_policy_conclusion(
            content_status, evidence_status, conflict_scope,
        )
        # The context-level required conclusion takes precedence over the
        # generic policy derivation, while malformed policy tuples still
        # report POLICY_BASIS_INVALID as before.
        mapping = mappings_by_id.get(criterion_id, {}) if aggregation_context else {}
        required_conclusion = (
            mapping.get("constraints", {}).get(
                "required_conclusion_when_no_adverse"
            )
            if isinstance(mapping, dict) else None
        )
        if required_conclusion and expected_conclusion is not None:
            expected_conclusion = required_conclusion
        if expected_conclusion is None:
            actual_conclusion = results_by_id.get(criterion_id, {}).get("conclusion")
            errors.append(_err(
                "POLICY_BASIS_INVALID", row_label,
                entity_type="policy_basis", entity_id=criterion_id,
                expected=(
                    f"policy_basis status fields are inconsistent (mixed NOT_APPLICABLE); "
                    f"either set ALL THREE to NOT_APPLICABLE, or set NONE to NOT_APPLICABLE. "
                    f"Do NOT change the criterion conclusion"
                    f" (currently {actual_conclusion})" if actual_conclusion else ""
                ),
                actual=f"content_status={content_status}, evidence_status={evidence_status}, conflict_scope={conflict_scope}",
            ))
            continue
        if criterion_id not in results_by_id:
            continue
        actual_conclusion = results_by_id[criterion_id].get("conclusion")
        if actual_conclusion != expected_conclusion:
            errors.append(_err(
                "POLICY_BASIS_INVALID", row_label,
                entity_type="policy_basis", entity_id=criterion_id,
                expected=(
                    f"conclusion={expected_conclusion} derived from "
                    f"content_status={content_status}, "
                    f"evidence_status={evidence_status}, "
                    f"conflict_scope={conflict_scope}; "
                    "correct the policy basis to change the conclusion"
                ),
                actual=str(actual_conclusion),
            ))

    ownership = _rows(document.get("defect_ownership"))
    finding_owners: dict[str, list[str]] = {}
    owned_defect_keys: set[str] = set()
    for index, record in enumerate(ownership):
        row_label = f"{label}.defect_ownership[{index}]"
        defect_key = str(record.get("defect_key", ""))
        if not DEFECT_KEY.fullmatch(defect_key):
            errors.append(_err(
                "DEFECT_KEYS_INVALID", f"{row_label}.defect_key",
                entity_type="defect", entity_id=defect_key,
            ))
            continue
        # Check defect_key against aggregation-context whitelist (issue #51)
        if aggregation_context is not None:
            valid_defect_keys = set(aggregation_context.get("valid_defect_keys", []))
            if (
                valid_defect_keys
                and defect_key not in valid_defect_keys
                and not is_service_ownership_defect_key(defect_key)
            ):
                errors.append(_err(
                    "DEFECT_KEY_UNDEFINED", f"{row_label}.defect_key",
                    entity_type="defect", entity_id=defect_key,
                    expected=f"one of valid_defect_keys: {sorted(valid_defect_keys)}",
                    actual=defect_key,
                ))
        primary = record.get("primary_criterion_id")
        if not isinstance(primary, str) or not primary:
            # A missing primary is service-derivable from the criterion that
            # owns the row's findings (issue #100, mirroring the #97
            # observation backfill); a set-but-unknown id stays
            # model-correctable.
            errors.append(_err(
                "DEFECT_PRIMARY_MISSING", f"{row_label}.primary_criterion_id",
                entity_type="defect", entity_id=defect_key,
                expected="primary criterion for the owned findings",
            ))
        elif primary not in actual_order:
            errors.append(_err(
                "CRITERION_UNKNOWN", f"{row_label}.primary_criterion_id",
                entity_type="defect", entity_id=defect_key, actual=str(primary),
            ))
        finding_ids = _strings(record.get("finding_ids"))
        if not finding_ids:
            errors.append(_err(
                "FINDING_OWNER_UNKNOWN", f"{row_label}.finding_ids",
                entity_type="defect", entity_id=defect_key,
                expected="at least one finding",
            ))
        else:
            owned_defect_keys.add(defect_key)
        for finding_id in finding_ids:
            finding_owners.setdefault(finding_id, []).append(defect_key)
            finding = findings_by_id.get(finding_id)
            if finding is None:
                errors.append(_err(
                    "FINDING_OWNER_UNKNOWN", f"{row_label}.finding_ids",
                    entity_type="finding", entity_id=finding_id,
                ))
            elif finding.get("criterion_id") == primary and finding.get("severity") == "CRITICAL":
                pass  # critical finding owned by its primary criterion is legal
    for finding_id, owners in finding_owners.items():
        if len(owners) > 1:
            errors.append(_err(
                "FINDING_MULTI_OWNED", f"{label}.defect_ownership",
                entity_type="finding", entity_id=finding_id,
                expected="exactly one owner", actual=str(owners),
            ))
    for finding_id, finding in findings_by_id.items():
        if finding.get("severity") == "CRITICAL" and finding_id not in finding_owners:
            errors.append(_err(
                "FINDING_OWNER_UNKNOWN", f"{label}.defect_ownership",
                entity_type="finding", entity_id=finding_id,
                expected="CRITICAL findings must be owned",
            ))
    fallback_owners = sorted({
        str(record.get("defect_key")) for record in ownership
        if is_service_ownership_defect_key(record.get("defect_key"))
    })
    if fallback_owners or ownership_recovery_notes:
        recovery_details = []
        if ownership_recovery_notes:
            recovery_details.append(ownership_recovery_notes[0])
        if fallback_owners:
            recovery_details.append(str(fallback_owners))
        errors.append(_err(
            "OWNERSHIP_CRITICALITY", f"{label}.defect_ownership",
            entity_type="document",
            expected=(
                "duplicate or unresolved Finding ownership was repaired by "
                "the service; publish with reduced confidence"
            ),
            actual="; ".join(recovery_details),
        ))

    contradictions = _rows(document.get("contradiction_bases"))
    contradiction_criteria: list[str] = []
    for index, basis in enumerate(contradictions):
        row_label = f"{label}.contradiction_bases[{index}]"
        for field in ("statement", "left_assertion", "right_assertion"):
            if not str(basis.get(field, "")).strip():
                errors.append(_err(
                    "CONTRADICTION_BASIS_INVALID", f"{row_label}.{field}",
                    entity_type="contradiction_basis", entity_id=str(index),
                ))
        if not _strings(basis.get("affected_feat_ids")):
            errors.append(_err(
                "CONTRADICTION_BASIS_INVALID", f"{row_label}.affected_feat_ids",
                entity_type="contradiction_basis", entity_id=str(index),
            ))
        defect_key = basis.get("primary_defect_key")
        if not isinstance(defect_key, str) or defect_key not in owned_defect_keys:
            errors.append(_err(
                "CONTRADICTION_BASIS_INVALID", f"{row_label}.primary_defect_key",
                entity_type="contradiction_basis", entity_id=str(index),
                actual=str(defect_key),
            ))
    # ``contradiction_bases`` describe root defects.  They intentionally do
    # not carry a Criterion ID: one Function-shared defect can invalidate
    # several Criteria.  Derive coverage from the Findings referenced by the
    # owning defect record so the typed validator follows the aggregation
    # schema and the staged assembler.
    covered_contradicted: set[str] = set()
    seen_basis_defects: set[str] = set()
    for index, basis in enumerate(contradictions):
        row_label = f"{label}.contradiction_bases[{index}]"
        defect_key = basis.get("primary_defect_key")
        if isinstance(defect_key, str) and defect_key in seen_basis_defects:
            errors.append(_err(
                "CONTRADICTION_BASIS_INVALID", f"{row_label}.primary_defect_key",
                entity_type="contradiction_basis", entity_id=str(index),
                expected="one basis per root defect", actual=defect_key,
            ))
        if isinstance(defect_key, str):
            seen_basis_defects.add(defect_key)
        owner = next(
            (record for record in ownership if record.get("defect_key") == defect_key),
            None,
        )
        if owner is None:
            continue
        owned_criteria = {
            findings_by_id[finding_id].get("criterion_id")
            for finding_id in _strings(owner.get("finding_ids"))
            if finding_id in findings_by_id
            and isinstance(findings_by_id[finding_id].get("criterion_id"), str)
        }
        covered_contradicted.update(owned_criteria & set(contradicted_criteria))

    if covered_contradicted != set(contradicted_criteria):
        errors.append(_err(
            "CONTRADICTION_BASIS_INVALID", f"{label}.contradiction_bases",
            entity_type="contradiction_basis",
            expected=(
                "basis root defects cover every CONTRADICTED Criterion through "
                f"owned Findings: {contradicted_criteria}"
            ),
            actual=str([
                criterion for criterion in contradicted_criteria
                if criterion in covered_contradicted
            ]),
        ))

    errors.extend(_validate_history_dispositions(
        document, label, history_context=history_context,
        aggregation_context=aggregation_context,
    ))
    return errors


def _validate_history_dispositions(
    document: dict[str, Any],
    label: str,
    *,
    history_context: dict[str, Any] | None,
    aggregation_context: dict[str, Any] | None,
) -> list[TypedError]:
    """Validate ``history_dispositions`` against the injected history context.

    0.2.1 history disposition (design D5): every active prior-run Finding
    surfaced in ``history-context.json`` must be disposed of, and exits from
    the active set (refuted/superseded/out_of_scope) require an evidence-backed
    basis drawn from the current run's Criterion evidence catalog. ``resolved``
    is intentionally not model-emittable — the service infers it from the
    source diff (0.2.1 §4.6). When no history context was injected the field
    is not validated (legacy payloads keep passing).
    """
    active_ids: set[str] = set()
    if isinstance(history_context, dict):
        for row in _rows(history_context.get("active_findings")):
            finding_id = row.get("finding_id")
            if isinstance(finding_id, str) and finding_id.startswith("SEM-"):
                active_ids.add(finding_id)
    rows = _rows(document.get("history_dispositions"))
    if not active_ids:
        # Nothing injected: the model must not invent prior findings.
        if rows:
            return [
                _err(
                    "HISTORY_DISPOSITION_UNKNOWN_REF",
                    f"{label}.history_dispositions[0].finding_ref",
                    entity_type="history_disposition",
                    entity_id=str(rows[0].get("finding_ref") or ""),
                    expected="no history dispositions without injected history",
                    actual=str(rows[0].get("finding_ref") or ""),
                ),
            ]
        return []
    errors: list[TypedError] = []
    known_evidence: set[str] = set()
    raw_catalog = (aggregation_context or {}).get("evidence_catalog", {})
    if isinstance(raw_catalog, dict):
        for evidence_id, row in raw_catalog.items():
            if isinstance(evidence_id, str):
                known_evidence.add(evidence_id)
            if isinstance(row, dict) and isinstance(row.get("evidence_id"), str):
                known_evidence.add(row["evidence_id"])
    referenced: set[str] = set()
    for index, row in enumerate(rows):
        row_label = f"{label}.history_dispositions[{index}]"
        finding_ref = row.get("finding_ref")
        if finding_ref in active_ids:
            referenced.add(finding_ref)
        else:
            errors.append(_err(
                "HISTORY_DISPOSITION_UNKNOWN_REF", f"{row_label}.finding_ref",
                entity_type="history_disposition",
                entity_id=str(finding_ref or ""),
                expected=f"active history finding ID {sorted(active_ids)}",
                actual=str(finding_ref or ""),
            ))
        disposition = row.get("disposition")
        evidence_ids = _strings(row.get("evidence_ids"))
        if disposition in K.HISTORY_DISPOSITION_EXIT_ACTIONS and (
            not evidence_ids or not set(evidence_ids) <= known_evidence
        ):
            errors.append(_err(
                "HISTORY_DISPOSITION_EVIDENCE_REQUIRED",
                f"{row_label}.evidence_ids",
                entity_type="history_disposition",
                entity_id=str(finding_ref or ""),
                expected=(
                    "non-empty evidence_ids drawn from the current Criterion "
                    "evidence catalog"
                ),
                actual=str(sorted(set(evidence_ids) - known_evidence))
                if evidence_ids else str(evidence_ids),
            ))
    missing = sorted(active_ids - referenced)
    if missing:
        errors.append(_err(
            "HISTORY_DISPOSITION_COVERAGE_MISSING", f"{label}.history_dispositions",
            entity_type="document",
            expected="every active history finding disposed or explicitly pending",
            actual=str(missing),
        ))
    return errors
