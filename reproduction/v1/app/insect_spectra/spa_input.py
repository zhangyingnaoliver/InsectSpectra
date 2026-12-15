"""Map a verified SPA subset and an explicit measurement manifest to U2 records.

Only the instrument parser knows the SPA binary layout. Species, sampling scheme,
membership and reviewed exclusions come from the project configuration and manifest.
"""
import csv
import hashlib
from pathlib import Path

import numpy as np

from .omnic_primary import read_spa


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _input_file(config_dir, description):
    path = (config_dir / description["path"]).resolve(strict=True)
    checksum = _digest(path)
    if description.get("sha256") and description["sha256"].lower() != checksum:
        raise ValueError(f"配置依据已变化，需核对后更新摘要：{path.name}")
    return path, {"path": str(path), "sha256": checksum, "bytes": path.stat().st_size}


def _relative_file(root, path):
    name = Path(path)
    if not path or name.is_absolute() or name.drive or ".." in name.parts:
        raise ValueError(f"SPA相对路径无效：{path!r}")
    resolved = (root / name).resolve()
    if not resolved.is_relative_to(root) or resolved == root:
        raise ValueError(f"SPA路径超出输入目录：{path}")
    return name.as_posix(), resolved


def _reference(description, config_dir):
    path, provenance = _input_file(config_dir, description)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        axis = np.asarray([float(row[description["column"]]) for row in rows], dtype=np.float64)
    if axis.size < 2 or not np.isfinite(axis).all() or not np.all(np.diff(axis) > 0):
        raise ValueError("SPA参考轴必须是有限、严格递增的波数向量")
    return axis, provenance


def _review(record, status, code, detail=None):
    record["status"] = status
    record["reason_code"] = code
    record["values"] = None
    if detail:
        record["diagnostic"] = detail
    return record


def _inspect(path, row, axis, settings, metadata, relative_path):
    status = row.get("status", "included")
    status = settings.get("status_map", {}).get(status, status)
    if status not in {"included", "held", "excluded"}:
        raise ValueError(f"{relative_path} 的纳排状态未在配置中定义：{status!r}")
    reason = row.get("reason_code") or "MANIFEST_" + status.upper()
    record = {"spectrum_id": row["spectrum_id"], "relative_path": relative_path,
              "metadata": metadata, "status": status, "reason_code": reason,
              "values": None, "qc_flags": [], "file_sha256": "", "internal_title": ""}
    if not path.is_file():
        return _review(record, "held", "SPA_MISSING")
    try:
        info, x, values = read_spa(path)
    except (ValueError, OSError) as exc:
        if path.is_file():
            record["file_sha256"] = _digest(path)
        return _review(record, "held", "SPA_READ_ERROR", str(exc))
    for key in ("file_sha256", "payload_sha256", "size_bytes", "internal_title",
                "point_count", "axis_native_direction", "x_unit_code", "y_unit_code",
                "sample_scans_header", "background_scans_header", "nonfinite_count"):
        record[key] = info[key]
    expected = row.get("file_sha256", "").lower()
    if (expected or settings.get("require_record_sha256")) and expected != info["file_sha256"]:
        return _review(record, "held", "SPA_SHA256_CHANGED", f"expected={expected}")
    if row.get("internal_title") and row["internal_title"] != info["internal_title"]:
        return _review(record, "held", "SPA_TITLE_CHANGED", f"expected={row['internal_title']}")
    # A reviewed background spectrum legitimately has a different signal unit.
    check = settings.get("excluded_payload_checks", {}).get(reason)
    if check:
        supported = {"all_nan": info["all_nan"], "non_absorbance": info["y_unit_code"] != 17}
        if check not in supported:
            raise ValueError(f"配置使用了未知的原始信号核查条件：{check}")
        if status != "excluded" or not supported[check]:
            return _review(record, "held", "SPA_EXCLUSION_EVIDENCE_CHANGED", reason)
    if status == "excluded":
        return record
    if info["x_unit_code"] != 1 or info["y_unit_code"] != 17:
        return _review(record, "held", "SPA_UNIT_MISMATCH")
    order = settings.get("source_axis_order", "either")
    if order != "either" and order != info["axis_native_direction"]:
        return _review(record, "held", "SPA_AXIS_DIRECTION_MISMATCH")
    if x.shape != axis.shape or not np.allclose(x, axis, atol=settings["axis_match_abs_tol_cm_1"], rtol=0):
        return _review(record, "held", "SPA_AXIS_MISMATCH")
    if info["nonfinite_count"]:
        return _review(record, "excluded", "SPA_NONFINITE_SIGNAL")
    if info["constant_finite"]:
        record["qc_flags"].append("CONSTANT_TRACE")
    if status == "included":
        record["values"] = values
    return record


