#!/usr/bin/env python3
"""Regression test for amazon-listing-writer."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPT = os.path.join(SKILL, "scripts", "listing_writer.py")


def run(input_path, outdir, extra=None):
    cmd = [sys.executable, SCRIPT, "--input", input_path, "--outdir", outdir] + (extra or [])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {proc.stderr[-400:]}")
    return json.load(open(os.path.join(outdir, "listing_draft.json"), encoding="utf-8"))


def write_csv(path, header, row):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerow(row)
    return path


def main():
    tmp = tempfile.mkdtemp(prefix="lw_test_")
    failures = []

    # 1) main sample
    out = os.path.join(tmp, "out_main")
    got = run(os.path.join(HERE, "sample_product_facts.csv"), out)
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    checks = {
        "main_title_len": got["main_title_len"],
        "subtitle_len": got["subtitle_len"],
        "title_len": got["title_len"],
        "bullet_count": len(got["bullets"]),
        "description_len": got["description_len"],
        "search_terms_bytes": got["search_terms_bytes"],
        "high_check_count": sum(1 for c in got["checks"] if c["severity"] == "高"),
        "low_check_count": sum(1 for c in got["checks"] if c["severity"] == "低"),
        "title_contains_brand": "ownbrand" in got["title"].lower(),
        "search_terms_contain_brand": "ownbrand" in got["search_terms"].lower(),
    }
    for k, want in exp.items():
        if checks.get(k) != want:
            failures.append(f"{k}: got {checks.get(k)}, want {want}")
    if got["main_title_len"] > 75:
        failures.append("main title over 75 chars")
    if got["subtitle_len"] > 125:
        failures.append("subtitle over 125 chars")
    if got["title_len"] > 200:
        failures.append("combined title over 200 chars")
    if got["search_terms_bytes"] > 250:
        failures.append("search terms over 250 bytes")
    if got["title"] != got["main_title"] + " - " + got["subtitle"]:
        failures.append("combined title mismatch")
    if not got["main_title"].lower().startswith("waffle shower curtain"):
        failures.append("core keyword not front-loaded in main title")

    # 2) legacy single title is split into main + subtitle
    legacy = write_csv(
        os.path.join(tmp, "legacy.csv"),
        ["product_type", "title", "material", "size", "color"],
        ["waffle shower curtain",
         "for families - waffle shower curtain - Cotton - W72 x H72 - White - Soft Waffle Texture - Hookless Design - Waterproof",
         "Cotton", "W72 x H72", "White"],
    )
    d = run(legacy, os.path.join(tmp, "out_legacy"))
    if not (0 < d["main_title_len"] <= 75 and 0 < d["subtitle_len"] <= 125 and d["title_len"] <= 200):
        failures.append(f"legacy title split out of limits: {d['main_title_len']}/{d['subtitle_len']}")

    # 3) minimal input (optional columns missing) does not crash
    minimal = write_csv(os.path.join(tmp, "minimal.csv"), ["产品类型"], ["waffle shower curtain"])
    d = run(minimal, os.path.join(tmp, "out_minimal"))
    if d["main_title_len"] > 75 or d["subtitle_len"] > 125:
        failures.append("minimal input produced over-limit title")

    # 4) fuzzy Chinese headers + feature columns
    cn = write_csv(
        os.path.join(tmp, "cn.csv"),
        ["类目", "材质", "尺寸", "颜色", "卖点"],
        ["waffle shower curtain", "Cotton", "72x72", "White", "Soft Texture: soft; Quick Dry: fast; Waterproof: keeps water in"],
    )
    d = run(cn, os.path.join(tmp, "out_cn"))
    if "cotton" not in d["main_title"].lower() or "waffle shower curtain" not in d["main_title"].lower():
        failures.append(f"fuzzy header mapping failed: {d['main_title']}")

    # 5) oversized seeds are trimmed to limits
    seeds = write_csv(
        os.path.join(tmp, "seeds.csv"),
        ["product_type", "main_title", "subtitle"],
        ["waffle shower curtain", "Waffle Shower Curtain " + "x" * 90, "Soft, Waterproof, " + "y" * 140],
    )
    d = run(seeds, os.path.join(tmp, "out_seeds"))
    if not (d["main_title_len"] <= 75 and d["subtitle_len"] <= 125 and d["title_len"] <= 200):
        failures.append(f"seed trimming failed: {d['main_title_len']}/{d['subtitle_len']}/{d['title_len']}")

    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-listing-writer")


if __name__ == "__main__":
    main()
