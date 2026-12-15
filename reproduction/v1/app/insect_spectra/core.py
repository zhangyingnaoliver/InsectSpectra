"""U2 admission, elapsed-time labels, technical-replicate aggregation and fixed QC.

Input adapters supply records carrying their original evidence and, if available,
float64 absorbance on one canonical axis. Nothing here fits a model or estimates
a population-level QC threshold.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import isclose, isfinite
from pathlib import PurePosixPath
import re

import numpy as np


HOURS = {"d": 24.0, "h": 1.0}
SOURCE_LEVELS = {"unknown", "verified_code", "verified_source"}
STATUSES = {"included", "held", "excluded"}
TIME_FIELDS = {"time_value", "time_unit", "time_code", "origin_at", "sampled_at",
               "target", "y", "day", "age", "age_hours", "age_days"}


def _present(value):
    return value is not None and value != ""


def _id(value, field, required=False):
    if not _present(value):
        if required:
            raise ValueError(f"Missing {field}")
        return ""
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"Invalid {field}: expected an exact nonblank text identifier")
    return value


def _finite_number(v):
    if isinstance(v, (bool, np.bool_)):
        raise ValueError("Boolean time value")
    n = float(v)
    if not isfinite(n):
        raise ValueError("Nonfinite time value")
    return n


def _timestamp(value):
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if t.utcoffset() is None:
        raise ValueError("Timestamp lacks time zone")
    return t.astimezone(timezone.utc)


def _time_options(cfg, mode):
    t = dict(cfg.get("time") or {})
    kind = t.get("time_kind", t.get("kind", t.get("input_mode", "elapsed")))
    if kind == "timestamp_pair":
        kind = "elapsed"
    if kind not in ("elapsed", "relative_sampling_day") and mode != "predict_input":
        raise ValueError(f"Unknown time_kind {kind!r}")
    if kind == "elapsed" and t.get("output_unit", "d") not in HOURS:
        raise ValueError("elapsed output_unit must be d or h")
    if kind == "relative_sampling_day":
        lookup = t.get("time_mapping")
        if not isinstance(lookup, dict) or not lookup:
            raise ValueError("Relative sampling days require an explicit time_mapping")
        t["time_mapping"] = {str(k): _finite_number(v) for k, v in lookup.items()}
        if t.get("output_unit", "day_index") != "day_index":
            raise ValueError("Relative sampling day labels use day_index")
    tol = _finite_number(t.get("agreement_tolerance_hours", 1e-8))
    if tol < 0:
        raise ValueError("Time agreement tolerance cannot be negative")
    t.update(time_kind=kind, agreement_tolerance_hours=tol)
    return t


def _resolve_time(meta, t):
    kind = t["time_kind"]
    reported_kind = meta.get("time_kind")
    if reported_kind and reported_kind != kind:
        raise ValueError("TIME_KIND_CONFLICT")
    ref = t.get("time_origin") or t.get("origin") or ""
    origin = meta.get("time_origin") or ref
    if ref and origin != ref:
        raise ValueError("TIME_ORIGIN_CONFLICT")
    value = meta.get("time_value")
    code = meta.get("time_code")
    unit = meta.get("time_unit")
    start, end = meta.get("origin_at"), meta.get("sampled_at")
    if not any(map(_present, (value, code, start, end))):
        return None, "", origin, "missing_label"

    if not origin:
        raise ValueError("TIME_ORIGIN_UNKNOWN")
    if kind == "relative_sampling_day":
        if unit not in (None, "", "day_index") or _present(start) or _present(end):
            raise ValueError("TIME_SCALE_CONFLICT")
        lookup = t["time_mapping"]
        if _present(code) and str(code) not in lookup:
            raise ValueError("UNMAPPED_TIME_CODE")
        if _present(value):
            if str(value) in lookup:
                y = lookup[str(value)]
            else:
                y = _finite_number(value)
                if y not in lookup.values():
                    raise ValueError("UNMAPPED_TIME_VALUE")
            if _present(code) and lookup[str(code)] != y:
                raise ValueError("TIME_CODE_CONFLICT")
        else:
            y = lookup[str(code)]
        return y, "day_index", origin, "available"
    if _present(code) and not _present(value) and not _present(start) and not _present(end):
        raise ValueError("VISIT_CODE_WITHOUT_ELAPSED_TIME")
    hours = None
    if _present(value):
        if unit not in HOURS:
            raise ValueError("UNSUPPORTED_TIME_UNIT")
        hours = _finite_number(value) * HOURS[unit]
    if _present(start) or _present(end):
        if not (_present(start) and _present(end)):
            raise ValueError("INCOMPLETE_TIMESTAMP_PAIR")
        diff = (_timestamp(end) - _timestamp(start)).total_seconds() / 3600.0
        if hours is not None and not isclose(hours, diff, rel_tol=0,
                                             abs_tol=t["agreement_tolerance_hours"]):
            raise ValueError("TIME_STAMP_VALUE_CONFLICT")
        if hours is None:
            hours = diff
    if hours is None:
        raise ValueError("TIME_VALUE_MISSING")
    if not isfinite(hours) or hours < 0:
        raise ValueError("INVALID_ELAPSED_TIME")
    out = t.get("output_unit", "d")
    return hours / HOURS[out], out, origin, "available"


def _repeat_options(cfg, axis):
    r = (cfg.get("qc") or {}).get("repeat")
    if not r:
        return None
    limits = r["band_open"]
    if len(limits) != 2 or not all(isfinite(float(v)) for v in limits) or limits[0] >= limits[1]:
        raise ValueError("Invalid repeat-QC open interval")
    mask = (axis > limits[0]) & (axis < limits[1])
    mc = _finite_number(r["min_pair_correlation"])
    rms = _finite_number(r["max_relative_rms"])
    if not -1 <= mc <= 1 or rms < 0 or np.count_nonzero(mask) < 2:
        raise ValueError("Invalid repeat-QC thresholds or waveband coverage")
    return mask, mc, rms


def _repeat_qc(x, options):
    if options is None:
        return None, None, []
    mask, min_c, max_r = options
    band = x[:, mask]
    mean = band.mean(axis=0, dtype=np.float64)
    den = float(np.sqrt(np.mean(mean ** 2)))
    rel = float(np.sqrt(np.mean((band - mean) ** 2)) / den) if den > 0 else None
    corr = None
    if x.shape[0] > 1:
        with np.errstate(divide="ignore", invalid="ignore"):
            correlations = np.corrcoef(band)
        least = float(np.min(correlations[np.triu_indices(len(band), k=1)]))
        if isfinite(least):
            corr = least
    if rel is not None and not isfinite(rel):
        rel = None
    flags = []
    if corr is None:
        flags.append("REPEAT_CORRELATION_UNAVAILABLE")
    elif corr < min_c:
        flags.append("LOW_REPEAT_CORRELATION")
    if rel is None:
        flags.append("RELATIVE_RMS_UNAVAILABLE")
    elif rel > max_r:
        flags.append("HIGH_RELATIVE_RMS")
    return corr, rel, flags


def _hold(row, why):
    row.update(status="held", reason_code=why)


def _metadata_check(row, meta, t, mode):
    basis = meta.get("group_basis") or "unknown"
    gid = _id(meta.get("group_id"), "group_id")
    row.update(sample_id=_id(meta.get("sample_id"), "sample_id"), group_basis=basis, group_id=gid)
    if basis not in SOURCE_LEVELS or bool(gid) != (basis != "unknown"):
        raise ValueError("GROUP_EVIDENCE_CONFLICT")
    if mode == "predict_input":
        if any(_present(meta.get(k)) for k in TIME_FIELDS):
            raise ValueError("TARGET_IN_PREDICTION_INPUT")
        row.update(time_value=None, time_unit="", time_origin="", time_kind="", label_status="unlabeled")
        return
    value, unit, origin, status = _resolve_time(meta, t)
    row.update(time_value=value, time_unit=unit, time_origin=origin,
               time_kind=t["time_kind"], label_status=status)


def _duplicate_raw_sources(records):
    """Match declared per-spectrum origins within this import, not the enclosing input table."""
    groups = defaultdict(set)
    for entry in records:
        meta = entry.get("metadata") or {}
        path = meta.get("raw_path") or entry.get("raw_path")
        digest = meta.get("raw_sha256") or entry.get("raw_sha256")
        if not path or not digest:
            path, digest = entry.get("relative_path"), entry.get("file_sha256")
        if not isinstance(path, str) or not path.strip() or not isinstance(digest, str):
            continue
        if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            continue
        path_key = str(PurePosixPath(path.replace(chr(92), "/")))
        groups[path_key, digest.lower()].add(entry["spectrum_id"])
    return {sid: sorted(ids) for ids in groups.values() if len(ids) > 1 for sid in ids}


def _source_row(entry, meta, sid):
    row = {**meta, **{k: v for k, v in entry.items() if k not in ("values", "metadata")}}
    row.update(spectrum_id=sid, raw_time_value=meta.get("time_value"),
               raw_time_unit=meta.get("time_unit"), raw_time_origin=meta.get("time_origin"),
               qc_flags=list(entry.get("qc_flags") or []),
               status=entry.get("status", "included"), reason_code=entry.get("reason_code") or "",
               label_status="not_evaluated")
    if row["status"] not in STATUSES:
        raise ValueError(f"Unknown admission status for {sid}")
    return row


def _observation_signature(row):
    return tuple(row.get(k) or "" for k in (
        "sample_id", "group_id", "group_basis", "organism", "life_stage", "time_origin", "time_unit",
        "label_status", "observation_basis"))


def process(config: dict, bundle: dict) -> dict:
    """Validate and summarize a normalized project input without splitting or fitting."""
    mode = config.get("mode", "training_input")
    grain = config["input"]["grain"]
    if grain not in ("single_spectrum", "observation_mean"):
        raise ValueError(f"Unsupported input grain {grain!r}")
    axis = np.asarray(bundle["axis"], dtype=np.float64)
    features = list(bundle["features"])
    if (axis.ndim != 1 or not axis.size or len(features) != len(axis)
            or not np.isfinite(axis).all() or not np.all(np.diff(axis) > 0)
            or len(set(features)) != len(features)):
        raise ValueError("Invalid canonical axis or feature names")
    t = _time_options(config, mode)
    repeat = _repeat_options(config, axis)
    source = bundle["records"]
    explicit = {str(r.get("metadata", {}).get("observation_id")) for r in source
                if _present(r.get("metadata", {}).get("observation_id"))}
    declared_counts = Counter(str(r["metadata"]["observation_id"]) for r in source
                              if _present((r.get("metadata") or {}).get("observation_id")))
    grouped = defaultdict(list)
    values = {}
    rows = []
    identifiers = set()
    duplicate_sources = _duplicate_raw_sources(source)
    blocked = {}
    for entry in source:
        sid = _id(entry.get("spectrum_id"), "spectrum_id", required=True)
        if sid in identifiers:
            raise ValueError(f"Duplicate spectrum_id: {sid}")
        identifiers.add(sid)
        meta = entry.get("metadata") or {}
        if meta.get("spectrum_id", sid) != sid:
            raise ValueError(f"Metadata identity mismatch: {sid}")
        row = _source_row(entry, meta, sid)
        rows.append(row)
        if sid in duplicate_sources:
            row["source_status_before_duplicate_check"] = row["status"]
            row["reason_before_duplicate_check"] = row["reason_code"]
            row["matching_raw_source_ids"] = duplicate_sources[sid]
            row["qc_flags"] = sorted(set(row["qc_flags"]) | {"DUPLICATE_RAW_SOURCE"})
            if row["status"] != "excluded":
                _hold(row, "DUPLICATE_RAW_SOURCE")
        if row["status"] != "included":
            continue
        obs = _id(meta.get("observation_id"), "observation_id")
        if not obs:
            obs = "file_record:" + sid
            if obs in explicit:
                raise ValueError(f"Ambiguous file-level observation ID: {obs}")
            basis = "file_record_only"
        else:
            basis = "declared_observation"
        row.update(observation_id=obs, observation_basis=basis)
        grouped[obs].append(row)
        try:
            _metadata_check(row, meta, t, mode)
        except (TypeError, ValueError, OverflowError) as err:
            reason = str(err)
            if reason == "TARGET_IN_PREDICTION_INPUT":
                raise ValueError(reason) from err
            reason = reason if reason.isupper() and " " not in reason else "INVALID_TIME_OR_ID_METADATA"
            _hold(row, reason)
            blocked[obs] = reason
            continue
        v = entry.get("values")
        if v is None:
            row.update(status="excluded", reason_code="MISSING_SPECTRUM")
            continue
        arr = np.asarray(v, dtype=np.float64)
        if arr.shape != axis.shape:
            raise ValueError(f"Width mismatch for {sid}")
        if not np.isfinite(arr).all():
            row.update(status="excluded", reason_code="NONFINITE_SIGNAL")
            continue
        values[sid] = arr
        if np.all(arr == arr[0]):
            row["qc_flags"] = sorted(set(row["qc_flags"]) | {"CONSTANT_TRACE"})
    # Only comparable biological origins can enter a single age-task matrix.
    origins = {r["time_origin"] for r in rows if r["status"] == "included"
               and r.get("label_status") == "available"}
    if len(origins) > 1:
        for row in rows:
            if row["status"] == "included" and row.get("label_status") == "available":
                blocked[row["observation_id"]] = "MIXED_TIME_ORIGINS"
    # One encoded sample cannot be assigned to two declared independent groups.
    source_by_sample = defaultdict(set)
    for row in rows:
        if row["status"] == "included" and row.get("sample_id") and row.get("group_id"):
            source_by_sample[row["sample_id"]].add(row["group_id"])
    for row in rows:
        if row["status"] == "included" and len(source_by_sample.get(row.get("sample_id"), ())) > 1:
            blocked[row["observation_id"]] = "SAMPLE_GROUP_CONFLICT"
    observations, vectors, members = [], [], []
    for obs, all_rows in grouped.items():
        good = [r for r in all_rows if r["status"] == "included"]
        if not good:
            continue
        first = good[0]
        conflict = blocked.get(obs)
        if not conflict and grain == "observation_mean" and len(good) > 1:
            conflict = "DUPLICATE_PRECOMPUTED_MEAN"
        if not conflict and any(other.get("organism") != first.get("organism") for other in good[1:]):
            conflict = "OBSERVATION_ORGANISM_CONFLICT"
        if not conflict and any(_observation_signature(other) != _observation_signature(first)
                                for other in good[1:]):
            conflict = "OBSERVATION_METADATA_CONFLICT"
        if not conflict and first["time_value"] is not None:
            tol = t["agreement_tolerance_hours"] / HOURS.get(first["time_unit"], 1)
            if any(not isclose(first["time_value"], other["time_value"], rel_tol=0,
                               abs_tol=(0 if first["time_unit"] == "day_index" else tol))
                   for other in good[1:]):
                conflict = "OBSERVATION_TIME_CONFLICT"
        if conflict:
            for row in good:
                _hold(row, conflict)
            continue
        arrays = np.stack([values[r["spectrum_id"]] for r in good])
        flags = sorted({f for r in good for f in r["qc_flags"]})
        corr, rel = None, None
        if grain == "observation_mean":
            effective = first.get("effective_n")
            if _present(effective):
                try:
                    count = int(str(effective))
                    if count < 1:
                        raise ValueError()
                except (TypeError, ValueError):
                    _hold(first, "INVALID_REPORTED_EFFECTIVE_N")
                    continue
                effective = count
            else:
                effective = None
            mean = arrays[0]
            role = "precomputed_mean"
        else:
            effective = len(good)
            mean = arrays.mean(axis=0, dtype=np.float64)
            corr, rel, extra_flags = _repeat_qc(arrays, repeat)
            flags = sorted(set(flags + extra_flags))
            role = "raw_member" if first["observation_basis"] != "file_record_only" else "file_record_only"
            if role == "file_record_only":
                effective = None
        if not np.isfinite(mean).all():
            for row in good:
                _hold(row, "NONFINITE_OBSERVATION_MEAN")
            continue
        observation = {k: first.get(k) for k in (
            "sample_id", "group_id", "group_basis", "organism", "life_stage",
            "time_value", "time_unit", "time_origin", "time_kind", "label_status", "observation_basis")}
        declared_n = declared_counts.get(obs, 1)  # one file when repeat identity is unknown
        observation.update(observation_id=obs, entry_role=role, effective_n=effective,
                           declared_record_count=declared_n,
                           nonincluded_record_count=declared_n - len(good),
                           input_record_count=len(good), qc_flags=flags, qc_flag=bool(flags),
                           min_pair_correlation=corr, relative_rms=rel)
        observations.append(observation)
        vectors.append(mean)
        for row in good:
            members.append({"observation_id": obs, "spectrum_id": row["spectrum_id"],
                            "weight": 1.0 / len(good), "entry_role": role})
    # Species context is recorded separately from labels, source evidence or model performance.
    taxa = Counter(o["organism"] for o in observations if o["organism"])
    unknown_taxon = sum(not o["organism"] for o in observations)
    species_issues = []
    if not observations:
        species_issues.append("NO_OBSERVATIONS")
    if unknown_taxon:
        species_issues.append("MISSING_ORGANISM")
    if len(taxa) > 1:
        species_issues.append("SEPARATE_SPECIES_TASKS")
    for o in observations:
        if not o["organism"]:
            o["species_task_status"] = "missing_organism_qc_only"
        elif species_issues:
            o["species_task_status"] = "select_single_species_subset"
        else:
            o["species_task_status"] = "single_known_species"
    counts = Counter(r["status"] for r in rows)
    summary = {"input_records": len(rows), "included": counts["included"], "held": counts["held"],
               "excluded": counts["excluded"], "observations": len(observations), "feature_count": len(axis),
               "members": len(members), "qc_flagged_observations": sum(o["qc_flag"] for o in observations),
               "group_basis_counts": dict(Counter(o["group_basis"] for o in observations)),
               "time_coverage": dict(sorted(Counter(o["time_value"] for o in observations
                                                    if o["label_status"] == "available").items())),
               "labeled_observations": sum(o["label_status"] == "available" for o in observations),
               "unresolved_source_observations": sum(o["group_basis"] == "unknown" for o in observations),
               "without_verified_biological_source": sum(o["group_basis"] != "verified_source" for o in observations),
               "organism_observation_counts": dict(taxa), "missing_organism_observations": unknown_taxon,
               "single_species_condition_met": bool(taxa) and not species_issues,
               "species_task_issues": species_issues, "duplicate_raw_source_records": len(duplicate_sources),
               "model_runs": 0}
    matrix = np.stack(vectors) if vectors else np.empty((0, len(axis)), dtype=np.float64)
    return {"axis": axis, "features": features, "matrix": matrix, "records": rows,
            "observations": observations, "members": members, "summary": summary}

