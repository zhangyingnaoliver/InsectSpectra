"""Offline integrity checks and reproduction workflows for InsectSpectra V1.0."""
from pathlib import Path
import argparse, csv, hashlib, json, math, os, shutil, subprocess, sys

HERE = Path(__file__).resolve().parent
if not __debug__ or sys.flags.optimize:
    raise RuntimeError("Use normal Python without -O.")

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def read(p):
    return json.loads(p.read_text("utf-8-sig"))

def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def by_id(p, id_column):
    tab = rows(p)
    obj = {r[id_column]: r for r in tab}
    need(len(tab) == len(obj) and all(obj), "Invalid IDs in " + p.name)
    return obj

def verify():
    pinned = read(HERE / "SHA256.json")
    files = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*")
             if p.is_file() and p != HERE / "SHA256.json" and "__pycache__" not in p.parts}
    need(files == set(pinned), "Files missing or extra: " + repr(sorted(files ^ set(pinned))))
    for name, expected in pinned.items():
        need(digest(HERE / name) == expected, "Changed file: " + name)
    return len(files)

def call(name, cwd, *args):
    cmd = [sys.executable, "-B", "-X", "utf8", *map(str, args)]
    log = out / (name + ".log")
    with log.open("xb") as f:
        f.write((json.dumps(cmd, ensure_ascii=False) + "\n").encode("utf8"))
        f.flush()
        result = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    need(result.returncode == 0, "See " + str(log))

def check_output(tag, predictions, model):
    call(tag, out, HERE/"result_check/result_check.py", "unlabelled",
         "--input", predictions, "--metadata", model/"metadata.json", "--out", tag)
    return by_id(out/tag/"checks.csv", "spectrum_id")

def demo():
    call("prepare", app, "insect_spectra.py", "prepare", "--config", "demo/raw/config.json", "--out", "demo-prepared")
    call("train", app, "insect_spectra.py", "train", "--config", "demo/train.json", "--out", "demo-trained")
    call("predict", app, "insect_spectra.py", "predict", "--model", "demo-trained/model",
         "--spectra", "demo/unlabelled/batch.csv", "--axis", "demo/unlabelled/axis.csv",
         "--axis-unit", "cm^-1", "--signal-unit", "absorbance", "--out", "demo-predictions")
    checks = check_output("demo_check", app/"demo-predictions/predictions.csv", app/"demo-trained/model")
    fit = app/"demo-trained/fit"
    log = rows(fit/"fit_log.csv")
    need(len(log) == 165 and all(r["status"] == "ok" for r in log), "Inspect simulated fit log")
    n = len(rows(fit/"predictions.csv"))
    need(n == 768 and len(checks) == 3, "Unexpected demo size")
    return dict(simulated=True, fits=len(log), evaluation_rows=n, unlabelled=len(checks))

def evaluation():
    target = HERE/"evaluation/predictions.csv"
    call("audit",out,HERE/"result_check/result_check.py","evaluation","--input",target,
         "--metadata",HERE/"model/metadata.json","--out","evaluation_check")
    checked = rows(out/"evaluation_check/checks.csv")
    original = rows(target)
    key = lambda r: (r["object"], r["observation_id"])
    bykey = {key(r): r for r in checked}
    need(len(original)==len(checked)==len(bykey)==1392,"Review evaluation rows")
    ref = by_id(HERE/"display/Fig2_scored174.csv","observation_id")
    flags = {}
    for r in original:
        c = bykey[key(r)]
        i = r["observation_id"]
        need(i in ref and all(c[k]==v for k,v in r.items()),"Review original fields")
        y = float(r["predicted"])
        need(float(r["observed"])==float(ref[i]["reference_day"]), "Review reference")
        need(c["check_negative_elapsed"]==str(y<0).upper() and
             c["check_outside_range"]==str(y<1 or y>79).upper(),"Review flags")
        tag=r["object"]
        flags[tag]=flags.get(tag,0)+int(y<0)
        if tag=="SELECTOR":
            need(c["check_alias_of"]=="ENET" and y==float(bykey["ENET",i]["predicted"])
                 and abs(y-float(ref[i]["predicted"]))<=1e-10, "Alias or figure mismatch")
    need(flags["SELECTOR"]==13 and flags["ENET"]==13, "Review aliases")
    return dict(rows=len(checked), unique_spectra=len(ref), negative_by_label=flags,
                selector_alias="ENET", distinct_model_rows=7*len(ref))

