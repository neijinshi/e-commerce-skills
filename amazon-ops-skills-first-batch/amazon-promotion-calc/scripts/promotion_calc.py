#!/usr/bin/env python3
"""Promotion P&L calculator (促销活动测算).

Usage:
    python3 promotion_calc.py --input promo.csv --outdir out
    python3 promotion_calc.py --input promo.csv --inspect

Outputs: promotion_calc.xlsx, promotion_calc.json, promotion_calc.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "price": ["price", "售价", "价格", "原价"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "freight": ["freight", "头程", "头程费用"],
    "packaging": ["packaging", "包装", "包装费"],
    "fba_fee": ["fba_fee", "fba费用", "fba配送费", "配送费"],
    "referral_rate": ["referral_rate", "佣金率", "佣金比例"],
    "promo_type": ["promo_type", "促销类型", "活动类型", "活动方式", "类型"],
    "discount_rate": ["discount_rate", "折扣率", "折扣力度", "折扣", "优惠比例"],
    "discount_amount": ["discount_amount", "直降金额", "折扣金额", "立减金额"],
    "promo_fee": ["promo_fee", "活动费用", "报名费", "固定费用", "服务费"],
    "per_unit_fee": ["per_unit_fee", "单件费用", "单件额外费用"],
    "baseline_daily_units": ["baseline_daily_units", "平时日均销量", "基准日销", "日均销量", "base_daily_units"],
    "duration_days": ["duration_days", "活动天数", "天数", "持续时间"],
    "expected_lift": ["expected_lift", "预估销量倍数", "预估增量", "销量倍数", "预计提升"],
    "extra_ad_spend": ["extra_ad_spend", "额外广告费", "额外广告", "活动广告费"],
}

REFERRAL_MIN = 0.30
SCENARIOS = [1.0, 1.5, 2.0, 3.0, 5.0]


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
    if not col["price"] or not col["cogs"] or not col["baseline_daily_units"]:
        raise SystemExit("Need price, cogs and baseline_daily_units columns. Run --inspect.")
    if not col["discount_rate"] and not col["discount_amount"]:
        raise SystemExit("Need discount_rate or discount_amount column. Run --inspect.")

    warnings = []
    if not col["promo_fee"]:
        warnings.append("缺少 promo_fee（活动费用）：按 0 处理，请确认是否有报名费/服务费。")
    if not col["expected_lift"]:
        warnings.append("缺少 expected_lift（预估销量倍数）：默认按 2.0 倍估算。")

    promos = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip()
        price = C.to_num(C.col(r, col["price"], None), None)
        cogs = C.to_num(C.col(r, col["cogs"], None), None)
        base_units = C.to_num(C.col(r, col["baseline_daily_units"], None), None)
        if not sku or price is None or price <= 0 or cogs is None or base_units is None:
            continue
        name = str(C.col(r, col["product_name"], "")).strip()
        freight = C.to_num(C.col(r, col["freight"], 0), 0) if col["freight"] else 0
        packaging = C.to_num(C.col(r, col["packaging"], 0), 0) if col["packaging"] else 0
        fba = C.to_num(C.col(r, col["fba_fee"], 0), 0) if col["fba_fee"] else 0
        rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        promo_type = str(C.col(r, col["promo_type"], "Deal")).strip() or "Deal"
        d_rate = C.to_rate(C.col(r, col["discount_rate"], None), None) if col["discount_rate"] else None
        d_amt = C.to_num(C.col(r, col["discount_amount"], None), None) if col["discount_amount"] else None
        fee = C.to_num(C.col(r, col["promo_fee"], 0), 0) if col["promo_fee"] else 0
        unit_fee = C.to_num(C.col(r, col["per_unit_fee"], 0), 0) if col["per_unit_fee"] else 0
        days = C.to_num(C.col(r, col["duration_days"], 1), 1) if col["duration_days"] else 1
        lift = C.to_num(C.col(r, col["expected_lift"], 2.0), 2.0) if col["expected_lift"] else 2.0
        extra_ad = C.to_num(C.col(r, col["extra_ad_spend"], 0), 0) if col["extra_ad_spend"] else 0
        if days <= 0:
            days = 1
        cost = cogs + freight + packaging + fba
        base_profit = price - max(price * rate, REFERRAL_MIN) - cost
        if d_amt is not None:
            promo_price = price - d_amt
            discount_amt = d_amt
        else:
            promo_price = price * (1 - d_rate)
            discount_amt = price - promo_price
        promo_profit = promo_price - max(promo_price * rate, REFERRAL_MIN) - cost - unit_fee
        q0 = base_units * days
        q1 = q0 * lift
        fees = fee + extra_ad
        baseline_total = q0 * base_profit
        promo_total = q1 * promo_profit - fees
        delta = promo_total - baseline_total
        if promo_profit > 0:
            be_lift = (baseline_total + fees) / (q0 * promo_profit) if q0 > 0 else None
        else:
            be_lift = None
        if promo_profit <= 0 and promo_total < baseline_total:
            verdict = "亏本"
        elif delta >= 0:
            verdict = "划算"
        elif baseline_total > 0 and delta > -0.05 * baseline_total:
            verdict = "谨慎"
        else:
            verdict = "亏本"
        sensitivity = []
        for lm in SCENARIOS:
            q = q0 * lm
            p_total = q * promo_profit - fees
            sensitivity.append({"lift": lm, "units": round(q, 1),
                                "promo_profit": round(p_total, 2), "delta": round(p_total - baseline_total, 2)})
        promos.append({
            "sku": sku, "product_name": name, "promo_type": promo_type, "price": price,
            "discount_amount": round(discount_amt, 2), "discount_rate": round(discount_amt / price, 4),
            "promo_price": round(promo_price, 2),
            "base_unit_profit": round(base_profit, 4), "promo_unit_profit": round(promo_profit, 4),
            "promo_margin": round(promo_profit / promo_price, 4) if promo_price > 0 else None,
            "baseline_daily_units": base_units, "duration_days": days, "expected_lift": lift,
            "baseline_units": round(q0, 1), "expected_units": round(q1, 1),
            "promo_fee": fee, "per_unit_fee": unit_fee, "extra_ad_spend": extra_ad,
            "baseline_profit": round(baseline_total, 2), "promo_profit_total": round(promo_total, 2),
            "profit_delta": round(delta, 2),
            "break_even_lift": round(be_lift, 2) if be_lift is not None else None,
            "verdict": verdict, "sensitivity": sensitivity,
        })
    if not promos:
        raise SystemExit("No valid promotion rows.")

    from collections import Counter
    verdict_counts = dict(Counter(p["verdict"] for p in promos))
    summary = {
        "promo_count": len(promos),
        "worthwhile_count": verdict_counts.get("划算", 0),
        "cautious_count": verdict_counts.get("谨慎", 0),
        "loss_count": verdict_counts.get("亏本", 0),
        "verdict_counts": verdict_counts,
        "total_baseline_profit": round(sum(p["baseline_profit"] for p in promos), 2),
        "total_promo_profit": round(sum(p["promo_profit_total"] for p in promos), 2),
        "total_profit_delta": round(sum(p["profit_delta"] for p in promos), 2),
        "top_promo": max(promos, key=lambda x: x["profit_delta"])["sku"],
        "worst_promo": min(promos, key=lambda x: x["profit_delta"])["sku"],
        "warnings": warnings,
    }
    payload = {"summary": summary, "promos": promos}

    pl_rows = [[p["sku"], p["promo_type"], p["price"], p["discount_rate"], p["promo_price"], p["base_unit_profit"],
                p["promo_unit_profit"], p["promo_margin"], p["baseline_units"], p["expected_units"],
                p["baseline_profit"], p["promo_profit_total"], p["profit_delta"], p["verdict"]] for p in promos]
    be_rows = [[p["sku"], p["promo_type"], p["baseline_units"], p["promo_fee"], p["extra_ad_spend"], p["promo_unit_profit"],
                p["break_even_lift"], p["expected_lift"],
                "能回本" if (p["break_even_lift"] is not None and p["expected_lift"] >= p["break_even_lift"]) else
                ("无法回本" if p["break_even_lift"] is None else "需更高增量")] for p in promos]
    sens_rows = [[p["sku"], p["promo_type"], x["lift"], x["units"], x["promo_profit"], x["delta"]]
                 for p in promos for x in p["sensitivity"]]

    sheets = [
        {"name": "01-活动盈亏测算", "headers": ["SKU", "活动类型", "原价", "折扣", "促销价", "平时单件利润", "促销单件利润",
                                          "促销利润率", "基准销量", "预估销量", "基准利润", "活动利润", "利润变化", "判定"],
         "rows": pl_rows, "formats": {3: C.FMT_2, 4: C.FMT_PCT, 5: C.FMT_2, 6: C.FMT_2, 7: C.FMT_2, 8: C.FMT_PCT,
                                      9: C.FMT_1, 10: C.FMT_1, 11: C.FMT_MONEY, 12: C.FMT_MONEY, 13: C.FMT_MONEY},
         "widths": [12, 10, 8, 8, 8, 11, 11, 9, 9, 9, 10, 10, 10, 8]},
        {"name": "02-盈亏平衡增量", "headers": ["SKU", "活动类型", "基准销量", "固定费用", "额外广告", "促销单件利润", "盈亏平衡倍数", "预估倍数", "结论"],
         "rows": be_rows, "formats": {3: C.FMT_1, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_2, 7: C.FMT_2, 8: C.FMT_2},
         "widths": [12, 10, 9, 10, 9, 11, 12, 9, 12]},
        {"name": "03-敏感性分析", "headers": ["SKU", "活动类型", "销量倍数", "销量", "活动利润", "较基准变化"],
         "rows": sens_rows, "formats": {3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_MONEY, 6: C.FMT_MONEY},
         "widths": [12, 10, 9, 9, 11, 12]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["促销价", "有 discount_amount 用直降；否则 price×(1−discount_rate)"],
            ["盈亏平衡倍数", "(基准销量×平时单件利润 + 活动总费用) ÷ (基准销量×促销单件利润)"],
            ["自动化程度", "上传分析：只输出测算与建议，不创建活动"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 74]},
    ]

    md = ["# 促销活动测算", "",
          f"**一句话结论**：{len(promos)} 个促销方案：划算 {summary['worthwhile_count']}、谨慎 {summary['cautious_count']}、亏本 {summary['loss_count']}；"
          f"合计利润变化 {C.fmt_money(summary['total_profit_delta'])}（基准 {C.fmt_money(summary['total_baseline_profit'])} → 活动 {C.fmt_money(summary['total_promo_profit'])}）。", "",
          "## 活动盈亏测算", ""]
    md += C.md_table(["SKU", "活动", "原价", "折扣", "促销价", "促销单件利润", "利润变化", "盈亏平衡倍数", "判定"],
                     [[p["sku"], p["promo_type"], C.fmt_money(p["price"]), C.fmt_pct(p["discount_rate"]),
                       C.fmt_money(p["promo_price"]), C.fmt_money(p["promo_unit_profit"]), C.fmt_money(p["profit_delta"]),
                       C.fmt_num(p["break_even_lift"], 2), p["verdict"]] for p in promos],
                     ["l", "l", "r", "r", "r", "r", "r", "r", "l"])
    md += ["", "## 敏感性（销量倍数 → 利润变化）", ""]
    md += C.md_table(["SKU"] + [f"{m:g}×" for m in SCENARIOS],
                     [[p["sku"]] + [C.fmt_money(x["delta"]) for x in p["sensitivity"]] for p in promos],
                     ["l"] + ["r"] * len(SCENARIOS))
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 判定基于输入的增量假设；请用历史同类活动的实际增量校准 expected_lift。"]

    C.write_outputs(args.outdir, "promotion_calc", sheets, payload, md, title="促销活动测算")
    print(f"Promotion calc: {len(promos)} promos verdicts={verdict_counts} total_delta={summary['total_profit_delta']:.2f}")
    print("Wrote:", os.path.join(args.outdir, "promotion_calc.xlsx"), "| promotion_calc.md | promotion_calc.json")


if __name__ == "__main__":
    main()
