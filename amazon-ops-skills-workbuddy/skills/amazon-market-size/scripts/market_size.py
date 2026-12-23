#!/usr/bin/env python3
"""Market size analysis (市场容量分析).

Usage:
    python3 market_size.py --input market.csv --outdir out
    python3 market_size.py --input market.csv --inspect
    python3 market_size.py --input market.csv --bands 0,15,25,35,50,75 --new-months 12 --as-of 2026-12-17

Outputs: market_size.xlsx, market_size.json, market_size.md
"""
import argparse
import datetime as dt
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
    "price": ["price", "售价", "价格", "avg_price"],
    "monthly_sales": ["monthly_sales", "月销量", "月销售量", "30天销量", "estimated_sales", "sales_volume"],
    "monthly_revenue": ["monthly_revenue", "月销售额", "月营收", "30天销售额", "estimated_revenue"],
    "prev_month_revenue": ["prev_month_revenue", "上月销售额", "上月营收"],
    "prev_month_sales": ["prev_month_sales", "上月销量"],
    "rating": ["rating", "评分", "星级"],
    "reviews": ["reviews", "评论数", "评价数", "review_count"],
    "launch_date": ["launch_date", "上架日期", "上架时间", "上线日期", "date_first_available"],
    "bsr": ["bsr", "best_sellers_rank", "类目排名"],
}


def parse_bands(text):
    edges = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            edges.append(float(part))
        except ValueError:
            pass
    edges = sorted(set(edges))
    if len(edges) < 2:
        edges = [0.0, 15.0, 25.0, 35.0, 50.0, 75.0]
    return edges


def band_labels(edges):
    labels = []
    for i in range(len(edges) - 1):
        if i == 0 and edges[0] <= 0:
            labels.append(f"<{edges[1]:g}")
        else:
            labels.append(f"{edges[i]:g}-{edges[i + 1]:g}")
    labels.append(f"≥{edges[-1]:g}")
    return labels


