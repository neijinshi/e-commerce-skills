#!/usr/bin/env python3
"""Regression test for amazon-ads-search-term-analysis."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="ads_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "analyze_search_terms.py"),
           "--input", os.path.join(HERE, "sample_search_terms.csv"), "--outdir", out, "--target-acos", "0.20"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "analysis.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["meta"].items():
        if got.get("meta", {}).get(k) != v:
            failures.append(f"meta.{k}: got {got.get('meta', {}).get(k)}, want {v}")
    for k, v in exp["totals"].items():
        actual = got.get("totals", {}).get(k)
        if actual is None or abs(actual - v) > 0.01:
            failures.append(f"totals.{k}: got {actual}, want {v}")
    neg = sorted(n["term"] for n in got.get("negatives", []))
    if neg != sorted(exp["negative_terms"]):
        failures.append(f"negatives: got {neg}, want {exp['negative_terms']}")
    harv = sorted(h["term"] for h in got.get("harvest", []))
    if harv != sorted(exp["harvest_terms"]):
        failures.append(f"harvest: got {harv}, want {exp['harvest_terms']}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-ads-search-term-analysis")


if __name__ == "__main__":
    main()