def replay():
    raw = Path(args.archive).resolve(strict=True)
    public = out/"public"
    shutil.copytree(HERE/"case", public)
    call("acquire",out, HERE/"acquire.py", "--local",raw,"--to",public/"MIRS_Cx_pipiens_age.zip")
    call("convert", out, "public/convert_culex.py")
    for branch in ["labeled", "unlabeled"]:
        call("prepare_"+branch, app, "insect_spectra.py", "prepare", "--config",
             "../public/inputs/"+branch+"/prepare.json", "--out", "../public/prepared/"+branch)
    call("freeze", out, "public/refreeze_case.py")
    pins = read(HERE/"expected.json")["public"]
    for path, value in pins.items():
        need(digest(public/path) == value, "Review rebuilt input: " + path)
    # Create an input-only working directory. No age file is passed to predict.
    lane = out/"inputs_only"
    lane.mkdir()
    shutil.copyfile(public/"frozen/axis.csv", lane/"axis.csv")
    model = HERE/"model"
    results = dict(training_repeated=False, public_files_checked=len(pins))
    all_ids = set()
    for key, src, size in [("scored", "frozen/sealed/holdout_spectra.csv", 174),
                           ("separate", "prepared/unlabeled/spectra.csv", 20)]:
        shutil.copyfile(public/src, lane/(key+".csv"))
        call("predict_"+key, lane, app/"insect_spectra.py", "predict", "--model", model,
             "--spectra", key+".csv", "--axis", "axis.csv", "--axis-unit", "cm^-1",
             "--signal-unit", "absorbance", "--organism", "Culex pipiens pipiens",
             "--time-origin", "adult emergence", "--out", out/key)
        file = out/key/"predictions.csv"
        pred = by_id(file, "spectrum_id")
        check = check_output("check_"+key, file, model)
        expected = by_id(HERE/("display/Fig2_scored174.csv" if key=="scored" else "prediction_only20.csv"),
                         "observation_id")
        need(len(pred) == size and pred.keys() == check.keys() == expected.keys(), "ID mismatch")
        need(not all_ids.intersection(pred), "Branch overlap")
        all_ids.update(pred)
        err, neg, beyond = [], [], []
        for id_, r in pred.items():
            value = float(r["prediction"])
            item = check[id_]
            ref = expected[id_]
            need(math.isfinite(value) and float(item["prediction"]) == value, "Changed prediction")
            err.append(abs(value-float(ref["predicted"])))
            neg.append(value < 0)
            beyond.append(value < 1 or value > 79)
            need(str(neg[-1]).upper() == item["check_negative_elapsed"] == ref["negative"].upper(), "Sign mismatch")
            need(str(beyond[-1]).upper() == item["check_outside_range"] == r["outside_training_target_range"].upper()
                 == ref["outside_range"].upper(), "Range mismatch")
        need(all(d <= 1e-10 for d in err), "Numeric mismatch")
        results[key] = dict(n=size, max_absolute_difference=max(err), negative=sum(neg), outside=sum(beyond))
        if key=="scored":
            need(sum(neg)==13, "Incorrect negative count")
            residuals = [float(pred[i]["prediction"])-float(r["reference_day"]) for i,r in expected.items()]
            results[key]["rmse_days"] = math.sqrt(math.fsum(x*x for x in residuals)/size)
            need(round(results[key]["rmse_days"],3)==12.975, "Review error table")
    results["evaluation"]=evaluation()
    return results

def display(tables_only):
    target = out/"display"
    shutil.copytree(HERE/"display", target)
    os.environ.pop("FIG_OUTPUT", None)
    if not tables_only:
        call("figures", target, "draw_figures.py")
    call("tables", target, "rebuild_tables.py")
    pins = read(HERE/"expected.json")["display"]
    differences = [f for f,h in pins.items() if (not tables_only or f.startswith("rebuilt_tables/"))
                   and digest(target/f) != h]
    need(not differences, "Review table/graphics differences: "+repr(differences))
    return dict(table_csv=16, legends=1, figure_files=0 if tables_only else 6)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["verify","demo","replay","display","tables","evaluation"])
    parser.add_argument("--out", type=Path, help="A new directory outside this bundle.")
    parser.add_argument("--archive", type=Path, help="Unmodified Glasgow 2318 ZIP for replay.")
    args = parser.parse_args()
    n = verify()
    if args.task == "verify":
        need(not args.out and not args.archive, "verify takes no paths")
        subprocess.run([sys.executable,"-B","-X","utf8","test_result_check.py"],cwd=HERE/"result_check",check=True)
        print("Verified", n, "pinned files and companion tests.")
    else:
        need(args.out and bool(args.archive) == (args.task=="replay"), "Specify --out, plus --archive only for replay.")
        out = args.out.resolve()
        need(not out.is_relative_to(HERE), "Choose an output directory outside this package.")
        out.mkdir(parents=True, exist_ok=False)
        if args.task in ["demo","replay"]:
            app = out/"v1"
            shutil.copytree(HERE/"v1",app)
            call("environment",app,"insect_spectra.py","doctor","--out",out/"doctor.json")
            need(read(out/"doctor.json")["matches_tested_environment"] is True, "Check doctor.json. Strict replay needs pinned versions.")
            result = demo() if args.task=="demo" else replay()
        elif args.task=="evaluation":
            result = evaluation()
        else:
            result = display(args.task=="tables")
        need(verify()==n, "Input changed")
        report = json.dumps(dict(task=args.task, verified_files=n, result=result),indent=2,allow_nan=False)
        (out/"summary.json").write_text(report+"\n",encoding="utf8")
        print(report)
