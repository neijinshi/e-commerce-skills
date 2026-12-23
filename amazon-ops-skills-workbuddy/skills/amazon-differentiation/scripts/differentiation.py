#!/usr/bin/env python3
"""Product differentiation analysis (产品差异化分析).

Usage:
    python3 differentiation.py --input competitors.csv --outdir out
    python3 differentiation.py --input competitors.csv --inspect
    python3 differentiation.py --input competitors.csv --attributes "hookless,mold_resistant,material" --category "Shower Curtain" --outdir out
    python3 differentiation.py --input competitors.csv --pain-points pain.csv --outdir out

Outputs: differentiation.xlsx, differentiation.json, differentiation.md
"""
import argparse
import os
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN"],
    "brand": ["brand", "品牌"],
    "price": ["price", "售价", "价格"],
    "rating": ["rating", "评分", "星级"],
    "reviews": ["reviews", "评论数", "评价数"],
    "monthly_revenue": ["monthly_revenue", "月销售额", "月营收", "monthly_sales", "月销量"],
    "is_own": ["is_own", "own", "是否自家", "自家", "我方", "自营"],
}

PAIN_ALIASES = {
    "theme": ["theme", "痛点", "主题", "问题", "pain_point", "issue"],
    "mentions": ["mentions", "提及次数", "提及", "次数", "count", "reviews_count"],
}

BOOL_TRUE = {"1", "y", "yes", "true", "是", "有", "✓", "√", "t", "supported", "支持"}
BOOL_FALSE = {"0", "n", "no", "false", "否", "无", "×", "x", "f", "", "-", "—", "na", "n/a"}


def parse_feature_value(v):
    """Return True/False if the cell is a boolean-ish flag, else None."""
    if v is None:
        return False
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        if v in (0, 1):
            return bool(v)
        return None
    s = str(v).strip().lower()
    if s in BOOL_TRUE:
        return True
    if s in BOOL_FALSE:
        return False
    return None


