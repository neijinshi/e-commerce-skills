#!/usr/bin/env python3
"""Competition analysis (市场竞争分析).

Usage:
    python3 competition_analysis.py --input competitors.csv --outdir out
    python3 competition_analysis.py --input competitors.csv --inspect
    python3 competition_analysis.py --input competitors.csv --new-months 12 --as-of 2026-12-17

Outputs: competition_analysis.xlsx, competition_analysis.json, competition_analysis.md
"""
import argparse
import datetime as dt
import math
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "title", "产品名称", "品名"],
    "brand": ["brand", "品牌"],
    "price": ["price", "售价", "价格"],
    "monthly_sales": ["monthly_sales", "月销量", "月销售量", "30天销量", "estimated_sales"],
    "monthly_revenue": ["monthly_revenue", "月销售额", "月营收", "30天销售额", "estimated_revenue"],
    "reviews": ["reviews", "评论数", "评价数", "review_count"],
    "rating": ["rating", "评分", "星级"],
    "launch_date": ["launch_date", "上架日期", "上架时间", "上线日期", "date_first_available"],
    "bsr": ["bsr", "best_sellers_rank", "类目排名"],
}

BAND_EDGES = [0.0, 15.0, 25.0, 35.0, 50.0, 75.0]
BAND_LABELS = ["<15", "15-25", "25-35", "35-50", "50-75", "≥75"]


