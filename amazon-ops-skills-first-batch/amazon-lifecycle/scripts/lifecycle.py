#!/usr/bin/env python3
"""Product lifecycle management (产品生命周期管理).

Usage:
    python3 lifecycle.py --input lifecycle.csv --outdir out
    python3 lifecycle.py --input lifecycle.csv --inspect

Outputs: lifecycle.xlsx, lifecycle.json, lifecycle.md
"""
import argparse
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "period": ["period", "month", "date", "月份", "期间", "日期", "统计日期"],
    "sku": ["sku", "SKU", "msku"],
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "units": ["units", "销量", "销售量", "件数"],
    "sales": ["sales", "销售额", "销售金额", "成交额"],
    "sessions": ["sessions", "会话数", "会话"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "花费"],
    "ad_sales": ["ad_sales", "广告销售额"],
    "price": ["price", "售价", "价格"],
    "rating": ["rating", "评分", "星级"],
    "reviews": ["reviews", "评论数", "评价数"],
    "fba_available": ["fba_available", "fba库存", "可售库存", "库存"],
    "launch_date": ["launch_date", "上架日期", "上线日期"],
    "margin": ["margin", "毛利率", "利润率", "gross_margin"],
}

STRATEGY = {
    "导入期": {"pricing": "渗透/测试价，可用 coupon 冷启动", "ads": "高预算拉曝光：自动 + 精准核心词",
             "inventory": "小批量快返", "listing": "强化主图/首评与收录", "goal": "首评 ≥5、核心词收录"},
    "成长期": {"pricing": "维持或小步提价保利润", "ads": "放量精准 + 拓词，扩 ASIN 定投",
             "inventory": "加大备货、锁产能", "listing": "优化转化与 A+", "goal": "份额与排名提升"},
    "成熟期": {"pricing": "稳价、组合销售", "ads": "控 ACOS、守品牌词", "inventory": "按需补货防积压",
             "listing": "微调不动大改", "goal": "利润率与现金流"},
    "衰退期": {"pricing": "小幅促销去库存", "ads": "降预算，只留高 ROI 词", "inventory": "不补货，清在途",
             "listing": "不投入", "goal": "收回库存资金"},
    "清仓/淘汰": {"pricing": "折扣/清仓价", "ads": "停止或仅品牌词", "inventory": "移除/清货", "listing": "可下架",
               "goal": "止损"},
}


