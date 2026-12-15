"""Non-mutating interface tests. Run with python -B test_entry.py."""
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent / 'v1'
for args in [('--help',), ('doctor',), ('prepare', '--help'), ('train', '--help'), ('predict', '--help')]:
    answers = []
    for program in ('insect_spectra.py', 'insect_time.py'):
        p = subprocess.run([sys.executable, '-B', '-X', 'utf8', program, *args], cwd=ROOT,
                           capture_output=True, encoding='utf-8')
        if p.returncode:
            raise SystemExit(p.stderr or p.stdout)
        answers.append(p.stdout)
    if answers[0] != answers[1]:
        raise SystemExit('Command mismatch: ' + repr(args))
    if args == ('doctor',) and not json.loads(answers[0])["matches_tested_environment"]:
        raise SystemExit("Dependency mismatch")
    print('PASS', *args)
