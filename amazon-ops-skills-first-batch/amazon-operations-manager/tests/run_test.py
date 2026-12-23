#!/usr/bin/env python3
"""Regression test for amazon-operations-manager."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def main():
    out = tempfile.mkdtemp(prefix="om_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", "action_plan.py"),
           "--input", os.path.join(HERE, "sample_actions.json"), "--outdir", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, "action_plan.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    failures = []
    for k, v in exp["summary"].items():
        actual = got["summary"].get(k)
        if isinstance(v, float):
            if actual is None or abs(actual - v) > 0.01:
                failures.append(f"summary.{k}: got {actual}, want {v}")
        elif actual != v:
            failures.append(f"summary.{k}: got {actual}, want {v}")
    top_ids = [t["rank"] for t in got["summary"]["top3"]]
    by_id = {x["id"]: x for x in got["actions"]}
    top_sorted = [x["id"] for x in sorted(got["actions"], key=lambda z: z["rank"])[:3]]
    if top_sorted != exp["top3_ids"]:
        failures.append(f"top3: got {top_sorted}, want {exp['top3_ids']}")
    for aid, bucket in exp["buckets"].items():
        if by_id.get(aid, {}).get("bucket") != bucket:
            failures.append(f"{aid}.bucket: got {by_id.get(aid, {}).get('bucket')}, want {bucket}")
    for aid, score in exp["scores"].items():
        actual = by_id.get(aid, {}).get("priority_score")
        if actual is None or abs(actual - score) > 0.1:
            failures.append(f"{aid}.score: got {actual}, want {score}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-operations-manager")


if __name__ == "__main__":
    main()
