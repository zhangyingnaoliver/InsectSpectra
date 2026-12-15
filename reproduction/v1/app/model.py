"""Local training and label-free prediction for U2-standard spectral data."""
import argparse
import contextlib
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import sys
import tempfile

import numpy as np
from insect_spectra.runtime import r_command, r_environment, run_r

SOFTWARE=Path(__file__).resolve().parent
ENGINE=SOFTWARE/"engine"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


@contextlib.contextmanager
def new_output(path):
    dest=Path(path).resolve()
    if dest.exists():
        raise FileExistsError(f"请选择新输出目录：{dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".spectra-u3-",dir=dest.parent) as work:
        payload=Path(work)/"output";payload.mkdir()
        yield payload
        if dest.exists():
            raise FileExistsError(str(dest))
        payload.rename(dest)


def file_map(folder,skip=()):
    return {p.relative_to(folder).as_posix():digest(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and p.name not in skip and "__pycache__" not in p.parts}


def make_model(folder,frozen,fit,settings,summary,environment):
    folder.mkdir()
    shutil.copyfile(fit/"model.rds",folder/"model.rds")
    shutil.copyfile(frozen/"axis.csv",folder/"axis.csv")
    for name in ("predict.R","learners.R","spectra.R"):
        shutil.copyfile(ENGINE/name,folder/name)
    write(folder/"runtime.json",environment)
    details={k:settings[k] for k in ("project_id","organism","time_origin","time_kind","time_unit",
        "group_basis","axis_unit","signal_unit","minimum_training_time","maximum_training_time",
        "n_features_full","n_features_selected","development_n","group_count","window")}
    details.update(selected_family=summary["selected_family"],selected_config=summary["selected_config"],
                   source_grid_sha256=digest(frozen/"candidates.csv"),source_settings_sha256=digest(frozen/"settings.json"),
                   interpretation="Predictions use the recorded population, target definition and measurement scale. Input has no observed y.")
    details["acquisition"] = settings.get("acquisition", {"instrument": None, "evidence": None, "source": None})
    write(folder/"metadata.json",details)
    shutil.copyfile(frozen/"settings.json",folder/"training_settings.json")
    with (frozen/"candidates.csv").open(encoding="utf-8-sig",newline="") as f:
        chosen=[r for r in csv.DictReader(f) if r['config_id']==summary['selected_config']]
    if len(chosen)!=1:
        raise ValueError("Selected configuration does not match the frozen grid.")
    write(folder/"selected_recipe.json",chosen[0])
    write(folder/"SHA256.json",file_map(folder))


def train(config,out,rscript=None):
    from insect_spectra.freeze import freeze
    source=Path(config).resolve(strict=True)
    r=r_command(rscript);env=r_environment(SOFTWARE)
    with new_output(out) as target:
        frozen=target/"frozen"; fit=target/"fit";fit.mkdir()
        freeze(source,frozen)
        settings=read(frozen/"settings.json")
        run_r(r,ENGINE/"capture_runtime.R",[target/"runtime.json"],env,target/"environment.log")
        run_r(r,ENGINE/"train.R",[frozen,fit],env,target/"train.log")
        summary=read(fit/"training_summary.json")
        run_r(r,ENGINE/"plots.R",[fit,settings["time_unit"]],env,target/"plot.log")
        if summary["model_available"]:
            make_model(target/"model",frozen,fit,settings,summary,read(target/"runtime.json"))
        shutil.copyfile(source,target/"config.snapshot.json")
        write(target/"receipt.json",{"engine_version":"U3.0","python":platform.python_version(),"numpy":np.__version__,
               "config_sha256":digest(source),"model_available":summary["model_available"],
               "code_sha256":{**{"model.py":digest(Path(__file__))},**{"engine/"+k:v for k,v in file_map(ENGINE).items()},
                              **{"insect_spectra/"+k:v for k,v in file_map(SOFTWARE/"insect_spectra").items()}},
               "outputs_sha256":file_map(target)})
    return Path(out).resolve()


def verify_model(folder):
    sums=read(folder/"SHA256.json")
    required={"metadata.json","model.rds","predict.R","learners.R","spectra.R","axis.csv","runtime.json","training_settings.json","selected_recipe.json"}
    if set(sums)!=required:
        raise ValueError("模型包文件清单不完整。")
    for name,known in sums.items():
        if digest(folder/name)!=known:
            raise ValueError("模型包校验失败："+name)
    return read(folder/"metadata.json")


def predict(model,spectra,axis,out,axis_unit,signal_unit,organism=None,time_origin=None,rscript=None):
    folder=Path(model).resolve(strict=True)
    meta=verify_model(folder)
    for key,value in (("axis_unit",axis_unit),("signal_unit",signal_unit),("organism",organism),("time_origin",time_origin)):
        if value is not None and value!=meta[key]:
            raise ValueError("输入与模型包不匹配："+key)
    sx=Path(spectra).resolve(strict=True);ax=Path(axis).resolve(strict=True)
    r=r_command(rscript)
    with new_output(out) as dest:
        raw=dest/"raw_predictions.csv"
        run_r(r,folder/"predict.R",[folder/"model.rds",sx,ax,raw,axis_unit,signal_unit],r_environment(SOFTWARE),dest/"prediction.log")
        with raw.open(encoding="utf-8-sig",newline="") as f:
            obs=list(csv.DictReader(f))
        if not obs:raise ValueError("No predictions returned.")
        with (dest/"predictions.csv").open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.writer(f);writer.writerow(["spectrum_id","prediction","time_unit","time_kind","time_origin","model_organism","organism_provided","outside_training_target_range"])
            for row in obs:
                v=float(row["prediction"])
                if not math.isfinite(v):raise ValueError("Nonfinite prediction.")
                writer.writerow([row["spectrum_id"],row["prediction"],meta["time_unit"],meta["time_kind"],meta["time_origin"],meta["organism"],organism is not None,not (meta["minimum_training_time"]<=v<=meta["maximum_training_time"])])
        raw.unlink()
        write(dest/"receipt.json",{"model_manifest_sha256":digest(folder/"SHA256.json"),"spectra_sha256":digest(sx),"axis_sha256":digest(ax),
                 "prediction_sha256":digest(dest/"predictions.csv"),"rows":len(obs),"axis_unit":axis_unit,"signal_unit":signal_unit,
                 "declared_organism":organism,"declared_time_origin":time_origin,
                 "condition_note":"Only supplied context and axis were checked. Instrument, preparation and other unprovided conditions need review."})
    return Path(out).resolve()


def main():
    parser=argparse.ArgumentParser(description="昆虫发育光谱模型训练与无标签预测")
    sub=parser.add_subparsers(dest="action",required=True)
    t=sub.add_parser("train");t.add_argument("--config",type=Path,required=True)
    p=sub.add_parser("predict")
    for name in ("model","spectra","axis"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("axis-unit","signal-unit"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--organism");p.add_argument("--time-origin")
    for cmd in (p,t):
        cmd.add_argument("--out",type=Path,required=True);cmd.add_argument("--rscript")
    args=vars(parser.parse_args());action=args.pop("action")
    try:
        result=train(**args) if action=="train" else predict(**args)
    except (ValueError,OSError,KeyError) as exc:
        parser.exit(2,str(exc)+"\n")
    print(result)

if __name__=="__main__":
    main()

