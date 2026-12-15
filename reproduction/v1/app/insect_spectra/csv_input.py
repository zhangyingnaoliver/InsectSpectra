"""Read CSV spectra, their physical axis and independently keyed specimen records."""
import csv
import hashlib
import io
import math
from contextlib import contextmanager
from pathlib import Path

import numpy as np


_TARGET_FIELDS = {
    "y", "target", "label", "response", "age", "day", "days", "day_index",
    "time", "time_value", "time_unit", "time_origin", "origin_at", "sampled_at",
}
_COLLECTION_FIELDS = {
    "spectrum_id", "sample_id", "observation_id", "effective_n", "organism",
    "life_stage", "group_id", "group_basis", "batch_id", "instrument",
    "raw_path", "raw_sha256", "source_evidence", "preservation", "temperature",
}


def _ident(value, context):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f"{context}: empty identifier or surrounding whitespace")
    return value


@contextmanager
def _csv_table(path, files, role):
    """Hash the input and parse the same file handle as UTF-8, allowing a BOM."""
    path = Path(path).resolve()
    try:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            size = stream.seek(0, 2)
            stream.seek(0)
            files[role] = {"path": str(path), "sha256": digest, "bytes": size}
            with io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
                reader = csv.reader(text, strict=True)
                header = next(reader, [])
                if not header:
                    raise ValueError(f"{role}: empty CSV header")
                for column in header:
                    _ident(column, role)
                if len(header) != len(set(header)):
                    raise ValueError(f"{role}: duplicate header")
                yield header, reader
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"{role}: could not read {path}: {exc}") from exc


def _rows(header, reader, role):
    for row in reader:
        if len(row) != len(header):
            raise ValueError(
                f"{role}: row at line {reader.line_num} has {len(row)} fields, "
                f"expected {len(header)}"
            )
        yield row


def _read_axis(path, spec, files, role):
    coord = spec.get("axis_column", "wavenumber_cm_1")
    key = spec.get("feature_key_column", "feature_id")
    pos = spec.get("axis_position_column")
    numeric_header = spec.get("matrix_columns") == "wavenumber_text"
    if spec.get("matrix_columns", "feature_id") not in ("feature_id", "wavenumber_text"):
        raise ValueError("input.matrix_columns must be feature_id or wavenumber_text")
    values, keys = [], []
    with _csv_table(path, files, role) as (header, reader):
        needed = [coord] + ([] if numeric_header else [key]) + ([pos] if pos else [])
        if not set(needed).issubset(header):
            raise ValueError(f"{role}: missing axis fields {sorted(set(needed) - set(header))}")
        ci = header.index(coord)
        ki = None if numeric_header else header.index(key)
        pi = header.index(pos) if pos else None
        for n, row in enumerate(_rows(header, reader, role), 1):
            if pi is not None and row[pi] != str(n):
                raise ValueError(f"{role}: expected spectral position {n}")
            try:
                x = float(row[ci])
            except ValueError as exc:
                raise ValueError(f"{role}: nonnumeric coordinate at position {n}") from exc
            if not math.isfinite(x):
                raise ValueError(f"{role}: nonfinite coordinate at position {n}")
            values.append(x)
            keys.append(_ident(row[ci if numeric_header else ki], role))
    axis = np.asarray(values, dtype=np.float64)
    if len(axis) < 2 or len(keys) != len(set(keys)):
        raise ValueError(f"{role}: at least two uniquely named spectral features are required")
    steps = np.diff(axis)
    if np.all(steps > 0):
        order = "ascending"
    elif np.all(steps < 0):
        order = "descending"
    else:
        raise ValueError(f"{role}: axis must be strictly monotonic with no duplicates")
    return axis, keys, order


def _metadata_map(cfg):
    """Canonical field -> configured source column. Unmapped columns stay in the audit."""
    spec = cfg["input"]
    cols = dict(spec.get("metadata_columns", {}))
    for section, pairs in [
        ("observations", {"sample": "sample_id", "aggregate_within": "observation_id",
                          "group": "group_id", "group_evidence": "group_basis"}),
        ("time", {"value_field": "time_value", "unit_field": "time_unit",
                  "origin_field": "time_origin"}),
    ]:
        for alias, name in pairs.items():
            source = cfg.get(section, {}).get(alias)
            if source and source != name:
                if cols.get(name, source) != source:
                    raise ValueError(f"Conflicting metadata mappings for {name}")
                cols[name] = source
    return cols


