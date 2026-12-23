#!/usr/bin/env python3
"""Negative targeting & keyword harvesting (广告否词拓词).

Usage:
    python3 negative_targeting.py --input terms.csv --outdir out --target-acos 0.20 --aov 30
    python3 negative_targeting.py --input terms.csv --existing-negatives neg.csv --inspect

Outputs: negative_targeting.xlsx, negative_targeting.json, negative_targeting.md
"""
import argparse
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "term": ["term", "search_term", "customer_search_term", "客户搜索词", "搜索词", "query"],
    "campaign": ["campaign", "campaign_name", "广告活动名称", "活动名称", "广告活动", "活动"],
    "ad_group": ["ad_group", "ad group", "广告组名称", "广告组"],
    "match_type": ["match_type", "匹配类型", "匹配方式"],
    "targeting": ["targeting", "投放", "关键词", "keyword"],
    "impressions": ["impressions", "展示量", "曝光量", "曝光"],
    "clicks": ["clicks", "点击量", "点击"],
    "spend": ["spend", "花费", "广告花费", "cost"],
    "sales": ["sales", "销售额", "广告销售额", "adsales"],
    "orders": ["orders", "订单量", "订单数", "7天订单", "广告订单"],
}

NEG_ALIASES = {
    "term": ["term", "negative", "否定词", "关键词", "keyword"],
    "match_type": ["match_type", "negative_type", "否定类型", "匹配类型", "类型", "match"],
    "campaign": ["campaign", "活动", "广告活动"],
}

STOP = {"a", "an", "the", "for", "with", "and", "or", "of", "to", "in", "on", "by", "from", "your", "my"}


