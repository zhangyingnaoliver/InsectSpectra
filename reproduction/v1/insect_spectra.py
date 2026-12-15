"""Single local command for preparing spectra, training, predicting and verifying a runtime."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"


def doctor():
    parser = argparse.ArgumentParser(description="Validate this installation against the tested dependency versions")
    parser.add_argument("--rscript")
    parser.add_argument("--out", type=Path, help="Optional new JSON file to save the diagnostic")
    args = parser.parse_args(sys.argv[2:])
    if args.out and args.out.exists():
        parser.error("Choose a new diagnostic file")
    sys.path.insert(0, str(APP))
    from insect_spectra.runtime import r_command, r_environment, run_r
    baseline = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))
    try:
        import numpy
        np_version = numpy.__version__
    except ImportError:
        np_version = None
    same = {}
    try:
        cmd = r_command(args.rscript)
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            run_r(cmd, APP/"engine"/"capture_runtime.R", [work/"r.json"], r_environment(APP), work/"r.log")
            runtime = json.loads((work/"r.json").read_text(encoding="utf-8"))
        found = runtime["packages"]
        same = {name: {"expected": expected, "observed": found.get(name, {}).get("version")}
                for name,expected in baseline["r_packages"].items() if found.get(name,{}).get("version") != expected}
        r_version = runtime["R"]
        r_error = None
    except (OSError,ValueError) as exc:
        r_error = str(exc)
        r_version = None
    result = dict(python=platform.python_version(), numpy=np_version, R=r_version, package_differences=same, R_error=r_error,
                  python_executable=str(Path(sys.executable).resolve()))
    matched = r_version==baseline["R"] and not same and np_version==baseline["numpy"] and platform.python_version()==baseline["python"]
    result["matches_tested_environment"]=matched
    text=json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf-8") as f: f.write(text+"\n")
    print(text)
    return 0 if matched else 1


def main():
    menu=argparse.ArgumentParser(description="昆虫发育光谱分析与时间预测软件 V1.0")
    menu.add_argument("task",choices=["prepare","train","predict","doctor"],help="数据准备、训练比较、无标签预测、依赖检查")
    task=menu.parse_args(sys.argv[1:2]).task
    if task=="doctor":
        return doctor()
    tool=APP/("prepare.py" if task=="prepare" else "model.py")
    args=([] if task=="prepare" else [task])+sys.argv[2:]
    return subprocess.run([sys.executable,"-B","-X","utf8",str(tool),*args],check=False).returncode

if __name__=="__main__":
    raise SystemExit(main())