def _admission_fields(spec, header):
    setting = spec.get("admission")
    if setting is None:
        if {"status", "reason_code"}.intersection(spec.get("metadata_columns", {})):
            raise ValueError("Use input.admission for explicitly mapped decision columns")
        if "status" not in header:
            return None
        return "status", "reason_code" if "reason_code" in header else None
    if not isinstance(setting, dict) or not isinstance(setting.get("status_column"), str):
        raise ValueError("input.admission requires status_column")
    status = setting["status_column"]
    reason = setting.get("reason_column", "reason_code" if "reason_code" in header else None)
    if status not in header or (reason is not None and reason not in header):
        raise ValueError("metadata: missing declared admission column")
    if status == reason or status.casefold() in _TARGET_FIELDS or (
        reason is not None and reason.casefold() in _TARGET_FIELDS
    ):
        raise ValueError("metadata: invalid or overlapping admission columns")
    return status, reason


def _read_metadata(path, cfg, files, predict):
    spec = cfg["input"]
    role = "collection_audit" if predict else "metadata"
    id_col = spec.get("metadata_id_column", spec.get("id_column", "spectrum_id"))
    mapping = _metadata_map(cfg)
    defaults = spec.get("metadata_defaults", {})
    records = {}
    with _csv_table(path, files, role) as (header, reader):
        required = {id_col} | set(mapping.values())
        if not required.issubset(header):
            raise ValueError(f"{role}: missing declared fields {sorted(required - set(header))}")
        decision = _admission_fields(spec, header)
        decision_fields = {col for col in (decision or ()) if col is not None}
        audit_fields = _COLLECTION_FIELDS | {id_col} | decision_fields
        if predict and not set(header).issubset(audit_fields):
            raise ValueError("predict_input collection accepts only non-target audit fields")
        for row in _rows(header, reader, role):
            original = dict(zip(header, row))
            sid = _ident(original[id_col], role)
            if sid in records:
                raise ValueError(f"{role}: duplicate ID {sid!r}")
            values = original.copy()
            values["spectrum_id"] = sid
            for canonical, source in mapping.items():
                if canonical in original and original[canonical] != original[source]:
                    raise ValueError(f"{role}: conflicting values for {canonical} in {sid}")
                values[canonical] = original[source]
            for name, default in defaults.items():
                if values.get(name) in ("", None):
                    values[name] = default
            if predict and not set(values).issubset(audit_fields):
                raise ValueError("predict_input mapping added non-audit metadata")
            if decision:
                status_col, reason_col = decision
                values["declared_status"] = original[status_col]
                values["declared_reason_code"] = original[reason_col] if reason_col else ""
            records[sid] = values
    return records


def _check_matrix_header(names, expected, axis, numeric):
    if any(s.casefold() in _TARGET_FIELDS for s in names):
        raise ValueError("A time/target column was supplied as a spectral feature")
    if numeric:
        try:
            coords = np.array(names, dtype=np.float64)
        except ValueError as exc:
            raise ValueError("spectra: declared wavenumber headers must be numeric") from exc
        if not np.array_equal(coords, axis):
            raise ValueError("spectra: header coordinates differ from axis positions")
    elif names != expected:
        raise ValueError("spectra: missing, extra or reordered feature columns")


