#!/usr/bin/env python3
"""Keyword value analysis (关键词价值分析).

Usage:
    python3 keyword_value.py --input keywords.csv --outdir out --target-acos 0.20
    python3 keyword_value.py --input keywords.csv --inspect

Outputs: keyword_value.xlsx, keyword_value.json, keyword_value.md
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "keyword": ["keyword", "关键词", "词", "term", "search_term", "搜索词"],
    "search_volume": ["search_volume", "搜索量", "月搜索量", "volume", "searches"],
    "ctr": ["ctr", "点击率"],
    "cvr": ["cvr", "转化率", "conversion_rate"],
    "cpc": ["cpc", "平均cpc", "cpc均价", "点击成本", "建议cpc"],
    "competition": ["competition", "竞争度", "难度", "竞争指数"],
    "growth_rate": ["growth_rate", "增长率", "增长", "trend", "yoy", "mom"],
    "relevance": ["relevance", "相关性", "相关度"],
    "price": ["price", "售价", "aov", "客单价", "均价"],
}

TIER_RULES = [
    (78.0, "S", "S（核心必投）", "手动精准 + 词组，出价上限=目标CPC；进标题/五点"),
    (65.0, "A", "A（重点投放）", "手动精准/词组，出价 ≤ 目标CPC"),
    (52.0, "B", "B（补充测试）", "词组/广泛或自动广告测试，小额预算"),
    (40.0, "C", "C（观察）", "仅自动广告/低竞价观察，不单独建组"),
    (-1.0, "D", "D（放弃）", "不投；作为否定词候选"),
]


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def relevance_score(v):
    if v is None or str(v).strip() == "":
        return 60.0, "缺省"
    s = str(v).strip().lower()
    if s in ("高", "high", "h", "强", "yes", "相关"):
        return 100.0, s
    if s in ("中", "medium", "mid", "m", "一般"):
        return 60.0, s
    if s in ("低", "low", "l", "弱", "no", "不相关"):
        return 30.0, s
    num = C.to_rate(v, None)
    if num is None:
        return 60.0, s
    return clamp(num * 100.0 if num <= 1.0 else num), s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--default-ctr", type=float, default=0.005)
    ap.add_argument("--default-cvr", type=float, default=0.10)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["keyword"]:
        raise SystemExit("Need keyword column. Run --inspect.")

    warnings = []
    if not col["search_volume"]:
        warnings.append("缺少 search_volume：需求维度记 50，预估业绩无法计算。")
    if not col["cvr"]:
        warnings.append(f"缺少 cvr：转化维度记 50，预估用默认转化率 {args.default_cvr:.0%}。")
    if not col["cpc"]:
        warnings.append("缺少 cpc：成本效率维度记 50。")

    kws = []
    for i, r in enumerate(raw_rows, 1):
        kw = str(C.col(r, col["keyword"], "")).strip()
        if not kw:
            continue
        sv = C.to_num(C.col(r, col["search_volume"], None), None) if col["search_volume"] else None
        ctr = C.to_rate(C.col(r, col["ctr"], None), None) if col["ctr"] else None
        cvr = C.to_rate(C.col(r, col["cvr"], None), None) if col["cvr"] else None
        cpc = C.to_num(C.col(r, col["cpc"], None), None) if col["cpc"] else None
        growth = C.to_rate(C.col(r, col["growth_rate"], None), None) if col["growth_rate"] else None
        price = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        comp = C.to_num(C.col(r, col["competition"], None), None) if col["competition"] else None
        rel_raw = C.col(r, col["relevance"], None) if col["relevance"] else None
        kws.append({"keyword": kw, "search_volume": sv, "ctr": ctr, "cvr": cvr, "cpc": cpc,
                    "growth_rate": growth, "price": price, "competition": comp, "relevance_raw": rel_raw})
    if not kws:
        raise SystemExit("No keyword rows found.")

    for k in kws:
        cvr_eff = k["cvr"] if k["cvr"] is not None else args.default_cvr
        target_cpc = args.target_acos * k["price"] * cvr_eff if (k["price"] and cvr_eff) else None
        d_score = clamp(math.log10(1.0 + max(0.0, k["search_volume"])) / 5.0 * 100.0) if k["search_volume"] else 50.0
        c_score = clamp(cvr_eff / 0.20 * 100.0) if (k["cvr"] is not None) else 50.0
        if target_cpc is not None and k["cpc"] and k["cpc"] > 0:
            cost_score = clamp(50.0 * target_cpc / k["cpc"])
        else:
            cost_score = 50.0
        t_score = clamp(50.0 + k["growth_rate"] * 250.0) if k["growth_rate"] is not None else 50.0
        r_score, rel_norm = relevance_score(k["relevance_raw"])
        total = 0.25 * d_score + 0.25 * c_score + 0.25 * cost_score + 0.15 * t_score + 0.10 * r_score
        tier_code, tier, action = "D", "D（放弃）", "不投；作为否定词候选"
        for th, code, label, act in TIER_RULES:
            if total >= th:
                tier_code, tier, action = code, label, act
                break
        ctr_eff = k["ctr"] if k["ctr"] is not None else args.default_ctr
        est_clicks = k["search_volume"] * ctr_eff if k["search_volume"] else None
        est_orders = est_clicks * cvr_eff if est_clicks is not None else None
        est_rev = est_orders * k["price"] if (est_orders is not None and k["price"]) else None
        est_cost = est_clicks * k["cpc"] if (est_clicks is not None and k["cpc"]) else None
        est_acos = C.safe_div(est_cost, est_rev)
        k.update({
            "demand_score": round(d_score, 1), "conversion_score": round(c_score, 1),
            "cost_score": round(cost_score, 1), "trend_score": round(t_score, 1),
            "relevance_score": round(r_score, 1), "total_score": round(total, 1),
            "tier_code": tier_code, "tier": tier, "action": action,
            "target_cpc": round(target_cpc, 4) if target_cpc is not None else None,
            "cvr_effective": round(cvr_eff, 4),
            "est_monthly_clicks": round(est_clicks, 1) if est_clicks is not None else None,
            "est_monthly_orders": round(est_orders, 1) if est_orders is not None else None,
            "est_monthly_revenue": round(est_rev, 2) if est_rev is not None else None,
            "est_monthly_ad_cost": round(est_cost, 2) if est_cost is not None else None,
            "est_acos": round(est_acos, 4) if est_acos is not None else None,
        })
        k.pop("relevance_raw", None)

    kws.sort(key=lambda x: (-x["total_score"], x["keyword"]))
    from collections import Counter
    tier_counts = dict(Counter(k["tier_code"] for k in kws))
    tcps = [k["target_cpc"] for k in kws if k["target_cpc"] is not None]
    summary = {
        "keyword_count": len(kws),
        "tier_counts": tier_counts,
        "s_count": tier_counts.get("S", 0),
        "a_count": tier_counts.get("A", 0),
        "top_keyword": kws[0]["keyword"] if kws else None,
        "top_score": kws[0]["total_score"] if kws else None,
        "avg_target_cpc": round(sum(tcps) / len(tcps), 4) if tcps else None,
        "total_est_monthly_orders": round(sum(k["est_monthly_orders"] or 0 for k in kws), 1),
        "total_est_monthly_ad_cost": round(sum(k["est_monthly_ad_cost"] or 0 for k in kws), 2),
        "target_acos": args.target_acos,
        "warnings": warnings,
    }
    payload = {"summary": summary, "keywords": kws}

    prio_rows = [[i + 1, k["keyword"], k["total_score"], k["tier"], k["search_volume"], k["cpc"], k["target_cpc"],
                  k["cvr_effective"], k["demand_score"], k["conversion_score"], k["cost_score"], k["trend_score"],
                  k["relevance_score"], k["action"]] for i, k in enumerate(kws)]
    est_rows = [[k["keyword"], k["tier_code"], k["search_volume"], k["ctr"], k["cvr_effective"], k["cpc"],
                 k["est_monthly_clicks"], k["est_monthly_orders"], k["est_monthly_revenue"], k["est_monthly_ad_cost"],
                 k["est_acos"]] for k in kws]
    sheets = [
        {"name": "01-关键词优先级", "headers": ["排名", "关键词", "总分", "分级", "搜索量", "CPC", "目标CPC(出价上限)", "CVR",
                                          "需求", "转化", "成本", "趋势", "相关性", "建议动作"],
         "rows": prio_rows, "formats": {3: C.FMT_1, 5: C.FMT_INT, 6: C.FMT_2, 7: C.FMT_2, 8: C.FMT_PCT, 9: C.FMT_1,
                                        10: C.FMT_1, 11: C.FMT_1, 12: C.FMT_1, 13: C.FMT_1},
         "widths": [6, 26, 8, 16, 10, 8, 14, 8, 7, 7, 7, 7, 7, 44]},
        {"name": "02-预估业绩", "headers": ["关键词", "分级", "搜索量", "CTR", "CVR", "CPC", "月点击", "月订单", "月销售额", "月广告成本", "预估ACOS"],
         "rows": est_rows, "formats": {3: C.FMT_INT, 4: C.FMT_PCT, 5: C.FMT_PCT, 6: C.FMT_2, 7: C.FMT_1, 8: C.FMT_1,
                                       9: C.FMT_MONEY, 10: C.FMT_MONEY, 11: C.FMT_PCT},
         "widths": [26, 8, 10, 8, 8, 8, 10, 9, 12, 12, 10]},
        {"name": "03-分级说明", "headers": ["分级", "总分区间", "建议动作"], "rows": [
            ["S（核心必投）", "≥78", "手动精准 + 词组，出价上限=目标CPC；进标题/五点"],
            ["A（重点投放）", "65–78", "手动精准/词组，出价 ≤ 目标CPC"],
            ["B（补充测试）", "52–65", "词组/广泛或自动广告测试，小额预算"],
            ["C（观察）", "40–52", "仅自动广告/低竞价观察，不单独建组"],
            ["D（放弃）", "<40", "不投；作为否定词候选"],
        ], "widths": [18, 12, 50]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["目标 ACOS", f"{args.target_acos:.1%}（来自利润模型或老板给定）"],
            ["默认 CTR / CVR", f"{args.default_ctr:.3%} / {args.default_cvr:.0%}"],
            ["目标 CPC 公式", "目标ACOS × 客单价 × 转化率"],
            ["自动化程度", "上传分析：只输出建议，不改广告"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 关键词价值分析", "",
          f"**一句话结论**：共 {len(kws)} 个关键词，S 级 {summary['s_count']} 个、A 级 {summary['a_count']} 个；"
          f"最优先 **{summary['top_keyword']}**（{summary['top_score']} 分，{kws[0]['tier']}）。"
          + (f"平均目标 CPC {C.fmt_money(summary['avg_target_cpc'])}。" if summary["avg_target_cpc"] else ""), "",
          "## 关键词优先级 TOP", ""]
    md += C.md_table(["排名", "关键词", "总分", "分级", "搜索量", "CPC", "目标CPC", "预估月订单"],
                     [[i + 1, k["keyword"], k["total_score"], k["tier"], C.fmt_num(k["search_volume"], 0),
                       C.fmt_money(k["cpc"]), C.fmt_money(k["target_cpc"]), C.fmt_num(k["est_monthly_orders"], 1)]
                      for i, k in enumerate(kws[:15])],
                     ["r", "l", "r", "l", "r", "r", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 目标 CPC 是出价上限而非固定出价；实际调价接 `amazon-bid-optimizer`，架构搭建接 `amazon-ads-architecture`。"]

    C.write_outputs(args.outdir, "keyword_value", sheets, payload, md, title="关键词价值分析")
    print(f"Keyword value: {len(kws)} keywords; tiers={tier_counts}; top={summary['top_keyword']} ({summary['top_score']})")
    print("Wrote:", os.path.join(args.outdir, "keyword_value.xlsx"), "| keyword_value.md | keyword_value.json")


if __name__ == "__main__":
    main()
