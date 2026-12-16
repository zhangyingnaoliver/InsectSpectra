"""Prepare spectroscopy inputs. Output is published only after every table has been written."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
from datetime import datetime, timezone

import numpy as np
from insect_spectra import __version__


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plain(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, set):
        return sorted(value)
    raise TypeError(type(value).__name__)


def dump_json(path, obj):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2, allow_nan=False, default=plain)


def cell(value):
    if isinstance(value, (list, tuple, dict, set, np.ndarray)):
        return json.dumps(value, ensure_ascii=False, default=plain, allow_nan=False)
    return "" if value is None else value


def write_records(path, rows, first_fields):
    fields = list(dict.fromkeys([*first_fields, *(key for row in rows for key in row)]))
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        w = csv.writer(stream)
        w.writerow(fields)
        for row in rows:
            w.writerow(cell(row.get(k)) for k in fields)


def export(directory, cfg_path, cfg, bundle, data):
    axis = np.asarray(data["axis"], dtype=np.float64)
    matrix = np.asarray(data["matrix"], dtype=np.float64)
    ids = [r["observation_id"] for r in data["observations"]]
    if matrix.shape != (len(ids), len(axis)) or not np.isfinite(matrix).all():
        raise ValueError("Output matrix is not finite or has inconsistent IDs or axis.")
    if len(ids) != len(set(ids)) or any(not i for i in ids):
        raise ValueError("Output observation identifiers must be unique.")
    features = list(data["features"])
    if len(features) != len(axis) or len(set(features)) != len(features) or "spectrum_id" in features:
        raise ValueError("Output spectral headers and coordinates do not match.")
    with (directory / "spectra.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["spectrum_id", *features])
        for ident, spectrum in zip(ids, matrix):
            writer.writerow([ident, *spectrum.tolist()])
    write_records(directory / "axis.csv", [dict(feature_id=f, wavenumber_cm_1=float(v)) for f,v in zip(features, axis)], ["feature_id", "wavenumber_cm_1"])
    write_records(directory / "records.csv", data["records"], ["spectrum_id", "status", "reason_code", "observation_id","group_id","group_basis","qc_flags"])
    write_records(directory / "members.csv", data["members"], ["observation_id","spectrum_id","weight"])
    write_records(directory / "observations.csv", data["observations"], ["observation_id","sample_id","group_id","group_basis","time_value","time_unit","time_origin","effective_n","qc_flag","min_pair_correlation","relative_rms"])
    # Keep incompatible time scales and unidentified groups distinct in tabular counts.
    points = {}
    for obs in data["observations"]:
        key = (obs.get("time_kind") or "", obs.get("time_origin") or "", obs.get("time_unit") or "", obs.get("time_value"))
        counts = points.setdefault(key, {"rows": 0, "groups": set(), "unknown": 0})
        counts["rows"] += 1
        if obs.get("group_id"):
            counts["groups"].add((obs.get("group_basis",""),obs["group_id"]))
        else:
            counts["unknown"] += 1
    coverage = []
    for (kind,origin,unit,value), v in sorted(points.items(),key=lambda x: (x[0][:3],x[0][3] is None, x[0][3] or 0)):
        coverage.append(dict(time_kind=kind,time_origin=origin,time_unit=unit,time_value=value,output_rows=v["rows"],documented_groups=len(v["groups"]),rows_without_group=v["unknown"]))
    write_records(directory / "time_coverage.csv", coverage, ["time_kind","time_origin","time_unit","time_value","output_rows","documented_groups","rows_without_group"])
    by_status = Counter((r["status"],r.get("reason_code") or "") for r in data["records"])
    write_records(directory / "flow.csv",[dict(status=k,reason_code=r,records=n) for (k,r),n in sorted(by_status.items())],["status","reason_code","records"])
    dump_json(directory / "summary.json", {
        "project_id":cfg["project_id"],"mode":cfg["mode"],"matrix_shape":list(matrix.shape),
        "raw_record_count":len(data["records"]), "status_counts":dict(Counter(r["status"] for r in data["records"])),
        "source_basis_counts":dict(Counter(o.get("group_basis") or "unknown" for o in data["observations"])),
        "time_coverage_rows":len(coverage),"source_group_unit":"仅对有证据的来源或编码计数",
        "matrix_join":"spectra.spectrum_id = observations.observation_id",
        "fit_or_predict_executed":False,"processing":data["summary"]})
    dump_json(directory / "input_provenance.json", bundle["provenance"])
    source = Path(__file__).resolve().parent
    code_files = [Path(__file__).resolve(), *sorted((source / "insect_spectra").rglob("*.py"))]
    (directory / "config.snapshot.json").write_bytes(cfg_path.read_bytes())
    manifest = {
        "created_utc":datetime.now(timezone.utc).isoformat(),"component_version":__version__,
        "runtime":{"python":platform.python_version(),"numpy":np.__version__,"platform":platform.platform()},
        "config_source":str(cfg_path),"config_sha256":sha(cfg_path),
        "code_sha256":{f.relative_to(source).as_posix():sha(f) for f in code_files},
        "outputs_sha256":{p.name:sha(p) for p in sorted(directory.iterdir()) if p.is_file()},
        "scope":"Only input preparation, QC, time labels and observation/member tables."
    }
    dump_json(directory / "run_manifest.json", manifest)


def prepare(config_path, output_path):
    from insect_spectra.core import process
    path = Path(config_path).resolve(strict=True)
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    if cfg.get("contract_version") != "U1.0" or not cfg.get("project_id"):
        raise ValueError("Expected U1.0 input contract and a project_id.")
    if cfg.get("mode") not in ("training_input","predict_input","qc_input"):
        raise ValueError("Unknown preparation mode.")
    kind = cfg.get("input",{}).get("type")
    if kind == "matrix_csv":
        from insect_spectra.csv_input import load_csv as load
    elif kind == "spa":
        from insect_spectra.spa_input import load_spa as load
    else:
        raise ValueError("Unsupported input type: " + str(kind))
    dest = Path(output_path).resolve()
    if dest.exists():
        raise FileExistsError(f"Output already exists. Choose a new directory: {dest}")
    bundle = load(cfg, path.parent)
    result = process(cfg,bundle)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".u2-") as staging:
        payload=Path(staging)/"output"
        payload.mkdir()
        export(payload,path,cfg,bundle,result)
        if dest.exists():
            raise FileExistsError(str(dest))
        payload.rename(dest)
    return dest


def main():
    parser=argparse.ArgumentParser(description="昆虫发育光谱数据准备：导入、质控、标签及等权汇总。")
    parser.add_argument("--config",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path,help="尚不存在的结果目录")
    args=parser.parse_args()
    try:
        dest=prepare(args.config,args.out)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(2,f"数据准备未完成：{error}\n")
    print(dest)


if __name__=="__main__":
    main()

