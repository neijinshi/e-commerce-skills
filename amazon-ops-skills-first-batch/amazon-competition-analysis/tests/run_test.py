#!/usr/bin/env python3
"""Regression test driven by tests/expected_results.json (_test + checks)."""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def resolve(obj, path):
    cur = obj
    for part in path.split("."):
        m = re.match(r"^([^\[]*)((\[\d+\])*)$", part)
        if not m:
            return None
        key, idx = m.group(1), m.group(2)
        if key:
            if isinstance(cur, list) and key.isdigit():
                i = int(key)
                if i >= len(cur):
                    return None
                cur = cur[i]
                continue
            if not isinstance(cur, dict) or key not in cur:
                return None
            cur = cur[key]
        for i in re.findall(r"\[(\d+)\]", idx):
            i = int(i)
            if not isinstance(cur, list) or i >= len(cur):
                return None
            cur = cur[i]
    return cur


def ok_value(actual, want, tol):
    if isinstance(want, bool):
        return actual is want
    if isinstance(want, (int, float)) and not isinstance(want, bool):
        return isinstance(actual, (int, float)) and actual is not None and abs(actual - want) <= tol
    return actual == want


def main():
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    spec = exp["_test"]
    out = tempfile.mkdtemp(prefix="skill_test_")
    cmd = [sys.executable, os.path.join(SKILL, "scripts", spec["script"])]
    for a in spec["args"]:
        cmd.append(a.replace("{HERE}", HERE).replace("{OUT}", out))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    got = json.load(open(os.path.join(out, spec["json"]), encoding="utf-8"))
    files = os.listdir(out)
    failures = []
    if not any(f.endswith(".xlsx") for f in files):
        failures.append("no .xlsx output produced")
    if not any(f.endswith(".md") for f in files):
        failures.append("no .md output produced")
    for chk in exp["checks"]:
        actual = resolve(got, chk["path"])
        if "contains" in chk:
            want = chk["contains"]
            ok = (isinstance(actual, list) and want in actual) or (isinstance(actual, str) and want in actual)
            if not ok:
                failures.append(f"{chk['path']}: {want!r} not in {actual!r}")
        elif "not_contains" in chk:
            want = chk["not_contains"]
            if isinstance(actual, list) and want in actual:
                failures.append(f"{chk['path']}: unexpected {want!r}")
        else:
            want = chk["value"]
            tol = chk.get("tol", 0.01)
            if not ok_value(actual, want, tol):
                failures.append(f"{chk['path']}: got {actual!r}, want {want!r}")
    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print(f"PASS: {os.path.basename(SKILL)}")


if __name__ == "__main__":
    main()
