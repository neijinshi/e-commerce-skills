#!/usr/bin/env python3
"""Regression test for amazon-listing-audit (A9 + COSMO + Alexa for Shopping)."""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPT = os.path.join(SKILL, "scripts", "listing_audit.py")


def run(input_path, outdir, keywords=None, competitor=None):
    cmd = [sys.executable, SCRIPT, "--input", input_path, "--outdir", outdir]
    if keywords:
        cmd += ["--keywords", keywords]
    if competitor is not None:
        cmd += ["--competitor-median-price", str(competitor)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {proc.stderr[-400:]}")
    return json.load(open(os.path.join(outdir, "listing_audit.json"), encoding="utf-8"))


def write_csv(path, header, row):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerow(row)
    return path


def main():
    tmp = tempfile.mkdtemp(prefix="la_test_")
    failures = []

    # 1) sample listing (legacy single title + bad listing)
    got = run(os.path.join(HERE, "sample_listing.csv"), os.path.join(tmp, "out_sample"),
              keywords=os.path.join(HERE, "sample_keywords.csv"), competitor=29.99)
    exp = json.load(open(os.path.join(HERE, "expected_results.json"), encoding="utf-8"))
    x = got["listings"][0]
    if x["score"] != exp["score"]:
        failures.append(f"score: got {x['score']}, want {exp['score']}")
    if x["verdict"] != exp["verdict"]:
        failures.append(f"verdict: got {x['verdict']}, want {exp['verdict']}")
    if x["counts"] != exp["counts"]:
        failures.append(f"counts: got {x['counts']}, want {exp['counts']}")
    if x["scores"]["a9"] != exp["scores"]["a9"] or x["scores"]["cosmo"] != exp["scores"]["cosmo"] \
            or x["scores"]["alexa"] != exp["scores"]["alexa"]:
        failures.append(f"scores: got {x['scores']}, want {exp['scores']}")
    if x["main_title_len"] != exp["main_title_len"] or x["subtitle_len"] != exp["subtitle_len"] \
            or x["title_len"] != exp["title_len"]:
        failures.append(f"title split: got {x['main_title_len']}/{x['subtitle_len']}/{x['title_len']}")
    if not x.get("title_derived_from_single_title"):
        failures.append("legacy single title not flagged as auto-split")
    checks = [i["check"] for i in x["issues"]]
    for c in exp["expected_checks"]:
        if c not in checks:
            failures.append(f"missing check {c}")
    dims = {}
    for i in x["issues"]:
        dims[i["dimension"]] = dims.get(i["dimension"], 0) + 1
    for d, n in exp["expected_dimensions"].items():
        if dims.get(d, 0) != n:
            failures.append(f"dimension {d}: got {dims.get(d, 0)}, want {n}")
    if not x.get("cosmo_coverage") or not x.get("alexa_qa"):
        failures.append("missing COSMO / Alexa detail arrays")

    # 2) good listing with main_title + subtitle scores well on all three dimensions
    got_good = run(os.path.join(HERE, "sample_listing_good.csv"), os.path.join(tmp, "out_good"),
                   keywords=os.path.join(HERE, "sample_keywords.csv"))
    g = got_good["listings"][0]
    if g["score"] < 90 or g["counts"]["高"] != 0:
        failures.append(f"good listing scored low: {g['score']} {g['counts']}")
    if g["scores"]["cosmo"] != 100 or g["scores"]["alexa"] != 100:
        failures.append(f"good listing COSMO/Alexa: {g['scores']}")
    if g["main_title_len"] != 72 or g["subtitle_len"] != 125 or g["title_len"] != 200:
        failures.append(f"good title lengths: {g['main_title_len']}/{g['subtitle_len']}/{g['title_len']}")

    # 3) over-limit main title / subtitle flags + fuzzy Chinese headers
    cn = write_csv(
        os.path.join(tmp, "cn.csv"),
        ["主标题", "副标题", "五点描述", "产品描述", "搜索词", "图片数", "视频", "A+"],
        ["Waffle Shower Curtain " + "word " * 20, "Soft Texture " + "extra " * 30,
         "【Soft】Cotton waffle shower curtain, waterproof and quick dry. || 【Care】Machine washable, easy care. || 【Size】72x72 inch fits standard rods. || 【Pack】Package includes 1 shower curtain. || 【Scene】Ideal for bathroom, hotel and apartment.",
         "Cotton waffle shower curtain for families. Waterproof, quick dry, machine washable. Size 72x72 inch. Weight 1.2 lb.",
         "cream bath drape", "7", "是", "是"],
    )
    got_cn = run(cn, os.path.join(tmp, "out_cn"))
    c = got_cn["listings"][0]
    cn_checks = [i["check"] for i in c["issues"]]
    if "主标题超长" not in cn_checks or "副标题超长" not in cn_checks:
        failures.append(f"over-limit titles not flagged: {cn_checks}")
    if not c["main_title"] or "Waffle Shower Curtain" not in c["main_title"]:
        failures.append("fuzzy Chinese header mapping failed for 主标题/副标题")

    # 4) minimal input (title only) does not crash
    minimal = write_csv(os.path.join(tmp, "min.csv"), ["标题"], ["Waffle Shower Curtain Cotton 72x72"])
    got_min = run(minimal, os.path.join(tmp, "out_min"))
    if not got_min["listings"]:
        failures.append("minimal title-only input produced no result")

    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: amazon-listing-audit")


if __name__ == "__main__":
    main()