def load_spa(config, config_dir):
    """Read fresh raw files; return the canonical axis, metadata, dispositions and signals."""
    config_dir = Path(config_dir)
    settings = config["input"]
    if settings.get("axis_unit") != "cm^-1" or settings.get("signal_unit") != "absorbance":
        raise ValueError("该SPA适配器需要 cm^-1 波数与吸光度")
    if settings.get("source_axis_order", "either") not in {"ascending", "descending", "either"}:
        raise ValueError("SPA轴方向配置无效")
    tolerance = settings["axis_match_abs_tol_cm_1"]
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("SPA轴容差无效")
    root = (config_dir / settings["raw_root"]).resolve(strict=True)
    axis, axis_provenance = _reference(settings["axis_reference"], config_dir)
    manifest, manifest_provenance = _input_file(config_dir, settings["manifest"])
    sources = {"manifest": manifest_provenance, "axis": axis_provenance}
    if "profile_source" in settings:
        _, sources["frozen_profile"] = _input_file(config_dir, settings["profile_source"])
    columns = settings["columns"]
    if not {"spectrum_id", "relative_path"}.issubset(columns):
        raise ValueError("SPA清单必须映射spectrum_id和relative_path")
    metadata_keys = ("sample_id", "observation_id", "group_id", "group_basis", "time_value",
                     "time_unit", "time_origin", "time_kind", "organism", "life_stage",
                     "source_repeat_code", "origin_at", "sampled_at")
    records = []
    ids = set()
    listed = set()
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        headers = rows.fieldnames or []
        if len(set(headers)) != len(headers) or set(columns.values()) - set(headers):
            raise ValueError("SPA清单列重复或缺少已配置的字段")
        for entry in rows:
            row = {key: entry[col] for key, col in columns.items()}
            raw_id = row["spectrum_id"]
            rel, path = _relative_file(root, row["relative_path"])
            if not raw_id or raw_id != raw_id.strip() or raw_id in ids or path in listed:
                raise ValueError(f"SPA清单ID或路径为空、重复或含未声明空格：{rel}")
            ids.add(raw_id)
            listed.add(path)
            meta = dict(settings.get("metadata_defaults", {}))
            meta.update({key: row[key] for key in metadata_keys if key in row})
            if not meta.get("group_id"):
                meta["group_basis"] = "unknown"
            records.append(_inspect(path, row, axis, settings, meta, rel))
    extras = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or not path.name.lower().endswith(".spa") or path.resolve() in listed:
            continue
        rel, path = _relative_file(root, path.relative_to(root).as_posix())
        digest = _digest(path)
        key = "UNMAPPED_" + hashlib.sha256((rel + "\0" + digest).encode()).hexdigest()[:24]
        if key in ids:
            raise ValueError(f"新增记录ID与清单冲突：{rel}")
        ids.add(key)
        extras.append(rel)
        records.append({"spectrum_id": key, "values": None, "metadata": {"group_basis": "unknown"},
                        "status": "held", "reason_code": "SPA_UNLISTED", "qc_flags": [],
                        "relative_path": rel, "file_sha256": digest, "internal_title": ""})
    if not records:
        raise ValueError("未发现SPA记录")
    sources["instrument_reader"] = {"module": "omnic_primary.py", "sha256": _digest(Path(__file__).with_name("omnic_primary.py"))}
    sources["spa_source"] = {"root": str(root), "record_count": len(records), "extra_files_held": extras,
                             "primary_signal": "key 3: little-endian float32, promoted to float64",
                             "axis": "primary header endpoints, float64 grid, sorted with each signal",
                             "raw_hashes": "file_sha256 in each output record", "data_origin": "raw SPA payloads"}
    return {"axis": axis, "features": [f"x{i:04d}" for i in range(1, axis.size + 1)],
            "records": records, "provenance": sources}