def band_of(price, edges):
    for i in range(len(edges) - 1):
        if price < edges[i + 1]:
            return i
    return len(edges) - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--bands", default="0,15,25,35,50,75")
    ap.add_argument("--new-months", type=int, default=12)
    ap.add_argument("--as-of", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["price"] or not (col["monthly_sales"] or col["monthly_revenue"]):
        raise SystemExit("Need at least price and (monthly_sales or monthly_revenue). Run --inspect.")

    warnings = []
    if not col["brand"]:
        warnings.append("缺少 brand 列：品牌集中度按 UNKNOWN 处理，结果不可靠。")
    if not col["launch_date"]:
        warnings.append("缺少 launch_date 列：无法计算新品占比。")

    edges = parse_bands(args.bands)
    labels = band_labels(edges)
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
        prev_rev = C.to_num(C.col(r, col["prev_month_revenue"], None), None) if col["prev_month_revenue"] else None
        prev_units = C.to_num(C.col(r, col["prev_month_sales"], None), None) if col["prev_month_sales"] else None
        prev = prev_rev if prev_rev is not None else (price * prev_units if prev_units is not None else None)
        launch = C.parse_date(C.col(r, col["launch_date"], None)) if col["launch_date"] else None
        if launch and (as_of is None or launch > as_of):
            as_of = max(as_of, launch) if as_of else launch
        rows.append({
            "asin": str(C.col(r, col["asin"], "") or f"ROW{i}").strip() or f"ROW{i}",
            "name": str(C.col(r, col["product_name"], "")).strip(),
            "brand": (str(C.col(r, col["brand"], "")).strip() or "UNKNOWN") if col["brand"] else "UNKNOWN",
            "price": price,
            "units": units,
            "revenue": rev,
            "prev_revenue": prev,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "reviews": C.to_num(C.col(r, col["reviews"], None), None) if col["reviews"] else None,
            "launch_date": launch,
            "bsr": C.to_num(C.col(r, col["bsr"], None), None) if col["bsr"] else None,
        })
    if not rows:
        raise SystemExit("No valid rows (need revenue > 0). Run --inspect.")

    total_rev = sum(x["revenue"] for x in rows)
    total_units = sum(x["units"] for x in rows)
    avg_price = C.safe_div(total_rev, total_units)
    prices = [x["price"] for x in rows if x["price"] > 0]
    median_price = statistics.median(prices) if prices else None

    # brand shares
    brand_acc = defaultdict(lambda: {"revenue": 0.0, "units": 0.0, "count": 0})
    for x in rows:
        b = brand_acc[x["brand"]]
        b["revenue"] += x["revenue"]
        b["units"] += x["units"]
        b["count"] += 1
    brands = []
    for name, b in brand_acc.items():
        brands.append({"brand": name, "revenue": round(b["revenue"], 2), "units": round(b["units"], 1),
                       "asin_count": b["count"], "share": C.safe_div(b["revenue"], total_rev)})
    brands.sort(key=lambda z: -z["revenue"])
    shares = [b["share"] for b in brands]
    hhi = sum((s * 100.0) ** 2 for s in shares)
    cr3 = sum(shares[:3])
    cr5 = sum(shares[:5])
    top_brand_share = shares[0] if shares else None

    # price bands
    band_acc = [{"band": labels[i], "count": 0, "revenue": 0.0, "units": 0.0, "ratings": []} for i in range(len(labels))]
    for x in rows:
        bi = band_of(x["price"], edges)
        ba = band_acc[bi]
        ba["count"] += 1
        ba["revenue"] += x["revenue"]
        ba["units"] += x["units"]
        if x["rating"]:
            ba["ratings"].append(x["rating"])
    price_bands = []
    for ba in band_acc:
        price_bands.append({
            "band": ba["band"], "asin_count": ba["count"], "revenue": round(ba["revenue"], 2),
            "units": round(ba["units"], 1), "revenue_share": C.safe_div(ba["revenue"], total_rev),
            "avg_rating": (sum(ba["ratings"]) / len(ba["ratings"])) if ba["ratings"] else None,
        })

    # new product share
    new_share = None
    new_count = None
    if as_of and col["launch_date"]:
        cutoff = as_of - dt.timedelta(days=int(args.new_months * 30.44))
        new_rows = [x for x in rows if x["launch_date"] and x["launch_date"] >= cutoff]
        new_share = C.safe_div(sum(x["revenue"] for x in new_rows), total_rev)
        new_count = len(new_rows)

    # growth
    prev_total = sum(x["prev_revenue"] for x in rows if x["prev_revenue"] is not None)
    has_prev = any(x["prev_revenue"] is not None for x in rows)
    growth = C.pct_change(total_rev, prev_total) if has_prev and prev_total > 0 else None

    # ratings
    ratings = [x["rating"] for x in rows if x["rating"]]
    avg_rating = sum(ratings) / len(ratings) if ratings else None

    # levels
    if total_rev < 50000:
        market_level = "小市场"
    elif total_rev < 200000:
        market_level = "中等市场"
    elif total_rev < 1000000:
        market_level = "大市场"
    else:
        market_level = "超大市场"

    if hhi < 1500:
        concentration_level = "分散"
    elif hhi < 2500:
        concentration_level = "中度集中"
    else:
        concentration_level = "高度集中"

    if growth is None:
        growth_level = "未知"
    elif growth > 0.15:
        growth_level = "快速增长"
    elif growth > 0.05:
        growth_level = "稳步增长"
    elif growth >= -0.05:
        growth_level = "平稳"
    else:
        growth_level = "萎缩"

    if market_level == "小市场":
        verdict = "谨慎进入：市场偏小"
    elif concentration_level == "高度集中" and new_share is not None and new_share < 0.05:
        verdict = "谨慎进入：头部集中且新品难突围"
    elif market_level in ("大市场", "超大市场") and growth_level != "萎缩" and concentration_level != "高度集中":
        verdict = "值得进入：市场大且格局未固化"
    elif market_level in ("大市场", "超大市场") and concentration_level == "高度集中":
        verdict = "细分切入：市场大但头部集中，只打细分价格带/人群"
    elif market_level == "中等市场":
        verdict = "可关注：中等市场，需结合竞争门槛判断"
    else:
        verdict = "谨慎进入"

    if new_share is not None and new_share >= 0.15 and concentration_level != "高度集中":
        verdict += "（新品占比高，仍有突围机会）"

    summary = {
        "asin_count": len(rows), "brand_count": len(brands),
        "total_monthly_revenue": round(total_rev, 2), "total_monthly_units": round(total_units, 1),
        "avg_price": round(avg_price, 2) if avg_price else None,
        "median_price": round(median_price, 2) if median_price else None,
        "cr3": round(cr3, 4), "cr5": round(cr5, 4), "hhi": round(hhi, 1),
        "top_brand_share": round(top_brand_share, 4) if top_brand_share is not None else None,
        "new_product_share": round(new_share, 4) if new_share is not None else None,
        "new_product_count": new_count,
        "growth_rate": round(growth, 4) if growth is not None else None,
        "avg_rating": round(avg_rating, 2) if avg_rating else None,
        "market_level": market_level, "concentration_level": concentration_level,
        "growth_level": growth_level, "verdict": verdict,
        "as_of": as_of.isoformat() if as_of else None,
        "warnings": warnings,
    }

    payload = {"summary": summary, "price_bands": price_bands, "brands": brands,
               "rows": [{**{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in x.items()}} for x in rows],
               "bands": edges, "new_months": args.new_months}

    # Excel
    overview_rows = [
        ["月销售额", summary["total_monthly_revenue"], "估算口径，见说明"],
        ["月销量", summary["total_monthly_units"], ""],
        ["加权均价", summary["avg_price"], ""],
        ["中位价", summary["median_price"], ""],
        ["ASIN 数", summary["asin_count"], ""],
        ["品牌数", summary["brand_count"], ""],
        ["CR3", summary["cr3"], "前 3 品牌份额"],
        ["CR5", summary["cr5"], ""],
        ["HHI", summary["hhi"], "品牌份额平方和（0–10000）"],
        ["第一大品牌份额", summary["top_brand_share"], ""],
        ["新品占比", summary["new_product_share"], f"上架 ≤{args.new_months} 个月"],
        ["月增长率", summary["growth_rate"], "缺上月数据时为 —"],
        ["平均评分", summary["avg_rating"], ""],
        ["市场规模档位", summary["market_level"], ""],
        ["竞争集中度", summary["concentration_level"], ""],
        ["增长档位", summary["growth_level"], ""],
        ["判断", summary["verdict"], ""],
    ]
    band_rows = [[b["band"], b["asin_count"], b["revenue"], b["units"], b["revenue_share"], b["avg_rating"]]
                 for b in price_bands]
    brand_rows = [[i + 1, b["brand"], b["revenue"], b["units"], b["asin_count"], b["share"]] for i, b in enumerate(brands)]
    detail_rows = [[x["asin"], x["name"], x["brand"], x["price"], x["units"], x["revenue"], x["rating"], x["reviews"],
                    x["launch_date"].isoformat() if x["launch_date"] else "", x["bsr"]] for x in rows]
    notes = [["项目", "说明"],
             ["数据来源", os.path.basename(args.input)],
             ["月销售额口径", "monthly_revenue 优先；否则 price × monthly_sales"],
             ["参考日期", summary["as_of"] or "—"],
             ["价格带边界", args.bands],
             ["自动化程度", "上传分析：只输出建议，不改后台"]]
    for w in warnings:
        notes.append(["数据提示", w])

    sheets = [
        {"name": "01-市场总览", "headers": ["指标", "数值", "说明"], "rows": overview_rows,
         "formats": {2: C.FMT_MONEY}, "widths": [20, 18, 34]},
        {"name": "02-价格带分布", "headers": ["价格带", "ASIN数", "月销售额", "月销量", "销售额占比", "平均评分"],
         "rows": band_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_1, 5: C.FMT_PCT, 6: C.FMT_2},
         "widths": [14, 10, 14, 12, 12, 10]},
        {"name": "03-品牌份额", "headers": ["排名", "品牌", "月销售额", "月销量", "ASIN数", "销售额份额"],
         "rows": brand_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_1, 6: C.FMT_PCT},
         "widths": [8, 18, 14, 12, 9, 12]},
        {"name": "04-ASIN明细", "headers": ["ASIN", "产品", "品牌", "售价", "月销量", "月销售额", "评分", "评论数", "上架日期", "BSR"],
         "rows": detail_rows, "formats": {4: C.FMT_2, 5: C.FMT_1, 6: C.FMT_MONEY, 7: C.FMT_2, 8: C.FMT_INT},
         "widths": [14, 30, 14, 10, 10, 13, 8, 9, 12, 8]},
        {"name": "05-口径与说明", "headers": ["项目", "内容"], "rows": notes, "widths": [18, 60]},
    ]
    md = ["# 市场容量分析", "",
          f"**一句话结论**：类目月销售额 {C.fmt_money(summary['total_monthly_revenue'])}、月销量 {C.fmt_num(summary['total_monthly_units'], 0)}，"
          f"加权均价 {C.fmt_money(summary['avg_price'])}；{summary['market_level']} · {summary['concentration_level']}"
          f"（CR3 {C.fmt_pct(summary['cr3'])}，HHI {C.fmt_num(summary['hhi'], 0)}）· 增长 {summary['growth_level']}；"
          f"**{summary['verdict']}**。", "",
          "## 核心指标", ""]
    md += C.md_table(["指标", "数值"], [
        ["月销售额", C.fmt_money(summary["total_monthly_revenue"])],
        ["月销量", C.fmt_num(summary["total_monthly_units"], 0)],
        ["加权均价", C.fmt_money(summary["avg_price"])],
        ["品牌数 / ASIN数", f"{summary['brand_count']} / {summary['asin_count']}"],
        ["CR3 / CR5", f"{C.fmt_pct(summary['cr3'])} / {C.fmt_pct(summary['cr5'])}"],
        ["HHI", C.fmt_num(summary["hhi"], 0)],
        ["新品占比", C.fmt_pct(summary["new_product_share"])],
        ["月增长率", C.fmt_pct(summary["growth_rate"])],
        ["平均评分", C.fmt_num(summary["avg_rating"], 2)],
    ], ["l", "r"])
    md += ["", "## 价格带分布", ""]
    md += C.md_table(["价格带", "ASIN数", "月销售额", "销售额占比"],
                     [[b["band"], b["asin_count"], C.fmt_money(b["revenue"]), C.fmt_pct(b["revenue_share"])] for b in price_bands],
                     ["l", "r", "r", "r"])
    md += ["", "## 品牌份额 Top10", ""]
    md += C.md_table(["排名", "品牌", "月销售额", "份额"],
                     [[i + 1, b["brand"], C.fmt_money(b["revenue"]), C.fmt_pct(b["share"])] for i, b in enumerate(brands[:10])],
                     ["r", "l", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 说明：销量/销售额为上传数据口径（第三方估算或店铺实际），不同工具差异较大；判断仅供参考。"]

    C.write_outputs(args.outdir, "market_size", sheets, payload, md, title="市场容量分析")
    print(f"Market: revenue={total_rev:,.2f} units={total_units:,.0f} brands={len(brands)} CR3={cr3:.1%} HHI={hhi:.0f} -> {market_level}/{concentration_level}/{verdict}")
    print("Wrote:", os.path.join(args.outdir, "market_size.xlsx"), "| market_size.md | market_size.json")


if __name__ == "__main__":
    main()