def load_csv(config: dict, config_dir: Path) -> dict:
    """Read a U1.0 matrix configuration; only physically matched coordinates may be reversed."""
    spec = config.get("input", {})
    if spec.get("type") != "matrix_csv":
        raise ValueError("load_csv requires input.type=matrix_csv")
    if spec.get("axis_unit") != "cm^-1" or spec.get("signal_unit") != "absorbance":
        raise ValueError("input requires declared cm^-1 axis and absorbance signal")
    if spec.get("preprocessing_applied") is not False:
        raise ValueError("input must declare preprocessing_applied=false")
    if spec.get("numeric_encoding", "float64") != "float64":
        raise ValueError("V1 expects float64 spectral values")
    if spec.get("grain") not in {"single_spectrum", "observation_mean"}:
        raise ValueError("unsupported or missing input grain")
    if spec.get("canonical_axis_order", "ascending") != "ascending":
        raise ValueError("supported canonical axis order is ascending")
    if config.get("mode") not in {"training_input", "qc_input", "predict_input"}:
        raise ValueError("unsupported or missing project mode")
    if any(not isinstance(spec.get(k), str) or not spec[k] for k in ("spectra", "axis")):
        raise ValueError("input.spectra and input.axis must identify files")
    predict = config["mode"] == "predict_input"
    if predict and spec.get("metadata"):
        raise ValueError("predict_input must omit labeled metadata; use collection_audit_optional")
    base = Path(config_dir)
    files = {}
    axis, feature_keys, direction = _read_axis(base / spec["axis"], spec, files, "axis")
    if spec.get("source_axis_order") != direction:
        raise ValueError(f"axis: observed {direction} order differs from configured source_axis_order")
    reverse = direction == "descending"
    if reverse and spec.get("reverse_descending_at_import") != "only_if_declared_reverse_axis_and_all_signal_columns":
        raise ValueError("axis: descending input requires declared joint reversal of axis and X")
    canonical_axis = axis[::-1].copy() if reverse else axis
    reference = config.get("expected_model_axis")
    numeric = spec.get("matrix_columns") == "wavenumber_text"
    if predict and reference:
        ref_axis, ref_keys, ref_order = _read_axis(base / reference, spec, files, "expected_model_axis")
        tol = float(spec.get("axis_match_abs_tol_cm_1", 0))
        if not math.isfinite(tol) or tol < 0:
            raise ValueError("model axis tolerance must be finite and nonnegative")
        expected_keys = feature_keys[::-1] if reverse else feature_keys
        if (ref_order != "ascending" or ref_axis.shape != canonical_axis.shape
                or (not numeric and expected_keys != ref_keys)
                or not np.allclose(ref_axis, canonical_axis, rtol=0, atol=tol)):
            raise ValueError("prediction axis does not match expected_model_axis")
    table = config.get("collection_audit_optional") if predict else spec.get("metadata")
    if not predict and config["mode"] == "training_input" and not table:
        raise ValueError("training_input requires keyed metadata")
    meta = _read_metadata(base / table, config, files, predict) if table else {}
    if spec.get("admission") and not table:
        raise ValueError("input.admission requires a keyed metadata or collection table")
    id_col = spec.get("id_column", "spectrum_id")
    seen, records = set(), []
    with _csv_table(base / spec["spectra"], files, "spectra") as (header, reader):
        if header[0] != id_col:
            raise ValueError(f"spectra: first field must be {id_col!r}")
        source_features = header[1:]
        _check_matrix_header(source_features, feature_keys, axis, numeric)
        for row in _rows(header, reader, "spectra"):
            sid = _ident(row[0], "spectra")
            if sid in seen:
                raise ValueError(f"spectra: duplicate ID {sid!r}")
            seen.add(sid)
            metadata = meta.get(sid, {"spectrum_id": sid}).copy()
            status, reason, flags = "included", "", []
            if "declared_status" in metadata:
                status = metadata["declared_status"].strip().lower()
                reason = metadata["declared_reason_code"].strip()
                if status not in {"included", "held", "excluded"}:
                    status, reason = "held", "UNRESOLVED_ADMISSION_STATUS"
                elif status != "included" and not reason:
                    reason = "MISSING_ADMISSION_REASON"
            try:
                values = np.asarray(row[1:], dtype=np.float64)
            except ValueError:
                values = None
            if values is None or not np.isfinite(values).all():
                status = "excluded"
                reason = ("NONNUMERIC_SIGNAL" if values is None else
                          "ALL_NAN" if np.isnan(values).all() else "NONFINITE_SIGNAL")
                values = None
            else:
                if reverse:
                    values = values[::-1].copy()
                if np.all(values == values[0]):
                    flags.append("CONSTANT_TRACE_NO_SNV")
            records.append({"spectrum_id": sid, "values": values, "metadata": metadata,
                            "status": status, "reason_code": reason, "qc_flags": flags})
    if not records:
        raise ValueError("spectra: empty spectrum matrix")
    if table and set(meta) != seen:
        raise ValueError(f"metadata and spectra IDs differ: missing metadata {sorted(seen-set(meta))[:8]}, "
                         f"extra metadata {sorted(set(meta)-seen)[:8]}")
    features = list(reversed(source_features)) if reverse else source_features
    provenance = {
        "reader": "matrix_csv", "input_files": files, "grain": spec["grain"],
        "source_axis_order": direction, "canonical_axis_order": "ascending",
        "axis_unit": spec["axis_unit"], "signal_unit": spec["signal_unit"],
        "joint_reversal_applied": reverse, "feature_count": len(features),
        "source_axis_endpoints": [float(axis[0]), float(axis[-1])],
        "source_feature_order": source_features,
        "source_spectral_position_1based_for_output": list(range(len(features), 0, -1)
                                                            if reverse else range(1, len(features)+1)),
        "id_join": "spectrum_id", "input_mode": config["mode"],
        "metadata_columns": _metadata_map(config), "metadata_defaults": spec.get("metadata_defaults", {}),
        "admission": spec.get("admission", "canonical status / reason_code when present"),
    }
    return {"axis": canonical_axis, "features": features, "records": records, "provenance": provenance}

