"""Deterministic Observation correction and JSON Patch support.

Correction is deliberately split into two paths:

* safe structural/ownership repairs are applied by the service without a
  model call; and
* evidence or semantic errors are sent to the executor as a bounded JSON Patch
  turn.

Patches target the already-normalized published candidate.  The service owns
  patch application and validation; the executor never replaces the complete
  staged document during a correction turn.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Iterable

from spec_eval.kernel import contracts as K
from spec_eval.kernel.errors import (
    FATAL_INPUT,
    MODEL_CORRECTION,
    SERVICE_NORMALIZATION,
    TypedError,
    repairability_of,
)
from spec_eval.kernel.normalize import DEFECT_KEY, strip_dangling_finding_evidence


_OBSERVATION_SET_FIELDS = frozenset({"criterion_ids", "check_ids", "claim_ids"})
_CLAIM_SET_FIELDS = frozenset({"criterion_ids", "evidence_ids", "defect_keys"})
_UNIT_SET_FIELDS = frozenset({"evidence_ids"})
_PUBLISHED_FINDING_SEVERITIES = ("Info", "Minor", "Major", "Critical")


def error_repairability(error: TypedError | dict[str, Any]) -> str:
    """Return the Kernel-owned routing class; unknown codes fail closed."""
    code = error.code if isinstance(error, TypedError) else error.get("code")
    try:
        return repairability_of(str(code))
    except ValueError:
        return FATAL_INPUT


def is_deterministic_error(error: TypedError | dict[str, Any]) -> bool:
    return error_repairability(error) == SERVICE_NORMALIZATION


def is_model_correction_error(error: TypedError | dict[str, Any]) -> bool:
    return error_repairability(error) == MODEL_CORRECTION


def is_fatal_error(error: TypedError | dict[str, Any]) -> bool:
    return error_repairability(error) == FATAL_INPUT


def _rows(value: Any) -> list[dict[str, Any]]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _strings(value: Any) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _canonical_outcome(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = re.sub(r"[^A-Za-z]+", "_", value.strip()).upper().strip("_")
    return normalized if normalized in K.LOCAL_OUTCOMES else None


def _backfilled_defect_key(row: dict[str, Any], index: int) -> str:
    """Return a deterministic service key for one unnamed observation defect.

    Unique per observation row so two unnamed defects never merge; the row's
    own fact/evidence fields carry the semantics.  The ``service.`` prefix is
    deliberately avoided — it is reserved for aggregation ownership fallbacks
    and is rejected as SERVICE_DEFECT_KEY_RESERVED in model-authored keys.
    """
    raw = str(row.get("observation_id") or f"index-{index + 1}")
    slug = re.sub(r"[^a-z0-9._-]+", "-", raw.lower()).strip("-")
    return f"unresolved-observation-{slug or index + 1}"


def _path_index(path: str, collection: str) -> int | None:
    match = re.search(rf"{re.escape(collection)}\[(\d+)\]", path)
    return int(match.group(1)) if match else None


def _claim_owned_defects(document: dict[str, Any], claim_id: str) -> set[str]:
    result: set[str] = set()
    for row in _rows(document.get("observations")):
        if claim_id in (row.get("claim_ids") or []):
            key = row.get("defect_key")
            if isinstance(key, str) and key:
                result.add(key)
    return result


def _finding_by_identity(
    document: dict[str, Any], identity: str,
) -> tuple[int, int, dict[str, Any]] | None:
    for criterion_index, criterion in enumerate(_rows(document.get("criterion_results"))):
        for finding_index, finding in enumerate(_rows(criterion.get("findings"))):
            if identity in {finding.get("finding_id"), finding.get("key")}:
                return criterion_index, finding_index, finding
    return None


def _severity_floor(expected: str) -> str | None:
    match = re.search(r"severity\s*>=\s*(Info|Minor|Major|Critical)", expected)
    return match.group(1) if match else None


def _deduplicate_string_field(row: dict[str, Any], field: str) -> bool:
    values = row.get(field)
    if not isinstance(values, list) or any(
        not isinstance(value, str) or not value for value in values
    ):
        return False
    unique_values = list(dict.fromkeys(values))
    if unique_values == values:
        return False
    row[field] = unique_values
    return True


def evidence_catalog_map(
    raw: Any,
) -> dict[str, dict[str, Any]]:
    """Normalize an evidence catalog (list or id-keyed dict) to id → row."""
    if isinstance(raw, dict):
        return {
            evidence_id: row for evidence_id, row in raw.items()
            if isinstance(row, dict) and isinstance(row.get("evidence_id"), str)
        }
    if isinstance(raw, list):
        return {
            row["evidence_id"]: row for row in raw
            if isinstance(row, dict) and isinstance(row.get("evidence_id"), str)
        }
    return {}


def apply_deterministic_correction(
    document: dict[str, Any],
    errors: Iterable[TypedError | dict[str, Any]],
    *,
    evidence_catalog: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str], list[TypedError]]:
    """Apply only safe structural repairs and return unresolved errors.

    A defect key is mapped only when the Claim's Observation ownership yields
    one unambiguous key.  Missing observation defect fields on adverse
    outcomes are backfilled from the observation's own identity and declared
    criteria (issue #97) so the SERVICE_NORMALIZATION contract — fix silently
    and re-validate, no executor call — actually holds.  Malformed criterion
    evidence rows are stripped (issue #99) so they never reach the final
    schema gate; an emptied criterion falls through to the registered
    EVIDENCE_REQUIRED_MISSING handling.  No semantic conclusion, reason,
    evidence or source assertion is inferred here.
    """
    corrected = copy.deepcopy(document)
    changes: list[str] = []
    unresolved: list[TypedError] = []

    # EVIDENCE_ROW_INVALID rows are stripped as a group before the per-error
    # loop: the errors carry numeric indexes into shared evidence arrays, so
    # every pointer is resolved against the unmodified document and removals
    # are applied in descending index order (issue #99).
    resolved_rows: list[tuple[TypedError, str]] = []
    for raw_error in errors:
        error = raw_error if isinstance(raw_error, TypedError) else TypedError.from_dict(raw_error)
        if error.code != "EVIDENCE_ROW_INVALID":
            continue
        try:
            pointer = resolve_typed_error_json_path(corrected, error)
        except (ValueError, KeyError, TypeError, IndexError):
            unresolved.append(error)
            continue
        resolved_rows.append((error, pointer))

    def _row_removal_order(item: tuple[TypedError, str]) -> tuple[str, int]:
        tokens = _decode_pointer(item[1])
        try:
            return ("/".join(tokens[:-1]), -int(tokens[-1]))
        except ValueError:
            return ("/".join(tokens), 0)

    removed_evidence_rows = False
    for _error, pointer in sorted(resolved_rows, key=_row_removal_order):
        tokens = _decode_pointer(pointer)
        parent: Any = corrected
        try:
            for token in tokens[:-1]:
                parent = parent[int(token)] if isinstance(parent, list) else parent[token]
            index = int(tokens[-1])
            if not isinstance(parent, list) or index < 0 or index >= len(parent):
                raise ValueError(pointer)
            row = parent[index]
            # Lossless repair first (issue #108, job 2e235c60): a row whose
            # evidence_id exists in the canonical catalog — e.g. a hash
            # transcription slip — is replaced with the catalog row instead
            # of being stripped.
            catalog_row = None
            if evidence_catalog and isinstance(row, dict):
                candidate_row = evidence_catalog.get(row.get("evidence_id"))
                if (
                    isinstance(candidate_row, dict)
                    and candidate_row.get("evidence_id") == row.get("evidence_id")
                ):
                    catalog_row = candidate_row
            if catalog_row is not None:
                parent[index] = copy.deepcopy(catalog_row)
                changes.append(
                    f"{'/'.join(tokens[:-1])}[{index}]: evidence row repaired "
                    "from catalog"
                )
                continue
            del parent[index]
            removed_evidence_rows = True
        except (TypeError, KeyError, ValueError, IndexError):
            unresolved.append(_error)
            continue
        changes.append(
            f"{'/'.join(tokens[:-1])}: stripped malformed evidence row"
        )

    if removed_evidence_rows:
        # Stripping an evidence row can orphan the findings that cited it;
        # reconcile immediately so the dangling references never reach the
        # assemble gate (issue #108 — the #104 reconciliation ran before the
        # strip and could not see these).
        changes.extend(strip_dangling_finding_evidence(corrected))

    for raw_error in errors:
        error = raw_error if isinstance(raw_error, TypedError) else TypedError.from_dict(raw_error)
        if not is_deterministic_error(error):
            continue
        if error.code == "EVIDENCE_ROW_INVALID":
            continue  # handled by the group pre-pass above

        if error.code == "SEVERITY_BELOW_FLOOR":
            located = _finding_by_identity(corrected, error.entity_id)
            floor = _severity_floor(error.expected)
            if located is None or floor is None:
                unresolved.append(error)
                continue
            criterion_index, finding_index, finding = located
            actual = finding.get("severity")
            if (
                actual not in _PUBLISHED_FINDING_SEVERITIES
                or _PUBLISHED_FINDING_SEVERITIES.index(actual)
                >= _PUBLISHED_FINDING_SEVERITIES.index(floor)
            ):
                unresolved.append(error)
                continue
            finding["severity"] = floor
            changes.append(
                f"criterion_results[{criterion_index}].findings[{finding_index}]."
                f"severity raised to {floor}"
            )
            continue

        if error.code == "CLAIM_OUTCOME_INVALID":
            index = _path_index(error.path, "claim_reviews")
            rows = _rows(corrected.get("claim_reviews"))
            canonical = _canonical_outcome(rows[index].get("local_outcome")) if index is not None and index < len(rows) else None
            if canonical is None:
                unresolved.append(error)
            else:
                rows[index]["local_outcome"] = canonical
                changes.append(f"claim_reviews[{index}].local_outcome canonicalized")
            continue

        if error.code == "OBSERVATION_OUTCOME_INVALID":
            # Mirror of the claim handler (issue #111): invented enum values
            # that normalize to a legal local_outcome / breadth are fixed;
            # semantic inventions (e.g. "PARTIAL") stay with the bounded
            # Correction turn, whose contract discloses the value domain.
            index = _path_index(error.path, "observations")
            rows = _rows(corrected.get("observations"))
            if index is None or index >= len(rows):
                unresolved.append(error)
                continue
            row = rows[index]
            field = error.path.rsplit(".", 1)[-1]
            raw_value = row.get(field)
            if field == "local_outcome":
                canonical = _canonical_outcome(raw_value)
                if canonical is None:
                    unresolved.append(error)
                else:
                    row["local_outcome"] = canonical
                    changes.append(
                        f"observations[{index}].local_outcome canonicalized"
                    )
            elif field == "breadth":
                normalized = (
                    str(raw_value).strip().lower()
                    if isinstance(raw_value, str) else None
                )
                if normalized in K.BREADTHS and normalized != raw_value:
                    row["breadth"] = normalized
                    changes.append(
                        f"observations[{index}].breadth canonicalized"
                    )
                else:
                    unresolved.append(error)
            else:
                unresolved.append(error)
            continue

        if error.code == "OBSERVATION_FIELD_INVALID":
            field = error.path.rsplit(".", 1)[-1]
            row: dict[str, Any] | None = None
            label: str | None = None
            allowed_fields: frozenset[str] = frozenset()
            if ".unit_reviews[" in error.path:
                allowed_fields = _UNIT_SET_FIELDS
                claim_index = _path_index(error.path, "claim_reviews")
                claim_rows = _rows(corrected.get("claim_reviews"))
                unit_index = _path_index(error.path, "unit_reviews")
                if claim_index is not None and claim_index < len(claim_rows):
                    unit_rows = _rows(claim_rows[claim_index].get("unit_reviews"))
                    if unit_index is not None and unit_index < len(unit_rows):
                        row = unit_rows[unit_index]
                        label = (
                            f"claim_reviews[{claim_index}].unit_reviews[{unit_index}]"
                        )
            elif ".claim_reviews[" in error.path:
                allowed_fields = _CLAIM_SET_FIELDS
                index = _path_index(error.path, "claim_reviews")
                rows = _rows(corrected.get("claim_reviews"))
                if index is not None and index < len(rows):
                    row = rows[index]
                    label = f"claim_reviews[{index}]"
            elif ".observations[" in error.path:
                allowed_fields = _OBSERVATION_SET_FIELDS
                index = _path_index(error.path, "observations")
                rows = _rows(corrected.get("observations"))
                if index is not None and index < len(rows):
                    row = rows[index]
                    label = f"observations[{index}]"
            if (
                field not in allowed_fields
                or row is None
                or label is None
                or not _deduplicate_string_field(row, field)
            ):
                unresolved.append(error)
            else:
                changes.append(f"{label}.{field} deduplicated")
            continue

        if error.code == "DEFECT_KEYS_INVALID":
            if ".claim_reviews[" in error.path:
                index = _path_index(error.path, "claim_reviews")
                rows = _rows(corrected.get("claim_reviews"))
                if index is None or index >= len(rows):
                    unresolved.append(error)
                    continue
                if rows[index].get("local_outcome") not in {"CONFLICT", "MISSING"}:
                    rows[index]["defect_keys"] = []
                    changes.append(f"claim_reviews[{index}].defect_keys cleared")
                else:
                    values = [str(value).strip().lower() for value in rows[index].get("defect_keys", []) if isinstance(value, str) and value.strip()]
                    if all(DEFECT_KEY.fullmatch(value) for value in values):
                        rows[index]["defect_keys"] = values
                        changes.append(f"claim_reviews[{index}].defect_keys canonicalized")
                    else:
                        unresolved.append(error)
            elif ".observations[" in error.path:
                index = _path_index(error.path, "observations")
                rows = _rows(corrected.get("observations"))
                if index is None or index >= len(rows):
                    unresolved.append(error)
                    continue
                if rows[index].get("local_outcome") not in {"CONFLICT", "MISSING"}:
                    rows[index]["defect_key"] = None
                    rows[index]["primary_criterion_id"] = None
                    changes.append(f"observations[{index}] defect ownership cleared")
                elif error.path.endswith(".primary_criterion_id"):
                    primary = rows[index].get("primary_criterion_id")
                    criterion_ids = rows[index].get("criterion_ids")
                    if not isinstance(criterion_ids, list):
                        unresolved.append(error)
                    elif isinstance(primary, str) and primary:
                        if primary not in criterion_ids:
                            criterion_ids.append(primary)
                            changes.append(
                                f"observations[{index}].criterion_ids added primary criterion"
                            )
                        else:
                            unresolved.append(error)
                    elif criterion_ids:
                        # Service-owned backfill (issue #97): the observation's
                        # own declared criteria are the deterministic source;
                        # aggregation reconciles the final primary (issue #53).
                        rows[index]["primary_criterion_id"] = criterion_ids[0]
                        changes.append(
                            f"observations[{index}].primary_criterion_id "
                            f"backfilled from criterion_ids ({criterion_ids[0]})"
                        )
                    else:
                        unresolved.append(error)
                else:
                    key = rows[index].get("defect_key")
                    if (
                        isinstance(key, str) and key.strip()
                        and DEFECT_KEY.fullmatch(key.strip().lower())
                    ):
                        rows[index]["defect_key"] = key.strip().lower()
                        changes.append(f"observations[{index}].defect_key canonicalized")
                    elif not isinstance(key, str) or not key.strip():
                        backfilled = _backfilled_defect_key(rows[index], index)
                        rows[index]["defect_key"] = backfilled
                        changes.append(
                            f"observations[{index}].defect_key backfilled "
                            f"({backfilled})"
                        )
                    else:
                        unresolved.append(error)
            else:
                unresolved.append(error)
            continue

        if error.code == "DEFECT_PRIMARY_MISSING":
            index = _path_index(error.path, "defect_ownership")
            rows = _rows(corrected.get("defect_ownership"))
            if index is None or index >= len(rows):
                unresolved.append(error)
                continue
            row = rows[index]
            owned_ids = set(_strings(row.get("finding_ids")))
            derived: set[str] = set()
            for result in _rows(corrected.get("criterion_results")):
                criterion_id = result.get("criterion_id")
                if not isinstance(criterion_id, str) or not criterion_id:
                    continue
                for finding in _rows(result.get("findings")):
                    identity = {finding.get("finding_id"), finding.get("key")}
                    if owned_ids & identity:
                        derived.add(criterion_id)
                        break
            if len(derived) == 1:
                # Mirrors the aggregation normalizer's service-fallback owner
                # derivation (normalize.py): the primary is the criterion that
                # owns the defect's findings (issue #100).
                row["primary_criterion_id"] = next(iter(derived))
                changes.append(
                    f"defect_ownership[{index}].primary_criterion_id backfilled "
                    f"from owned findings ({row['primary_criterion_id']})"
                )
            else:
                # Zero or several owning criteria: a semantic choice the
                # bounded model turn makes (folded via the service-error
                # reclassification in the correction flow).
                unresolved.append(error)
            continue

        if error.code not in {"DEFECT_KEY_UNDEFINED", "DEFECT_KEYS_REQUIRED"}:
            # Structural field/mapping errors without a safe canonical repair
            # are terminal service errors; they are never delegated to a
            # semantic model correction.
            unresolved.append(error)
            continue

        # DEFECT_KEY_UNDEFINED / DEFECT_KEYS_REQUIRED: bind a Claim to its
        # owning Observation only when the relationship has exactly one
        # possible defect key (issue #101 adds the missing-ownership half).
        index = _path_index(error.path, "claim_reviews")
        rows = _rows(corrected.get("claim_reviews"))
        if index is None or index >= len(rows):
            unresolved.append(error)
            continue
        claim_id = rows[index].get("claim_id")
        candidates = _claim_owned_defects(corrected, str(claim_id))
        if len(candidates) != 1:
            unresolved.append(error)
            continue
        rows[index]["defect_keys"] = [next(iter(candidates))]
        changes.append(f"claim_reviews[{index}].defect_keys mapped to owning observation")

    return corrected, changes, unresolved


def _decode_pointer(path: str) -> list[str]:
    if path == "":
        return []
    if not path.startswith("/"):
        raise ValueError("JSON Patch path must be an absolute JSON Pointer")
    return [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]


def _index_or_key(token: str, parent: Any, *, allow_append: bool = False) -> int | str:
    if isinstance(parent, list):
        if token == "-" and allow_append:
            return len(parent)
        try:
            index = int(token)
        except ValueError as exc:
            raise ValueError(f"array JSON Pointer token is not an index: {token}") from exc
        if index < 0 or index > len(parent):
            raise ValueError(f"array JSON Pointer index out of range: {token}")
        return index
    if isinstance(parent, dict):
        return token
    raise ValueError("JSON Patch parent is not an object or array")


def apply_json_patch(document: dict[str, Any], patches: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Apply a small RFC-6902 subset (add/remove/replace) to a copy."""
    result = copy.deepcopy(document)
    for patch in patches:
        if not isinstance(patch, dict):
            raise ValueError("patch entry must be an object")
        operation = patch.get("op")
        path = patch.get("path")
        if operation not in {"add", "remove", "replace"} or not isinstance(path, str):
            raise ValueError("patch requires op in add/remove/replace and a path")
        raw_value = patch.get("value")
        if isinstance(raw_value, str):
            try:
                patch_value = json.loads(raw_value)
            except json.JSONDecodeError:
                # Older correction contracts transport every value as a
                # string, but a plain scalar string (for example
                # ``"Critical"``) is already a valid RFC-6902 value and is
                # not itself a JSON document. Preserve it when the legacy
                # decoding attempt does not apply.
                patch_value = raw_value
        else:
            # Native values are accepted by the service helper for unit tests
            # and internal callers; executor transport remains string-only.
            patch_value = raw_value
        tokens = _decode_pointer(path)
        if not tokens:
            if operation == "remove":
                raise ValueError("cannot remove the document root")
            value = patch_value
            if not isinstance(value, dict):
                raise ValueError("document root replacement must be an object")
            result = copy.deepcopy(value)
            continue
        parent: Any = result
        for token in tokens[:-1]:
            if isinstance(parent, list):
                parent = parent[int(token)]
            elif isinstance(parent, dict) and token in parent:
                parent = parent[token]
            else:
                raise ValueError(f"JSON Patch parent does not exist: {path}")
        token = tokens[-1]
        if isinstance(parent, list):
            index = _index_or_key(token, parent, allow_append=operation == "add")
            assert isinstance(index, int)
            if operation == "add":
                parent.insert(index, copy.deepcopy(patch_value))
            elif operation == "replace":
                if index >= len(parent):
                    raise ValueError(f"JSON Patch replace index out of range: {path}")
                parent[index] = copy.deepcopy(patch_value)
            else:
                if index >= len(parent):
                    raise ValueError(f"JSON Patch remove index out of range: {path}")
                parent.pop(index)
        elif isinstance(parent, dict):
            if operation == "add" or operation == "replace":
                if operation == "replace" and token not in parent:
                    raise ValueError(f"JSON Patch replace key does not exist: {path}")
                parent[token] = copy.deepcopy(patch_value)
            else:
                if token not in parent:
                    raise ValueError(f"JSON Patch remove key does not exist: {path}")
                del parent[token]
        else:
            raise ValueError(f"JSON Patch parent is not patchable: {path}")
    return result


def validate_patch_evidence_refs(
    patches: Iterable[dict[str, Any]],
    candidate_document: dict[str, Any],
    *,
    allowed_evidence_ids: set[str] | None = None,
) -> list[str]:
    """Reject correction patches that reference undeclared evidence.

    The bounded Correction turn must not fabricate inspection evidence
    (issue #88: a correction asked to fix NV_INSPECTION_EVIDENCE_MISSING
    invented ``EV-R1`` / ``EV-R2`` references).  Any patch that appends to
    or replaces an evidence reference array may only cite evidence the
    candidate already defines — declaration keys for raw-payload candidates,
    ``EV-*`` rows hosted by observations for published candidates, rows
    hosted by ``criterion_results`` for aggregation candidates — or ids on
    the correction flow's own menu via ``allowed_evidence_ids`` (the
    aggregation correction context's evidence_catalog: the candidate's
    criterion evidence arrays are often empty precisely because the judgment
    is being corrected for evidence selection, so the menu — not the
    candidate — is the authoritative source there).  Patches that add a
    declaration (or an evidence row) may introduce one new id, which later
    reference patches in the same batch may then use.
    """
    defined: set[str] = set(allowed_evidence_ids or set())
    for declaration in _rows(candidate_document.get("evidence_declarations")):
        key = declaration.get("key")
        if isinstance(key, str):
            defined.add(key)
    for collection in ("observations", "criterion_results"):
        for entry in _rows(candidate_document.get(collection)):
            for row in _rows(entry.get("evidence")):
                evidence_id = row.get("evidence_id")
                if isinstance(evidence_id, str):
                    defined.add(evidence_id)

    violations: list[str] = []
    for patch in patches:
        if not isinstance(patch, dict) or patch.get("op") == "remove":
            continue
        path = patch.get("path")
        if not isinstance(path, str):
            continue
        raw_value = patch.get("value")
        # Correction contracts transport values as JSON-encoded strings
        # (mirroring apply_json_patch's decoding).
        try:
            value = (
                json.loads(raw_value) if isinstance(raw_value, str) else raw_value
            )
        except json.JSONDecodeError:
            value = raw_value
        if path.endswith("/evidence_declarations/-") or path == "/evidence_declarations":
            added = value if isinstance(value, list) else [value]
            for declaration in added:
                if isinstance(declaration, dict) and isinstance(
                    declaration.get("key"), str
                ):
                    defined.add(declaration["key"])
            continue
        if re.search(r"/evidence/-\d*$", path) or path.endswith("/evidence"):
            added = value if isinstance(value, list) else [value]
            for row in added:
                if isinstance(row, dict) and isinstance(
                    row.get("evidence_id"), str
                ):
                    defined.add(row["evidence_id"])
            continue
        if path.endswith("/evidence_refs") or path.endswith("/evidence_ids"):
            referenced = value if isinstance(value, list) else [value]
            unknown = sorted(
                {
                    item
                    for item in referenced
                    if isinstance(item, str) and item not in defined
                }
            )
            if unknown:
                violations.append(
                    f"{path}: references undeclared evidence {unknown}; "
                    f"declare the evidence first (defined: {sorted(defined)})"
                )
    return violations


def typed_error_json_path(path: str) -> str:
    """Convert a validator path to a diagnostic JSON Pointer-like path.

    Validator paths may use semantic list selectors such as
    ``criterion_results[CRITERION-ID]`` or ``findings[]``.  Those selectors
    are useful in errors and prompts, but are not executable RFC-6901 array
    indices.  Use :func:`resolve_typed_error_json_path` before exposing a path
    as a Correction ``allowed_path``.
    """
    value = path
    for prefix in ("observation.", "aggregation."):
        if value.startswith(prefix):
            value = value[len(prefix):]
            break
    if value.startswith("$."):
        value = value[2:]
    elif value.startswith("$"):
        value = value[1:]
    value = re.sub(r"\.([A-Za-z_][A-Za-z0-9_-]*)", r"/\1", value)
    # Validator paths use both numeric list indices and string keys such as
    # criterion_results[FUNCTION-FEAT-COVERAGE]. Convert either form to a
    # JSON Pointer token and escape RFC-6901 special characters.
    value = re.sub(r"\[([^\]]+)\]", r"/\1", value)
    if not value.startswith("/"):
        value = "/" + value
    return "/".join(
        token.replace("~", "~0").replace("/", "~1")
        for token in value.split("/")
    )


_LIST_IDENTITY_FIELDS: dict[str, tuple[str, ...]] = {
    "criterion_results": ("criterion_id",),
    "findings": ("finding_id", "key"),
}


def _encode_pointer(tokens: Iterable[str]) -> str:
    return "/" + "/".join(
        token.replace("~", "~0").replace("/", "~1")
        for token in tokens
    )


def _identity_index(
    rows: list[Any], *, collection: str, selector: str,
) -> int:
    fields = _LIST_IDENTITY_FIELDS.get(collection)
    if not fields:
        raise ValueError(
            f"validator path uses a named selector for unsupported list {collection!r}"
        )
    matches = [
        index
        for index, row in enumerate(rows)
        if isinstance(row, dict)
        and any(row.get(field) == selector for field in fields)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"validator path cannot uniquely locate {collection}[{selector}]: "
            f"matched {len(matches)} rows"
        )
    return matches[0]


def resolve_typed_error_json_path(
    document: dict[str, Any], error: TypedError | dict[str, Any],
) -> str:
    """Resolve one validator path to an executable RFC-6901 JSON Pointer.

    Named selectors are resolved against the immutable Correction candidate.
    Empty selectors such as ``findings[]`` use the typed error ``entity_id``.
    Resolution is fail-closed: a missing, duplicate, or unsupported identity
    never reaches the model as an ambiguous ``allowed_path``.
    """
    typed = error if isinstance(error, TypedError) else TypedError.from_dict(error)
    tokens = _decode_pointer(typed_error_json_path(typed.path))
    resolved: list[str] = []
    parent: Any = document
    collection = ""

    for position, raw_token in enumerate(tokens):
        last = position == len(tokens) - 1
        if isinstance(parent, dict):
            wildcard_collection = (
                raw_token[:-2]
                if raw_token.endswith("[]")
                else ""
            )
            token = wildcard_collection or raw_token
            resolved.append(token)
            if last:
                break
            if token not in parent:
                raise ValueError(
                    f"validator path parent does not exist: {typed.path}"
                )
            parent = parent[token]
            collection = token
            if wildcard_collection:
                if not isinstance(parent, list):
                    raise ValueError(
                        f"validator path wildcard is not a list: {typed.path}"
                    )
                if not typed.entity_id:
                    raise ValueError(
                        f"validator path wildcard requires entity_id: {typed.path}"
                    )
                index = _identity_index(
                    parent, collection=collection, selector=typed.entity_id,
                )
                resolved.append(str(index))
                parent = parent[index]
            continue

        if isinstance(parent, list):
            if raw_token.isdigit():
                index = int(raw_token)
                if index < 0 or index >= len(parent):
                    raise ValueError(
                        f"validator path array index out of range: {typed.path}"
                    )
            else:
                selector = raw_token or typed.entity_id
                if not selector:
                    raise ValueError(
                        f"validator path list selector is empty: {typed.path}"
                    )
                index = _identity_index(
                    parent, collection=collection, selector=selector,
                )
            resolved.append(str(index))
            if not last:
                parent = parent[index]
            continue

        raise ValueError(f"validator path is not traversable: {typed.path}")

    return _encode_pointer(resolved) if resolved else ""


def resolve_typed_error_json_paths(
    document: dict[str, Any], error: TypedError | dict[str, Any],
) -> list[str]:
    """Resolve every coordinated Correction path for one typed error.

    Duplicate provisional Finding keys are a cross-document correlation error:
    correcting only one ``key`` or only the ownership list leaves the payload
    invalid.  Expose all duplicate key fields and every referencing
    ``finding_keys`` list in the same bounded patch turn.
    """
    typed = error if isinstance(error, TypedError) else TypedError.from_dict(error)

    if typed.code in {
        "MAPPING_CONCLUSION_FORBIDDEN",
        "MAPPING_NV_REQUIRED",
        "NOT_APPLICABLE_FORBIDDEN",
    }:
        # The validator path targets the Criterion row; the repairable field
        # is its conclusion (issue #106).  Expose the row plus the conclusion
        # field so the bounded turn can align the conclusion with the
        # mapping constraints.
        primary_path = resolve_typed_error_json_path(document, typed)
        return list(dict.fromkeys([primary_path, primary_path + "/conclusion"]))

    if typed.code == "CHECK_COVERAGE_INCOMPLETE":
        # The validator path "observation.observations.check_ids" is document-level
        # and does not resolve to a traversable node via the generic resolver.
        # Expose the append token plus every existing entry's check_ids so the
        # model can either extend an existing observation or append a new one.
        paths = ["/observations/-"]
        for index, _ in enumerate(_rows(document.get("observations"))):
            paths.append(f"/observations/{index}/check_ids")
        return paths

    primary_path = resolve_typed_error_json_path(document, typed)

    if typed.code == "CRITERION_EVIDENCE_UNKNOWN":
        tokens = _decode_pointer(primary_path)
        paths = [primary_path]
        if len(tokens) >= 2 and tokens[0] == "criterion_results":
            criterion_index = int(tokens[1])
            criterion_rows = _rows(document.get("criterion_results"))
            if criterion_index < len(criterion_rows):
                for finding_index, finding in enumerate(
                    _rows(criterion_rows[criterion_index].get("findings"))
                ):
                    if isinstance(finding.get("evidence_ids"), list):
                        paths.append(
                            f"/criterion_results/{criterion_index}/findings/"
                            f"{finding_index}/evidence_ids"
                        )
        return paths

    if typed.code == "POLICY_BASIS_INVALID" and typed.entity_id:
        paths = [primary_path]
        for index, basis in enumerate(_rows(document.get("outcome_policy_bases"))):
            if basis.get("criterion_id") == typed.entity_id:
                basis_path = f"/outcome_policy_bases/{index}"
                if basis_path not in paths:
                    paths.append(basis_path)
        for index, criterion in enumerate(_rows(document.get("criterion_results"))):
            if criterion.get("criterion_id") == typed.entity_id:
                paths.extend([
                    f"/criterion_results/{index}/conclusion",
                    f"/criterion_results/{index}/findings",
                ])
        return list(dict.fromkeys(paths))

    if typed.code == "FINDING_CARDINALITY_VIOLATED":
        paths = [primary_path]
        tokens = _decode_pointer(primary_path)
        if len(tokens) >= 2 and tokens[0] == "criterion_results":
            criterion_index = int(tokens[1])
            criterion_rows = _rows(document.get("criterion_results"))
            identities: set[str] = set()
            if criterion_index < len(criterion_rows):
                for finding in _rows(criterion_rows[criterion_index].get("findings")):
                    identities.update(
                        value for value in (
                            finding.get("finding_id"), finding.get("key")
                        ) if isinstance(value, str) and value
                    )
            for owner_index, owner in enumerate(_rows(document.get("defect_ownership"))):
                for field in ("finding_ids", "finding_keys"):
                    if identities.intersection(_strings(owner.get(field))):
                        paths.append(f"/defect_ownership/{owner_index}/{field}")
        return list(dict.fromkeys(paths))

    if typed.code != "FINDING_KEY_DUPLICATE":
        return [primary_path]

    paths: list[str] = []
    for criterion_index, criterion in enumerate(_rows(document.get("criterion_results"))):
        for finding_index, finding in enumerate(_rows(criterion.get("findings"))):
            if finding.get("key") == typed.entity_id:
                paths.append(
                    f"/criterion_results/{criterion_index}/findings/{finding_index}/key"
                )
    for owner_index, owner in enumerate(_rows(document.get("defect_ownership"))):
        if typed.entity_id in _strings(owner.get("finding_keys")):
            paths.append(f"/defect_ownership/{owner_index}/finding_keys")
    if len(paths) < 2:
        raise ValueError(
            f"duplicate Finding key {typed.entity_id!r} could not be located "
            "with its ownership references"
        )
    return paths


def _patch_covers_target(path: str, target: str) -> bool:
    if path == target or path.startswith(target + "/"):
        return True
    if target.endswith("/-"):
        # An append target is also covered by a whole-row add at any index.
        stem = target[:-2]
        remainder = path[len(stem):] if path.startswith(stem) else ""
        return bool(re.fullmatch(r"/\d+", remainder))
    return False


def uncovered_correction_paths(
    document: dict[str, Any],
    errors: Iterable[TypedError | dict[str, Any]],
    patches: Iterable[dict[str, Any]],
) -> list[str]:
    """Return Correction-requested targets no patch in *patches* addresses.

    The bounded Correction turn is asked to fix a listed error set, but the
    model may return patches that ignore part of it (issue #97: two jobs
    received defect-key gaps alongside coverage errors and patched only the
    latter).  The service still applies and revalidates whatever it receives;
    the returned pointers only record the coverage gap for the job events.
    """
    patch_paths = [
        patch["path"] for patch in patches
        if isinstance(patch, dict) and isinstance(patch.get("path"), str)
    ]
    uncovered: list[str] = []
    for raw_error in errors:
        typed = (
            raw_error if isinstance(raw_error, TypedError)
            else TypedError.from_dict(raw_error)
        )
        try:
            targets = resolve_typed_error_json_paths(document, typed)
        except (ValueError, KeyError, TypeError, IndexError):
            continue
        for target in targets:
            if any(_patch_covers_target(path, target) for path in patch_paths):
                continue
            if target not in uncovered:
                uncovered.append(target)
    return uncovered


def validate_patch_scope(
    patches: Iterable[dict[str, Any]],
    *,
    allowed_paths: Iterable[str],
    immutable_paths: Iterable[str],
) -> list[str]:
    """Return patch-scope violations before a patch is applied."""
    allowed = tuple(str(path).rstrip("/") for path in allowed_paths if path)
    immutable = tuple(str(path).rstrip("/") for path in immutable_paths if path)
    violations: list[str] = []
    for patch in patches:
        path = patch.get("path") if isinstance(patch, dict) else None
        if not isinstance(path, str):
            violations.append("patch path is not a string")
            continue
        normalized = path.rstrip("/") or "/"
        if any(
            normalized == prefix
            or normalized.startswith(prefix + "/")
            for prefix in immutable
        ):
            violations.append(f"immutable patch path: {path}")
            continue
        if allowed and not any(
            normalized == prefix
            or normalized.startswith(prefix + "/")
            for prefix in allowed
        ):
            violations.append(f"patch path outside correction scope: {path}")
    return violations


def _allowed_values_entry(
    entry: Any,
) -> tuple[str, set[str]]:
    """Normalize one allowed_values_by_path entry to (field_type, values).

    Entries are ``{"field_type": "scalar"|"list", "values": [...]}``; raw id
    lists are still accepted and treated as list-shaped for compatibility.
    """
    if isinstance(entry, dict):
        field_type = str(entry.get("field_type", "list"))
        values = {
            value for value in entry.get("values", [])
            if isinstance(value, str) and value
        }
        return (field_type if field_type in {"scalar", "list"} else "list",
                values)
    if isinstance(entry, (list, tuple, set)):
        return "list", {value for value in entry if isinstance(value, str)}
    return "list", set()


def validate_patch_values(
    patches: Iterable[dict[str, Any]],
    *,
    allowed_values_by_path: dict[str, Any],
) -> list[str]:
    """Validate enum-constrained patch values before applying a correction.

    The check is shape-aware (issue #100): a scalar contract field such as
    ``defect_ownership[N].primary_criterion_id`` accepts the JSON-encoded id
    string — a one-element array is also accepted and normalized after the
    patch is applied — while list fields require an array of allowed ids.
    Decoding mirrors :func:`apply_json_patch`, including the bare-word
    fallback, so the validator never rejects a value the applier accepts.
    """
    violations: list[str] = []
    allowed = {
        path: _allowed_values_entry(entry)
        for path, entry in (allowed_values_by_path or {}).items()
    }
    for patch in patches:
        path = patch.get("path") if isinstance(patch, dict) else None
        if path not in allowed:
            continue
        field_type, allowed_ids = allowed[path]
        raw_value = patch.get("value")
        if isinstance(raw_value, str):
            try:
                value = json.loads(raw_value)
            except json.JSONDecodeError:
                # The applier preserves bare-word transport strings; the
                # validator must not reject values the applier accepts.
                value = raw_value
        else:
            value = raw_value
        if field_type == "scalar":
            shape_ok = isinstance(value, str) and value in allowed_ids
            if not shape_ok and isinstance(value, list) and len(value) == 1:
                shape_ok = isinstance(value[0], str) and value[0] in allowed_ids
            if not shape_ok:
                violations.append(
                    f"{path}: expected a JSON string naming one of "
                    f"{sorted(allowed_ids)} (a single-element array is also "
                    "accepted)"
                )
            continue
        if not isinstance(value, list) or not value or any(
            not isinstance(item, str) or item not in allowed_ids
            for item in value
        ):
            violations.append(
                f"{path}: expected a JSON array of Criterion ids, "
                f"each one of {sorted(allowed_ids)}"
            )
    return violations


def coerce_allowed_value_shapes(
    document: dict[str, Any],
    allowed_values_by_path: dict[str, Any],
) -> list[str]:
    """Unwrap single-element arrays that scalar contract fields received.

    A scalar field patched with a one-element array passes value validation
    but would violate the field schema's ``type: string``; normalize it right
    after the patch is applied (issue #100).
    """
    changes: list[str] = []
    for path, entry in (allowed_values_by_path or {}).items():
        field_type = (
            entry.get("field_type") if isinstance(entry, dict) else "list"
        )
        if field_type != "scalar":
            continue
        try:
            tokens = _decode_pointer(path)
            parent: Any = document
            for token in tokens[:-1]:
                parent = (
                    parent[int(token)] if isinstance(parent, list)
                    else parent[token]
                )
            leaf = tokens[-1]
            current = (
                parent[leaf] if isinstance(parent, dict) else parent[int(leaf)]
            )
            if (
                isinstance(current, list) and len(current) == 1
                and isinstance(current[0], str)
            ):
                if isinstance(parent, dict):
                    parent[leaf] = current[0]
                else:
                    parent[int(leaf)] = current[0]
                changes.append(f"{path}: unwrapped single-element array")
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return changes
