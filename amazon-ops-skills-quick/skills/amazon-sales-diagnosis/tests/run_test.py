#!/usr/bin/env python3
"""Regression test for amazon-sales-diagnosis."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="sd_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "sales_diagnosis.py"),
           "--input", os.path.join(HERE, "sample_sales_daily.csv"), "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "sales_diagnosis.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        if got["summary"].get(k) != v:
            failures.append(f"summary.{k}: got {got['summary'].get(k)}, want {v}")
    by = {x["asin"]: x for x in got["asin"]}
    for asin, fields in exp["asin"].items():
        if asin not in by:
            failures.append(f"missing ASIN {asin}")
            continue
        for k, want in fields.items():
            if k == "signals":
                actual = [s["signal"] for s in by[asin]["signals"]]
                for s in want:
                    if s not in actual:
                        failures.append(f"{asin}.signals missing {s}; got {actual}")
            else:
                actual = by[asin].get(k)
                if isinstance(want, float):
                    if actual is None or abs(actual - want) > 0.01:
                        failures.append(f"{asin}.{k}: got {actual}, want {want}")
                elif actual != want:
                    failures.append(f"{asin}.{k}: got {actual}, want {want}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-sales-diagnosis")


if __name__ == "__main__":
    main()
