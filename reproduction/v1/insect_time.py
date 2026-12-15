"""Preserve the V1.0 command while delegating to the paper review entry point."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().with_name("insect_spectra.py")), run_name="__main__")
