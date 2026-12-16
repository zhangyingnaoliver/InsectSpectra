"""Copy a local source or explicitly retrieve the pinned public file. Never extract it."""
from pathlib import Path
import argparse, hashlib, tempfile, shutil, json, urllib.request

URL = "https://researchdata.gla.ac.uk/2318/1/MIRS_Cx_pipiens_age.zip"
ROOT = Path(__file__).resolve().parent

def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--local", type=Path)
    g.add_argument("--download", action="store_true", help="Connect to Glasgow's repository")
    p.add_argument("--to", type=Path, required=True)
    args = p.parse_args()
    dest = args.to.resolve()
    if dest.is_relative_to(ROOT) or dest.exists():
        p.error("Choose a new file outside the bundle.")
    pins = json.loads((ROOT/"case/templates/identity.json").read_text("utf-8-sig"))
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryFile(dir=dest.parent) as tmp:
        with (args.local.open("rb") if args.local else urllib.request.urlopen(URL, timeout=60)) as src:
            if args.download and not src.geturl().startswith("https://"):
                raise RuntimeError("Refusing insecure redirection")
            h = hashlib.sha256()
            while block := src.read(1 << 20):
                h.update(block)
                tmp.write(block)
                if tmp.tell() > 512 * 1024**2:
                    raise RuntimeError("Unexpected file size")
        if h.hexdigest() != pins["zip_sha256"]:
            raise RuntimeError("Archive differs from recorded source. Review version before proceeding.")
        tmp.seek(0)
        with dest.open("xb") as out:
            shutil.copyfileobj(tmp, out)
    print("SHA-256", h.hexdigest(), "verified", dest.name)

if __name__ == "__main__":
    main()
