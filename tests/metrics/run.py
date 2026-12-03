#!/usr/bin/env python3
"""Always-on Qi-only verifier; external language tools are optional."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    for program, args in [('measure.py', ['--qi-only']), ('test_verifier.py', []), ('test_fstrings.py', [])]:
        ret = subprocess.call([sys.executable, str(Path(__file__).with_name(program)), *args])
        if ret != 0:
            raise SystemExit(ret)
