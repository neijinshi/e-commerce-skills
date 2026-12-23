#!/usr/bin/env python3
"""Regression test for amazon-review-insights."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="rv_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "review_insights.py"),
           "--input", os.path.join(HERE, "sample_reviews.csv"),
           "--returns", os.path.join(HERE, "sample_returns.csv"),
           "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "review_insights.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        actual = got["summary"].get(k)
        if isinstance(v, float):
            if actual is None or abs(actual - v) > 1e-4:
                failures.append(f"summary.{k}: got {actual}, want {v}")
        elif actual != v:
            failures.append(f"summary.{k}: got {actual}, want {v}")
    nt = got["negative_themes"][0] if got["negative_themes"] else {}
    if nt.get("theme") != exp["negative_top"]["theme"] or nt.get("mentions") != exp["negative_top"]["mentions"]:
        failures.append(f"negative top: got {nt.get('theme')}/{nt.get('mentions')}, want {exp['negative_top']}")
    pt = got["positive_themes"][0] if got["positive_themes"] else {}
    if pt.get("theme") != exp["positive_top"]["theme"] or pt.get("mentions") != exp["positive_top"]["mentions"]:
        failures.append(f"positive top: got {pt.get('theme')}/{pt.get('mentions')}, want {exp['positive_top']}")
    rt = got["returns"][0] if got["returns"] else {}
    if rt.get("reason") != exp["return_top"]["reason"] or rt.get("records") != exp["return_top"]["records"] or abs(rt.get("refund", 0) - exp["return_top"]["refund"]) > 0.01:
        failures.append(f"return top: got {rt}, want {exp['return_top']}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-review-insights")


if __name__ == "__main__":
    main()
