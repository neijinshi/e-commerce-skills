#!/usr/bin/env python3
"""Regression test for amazon-competitor-analysis."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="cp_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "competitor_matrix.py"),
           "--input", os.path.join(HERE, "sample_competitors.csv"), "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "competitor_analysis.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        actual = got["summary"].get(k)
        if isinstance(v, float):
            if actual is None or abs(actual - v) > 0.001:
                failures.append(f"summary.{k}: got {actual}, want {v}")
        elif actual != v:
            failures.append(f"summary.{k}: got {actual}, want {v}")
    if got.get("top3") != exp["top3"]:
        failures.append(f"top3: got {got.get('top3')}, want {exp['top3']}")
    opps = [a["attribute"] for a in got.get("opportunities", [])]
    for o in exp["opportunities"]:
        if o not in opps:
            failures.append(f"missing opportunity {o}; got {opps}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-competitor-analysis")


if __name__ == "__main__":
    main()
