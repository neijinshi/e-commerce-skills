#!/usr/bin/env python3
"""Pricing strategy analysis (定价策略分析).

Usage:
    python3 pricing_strategy.py --input pricing.csv --outdir out
    python3 pricing_strategy.py --input pricing.csv --inspect

Outputs: pricing_strategy.xlsx, pricing_strategy.json, pricing_strategy.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "price": ["price", "current_price", "售价", "当前售价", "价格"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "freight": ["freight", "头程", "头程费用"],
    "packaging": ["packaging", "包装", "包装费"],
    "fba_fee": ["fba_fee", "fba费用", "fba配送费", "配送费"],
    "referral_rate": ["referral_rate", "佣金率", "佣金比例"],
    "target_margin": ["target_margin", "目标利润率", "目标毛利", "目标毛利率"],
    "competitor_min_price": ["competitor_min_price", "竞品最低价", "最低竞品价", "竞品最低"],
    "competitor_avg_price": ["competitor_avg_price", "竞品均价", "竞品平均价", "市场均价"],
    "competitor_max_price": ["competitor_max_price", "竞品最高价", "最高竞品价", "竞品最高"],
    "monthly_sales": ["monthly_sales", "月销量", "月销售量"],
}

REFERRAL_MIN = 0.30


def unit_profit(p, cost, rate):
    referral = max(p * rate, REFERRAL_MIN)
    return p - referral - cost, referral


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
    if not col["price"] or not col["cogs"]:
        raise SystemExit("Need price and cogs columns. Run --inspect.")

    warnings = []
    if not col["competitor_avg_price"]:
        warnings.append("缺少 competitor_avg_price：无法做竞品价位对比，建议价仅按目标利润价。")

    products = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip()
        price = C.to_num(C.col(r, col["price"], None), None)
        cogs = C.to_num(C.col(r, col["cogs"], None), None)
        if not sku or price is None or price <= 0 or cogs is None:
            continue
        name = str(C.col(r, col["product_name"], "")).strip()
        freight = C.to_num(C.col(r, col["freight"], 0), 0) if col["freight"] else 0
        packaging = C.to_num(C.col(r, col["packaging"], 0), 0) if col["packaging"] else 0
        fba = C.to_num(C.col(r, col["fba_fee"], 0), 0) if col["fba_fee"] else 0
        rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        tm = C.to_rate(C.col(r, col["target_margin"], 0.15), 0.15) if col["target_margin"] else 0.15
        cmin = C.to_num(C.col(r, col["competitor_min_price"], None), None) if col["competitor_min_price"] else None
        cavg = C.to_num(C.col(r, col["competitor_avg_price"], None), None) if col["competitor_avg_price"] else None
        cmax = C.to_num(C.col(r, col["competitor_max_price"], None), None) if col["competitor_max_price"] else None
        msales = C.to_num(C.col(r, col["monthly_sales"], None), None) if col["monthly_sales"] else None
        cost = cogs + freight + packaging + fba
        denom_floor = 1.0 - rate
        floor_price = cost / denom_floor if denom_floor > 0 else None
        denom_target = 1.0 - rate - tm
        if denom_target > 0:
            target_price = cost / denom_target
        else:
            target_price = None
            warnings.append(f"{sku}: 佣金率+目标利润率 ≥ 100%，无法计算目标利润价。")
        suggested = target_price
        note = ""
        if suggested is None:
            suggested = floor_price
            note = "按保本价（目标利润率不可达）"
        if cavg is not None and cavg > 0 and suggested is not None and suggested > cavg * 1.1:
            suggested = max(floor_price or 0.01, cavg)
            note = "目标利润价高于竞品均价 10% 以上，按竞品均价定价（需降本或差异化）"
        if cmax is not None and cmax > 0:
            ceiling = cmax
        else:
            ceiling = suggested * 1.2 if suggested else None
        cur_profit, _ = unit_profit(price, cost, rate)
        cur_margin = cur_profit / price if price > 0 else None
        if cur_profit <= 0 or (floor_price is not None and price < floor_price):
            action = "亏损：必须提价或降本"
        elif suggested and price < suggested * 0.95:
            action = "提价"
        elif suggested and price > suggested * 1.05:
            action = "降价/验证溢价"
        else:
            action = "维持"
        if cmin is not None and price <= cmin:
            position = "低价带（≤竞品最低价）"
        elif cavg is not None and price <= cavg:
            position = "中低价带"
        elif cmax is not None and price <= cmax:
            position = "中高价带"
        elif cmax is not None:
            position = "高于竞品最高价"
        else:
            position = "未知"

        # ladder
        cand = []
        for p in (floor_price, suggested, price, (suggested or price) * 1.05, (suggested or price) * 1.10):
            if p is None:
                continue
            cand.append(round(p, 2))
        ladder_prices = []
        for p in sorted(cand):
            if not ladder_prices or abs(p - ladder_prices[-1]) > 0.005:
                ladder_prices.append(p)
        ladder = []
        for p in ladder_prices:
            profit, _ = unit_profit(p, cost, rate)
            margin = profit / p if p > 0 else None
            monthly = profit * msales if msales is not None else None
            ladder.append({"price": p, "unit_profit": round(profit, 4), "margin": round(margin, 4) if margin is not None else None,
                           "monthly_profit": round(monthly, 2) if monthly is not None else None,
                           "label": "保本价" if floor_price and abs(p - round(floor_price, 2)) < 0.01 else
                                    ("建议价" if suggested and abs(p - round(suggested, 2)) < 0.01 else
                                     ("当前价" if abs(p - round(price, 2)) < 0.01 else ""))})

        products.append({
            "sku": sku, "product_name": name, "cost": round(cost, 4), "referral_rate": rate,
            "target_margin": tm, "price": price, "current_unit_profit": round(cur_profit, 4),
            "current_margin": round(cur_margin, 4) if cur_margin is not None else None,
            "floor_price": round(floor_price, 2) if floor_price is not None else None,
            "target_price": round(target_price, 2) if target_price is not None else None,
            "suggested_price": round(suggested, 2) if suggested is not None else None,
            "ceiling_price": round(ceiling, 2) if ceiling is not None else None,
            "competitor_min_price": cmin, "competitor_avg_price": cavg, "competitor_max_price": cmax,
            "position": position, "action": action, "note": note, "monthly_sales": msales,
            "ladder": ladder,
        })
    if not products:
        raise SystemExit("No valid rows (need sku, price, cogs).")

    from collections import Counter
    action_counts = dict(Counter(p["action"] for p in products))
    summary = {
        "sku_count": len(products),
        "loss_count": sum(1 for p in products if p["action"].startswith("亏损")),
        "increase_count": action_counts.get("提价", 0),
        "decrease_count": action_counts.get("降价/验证溢价", 0),
        "hold_count": action_counts.get("维持", 0),
        "action_counts": action_counts,
        "avg_current_margin": round(sum(p["current_margin"] for p in products if p["current_margin"] is not None) / len(products), 4) if products else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "products": products}

    main_rows = [[p["sku"], p["product_name"], p["price"], p["floor_price"], p["suggested_price"], p["ceiling_price"],
                  p["competitor_avg_price"], p["position"], p["current_unit_profit"], p["current_margin"], p["action"], p["note"]]
                 for p in products]
    ladder_rows = []
    for p in products:
        for x in p["ladder"]:
            ladder_rows.append([p["sku"], x["label"], x["price"], x["unit_profit"], x["margin"], x["monthly_profit"]])
    band_rows = [[p["sku"], p["competitor_min_price"], p["competitor_avg_price"], p["competitor_max_price"],
                  p["price"], p["suggested_price"], p["position"]] for p in products]

    sheets = [
        {"name": "01-定价建议表", "headers": ["SKU", "产品", "当前价", "保本价", "建议价", "上限价", "竞品均价", "价位位置",
                                         "当前单件利润", "当前利润率", "动作", "说明"],
         "rows": main_rows, "formats": {3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_2, 6: C.FMT_2, 7: C.FMT_2, 9: C.FMT_2, 10: C.FMT_PCT},
         "widths": [12, 22, 9, 9, 9, 9, 9, 20, 11, 10, 18, 36]},
        {"name": "02-价格梯度模拟", "headers": ["SKU", "档位", "售价", "单件利润", "利润率", "月利润（按月销量）"],
         "rows": ladder_rows, "formats": {3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_PCT, 6: C.FMT_MONEY},
         "widths": [12, 10, 10, 10, 10, 16]},
        {"name": "03-竞品价位对比", "headers": ["SKU", "竞品最低价", "竞品均价", "竞品最高价", "当前价", "建议价", "价位位置"],
         "rows": band_rows, "formats": {2: C.FMT_2, 3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_2, 6: C.FMT_2},
         "widths": [12, 10, 10, 10, 9, 9, 22]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["保本价公式", "变动成本 ÷ (1 − 佣金率)"],
            ["建议价公式", "变动成本 ÷ (1 − 佣金率 − 目标利润率)；高于竞品均价×1.1 时取竞品均价"],
            ["自动化程度", "上传分析：只输出定价建议，不改后台价格"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 74]},
    ]

    md = ["# 定价策略分析", "",
          f"**一句话结论**：{len(products)} 个 SKU：亏损 {summary['loss_count']} 个、建议提价 {summary['increase_count']} 个、"
          f"建议降价/验证溢价 {summary['decrease_count']} 个、维持 {summary['hold_count']} 个。", "",
          "## 定价建议", ""]
    md += C.md_table(["SKU", "当前价", "保本价", "建议价", "上限价", "竞品均价", "价位位置", "动作"],
                     [[p["sku"], C.fmt_money(p["price"]), C.fmt_money(p["floor_price"]), C.fmt_money(p["suggested_price"]),
                       C.fmt_money(p["ceiling_price"]), C.fmt_money(p["competitor_avg_price"]), p["position"], p["action"]]
                      for p in products], ["l", "r", "r", "r", "r", "r", "l", "l"])
    md += ["", "## 价格梯度模拟（首个 SKU）", ""]
    if products:
        md += C.md_table(["档位", "售价", "单件利润", "利润率", "月利润"],
                         [[x["label"] or "—", C.fmt_money(x["price"]), C.fmt_money(x["unit_profit"]),
                           C.fmt_pct(x["margin"]), C.fmt_money(x["monthly_profit"])] for x in products[0]["ladder"]],
                         ["l", "r", "r", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 调价前确认竞品可比性；调价后接 `amazon-profit-calculator` 复核利润，促销价接 `amazon-promotion-calc`。"]

    C.write_outputs(args.outdir, "pricing_strategy", sheets, payload, md, title="定价策略分析")
    print(f"Pricing: {len(products)} skus; actions={action_counts}")
    print("Wrote:", os.path.join(args.outdir, "pricing_strategy.xlsx"), "| pricing_strategy.md | pricing_strategy.json")


if __name__ == "__main__":
    main()
