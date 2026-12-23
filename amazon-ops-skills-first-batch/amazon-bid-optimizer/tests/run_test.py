#!/usr/bin/env python3
"""Regression test for amazon-bid-optimizer."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="bo_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "bid_optimizer.py"),
           "--input", os.path.join(HERE, "sample_keywords.csv"), "--outdir", out, "--target-acos", "0.20"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "bid_optimizer.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        if got["summary"].get(k) != v:
            failures.append(f"summary.{k}: got {got['summary'].get(k)}, want {v}")
    by = {x["keyword"]: x for x in got["keywords"]}
    for kw, fields in exp["keywords"].items():
        if kw not in by:
            failures.append(f"missing keyword {kw}")
            continue
        for k, want in fields.items():
            actual = by[kw].get(k)
            if isinstance(want, float):
                if actual is None or abs(actual - want) > 0.02:
                    failures.append(f"{kw}.{k}: got {actual}, want {want}")
            elif actual != want:
                failures.append(f"{kw}.{k}: got {actual}, want {want}")
    byc = {b["campaign"]: b for b in got["campaign_budget"]}
    for camp, fields in exp["budget"].items():
        for k, want in fields.items():
            actual = byc.get(camp, {}).get(k)
            if isinstance(want, float):
                if actual is None or abs(actual - want) > 0.05:
                    failures.append(f"budget.{camp}.{k}: got {actual}, want {want}")
            elif actual != want:
                failures.append(f"budget.{camp}.{k}: got {actual}, want {want}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-bid-optimizer")


if __name__ == "__main__":
    main()
