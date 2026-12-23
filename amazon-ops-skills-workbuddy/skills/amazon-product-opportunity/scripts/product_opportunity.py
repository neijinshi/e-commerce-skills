#!/usr/bin/env python3
"""Product opportunity scoring (选品机会挖掘).

Usage:
    python3 product_opportunity.py --input opportunities.csv --outdir out
    python3 product_opportunity.py --input opportunities.csv --inspect
    python3 product_opportunity.py --input opportunities.csv --top 20 --outdir out

Outputs: product_opportunity.xlsx, product_opportunity.json, product_opportunity.md
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "candidate": ["candidate", "product", "product_name", "keyword", "候选", "候选词", "候选产品", "关键词", "产品", "品名"],
    "search_volume": ["search_volume", "搜索量", "月搜索量", "volume", "searches"],
    "monthly_sales": ["monthly_sales", "月销量", "月销售量", "类目销量"],
    "price": ["price", "售价", "价格", "均价"],
    "cogs": ["cogs", "采购成本", "采购价", "成本", "采购单价"],
    "reviews_avg": ["reviews_avg", "平均评论数", "评论数", "reviews", "review_count"],
    "rating_avg": ["rating_avg", "平均评分", "评分", "rating"],
    "competition": ["competition", "竞争度", "竞争指数", "竞争程度", "difficulty"],
    "cpc": ["cpc", "平均cpc", "cpc均价", "点击成本"],
    "growth_rate": ["growth_rate", "增长率", "增长", "yoy", "mom", "trend"],
}


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["candidate"]:
        raise SystemExit("Need a candidate / product_name / keyword column. Run --inspect.")

    warnings = []
    if not col["search_volume"] and not col["monthly_sales"]:
        warnings.append("缺少 search_volume/monthly_sales：需求维度记默认 50 分。")
    if not col["competition"] and not col["reviews_avg"]:
        warnings.append("缺少 competition/reviews_avg：竞争维度记默认 50 分。")
    if not col["cogs"] and not col["cpc"] and not col["price"]:
        warnings.append("缺少 cogs/cpc/price：利润维度记默认 50 分。")

    cands = []
    for i, r in enumerate(raw_rows, 1):
        name = str(C.col(r, col["candidate"], "")).strip()
        if not name:
            continue
        def num(field):
            if not col.get(field):
                return None
            v = C.col(r, col[field], None)
            if v is None or str(v).strip() == "":
                return None
            if field == "growth_rate":
                return C.to_rate(v, None)
            return C.to_num(v, None)
        cands.append({
            "candidate": name,
            "search_volume": num("search_volume"),
            "monthly_sales": num("monthly_sales"),
            "price": num("price"),
            "cogs": num("cogs"),
            "reviews_avg": num("reviews_avg"),
            "rating_avg": num("rating_avg"),
            "competition": num("competition"),
            "cpc": num("cpc"),
            "growth_rate": num("growth_rate"),
        })
    if not cands:
        raise SystemExit("No candidate rows found.")

    n = len(cands)
    demand_vals = [(c["search_volume"] if c["search_volume"] is not None else c["monthly_sales"]) for c in cands]
    price_ranks = C.rank_desc([c["price"] if c["price"] is not None else 0.0 for c in cands])
    comp_vals = [c["competition"] for c in cands]
    has_comp = any(v is not None for v in comp_vals)
    comp_ranks = C.rank_desc([v if v is not None else 0.0 for v in comp_vals]) if has_comp else [None] * n
    demand_ranks = C.rank_desc([v if v is not None else 0.0 for v in demand_vals])

    for i, c in enumerate(cands):
        # demand
        if demand_vals[i] is not None:
            d_score = demand_ranks[i]
            if n == 1:
                d_score = 70.0
        else:
            d_score = 50.0

        # competition
        if c["competition"] is not None:
            k_score = 100.0 - comp_ranks[i]
        elif c["reviews_avg"] is not None:
            k_score = 100.0 - clamp(math.log10(1.0 + max(0.0, c["reviews_avg"])) / 4.0 * 100.0)
        else:
            k_score = 50.0

        # profit
        if c["price"] and c["cogs"] is not None and c["cogs"] > 0:
            gm = (c["price"] - c["cogs"]) / c["price"]
            p_score = clamp((gm - 0.15) / 0.45 * 100.0)
        elif c["price"] and c["cpc"] and c["cpc"] > 0:
            p_score = clamp(math.log10(max(1.0, c["price"] / c["cpc"])) / 2.0 * 100.0)
        elif c["price"] is not None:
            p_score = price_ranks[i]
        else:
            p_score = 50.0

        # trend
        if c["growth_rate"] is not None:
            t_score = clamp(50.0 + c["growth_rate"] * 250.0)
        else:
            t_score = 50.0

        # differentiation
        parts = []
        if c["rating_avg"] is not None:
            parts.append((0.6, clamp((4.6 - c["rating_avg"]) / 0.8 * 100.0)))
        if c["reviews_avg"] is not None:
            parts.append((0.4, clamp(100.0 - math.log10(1.0 + max(0.0, c["reviews_avg"])) / 4.0 * 100.0)))
        if parts:
            d_total_w = sum(w for w, _ in parts)
            f_score = sum(w * v for w, v in parts) / d_total_w
        else:
            f_score = 50.0

        total = 0.30 * d_score + 0.25 * k_score + 0.20 * p_score + 0.15 * t_score + 0.10 * f_score
        if total >= 75:
            tier, action = "A级（优先验证）", "立刻询价/打样，做利润测算与竞品拆解，小批量测款"
        elif total >= 60:
            tier, action = "B级（值得跟进）", "补齐成本/评论/竞品数据，下周复评"
        elif total >= 45:
            tier, action = "C级（观察）", "跟踪 1–2 个月趋势，暂不投入"
        else:
            tier, action = "D级（放弃）", "放弃，不占研发与资金"

        comps = {"需求": d_score, "竞争": k_score, "利润": p_score, "趋势": t_score, "差异化": f_score}
        strengths = [k for k, v in comps.items() if v >= 70]
        weaknesses = [k for k, v in comps.items() if v < 45]
        c.update({
            "demand_score": round(d_score, 1), "competition_score": round(k_score, 1),
            "profit_score": round(p_score, 1), "trend_score": round(t_score, 1),
            "diff_score": round(f_score, 1), "total_score": round(total, 1),
            "tier": tier, "action": action,
            "strengths": strengths, "weaknesses": weaknesses,
        })

    cands.sort(key=lambda x: (-x["total_score"], x["candidate"]))
    for i, c in enumerate(cands, 1):
        c["rank"] = i

    tier_counts = {t: sum(1 for c in cands if c["tier"] == t) for t in
                   ["A级（优先验证）", "B级（值得跟进）", "C级（观察）", "D级（放弃）"]}
    from collections import Counter
    tier_counts = dict(Counter(c["tier"] for c in cands))

    summary = {
        "candidate_count": len(cands),
        "tier_counts": tier_counts,
        "top3": [{"candidate": c["candidate"], "total_score": c["total_score"], "tier": c["tier"]} for c in cands[:3]],
        "warnings": warnings,
    }
    payload = {"summary": summary, "candidates": cands}

    rank_rows = [[c["rank"], c["candidate"], c["total_score"], c["tier"], c["demand_score"], c["competition_score"],
                  c["profit_score"], c["trend_score"], c["diff_score"],
                  ",".join(c["strengths"]) or "—", ",".join(c["weaknesses"]) or "—", c["action"]]
                 for c in cands[:max(args.top, len(cands))]]
    detail_rows = [[c["candidate"], c["search_volume"], c["monthly_sales"], c["price"], c["cogs"], c["reviews_avg"],
                    c["rating_avg"], c["competition"], c["cpc"],
                    c["growth_rate"] if c["growth_rate"] is None else round(c["growth_rate"], 4),
                    c["demand_score"], c["competition_score"], c["profit_score"], c["trend_score"], c["diff_score"],
                    c["total_score"], c["tier"]] for c in cands]
    tier_rows = [["A级（优先验证）", "≥75", "立刻询价/打样，做利润测算与竞品拆解，小批量测款"],
                 ["B级（值得跟进）", "60–75", "补齐成本/评论/竞品数据，下周复评"],
                 ["C级（观察）", "45–60", "跟踪 1–2 个月趋势，暂不投入"],
                 ["D级（放弃）", "<45", "放弃，不占研发与资金"]]

    sheets = [
        {"name": "01-机会排行", "headers": ["排名", "候选", "总分", "分级", "需求", "竞争", "利润", "趋势", "差异化", "优势", "短板", "建议动作"],
         "rows": rank_rows, "formats": {3: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_1, 9: C.FMT_1},
         "widths": [6, 26, 8, 16, 8, 8, 8, 8, 8, 16, 16, 44]},
        {"name": "02-五维评分明细", "headers": ["候选", "搜索量", "月销量", "售价", "成本", "评论数", "评分", "竞争度", "CPC", "增长率",
                                          "需求分", "竞争分", "利润分", "趋势分", "差异化分", "总分", "分级"],
         "rows": detail_rows, "formats": {2: C.FMT_INT, 3: C.FMT_INT, 4: C.FMT_2, 5: C.FMT_2, 6: C.FMT_1, 7: C.FMT_2,
                                          8: C.FMT_1, 9: C.FMT_2, 10: C.FMT_PCT, 11: C.FMT_1, 12: C.FMT_1, 13: C.FMT_1,
                                          14: C.FMT_1, 15: C.FMT_1, 16: C.FMT_1},
         "widths": [24, 10, 10, 9, 9, 9, 8, 8, 8, 9, 8, 8, 8, 8, 9, 8, 16]},
        {"name": "03-分级说明", "headers": ["分级", "总分区间", "建议动作"], "rows": tier_rows, "widths": [18, 10, 50]},
    ]
    if warnings:
        sheets.append({"name": "04-数据提示", "headers": ["提示"], "rows": [[w] for w in warnings], "widths": [80]})

    md = ["# 选品机会挖掘", "",
          f"**一句话结论**：共评估 {len(cands)} 个候选；A 级 {tier_counts.get('A级（优先验证）', 0)} 个、B 级 {tier_counts.get('B级（值得跟进）', 0)} 个。"
          + (f"最值得先看：**{cands[0]['candidate']}**（{cands[0]['total_score']} 分，{cands[0]['tier']}）。" if cands else ""), "",
          "## 机会排行 TOP", ""]
    md += C.md_table(["排名", "候选", "总分", "分级", "需求", "竞争", "利润", "趋势", "差异化"],
                     [[c["rank"], c["candidate"], c["total_score"], c["tier"], c["demand_score"], c["competition_score"],
                       c["profit_score"], c["trend_score"], c["diff_score"]] for c in cands[:min(args.top, 15)]],
                     ["r", "l", "r", "l", "r", "r", "r", "r", "r"])
    if cands:
        md += ["", "## A 级 / B 级机会要点", ""]
        for c in cands[:5]:
            md.append(f"- **{c['candidate']}**（{c['total_score']}，{c['tier']}）：优势 {('、'.join(c['strengths']) or '—')}；"
                      f"短板 {('、'.join(c['weaknesses']) or '—')}；下一步：{c['action']}。")
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 评分为相对排序模型；A 级候选请接 `amazon-product-assessment` 做利润与立项测算后再决定。"]

    C.write_outputs(args.outdir, "product_opportunity", sheets, payload, md, title="选品机会挖掘")
    print(f"Opportunities: {len(cands)} candidates; " + ", ".join(f"{c['candidate']}={c['total_score']}({c['tier']})" for c in cands[:3]))
    print("Wrote:", os.path.join(args.outdir, "product_opportunity.xlsx"), "| product_opportunity.md | product_opportunity.json")


if __name__ == "__main__":
    main()
