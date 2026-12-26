"""Runs the end-to-end tests.

`python e2e` runs all of them, `python e2e test_pages` one file.
"""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FOLDER = Path(__file__).resolve().parent


def run(name):
    """Runs one test file in its own process and returns its exit code.

    Its output is printed in one piece.
    """
    done = subprocess.run(
        [sys.executable, "-m", "unittest", "-v", name],
        cwd=FOLDER,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    )
    print(f"===== {name}\n{done.stdout}", flush=True)
    return done.returncode


def main():
    names = sys.argv[1:] or sorted(path.stem for path in FOLDER.glob("test_*.py"))
    # On Linux every file has its own hidden screen. Elsewhere they share one keyboard and mouse.
    workers = os.cpu_count() if sys.platform.startswith("linux") else 1
    with ThreadPoolExecutor(workers) as pool:
        codes = list(pool.map(run, names))
    failed = [name for name, code in zip(names, codes) if code]
    print("FAILED: " + ", ".join(failed) if failed else "All end-to-end tests passed.")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
