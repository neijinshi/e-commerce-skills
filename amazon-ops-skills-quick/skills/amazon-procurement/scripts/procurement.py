#!/usr/bin/env python3
"""Procurement & cash planning (采购与资金规划).

Usage:
    python3 procurement.py --input procurement.csv --today 2026-12-17 --cash-budget 100000 --outdir out
    python3 procurement.py --input procurement.csv --inspect

Outputs: procurement.xlsx, procurement.json, procurement.md
"""
import argparse
import datetime as dt
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "supplier": ["supplier", "供应商", "厂家"],
    "cogs": ["cogs", "采购单价", "采购价", "采购成本", "成本"],
    "moq": ["moq", "起订量", "最小起订量"],
    "carton_qty": ["carton_qty", "整箱数", "装箱数", "每箱数量"],
    "lead_time_days": ["lead_time_days", "生产天数", "生产周期", "生产交期"],
    "shipping_days": ["shipping_days", "物流天数", "物流周期", "头程天数", "海运天数"],
    "freight": ["freight", "头程", "单件头程", "头程费用"],
    "fba_available": ["fba_available", "现有库存", "可售库存", "库存", "fba可售"],
    "in_transit": ["in_transit", "在途", "在途库存", "待入库", "inbound"],
    "units_30": ["units_30", "近30天销量", "30天销量", "月销量"],
    "daily_sales": ["daily_sales", "日均销量", "日均销售"],
    "target_days_cover": ["target_days_cover", "目标覆盖天数", "目标库存天数", "安全库存天数"],
    "deposit_rate": ["deposit_rate", "定金比例", "预付比例", "首付比例"],
    "payment_terms_days": ["payment_terms_days", "账期天数", "尾款账期", "账期"],
}