def parse_period(value):
    if value is None or str(value).strip() == "":
        return None
    d = C.parse_date(value)
    if d:
        return d
    s = str(value).strip()
    try:
        if len(s) == 7 and s[4] == "-":
            return dt.date(int(s[:4]), int(s[5:7]), 1)
        if len(s) == 6 and s.isdigit():
            return dt.date(int(s[:4]), int(s[4:6]), 1)
        if len(s) == 4 and s.isdigit():
            return dt.date(int(s), 12, 31)
    except Exception:
        return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--growth-threshold", type=float, default=0.10)
    ap.add_argument("--decline-threshold", type=float, default=-0.15)
    ap.add_argument("--new-months", type=int, default=3)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["period"] or not (col["sku"] or col["asin"]):
        raise SystemExit("Need period and sku/asin columns. Run --inspect.")
    if not col["units"] and not col["sales"]:
        raise SystemExit("Need units or sales column. Run --inspect.")

    warnings = []
    series = defaultdict(lambda: {"sku": None, "name": "", "asin": "", "rows": []})
    for r in raw_rows:
        p = parse_period(C.col(r, col["period"], None))
        if not p:
            continue
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip()
        if not sku:
            continue
        s = series[sku]
        s["sku"] = sku
        s["name"] = s["name"] or str(C.col(r, col["product_name"], "")).strip()
        s["asin"] = s["asin"] or str(C.col(r, col["asin"], "")).strip()
        price = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        units = C.to_num(C.col(r, col["units"], None), None) if col["units"] else None
        sales = C.to_num(C.col(r, col["sales"], None), None) if col["sales"] else None
        if units is None and sales is not None and price:
            units = sales / price if price > 0 else 0.0
        if units is None:
            units = 0.0
        if sales is None and price:
            sales = units * price
        s["rows"].append({
            "period": p, "units": units, "sales": sales,
            "sessions": C.to_num(C.col(r, col["sessions"], None), None) if col["sessions"] else None,
            "ad_spend": C.to_num(C.col(r, col["ad_spend"], None), None) if col["ad_spend"] else None,
            "ad_sales": C.to_num(C.col(r, col["ad_sales"], None), None) if col["ad_sales"] else None,
            "fba_available": C.to_num(C.col(r, col["fba_available"], None), None) if col["fba_available"] else None,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "launch_date": C.parse_date(C.col(r, col["launch_date"], None)) if col["launch_date"] else None,
            "margin": C.to_rate(C.col(r, col["margin"], None), None) if col["margin"] else None,
        })
    if not series:
        raise SystemExit("No valid rows (need period and sku/asin).")

    products = []
    for sku, s in series.items():
        rows = sorted(s["rows"], key=lambda x: x["period"])
        if len(rows) < 2:
            warnings.append(f"{sku}: 仅 1 期数据，趋势判断不可靠。")
        units = [r["units"] for r in rows]
        n = len(units)
        latest = rows[-1]
        prev_u = units[-2] if n >= 2 else None
        mom = C.pct_change(units[-1], prev_u) if prev_u else None
        recent = units[-3:]
        prev3 = units[-6:-3] if n >= 6 else units[:-3] if n >= 4 else []
        recent_avg = sum(recent) / len(recent)
        prev3_avg = sum(prev3) / len(prev3) if prev3 else None
        if prev3_avg and prev3_avg > 0:
            trend = (recent_avg - prev3_avg) / prev3_avg
        else:
            trend = mom
        # consecutive decline
        consec = 0
        for i in range(n - 1, 0, -1):
            if units[i] < units[i - 1]:
                consec += 1
            else:
                break
        launch = next((r["launch_date"] for r in rows if r["launch_date"]), None)
        if launch:
            months_since = (latest["period"].year - launch.year) * 12 + (latest["period"].month - launch.month)
            months_since = max(0, months_since)
        else:
            months_since = n
        fba = latest.get("fba_available")
        inv_days = (fba / (recent_avg / 30.0)) if (fba is not None and recent_avg > 0) else None
        margin = next((r["margin"] for r in reversed(rows) if r["margin"] is not None), None)
        cum_units = sum(units)
        latest_sales = latest.get("sales") or 0.0

        # stage decision
        is_new = (launch is not None and months_since <= args.new_months) or (launch is None and n <= 2)
        declining = (consec >= 2) or (trend is not None and trend <= args.decline_threshold)
        growing = (trend is not None and trend >= args.growth_threshold)
        if is_new:
            stage = "导入期"
            reason = f"上架 {months_since} 个月（≤{args.new_months} 个月）"
        elif declining and ((margin is not None and margin < 0) or (inv_days is not None and inv_days > 120)):
            stage = "清仓/淘汰"
            bits = []
            if margin is not None and margin < 0:
                bits.append(f"毛利率 {margin:.1%}")
            if inv_days is not None and inv_days > 120:
                bits.append(f"库存可售 {inv_days:.0f} 天")
            reason = "衰退且" + "、".join(bits)
        elif declining:
            reason = (f"连续 {consec} 期下滑" if consec >= 2 else f"近 3 期较前 3 期 {trend:+.1%}")
            stage = "衰退期"
        elif growing:
            reason = f"近 3 期趋势 {trend:+.1%}（≥+10%）"
            stage = "成长期"
        else:
            reason = f"趋势稳定（{trend:+.1%}）" if trend is not None else "数据不足，按稳定处理"
            stage = "成熟期"

        strat = STRATEGY[stage]
        products.append({
            "sku": sku, "asin": s["asin"], "name": s["name"], "stage": stage, "reason": reason,
            "periods": n, "latest_period": latest["period"].isoformat(),
            "latest_units": round(units[-1], 1), "prev_units": round(prev_u, 1) if prev_u is not None else None,
            "mom": round(mom, 4) if mom is not None else None,
            "recent3_avg_units": round(recent_avg, 1), "prev3_avg_units": round(prev3_avg, 1) if prev3_avg else None,
            "trend": round(trend, 4) if trend is not None else None,
            "consecutive_decline": consec, "months_since_launch": months_since,
            "cum_units": round(cum_units, 1), "latest_sales": round(latest_sales, 2),
            "margin": round(margin, 4) if margin is not None else None,
            "inventory_days": round(inv_days, 1) if inv_days is not None else None,
            "strategy": strat,
        })
    products.sort(key=lambda x: (["导入期", "成长期", "成熟期", "衰退期", "清仓/淘汰"].index(x["stage"]), -(x["recent3_avg_units"] or 0)))
    from collections import Counter
    stage_counts = dict(Counter(p["stage"] for p in products))
    summary = {
        "sku_count": len(products), "stage_counts": stage_counts,
        "growth_skus": [p["sku"] for p in products if p["stage"] == "成长期"],
        "decline_skus": [p["sku"] for p in products if p["stage"] == "衰退期"],
        "clearance_skus": [p["sku"] for p in products if p["stage"] == "清仓/淘汰"],
        "new_skus": [p["sku"] for p in products if p["stage"] == "导入期"],
        "warnings": warnings,
    }
    payload = {"summary": summary, "products": products}

    detail_rows = [[p["sku"], p["name"], p["stage"], p["latest_period"], p["periods"], p["latest_units"], p["prev_units"],
                    p["mom"], p["recent3_avg_units"], p["trend"], p["consecutive_decline"], p["months_since_launch"],
                    p["cum_units"], p["latest_sales"], p["margin"], p["inventory_days"], p["reason"]] for p in products]
    strat_rows = [[p["sku"], p["stage"], p["strategy"]["pricing"], p["strategy"]["ads"], p["strategy"]["inventory"],
                   p["strategy"]["listing"], p["strategy"]["goal"]] for p in products]
    action_rows = []
    for p in products:
        if p["stage"] in ("清仓/淘汰", "衰退期"):
            action_rows.append(["P0", p["sku"], p["stage"], f"{p['strategy']['pricing']}；{p['strategy']['inventory']}（目标：{p['strategy']['goal']}）"])
        elif p["stage"] == "成长期":
            action_rows.append(["P1", p["sku"], p["stage"], f"{p['strategy']['ads']}；{p['strategy']['inventory']}"])
        elif p["stage"] == "导入期":
            action_rows.append(["P1", p["sku"], p["stage"], f"{p['strategy']['ads']}；{p['strategy']['listing']}"])
        else:
            action_rows.append(["P2", p["sku"], p["stage"], f"{p['strategy']['ads']}；{p['strategy']['inventory']}"])

    sheets = [
        {"name": "01-生命周期总览", "headers": ["阶段", "SKU 数", "SKU"], "rows": [
            [st, stage_counts.get(st, 0), "、".join(p["sku"] for p in products if p["stage"] == st)]
            for st in ["导入期", "成长期", "成熟期", "衰退期", "清仓/淘汰"]], "widths": [12, 8, 60]},
        {"name": "02-阶段判定明细", "headers": ["SKU", "产品", "阶段", "最新期间", "期数", "最新销量", "上期销量", "环比",
                                          "近3期均值", "趋势", "连降期数", "上架月数", "累计销量", "最新销售额", "毛利率", "库存可售天数", "依据"],
         "rows": detail_rows, "formats": {6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_PCT, 9: C.FMT_1, 10: C.FMT_PCT, 13: C.FMT_1,
                                          14: C.FMT_MONEY, 15: C.FMT_PCT, 16: C.FMT_1},
         "widths": [12, 22, 10, 10, 6, 9, 9, 8, 10, 9, 8, 8, 9, 11, 8, 11, 34]},
        {"name": "03-分阶段经营策略", "headers": ["SKU", "阶段", "定价", "广告", "库存", "Listing", "目标"],
         "rows": strat_rows, "widths": [12, 10, 28, 30, 22, 22, 26]},
        {"name": "04-重点SKU动作", "headers": ["优先级", "SKU", "阶段", "动作"], "rows": action_rows, "widths": [7, 12, 10, 70]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["阈值", f"成长 ≥ +{args.growth_threshold:.0%}；衰退 ≤ {args.decline_threshold:.0%} 或连降 ≥2 期；导入 ≤{args.new_months} 个月"],
            ["自动化程度", "上传分析：只输出阶段判断与策略建议"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 74]},
    ]

    md = ["# 产品生命周期管理", "",
          "**一句话结论**：共 {} 个 SKU；导入 {}、成长 {}、成熟 {}、衰退 {}、清仓/淘汰 {}。".format(
              len(products), stage_counts.get("导入期", 0), stage_counts.get("成长期", 0), stage_counts.get("成熟期", 0),
              stage_counts.get("衰退期", 0), stage_counts.get("清仓/淘汰", 0)), "",
          "## 阶段判定", ""]
    md += C.md_table(["SKU", "产品", "阶段", "近3期均值", "趋势", "依据"],
                     [[p["sku"], p["name"], p["stage"], C.fmt_num(p["recent3_avg_units"], 1), C.fmt_pct(p["trend"]), p["reason"]] for p in products],
                     ["l", "l", "l", "r", "r", "l"])
    md += ["", "## 重点动作", ""]
    md += C.md_table(["优先级", "SKU", "阶段", "动作"], [[a[0], a[1], a[2], a[3]] for a in action_rows], ["l", "l", "l", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 清仓/淘汰 SKU 接 `amazon-excess-inventory` 算清货方案；成长期 SKU 接 `amazon-replenishment` 加大备货。"]

    C.write_outputs(args.outdir, "lifecycle", sheets, payload, md, title="产品生命周期管理")
    print("Lifecycle:", stage_counts)
    print("Wrote:", os.path.join(args.outdir, "lifecycle.xlsx"), "| lifecycle.md | lifecycle.json")


if __name__ == "__main__":
    main()
