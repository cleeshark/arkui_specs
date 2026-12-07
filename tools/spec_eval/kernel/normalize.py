"""Deterministic normalization for evaluator protocol 0.2.0 (design L2).

Everything the model must not own happens here: stable evidence ID
assignment, content hash computation against frozen files, claim row ordering
against the initialized template, derived fields, canonical finding IDs,
secondary criterion derivation, and the expansion of a judgment payload plus
template into the historical published document shape consumed by
aggregation-context, score and the frozen semantic-result schema.

The normalizer is idempotent and never mutates its inputs.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import contracts as K
from .aggregation_context import criteria_by_id, criterion_evidence_catalog, table
from .errors import FATAL_INPUT, MODEL_CORRECTION, TypedError
from .evidence_paths import EvidencePathError, FrozenEvidencePathResolver

SEM_FINDING_ID_RE = re.compile(K.SEM_FINDING_ID_PATTERN)

DEFECT_KEY = re.compile(K.DEFECT_KEY_PATTERN)
SEMANTIC_FINDING_IDENTITY_VERSION = 1
SERVICE_OWNERSHIP_PREFIX = "service.unresolved-ownership."
FINDING_EVIDENCE_WARNING_PREFIX = (
    "service-warning:FINDING_EVIDENCE_UNKNOWN:"
)
NV_MISSING_EVIDENCE_WARNING_PREFIX = (
    "service-warning:NV_MISSING_EVIDENCE_RECOVERED:"
)
OWNERSHIP_CRITICALITY_WARNING_PREFIX = (
    "service-warning:OWNERSHIP_CRITICALITY:"
)
OUTCOME_POLICY_BASIS_CRITERIA = K.POLICY_BASIS_CRITERION_IDS
FINDING_SEVERITY_TO_PUBLISHED = {
    "CRITICAL": "Critical",
    "MAJOR": "Major",
    "MINOR": "Minor",
}
PUBLISHED_EVIDENCE_FIELDS = K.EVIDENCE_FIELDS


def _normalize_defect_key(raw: Any) -> str | None:
    """Canonicalize a defect_key value to lowercase; return None if empty/null."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    return raw.strip().lower()


def _repair_defect_key(key: str, valid_keys: set[str]) -> str | None:
    """Try to match *key* to the whitelist by removing a scope prefix.

    The model sometimes adds (``feat-01.trace-rule-orphan``) or removes
    (``trace-rule-orphan``) the work-item scope prefix that was applied during
    aggregation-context construction.  If exactly one valid key ends with the
    unscoped tail (or starts with the key as a prefix), return it.
    """
    # 1. key has extra prefix: "x.feat-01.trace-rule-orphan" -> "feat-01.trace-rule-orphan"
    parts = key.split(".", 1)
    if len(parts) == 2:
        tail = parts[1]
        if tail in valid_keys:
            return tail
    # 2. key is missing prefix: "trace-rule-orphan" -> "feat-01.trace-rule-orphan"
    candidates = [vk for vk in valid_keys if vk.endswith("." + key)]
    if len(candidates) == 1:
        return candidates[0]
    return None


@dataclass(frozen=True)
class NormalizationResult:
    """Output of one normalization pass.

    ``errors`` carries model-owned declaration errors that must enter the one
    correction turn. ``fatal`` is reserved for damaged frozen inputs or
    templates. ``changes`` records SERVICE_NORMALIZATION fixes. ``document``
    is normally None on error; duplicate aggregation correlation keys may
    carry a deterministic diagnostic document so the flow can collect all
    errors for the same bounded Correction turn.
    """

    document: dict[str, Any] | None
    changes: list[str] = field(default_factory=list)
    errors: list[TypedError] = field(default_factory=list)
    fatal: list[TypedError] = field(default_factory=list)
    evidence_catalog: list[dict[str, Any]] = field(default_factory=list)


