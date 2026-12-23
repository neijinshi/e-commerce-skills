#!/usr/bin/env python3
"""Excess / slow-moving inventory clearance planner (滞销库存处理).

Usage:
    python3 excess_inventory.py --input excess.csv --outdir out
    python3 excess_inventory.py --input excess.csv --inspect

Outputs: excess_inventory.xlsx, excess_inventory.json, excess_inventory.md
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "fba_available": ["fba_available", "可售库存", "库存", "可售数量", "fba可售", "fba库存"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "price": ["price", "售价", "价格"],
    "units_30": ["units_30", "近30天销量", "30天销量", "月销量"],
    "days_since_last_sale": ["days_since_last_sale", "距上次出单天数", "未出单天数", "最后出单天数"],
    "aged_181_270": ["aged_181_270", "181-270天", "库龄181-270"],
    "aged_271_365": ["aged_271_365", "271-365天", "库龄271-365"],
    "aged_365_plus": ["aged_365_plus", "365天以上", "库龄365以上", ">365"],
    "storage_fee_monthly": ["storage_fee_monthly", "月仓储费", "单件月仓储费", "仓储费"],
    "removal_fee_per_unit": ["removal_fee_per_unit", "移除费", "移除费用", "弃置费"],
}

REFERRAL_MIN = 0.30


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--slow-days", type=float, default=120.0)
    ap.add_argument("--clearance-discount", type=float, default=0.25)
    ap.add_argument("--clearance-lift", type=float, default=2.5)
    ap.add_argument("--liquidation-rate", type=float, default=0.20)
    ap.add_argument("--capital-cost-rate", type=float, default=0.01)
    ap.add_argument("--referral-rate", type=float, default=0.15)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["fba_available"] or not col["cogs"] or not col["price"]:
        raise SystemExit("Need fba_available, cogs and price columns. Run --inspect.")

    warnings = []
    if not col["units_30"]:
        warnings.append("缺少 units_30（近 30 天销量）：按无销量处理，无法计算继续卖/降价方案的周期。")

    skus = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip()
        if not sku:
            continue
        units = C.to_num(C.col(r, col["fba_available"], 0), 0)
        cogs = C.to_num(C.col(r, col["cogs"], 0), 0)
        price = C.to_num(C.col(r, col["price"], 0), 0)
        u30 = C.to_num(C.col(r, col["units_30"], None), None) if col["units_30"] else None
        monthly_units = u30 if u30 is not None else 0.0
        daily = monthly_units / 30.0
        days_since = C.to_num(C.col(r, col["days_since_last_sale"], None), None) if col["days_since_last_sale"] else None
        a1 = C.to_num(C.col(r, col["aged_181_270"], 0), 0) if col["aged_181_270"] else 0
        a2 = C.to_num(C.col(r, col["aged_271_365"], 0), 0) if col["aged_271_365"] else 0
        a3 = C.to_num(C.col(r, col["aged_365_plus"], 0), 0) if col["aged_365_plus"] else 0
        storage = C.to_num(C.col(r, col["storage_fee_monthly"], 0.5), 0.5) if col["storage_fee_monthly"] else 0.5
        removal_fee = C.to_num(C.col(r, col["removal_fee_per_unit"], 1.0), 1.0) if col["removal_fee_per_unit"] else 1.0
        fos = (units / daily) if daily > 0 else None
        aged_units = a1 + a2 + a3
        capital = units * cogs
        holding = units * storage + capital * args.capital_cost_rate
        ltsf = a2 * 0.5 + a3 * 1.0
        reasons = []
        if fos is None or fos > args.slow_days:
            reasons.append(f"可售天数 {fos:.0f} 天" if fos is not None else "近 30 天无销量")
        if monthly_units == 0:
            reasons.append("30 天销量 0")
        if days_since is not None and days_since > 60:
            reasons.append(f"距上次出单 {days_since:.0f} 天")
        if a3 > 0:
            reasons.append(f"365+ 库龄 {a3:.0f} 件")
        is_slow = bool(reasons)

        # options
        options = []
        # A keep selling
        if monthly_units > 0:
            months_a = units / monthly_units
            rev_a = units * price * (1 - args.referral_rate)
            net_a = rev_a - months_a * holding
            options.append({"option": "继续原价卖", "months": round(months_a, 1), "gross": round(rev_a, 2),
                            "cost": round(months_a * holding, 2), "net": round(net_a, 2)})
        else:
            options.append({"option": "继续原价卖", "months": None, "gross": 0.0, "cost": 0.0, "net": None,
                            "note": "无销量，无法自然清完"})
        # B discount clearance
        promo_price = price * (1 - args.clearance_discount)
        lifted_monthly = monthly_units * args.clearance_lift
        if lifted_monthly > 0:
            months_b = units / lifted_monthly
            rev_b = units * promo_price * (1 - args.referral_rate)
            net_b = rev_b - months_b * holding
            options.append({"option": f"降价促销（-{args.clearance_discount:.0%}，销量×{args.clearance_lift:g}）",
                            "months": round(months_b, 1), "gross": round(rev_b, 2),
                            "cost": round(months_b * holding, 2), "net": round(net_b, 2)})
        else:
            options.append({"option": f"降价促销（-{args.clearance_discount:.0%}，销量×{args.clearance_lift:g}）",
                            "months": None, "gross": 0.0, "cost": 0.0, "net": None, "note": "无基础销量，增量假设不可用"})
        # C liquidation
        rev_c = units * price * args.liquidation_rate
        options.append({"option": f"批量清货（回收 {args.liquidation_rate:.0%}）", "months": 0.0,
                        "gross": round(rev_c, 2), "cost": 0.0, "net": round(rev_c, 2)})
        # D removal
        cost_d = units * removal_fee
        options.append({"option": "移除/弃置", "months": 0.0, "gross": 0.0, "cost": round(cost_d, 2), "net": round(-cost_d, 2)})

        valid = [o for o in options if o["net"] is not None]
        best = max(valid, key=lambda o: o["net"]) if valid else None
        if not is_slow:
            recommended = "暂不处理（库存健康）"
            best = None
        else:
            recommended = best["option"] if best else "暂不处理"
        # priority
        if not is_slow:
            priority = "—"
        elif a3 > 0 or a2 > 0:
            priority = "P0"
        elif (fos is None) or fos > 2 * args.slow_days or capital >= 2000:
            priority = "P1"
        else:
            priority = "P2"
        deadline = {"P0": "立刻（7 天内启动）", "P1": "30–60 天内", "P2": "90 天内", "—": "—"}[priority]

        skus.append({
            "sku": sku, "asin": str(C.col(r, col["asin"], "")).strip(),
            "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "units": units, "cogs": cogs, "price": price, "monthly_units": monthly_units,
            "days_of_supply": round(fos, 1) if fos is not None else None,
            "days_since_last_sale": days_since, "aged_units": aged_units, "aged_365_plus": a3,
            "aged_271_365": a2, "aged_181_270": a1,
            "capital_tied": round(capital, 2), "monthly_holding": round(holding, 2),
            "ltsf_est": round(ltsf, 2), "is_slow": is_slow, "reasons": reasons,
            "options": options,
            "best_option": best["option"] if best else None,
            "best_net": best["net"] if best else None,
            "best_months": best["months"] if best else None,
            "recommended": recommended, "priority": priority, "deadline": deadline,
        })
    if not skus:
        raise SystemExit("No valid SKU rows.")
    order = {"P0": 0, "P1": 1, "P2": 2, "—": 3}
    skus.sort(key=lambda x: (order[x["priority"]], -(x["capital_tied"] or 0)))
    slow = [s for s in skus if s["is_slow"]]
    from collections import Counter
    rec_counts = dict(Counter(s["recommended"] for s in slow))
    summary = {
        "sku_count": len(skus),
        "slow_count": len(slow),
        "slow_capital_tied": round(sum(s["capital_tied"] for s in slow), 2),
        "slow_units": round(sum(s["units"] for s in slow), 1),
        "total_aged_units": round(sum(s["aged_units"] for s in skus), 1),
        "total_ltsf_est": round(sum(s["ltsf_est"] for s in skus), 2),
        "total_monthly_holding_slow": round(sum(s["monthly_holding"] for s in slow), 2),
        "total_best_recovery": round(sum((s["best_net"] or 0) for s in slow), 2),
        "p0_count": sum(1 for s in skus if s["priority"] == "P0"),
        "recommendation_counts": rec_counts,
        "top_priority_sku": skus[0]["sku"] if skus else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "skus": skus}

    slow_rows = [[s["sku"], s["product_name"], s["units"], s["monthly_units"], s["days_of_supply"], s["days_since_last_sale"],
                  s["aged_units"], s["aged_365_plus"], s["capital_tied"], s["monthly_holding"], s["ltsf_est"],
                  "是" if s["is_slow"] else "否", "；".join(s["reasons"]) or "—"] for s in skus]
    opt_rows = []
    for s in slow:
        for o in s["options"]:
            opt_rows.append([s["sku"], o["option"], o["months"], o["gross"], o["cost"], o["net"],
                             "★ 推荐" if o["option"] == s["best_option"] else ""])
    rec_rows = [[s["priority"], s["sku"], s["product_name"], s["units"], s["capital_tied"], s["recommended"],
                 s["best_net"], s["best_months"], s["deadline"]] for s in slow]

    sheets = [
        {"name": "01-滞销判定", "headers": ["SKU", "产品", "库存", "近30天销量", "可售天数", "距上次出单天数", "库龄件数",
                                       "365+库龄", "资金占用", "月持有成本", "预估长期仓储费", "是否滞销", "判定依据"],
         "rows": slow_rows, "formats": {3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_1,
                                        9: C.FMT_MONEY, 10: C.FMT_MONEY, 11: C.FMT_MONEY},
         "widths": [12, 22, 8, 9, 8, 10, 8, 8, 10, 10, 11, 8, 30]},
        {"name": "02-处理方案对比", "headers": ["SKU", "方案", "清完月数", "毛收入", "持有成本", "净回收", "推荐"],
         "rows": opt_rows, "formats": {3: C.FMT_1, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_MONEY},
         "widths": [12, 34, 8, 11, 10, 11, 8]},
        {"name": "03-推荐动作与时间表", "headers": ["优先级", "SKU", "产品", "库存", "资金占用", "推荐方案", "预计净回收", "清完月数", "建议时限"],
         "rows": rec_rows, "formats": {4: C.FMT_1, 5: C.FMT_MONEY, 7: C.FMT_MONEY, 8: C.FMT_1},
         "widths": [7, 12, 22, 8, 10, 36, 11, 8, 14]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["参数", f"滞销阈值 {args.slow_days:g} 天；降价 {args.clearance_discount:.0%} 假设销量×{args.clearance_lift:g}；清货回收 {args.liquidation_rate:.0%}；资金成本 {args.capital_cost_rate:.1%}/月"],
            ["口径", "cogs 为沉没成本，方案比较看净回收（收入−后续持有成本−处理费）"],
            ["自动化程度", "上传分析：只输出方案，不创建移除单/促销"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 80]},
    ]

    md = ["# 滞销库存处理", "",
          f"**一句话结论**：{len(skus)} 个 SKU 中滞销 **{len(slow)}** 个，占用资金 {C.fmt_money(summary['slow_capital_tied'])}、"
          f"月持有成本 {C.fmt_money(summary['total_monthly_holding_slow'])}；按推荐方案预计净回收 {C.fmt_money(summary['total_best_recovery'])}；"
          f"P0 优先 {summary['p0_count']} 个。", "",
          "## 推荐动作（按优先级）", ""]
    if slow:
        md += C.md_table(["优先级", "SKU", "库存", "资金占用", "推荐方案", "预计净回收", "清完月数", "时限"],
                         [[s["priority"], s["sku"], C.fmt_num(s["units"], 0), C.fmt_money(s["capital_tied"]), s["recommended"],
                           C.fmt_money(s["best_net"]), C.fmt_num(s["best_months"], 1), s["deadline"]] for s in slow],
                         ["l", "l", "r", "r", "l", "r", "r", "l"])
    else:
        md.append("- 无滞销库存")
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 降价/清货前请老板拍板底价；365+ 库龄优先处理，避免长期仓储费继续累积。"]

    C.write_outputs(args.outdir, "excess_inventory", sheets, payload, md, title="滞销库存处理")
    print(f"Excess inventory: skus={len(skus)} slow={len(slow)} capital={summary['slow_capital_tied']:.2f} best_recovery={summary['total_best_recovery']:.2f} p0={summary['p0_count']}")
    print("Wrote:", os.path.join(args.outdir, "excess_inventory.xlsx"), "| excess_inventory.md | excess_inventory.json")


if __name__ == "__main__":
    main()
