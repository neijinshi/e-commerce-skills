#!/usr/bin/env python3
"""Run every skill's regression test and print a summary."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    skills = sorted(d for d in os.listdir(ROOT)
                    if d.startswith("amazon-") and os.path.isdir(os.path.join(ROOT, d)))
    failed = []
    for d in skills:
        test = os.path.join(ROOT, d, "tests", "run_test.py")
        if not os.path.exists(test):
            print(f"SKIP {d} (no tests/run_test.py)")
            continue
        proc = subprocess.run([sys.executable, test], capture_output=True, text=True)
        out = (proc.stdout or "").strip().splitlines()
        last = out[-1] if out else ""
        if proc.returncode == 0:
            print(f"PASS {d}")
        else:
            print(f"FAIL {d}: {last}")
            for line in out[-8:]:
                print("   ", line)
            if proc.stderr:
                print("   ", proc.stderr.strip().splitlines()[-1])
            failed.append(d)
    print(f"\n{len(skills) - len(failed)}/{len(skills)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
