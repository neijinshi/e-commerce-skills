#!/usr/bin/env python3
"""Regression test for amazon-keyword-research."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="kw_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "keyword_library.py"),
           "--input", os.path.join(HERE, "sample_keywords.csv"),
           os.path.join(HERE, "sample_keywords_2.csv"),
           "--outdir", out, "--brands", "BrandX", "--target-acos", "0.20"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "keyword_library.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        if got["summary"].get(k) != v:
            failures.append(f"summary.{k}: got {got['summary'].get(k)}, want {v}")
    by_kw = {x["keyword"]: x for x in got["keywords"]}
    for kw, cat in exp["categories"].items():
        actual = by_kw.get(kw, {}).get("category_cn")
        if actual != cat:
            failures.append(f"{kw}.category: got {actual}, want {cat}")
    for kw, fields in exp["merged"].items():
        for f, want in fields.items():
            actual = by_kw.get(kw, {}).get(f)
            if actual is None or abs(actual - want) > 0.01:
                failures.append(f"{kw}.{f}: got {actual}, want {want}")
    opps = sorted([x["keyword"] for x in got["keywords"] if x["is_opportunity"]])
    if opps != sorted(exp["opportunities"]):
        failures.append(f"opportunities: got {opps}, want {sorted(exp['opportunities'])}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-keyword-research")


if __name__ == "__main__":
    main()