def norm_term(s):
    return " ".join(str(s).strip().lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--existing-negatives", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--aov", type=float, default=30.0)
    ap.add_argument("--min-clicks", type=int, default=10)
    ap.add_argument("--cvr", type=float, default=0.0, help="optional override of report CVR")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["term"] or not col["clicks"]:
        raise SystemExit("Need term (search term) and clicks columns. Run --inspect.")

    # aggregate by term
    agg = {}
    for r in raw_rows:
        term = str(C.col(r, col["term"], "")).strip()
        if not term:
            continue
        key = norm_term(term)
        a = agg.setdefault(key, {"term": term, "campaigns": set(), "ad_groups": set(), "match_types": set(),
                                 "impressions": 0.0, "clicks": 0.0, "spend": 0.0, "sales": 0.0, "orders": 0.0})
        for f in ("impressions", "clicks", "spend", "sales", "orders"):
            if col[f]:
                a[f] += C.to_num(C.col(r, col[f], 0), 0.0)
        if col["campaign"] and str(C.col(r, col["campaign"], "")).strip():
            a["campaigns"].add(str(C.col(r, col["campaign"], "")).strip())
        if col["ad_group"] and str(C.col(r, col["ad_group"], "")).strip():
            a["ad_groups"].add(str(C.col(r, col["ad_group"], "")).strip())
        if col["match_type"] and str(C.col(r, col["match_type"], "")).strip():
            a["match_types"].add(str(C.col(r, col["match_type"], "")).strip())
    if not agg:
        raise SystemExit("No search term rows found.")

    total_clicks = sum(a["clicks"] for a in agg.values())
    total_orders = sum(a["orders"] for a in agg.values())
    total_spend = sum(a["spend"] for a in agg.values())
    total_sales = sum(a["sales"] for a in agg.values())
    report_cvr = args.cvr if args.cvr > 0 else (C.safe_div(total_orders, total_clicks) or 0.10)
    target_cpc = args.target_acos * args.aov * report_cvr

    negatives = []
    high_acos = []
    harvest = []
    for key, a in agg.items():
        clicks, spend, orders, sales = a["clicks"], a["spend"], a["orders"], a["sales"]
        acos = C.safe_div(spend, sales) if sales > 0 else None
        camps = "；".join(sorted(a["campaigns"]))
        matched = None
        if orders == 0:
            if clicks >= args.min_clicks:
                priority = "P0" if (clicks >= 1.5 * args.min_clicks or spend >= 2 * args.aov) else "P1"
                negatives.append({
                    "term": a["term"], "negative_type": "否定精准", "priority": priority, "campaign": camps,
                    "clicks": int(clicks), "impressions": int(a["impressions"]), "spend": round(spend, 2), "orders": 0,
                    "reason": f"{int(clicks)} 次点击、花费 {spend:.2f}、0 订单",
                    "suggested_action": "加入否定精准（Exact Negative）",
                })
                matched = "neg"
            elif clicks >= 5 and spend >= args.aov and args.aov > 0:
                negatives.append({
                    "term": a["term"], "negative_type": "否定词组", "priority": "P1", "campaign": camps,
                    "clicks": int(clicks), "impressions": int(a["impressions"]), "spend": round(spend, 2), "orders": 0,
                    "reason": f"{int(clicks)} 次点击、花费 {spend:.2f}（≥1 个客单价）、0 订单",
                    "suggested_action": "加入否定词组（Phrase Negative）",
                })
                matched = "neg"
        elif acos is not None and acos > 2 * args.target_acos and clicks >= 8:
            high_acos.append({
                "term": a["term"], "acos": round(acos, 4), "clicks": int(clicks), "spend": round(spend, 2),
                "sales": round(sales, 2), "orders": int(orders), "campaign": camps,
                "suggested_action": "降竞价 15–25%；仍超标再否定精准",
            })
            matched = "high"
        if orders >= 2 and acos is not None:
            if acos <= args.target_acos:
                harvest.append({"term": a["term"], "match": "精准 Exact", "orders": int(orders), "clicks": int(clicks),
                                "spend": round(spend, 2), "sales": round(sales, 2), "acos": round(acos, 4),
                                "suggested_bid": round(target_cpc, 2), "campaign": camps,
                                "action": "新建手动精准投放（或加进核心精准活动）"})
                matched = "harvest"
            elif acos <= 1.3 * args.target_acos:
                harvest.append({"term": a["term"], "match": "词组 Phrase", "orders": int(orders), "clicks": int(clicks),
                                "spend": round(spend, 2), "sales": round(sales, 2), "acos": round(acos, 4),
                                "suggested_bid": round(target_cpc * 0.8, 2), "campaign": camps,
                                "action": "词组匹配测试（观察 1–2 周再转精准）"})
                matched = "harvest"
        if matched is None:
            a["_decision"] = "观察"

    negatives.sort(key=lambda x: (0 if x["priority"] == "P0" else 1, -x["spend"]))
    harvest.sort(key=lambda x: -x["orders"])
    high_acos.sort(key=lambda x: -x["spend"])

    # root waste n-grams across zero-order terms
    waste_terms = [a for a in agg.values() if a["orders"] == 0 and a["clicks"] >= 5]
    gram_spend = defaultdict(lambda: {"spend": 0.0, "clicks": 0.0, "terms": set(), "orders": 0.0})
    for a in waste_terms:
        words = [w for w in re.findall(r"[a-z0-9一-鿿]+", a["term"].lower()) if w]
        grams = set(words) | {" ".join(words[i:i + 2]) for i in range(len(words) - 1)}
        grams = {g for g in grams if g and g not in STOP and (len(g) > 1 or "一" <= g <= "鿿")}
        for g in grams:
            d = gram_spend[g]
            d["spend"] += a["spend"]
            d["clicks"] += a["clicks"]
            d["terms"].add(a["term"])
            d["orders"] += a["orders"]
    root_waste = sorted(
        [{"ngram": g, "spend": round(d["spend"], 2), "clicks": int(d["clicks"]),
          "term_count": len(d["terms"]), "sample_terms": sorted(d["terms"])[:3]} for g, d in gram_spend.items()],
        key=lambda x: -x["spend"])[:10]

    # existing negatives conflict check
    conflicts = []
    existing = []
    if args.existing_negatives:
        nh, nrows = C.read_table(args.existing_negatives)
        ncol = C.resolve_columns(nh, NEG_ALIASES)
        if ncol["term"]:
            for r in nrows:
                t = norm_term(C.col(r, ncol["term"], ""))
                if not t:
                    continue
                mt = str(C.col(r, ncol["match_type"], "")).strip().lower() if ncol["match_type"] else "exact"
                is_phrase = any(k in mt for k in ("词组", "phrase", "broad"))
                existing.append({"term": t, "phrase": is_phrase,
                                 "campaign": str(C.col(r, ncol["campaign"], "")).strip() if ncol["campaign"] else ""})
            for h in harvest:
                ht = norm_term(h["term"])
                for ex in existing:
                    if ex["phrase"]:
                        words = ex["term"].split()
                        if words and all(w in ht.split() for w in words):
                            conflicts.append({"term": h["term"], "blocked_by": ex["term"],
                                              "negative_type": "词组", "note": "被已有否定词组屏蔽：先移除/调整否定词再投放"})
                            h["conflict"] = True
                            break
                    elif ex["term"] == ht:
                        conflicts.append({"term": h["term"], "blocked_by": ex["term"],
                                          "negative_type": "精准", "note": "该词已在否定精准列表：需先移除否定"})
                        h["conflict"] = True
                        break
                h.setdefault("conflict", False)
    for h in harvest:
        h.setdefault("conflict", False)

    waste_spend = sum(x["spend"] for x in negatives)
    from collections import Counter
    neg_type_counts = dict(Counter(x["negative_type"] for x in negatives))
    summary = {
        "term_count": len(agg),
        "negative_count": len(negatives),
        "negative_exact_count": neg_type_counts.get("否定精准", 0),
        "negative_phrase_count": neg_type_counts.get("否定词组", 0),
        "negative_spend": round(waste_spend, 2),
        "negative_spend_share": round(C.safe_div(waste_spend, total_spend) or 0.0, 4),
        "high_acos_count": len(high_acos),
        "harvest_count": len(harvest),
        "conflict_count": len(conflicts),
        "report_cvr": round(report_cvr, 4),
        "target_cpc": round(target_cpc, 4),
        "total_spend": round(total_spend, 2),
        "total_sales": round(total_sales, 2),
        "overall_acos": round(C.safe_div(total_spend, total_sales), 4) if total_sales > 0 else None,
        "top_negative": negatives[0] if negatives else None,
        "top_harvest": harvest[0] if harvest else None,
        "warnings": [],
    }
    payload = {"summary": summary, "negatives": negatives, "high_acos": high_acos,
               "harvest": harvest, "root_waste": root_waste, "conflicts": conflicts}

    sheets = [
        {"name": "01-否定词清单", "headers": ["优先级", "搜索词", "否定类型", "活动", "曝光", "点击", "花费", "订单", "原因", "建议动作"],
         "rows": [[n["priority"], n["term"], n["negative_type"], n["campaign"], n["impressions"], n["clicks"],
                   n["spend"], n["orders"], n["reason"], n["suggested_action"]] for n in negatives],
         "formats": {5: C.FMT_INT, 6: C.FMT_INT, 7: C.FMT_MONEY}, "widths": [7, 34, 10, 26, 9, 7, 9, 6, 30, 30]},
        {"name": "02-拓词清单", "headers": ["搜索词", "建议匹配", "订单", "点击", "花费", "销售额", "ACOS", "建议出价", "来源活动", "动作"],
         "rows": [[h["term"], h["match"], h["orders"], h["clicks"], h["spend"], h["sales"], h["acos"],
                   h["suggested_bid"], h["campaign"], h["action"]] for h in harvest],
         "formats": {3: C.FMT_INT, 4: C.FMT_INT, 5: C.FMT_MONEY, 6: C.FMT_MONEY, 7: C.FMT_PCT, 8: C.FMT_2},
         "widths": [32, 12, 7, 7, 9, 10, 8, 9, 26, 34]},
        {"name": "03-高ACOS词", "headers": ["搜索词", "ACOS", "点击", "花费", "销售额", "订单", "活动", "建议动作"],
         "rows": [[x["term"], x["acos"], x["clicks"], x["spend"], x["sales"], x["orders"], x["campaign"], x["suggested_action"]] for x in high_acos],
         "formats": {2: C.FMT_PCT, 4: C.FMT_MONEY, 5: C.FMT_MONEY}, "widths": [32, 9, 7, 9, 10, 7, 26, 34]},
        {"name": "04-词根浪费", "headers": ["词根(n-gram)", "0单花费", "点击", "涉及搜索词数", "示例搜索词"],
         "rows": [[x["ngram"], x["spend"], x["clicks"], x["term_count"], "；".join(x["sample_terms"])] for x in root_waste],
         "formats": {2: C.FMT_MONEY, 3: C.FMT_INT}, "widths": [22, 10, 8, 10, 44]},
        {"name": "05-已有否定词冲突", "headers": ["拓词", "被哪个否定词屏蔽", "否定类型", "处理建议"],
         "rows": [[c["term"], c["blocked_by"], c["negative_type"], c["note"]] for c in conflicts],
         "widths": [30, 24, 10, 44]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input) + (f" + {os.path.basename(args.existing_negatives)}" if args.existing_negatives else "")],
            ["参数", f"目标ACOS {args.target_acos:.0%}，AOV {args.aov:g}，min_clicks {args.min_clicks}，报告CVR {report_cvr:.2%}"],
            ["目标 CPC", f"目标ACOS × AOV × CVR = {target_cpc:.2f}"],
            ["自动化程度", "上传分析：只输出清单，不在后台执行否定/新建投放"],
        ], "widths": [16, 84]},
    ]

    md = ["# 广告否词拓词清单", "",
          f"**一句话结论**：否掉 **{summary['negative_count']}** 个搜索词（精准 {summary['negative_exact_count']} / 词组 {summary['negative_phrase_count']}），"
          f"预计节省 {C.fmt_money(summary['negative_spend'])}（占花费 {C.fmt_pct(summary['negative_spend_share'])}）；"
          f"可拓词 **{summary['harvest_count']}** 个"
          + (f"，最优先：{harvest[0]['term']}（{harvest[0]['orders']} 单，建议出价 {C.fmt_money(harvest[0]['suggested_bid'])}）" if harvest else "") + "。", "",
          "## 否定词清单", ""]
    md += C.md_table(["优先级", "搜索词", "类型", "点击", "花费", "原因"],
                     [[n["priority"], n["term"], n["negative_type"], n["clicks"], C.fmt_money(n["spend"]), n["reason"]]
                      for n in negatives[:25]], ["l", "l", "l", "r", "r", "l"])
    md += ["", "## 拓词清单", ""]
    md += C.md_table(["搜索词", "建议匹配", "订单", "ACOS", "建议出价", "动作"],
                     [[h["term"], h["match"], h["orders"], C.fmt_pct(h["acos"]), C.fmt_money(h["suggested_bid"]), h["action"]]
                      for h in harvest[:15]], ["l", "l", "r", "r", "r", "l"])
    md += ["", "## 词根浪费 Top10", ""]
    md += C.md_table(["词根", "0单花费", "点击", "涉及词数"],
                     [[x["ngram"], C.fmt_money(x["spend"]), x["clicks"], x["term_count"]] for x in root_waste],
                     ["l", "r", "r", "r"])
    if conflicts:
        md += ["", "## 拓词与已有否定词的冲突", ""]
        md += C.md_table(["拓词", "被屏蔽于", "处理"], [[c["term"], c["blocked_by"], c["note"]] for c in conflicts], ["l", "l", "l"])
    md += ["", "> 否定后 1–2 周复查该词花费与曝光；否定词组慎用，避免误伤相关词。"]

    C.write_outputs(args.outdir, "negative_targeting", sheets, payload, md, title="广告否词拓词")
    print(f"Negative targeting: terms={len(agg)} negatives={len(negatives)} (exact {summary['negative_exact_count']}/phrase {summary['negative_phrase_count']}) "
          f"waste_spend={waste_spend:.2f} harvest={len(harvest)} conflicts={len(conflicts)} target_cpc={target_cpc:.2f}")
    print("Wrote:", os.path.join(args.outdir, "negative_targeting.xlsx"), "| negative_targeting.md | negative_targeting.json")


if __name__ == "__main__":
    main()