def classify_column(values):
    """'binary' if every non-empty value parses as bool-ish, 'categorical' otherwise."""
    non_empty = [v for v in values if v is not None and str(v).strip() != ""]
    if not non_empty:
        return "empty"
    all_bool = all(parse_feature_value(v) is not None for v in non_empty)
    return "binary" if all_bool else "categorical"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--attributes", default="", help="comma separated attribute columns (overrides auto-detection)")
    ap.add_argument("--pain-points", default="")
    ap.add_argument("--category", default="产品")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    meta_headers = {v for v in col.values() if v}
    if args.attributes:
        attr_cols = [a.strip() for a in args.attributes.split(",") if a.strip() and a.strip() in headers]
        missing = [a.strip() for a in args.attributes.split(",") if a.strip() and a.strip() not in headers]
        if missing:
            print("WARN: attributes not found in headers:", missing)
    else:
        attr_cols = [h for h in headers if h not in meta_headers]

    if args.inspect:
        C.inspect_columns(col, headers)
        print("ATTRIBUTE COLUMNS:", attr_cols)
        for h in attr_cols:
            vals = [r.get(h) for r in raw_rows]
            print(f"  col {h!r}: kind={classify_column(vals)}")
        return
    if len(raw_rows) < 2:
        raise SystemExit("Need at least 2 rows (competitors). Run --inspect.")
    if not attr_cols:
        raise SystemExit("No attribute columns detected. Pass --attributes or add 0/1 columns. Run --inspect.")

    competitors = []
    own_row = None
    for i, r in enumerate(raw_rows, 1):
        is_own = C.parse_bool(C.col(r, col["is_own"], None), False) if col["is_own"] else False
        item = {
            "asin": str(C.col(r, col["asin"], "") or f"ROW{i}").strip() or f"ROW{i}",
            "brand": str(C.col(r, col["brand"], "")).strip(),
            "price": C.to_num(C.col(r, col["price"], None), None) if col["price"] else None,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "reviews": C.to_num(C.col(r, col["reviews"], None), None) if col["reviews"] else None,
            "revenue": C.to_num(C.col(r, col["monthly_revenue"], None), None) if col["monthly_revenue"] else None,
            "is_own": is_own,
        }
        if is_own and own_row is None:
            own_row = (item, r)
        else:
            if is_own:
                continue  # only the first own row is used; extra own rows skipped
            competitors.append((item, r))
    if not competitors:
        raise SystemExit("No competitor rows (non-own) found.")

    # build features
    features = OrderedDict()  # name -> {"name","source_col","kind","values": set(asin), "own": bool|None}
    for h in attr_cols:
        all_vals = [r.get(h) for r in raw_rows]
        kind = classify_column(all_vals)
        if kind == "empty":
            continue
        if kind == "binary":
            fname = h
            feats = features.setdefault(fname, {"name": fname, "source_col": h, "kind": "二元", "owners": set(), "own": None})
            for item, r in competitors:
                if parse_feature_value(r.get(h)):
                    feats["owners"].add(item["asin"])
            if own_row is not None:
                feats["own"] = bool(parse_feature_value(own_row[1].get(h)))
        else:
            seen_vals = []
            for v in all_vals:
                if v is None:
                    continue
                s = str(v).strip()
                if s and s not in seen_vals:
                    seen_vals.append(s)
            for val in seen_vals:
                fname = f"{h}={val}"
                feats = features.setdefault(fname, {"name": fname, "source_col": h, "kind": "分类", "owners": set(), "own": None})
                for item, r in competitors:
                    if r.get(h) is not None and str(r.get(h)).strip() == val:
                        feats["owners"].add(item["asin"])
                if own_row is not None:
                    ov = own_row[1].get(h)
                    feats["own"] = bool(ov is not None and str(ov).strip() == val)

    n_comp = len(competitors)
    ranked = sorted(competitors, key=lambda x: -(x[0]["revenue"] or 0))
    top5 = {item["asin"] for item, _ in ranked[:5]}

    feature_rows = []
    for f in features.values():
        count = len(f["owners"])
        pen = count / n_comp
        top_pen = len(f["owners"] & top5) / max(1, len(top5))
        own_has = f["own"]
        if pen >= 0.70:
            status = "饱和点/行业标配"
            suggestion = "必须有，但不作为差异化卖点"
        elif own_has is False:
            status = "基础项缺口" if pen >= 0.40 else "空白机会"
            suggestion = "必须补齐（竞品普遍具备）" if pen >= 0.40 else "可评估切入的空白属性"
        elif own_has is True:
            status = "独有卖点/差异化亮点" if pen < 0.40 else "常见卖点"
            suggestion = "放大宣传：放进主副标题、主图、第一点" if pen < 0.40 else "可讲但不独特"
        else:
            status = "市场渗透"
            suggestion = "竞品普遍具备" if pen >= 0.40 else "稀有属性，可评估差异化"
        score = round((1.0 - pen) * 100.0, 1)
        feature_rows.append({
            "feature": f["name"], "source_col": f["source_col"], "kind": f["kind"],
            "count": count, "penetration": round(pen, 4), "top5_penetration": round(top_pen, 4),
            "own_has": own_has, "status": status, "suggestion": suggestion, "rarity_score": score,
        })

    blank = sorted([x for x in feature_rows if x["status"] == "空白机会"], key=lambda x: (x["penetration"], x["top5_penetration"]))
    gaps = sorted([x for x in feature_rows if x["status"] == "基础项缺口"], key=lambda x: -x["penetration"])
    usp = sorted([x for x in feature_rows if x["status"] == "独有卖点/差异化亮点"], key=lambda x: x["penetration"])
    saturated = sorted([x for x in feature_rows if x["status"] == "饱和点/行业标配"], key=lambda x: -x["penetration"])
    common = [x for x in feature_rows if x["status"] == "常见卖点"]

    pains = []
    if args.pain_points:
        ph, pr = C.read_table(args.pain_points)
        pcol = C.resolve_columns(ph, PAIN_ALIASES)
        if not pcol["theme"]:
            print("WARN: pain-points file has no theme column; skipped.")
        else:
            acc = []
            for r in pr:
                t = str(C.col(r, pcol["theme"], "")).strip()
                if not t:
                    continue
                acc.append({"theme": t, "mentions": C.to_num(C.col(r, pcol["mentions"], 1), 1.0)})
            total_m = sum(x["mentions"] for x in acc) or 1.0
            acc.sort(key=lambda x: -x["mentions"])
            for x in acc:
                x["share"] = round(x["mentions"] / total_m, 4)
            pains = acc

    top_opps = (usp + blank)[:3]
    positioning = (f"以「{'、'.join(x['feature'] for x in top_opps[:2])}」切入 {args.category}"
                   f"：面向在意「{pains[0]['theme']}」的买家，主打 {('、'.join(x['feature'] for x in top_opps) or '待定卖点')}，"
                   f"避开「{saturated[0]['feature']}」等红海标配竞争。" if top_opps else
                   f"暂未发现明确差异化点：建议补充竞品属性或用 --pain-points 结合 VOC 判断；当前最饱和属性为「{saturated[0]['feature'] if saturated else '—'}」。")

    summary = {
        "competitor_count": n_comp, "feature_count": len(feature_rows), "has_own": own_row is not None,
        "saturated_count": len(saturated), "basic_gap_count": len(gaps),
        "blank_count": len(blank), "usp_count": len(usp),
        "blank_opportunities": [x["feature"] for x in blank],
        "basic_gaps": [x["feature"] for x in gaps],
        "unique_usp": [x["feature"] for x in usp],
        "saturated": [x["feature"] for x in saturated],
        "top_opportunities": [x["feature"] for x in top_opps],
        "positioning": positioning,
    }
    payload = {"summary": summary, "features": feature_rows, "pain_points": pains}

    # competitor detail matrix
    detail_rows = []
    for item, r in competitors:
        flags = []
        for f in features.values():
            if f["source_col"] not in attr_cols:
                continue
            if f["name"].startswith(f["source_col"] + "="):
                val = r.get(f["source_col"])
                if val is not None and str(val).strip() == f["name"].split("=", 1)[1]:
                    flags.append(f["name"])
            elif parse_feature_value(r.get(f["source_col"])):
                flags.append(f["name"])
        detail_rows.append([item["asin"], item["brand"], item["price"], item["rating"], item["reviews"],
                            item["revenue"], ", ".join(flags)])
    if own_row is not None:
        item, r = own_row
        flags = []
        for f in features.values():
            if f["name"].startswith(f["source_col"] + "="):
                val = r.get(f["source_col"])
                if val is not None and str(val).strip() == f["name"].split("=", 1)[1]:
                    flags.append(f["name"])
            elif parse_feature_value(r.get(f["source_col"])):
                flags.append(f["name"])
        detail_rows.insert(0, ["★自家 " + item["asin"], item["brand"], item["price"], item["rating"], item["reviews"],
                               item["revenue"], ", ".join(flags)])

    feat_sorted = sorted(feature_rows, key=lambda x: (x["penetration"], x["feature"]))
    sheets = [
        {"name": "01-差异化总览", "headers": ["项目", "内容"], "rows": [
            ["竞品数", n_comp], ["特征数", len(feature_rows)],
            ["饱和点（≥70%）", len(saturated)], ["基础项缺口", len(gaps)],
            ["空白机会", len(blank)], ["独有卖点", len(usp)],
            ["最值得打的差异化点", "、".join(summary["top_opportunities"]) or "—"],
            ["定位建议", positioning],
        ], "widths": [24, 70]},
        {"name": "02-属性渗透矩阵", "headers": ["特征", "类型", "拥有数", "渗透率", "Top5渗透率", "自家拥有", "判定", "建议"],
         "rows": [[x["feature"], x["kind"], x["count"], x["penetration"], x["top5_penetration"],
                   "—" if x["own_has"] is None else ("是" if x["own_has"] else "否"), x["status"], x["suggestion"]] for x in feat_sorted],
         "formats": {4: C.FMT_PCT, 5: C.FMT_PCT}, "widths": [26, 8, 8, 10, 11, 9, 18, 40]},
        {"name": "03-竞品属性明细", "headers": ["ASIN", "品牌", "售价", "评分", "评论数", "月销售额", "拥有的特征"],
         "rows": detail_rows, "formats": {3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_INT, 6: C.FMT_MONEY},
         "widths": [16, 12, 9, 7, 9, 12, 60]},
    ]
    if pains:
        sheets.append({"name": "04-VOC痛点", "headers": ["痛点主题", "提及次数", "占比"],
                       "rows": [[p["theme"], p["mentions"], p["share"]] for p in pains],
                       "formats": {3: C.FMT_PCT}, "widths": [36, 10, 10]})
    sheets.append({"name": "05-说明", "headers": ["项目", "说明"], "rows": [
        ["数据来源", os.path.basename(args.input)],
        ["属性列", ", ".join(attr_cols)],
        ["自家产品", "已标记 is_own" if own_row is not None else "未提供 is_own（仅做市场渗透分析）"],
        ["自动化程度", "上传分析：只输出建议，不改 Listing"],
    ], "widths": [16, 70]})

    md = ["# 产品差异化分析", "",
          f"**一句话结论**：{positioning}", "",
          "## 关键发现", ""]
    md += C.md_table(["类别", "特征（按优先级）"], [
        ["独有卖点 / 差异化亮点", "、".join(summary["unique_usp"]) or "—"],
        ["空白机会", "、".join(summary["blank_opportunities"]) or "—"],
        ["基础项缺口（必须补）", "、".join(summary["basic_gaps"]) or "—"],
        ["饱和点（别当卖点）", "、".join(summary["saturated"]) or "—"],
    ], ["l", "l"])
    md += ["", "## 属性渗透矩阵（按渗透率升序）", ""]
    md += C.md_table(["特征", "渗透率", "Top5渗透率", "自家", "判定"],
                     [[x["feature"], C.fmt_pct(x["penetration"]), C.fmt_pct(x["top5_penetration"]),
                       "—" if x["own_has"] is None else ("是" if x["own_has"] else "否"), x["status"]]
                      for x in feat_sorted[:30]],
                     ["l", "r", "r", "c", "l"])
    if pains:
        md += ["", "## VOC 痛点 Top5", ""]
        md += C.md_table(["痛点", "提及次数", "占比"],
                         [[p["theme"], C.fmt_num(p["mentions"], 0), C.fmt_pct(p["share"])] for p in pains[:5]],
                         ["l", "r", "r"])
    md += ["", "> 差异化卖点确认后：主标题/副标题与五点接 `amazon-listing-writer`，图片分镜接 `amazon-image-planner`。"]

    C.write_outputs(args.outdir, "differentiation", sheets, payload, md, title="产品差异化分析")
    print(f"Differentiation: {n_comp} competitors, {len(feature_rows)} features; usp={summary['unique_usp']} blank={summary['blank_opportunities']} gaps={summary['basic_gaps']}")
    print("Wrote:", os.path.join(args.outdir, "differentiation.xlsx"), "| differentiation.md | differentiation.json")


if __name__ == "__main__":
    main()