def month_add(d, days):
    x = d + dt.timedelta(days=int(days))
    return x.strftime("%Y-%m")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--today", default="")
    ap.add_argument("--cash-budget", type=float, default=None)
    ap.add_argument("--prep-days", type=int, default=15)
    ap.add_argument("--target-days", type=float, default=45.0)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["cogs"] or not col["fba_available"]:
        raise SystemExit("Need cogs and fba_available columns. Run --inspect.")
    if not col["units_30"] and not col["daily_sales"]:
        raise SystemExit("Need units_30 or daily_sales column. Run --inspect.")
    today = C.parse_date(args.today) if args.today else dt.date.today()

    warnings = []
    orders = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip()
        if not sku:
            continue
        cogs = C.to_num(C.col(r, col["cogs"], 0), 0)
        avail = C.to_num(C.col(r, col["fba_available"], 0), 0)
        inbound = C.to_num(C.col(r, col["in_transit"], 0), 0) if col["in_transit"] else 0.0
        u30 = C.to_num(C.col(r, col["units_30"], None), None) if col["units_30"] else None
        daily_in = C.to_num(C.col(r, col["daily_sales"], None), None) if col["daily_sales"] else None
        daily = daily_in if daily_in is not None else ((u30 or 0.0) / 30.0)
        moq = C.to_num(C.col(r, col["moq"], 1), 1) if col["moq"] else 1.0
        carton = C.to_num(C.col(r, col["carton_qty"], 1), 1) if col["carton_qty"] else 1.0
        lead = C.to_num(C.col(r, col["lead_time_days"], 30), 30) if col["lead_time_days"] else 30.0
        ship = C.to_num(C.col(r, col["shipping_days"], 25), 25) if col["shipping_days"] else 25.0
        freight = C.to_num(C.col(r, col["freight"], 0), 0) if col["freight"] else 0.0
        tdc = C.to_num(C.col(r, col["target_days_cover"], args.target_days), args.target_days) if col["target_days_cover"] else args.target_days
        dep_rate = C.to_rate(C.col(r, col["deposit_rate"], 0.30), 0.30) if col["deposit_rate"] else 0.30
        terms = C.to_num(C.col(r, col["payment_terms_days"], 0), 0) if col["payment_terms_days"] else 0.0
        if cogs <= 0 or daily <= 0:
            warnings.append(f"{sku}: cogs 或日均销量 ≤0，跳过采购计算。")
            continue
        total_lead = lead + ship
        position = avail + inbound
        cover_days = position / daily
        latest_order = today + dt.timedelta(days=int(math.floor(cover_days - total_lead)))
        suggest_order = latest_order - dt.timedelta(days=args.prep_days)
        target_stock = daily * (total_lead + tdc)
        gap = max(0.0, target_stock - position)
        if gap > 0:
            qty_raw = math.ceil(gap / max(1.0, carton)) * max(1.0, carton)
            qty = max(moq, qty_raw)
            qty = int(math.ceil(qty))
        else:
            qty = 0
        amount = round(qty * cogs, 2)
        landed = round(qty * (cogs + freight), 2)
        if qty <= 0:
            urgency = "无需采购"
            priority = "—"
        elif latest_order <= today:
            urgency = "立即下单"
            priority = "P0"
        elif suggest_order <= today + dt.timedelta(days=15):
            urgency = "本月下单"
            priority = "P1"
        else:
            urgency = "按计划"
            priority = "P2"
        order_date = min(suggest_order, latest_order) if qty > 0 else None
        if qty > 0 and order_date < today:
            order_date = today
        deposit = round(amount * dep_rate, 2)
        balance = round(amount - deposit, 2)
        orders.append({
            "sku": sku, "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "supplier": str(C.col(r, col["supplier"], "")).strip() if col["supplier"] else "",
            "cogs": cogs, "daily_sales": round(daily, 3), "position": position, "cover_days": round(cover_days, 1),
            "lead_time_days": lead, "shipping_days": ship, "total_lead_days": total_lead,
            "target_days_cover": tdc, "target_stock": round(target_stock, 1), "gap_units": round(gap, 1),
            "moq": moq, "carton_qty": carton, "order_qty": qty,
            "order_amount": amount, "landed_cost": landed,
            "suggest_order_date": order_date.isoformat() if order_date else None,
            "latest_order_date": latest_order.isoformat(),
            "urgency": urgency, "priority": priority,
            "deposit": deposit, "balance": balance,
            "deposit_month": month_add(order_date, 0) if order_date else None,
            "balance_month": month_add(order_date, terms) if order_date else None,
            "freight": freight,
        })
    if not orders:
        raise SystemExit("No valid SKU rows.")

    # cash plan by month
    cash_plan = defaultdict(float)
    for o in orders:
        if o["order_qty"] <= 0:
            continue
        cash_plan[o["deposit_month"]] += o["deposit"]
        cash_plan[o["balance_month"]] += o["balance"]
    cash_rows = [[m, round(v, 2)] for m, v in sorted(cash_plan.items())]

    # budget allocation
    need_orders = [o for o in orders if o["order_qty"] > 0]
    prio_rank = {"P0": 0, "P1": 1, "P2": 2}
    need_orders.sort(key=lambda o: (prio_rank[o["priority"]], o["cover_days"]))
    budget = args.cash_budget if args.cash_budget is not None else sum(o["order_amount"] for o in need_orders)
    remaining = budget
    alloc_rows = []
    funded_amount = 0.0
    shortfall = 0.0
    for o in need_orders:
        if remaining >= o["order_amount"]:
            funded = o["order_amount"]
            status = "资金充足"
        elif remaining > 0:
            funded = remaining
            status = "资金不足：部分下单/延期"
        else:
            funded = 0.0
            status = "资金不足：需延期/拆单"
        remaining = max(0.0, remaining - funded)
        shortfall += max(0.0, o["order_amount"] - funded)
        funded_amount += funded
        alloc_rows.append([o["priority"], o["sku"], o["urgency"], o["order_amount"], funded, max(0.0, o["order_amount"] - funded),
                           o["suggest_order_date"], status])
        o["funded_amount"] = round(funded, 2)
        o["funding_status"] = status

    p0 = [o for o in need_orders if o["priority"] == "P0"]
    summary = {
        "sku_count": len(orders),
        "order_count": len(need_orders),
        "p0_orders": [o["sku"] for o in p0],
        "p1_orders": [o["sku"] for o in need_orders if o["priority"] == "P1"],
        "total_order_amount": round(sum(o["order_amount"] for o in need_orders), 2),
        "total_landed_cost": round(sum(o["landed_cost"] for o in need_orders), 2),
        "cash_budget": round(budget, 2),
        "funded_amount": round(funded_amount, 2),
        "cash_gap": round(shortfall, 2),
        "cash_needed_now": round(sum(o["deposit"] + (o["balance"] if o["balance_month"] == o["deposit_month"] else 0)
                                     for o in need_orders if o["priority"] == "P0"), 2),
        "months": [m for m, _ in cash_rows],
        "top_order": need_orders[0]["sku"] if need_orders else None,
        "today": today.isoformat(),
        "warnings": warnings,
    }
    payload = {"summary": summary, "orders": orders, "cash_plan": [{"month": m, "amount": round(v, 2)} for m, v in sorted(cash_plan.items())],
               "allocation": [{"priority": r[0], "sku": r[1], "urgency": r[2], "amount": r[3], "funded": r[4], "unfunded": r[5],
                               "order_date": r[6], "status": r[7]} for r in alloc_rows]}

    order_rows = [[o["sku"], o["product_name"], o["supplier"], o["daily_sales"], o["position"], o["cover_days"],
                   o["total_lead_days"], o["target_stock"], o["gap_units"], o["moq"], o["carton_qty"], o["order_qty"],
                   o["cogs"], o["order_amount"], o["landed_cost"], o["urgency"], o["priority"],
                   o["suggest_order_date"], o["latest_order_date"]] for o in orders]
    alloc_out = [[a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]] for a in alloc_rows]
    supplier_rows = [[o["sku"], o["supplier"], o["cogs"], o["moq"], o["carton_qty"], o["lead_time_days"], o["shipping_days"],
                      o["total_lead_days"], o["order_qty"], o["order_amount"]] for o in orders]

    sheets = [
        {"name": "01-采购计划", "headers": ["SKU", "产品", "供应商", "日均销量", "库存位置", "覆盖天数", "总交期", "目标库存",
                                     "缺口", "MOQ", "整箱", "建议采购量", "采购单价", "采购金额", "到岸成本", "紧急度", "优先级",
                                     "建议下单日", "最晚下单日"],
         "rows": order_rows, "formats": {4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 8: C.FMT_1, 9: C.FMT_1, 10: C.FMT_INT,
                                         11: C.FMT_INT, 12: C.FMT_INT, 13: C.FMT_2, 14: C.FMT_MONEY, 15: C.FMT_MONEY},
         "widths": [12, 20, 12, 8, 8, 8, 7, 8, 8, 6, 6, 9, 9, 10, 10, 9, 7, 11, 11]},
        {"name": "02-月度资金计划", "headers": ["月份", "现金支出"], "rows": cash_rows, "formats": {2: C.FMT_MONEY},
         "widths": [10, 14]},
        {"name": "03-资金缺口与优先级", "headers": ["优先级", "SKU", "紧急度", "采购金额", "已分配", "缺口", "建议下单日", "状态"],
         "rows": alloc_out, "formats": {4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_MONEY},
         "widths": [7, 12, 9, 11, 11, 11, 11, 28]},
        {"name": "04-供应商与交期", "headers": ["SKU", "供应商", "采购单价", "MOQ", "整箱", "生产天数", "物流天数", "总交期", "建议采购量", "采购金额"],
         "rows": supplier_rows, "formats": {3: C.FMT_2, 4: C.FMT_INT, 5: C.FMT_INT, 9: C.FMT_INT, 10: C.FMT_MONEY},
         "widths": [12, 14, 9, 7, 6, 8, 8, 7, 10, 11]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["今天", today.isoformat()],
            ["现金预算", f"{budget:,.2f}（--cash-budget，未传则默认等于总采购金额）"],
            ["自动化程度", "上传分析：只输出采购与资金计划，不下采购单/不付款"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 74]},
    ]

    md = ["# 采购与资金规划", "",
          f"**一句话结论**：{summary['order_count']} 个 SKU 需要采购，合计 {C.fmt_money(summary['total_order_amount'])}；"
          f"立即下单（P0）{len(summary['p0_orders'])} 个" + (f"（{'、'.join(summary['p0_orders'])}）" if summary["p0_orders"] else "") +
          f"；现金预算 {C.fmt_money(summary['cash_budget'])}，资金缺口 {C.fmt_money(summary['cash_gap'])}。", "",
          "## 采购计划（需采购）", ""]
    need = [o for o in orders if o["order_qty"] > 0]
    md += C.md_table(["优先级", "SKU", "建议采购量", "采购金额", "建议下单日", "最晚下单日", "紧急度"],
                     [[o["priority"], o["sku"], o["order_qty"], C.fmt_money(o["order_amount"]), o["suggest_order_date"],
                       o["latest_order_date"], o["urgency"]] for o in need] or [["—", "—", "—", "—", "—", "—", "无"]],
                     ["l", "l", "r", "r", "l", "l", "l"])
    md += ["", "## 月度资金计划", ""]
    md += C.md_table(["月份", "现金支出"], [[m, C.fmt_money(v)] for m, v in sorted(cash_plan.items())], ["l", "r"]) if cash_plan else ["- 无"]
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 资金不足时优先保障 P0（立即下单）SKU；尾款请与供应商确认账期后按真实付款日调整。"]

    C.write_outputs(args.outdir, "procurement", sheets, payload, md, title="采购与资金规划")
    print(f"Procurement: skus={len(orders)} orders={len(need_orders)} amount={summary['total_order_amount']:.2f} p0={summary['p0_orders']} cash_gap={summary['cash_gap']:.2f}")
    print("Wrote:", os.path.join(args.outdir, "procurement.xlsx"), "| procurement.md | procurement.json")


if __name__ == "__main__":
    main()
