#!/usr/bin/env python3
"""Regression test for amazon-daily-report."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="dr_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "daily_report.py"),
           "--input", os.path.join(HERE, "sample_daily.csv"), "--outdir", out, "--target-acos", "0.20"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "daily_report.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        actual = got["summary"].get(k)
        if isinstance(v, float):
            if actual is None or abs(actual - v) > 1e-4:
                failures.append(f"summary.{k}: got {actual}, want {v}")
        elif actual != v:
            failures.append(f"summary.{k}: got {actual}, want {v}")
    top = got["summary"].get("top_anomaly") or {}
    for k, v in exp["top_anomaly"].items():
        actual = top.get(k)
        if isinstance(v, float):
            if actual is None or abs(actual - v) > 0.01:
                failures.append(f"top_anomaly.{k}: got {actual}, want {v}")
        elif actual != v:
            failures.append(f"top_anomaly.{k}: got {actual}, want {v}")
    got_keys = [[x["asin"], x["type"]] for x in got["anomalies"]]
    for pair in exp["anomaly_keys"]:
        if pair not in got_keys:
            failures.append(f"missing anomaly {pair}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-daily-report")


if __name__ == "__main__":
    main()