def band_of(price):
    for i in range(len(BAND_EDGES) - 1):
        if price < BAND_EDGES[i + 1]:
            return i
    return len(BAND_EDGES) - 1


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--new-months", type=int, default=12)
    ap.add_argument("--as-of", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["price"] or not col["brand"] or not (col["monthly_sales"] or col["monthly_revenue"]):
        raise SystemExit("Need brand, price and (monthly_sales or monthly_revenue). Run --inspect.")

    warnings = []
    if not col["reviews"]:
        warnings.append("缺少 reviews 列：评论门槛记默认 50 分。")
    if not col["rating"]:
        warnings.append("缺少 rating 列：评分门槛记默认 50 分。")
    if not col["launch_date"]:
        warnings.append("缺少 launch_date 列：新进入者维度记默认 50 分。")

    rows = []
    as_of = C.parse_date(args.as_of) if args.as_of else None
    for i, r in enumerate(raw_rows, 1):
        price = C.to_num(C.col(r, col["price"], None), None)
        units = C.to_num(C.col(r, col["monthly_sales"], None), None) if col["monthly_sales"] else None
        rev = C.to_num(C.col(r, col["monthly_revenue"], None), None) if col["monthly_revenue"] else None
        if rev is None and price is not None and units is not None:
            rev = price * units
        if rev is None or rev <= 0:
            continue
        if price is None or price <= 0:
            price = rev / units if units else 0.0
        if units is None or units <= 0:
            units = rev / price if price > 0 else 0.0
        launch = C.parse_date(C.col(r, col["launch_date"], None)) if col["launch_date"] else None
        if launch and (as_of is None or launch > as_of):
            as_of = launch
        rows.append({
            "asin": str(C.col(r, col["asin"], "") or f"ROW{i}").strip() or f"ROW{i}",
            "name": str(C.col(r, col["product_name"], "")).strip(),
            "brand": str(C.col(r, col["brand"], "")).strip() or "UNKNOWN",
            "price": price, "units": units, "revenue": rev,
            "reviews": C.to_num(C.col(r, col["reviews"], None), None) if col["reviews"] else None,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "launch_date": launch,
        })
    if not rows:
        raise SystemExit("No valid rows. Run --inspect.")

    total_rev = sum(x["revenue"] for x in rows)
    total_units = sum(x["units"] for x in rows)

    # brands
    brand_acc = defaultdict(float)
    for x in rows:
        brand_acc[x["brand"]] += x["revenue"]
    brands = [{"brand": b, "revenue": round(v, 2), "share": C.safe_div(v, total_rev)}
              for b, v in brand_acc.items()]
    brands.sort(key=lambda z: -z["revenue"])
    shares = [b["share"] for b in brands]
    hhi = sum((s * 100.0) ** 2 for s in shares)
    cr3 = sum(shares[:3])
    cr5 = sum(shares[:5])

    # top10
    ranked = sorted(rows, key=lambda x: -x["revenue"])
    top10 = ranked[:10]
    revs = [x["reviews"] for x in top10 if x["reviews"] is not None]
    rev_barrier = statistics.median(revs) if revs else None
    ratings = [x["rating"] for x in top10 if x["rating"] is not None]
    rating_barrier = sum(ratings) / len(ratings) if ratings else None

    # price competition
    prices = [x["price"] for x in rows if x["price"] > 0]
    mean_price = sum(prices) / len(prices) if prices else 0.0
    std_price = statistics.pstdev(prices) if len(prices) > 1 else 0.0
    price_cv = std_price / mean_price if mean_price > 0 else 0.0
    min_price, max_price = (min(prices), max(prices)) if prices else (0.0, 0.0)

    band_acc = [{"band": BAND_LABELS[i], "count": 0, "revenue": 0.0, "units": 0.0} for i in range(len(BAND_LABELS))]
    for x in rows:
        bi = band_of(x["price"])
        band_acc[bi]["count"] += 1
        band_acc[bi]["revenue"] += x["revenue"]
        band_acc[bi]["units"] += x["units"]
    price_bands = [{"band": b["band"], "asin_count": b["count"], "revenue": round(b["revenue"], 2),
                    "units": round(b["units"], 1), "revenue_share": C.safe_div(b["revenue"], total_rev)}
                   for b in band_acc]
    low_band_share = price_bands[0]["revenue_share"] or 0.0
    price_intense = bool(price_cv > 0.35 or low_band_share > 0.40)

    # new entrants
    new_share = None
    new_top10 = None
    new_count = None
    if as_of and col["launch_date"]:
        cutoff = as_of - dt.timedelta(days=int(args.new_months * 30.44))
        new_flags = [bool(x["launch_date"] and x["launch_date"] >= cutoff) for x in rows]
        new_count = sum(new_flags)
        new_share = C.safe_div(sum(x["revenue"] for x, f in zip(rows, new_flags) if f), total_rev)
        new_top10 = sum(1 for x in top10 if x["launch_date"] and x["launch_date"] >= cutoff)

    # scores
    s_conc = clamp(math.sqrt(max(0.0, hhi)))
    s_rev = clamp(math.log10(1.0 + rev_barrier) * 25.0) if rev_barrier is not None else 50.0
    s_rate = clamp((rating_barrier - 3.8) / 1.2 * 100.0) if rating_barrier is not None else 50.0
    s_price = clamp(price_cv * 200.0)
    s_new = clamp(100.0 - new_share * 100.0) if new_share is not None else 50.0
    score = 0.25 * s_conc + 0.25 * s_rev + 0.15 * s_rate + 0.15 * s_price + 0.20 * s_new

    if score < 40:
        verdict = "蓝海机会"
        advice = "可进入：尽快占位，先做差异化卖点与评论积累"
    elif score < 60:
        verdict = "中度竞争"
        advice = "可进入：需明确差异化（价格带/人群/功能），并准备评论冷启动预算"
    elif score < 75:
        verdict = "竞争激烈"
        advice = "谨慎：要有明显价格或卖点优势才进场；小预算先测试"
    else:
        verdict = "红海/头部壁垒高"
        advice = "不建议正面进入；若要进，只做细分价格带/细分人群"

    summary = {
        "asin_count": len(rows), "brand_count": len(brands),
        "total_monthly_revenue": round(total_rev, 2), "total_monthly_units": round(total_units, 1),
        "cr3": round(cr3, 4), "cr5": round(cr5, 4), "hhi": round(hhi, 1),
        "top_brand": brands[0]["brand"] if brands else None,
        "top_brand_share": round(shares[0], 4) if shares else None,
        "review_barrier_top10": round(rev_barrier, 1) if rev_barrier is not None else None,
        "rating_barrier_top10": round(rating_barrier, 2) if rating_barrier is not None else None,
        "price_mean": round(mean_price, 2), "price_min": round(min_price, 2), "price_max": round(max_price, 2),
        "price_cv": round(price_cv, 4), "low_band_share": round(low_band_share, 4),
        "price_intense": price_intense,
        "new_product_share": round(new_share, 4) if new_share is not None else None,
        "new_product_count": new_count, "new_in_top10": new_top10,
        "score_components": {"concentration": round(s_conc, 1), "review_barrier": round(s_rev, 1),
                             "rating_barrier": round(s_rate, 1), "price_competition": round(s_price, 1),
                             "new_entrant": round(s_new, 1)},
        "competition_score": round(score, 1),
        "verdict": verdict, "advice": advice,
        "as_of": as_of.isoformat() if as_of else None,
        "warnings": warnings,
    }

    payload = {"summary": summary, "brands": brands, "price_bands": price_bands,
               "top10": [{"asin": x["asin"], "brand": x["brand"], "price": x["price"], "revenue": round(x["revenue"], 2),
                          "reviews": x["reviews"], "rating": x["rating"],
                          "launch_date": x["launch_date"].isoformat() if x["launch_date"] else None} for x in top10]}

    sheets = [
        {"name": "01-竞争总览", "headers": ["指标", "数值", "说明"], "rows": [
            ["ASIN 数", summary["asin_count"], ""],
            ["品牌数", summary["brand_count"], ""],
            ["月销售额", summary["total_monthly_revenue"], ""],
            ["CR3", summary["cr3"], "前 3 品牌份额"],
            ["CR5", summary["cr5"], ""],
            ["HHI", summary["hhi"], ""],
            ["Top10 评论门槛（中位数）", summary["review_barrier_top10"], ""],
            ["Top10 平均评分", summary["rating_barrier_top10"], ""],
            ["价格变异系数", summary["price_cv"], ""],
            ["最低价格带销售额占比", summary["low_band_share"], ""],
            ["价格竞争激烈", "是" if price_intense else "否", "CV>0.35 或最低价带占比>40%"],
            ["新品销售额占比", summary["new_product_share"], ""],
            ["新品进 Top10 数", summary["new_in_top10"], ""],
            ["竞争难度分（0-100）", summary["competition_score"], "越高越难"],
            ["判断", verdict, advice],
        ], "formats": {2: C.FMT_2}, "widths": [26, 18, 44]},
        {"name": "02-品牌份额", "headers": ["排名", "品牌", "月销售额", "份额"],
         "rows": [[i + 1, b["brand"], b["revenue"], b["share"]] for i, b in enumerate(brands)],
         "formats": {3: C.FMT_MONEY, 4: C.FMT_PCT}, "widths": [8, 20, 14, 12]},
        {"name": "03-价格带竞争", "headers": ["价格带", "ASIN数", "月销售额", "月销量", "销售额占比"],
         "rows": [[b["band"], b["asin_count"], b["revenue"], b["units"], b["revenue_share"]] for b in price_bands],
         "formats": {3: C.FMT_MONEY, 4: C.FMT_1, 5: C.FMT_PCT}, "widths": [12, 9, 14, 12, 12]},
        {"name": "04-新进入者", "headers": ["项目", "数值"], "rows": [
            ["新品定义", f"上架 ≤{args.new_months} 个月（参考日 {summary['as_of'] or '—'}）"],
            ["新品数量", summary["new_product_count"] if new_count is not None else "—"],
            ["新品销售额占比", summary["new_product_share"] if new_share is not None else "—"],
            ["Top10 中新品数", new_top10 if new_top10 is not None else "—"],
        ], "formats": {2: C.FMT_PCT}, "widths": [20, 40]},
        {"name": "05-进入评分与建议", "headers": ["维度", "得分(0-100)", "权重"],
         "rows": [["集中度", summary["score_components"]["concentration"], 0.25],
                  ["评论门槛", summary["score_components"]["review_barrier"], 0.25],
                  ["评分门槛", summary["score_components"]["rating_barrier"], 0.15],
                  ["价格竞争", summary["score_components"]["price_competition"], 0.15],
                  ["新进入者", summary["score_components"]["new_entrant"], 0.20],
                  ["综合竞争难度", summary["competition_score"], 1.0]],
         "formats": {2: C.FMT_1, 3: C.FMT_PCT}, "widths": [18, 14, 10]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["样本口径", "上传的类目/竞品表（建议 Top50–100，按销量或收入排序）"],
            ["自动化程度", "上传分析：只输出建议，不改后台"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 60]},
    ]

    md = ["# 市场竞争分析", "",
          f"**一句话结论**：竞争难度分 **{summary['competition_score']:.0f}/100** → **{verdict}**。"
          f"CR3 {C.fmt_pct(summary['cr3'])}、HHI {C.fmt_num(summary['hhi'], 0)}；"
          f"Top10 评论门槛中位数 {C.fmt_num(summary['review_barrier_top10'], 0)}、平均评分 {C.fmt_num(summary['rating_barrier_top10'], 2)}。"
          f"建议：{advice}。", "",
          "## 竞争格局", ""]
    md += C.md_table(["指标", "数值"], [
        ["品牌数 / ASIN数", f"{summary['brand_count']} / {summary['asin_count']}"],
        ["CR3 / CR5", f"{C.fmt_pct(summary['cr3'])} / {C.fmt_pct(summary['cr5'])}"],
        ["HHI", C.fmt_num(summary["hhi"], 0)],
        ["第一大品牌", f"{summary['top_brand']} ({C.fmt_pct(summary['top_brand_share'])})"],
        ["Top10 评论中位数", C.fmt_num(summary["review_barrier_top10"], 0)],
        ["Top10 平均评分", C.fmt_num(summary["rating_barrier_top10"], 2)],
        ["价格区间", f"{C.fmt_money(summary['price_min'])} – {C.fmt_money(summary['price_max'])}（CV {C.fmt_num(summary['price_cv'], 2)}）"],
        ["价格竞争激烈", "是" if price_intense else "否"],
        ["新品占比 / 进 Top10", f"{C.fmt_pct(summary['new_product_share'])} / {summary['new_in_top10'] if summary['new_in_top10'] is not None else '—'}"],
    ], ["l", "r"])
    md += ["", "## 评分构成（越高越难）", ""]
    md += C.md_table(["维度", "得分", "权重"], [
        ["集中度", C.fmt_num(summary["score_components"]["concentration"], 1), "25%"],
        ["评论门槛", C.fmt_num(summary["score_components"]["review_barrier"], 1), "25%"],
        ["评分门槛", C.fmt_num(summary["score_components"]["rating_barrier"], 1), "15%"],
        ["价格竞争", C.fmt_num(summary["score_components"]["price_competition"], 1), "15%"],
        ["新进入者", C.fmt_num(summary["score_components"]["new_entrant"], 1), "20%"],
    ], ["l", "r", "r"])
    md += ["", "## 品牌份额 Top10", ""]
    md += C.md_table(["排名", "品牌", "月销售额", "份额"],
                     [[i + 1, b["brand"], C.fmt_money(b["revenue"]), C.fmt_pct(b["share"])] for i, b in enumerate(brands[:10])],
                     ["r", "l", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 评分为规则模型，用于快速比较类目；最终是否进入还需结合利润测算与自身供应链优势。"]

    C.write_outputs(args.outdir, "competition_analysis", sheets, payload, md, title="市场竞争分析")
    print(f"Competition: score={score:.1f} verdict={verdict} CR3={cr3:.1%} HHI={hhi:.0f} review_barrier={rev_barrier}")
    print("Wrote:", os.path.join(args.outdir, "competition_analysis.xlsx"), "| competition_analysis.md | competition_analysis.json")


if __name__ == "__main__":
    main()
