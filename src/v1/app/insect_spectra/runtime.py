"""Resolve a local R installation and make the run reproducible across directories."""
import os
from pathlib import Path
import shutil
import subprocess


def r_command(explicit=None):
    override=explicit or os.environ.get("SPECTRA_RSCRIPT")
    if override:
        executable=shutil.which(str(override)) or str(override)
        path=Path(executable)
        if not path.is_file():
            raise ValueError("Rscript was not found: "+str(path))
        return str(path.resolve())
    path=shutil.which("Rscript")
    if path:
        return path
    install=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"R"
    choices=sorted(install.glob("R-*/bin/Rscript.exe"),reverse=True)
    if choices:
        return str(choices[0])
    raise ValueError("Specify --rscript or set SPECTRA_RSCRIPT to the Rscript executable.")


def r_environment(software):
    env=os.environ.copy()
    # Installed R packages can reside in an explicit or application-local library.
    paths=[p for p in env.get("SPECTRA_R_LIBS","").split(os.pathsep) if p]
    paths += [p for p in env.get("R_LIBS","").split(os.pathsep) if p]
    paths.append(str(software.resolve().parent / "R_library"))
    paths=list(dict.fromkeys(p for p in paths if Path(p).is_dir()))
    if paths:
        env["R_LIBS"]=os.pathsep.join(paths)
    if os.name=="nt":
        env.update(LC_ALL="English_United States.utf8",LANG="en_US.UTF-8")
    env.update(OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    return env


def run_r(rscript,script,args,env,log):
    cmd=[rscript,"--vanilla",str(script),*[str(x) for x in args]]
    with log.open("w",encoding="utf-8") as out:
        result=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT,env=env,check=False)
    if result.returncode:
        lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
        raise ValueError(f"{script.name} failed ({result.returncode}).\n"+"\n".join(lines[-15:]))