def semantic_finding_id(
    *, func_id: str, defect_key: str, criterion_id: str, claim_id: str | None
) -> str:
    """Stable semantic Finding identity for one owned defect projection."""
    identity = {
        "identity_version": SEMANTIC_FINDING_IDENTITY_VERSION,
        "func_id": func_id,
        "defect_key": defect_key,
        "criterion_id": criterion_id,
        "claim_id": claim_id,
    }
    encoded = json.dumps(
        identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return "SEM-" + hashlib.sha256(encoded).hexdigest()[:24]


def rederive_aggregation_finding_ids(document: dict[str, Any]) -> list[str]:
    """Deterministically replace non-canonical aggregation finding ids.

    The canonical finding id is service-derived (``SEM-`` + sha256 of the
    finding identity, :func:`semantic_finding_id`); the model can neither
    compute nor guess it, so a Correction patch that adds findings must not
    carry ``finding_id`` values.  When it does (job 61cfc52:
    ``SEM-pending-spec-traceability-1``), the semantic-result schema rejects
    them at assemble.  Re-derive each non-canonical id from the finding's own
    identity — pure bookkeeping, nothing is invented — and return the change
    notes.  Canonical ids are left untouched.
    """
    changes: list[str] = []
    func_id = str(document.get("func_id") or "")
    results = document.get("criterion_results")
    if not isinstance(results, list):
        return changes
    for result_index, result in enumerate(results):
        if not isinstance(result, dict):
            continue
        criterion_id = str(result.get("criterion_id") or "")
        for finding_index, finding in enumerate(result.get("findings") or []):
            if not isinstance(finding, dict):
                continue
            finding_id = finding.get("finding_id")
            if (
                isinstance(finding_id, str)
                and SEM_FINDING_ID_RE.match(finding_id)
            ):
                continue
            identity = json.dumps({
                "identity_version": SEMANTIC_FINDING_IDENTITY_VERSION,
                "func_id": func_id,
                "defect_key": None,
                "criterion_id": criterion_id,
                "claim_id": finding.get("claim_id") if isinstance(
                    finding.get("claim_id"), str) else None,
                "provisional_key": str(finding.get("key") or f"index-{finding_index}"),
            }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            new_id = "SEM-" + hashlib.sha256(
                identity.encode("utf-8")
            ).hexdigest()[:24]
            changes.append(
                f"criterion_results[{result_index}].findings[{finding_index}]: "
                f"finding_id rederived to {new_id} (was {finding_id!r})"
            )
            finding["finding_id"] = new_id
    return changes


def service_ownership_defect_key(
    *,
    func_id: str,
    provisional_key: str,
    criterion_id: str,
    claim_id: str | None,
    occurrence_index: int = 0,
) -> str:
    """Return a stable service-only owner for one unresolved Finding."""
    identity = {
        "func_id": func_id,
        "provisional_key": provisional_key,
        "criterion_id": criterion_id,
        "claim_id": claim_id,
        "occurrence_index": occurrence_index,
    }
    encoded = json.dumps(
        identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return SERVICE_OWNERSHIP_PREFIX + hashlib.sha256(encoded).hexdigest()[:16]


def is_service_ownership_defect_key(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(SERVICE_OWNERSHIP_PREFIX)


def _context_defect_candidates(
    aggregation_context: dict[str, Any] | None,
    *,
    criterion_id: str,
    claim_id: str | None,
) -> set[str]:
    """Return observation-backed defect candidates for one Finding.

    Claim overlap is the strongest safe signal.  Criterion-scoped Observation
    references are used only when the Finding has no claim identity.
    """
    if aggregation_context is None:
        return set()
    candidates: set[str] = set()
    claims = table(aggregation_context, "claims")
    if claim_id:
        for claim in claims.values():
            if claim.get("claim_id") != claim_id:
                continue
            candidates.update(_strings(claim.get("defect_keys")))
        for observation in table(aggregation_context, "observations").values():
            if claim_id not in _strings(observation.get("claim_ids")):
                continue
            defect_key = observation.get("defect_key")
            if isinstance(defect_key, str):
                candidates.add(defect_key)
        return candidates

    criterion = criteria_by_id(aggregation_context).get(criterion_id, {})
    observations = table(aggregation_context, "observations")
    for ref in _strings(criterion.get("observation_refs")):
        defect_key = observations.get(ref, {}).get("defect_key")
        if isinstance(defect_key, str):
            candidates.add(defect_key)
    return candidates


def _content_hash(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError:
        return None
    return f"sha256:{digest.hexdigest()}"


def _rows(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item]


def _unique_strings(value: Any) -> list[str]:
    """Return non-empty strings once, preserving the model's first-seen order."""
    return list(dict.fromkeys(_strings(value)))


def normalize_aggregation_evidence_rows(document: dict[str, Any]) -> list[str]:
    """Trim Criterion evidence rows to the published property whitelist.

    The aggregation normalizer materializes evidence rows through the
    ``PUBLISHED_EVIDENCE_FIELDS`` filter, but a correction patch that appends
    or rewrites rows inserts them verbatim (issue #112, job c3f7b3db): a row
    copied from the correction context's evidence catalog carries the
    catalog-only provenance fields (``source_work_item_id`` /
    ``source_evidence_id``) that the final semantic schema rejects with
    ``additionalProperties``.  Trimming is lossless — the dropped fields are
    pure provenance — and idempotent for already-conforming rows.
    """
    changes: list[str] = []
    for result in _rows(document.get("criterion_results")):
        criterion_id = result.get("criterion_id")
        for evidence_index, row in enumerate(_rows(result.get("evidence"))):
            extra = sorted(set(row) - K.EVIDENCE_FIELDS)
            if not extra:
                continue
            result["evidence"][evidence_index] = {
                key: value for key, value in row.items()
                if key in K.EVIDENCE_FIELDS
            }
            changes.append(
                f"criterion_results[{criterion_id}].evidence[{evidence_index}]: "
                f"trimmed non-schema fields {extra}"
            )
    return changes


def strip_dangling_finding_evidence(document: dict[str, Any]) -> list[str]:
    """Drop finding evidence references outside the Criterion's own evidence.

    The aggregation normalizer closes this relation at first normalization
    and records the service-warning note the skill preflight's tolerance
    chain keys on (``recovered_finding_ids`` skips the hard "not present in
    Criterion evidence" / evidence-backed checks for recovered findings).
    Correction patches that clear or shrink a Criterion's evidence re-create
    the dangling references on the published-candidate path, where the
    normalizer does not run (issue #104, job 99131e31).  Mirrors the
    normalizer's recovery-note payload exactly.
    """
    changes: list[str] = []
    recovered: list[dict[str, Any]] = []
    for result in _rows(document.get("criterion_results")):
        criterion_id = result.get("criterion_id")
        evidence_ids = {
            evidence.get("evidence_id")
            for evidence in _rows(result.get("evidence"))
            if isinstance(evidence.get("evidence_id"), str)
        }
        for finding in _rows(result.get("findings")):
            finding_id = finding.get("finding_id")
            refs = _strings(finding.get("evidence_ids"))
            kept = [ref for ref in refs if ref in evidence_ids]
            dropped = sorted(set(refs) - set(kept))
            if not dropped:
                continue
            finding["evidence_ids"] = kept
            recovered.append({
                "finding_id": finding_id if isinstance(finding_id, str) else "",
                "criterion_id": criterion_id if isinstance(criterion_id, str) else "",
                "removed_evidence_ids": dropped,
            })
            changes.append(
                f"criterion_results[{criterion_id}].findings: stripped dangling "
                f"evidence references {dropped}"
            )
    if recovered:
        notes = document.get("notes")
        if not isinstance(notes, list):
            notes = []
            document["notes"] = notes
        notes.append(
            FINDING_EVIDENCE_WARNING_PREFIX
            + json.dumps(
                {"findings": recovered},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    return changes


def reconcile_aggregation_findings(document: dict[str, Any]) -> list[str]:
    """Bring correction-appended findings to the published finding shape.

    The correction contract does not carry the finding schema, so a bounded
    turn asked to fix FINDING_CARDINALITY_VIOLATED can append a row missing
    the fields the final semantic schema requires (issue #105, job
    d18dea46).  Mirrors :func:`normalize_aggregation`'s published-finding
    construction on the patch path:

    - ``criterion_id`` / ``conclusion`` are derived from the owning
      Criterion row (the validator requires both to match it anyway);
    - ``severity`` is canonicalized through
      :data:`FINDING_SEVERITY_TO_PUBLISHED`;
    - ``message`` / ``recommendation`` are model-owned semantics with a
      non-empty schema minimum the service cannot invent — a finding
      lacking either is dropped, leaving the documented FINDING_CARDINALITY
      residual (downgraded after the bounded turn) instead of a
      schema-invalid row that kills the assemble gate.
    """
    changes: list[str] = []
    for result in _rows(document.get("criterion_results")):
        criterion_id = result.get("criterion_id")
        if not isinstance(criterion_id, str) or not criterion_id:
            continue
        conclusion = result.get("conclusion")
        survivors: list[dict[str, Any]] = []
        for finding_index, finding in enumerate(_rows(result.get("findings"))):
            label = (
                f"criterion_results[{criterion_id}].findings[{finding_index}]"
            )
            if finding.get("criterion_id") != criterion_id:
                finding["criterion_id"] = criterion_id
                changes.append(f"{label}.criterion_id set to owning criterion")
            if finding.get("conclusion") != conclusion:
                finding["conclusion"] = conclusion
                changes.append(
                    f"{label}.conclusion set to the criterion conclusion"
                )
            severity = finding.get("severity")
            canonical_severity = FINDING_SEVERITY_TO_PUBLISHED.get(
                str(severity).upper() if isinstance(severity, str) else "",
                severity,
            )
            if canonical_severity != severity:
                finding["severity"] = canonical_severity
                changes.append(f"{label}.severity canonicalized")
            message = finding.get("message")
            recommendation = finding.get("recommendation")
            if (
                not isinstance(message, str) or not message.strip()
                or not isinstance(recommendation, str)
                or not recommendation.strip()
            ):
                changes.append(
                    f"{label}: dropped — missing model-owned message or "
                    "recommendation the service cannot invent"
                )
                continue
            survivors.append(finding)
        if survivors is not None and len(survivors) != len(
            result.get("findings") or []
        ):
            result["findings"] = survivors
    return changes


def project_observation_derived_fields(
    document: dict[str, Any],
    *,
    required_checks: list[str] | None = None,
) -> dict[str, Any]:
    """Rebuild service-owned Observation fields after a bounded correction.

    Correction patches target the published candidate.  When a model changes
    an Observation mapping, Claim Criterion mappings and progress lists must
    be projected again instead of retaining values derived from the invalid
    pre-correction candidate.

    Correction-appended observation rows are also normalized here (issue
    #103): the model is told the service owns derived fields, so appended
    rows may omit ``observation_id`` and ``evidence`` — the projector
    assigns the next free OBS-N id, materializes the evidence array from the
    row's ``evidence_refs`` against the document's hosted evidence rows, and
    (when ``required_checks`` is supplied) drops check ids outside the work
    item's registered checks.
    """
    projected = copy.deepcopy(document)
    observations = _rows(projected.get("observations"))
    criteria_by_claim: dict[str, list[str]] = {}
    for observation in observations:
        criterion_ids = _unique_strings(observation.get("criterion_ids"))
        check_ids = _unique_strings(observation.get("check_ids"))
        if required_checks is not None:
            registered = set(required_checks)
            check_ids = [c for c in check_ids if c in registered]
        claim_ids = _unique_strings(observation.get("claim_ids"))
        observation["criterion_ids"] = criterion_ids
        observation["check_ids"] = check_ids
        observation["claim_ids"] = claim_ids
        # Drop evidence rows added by correction patches without canonical ids.
        # A row missing evidence_id or path bypassed the evidence_declarations
        # resolution path and cannot be referenced by any claim or validated.
        observation["evidence"] = [
            ev for ev in _rows(observation.get("evidence"))
            if isinstance(ev.get("evidence_id"), str) and ev["evidence_id"]
            and isinstance(ev.get("path"), str) and ev["path"]
        ]
        for claim_id in claim_ids:
            mapped = criteria_by_claim.setdefault(claim_id, [])
            for criterion_id in criterion_ids:
                if criterion_id not in mapped:
                    mapped.append(criterion_id)

    # Fill observation ids the correction turn left to the service, without
    # colliding with the ids the model already assigned.
    taken = {
        observation.get("observation_id") for observation in observations
        if isinstance(observation.get("observation_id"), str)
        and observation["observation_id"]
    }
    next_sequence = 1
    for observation in observations:
        current = observation.get("observation_id")
        if isinstance(current, str) and current:
            continue
        while f"OBS-{next_sequence}" in taken:
            next_sequence += 1
        observation["observation_id"] = f"OBS-{next_sequence}"
        taken.add(f"OBS-{next_sequence}")

    # Materialize evidence arrays for appended rows that only carry
    # ``evidence_refs``: reference the rows already hosted by the document
    # (issue #103).  Unresolvable references cannot be materialized and are
    # left for the validator to report.
    hosted: dict[str, dict[str, Any]] = {}
    for observation in observations:
        for evidence in _rows(observation.get("evidence")):
            evidence_id = evidence.get("evidence_id")
            if isinstance(evidence_id, str) and evidence_id:
                hosted.setdefault(evidence_id, evidence)
    for observation in observations:
        refs = _strings(observation.get("evidence_refs"))
        if not refs or _rows(observation.get("evidence")):
            continue
        materialized = [hosted[ref] for ref in refs if ref in hosted]
        if materialized:
            observation["evidence"] = copy.deepcopy(materialized)

    claim_reviews = _rows(projected.get("claim_reviews"))
    for claim in claim_reviews:
        claim_id = claim.get("claim_id")
        claim["criterion_ids"] = criteria_by_claim.get(str(claim_id), [])
        units = _rows(claim.get("unit_reviews"))
        claim["reviewed_units"] = [
            unit["unit_id"]
            for unit in units
            if isinstance(unit.get("unit_id"), str) and unit["unit_id"]
        ]

    projected["reviewed_claim_ids"] = [
        claim["claim_id"]
        for claim in claim_reviews
        if claim.get("status") == "complete"
        and isinstance(claim.get("claim_id"), str)
    ]
    projected["completed_checks"] = sorted({
        check_id
        for observation in observations
        for check_id in _strings(observation.get("check_ids"))
    })
    return projected


_NV_ANCHOR_PATH_RE = re.compile(
    r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]+"
)


def _rekey_nv_inspection_evidence(
    published: dict[str, Any],
    evidence_by_key: dict[str, dict[str, Any]],
    resolver: FrozenEvidencePathResolver,
    changes: list[str],
) -> None:
    """Deterministically re-key NV inspection evidence (issue #88).

    A NOT_VERIFIABLE row must cite a declared ``review_record`` inspection.
    When the model performed the inspection but only recorded its scope in
    ``verification_gap`` (so the correction turn was left to fabricate
    undeclared evidence ids — jobs 82b2851d / a2d5647f), declare the record
    service-side: the anchor must be a frozen path the model itself named in
    the gap and that resolves in the frozen repositories (design D3: the
    evidence registry is service-owned).  Rows without any resolvable anchor
    keep ``NV_INSPECTION_EVIDENCE_MISSING`` (MODEL_CORRECTION) for the
    bounded Correction turn.
    """
    observations = published.get("observations") or []
    defined_rows: dict[str, dict[str, Any]] = {
        e["evidence_id"]: e
        for o in observations
        for e in o.get("evidence") or []
        if isinstance(e.get("evidence_id"), str)
    }

    def _anchor(texts: list[str]) -> str | None:
        seen: list[str] = []
        for text in texts:
            for candidate in _NV_ANCHOR_PATH_RE.findall(str(text)):
                if candidate not in seen:
                    seen.append(candidate)
        # prefer implementation/SDK scope over spec-tree anchors
        ordered = [c for c in seen if not c.startswith("specs/")]
        ordered += [c for c in seen if c.startswith("specs/")]
        for candidate in ordered:
            try:
                return resolver.resolve(
                    candidate, allow_directory=True
                ).canonical_path
            except EvidencePathError:
                continue
        return None

    def _declare(
        anchor: str, host: dict[str, Any], reason: str
    ) -> str | None:
        for e in host.get("evidence") or []:
            if e.get("type") == K.REVIEW_RECORD and e.get("path") == anchor:
                return e["evidence_id"]
        try:
            resolution = resolver.resolve(anchor, allow_directory=True)
        except EvidencePathError:
            return None
        numbers = [
            int(evidence_id.split("-")[1])
            for evidence_id in defined_rows
            if evidence_id.startswith("EV-")
            and evidence_id.split("-")[1].isdigit()
        ]
        evidence_id = f"EV-{max(numbers, default=0) + 1}"
        if resolution.absolute_path.is_dir():
            hash_value = None
        else:
            hash_value = _content_hash(resolution.absolute_path)
        record = {
            "evidence_id": evidence_id,
            "type": K.REVIEW_RECORD,
            "path": resolution.canonical_path,
            "source_revision": published.get("source_revision"),
            "content_hash": hash_value,
            "description": (
                "服务重锚的检查记录：该 NOT_VERIFIABLE 结论的检查范围取自"
                f"模型在 verification_gap 中自述的冻结路径（{reason}）；"
                "证据注册表为服务所有，已按 issue #88 规则重锚。"
            ),
        }
        host.setdefault("evidence", []).append(record)
        defined_rows[evidence_id] = record
        changes.append(
            f"evidence: declared review_record {evidence_id} anchored at "
            f"{anchor} ({reason})"
        )
        return evidence_id

    def _host_for_claim(row: dict[str, Any]) -> dict[str, Any] | None:
        covering = [
            o for o in observations
            if row.get("claim_id") in (o.get("claim_ids") or [])
        ]
        nv = [o for o in covering if o.get("local_outcome") == K.NOT_VERIFIABLE]
        return (nv or covering or observations[:1] or [None])[0]

    # 1. NOT_VERIFIABLE observations lacking a review_record: anchor at the
    #    inspected scope named by the covered NV claims' gaps.
    for obs in observations:
        if obs.get("local_outcome") != K.NOT_VERIFIABLE:
            continue
        if any(
            e.get("type") == K.REVIEW_RECORD for e in obs.get("evidence") or []
        ):
            continue
        texts: list[str] = []
        for row in published.get("claim_reviews") or []:
            if (
                row.get("claim_id") in (obs.get("claim_ids") or [])
                and row.get("local_outcome") == K.NOT_VERIFIABLE
            ):
                gap = row.get("verification_gap") or {}
                texts += list(gap.get("checked_scope") or [])
                texts += list(gap.get("missing_evidence") or [])
        texts.append(obs.get("fact") or "")
        anchor = _anchor(texts)
        if anchor is None:
            continue
        evidence_id = _declare(
            anchor, obs, "覆盖该观察的 NV claim 检查范围"
        )
        if evidence_id:
            changes.append(
                f"observations[{obs.get('observation_id')}]: attached "
                f"{evidence_id}"
            )

    # 2. NOT_VERIFIABLE claims citing undeclared evidence ids (a correction
    #    turn may have invented them): drop the inventions; if that strips
    #    the claim's only review_record basis, re-key to a declared record
    #    anchored at its own gap scope.
    for row in published.get("claim_reviews") or []:
        if row.get("local_outcome") != K.NOT_VERIFIABLE:
            continue
        containers = [row] + list(row.get("unit_reviews") or [])
        unknown = sorted({
            e for c in containers for e in c.get("evidence_ids") or []
            if e not in defined_rows
        })
        if unknown:
            for container in containers:
                container["evidence_ids"] = [
                    e for e in container.get("evidence_ids") or []
                    if e not in unknown
                ]
            changes.append(
                f"claim_reviews[{row.get('claim_id')}]: dropped undeclared "
                f"evidence ids {unknown}"
            )
        if any(
            (defined_rows.get(e) or {}).get("type") == K.REVIEW_RECORD
            for e in row.get("evidence_ids") or []
        ):
            continue
        gap = row.get("verification_gap") or {}
        anchor = _anchor(
            list(gap.get("checked_scope") or [])
            + list(gap.get("missing_evidence") or [])
        )
        if anchor is None:
            continue
        host = _host_for_claim(row)
        if host is None:
            continue
        evidence_id = _declare(anchor, host, "该 claim 的检查范围")
        if evidence_id is None:
            continue
        for container in containers:
            container["evidence_ids"] = list(
                dict.fromkeys(
                    (container.get("evidence_ids") or []) + [evidence_id]
                )
            )
        changes.append(
            f"claim_reviews[{row.get('claim_id')}]: re-keyed NV inspection "
            f"evidence to {evidence_id}"
        )


def normalize_observation(
    template: dict[str, Any],
    judgment: dict[str, Any],
    *,
    repo_root: Path,
    evidence_resolver: FrozenEvidencePathResolver | None = None,
) -> NormalizationResult:
    """Expand one observation judgment payload into the published document.

    ``template`` is the initialized observation template (identity, expected
    claim IDs, required checks); ``judgment`` is the executor payload
    (claim_reviews / observations / open_questions / notes). ``repo_root`` is
    retained for isolated callers; production supplies ``evidence_resolver``
    with all frozen repository roots and service-data exclusions.
    """
    errors: list[TypedError] = []
    fatal: list[TypedError] = []
    changes: list[str] = []
    resolver = evidence_resolver or FrozenEvidencePathResolver.ace_engine_only(repo_root)

    def _deduplicated_strings(value: Any, label: str) -> list[str]:
        raw_values = _strings(value)
        unique_values = _unique_strings(value)
        if unique_values != raw_values:
            changes.append(f"{label} deduplicated")
        return unique_values

    def _canonical_check_ids(value: Any, label: str) -> list[str]:
        """Drop check_ids outside the work item's required_checks registry.

        The check registry is service-owned (design D3): observations may
        only map the canonical checks named by the template.  Models
        sometimes invent per-facet sub-check ids (`CHK-*` / `check-*`)
        alongside canonical ones; those carry no registry meaning and make
        the document fail the aggregation checkpoint gate.  When every
        canonical check stays mapped elsewhere, dropping the inventions is
        purely structural; otherwise the residual coverage gap goes to the
        correction turn.  An empty template registry (cannot judge) is kept
        verbatim.
        """
        check_ids = _deduplicated_strings(value, label)
        if not required_checks:
            return check_ids
        allowed = set(required_checks)
        kept = [c for c in check_ids if c in allowed]
        dropped = [c for c in check_ids if c not in allowed]
        if dropped:
            changes.append(
                f"{label}: dropped unknown check_ids {dropped} "
                f"(not in required_checks registry)"
            )
        return kept

    # empty expected sets are legitimate (synthetic loop fixtures, empty
    # features); claim-set mismatches are the validator's job
    expected_claims = _strings(template.get("expected_claim_ids"))
    required_checks = _strings(template.get("required_checks"))

    # 1. top-level evidence declarations -> stable IDs + verified content
    #    hashes (design v3 / review §3.4: local keys are work-item scoped and
    #    live at the payload top level; publish converts them to canonical IDs)
    published: dict[str, Any] = copy.deepcopy(template)
    source_revision = str(template.get("source_revision", ""))
    evidence_by_key: dict[str, dict[str, Any]] = {}
    seen_evidence_keys: set[str] = set()
    declaration_order: list[str] = []
    for decl_index, declaration in enumerate(_rows(judgment.get("evidence_declarations"))):
        key = declaration.get("key")
        path_text = declaration.get("path")
        if not isinstance(key, str) or not isinstance(path_text, str):
            errors.append(TypedError(
                "EVIDENCE_DECLARATION_INVALID",
                f"$.evidence_declarations[{decl_index}]",
                entity_type="evidence",
                expected="string key and canonical repository-relative path",
                actual=str(declaration), repairability=MODEL_CORRECTION,
            ))
            continue
        if key in seen_evidence_keys:
            errors.append(TypedError(
                "EVIDENCE_KEY_DUPLICATED",
                f"$.evidence_declarations[{decl_index}].key",
                entity_type="evidence", entity_id=key,
                expected="unique declaration key", actual="duplicate",
                repairability=MODEL_CORRECTION,
            ))
            continue
        seen_evidence_keys.add(key)
        decl_type = declaration.get("type")
        # review_record evidence records a scope-level inspection whose anchor is a
        # directory tree, not a single hashable file; permit a directory path and
        # leave its content_hash null. All other evidence types require a regular
        # file with a verified hash.
        allow_directory = decl_type in K.DIRECTORY_PATH_EVIDENCE_TYPES
        try:
            resolution = resolver.resolve(path_text, allow_directory=allow_directory)
        except EvidencePathError as exc:
            error = TypedError(
                exc.code,
                f"$.evidence_declarations[{decl_index}].path",
                entity_type="evidence", entity_id=key,
                expected=exc.expected, actual=path_text,
                repairability=(
                    FATAL_INPUT if exc.code == "FROZEN_EVIDENCE_UNREADABLE"
                    else MODEL_CORRECTION
                ),
            )
            if error.repairability == FATAL_INPUT:
                fatal.append(error)
            else:
                errors.append(error)
            continue
        if resolution.absolute_path.is_dir():
            hash_value: str | None = None
        else:
            hash_value = _content_hash(resolution.absolute_path)
            if hash_value is None:
                fatal.append(TypedError(
                    "FROZEN_EVIDENCE_UNREADABLE",
                    f"$.evidence_declarations[{decl_index}].path",
                    entity_type="evidence", entity_id=key,
                    expected="readable file already resolved inside the frozen workspace",
                    actual=path_text, repairability=FATAL_INPUT,
                ))
                continue
        row = {
            "evidence_id": f"EV-{len(evidence_by_key) + 1}",
            "type": decl_type,
            "path": resolution.canonical_path,
            "source_revision": source_revision,
            "content_hash": hash_value,
            "description": declaration.get("description", ""),
        }
        evidence_by_key[key] = row
        declaration_order.append(key)
    changes.append(
        "evidence_declarations: canonical IDs assigned and hashes verified"
    )

    def _resolve_evidence_ids(raw: Any, label: str) -> list[str]:
        resolved: list[str] = []
        for item in _deduplicated_strings(raw, label):
            row = evidence_by_key.get(item)
            if row is not None:
                resolved.append(row["evidence_id"])
            else:
                # catalog references (EV-*) and unknown keys pass through; the
                # validator reports anything not defined in this document
                resolved.append(item)
        return resolved

    # 2. published observations: each carries the declared evidence rows it
    #    references; claim-only references attach to the first observation so
    #    the published invariant (claim evidence defined by observations) holds
    observations: list[dict[str, Any]] = []
    observation_refs: list[list[str]] = []
    for obs_index, entry in enumerate(_rows(judgment.get("observations"))):
        evidence_refs = _deduplicated_strings(
            entry.get("evidence_refs"),
            f"observations[{obs_index}].evidence_refs",
        )
        observation_refs.append(evidence_refs)
        evidence_rows = [
            evidence_by_key[key]
            for key in evidence_refs
            if key in evidence_by_key
        ]
        raw_defect_key = entry.get("defect_key")
        norm_defect_key = _normalize_defect_key(raw_defect_key)
        if raw_defect_key and norm_defect_key and norm_defect_key != raw_defect_key:
            changes.append(
                f"defect_key: canonicalized {raw_defect_key!r} -> {norm_defect_key!r}"
            )
        local_outcome = entry.get("local_outcome")
        primary_criterion = entry.get("primary_criterion_id")
        # Auto-cleanup: clear defect ownership fields for non-adverse outcomes
        if local_outcome not in {"CONFLICT", "MISSING"}:
            if norm_defect_key is not None or primary_criterion is not None:
                changes.append(
                    f"observations[{obs_index}]: cleared defect ownership fields "
                    f"for {local_outcome} outcome"
                )
                norm_defect_key = None
                primary_criterion = None
        observations.append({
            "observation_id": f"OBS-{obs_index + 1}",
            "criterion_ids": _deduplicated_strings(
                entry.get("criterion_ids"),
                f"observations[{obs_index}].criterion_ids",
            ),
            "check_ids": _canonical_check_ids(
                entry.get("check_ids"),
                f"observations[{obs_index}].check_ids",
            ),
            "claim_ids": _deduplicated_strings(
                entry.get("claim_ids"),
                f"observations[{obs_index}].claim_ids",
            ),
            "local_outcome": local_outcome,
            "breadth": entry.get("breadth"),
            "contract_family": entry.get("contract_family", ""),
            "fact": entry.get("fact", ""),
            "defect_key": norm_defect_key,
            "primary_criterion_id": primary_criterion,
            "evidence": evidence_rows,
        })
    # SERVICE_NORMALIZATION: drop observations whose claim_ids is empty.
    # An observation with no claim references is semantically NOT_APPLICABLE
    # and carries no claim→criterion mapping.  Keeping it would trigger
    # OBSERVATION_CLAIM_IDS_EMPTY at validation and is not model-repairable.
    pre_filter = len(observations)
    survivors = [
        (obs, refs)
        for obs, refs in zip(observations, observation_refs)
        if obs["claim_ids"]
    ]
    observations = [obs for obs, _refs in survivors]
    observation_refs = [refs for _obs, refs in survivors]
    if len(observations) < pre_filter:
        dropped = pre_filter - len(observations)
        changes.append(
            f"observations: dropped {dropped} observation(s) with empty claim_ids"
        )
        for i, obs in enumerate(observations):
            obs["observation_id"] = f"OBS-{i + 1}"

    claim_referenced_keys: list[str] = []
    for row in _rows(judgment.get("claim_reviews")):
        claim_referenced_keys.extend(_strings(row.get("evidence_refs")))
        for unit in _rows(row.get("unit_reviews")):
            claim_referenced_keys.extend(_strings(unit.get("evidence_refs")))
    # Only surviving observations count as evidence hosts (issue #98, job
    # 17a7dab3): a dropped empty-claim_ids observation no longer hosts its
    # rows, so keys it carried are re-attached below when a claim cites them.
    obs_referenced_keys: set[str] = {
        key
        for refs in observation_refs
        for key in refs
    }
    if observations:
        for key in declaration_order:
            if key in obs_referenced_keys:
                continue
            if key in claim_referenced_keys and evidence_by_key[key] not in observations[0]["evidence"]:
                observations[0]["evidence"].append(evidence_by_key[key])

    criteria_by_claim: dict[str, list[str]] = {}
    for entry in observations:
        for claim_id in entry["claim_ids"]:
            criteria_by_claim.setdefault(claim_id, [])
            for criterion_id in entry["criterion_ids"]:
                if criterion_id not in criteria_by_claim[claim_id]:
                    criteria_by_claim[claim_id].append(criterion_id)

    # 2. claim judgments ordered by the template's expected claim IDs
    judgments_by_id = {
        row.get("claim_id"): row
        for row in _rows(judgment.get("claim_reviews"))
        if isinstance(row.get("claim_id"), str)
    }
    claim_reviews: list[dict[str, Any]] = []
    for claim_id in expected_claims:
        row = judgments_by_id.get(claim_id)
        if row is None:
            claim_reviews.append({
                "claim_id": claim_id, "status": "pending",
                "local_outcome": K.NOT_VERIFIABLE, "reviewed_units": [],
                "unit_reviews": [], "criterion_ids": [], "evidence_ids": [],
                "defect_keys": [], "reason": "",
                "verification_gap": None,
            })
            continue
        raw_dk_list = _strings(row.get("defect_keys"))
        normalized_defect_keys = [
            key for key in (_normalize_defect_key(key) for key in raw_dk_list)
            if key
        ]
        norm_dk_list = list(dict.fromkeys(normalized_defect_keys))
        if norm_dk_list != normalized_defect_keys:
            changes.append(f"claim_reviews[{claim_id}].defect_keys deduplicated")
        for raw_k in raw_dk_list:
            norm_k = _normalize_defect_key(raw_k)
            if norm_k is not None and norm_k != raw_k:
                changes.append(
                    f"claim {claim_id} defect_key: canonicalized {raw_k!r} -> {norm_k!r}"
                )
        units = _rows(row.get("unit_reviews"))
        claim_reviews.append({
            "claim_id": claim_id,
            "status": "complete",
            "local_outcome": row.get("local_outcome"),
            "reviewed_units": [
                unit.get("unit_id") for unit in units
                if isinstance(unit.get("unit_id"), str)
            ],
            "unit_reviews": [{
                "unit_id": unit.get("unit_id"),
                "facet_type": unit.get("facet_type"),
                "local_outcome": unit.get("local_outcome"),
                "evidence_ids": _resolve_evidence_ids(
                    unit.get("evidence_refs"),
                    f"claim_reviews[{claim_id}].unit_reviews[{unit_index}].evidence_refs",
                ),
                "fact": unit.get("fact", ""),
                "verification_gap": unit.get("verification_gap"),
            } for unit_index, unit in enumerate(units)],
            "criterion_ids": criteria_by_claim.get(claim_id, []),
            "evidence_ids": _resolve_evidence_ids(
                row.get("evidence_refs"),
                f"claim_reviews[{claim_id}].evidence_refs",
            ),
            "defect_keys": norm_dk_list,
            "reason": row.get("reason", ""),
            "verification_gap": (
                row.get("verification_gap")
                if row.get("local_outcome") == K.NOT_VERIFIABLE else None
            ),
        })
    unexpected = sorted(set(judgments_by_id) - set(expected_claims))
    if unexpected:
        # unexpected claim judgments are dropped; the validator reports them
        changes.append(f"claim_reviews: dropped judgments outside expected set: {unexpected}")

    published["claim_reviews"] = claim_reviews
    published["observations"] = observations
    _rekey_nv_inspection_evidence(
        published, evidence_by_key, resolver, changes
    )
    published["open_questions"] = copy.deepcopy(judgment.get("open_questions") or [])
    published["notes"] = copy.deepcopy(judgment.get("notes") or [])
    published["status"] = "complete"
    published["reviewed_claim_ids"] = [
        row["claim_id"] for row in claim_reviews if row.get("status") == "complete"
    ]
    published["completed_checks"] = sorted({
        check for entry in observations for check in entry["check_ids"]
    })
    catalog = [
        {
            "evidence_id": row["evidence_id"], "type": row["type"],
            "path": row["path"], "description": row["description"],
        }
        for row in evidence_by_key.values()
    ]
    if fatal:
        return NormalizationResult(
            document=None, changes=changes, errors=errors, fatal=fatal,
            evidence_catalog=catalog,
        )
    if errors:
        return NormalizationResult(
            document=None, changes=changes, errors=errors,
            evidence_catalog=catalog,
        )
    return NormalizationResult(
        document=published, changes=changes, evidence_catalog=catalog,
    )


def normalize_aggregation(
    template: dict[str, Any],
    judgment: dict[str, Any],
    *,
    source_observation_ids: list[str],
    aggregation_context: dict[str, Any] | None = None,
    allow_ownership_fallback: bool = False,
    recover_duplicate_owners: bool = False,
) -> NormalizationResult:
    """Expand one aggregation judgment payload into the published document.

    Deterministic only: canonical finding IDs from ownership keys, secondary
    criterion derivation, applicability_reason copy, criterion order from the
    template, and Criterion evidence copied from the aggregation context.
    Unknown Finding evidence references are removed with a persistent warning;
    conclusions, valid evidence selections and prose otherwise pass through.
    """
    changes: list[str] = []
    errors: list[TypedError] = []
    fatal: list[TypedError] = []
    func_id = str(template.get("func_id", ""))
    if not func_id:
        fatal.append(TypedError(
            "TEMPLATE_MISSING_FIELD", "$.func_id", repairability=FATAL_INPUT,
        ))
        return NormalizationResult(document=None, fatal=fatal)

    inherited_catalog: list[dict[str, Any]] = []
    inherited_ids: set[str] = set()
    for evidence in (aggregation_context or {}).get("evidence_catalog", {}).values():
        if not isinstance(evidence, dict):
            continue
        evidence_id = evidence.get("evidence_id")
        if isinstance(evidence_id, str) and evidence_id not in inherited_ids:
            inherited_catalog.append(copy.deepcopy(evidence))
            inherited_ids.add(evidence_id)

    # Finding ``key`` is a provisional correlation identity shared across all
    # Criterion rows.  A normal dict assignment silently lost the earlier
    # occurrence when the model reused a key, which later orphaned its SEM ID.
    # Detect this before any ownership or canonical-ID work and give the model
    # one coordinated chance to rename Findings and their ownership references.
    occurrence_rows: list[dict[str, Any]] = []
    occurrences_by_key: dict[str, list[dict[str, Any]]] = {}
    for criterion_index, criterion in enumerate(_rows(judgment.get("criterion_results"))):
        criterion_id = criterion.get("criterion_id")
        for finding_index, finding in enumerate(_rows(criterion.get("findings"))):
            finding_key = finding.get("key")
            if not isinstance(finding_key, str) or not finding_key:
                continue
            occurrence = {
                "criterion_index": criterion_index,
                "finding_index": finding_index,
                "criterion_id": criterion_id,
                "claim_id": finding.get("claim_id"),
                "key": finding_key,
            }
            occurrence_rows.append(occurrence)
            occurrences_by_key.setdefault(finding_key, []).append(occurrence)
    duplicate_occurrences = {
        key: rows for key, rows in occurrences_by_key.items() if len(rows) > 1
    }
    if duplicate_occurrences and not allow_ownership_fallback:
        for finding_key, occurrences in duplicate_occurrences.items():
            errors.append(TypedError(
                "FINDING_KEY_DUPLICATE", "$.criterion_results",
                entity_type="finding", entity_id=finding_key,
                expected="provisional Finding key unique within aggregation",
                actual=json.dumps(occurrences, ensure_ascii=False, sort_keys=True),
                repairability=MODEL_CORRECTION,
            ))
    ownership_recovery_enabled = (
        allow_ownership_fallback
        or recover_duplicate_owners
        or bool(duplicate_occurrences)
    )

    ownership_rows = _rows(judgment.get("defect_ownership"))
    owners_by_finding_key: dict[str, list[str]] = {}
    recovered_duplicate_owners: list[dict[str, Any]] = []
    recovered_duplicate_identities: set[tuple[str, str, str | None]] = set()
    reserved_model_defect_keys: set[str] = set()
    # Build defect_key whitelist from aggregation context
    valid_defect_keys: set[str] = set()
    if aggregation_context is not None:
        for key in aggregation_context.get("valid_defect_keys", []):
            if isinstance(key, str):
                valid_defect_keys.add(key)
    for owner_index, record in enumerate(ownership_rows):
        raw_dk = record.get("defect_key")
        defect_key = _normalize_defect_key(raw_dk)
        if raw_dk and defect_key and defect_key != raw_dk:
            changes.append(
                f"defect_ownership: canonicalized {raw_dk!r} -> {defect_key!r}"
            )
        if is_service_ownership_defect_key(defect_key):
            reserved_model_defect_keys.add(str(defect_key))
            if not allow_ownership_fallback:
                errors.append(TypedError(
                    "SERVICE_DEFECT_KEY_RESERVED",
                    f"$.defect_ownership[{owner_index}].defect_key",
                    entity_type="defect", entity_id=str(defect_key),
                    expected=(
                        f"prefix {SERVICE_OWNERSHIP_PREFIX!r} is service-owned"
                    ),
                    actual=str(defect_key), repairability=MODEL_CORRECTION,
                ))
            defect_key = None
        # L2a: auto-fix defect_key not in whitelist (issue #51)
        if defect_key and valid_defect_keys and defect_key not in valid_defect_keys:
            repaired = _repair_defect_key(defect_key, valid_defect_keys)
            if repaired is not None:
                changes.append(
                    f"defect_ownership: repaired {defect_key!r} -> {repaired!r} "
                    "(matched after removing scope prefix)"
                )
                defect_key = repaired
                record["defect_key"] = repaired
        for finding_key in _strings(record.get("finding_keys")):
            owners = owners_by_finding_key.setdefault(finding_key, [])
            previous = owners[0] if owners else None
            if (
                previous is not None
                and previous != defect_key
                and not ownership_recovery_enabled
            ):
                errors.append(TypedError(
                    "DUPLICATE_DEFECT_OWNER", "$.defect_ownership",
                    entity_type="finding", entity_id=finding_key,
                    expected="one owner", actual=f"{previous} and {defect_key}",
                    repairability=MODEL_CORRECTION,
                ))
            owner = str(defect_key or "")
            if owner and owner not in owners:
                owners.append(owner)

    owner_by_occurrence: dict[tuple[str, int], str] = {}
    fallback_occurrences: set[tuple[str, int]] = set()
    for occurrence in occurrence_rows:
        criterion_id = str(occurrence.get("criterion_id") or "")
        finding_index = int(occurrence["finding_index"])
        identity = (criterion_id, finding_index)
        finding_key = str(occurrence["key"])
        declared_owners = owners_by_finding_key.get(finding_key, [])
        is_duplicate = finding_key in duplicate_occurrences
        owner: str | None = None
        if len(declared_owners) == 1 and not is_duplicate:
            owner = declared_owners[0]
        elif ownership_recovery_enabled:
            claim_id = occurrence.get("claim_id")
            context_candidates = _context_defect_candidates(
                aggregation_context,
                criterion_id=criterion_id,
                claim_id=claim_id if isinstance(claim_id, str) else None,
            )
            compatible = [
                candidate for candidate in declared_owners
                if candidate in context_candidates
            ]
            if len(compatible) == 1:
                owner = compatible[0]
                if len(declared_owners) > 1:
                    recovery_identity = (
                        finding_key,
                        owner,
                        claim_id if isinstance(claim_id, str) else None,
                    )
                    if recovery_identity not in recovered_duplicate_identities:
                        recovered_duplicate_identities.add(recovery_identity)
                        recovered_duplicate_owners.append({
                            "finding_key": finding_key,
                            "criterion_id": criterion_id,
                            "claim_id": (
                                claim_id if isinstance(claim_id, str) else None
                            ),
                            "selected_owner": owner,
                            "discarded_owners": sorted(
                                set(declared_owners) - {owner}
                            ),
                        })
                        changes.append(
                            "defect_ownership: resolved duplicate owners for "
                            f"{finding_key!r} to {owner!r} from frozen context"
                        )
            elif not is_duplicate and len(context_candidates) == 1:
                owner = next(iter(context_candidates))
        # An omitted finding_keys edge must never leak into the published
        # document as finding_id=null.  The provisional Finding still has a
        # stable Criterion/Claim identity, so isolate it under a deterministic
        # service owner and let OWNERSHIP_CRITICALITY lower confidence.
        if owner is None:
            claim_id = occurrence.get("claim_id")
            owner = service_ownership_defect_key(
                func_id=func_id,
                provisional_key=finding_key,
                criterion_id=criterion_id,
                claim_id=claim_id if isinstance(claim_id, str) else None,
                occurrence_index=finding_index,
            )
            fallback_occurrences.add(identity)
        if owner is not None:
            owner_by_occurrence[identity] = owner

    # The public SEM identity intentionally excludes the provisional key.  If
    # two retained Findings would still collapse to the same identity, keep
    # the first observation-backed projection and isolate later occurrences
    # under deterministic service fallback owners.
    seen_semantic_identities: set[tuple[str, str, str | None]] = set()
    for occurrence in occurrence_rows:
        criterion_id = str(occurrence.get("criterion_id") or "")
        finding_index = int(occurrence["finding_index"])
        identity = (criterion_id, finding_index)
        owner = owner_by_occurrence.get(identity)
        if owner is None:
            continue
        claim_id = occurrence.get("claim_id")
        semantic_identity = (
            owner, criterion_id, claim_id if isinstance(claim_id, str) else None,
        )
        if semantic_identity not in seen_semantic_identities:
            seen_semantic_identities.add(semantic_identity)
            continue
        if not ownership_recovery_enabled:
            continue
        fallback_owner = service_ownership_defect_key(
            func_id=func_id,
            provisional_key=str(occurrence["key"]),
            criterion_id=criterion_id,
            claim_id=claim_id if isinstance(claim_id, str) else None,
            occurrence_index=finding_index,
        )
        owner_by_occurrence[identity] = fallback_owner
        fallback_occurrences.add(identity)
    if fallback_occurrences:
        changes.append(
            "defect_ownership: assigned deterministic service fallback owners "
            f"to {len(fallback_occurrences)} unresolved Finding(s)"
        )

    template_results = {
        row.get("criterion_id"): row
        for row in _rows(template.get("criterion_results"))
    }
    judgment_by_criterion = {
        row.get("criterion_id"): row
        for row in _rows(judgment.get("criterion_results"))
    }
    context_by_criterion = criteria_by_id(aggregation_context)
    policy_judgment = {
        row.get("criterion_id"): row
        for row in _rows(judgment.get("outcome_policy_bases"))
    }
    policy_rows = _rows(judgment.get("outcome_policy_bases"))
    policy_order = [
        row.get("criterion_id") for row in policy_rows
        if isinstance(row.get("criterion_id"), str)
    ]
    policy_basis_valid = policy_order == list(OUTCOME_POLICY_BASIS_CRITERIA)
    if policy_basis_valid:
        policy_basis_valid = all(
            K.expected_policy_conclusion(
                row.get("content_status"),
                row.get("evidence_status"),
                row.get("conflict_scope"),
            ) is not None
            for row in policy_rows
        )
    criterion_results: list[dict[str, Any]] = []
    canonical_ids: set[str] = set()
    findings_by_owner: dict[str, list[dict[str, Any]]] = {}
    recovered_finding_evidence: list[dict[str, Any]] = []
    recovered_missing_evidence: list[dict[str, Any]] = []
    for criterion_id, template_row in template_results.items():
        row = judgment_by_criterion.get(criterion_id, {})
        conclusion = row.get("conclusion")
        reason = str(row.get("reason", ""))
        applicability_reason = row.get("applicability_reason")
        if (
            conclusion == "NOT_APPLICABLE"
            and not str(applicability_reason or "").strip()
            and reason.strip()
        ):
            applicability_reason = reason
            changes.append(f"criterion_results[{criterion_id}].applicability_reason copied")
        findings: list[dict[str, Any]] = []
        context_row = context_by_criterion.get(criterion_id, {})
        criterion_catalog = {
            evidence.get("evidence_id"): evidence
            for evidence in criterion_evidence_catalog(aggregation_context, context_row)
            if isinstance(evidence.get("evidence_id"), str)
        }
        raw_evidence_ids = _strings(row.get("evidence_ids"))
        requested_evidence_ids = _unique_strings(row.get("evidence_ids"))
        if requested_evidence_ids != raw_evidence_ids:
            changes.append(
                f"criterion_results[{criterion_id}].evidence_ids deduplicated"
            )
        # A finding's valid evidence reference is also criterion evidence. The
        # model may omit the parent reference, so close the relation here in a
        # stable order instead of sending a representational mismatch to the
        # correction turn.
        for finding in _rows(row.get("findings")):
            for evidence_id in _unique_strings(finding.get("evidence_ids")):
                if evidence_id in criterion_catalog and evidence_id not in requested_evidence_ids:
                    requested_evidence_ids.append(evidence_id)
                    changes.append(
                        f"criterion_results[{criterion_id}].evidence_ids closed over "
                        f"finding evidence {evidence_id}"
                    )
        unknown_evidence = sorted(
            set(requested_evidence_ids) - set(criterion_catalog)
        )
        if unknown_evidence:
            errors.append(TypedError(
                "CRITERION_EVIDENCE_UNKNOWN",
                f"$.criterion_results[{criterion_id}].evidence_ids",
                entity_type="criterion", entity_id=str(criterion_id),
                expected=f"one of {sorted(criterion_catalog)}",
                actual=str(unknown_evidence), repairability=MODEL_CORRECTION,
            ))
        criterion_evidence = [
            {
                key: copy.deepcopy(value)
                for key, value in criterion_catalog[evidence_id].items()
                if key in PUBLISHED_EVIDENCE_FIELDS
            }
            for evidence_id in requested_evidence_ids
            if evidence_id in criterion_catalog
        ]
        for finding_index, finding in enumerate(_rows(row.get("findings"))):
            finding_key = finding.get("key")
            defect_key = owner_by_occurrence.get((str(criterion_id), finding_index))
            claim_id = finding.get("claim_id")
            finding_id = None
            if defect_key is not None and isinstance(criterion_id, str):
                finding_id = semantic_finding_id(
                    func_id=func_id, defect_key=defect_key,
                    criterion_id=criterion_id,
                    claim_id=claim_id if isinstance(claim_id, str) else None,
                )
                if finding_id in canonical_ids:
                    fatal.append(TypedError(
                        "FINDING_ID_COLLISION",
                        f"$.criterion_results[{criterion_id}].findings",
                        entity_type="finding", entity_id=str(finding_key),
                        actual=finding_id, repairability=FATAL_INPUT,
                    ))
                    finding_id = None
                else:
                    canonical_ids.add(finding_id)
            elif isinstance(criterion_id, str):
                # Unowned findings (e.g. the correction-added bookkeeping in
                # job 61cfc52: "SEM-pending-spec-traceability-1") still need
                # canonical ids for the semantic-result schema gate.  The id
                # is pure bookkeeping: derive it from the criterion plus the
                # payload's own finding key — nothing is invented.
                finding_id = semantic_finding_id(
                    func_id=func_id,
                    defect_key=f"unowned:{finding.get('key') or f'index-{finding_index}'}",
                    criterion_id=criterion_id,
                    claim_id=claim_id if isinstance(claim_id, str) else None,
                )
                if finding_id in canonical_ids:
                    fatal.append(TypedError(
                        "FINDING_ID_COLLISION",
                        f"$.criterion_results[{criterion_id}].findings",
                        entity_type="finding", entity_id=str(finding_key),
                        actual=finding_id, repairability=FATAL_INPUT,
                    ))
                    finding_id = None
                else:
                    canonical_ids.add(finding_id)
                    changes.append(
                        f"criterion_results[{criterion_id}]: derived canonical "
                        f"finding id for unowned finding {finding_key}"
                    )
            raw_finding_evidence_ids = _strings(finding.get("evidence_ids"))
            finding_evidence_ids = _unique_strings(finding.get("evidence_ids"))
            if finding_evidence_ids != raw_finding_evidence_ids:
                changes.append(
                    f"criterion_results[{criterion_id}].findings[{finding_key}]."
                    "evidence_ids deduplicated"
                )
            unknown_finding_evidence_ids = [
                evidence_id for evidence_id in finding_evidence_ids
                if evidence_id not in criterion_catalog
            ]
            if unknown_finding_evidence_ids:
                finding_evidence_ids = [
                    evidence_id for evidence_id in finding_evidence_ids
                    if evidence_id in criterion_catalog
                ]
                changes.append(
                    f"criterion_results[{criterion_id}].findings[{finding_key}]."
                    "evidence_ids removed unknown references "
                    f"{unknown_finding_evidence_ids}"
                )
            published_finding = {
                "finding_id": finding_id,
                "criterion_id": criterion_id,
                "severity": FINDING_SEVERITY_TO_PUBLISHED.get(
                    finding.get("severity"), finding.get("severity")
                ),
                "conclusion": conclusion,
                "message": finding.get("message", ""),
                "evidence_ids": finding_evidence_ids,
                "recommendation": finding.get("recommendation"),
            }
            if isinstance(claim_id, str) and claim_id:
                published_finding["claim_id"] = claim_id
            if unknown_finding_evidence_ids:
                recovered_finding_evidence.append({
                    "finding_id": finding_id,
                    "criterion_id": criterion_id,
                    "removed_evidence_ids": unknown_finding_evidence_ids,
                })
            findings.append(published_finding)
            if defect_key:
                findings_by_owner.setdefault(defect_key, []).append(published_finding)
        raw_claim_ids = _strings(row.get("claim_ids"))
        claim_ids = _unique_strings(row.get("claim_ids"))
        if claim_ids != raw_claim_ids:
            changes.append(f"criterion_results[{criterion_id}].claim_ids deduplicated")
        # Auto-fix forbidden conclusion when a required conclusion exists
        context_constraints = context_row.get("constraints", {})
        forbidden = context_constraints.get("forbidden_conclusions", [])
        required_conclusion = context_constraints.get("required_conclusion_when_no_adverse")
        if conclusion in forbidden and required_conclusion:
            changes.append(
                f"criterion_results[{criterion_id}].conclusion: "
                f"{conclusion} is forbidden, auto-corrected to {required_conclusion}"
            )
            conclusion = required_conclusion
            for finding in findings:
                finding["conclusion"] = conclusion
        conclusion_basis = policy_judgment.get(criterion_id, {})
        policy_derived = False
        if criterion_id in OUTCOME_POLICY_BASIS_CRITERIA and policy_basis_valid:
            derived_conclusion = K.expected_policy_conclusion(
                conclusion_basis.get("content_status"),
                conclusion_basis.get("evidence_status"),
                conclusion_basis.get("conflict_scope"),
            )
            if derived_conclusion is not None:
                policy_derived = True
                if conclusion != derived_conclusion:
                    changes.append(
                        f"criterion_results[{criterion_id}].conclusion derived from "
                        "outcome_policy_bases"
                    )
                conclusion = derived_conclusion
                for finding in findings:
                    finding["conclusion"] = conclusion
        # The aggregation context is the safety contract for constrained
        # criteria. Apply its required fallback after policy derivation so a
        # generic PARTIALLY_SUPPORTED policy result cannot override a mandated
        # NOT_VERIFIABLE conclusion.
        if required_conclusion and conclusion != required_conclusion:
            changes.append(
                f"criterion_results[{criterion_id}].conclusion: context requires "
                f"{required_conclusion}, auto-corrected from {conclusion}"
            )
            conclusion = required_conclusion
            for finding in findings:
                finding["conclusion"] = conclusion
        criterion_result = {
            "criterion_id": criterion_id,
            "dimension_id": template_row.get("dimension_id"),
            "conclusion": conclusion,
            "applicability": row.get("applicability", template_row.get("applicability")),
            "reason": reason,
            "evidence": criterion_evidence,
            "claim_ids": claim_ids,
            "findings": findings,
        }
        if isinstance(applicability_reason, str) and applicability_reason.strip():
            criterion_result["applicability_reason"] = applicability_reason
        missing_evidence = row.get("missing_evidence")
        if (
            conclusion == K.NOT_VERIFIABLE
            and not str(missing_evidence or "").strip()
        ):
            # Recover missing_evidence from policy reason (policy-derived cases)
            # or supply a safe fallback for any NOT_VERIFIABLE result that lacks
            # the required field, including model-generated None values.
            if policy_derived:
                policy_reason = conclusion_basis.get("reason")
                if isinstance(policy_reason, str) and policy_reason.strip():
                    missing_evidence = policy_reason.strip()
                    source = "outcome_policy_bases.reason"
                else:
                    missing_evidence = (
                        "Required evidence is unavailable for this criterion; "
                        "the result is not verifiable."
                    )
                    source = "service_safe_fallback"
            else:
                # Model set conclusion to NOT_VERIFIABLE but left missing_evidence
                # as null or empty; supply a safe fallback so assemble validation
                # does not fail on a required-field check.
                missing_evidence = (
                    "Required evidence is unavailable for this criterion; "
                    "the result is not verifiable."
                )
                source = "service_safe_fallback_non_policy"
            recovered_missing_evidence.append({
                "criterion_id": criterion_id,
                "source": source,
            })
            changes.append(
                f"criterion_results[{criterion_id}].missing_evidence "
                f"recovered from {source}"
            )
        if isinstance(missing_evidence, str) and missing_evidence.strip():
            criterion_result["missing_evidence"] = missing_evidence
        criterion_results.append(criterion_result)
        if findings:
            changes.append(
                f"criterion_results[{criterion_id}]: canonical finding IDs assigned"
            )
    extra = sorted(set(judgment_by_criterion) - set(template_results))
    if extra:
        changes.append(f"criterion_results: dropped unexpected criteria: {extra}")

    ownership_template_by_defect: dict[str, dict[str, Any]] = {}
    ownership_order: list[str] = []
    for record in ownership_rows:
        defect_key = _normalize_defect_key(record.get("defect_key")) or ""
        if (
            not defect_key
            or defect_key in reserved_model_defect_keys
            or defect_key in ownership_template_by_defect
        ):
            continue
        ownership_template_by_defect[defect_key] = record
        ownership_order.append(defect_key)
    for defect_key in findings_by_owner:
        if defect_key not in ownership_template_by_defect:
            ownership_order.append(defect_key)

    defect_ownership: list[dict[str, Any]] = []
    for defect_key in ownership_order:
        owned = findings_by_owner.get(defect_key, [])
        if not owned:
            changes.append(
                f"defect_ownership[{defect_key}]: dropped empty ownership row"
            )
            continue
        record = ownership_template_by_defect.get(defect_key, {})
        primary = record.get("primary_criterion_id")
        if is_service_ownership_defect_key(defect_key):
            primary = owned[0].get("criterion_id")
        finding_ids = [
            finding["finding_id"] for finding in owned
            if finding.get("finding_id")
        ]
        expected_secondary = sorted({
            finding["criterion_id"] for finding in owned
            if isinstance(finding.get("criterion_id"), str)
            and finding["criterion_id"] != primary
        })
        defect_ownership.append({
            "defect_key": defect_key,
            "primary_criterion_id": primary,
            "finding_ids": finding_ids,
            "secondary_criterion_ids": expected_secondary,
            "rationale": (
                "Service-generated fallback owner after the bounded model "
                "correction could not establish a unique observation-backed "
                "defect owner."
                if is_service_ownership_defect_key(defect_key)
                else record.get("rationale", "")
            ),
        })
        changes.append(f"defect_ownership[{defect_key}]: secondary criteria derived")

    outcome_policy_bases = copy.deepcopy(policy_rows)

    contradiction_bases = copy.deepcopy(judgment.get("contradiction_bases") or [])
    for basis in contradiction_bases:
        raw_pdk = basis.get("primary_defect_key")
        norm_pdk = _normalize_defect_key(raw_pdk)
        if norm_pdk and norm_pdk != raw_pdk:
            basis["primary_defect_key"] = norm_pdk
            changes.append(
                f"contradiction_basis: canonicalized primary_defect_key "
                f"{raw_pdk!r} -> {norm_pdk!r}"
            )

    # 0.2.1 history disposition (design D5): transport-only passthrough. The
    # rows ride the validated aggregation document for the service-side
    # validator, the publish sidecar and the projector's ledger merge; the
    # frozen semantic-result shape (assemble_semantic_result) never copies it.
    history_dispositions = [
        copy.deepcopy(row)
        for row in (judgment.get("history_dispositions") or [])
        if isinstance(row, dict)
    ]

    raw_notes = judgment.get("notes")
    notes = [
        copy.deepcopy(note)
        for note in (raw_notes if isinstance(raw_notes, list) else [])
        if not (
            isinstance(note, str)
            and note.startswith((
                FINDING_EVIDENCE_WARNING_PREFIX,
                NV_MISSING_EVIDENCE_WARNING_PREFIX,
                OWNERSHIP_CRITICALITY_WARNING_PREFIX,
            ))
        )
    ]
    if recovered_finding_evidence:
        notes.append(
            FINDING_EVIDENCE_WARNING_PREFIX
            + json.dumps(
                {"findings": recovered_finding_evidence},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    if recovered_missing_evidence:
        notes.append(
            NV_MISSING_EVIDENCE_WARNING_PREFIX
            + json.dumps(
                {"criteria": recovered_missing_evidence},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    if recovered_duplicate_owners:
        notes.append(
            OWNERSHIP_CRITICALITY_WARNING_PREFIX
            + json.dumps(
                {"resolved_duplicate_owners": recovered_duplicate_owners},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )

    published = copy.deepcopy(template)
    published.update({
        "status": "complete",
        "source_observation_ids": list(source_observation_ids),
        "cross_feat_contracts_reviewed": judgment.get("cross_feat_contracts_reviewed"),
        "contradiction_bases": contradiction_bases,
        "defect_ownership": defect_ownership,
        "outcome_policy_bases": outcome_policy_bases,
        "criterion_results": criterion_results,
        "history_dispositions": history_dispositions,
        "notes": notes,
    })
    if fatal:
        return NormalizationResult(
            document=None, changes=changes, errors=errors, fatal=fatal,
            evidence_catalog=inherited_catalog,
        )
    if errors:
        # Non-fatal normalization errors must not starve the kernel gate
        # (issue #106, job af50dc4e): one evidence-reference typo used to
        # discard the document, so the first-pass typed validation never ran
        # and unrelated violations (e.g. conclusions forbidden by the
        # mapping constraints) reached the assemble gate unseen.  Return the
        # deterministic document alongside the errors so the flow's first
        # pass collects the complete violation set; the raw payload remains
        # the correction patch base and this document is still never
        # published directly from here.
        return NormalizationResult(
            document=published,
            changes=changes, errors=errors,
            evidence_catalog=inherited_catalog,
        )
    return NormalizationResult(
        document=published, changes=changes, evidence_catalog=inherited_catalog,
    )


def assemble_semantic_result(
    semantic_template: dict[str, Any], aggregation: dict[str, Any]
) -> dict[str, Any]:
    """Assemble the final semantic-result document (published shape)."""
    candidate = copy.deepcopy(semantic_template)
    results = copy.deepcopy(aggregation["criterion_results"])
    candidate["criterion_results"] = results
    candidate["coverage"] = {
        "expected_criteria": len(results),
        "evaluated_criteria": len(results),
        "applicable_criteria": sum(
            item.get("applicability") == "APPLICABLE" for item in results
        ),
        "not_applicable_criteria": sum(
            item.get("conclusion") == "NOT_APPLICABLE" for item in results
        ),
        "not_verifiable_criteria": sum(
            item.get("conclusion") == "NOT_VERIFIABLE" for item in results
        ),
    }
    notes = list(candidate.get("execution", {}).get("notes", []))
    notes.append(
        "Staged execution: Feature and Function-global observations were "
        "checkpointed before final aggregation."
    )
    candidate["execution"] = {
        "static_complete": True,
        "evidence_complete": True,
        "semantic_complete": True,
        "notes": notes,
    }
    return candidate
