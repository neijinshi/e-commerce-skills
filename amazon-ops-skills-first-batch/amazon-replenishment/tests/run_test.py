#!/usr/bin/env python3
"""Regression test for amazon-replenishment."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="rp_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "replenishment.py"),
           "--input", os.path.join(HERE, "sample_inventory.csv"),
           "--today", "2026-12-14", "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "replenishment_plan.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        if got["summary"].get(k) != v:
            failures.append(f"summary.{k}: got {got['summary'].get(k)}, want {v}")
    by = {x["sku"]: x for x in got["plan"]}
    for sku, fields in exp["plan"].items():
        if sku not in by:
            failures.append(f"missing SKU {sku}")
            continue
        for k, want in fields.items():
            actual = by[sku].get(k)
            if isinstance(want, float):
                if actual is None or abs(actual - want) > 0.05:
                    failures.append(f"{sku}.{k}: got {actual}, want {want}")
            elif actual != want:
                failures.append(f"{sku}.{k}: got {actual}, want {want}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-replenishment")


if __name__ == "__main__":
    main()
