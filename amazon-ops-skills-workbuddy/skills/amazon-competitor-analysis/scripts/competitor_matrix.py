#!/usr/bin/env python3
"""Amazon competitor analysis matrix.

Usage:
    python3 competitor_matrix.py --input competitors.csv --outdir out
    python3 competitor_matrix.py --input competitors.xlsx --own-asin B0OWN --outdir out
    python3 competitor_matrix.py --input competitors.csv --inspect

Input: one row per ASIN; mark the own product with is_own=1 or --own-asin.
Columns: asin, brand, title, price, rating, reviews, monthly_sales, bsr, category,
material, size, color, pattern, features (semicolon separated), images, video,
a_plus, coupon, best_seller, amazon_choice, variations, launch_date, is_own.

Outputs: competitor_analysis.xlsx, competitor_analysis.json, competitor_analysis_report.md
"""

import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN", "产品ASIN", "竞品ASIN"],
    "brand": ["品牌", "brand", "品牌名"],
    "title": ["标题", "title", "产品标题", "listing标题"],
    "price": ["价格", "售价", "price", "现价", "售价($)"],
    "rating": ["评分", "星级", "rating", "平均星级"],
    "reviews": ["评论数", "评价数", "reviews", "review_count", "ratings", "评论数量"],
    "monthly_sales": ["月销量", "月销", "monthly_sales", "sales", "销量", "估算销量", "月销售量"],
    "bsr": ["bsr", "BSR", "大类排名", "排名", "best_sellers_rank"],
    "category": ["类目", "category", "分类", "品类"],
    "material": ["材质", "material", "面料"],
    "size": ["尺寸", "size", "规格", "长宽"],
    "color": ["颜色", "color", "colour", "色系"],
    "pattern": ["图案", "pattern", "风格", "style"],
    "features": ["卖点", "features", "特点", "功能", "attributes", "标签"],
    "images": ["图片数", "images", "image_count", "图片数量", "附图数"],
    "video": ["视频", "video", "是否有视频", "有视频"],
    "a_plus": ["a+", "a_plus", "aplus", "A+", "是否有A+", "A+页面"],
    "coupon": ["优惠券", "coupon", "是否有券", "券"],
    "best_seller": ["best_seller", "畅销标签", "Best Seller", "bs标", "畅销榜"],
    "amazon_choice": ["amazon_choice", "amazon's choice", "amazons_choice", "AC标", "Amazon Choice"],
    "variations": ["变体数", "variations", "variation_count", "变体数量", "颜色数"],
    "launch_date": ["上架日期", "launch_date", "上架时间", "date_first_available", "上架"],
    "is_own": ["is_own", "自有", "是否自有", "own", "本店"],
    "notes": ["备注", "notes", "note", "说明"],
}


