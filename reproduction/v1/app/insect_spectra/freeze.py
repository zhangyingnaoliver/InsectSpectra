"""Freeze U2 data identity, signed sample partitions, candidate definitions and group CV plans."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import random
import tempfile

import numpy as np


FAMILY_ORDER = ["PLSR", "ENET", "SVR", "RF", "XGB", "ANN"]
PREPROCESS = ["RAW", "SNV", "D2_11_SNV", "D2_21_SNV"]
SEMANTIC_FIELDS = ["organism", "time_kind", "time_origin", "time_unit", "group_basis"]
OBS_FIELDS = ["observation_id","group_id",*SEMANTIC_FIELDS,"time_value"]


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False), encoding="utf-8")


def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames is not None and len(set(reader.fieldnames))==len(reader.fieldnames), f"Duplicate/missing column in {path.name}")
        return list(reader)


def write_rows(path, fields, data):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields, extrasaction="ignore");w.writeheader();w.writerows(data)


def unique(records,key):
    result={}
    for item in records:
        ident=item.get(key,"")
        require(isinstance(ident,str) and ident and ident==ident.strip() and ident not in result,f"Missing/duplicate {key}: {ident!r}")
        result[ident]=item
    return result


def derived_seed(seed,*parts):
    value="\0".join(map(str,(seed,*parts)))
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:8],"big")


def grouped_folds(obs, folds, seed, allow_reduce):
    """Greedy group-level balancing of 1..8 predeclared equal-width target intervals; group never split."""
    groups=defaultdict(list)
    for oid,r in sorted(obs.items()):
        groups[r["group_id"]].append(oid)
    require(type(folds) is int and folds>=2,"At least two folds required")
    if folds>len(groups) and allow_reduce: folds=len(groups)
    require(2<=folds<=len(groups),f"{len(groups)} groups cannot support {folds} folds")
    targets={i:float(r["time_value"]) for i,r in obs.items()}
    lo,hi=min(targets.values()),max(targets.values())
    require(hi>lo,"Training times are constant; cannot tune a time regression")
    bins=max(1,min(8,len(set(targets.values()))))
    def stratum(y):
        return min(bins-1,int(bins*(y-lo)/(hi-lo)))
    profile={g:np.bincount([stratum(targets[i]) for i in ids],minlength=bins) for g,ids in groups.items()}
    rng=random.Random(seed)
    ids=list(groups);rng.shuffle(ids);ids.sort(key=lambda g:len(groups[g]),reverse=True)
    order=list(range(folds));rng.shuffle(order)
    counts=np.zeros((folds,bins),float);sizes=[0]*folds; assignments={}
    total=np.maximum(np.sum(list(profile.values()),axis=0),1)
    for k,g in enumerate(ids):
        add=profile[g]
        if k<folds:
            f=order[k]
        else:
            # Increment in squared (normalized) time-bin counts, with size as tie breaker.
            f=min(order,key=lambda fold:(float(np.sum((2*counts[fold]*add+add*add)/total)), sizes[fold]))
        counts[f]+=add;sizes[f]+=len(groups[g]);assignments[g]=f+1
    return [{i for i,r in obs.items() if assignments[r["group_id"]]==f} for f in range(1,folds+1)]


def make_indices(dev, cfg, design):
    seed=cfg["seed"];reduce=cfg.get("allow_fold_reduction",False)
    require(type(reduce) is bool,"allow_fold_reduction must be boolean")
    part=[];inner=[];fold_info=[]
    def scope(key, rep, fold, train, val):
        require(not train&val and train|val==set(dev),"Inconsistent outer membership")
        inner_obs={i:dev[i] for i in sorted(train)}
        for label,items in [("train",train),("assessment",val)]:
            part.extend(dict(scope=key,repeat_id=rep,outer_fold=fold,observation_id=i,role=label) for i in sorted(items))
        assess_sets=grouped_folds(inner_obs,cfg["inner_folds"],derived_seed(seed,key,"inner"),reduce)
        for n,assessment in enumerate(assess_sets,1):
            analysis=train-assessment
            require(len({dev[i]["time_value"] for i in analysis})>=2,f"{key}/inner{n}: constant training time")
            for label,items in [("train",analysis),("assessment",assessment)]:
                inner.extend(dict(scope=key,inner_fold=n,observation_id=i,role=label) for i in sorted(items))
        fold_info.append(dict(scope=key,development_rows=len(train),assessment_rows=len(val),inner_folds=len(assess_sets)))
    if design=="group_nested":
        repeats=cfg.get("repeats",1)
        require(type(repeats) is int and repeats>=1,"Invalid repeat count")
        for repeat in range(1,repeats+1):
            splits=grouped_folds(dev,cfg["outer_folds"],derived_seed(seed,repeat,"outer"),reduce)
            for fold,asses in enumerate(splits,1):
                scope(f"R{repeat}O{fold}",repeat,fold,set(dev)-asses,asses)
    scope("FINAL",0,0,set(dev),set())
    return part,inner,fold_info


def param_grid(family,p,unit,budget):
    """Defined before results; complexity priority orders rows within each family."""
    eps_units=24. if unit=="h" else 1.
    if family=="PLSR":
        params=[{"ncomp":i} for i in [1,3,5]]
    elif family=="ENET":
        params=[{"alpha":a,"lambda":l} for l,a in product([.1,.01],[0,.75])]
    elif family=="SVR":
        params=[{"cost":c,"gamma_factor":g,"gamma":g/p,"epsilon":e*eps_units} for c,g,e in product([1,10],[.1,1],[.3,.1])]
    elif family=="RF":
        m=sorted({min(p,max(1,math.floor(k*math.sqrt(p)))) for k in [1,2]})
        params=[{"nodesize":n,"mtry":k} for n,k in product([12,5],m)]
    elif family=="XGB":
        params=[{"max_depth":d,"nrounds":n,"eta":.1} for d,n in product([2,4],[50,150])]
    elif family=="ANN":
        params=[{"n_pc":n,"hidden_units":3,"decay":v} for n,v in product([3,5],[.1,.01])]
    if budget=="smoke_one":
        # A priori one setting per family/representation; has no access to y or model errors.
        return params[:1]
    if budget=="smoke_two": return params[:2]
    require(budget=="generic_full",f"Unknown grid budget {budget}")
    return params


def validate_parameters(family, pars, p):
    keys={"PLSR":{"ncomp"},"ENET":{"alpha","lambda"},"SVR":{"cost","epsilon","gamma_factor","gamma"},
          "RF":{"mtry","nodesize"},"XGB":{"max_depth","eta","nrounds"},"ANN":{"n_pc","hidden_units","decay"}}
    require(set(pars)==keys[family],f"Invalid {family} parameter names")
    for key,x in pars.items():
        require(type(x) in (float,int) and math.isfinite(x),f"Invalid {key} value")
        if key in {"ncomp","mtry","nodesize","max_depth","nrounds","n_pc","hidden_units"}:
            require(type(x) is int and x>=1,f"Expected positive integer for {key}")
        elif key=="alpha":require(0<=x<=1,"alpha outside [0,1]")
        elif key in {"epsilon","decay"}:require(x>=0,f"{key} must be nonnegative")
        else:require(x>0,f"{key} must be positive")
    if family=="RF":require(pars["mtry"]<=p,"mtry exceeds retained dimension")
    if family=="SVR":require(math.isclose(pars["gamma"],pars["gamma_factor"]/p,rel_tol=1e-12),"gamma must equal gamma_factor / retained p")


def candidates(cfg,p,unit):
    families=cfg["families"]
    require(isinstance(families,list) and families and len(families)==len(set(families)) and all(f in FAMILY_ORDER for f in families),"Unknown or duplicate selected families")
    require(cfg.get("preset") in ("common","complete","custom"),"Invalid preset")
    if cfg["preset"]!="custom":
        want=FAMILY_ORDER[:4] if cfg["preset"]=="common" else FAMILY_ORDER
        require(set(want)==set(families),"Selected families differ from the named preset")
    reps=cfg["preprocessing"]
    require(isinstance(reps,list) and reps and all(x in PREPROCESS for x in reps) and len(set(reps))==len(reps),"Unknown or duplicate spectral representation")
    overrides=cfg.get("family_grids", {})
    require(isinstance(overrides,dict) and set(overrides)<=set(families),"Unknown per-family grid")
    out=[]
    for family in FAMILY_ORDER:
        if family not in families: continue
        rule=overrides.get(family,{})
        require(isinstance(rule,dict) and set(rule)<= {"preprocessing","parameters"},"Invalid per-family override keys")
        methods=rule.get("preprocessing",reps)
        require(isinstance(methods,list) and methods and len(set(methods))==len(methods) and set(methods)<=set(reps),"Per-family representations must belong to the declared project set")
        default=param_grid(family,p,unit,cfg["grid_budget"])
        settings=rule.get("parameters",default)
        require(isinstance(settings,list) and settings,"Empty family parameter list")
        seen=set()
        rank=0
        for param in settings:
            require(isinstance(param,dict),"Parameters must be JSON objects")
            if family=="SVR" and "gamma" not in param and "gamma_factor" in param:
                param={**param,"gamma":param["gamma_factor"]/p}
            validate_parameters(family,param,p)
            encoded=json.dumps(param,sort_keys=True,separators=(",",":"),allow_nan=False)
            require(encoded not in seen,"Duplicate parameter combination")
            seen.add(encoded)
            for pre in PREPROCESS:
                if pre in methods:
                    rank+=1
                    out.append(dict(config_id=f"{family}_{rank:03}",family_id=family,preproc_id=pre,
                                    tie_rank=rank,params_json=encoded))
    out.append(dict(config_id="MEAN_001",family_id="MEAN",preproc_id="NONE",tie_rank=1,params_json="{}"))
    return out


def _freeze(cfg_path,out):
    cfg=read_json(cfg_path)
    base=cfg_path.parent
    run=(base/cfg["u2_run"]).resolve(strict=True)
    receipt=read_json(run/"run_manifest.json")
    expected=cfg.get("u2_manifest_sha256")
    if expected: require(sha(run/"run_manifest.json")==expected,"U2 manifest identity has changed")
    used=["observations.csv","spectra.csv","axis.csv","members.csv","config.snapshot.json","summary.json"]
    digests={}
    for name in used:
        value=sha(run/name)
        require(value==receipt["outputs_sha256"].get(name),f"U2 artifact checksum mismatch: {name}")
        digests[name]=value
    uc=read_json(run/"config.snapshot.json")
    require(uc.get("mode")=="training_input","U2 output not configured for training input")
    require(uc["input"]["axis_unit"]=="cm^-1" and uc["input"]["signal_unit"]=="absorbance" and uc["input"]["preprocessing_applied"] is False, "Training requires original absorbance and cm^-1")
    obs=unique(rows(run/"observations.csv"),"observation_id")
    require(obs,"No observations")
    groups={i:v["group_id"] for i,v in obs.items()}
    design=cfg["design"]
    require(design in ("group_nested","group_holdout"),"Unknown evaluation design")
    require(type(cfg["seed"]) is int and 1<=cfg["seed"]<=2147483646,"Use a positive R-compatible integer seed")
    raw_ids=set(obs); selected=set(raw_ids); source_manifest=None
    if cfg.get("development_partition"):
        # Check identity and groups; excluded rows never enter training/score files.
        ref=cfg["development_partition"]; pp=(base/ref["path"]).resolve(strict=True)
        actual=sha(pp);require(actual==ref["sha256"],"Development partition digest mismatch")
        index=unique(rows(pp),"observation_id")
        require(index.keys()==raw_ids and all(v["group_id"]==groups[i] for i,v in index.items()),"Prior allocation does not match U2 observation IDs/groups")
        selected={i for i,x in index.items() if x["frozen_partition"]==ref["value"]}
        require({groups[i] for i in selected}.isdisjoint(groups[i] for i in raw_ids-selected),"Prior split crosses group boundaries")
        source_manifest={"path":str(pp),"sha256":actual,"retained_partition":ref["value"],"omitted_count":len(raw_ids-selected)}
    require(selected,"No rows selected")
    selected_obs={i:obs[i] for i in sorted(selected)}
    semantics={}
    for k in SEMANTIC_FIELDS:
        vals={v[k] for v in selected_obs.values()}
        require(len(vals)==1 and "" not in vals,f"One evidenced {k} required, found {vals}")
        semantics[k]=vals.pop()
    require(semantics["group_basis"] in ("verified_source","verified_code") and all(groups[i] for i in selected),"Unknown sources: only verified source or declared verified-code evaluation is available")
    require(semantics["group_basis"]==cfg.get("accepted_group_basis"),"Evaluation group level requires explicit acceptance")
    kind,unit=semantics["time_kind"],semantics["time_unit"]
    require((kind=="elapsed" and unit in ("h","d")) or (kind=="relative_sampling_day" and unit=="day_index"),"Invalid time unit / origin combination")
    source_by_sample=defaultdict(set)
    for i,x in selected_obs.items():
        require(x["label_status"]=="available" and x["entry_role"]!="file_record_only",f"{i}: missing label or unconfirmed observation grain")
        if x.get("sample_id"): source_by_sample[x["sample_id"]].add(groups[i])
    require(all(len(v)==1 for v in source_by_sample.values()),"Same sample assigned to conflicting source groups")
    members=rows(run/"members.csv")
    require(set(unique(members,"spectrum_id")) and {row["observation_id"] for row in members}==raw_ids,"U2 raw-member map incomplete or repeated")
    sealed=set()
    if design=="group_holdout":
        all_groups=set(groups[i] for i in selected)
        spec=cfg.get("holdout",{})
        require(bool("group_ids" in spec)!=bool("fraction" in spec),"Declare exactly one fixed holdout group rule")
        if "group_ids" in spec:
            held=spec["group_ids"]
            require(isinstance(held,list) and len(held)==len(set(held)) and set(held)<all_groups,"Invalid predeclared holdout IDs")
        else:
            frac=spec["fraction"];require(0<frac<1,"Invalid holdout fraction")
            n=max(1,round(frac*len(all_groups)))
            held=random.Random(derived_seed(cfg["seed"],"holdout")).sample(sorted(all_groups),n)
        sealed={i for i in selected if groups[i] in held}
        require(sealed and sealed!=selected,"Empty holdout or development set")
    dev={i:x for i,x in selected_obs.items() if i not in sealed}
    require(all(math.isfinite(float(x["time_value"])) for x in dev.values()),"Development targets must be finite")
    spec=rows(run/"axis.csv")
    features=list(unique(spec,"feature_id"));axis=np.array([float(x["wavenumber_cm_1"]) for x in spec])
    require(len(axis)>=2 and np.isfinite(axis).all() and np.all(np.diff(axis)>0),"Axis must be finite ascending; preserve original positions")
    win=cfg.get("window")
    if win is not None:
        require(isinstance(win,list) and len(win)==2 and all(math.isfinite(v) for v in win) and win[0]<win[1],"Invalid open window")
    mask=np.ones(len(axis),dtype=bool) if win is None else (axis>win[0])&(axis<win[1])
    p=int(sum(mask));require(p>=2,"Insufficient retained variables")
    tol=float(cfg.get("spacing_atol",1e-6));require(math.isfinite(tol) and tol>=0,"Invalid axis spacing tolerance")
    for pre in cfg["preprocessing"]:
        if pre.startswith("D2_"):
            width=int(pre.split("_")[1]);delta=np.diff(axis)
            require(len(axis)>=width and np.ptp(delta)<=tol,"SG requires a sufficiently long, uniform full spectral axis")
    grid=candidates(cfg,p,unit)
    part,inner,info=make_indices(dev,cfg,design)
    task_cap=cfg.get("max_inner_fits",20000)
    expected_tasks=(len(grid)-1)*sum(s["inner_folds"] for s in info)
    require(type(task_cap) is int and 0<expected_tasks<=task_cap,f"Scheduled {expected_tasks} non-baseline inner fits exceed budget {task_cap}")
    if sealed: (out/"sealed").mkdir()
    data_by_id={}
    with (run/"spectra.csv").open(encoding="utf-8-sig",newline="") as f:
        rd=csv.reader(f);require(next(rd)==["spectrum_id",*features],"Feature order differs from named U2 axis")
        seen=set()
        for row in rd:
            i=row[0];require(i not in seen,"Repeated spectrum ID")
            seen.add(i)
            if i not in selected: continue
            require(len(row)==len(features)+1 and np.isfinite(np.asarray(row[1:],dtype=float)).all(),f"Invalid spectral values for {i}")
            data_by_id[i]=row
        require(seen==raw_ids,"U2 spectra and observation identities differ")
    def spectra(file,idents):
        with file.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerow(["spectrum_id",*features]);w.writerows(data_by_id[i] for i in sorted(idents))
    spectra(out/"spectra.csv",dev);write_rows(out/"axis.csv",["feature_id","wavenumber_cm_1"],spec)
    write_rows(out/"observations.csv",OBS_FIELDS,(dev[i] for i in sorted(dev)))
    if sealed:
        spectra(out/"sealed"/"holdout_spectra.csv",sealed)
        write_rows(out/"sealed"/"holdout_groups.csv",["observation_id","group_id"],(obs[i] for i in sorted(sealed)))
        write_rows(out/"sealed"/"holdout_y.csv",OBS_FIELDS,(obs[i] for i in sorted(sealed)))
    write_rows(out/"partitions.csv",["scope","repeat_id","outer_fold","observation_id","role"],part)
    write_rows(out/"inner.csv",["scope","inner_fold","observation_id","role"],inner)
    write_rows(out/"candidates.csv",list(grid[0]),grid)
    settings={"project_id":uc["project_id"],"run_name":cfg["name"],"synthetic":bool(uc.get("synthetic",False)),**semantics,
              "design":design,"seed":cfg["seed"],"family_order":[f for f in FAMILY_ORDER if f in cfg["families"]],
              "near_optimal_fraction":0.01,"window":win,"axis_atol":1e-6,"spacing_atol":tol,"axis_unit":"cm^-1","signal_unit":"absorbance",
              "n_features_full":len(axis),"n_features_selected":p,"development_n":len(dev),"holdout_n":len(sealed),
              "max_inner_fits":task_cap,"scheduled_nonbaseline_inner_fits":expected_tasks,
              "group_count":len(set(groups[i] for i in dev)),"minimum_training_time":min(float(x["time_value"]) for x in dev.values()),
              "maximum_training_time":max(float(x["time_value"]) for x in dev.values()),"folds":info,
              "index_policy":"Randomized group order; balance development strata by equal-width time bins; inner bins recomputed in each outer-train only. Holdout allocated without outcome values.",
              "selection":"Complete inner OOF RMSE, then family choice within relative 1% of minimum; Mean diagnostic only."}
    acquisition = uc.get("acquisition")
    if not isinstance(acquisition, dict):
        acquisition = {}
    settings["acquisition"] = {key: acquisition.get(key) for key in ("instrument", "evidence", "source")}
    write_json(out/"settings.json",settings)
    files={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
    write_json(out/"freeze_manifest.json",{"config":cfg,"config_path":str(cfg_path),"config_sha256":sha(cfg_path),"u2_manifest_sha256":sha(run/"run_manifest.json"),
                                         "u2_source":str(run),"u2_source_hashes":digests,"development_filter":source_manifest,
                                         "frozen_sha256":files,"stage":"U3 freeze before any model fit"})


def freeze(config_path:Path,output_dir:Path)->Path:
    cfg=Path(config_path).resolve(strict=True);dest=Path(output_dir).resolve()
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise FileExistsError(f"Frozen destination must be new or empty: {dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".freeze-") as tmp:
        payload=Path(tmp)/"data";payload.mkdir();_freeze(cfg,payload)
        if dest.exists():dest.rmdir()
        payload.rename(dest)
    return dest


