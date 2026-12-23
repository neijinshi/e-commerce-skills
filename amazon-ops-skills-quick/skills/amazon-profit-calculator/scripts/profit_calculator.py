#!/usr/bin/env python3
"""Amazon product profit calculator.

Usage:
    python3 profit_calculator.py --input profit_input.csv --outdir out
    python3 profit_calculator.py --input profit_input.xlsx --outdir out --default-target-acos 0.20
    python3 profit_calculator.py --input profit_input.csv --inspect

Outputs:
    profit_model.xlsx, profit_model.json, profit_report.md
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "msku", "seller_sku", "商品sku", "sku编码", "产品sku", "货号", "编码"],
    "product_name": ["产品名称", "品名", "商品名称", "product_name", "name", "标题", "产品"],
    "price": ["售价", "销售价", "价格", "selling_price", "price", "listing_price", "单价", "卖价"],
    "cogs": ["采购成本", "采购价", "采购单价", "产品成本", "cogs", "cost", "产品采购成本", "采购"],
    "freight": ["头程", "头程运费", "头程费用", "first_leg_freight", "freight", "头程成本"],
    "packaging": ["包装成本", "包装费", "包装", "packaging"],
    "referral_rate": ["佣金比例", "平台佣金比例", "referral_rate", "佣金率", "referral_fee_rate", "佣金"],
    "referral_min": ["最低佣金", "referral_min", "referral_fee_min", "佣金最低"],
    "fba_fee": ["fba费用", "fba配送费", "fba费", "fba_fee", "配送费", "fba"],
    "storage": ["仓储费", "月度仓储费", "storage_fee", "storage", "仓储"],
    "return_rate": ["退货率", "return_rate", "退款率"],
    "return_processing": ["退货处理费", "退货处理成本", "return_processing", "return_fee"],
    "target_acos": ["目标acos", "target_acos", "目标广告acos", "目标acos比例"],
    "target_margin": ["目标利润率", "target_margin", "目标净利率", "目标利润率比例"],
    "cvr": ["转化率", "cvr", "expected_cvr", "广告转化率"],
    "inventory_units": ["库存数量", "库存", "inventory_units", "fba库存", "可售库存"],
    "monthly_sales": ["月销量", "monthly_sales", "月销售数量", "预计月销量"],
    "goal": ["目标", "goal", "经营目标", "广告目标"],
    "currency": ["货币", "currency", "币种"],
    "exchange_rate": ["汇率", "exchange_rate"],
}


def price_for_margin(fixed_cost, rate, min_fee, margin):
    """Price at which pre-ad profit / price == margin, with referral = max(p*rate, min_fee)."""
    denom = 1 - rate - margin
    if denom > 0:
        p = fixed_cost / denom
        if p * rate >= min_fee:
            return p
    if 1 - margin > 0:
        return (fixed_cost + min_fee) / (1 - margin)
    return None


def calculate(rows, headers, args):
    col = C.resolve_columns(headers, ALIASES)
    results = []
    warnings = []
    for idx, r in enumerate(rows, start=2):
        sku = str(C.col(r, col["sku"], f"row{idx}")).strip()
        name = str(C.col(r, col["product_name"], "")).strip()
        price = C.to_num(C.col(r, col["price"], 0))
        cogs = C.to_num(C.col(r, col["cogs"], 0))
        freight = C.to_num(C.col(r, col["freight"], 0))
        packaging = C.to_num(C.col(r, col["packaging"], 0))
        rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        min_fee = C.to_num(C.col(r, col["referral_min"], 0.30)) if col["referral_min"] else 0.30
        fba_fee = C.to_num(C.col(r, col["fba_fee"], 0))
        storage = C.to_num(C.col(r, col["storage"], 0))
        return_rate = C.to_rate(C.col(r, col["return_rate"], 0.05), 0.05) if col["return_rate"] else 0.05
        return_processing = C.to_num(C.col(r, col["return_processing"], 0))
        target_margin = C.to_rate(C.col(r, col["target_margin"], 0.10), 0.10) if col["target_margin"] else 0.10
        cvr = C.to_rate(C.col(r, col["cvr"], 0.10), 0.10) if col["cvr"] else 0.10
        inv_units = C.to_num(C.col(r, col["inventory_units"], 0)) if col["inventory_units"] else 0
        monthly_sales = C.to_num(C.col(r, col["monthly_sales"], 0)) if col["monthly_sales"] else 0
        goal = str(C.col(r, col["goal"], args.goal)).strip().lower() if col["goal"] else args.goal
        if goal not in ("launch", "scale", "profit"):
            goal = "scale"

        explicit_target = C.to_rate(C.col(r, col["target_acos"], 0), 0) if col["target_acos"] else 0
        if explicit_target <= 0 and args.default_target_acos:
            explicit_target = args.default_target_acos

        if price <= 0:
            warnings.append(f"{sku}: 售价为空或 <=0，已跳过")
            continue
        if cogs <= 0:
            warnings.append(f"{sku}: 采购成本为 0，请确认是否漏填")
        if fba_fee <= 0 and col["fba_fee"] is None:
            warnings.append(f"{sku}: 未找到 FBA 费用列，按 0 计算")

        referral_fee = max(price * rate, min_fee)
        return_loss = return_rate * (cogs + freight + fba_fee + return_processing)
        fixed_cost = cogs + freight + packaging + fba_fee + storage + return_loss
        pre_ad_profit = price - referral_fee - fixed_cost
        pre_ad_margin = pre_ad_profit / price

        if explicit_target > 0:
            target_acos = explicit_target
            target_source = "输入的目标 ACOS"
        elif pre_ad_margin <= 0:
            target_acos = 0.0
            target_source = "广告前已亏损，无可承受 ACOS"
        else:
            factor = {"launch": 1.0, "scale": 0.7, "profit": 0.5}[goal]
            target_acos = pre_ad_margin * factor
            target_source = f"按 {goal} 目标（盈亏平衡×{factor:.0%}）"

        ad_cost_per_unit = price * target_acos
        target_profit = pre_ad_profit - ad_cost_per_unit
        target_margin_actual = target_profit / price
        max_cpc = target_acos * price * cvr
        break_even_price = price_for_margin(fixed_cost, rate, min_fee, 0.0)
        min_promo_price = price_for_margin(fixed_cost, rate, min_fee, target_margin)
        inventory_cash = inv_units * (cogs + freight)
        monthly_profit = target_profit * monthly_sales if monthly_sales > 0 else None
        annual_roi = (monthly_profit * 12 / inventory_cash) if (monthly_profit is not None and inventory_cash > 0) else None

        if pre_ad_profit <= 0:
            verdict = "亏损（广告前）"
        elif target_profit < 0:
            verdict = "目标 ACOS 下亏损"
        elif target_margin_actual < 0.05:
            verdict = "利润偏薄"
        elif target_margin_actual < 0.15:
            verdict = "健康偏薄"
        else:
            verdict = "健康"

        results.append({
            "sku": sku, "product_name": name, "price": price, "cogs": cogs, "freight": freight,
            "packaging": packaging, "referral_rate": rate, "referral_min": min_fee,
            "referral_fee": referral_fee, "fba_fee": fba_fee, "storage": storage,
            "return_rate": return_rate, "return_loss": return_loss,
            "fixed_cost": fixed_cost, "pre_ad_profit": pre_ad_profit, "pre_ad_margin": pre_ad_margin,
            "break_even_acos": pre_ad_margin, "goal": goal,
            "target_acos": target_acos, "target_source": target_source,
            "ad_cost_per_unit": ad_cost_per_unit, "target_profit": target_profit,
            "target_margin": target_margin_actual, "max_cpc": max_cpc, "cvr": cvr,
            "target_margin_input": target_margin,
            "break_even_price": break_even_price, "min_promo_price": min_promo_price,
            "inventory_units": inv_units, "inventory_cash": inventory_cash,
            "monthly_sales": monthly_sales, "monthly_profit": monthly_profit,
            "annual_roi_on_inventory": annual_roi, "verdict": verdict,
        })

    # sensitivity
    acos_grid = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
    sensitivity = []
    for res in results:
        for ac in acos_grid:
            profit = res["pre_ad_profit"] - res["price"] * ac
            sensitivity.append({
                "sku": res["sku"], "acos": ac, "ad_cost_per_unit": res["price"] * ac,
                "profit": profit, "margin": profit / res["price"] if res["price"] else None,
                "verdict": "盈利" if profit > 0 else ("持平" if abs(profit) < 1e-9 else "亏损"),
            })

    summary = {
        "sku_count": len(results),
        "avg_pre_ad_margin": sum(r["pre_ad_margin"] for r in results) / len(results) if results else None,
        "loss_making_pre_ad": [r["sku"] for r in results if r["pre_ad_profit"] <= 0],
        "loss_making_at_target": [r["sku"] for r in results if r["target_profit"] < 0],
        "total_inventory_cash": sum(r["inventory_cash"] for r in results),
        "total_monthly_profit": sum(r["monthly_profit"] for r in results if r["monthly_profit"] is not None) if any(r["monthly_profit"] is not None for r in results) else None,
    }
    return results, sensitivity, summary, warnings, col


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--goal", default="scale", choices=["launch", "scale", "profit"])
    ap.add_argument("--default-target-acos", type=float, default=0.0)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in C.resolve_columns(headers, ALIASES).items():
            print(f"  {k:18s} -> {v}")
        return
    os.makedirs(args.outdir, exist_ok=True)
    results, sensitivity, summary, warnings, col = calculate(rows, headers, args)
    if not results:
        raise SystemExit("No valid rows. Check --inspect output and required columns (price, cogs).")

    # JSON
    C.write_json(os.path.join(args.outdir, "profit_model.json"), {
        "summary": summary, "warnings": warnings, "products": results, "sensitivity": sensitivity,
        "assumptions": {"default_goal": args.goal, "default_target_acos": args.default_target_acos},
    })

    # Excel
    headers_out = ["SKU", "产品", "售价", "采购成本", "头程", "包装", "FBA费", "仓储", "佣金", "退货损耗",
                   "广告前利润", "广告前利润率", "盈亏平衡ACOS", "目标", "目标ACOS", "目标ACOS来源",
                   "单件广告费", "目标单件利润", "目标利润率", "最高CPC", "CVR", "保本售价", "最低促销价",
                   "库存数量", "库存资金占用", "月销量", "月利润", "年化库存ROI", "判断"]
    fmts = {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_MONEY, 7: C.FMT_MONEY, 8: C.FMT_MONEY,
            9: C.FMT_MONEY, 10: C.FMT_MONEY, 11: C.FMT_MONEY, 12: C.FMT_PCT, 13: C.FMT_PCT, 15: C.FMT_PCT,
            17: C.FMT_MONEY, 18: C.FMT_MONEY, 19: C.FMT_PCT, 20: C.FMT_MONEY, 21: C.FMT_PCT,
            22: C.FMT_MONEY, 23: C.FMT_MONEY, 24: C.FMT_INT, 25: C.FMT_MONEY, 26: C.FMT_INT,
            27: C.FMT_MONEY, 28: C.FMT_PCT}
    rows_out = []
    for r in results:
        rows_out.append([r["sku"], r["product_name"], r["price"], r["cogs"], r["freight"], r["packaging"],
                         r["fba_fee"], r["storage"], r["referral_fee"], r["return_loss"], r["pre_ad_profit"],
                         r["pre_ad_margin"], r["break_even_acos"], r["goal"], r["target_acos"], r["target_source"],
                         r["ad_cost_per_unit"], r["target_profit"], r["target_margin"], r["max_cpc"], r["cvr"],
                         r["break_even_price"], r["min_promo_price"], r["inventory_units"], r["inventory_cash"],
                         r["monthly_sales"], r["monthly_profit"], r["annual_roi_on_inventory"], r["verdict"]])
    sens_rows = [[s["sku"], s["acos"], s["ad_cost_per_unit"], s["profit"], s["margin"], s["verdict"]] for s in sensitivity]
    wb_sheets = [
        {"name": "01-单品利润模型", "headers": headers_out, "rows": rows_out, "formats": fmts,
         "note": "由 profit_calculator.py 计算；金额单位=售价币种。目标ACOS为广告可承受上限，不是建议出价。"},
        {"name": "02-ACOS敏感性", "headers": ["SKU", "ACOS", "单件广告费", "单件利润", "利润率", "判断"],
         "rows": sens_rows, "formats": {2: C.FMT_PCT, 3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_PCT}},
        {"name": "03-口径与假设", "headers": ["项目", "公式/说明"], "rows": [
            ["广告前利润", "售价 − 佣金 − 采购 − 头程 − 包装 − FBA费 − 仓储 − 退货损耗"],
            ["退货损耗", "退货率 ×（采购 + 头程 + FBA费 + 退货处理费）"],
            ["盈亏平衡 ACOS", "广告前利润 ÷ 售价（超过即亏损）"],
            ["目标 ACOS", "输入优先；否则 launch=盈亏平衡×100%，scale=×70%，profit=×50%"],
            ["最高 CPC", "目标 ACOS × 售价 × 转化率"],
            ["保本售价", "广告前利润=0 时的售价（佣金按 max(售价×佣金率, 最低佣金)）"],
            ["最低促销价", "广告前达到目标利润率时的售价（促销价=无广告费）"],
            ["库存资金占用", "库存数量 ×（采购 + 头程）"],
            ["年化库存ROI", "月利润 × 12 ÷ 库存资金占用"],
        ]},
    ]
    if warnings:
        wb_sheets.append({"name": "04-数据提示", "headers": ["提示"], "rows": [[w] for w in warnings]})
    C.write_excel(os.path.join(args.outdir, "profit_model.xlsx"), wb_sheets, title="单品利润模型")

    # Markdown brief
    lines = ["# 单品利润测算简报", "",
             f"- SKU 数：{summary['sku_count']}",
             f"- 平均广告前利润率：{C.fmt_pct(summary['avg_pre_ad_margin'])}",
             f"- 广告前亏损 SKU：{', '.join(summary['loss_making_pre_ad']) or '无'}",
             f"- 目标 ACOS 下亏损 SKU：{', '.join(summary['loss_making_at_target']) or '无'}",
             "", "| SKU | 售价 | 广告前利润 | 盈亏平衡ACOS | 目标ACOS | 目标单件利润 | 最高CPC | 判断 |",
             "|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in results:
        lines.append(f"| {r['sku']} | {r['price']:.2f} | {r['pre_ad_profit']:.2f} | {C.fmt_pct(r['break_even_acos'])} | "
                     f"{C.fmt_pct(r['target_acos'])} | {r['target_profit']:.2f} | {r['max_cpc']:.2f} | {r['verdict']} |")
    lines += ["", "> 口径：广告前利润=售价−佣金−采购−头程−包装−FBA费−仓储−退货损耗；盈亏平衡 ACOS=广告前利润率。",
              "> 目标 ACOS 按 goal 取值：launch=100% 盈亏平衡，scale=70%，profit=50%；如输入了目标 ACOS 则优先用输入值。"]
    if warnings:
        lines += ["", "## 数据提示"] + [f"- {w}" for w in warnings]
    C.write_text(os.path.join(args.outdir, "profit_report.md"), "\n".join(lines))

    print(f"SKUs: {len(results)}  Avg pre-ad margin: {C.fmt_pct(summary['avg_pre_ad_margin'])}")
    for r in results:
        print(f"  {r['sku']}: pre-ad {r['pre_ad_profit']:.2f} ({C.fmt_pct(r['pre_ad_margin'])}), "
              f"BE-ACOS {C.fmt_pct(r['break_even_acos'])}, target {C.fmt_pct(r['target_acos'])}, "
              f"target profit {r['target_profit']:.2f}, max CPC {r['max_cpc']:.2f}")
    if warnings:
        print("Warnings:", "; ".join(warnings))
    print("Wrote:", os.path.join(args.outdir, "profit_model.xlsx"), "| profit_report.md | profit_model.json")


if __name__ == "__main__":
    main()