def percentile(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def split_tokens(v):
    if v is None:
        return []
    return [x.strip().lower() for x in str(v).replace("|", ";").replace(",", ";").replace("，", ";").split(";") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--own-asin", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:14s} -> {v}")
        return
    if not col["asin"] and not col["title"]:
        raise SystemExit("Need asin or title column. Run --inspect.")

    comps = []
    for i, r in enumerate(rows, start=2):
        asin = str(C.col(r, col["asin"], "")).strip() or f"row{i}"
        price = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        if price is None or price <= 0:
            continue
        rec = {
            "asin": asin,
            "brand": str(C.col(r, col["brand"], "")).strip(),
            "title": str(C.col(r, col["title"], "")).strip(),
            "price": price,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "reviews": C.to_num(C.col(r, col["reviews"], 0)) if col["reviews"] else 0,
            "monthly_sales": C.to_num(C.col(r, col["monthly_sales"], 0)) if col["monthly_sales"] else 0,
            "bsr": C.to_num(C.col(r, col["bsr"], None), None) if col["bsr"] else None,
            "category": str(C.col(r, col["category"], "")).strip(),
            "material": str(C.col(r, col["material"], "")).strip(),
            "size": str(C.col(r, col["size"], "")).strip(),
            "color": str(C.col(r, col["color"], "")).strip(),
            "pattern": str(C.col(r, col["pattern"], "")).strip(),
            "features": split_tokens(C.col(r, col["features"], "")),
            "images": C.to_num(C.col(r, col["images"], 0), None) if col["images"] else None,
            "video": C.parse_bool(C.col(r, col["video"], None), False) if col["video"] else False,
            "a_plus": C.parse_bool(C.col(r, col["a_plus"], None), False) if col["a_plus"] else False,
            "coupon": C.parse_bool(C.col(r, col["coupon"], None), False) if col["coupon"] else False,
            "best_seller": C.parse_bool(C.col(r, col["best_seller"], None), False) if col["best_seller"] else False,
            "amazon_choice": C.parse_bool(C.col(r, col["amazon_choice"], None), False) if col["amazon_choice"] else False,
            "variations": C.to_num(C.col(r, col["variations"], 0), None) if col["variations"] else None,
            "launch_date": C.parse_date(C.col(r, col["launch_date"], None)).isoformat() if col["launch_date"] and C.parse_date(C.col(r, col["launch_date"], None)) else "",
            "notes": str(C.col(r, col["notes"], "")).strip(),
            "is_own": C.parse_bool(C.col(r, col["is_own"], None), False) if col["is_own"] else False,
        }
        comps.append(rec)

    if not comps:
        raise SystemExit("No valid competitor rows (need price > 0).")

    own = None
    for c in comps:
        if args.own_asin and c["asin"].lower() == args.own_asin.lower():
            c["is_own"] = True
        if c["is_own"]:
            own = c
            break
    others = [c for c in comps if c is not own]
    if not others:
        raise SystemExit("Need at least one competitor besides the own product.")

    prices = [c["price"] for c in others]
    price_stats = {
        "min": min(prices), "p25": percentile(prices, 0.25), "median": percentile(prices, 0.5),
        "p75": percentile(prices, 0.75), "max": max(prices),
    }
    ratings = [c["rating"] for c in others if c["rating"]]
    reviews = [c["reviews"] for c in others]
    sales = [c["monthly_sales"] for c in others]
    total_sales = sum(sales)
    top3 = sorted(others, key=lambda x: -x["monthly_sales"])[:3]
    top3_sales = sum(c["monthly_sales"] for c in top3)

    own_price = own["price"] if own else None
    price_index = (own_price / price_stats["median"] - 1) if (own_price and price_stats["median"]) else None
    own_reviews = own["reviews"] if own else None
    median_reviews = percentile(reviews, 0.5)
    top3_median_reviews = percentile([c["reviews"] for c in top3], 0.5)
    review_gap = (median_reviews - own_reviews) if (own and median_reviews is not None) else None

    # attribute comparison
    def attrs_of(c):
        out = set()
        for key in ("material", "size", "color", "pattern"):
            if c.get(key):
                out.add(f"{key}:{c[key].strip().lower()}")
        for f in c.get("features", []):
            out.add(f"feature:{f}")
        return out

    own_attrs = attrs_of(own) if own else set()
    attr_rows = defaultdict(lambda: {"count": 0, "top3": 0, "asins": []})
    for c in others:
        for a in attrs_of(c):
            attr_rows[a]["count"] += 1
            attr_rows[a]["asins"].append(c["asin"])
    for c in top3:
        for a in attrs_of(c):
            attr_rows[a]["top3"] += 1

    n_other = len(others)
    attr_table = []
    for a, v in sorted(attr_rows.items(), key=lambda x: (-x[1]["top3"], -x[1]["count"])):
        typ, val = a.split(":", 1)
        in_own = a in own_attrs
        if v["top3"] >= 2 and not in_own:
            verdict = "机会：Top3 有、我没有"
        elif in_own and v["top3"] >= 2:
            verdict = "已具备（Top3 标配）"
        elif v["count"] >= (n_other + 1) // 2 and not in_own:
            verdict = "基础项：多数竞品有、我没有"
        elif v["count"] == 0:
            verdict = "空白"
        else:
            verdict = "差异项"
        attr_table.append({"attribute": val, "type": typ, "competitor_count": v["count"],
                           "coverage": v["count"] / n_other if n_other else 0,
                           "top3_count": v["top3"], "own": in_own, "verdict": verdict,
                           "asins": ", ".join(v["asins"])})
    # own-only attributes
    for a in own_attrs - set(attr_rows.keys()):
        typ, val = a.split(":", 1)
        attr_table.append({"attribute": val, "type": typ, "competitor_count": 0, "coverage": 0.0,
                           "top3_count": 0, "own": True, "verdict": "自有独有/待确认", "asins": ""})

    feature_cov = {
        "a_plus": sum(1 for c in others if c["a_plus"]) / n_other,
        "video": sum(1 for c in others if c["video"]) / n_other,
        "coupon": sum(1 for c in others if c["coupon"]) / n_other,
        "best_seller": sum(1 for c in others if c["best_seller"]) / n_other,
        "amazon_choice": sum(1 for c in others if c["amazon_choice"]) / n_other,
        "images_ge_7": sum(1 for c in others if (c["images"] or 0) >= 7) / n_other,
        "variations_gt_1": sum(1 for c in others if (c["variations"] or 0) > 1) / n_other,
    }

    matrix = []
    for c in comps:
        matrix.append({
            **c,
            "price_vs_own": (c["price"] / own_price - 1) if own_price else None,
            "sales_share": (c["monthly_sales"] / total_sales) if total_sales and not c["is_own"] else None,
            "review_gap_vs_own": (c["reviews"] - own_reviews) if own_reviews is not None else None,
            "is_top3": c in top3,
        })

    opportunities = [a for a in attr_table if a["verdict"].startswith("机会")]
    basis = [a for a in attr_table if a["verdict"].startswith("基础项")]

    summary = {
        "competitor_count": n_other, "has_own": own is not None,
        "price_median": price_stats["median"], "own_price": own_price, "own_price_index": price_index,
        "median_reviews": median_reviews, "own_reviews": own_reviews, "review_gap": review_gap,
        "top3_median_reviews": top3_median_reviews,
        "top3_sales_share": top3_sales / total_sales if total_sales else None,
        "own_sales_share": (own["monthly_sales"] / total_sales) if (own and total_sales) else None,
        "total_monthly_sales": total_sales,
        "feature_coverage": feature_cov,
        "opportunity_count": len(opportunities), "basis_gap_count": len(basis),
    }

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    C.write_json(os.path.join(outdir, "competitor_analysis.json"), {
        "summary": summary, "price_stats": price_stats, "matrix": matrix, "attributes": attr_table,
        "top3": [c["asin"] for c in top3], "opportunities": opportunities, "basis_gaps": basis,
    })

    matrix_rows = []
    for m in matrix:
        matrix_rows.append([m["asin"], m["brand"], m["title"][:60], m["price"], m["rating"], int(m["reviews"]),
                            int(m["monthly_sales"]), m["sales_share"], m["bsr"], m["material"], m["size"], m["color"],
                            "; ".join(m["features"]), m["images"], "是" if m["a_plus"] else "", "是" if m["video"] else "",
                            "是" if m["coupon"] else "", "是" if m["best_seller"] else "", "是" if m["amazon_choice"] else "",
                            m["variations"], m["price_vs_own"], m["review_gap_vs_own"], "是" if m["is_own"] else "",
                            "是" if m["is_top3"] else ""])
    attr_rows_out = [[a["attribute"], a["type"], a["competitor_count"], a["coverage"], a["top3_count"],
                      "是" if a["own"] else "否", a["verdict"], a["asins"]] for a in attr_table]
    sheets = [
        {"name": "01-竞品对比矩阵", "headers": ["ASIN", "品牌", "标题", "价格", "评分", "评论数", "月销量", "月销份额", "BSR",
                                                "材质", "尺寸", "颜色", "卖点/功能", "图片数", "A+", "视频", "优惠券", "Best Seller",
                                                "Amazon's Choice", "变体数", "相对自有价格", "评论差(竞品−自有)", "自有", "Top3"],
         "rows": matrix_rows,
         "formats": {4: C.FMT_MONEY, 5: C.FMT_2, 6: C.FMT_INT, 7: C.FMT_INT, 8: C.FMT_PCT, 9: C.FMT_INT, 14: C.FMT_INT,
                     20: C.FMT_INT, 21: C.FMT_PCT, 22: C.FMT_INT},
         "widths": [14, 12, 34, 8, 6, 8, 8, 8, 8, 10, 8, 8, 26, 7, 5, 5, 6, 8, 10, 7, 9, 11, 5, 5]},
        {"name": "02-价格带", "headers": ["指标", "数值"], "rows": [
            ["最低价", price_stats["min"]], ["P25", price_stats["p25"]], ["中位数", price_stats["median"]],
            ["P75", price_stats["p75"]], ["最高价", price_stats["max"]], ["自有售价", own_price],
            ["自有相对中位", price_index]], "formats": {2: C.FMT_2}},
        {"name": "03-评论与销量门槛", "headers": ["指标", "数值"], "rows": [
            ["竞品中位评论数", median_reviews], ["Top3 中位评论数", top3_median_reviews], ["自有评论数", own_reviews],
            ["评论差（中位−自有）", review_gap], ["Top3 月销份额", summary["top3_sales_share"]],
            ["自有月销份额", summary["own_sales_share"]], ["竞品月销合计", total_sales],
            ["A+ 覆盖率", feature_cov["a_plus"]], ["视频覆盖率", feature_cov["video"]],
            ["优惠券覆盖率", feature_cov["coupon"]], ["图片≥7 覆盖率", feature_cov["images_ge_7"]],
            ["多变体覆盖率", feature_cov["variations_gt_1"]]],
         "formats": {2: C.FMT_2}},
        {"name": "04-属性卖点对比", "headers": ["属性/卖点", "类型", "竞品覆盖数", "覆盖率", "Top3覆盖数", "自有", "判断", "覆盖ASIN"],
         "rows": attr_rows_out, "formats": {3: C.FMT_INT, 4: C.FMT_PCT, 5: C.FMT_INT}, "widths": [22, 10, 10, 9, 9, 6, 28, 40]},
        {"name": "05-差异化机会", "headers": ["机会点", "类型", "Top3覆盖数", "竞品覆盖数", "建议"], "rows": [
            [a["attribute"], a["type"], a["top3_count"], a["competitor_count"],
             "评估加入 Listing/图片/卖点；先确认供应链能否支持"] for a in opportunities]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["自有产品", "输入表中 is_own=1 或 --own-asin 指定；没有自有行时价格指数/评论差为空"],
            ["Top3", "按月销量最高的 3 个竞品"],
            ["属性抽取", "material/size/color/pattern 列 + features 列（分号分隔）"],
            ["判断规则", "Top3 覆盖≥2 且自有没有 → 机会；多数竞品有且自有没有 → 基础项；自有有且 Top3 覆盖≥2 → 已具备"],
            ["数据口径", "竞品数据来自上传文件（领星/卖家精灵/Helium 10 等），需注意估算销量口径差异"],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "competitor_analysis.xlsx"), sheets, title="竞品深度分析")

    lines = ["# 竞品分析简报（老板版）", "",
             f"**一句话结论**：竞品 {n_other} 个，价格中位 {price_stats['median']:.2f}；自有价格指数 {C.fmt_pct(price_index) if price_index is not None else '—'}；"
             f"Top3 占月销 {C.fmt_pct(summary['top3_sales_share'])}，自有占 {C.fmt_pct(summary['own_sales_share'])}；发现 {len(opportunities)} 个机会点。",
             "", "## 价格带", "",
             f"- 最低 {price_stats['min']:.2f} / P25 {price_stats['p25']:.2f} / 中位 {price_stats['median']:.2f} / P75 {price_stats['p75']:.2f} / 最高 {price_stats['max']:.2f}",
             f"- 自有售价 {own_price if own_price else '—'}（相对中位 {C.fmt_pct(price_index) if price_index is not None else '—'}）",
             "", "## 评论与销量门槛", "",
             f"- 竞品中位评论数 {median_reviews if median_reviews is not None else '—'}；Top3 中位评论数 {top3_median_reviews if top3_median_reviews is not None else '—'}；自有评论数 {own_reviews if own_reviews is not None else '—'}",
             f"- Top3 月销份额 {C.fmt_pct(summary['top3_sales_share'])}；自有月销份额 {C.fmt_pct(summary['own_sales_share'])}",
             "", "## Top3 竞品", ""]
    for c in top3:
        lines.append(f"- {c['asin']}（{c['brand'] or '—'}）：价格 {c['price']:.2f}，评分 {c['rating'] or '—'}，评论 {int(c['reviews'])}，月销 {int(c['monthly_sales'])}")
    if opportunities:
        lines += ["", "## 差异化机会（Top3 有、我没有）", ""]
        for a in opportunities[:8]:
            lines.append(f"- **{a['attribute']}**（{a['type']}）：Top3 中 {a['top3_count']} 个、竞品中 {a['competitor_count']} 个有")
    if basis:
        lines += ["", "## 基础项缺口（多数竞品有、我没有）", ""]
        for a in basis[:8]:
            lines.append(f"- **{a['attribute']}**：{a['competitor_count']}/{n_other} 竞品有")
    lines += ["", "> 竞品销量为估算口径，需结合领星/卖家精灵实际数据复核；属性判断需确认自有供应链能否支持。"]
    C.write_text(os.path.join(outdir, "competitor_analysis_report.md"), "\n".join(lines))

    print(f"Competitors: {n_other}  Own: {own['asin'] if own else '—'}  Price median: {price_stats['median']:.2f}  Own index: {C.fmt_pct(price_index) if price_index is not None else '—'}")
    print(f"Top3 sales share: {C.fmt_pct(summary['top3_sales_share'])}  Own share: {C.fmt_pct(summary['own_sales_share'])}")
    print("Opportunities:", [a["attribute"] for a in opportunities[:8]])
    print("Wrote:", os.path.join(outdir, "competitor_analysis.xlsx"), "| competitor_analysis_report.md | competitor_analysis.json")


if __name__ == "__main__":
    main()
