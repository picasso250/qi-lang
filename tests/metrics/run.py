#!/usr/bin/env python3
"""On-demand Qi metrics and backend-parity checks; not part of default test.py."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    for program, args in [('measure.py', ['--qi-only']), ('test_verifier.py', []), ('test_bootstrap.py', []), ('test_source_bootstrap.py', []), ('test_line_counts.py', []), ('test_asm_only.py', []), ('test_structured_asm.py', []), ('test_fstrings.py', []), ('../agent_bench/test_harness.py', [])]:
        ret = subprocess.call([sys.executable, str(Path(__file__).parent / program), *args])
        if ret != 0:
            raise SystemExit(ret)
