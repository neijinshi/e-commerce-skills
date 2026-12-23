#!/usr/bin/env python3
"""Multi-store / multi-product analysis (多店铺多产品分析).

Usage:
    python3 multi_store.py --input multi.csv --outdir out
    python3 multi_store.py --input multi.csv --inspect

Outputs: multi_store.xlsx, multi_store.json, multi_store.md
"""
import argparse
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "store": ["store", "marketplace", "site", "店铺", "站点", "国家", "market"],
    "asin": ["asin", "ASIN"],
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "category": ["category", "类目", "品类"],
    "sales": ["sales", "销售额", "销售金额", "成交额"],
    "orders": ["orders", "订单量", "订单数"],
    "units": ["units", "销量", "销售量", "件数"],
    "sessions": ["sessions", "会话数", "会话"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "花费"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售"],
    "profit": ["profit", "利润", "净利润", "毛利", "net_profit", "gross_profit"],
    "inventory": ["inventory", "库存", "fba_available", "fba库存"],
    "price": ["price", "售价", "价格"],
    "currency": ["currency", "币种", "货币"],
    "growth_rate": ["growth_rate", "增长率", "增长"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["sales"]:
        raise SystemExit("Need sales column. Run --inspect.")

    warnings = []
    currencies = set()
    rows = []
    for r in raw_rows:
        sales = C.to_num(C.col(r, col["sales"], None), None)
        if sales is None:
            continue
        store = str(C.col(r, col["store"], "")).strip() if col["store"] else ""
        asin = str(C.col(r, col["asin"], "")).strip()
        sku = str(C.col(r, col["sku"], "")).strip()
        pid = asin or sku or str(C.col(r, col["product_name"], "")).strip() or f"ROW{len(rows) + 1}"
        currency = str(C.col(r, col["currency"], "")).strip().upper() if col["currency"] else ""
        if currency:
            currencies.add(currency)
        rows.append({
            "store": store or "ALL", "asin": asin, "sku": sku, "pid": f"{store or 'ALL'}|{pid}",
            "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "category": str(C.col(r, col["category"], "")).strip() if col["category"] else "",
            "sales": sales,
            "orders": C.to_num(C.col(r, col["orders"], 0), 0) if col["orders"] else 0.0,
            "units": C.to_num(C.col(r, col["units"], 0), 0) if col["units"] else 0.0,
            "sessions": C.to_num(C.col(r, col["sessions"], 0), 0) if col["sessions"] else 0.0,
            "ad_spend": C.to_num(C.col(r, col["ad_spend"], 0), 0) if col["ad_spend"] else 0.0,
            "ad_sales": C.to_num(C.col(r, col["ad_sales"], 0), 0) if col["ad_sales"] else 0.0,
            "profit": C.to_num(C.col(r, col["profit"], None), None) if col["profit"] else None,
            "inventory": C.to_num(C.col(r, col["inventory"], None), None) if col["inventory"] else None,
            "currency": currency,
            "growth": C.to_rate(C.col(r, col["growth_rate"], None), None) if col["growth_rate"] else None,
        })
    if not rows:
        raise SystemExit("No valid rows.")
    if len(currencies) > 1:
        warnings.append(f"检测到多币种 {sorted(currencies)}：直接相加可能失真，请先换算为同一币种。")
    if not col["profit"]:
        warnings.append("缺少 profit（利润）：无法计算利润率与四象限，按销售额中位数替代利润率维度。")
    if not col["store"]:
        warnings.append("缺少 store/marketplace 列：按单店铺处理。")

    total_sales = sum(r["sales"] for r in rows)
    has_profit = col["profit"] is not None and any(r["profit"] is not None for r in rows)
    total_profit = sum((r["profit"] or 0) for r in rows) if has_profit else None
    total_ad_spend = sum(r["ad_spend"] for r in rows)
    total_ad_sales = sum(r["ad_sales"] for r in rows)
    total_orders = sum(r["orders"] for r in rows)
    total_sessions = sum(r["sessions"] for r in rows)

    def summarize(items):
        s = sum(x["sales"] for x in items)
        p = sum((x["profit"] or 0) for x in items) if has_profit else None
        ad = sum(x["ad_spend"] for x in items)
        ads = sum(x["ad_sales"] for x in items)
        return {
            "sales": round(s, 2), "profit": round(p, 2) if p is not None else None,
            "margin": round(p / s, 4) if (p is not None and s > 0) else None,
            "ad_spend": round(ad, 2),
            "acos": round(ad / ads, 4) if ads > 0 else None,
            "tacos": round(ad / s, 4) if s > 0 else None,
            "product_count": len({x["pid"] for x in items}),
            "sales_share": round(s / total_sales, 4) if total_sales > 0 else 0.0,
        }

    # stores
    by_store = defaultdict(list)
    for r in rows:
        by_store[r["store"]].append(r)
    stores = [{"store": k, **summarize(v)} for k, v in by_store.items()]
    stores.sort(key=lambda x: -x["sales"])
    for s in stores:
        s["profit_share"] = round((s["profit"] or 0) / total_profit, 4) if (has_profit and total_profit and total_profit > 0) else None

    # products (by store+pid; also aggregate product across stores for quadrant)
    by_prod = defaultdict(list)
    for r in rows:
        by_prod[r["pid"]].append(r)
    products = []
    for k, items in by_prod.items():
        p = summarize(items)
        products.append({
            "pid": k, "store": items[0]["store"], "asin": items[0]["asin"], "sku": items[0]["sku"],
            "product_name": items[0]["product_name"], "category": items[0]["category"],
            "sales": p["sales"], "profit": p["profit"], "margin": p["margin"], "acos": p["acos"], "tacos": p["tacos"],
            "orders": int(sum(x["orders"] for x in items)), "units": int(sum(x["units"] for x in items)),
            "sales_share": p["sales_share"], "growth": items[0]["growth"],
        })
    products.sort(key=lambda x: -x["sales"])

    # quadrant
    sales_vals = [p["sales"] for p in products]
    margin_vals = [p["margin"] for p in products if p["margin"] is not None]
    sales_med = statistics.median(sales_vals) if sales_vals else 0.0
    margin_med = statistics.median(margin_vals) if margin_vals else 0.0
    for p in products:
        high_sales = p["sales"] >= sales_med
        m = p["margin"] if p["margin"] is not None else 0.0
        high_margin = m >= margin_med
        if high_sales and high_margin:
            quad, action = "明星（加码）", "加预算/备货/扩词，重点保护"
        elif high_sales and not high_margin:
            quad, action = "走量（优化）", "降本、提价、控广告，提升利润率"
        elif not high_sales and high_margin:
            quad, action = "利基（测试放大）", "小步放量测试，看能否进高销象限"
        else:
            quad, action = "淘汰/观察", "停止投入，清库存或下架"
        p["quadrant"] = quad
        p["action"] = action
        p["high_sales"] = high_sales
        p["high_margin"] = high_margin

    from collections import Counter
    quadrant_counts = dict(Counter(p["quadrant"] for p in products))

    # categories
    categories = []
    if col["category"]:
        by_cat = defaultdict(list)
        for r in rows:
            by_cat[r["category"] or "未分类"].append(r)
        for k, v in by_cat.items():
            categories.append({"category": k, **summarize(v)})
        categories.sort(key=lambda x: -x["sales"])

    top_store = stores[0] if stores else None
    top_product = products[0] if products else None
    top_store_share = top_store["sales_share"] if top_store else 0.0
    top_product_share = top_product["sales_share"] if top_product else 0.0
    conc_flags = []
    if top_product_share > 0.5:
        conc_flags.append(f"单一产品占比 {top_product_share:.0%}（>50% 集中度高风险）")
    if top_store_share > 0.7 and len(stores) > 1:
        conc_flags.append(f"单一店铺占比 {top_store_share:.0%}（>70% 依赖风险）")

    actions = []
    for p in products:
        if p["quadrant"] == "明星（加码）":
            actions.append({"priority": "P0", "scope": p["pid"], "name": p["product_name"] or p["asin"] or p["sku"],
                            "action": "加码：加预算/备货/扩词", "reason": f"销售额 {p['sales']:,.0f}，利润率 {C.fmt_pct(p['margin'])}"})
    for p in products:
        if p["quadrant"] == "走量（优化）":
            actions.append({"priority": "P1", "scope": p["pid"], "name": p["product_name"] or p["asin"] or p["sku"],
                            "action": "优化利润：降本/提价/控广告", "reason": f"销售额 {p['sales']:,.0f}，利润率仅 {C.fmt_pct(p['margin'])}"})
    for p in products:
        if p["quadrant"] == "利基（测试放大）":
            actions.append({"priority": "P1", "scope": p["pid"], "name": p["product_name"] or p["asin"] or p["sku"],
                            "action": "测试放大：小预算加投，验证能否放量", "reason": f"利润率 {C.fmt_pct(p['margin'])}，销售额 {p['sales']:,.0f}"})
    for p in products:
        if p["quadrant"] == "淘汰/观察":
            actions.append({"priority": "P2", "scope": p["pid"], "name": p["product_name"] or p["asin"] or p["sku"],
                            "action": "淘汰/观察：停止投入，清库存或下架", "reason": f"销售额 {p['sales']:,.0f}，利润率 {C.fmt_pct(p['margin'])}"})
    for flag in conc_flags:
        actions.append({"priority": "P1", "scope": "集中度", "name": "—", "action": "降低集中度：培养第二增长产品/店铺", "reason": flag})

    summary = {
        "store_count": len(stores), "product_count": len(products), "category_count": len(categories),
        "total_sales": round(total_sales, 2),
        "total_profit": round(total_profit, 2) if total_profit is not None else None,
        "overall_margin": round(total_profit / total_sales, 4) if (total_profit is not None and total_sales > 0) else None,
        "total_ad_spend": round(total_ad_spend, 2),
        "overall_acos": round(total_ad_spend / total_ad_sales, 4) if total_ad_sales > 0 else None,
        "overall_tacos": round(total_ad_spend / total_sales, 4) if total_sales > 0 else None,
        "top_store": top_store["store"] if top_store else None,
        "top_store_share": round(top_store_share, 4),
        "top_product": (top_product["product_name"] or top_product["asin"] or top_product["sku"]) if top_product else None,
        "top_product_share": round(top_product_share, 4),
        "quadrant_counts": quadrant_counts,
        "sales_median": round(sales_med, 2), "margin_median": round(margin_med, 4),
        "concentration_flags": conc_flags,
        "top_action": actions[0] if actions else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "stores": stores, "products": products, "categories": categories, "actions": actions}

    store_rows = [[s["store"], s["sales"], s["sales_share"], s["profit"], s["margin"], s["acos"], s["tacos"], s["product_count"]]
                  for s in stores]
    prod_rows = [[p["store"], p["asin"] or p["sku"], p["product_name"], p["category"], p["sales"], p["sales_share"],
                  p["profit"], p["margin"], p["acos"], p["tacos"], p["quadrant"], p["action"]] for p in products]
    cat_rows = [[c["category"], c["sales"], c["sales_share"], c["profit"], c["margin"], c["acos"], c["product_count"]] for c in categories]
    action_rows = [[a["priority"], a["scope"], a["name"], a["action"], a["reason"]] for a in actions]

    sheets = [
        {"name": "01-经营总览", "headers": ["指标", "数值"], "rows": [
            ["店铺数", summary["store_count"]], ["产品数", summary["product_count"]], ["类目数", summary["category_count"]],
            ["总销售额", summary["total_sales"]], ["总利润", summary["total_profit"]], ["整体利润率", summary["overall_margin"]],
            ["总广告花费", summary["total_ad_spend"]], ["整体 ACOS", summary["overall_acos"]], ["整体 TACOS", summary["overall_tacos"]],
            ["最大店铺", f"{summary['top_store']}（{C.fmt_pct(summary['top_store_share'])}）"],
            ["最大产品", f"{summary['top_product']}（{C.fmt_pct(summary['top_product_share'])}）"],
        ] + [[f"四象限：{k}", v] for k, v in quadrant_counts.items()] + [["集中度提示", "；".join(conc_flags) or "无"]],
         "widths": [22, 50]},
        {"name": "02-店铺对比", "headers": ["店铺", "销售额", "销售额占比", "利润", "利润率", "ACOS", "TACOS", "产品数"],
         "rows": store_rows, "formats": {2: C.FMT_MONEY, 3: C.FMT_PCT, 4: C.FMT_MONEY, 5: C.FMT_PCT, 6: C.FMT_PCT, 7: C.FMT_PCT},
         "widths": [12, 12, 10, 12, 9, 8, 8, 8]},
        {"name": "03-产品四象限", "headers": ["店铺", "ASIN/SKU", "产品", "类目", "销售额", "占比", "利润", "利润率", "ACOS", "TACOS", "象限", "建议"],
         "rows": prod_rows, "formats": {5: C.FMT_MONEY, 6: C.FMT_PCT, 7: C.FMT_MONEY, 8: C.FMT_PCT, 9: C.FMT_PCT, 10: C.FMT_PCT},
         "widths": [8, 12, 22, 10, 11, 7, 10, 8, 7, 7, 16, 28]},
        {"name": "04-类目汇总", "headers": ["类目", "销售额", "占比", "利润", "利润率", "ACOS", "产品数"],
         "rows": cat_rows, "formats": {2: C.FMT_MONEY, 3: C.FMT_PCT, 4: C.FMT_MONEY, 5: C.FMT_PCT, 6: C.FMT_PCT},
         "widths": [14, 12, 9, 12, 9, 8, 8]},
        {"name": "05-资源分配建议", "headers": ["优先级", "范围", "产品/对象", "建议", "依据"], "rows": action_rows,
         "widths": [7, 16, 24, 34, 36]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["四象限阈值", f"销售额中位数 {sales_med:,.2f}；利润率中位数 {margin_med:.2%}"],
            ["自动化程度", "上传分析：只输出分析与资源分配建议"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 多店铺多产品经营分析", "",
          f"**一句话结论**：{summary['store_count']} 个店铺、{summary['product_count']} 个产品，总销售额 {C.fmt_money(summary['total_sales'])}、"
          f"总利润 {C.fmt_money(summary['total_profit'])}（利润率 {C.fmt_pct(summary['overall_margin'])}）；"
          f"最赚钱店铺：{summary['top_store']}；最大产品：{summary['top_product']}（占 {C.fmt_pct(summary['top_product_share'])}）。", "",
          "## 店铺对比", ""]
    md += C.md_table(["店铺", "销售额", "占比", "利润", "利润率", "ACOS"],
                     [[s["store"], C.fmt_money(s["sales"]), C.fmt_pct(s["sales_share"]), C.fmt_money(s["profit"]),
                       C.fmt_pct(s["margin"]), C.fmt_pct(s["acos"])] for s in stores],
                     ["l", "r", "r", "r", "r", "r"])
    md += ["", "## 产品四象限", ""]
    md += C.md_table(["产品", "店铺", "销售额", "利润率", "象限", "建议"],
                     [[p["product_name"] or p["asin"] or p["sku"], p["store"], C.fmt_money(p["sales"]), C.fmt_pct(p["margin"]),
                       p["quadrant"], p["action"]] for p in products[:20]],
                     ["l", "l", "r", "r", "l", "l"])
    if conc_flags:
        md += ["", "## 集中度风险", ""] + [f"- {f}" for f in conc_flags]
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 资源分配建议基于本期数据；调整前请结合产品生命周期与库存状态。"]

    C.write_outputs(args.outdir, "multi_store", sheets, payload, md, title="多店铺多产品经营分析")
    print(f"Multi-store: stores={len(stores)} products={len(products)} sales={total_sales:.2f} profit={total_profit} quadrants={quadrant_counts}")
    print("Wrote:", os.path.join(args.outdir, "multi_store.xlsx"), "| multi_store.md | multi_store.json")


if __name__ == "__main__":
    main()
