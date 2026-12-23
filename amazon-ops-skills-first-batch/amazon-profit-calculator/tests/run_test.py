#!/usr/bin/env python3
"""Regression test for amazon-profit-calculator."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="profit_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "profit_calculator.py"),
           "--input", os.path.join(HERE, "sample_profit_input.csv"), "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "profit_model.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    by_sku = {p["sku"]: p for p in got["products"]}
    failures = []
    for sku, fields in exp["products"].items():
        if sku not in by_sku:
            failures.append(f"missing SKU {sku}")
            continue
        for key, want in fields.items():
            actual = by_sku[sku].get(key)
            if isinstance(want, float):
                if actual is None or abs(actual - want) > 0.002:
                    failures.append(f"{sku}.{key}: got {actual}, want {want}")
            elif actual != want:
                failures.append(f"{sku}.{key}: got {actual}, want {want}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-profit-calculator")


if __name__ == "__main__":
    main()
