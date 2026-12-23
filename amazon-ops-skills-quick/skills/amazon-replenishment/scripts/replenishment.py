#!/usr/bin/env python3
"""Amazon FBA replenishment planner (智能补货预测).

Usage:
    python3 replenishment.py --input inventory.csv --outdir out
    python3 replenishment.py --input inventory.csv --today 2026-12-14 --outdir out
    python3 replenishment.py --input inventory.csv --inspect

Input columns (aliases): sku, asin, product_name, fba_available, fba_inbound,
in_transit, purchase_lead_days, shipping_days, receiving_days, safety_stock_days,
sales_7, sales_14, sales_30, sales_60, sales_90, moq, pack_size, unit_cost,
target_cover_days, stockout_days_30.
Optional --sales-daily daily_sales.csv (date, asin/sku, units) to derive sales windows.

Outputs: replenishment_plan.xlsx, replenishment_plan.json, replenishment_report.md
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
    "sku": ["sku", "msku", "seller_sku", "SKU", "MSKU", "货号"],
    "asin": ["asin", "ASIN", "产品ASIN"],
    "product_name": ["产品名称", "品名", "商品名称", "product_name", "name", "产品"],
    "fba_available": ["fba_available", "fba可售", "fba库存", "可售库存", "fba库存可售", "available", "库存", "fba available"],
    "fba_inbound": ["fba_inbound", "fba在途", "待入库", "fba待入库", "入库中", "inbound", "fba入库中"],
    "fba_reserved": ["fba_reserved", "预留", "reserved", "fba预留"],
    "in_transit": ["in_transit", "在途", "采购在途", "海运在途", "物流在途", "purchase_in_transit", "在途库存"],
    "purchase_lead_days": ["purchase_lead_days", "采购周期", "采购天数", "生产周期", "生产天数", "备货天数", "lead_time", "采购交期"],
    "shipping_days": ["shipping_days", "物流天数", "头程天数", "海运天数", "物流周期", "shipping_lead", "头程周期"],
    "receiving_days": ["receiving_days", "入仓天数", "上架天数", "收货天数", "receiving"],
    "safety_stock_days": ["safety_stock_days", "安全库存天数", "安全天数", "安全库存", "safety_days"],
    "sales_7": ["sales_7", "7天销量", "近7天销量", "7日销量", "sales7", "7天销售量"],
    "sales_14": ["sales_14", "14天销量", "近14天销量", "14日销量", "sales14", "14天销售量"],
    "sales_30": ["sales_30", "30天销量", "近30天销量", "30日销量", "sales30", "30天销售量", "月销量"],
    "sales_60": ["sales_60", "60天销量", "近60天销量", "60日销量", "sales60"],
    "sales_90": ["sales_90", "90天销量", "近90天销量", "90日销量", "sales90"],
    "moq": ["moq", "最小起订量", "起订量", "最小订单量"],
    "pack_size": ["pack_size", "装箱数", "整箱数", "每箱数量", "箱规", "包装数"],
    "unit_cost": ["unit_cost", "采购成本", "采购价", "采购单价", "成本", "cogs"],
    "target_cover_days": ["target_cover_days", "目标覆盖天数", "目标库存天数", "备货天数目标", "目标周转天数"],
    "stockout_days_30": ["stockout_days_30", "30天断货天数", "断货天数", "缺货天数", "stockout_days"],
}

SALES_ALIASES = {
    "date": ["日期", "date", "时间", "day"],
    "asin": ["asin", "ASIN", "产品ASIN", "子ASIN"],
    "sku": ["sku", "msku", "seller_sku", "SKU", "MSKU"],
    "units": ["units", "销量", "销售量", "件数", "units_ordered", "总销量"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--sales-daily", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--today", default="")
    ap.add_argument("--target-cover-days", type=float, default=60.0)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    today = C.parse_date(args.today) if args.today else dt.date.today()
    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:20s} -> {v}")
        return

    # optional daily sales file -> derive windows
    daily_windows = {}
    if args.sales_daily:
        sh, sr = C.read_table(args.sales_daily)
        scol = C.resolve_columns(sh, SALES_ALIASES)
        if not scol["date"] or not (scol["asin"] or scol["sku"]):
            raise SystemExit("sales-daily needs date and asin/sku columns.")
        by = defaultdict(lambda: defaultdict(float))
        max_date = None
        for r in sr:
            d = C.parse_date(C.col(r, scol["date"], None))
            if not d:
                continue
            key = str(C.col(r, scol["asin"], "")).strip() or str(C.col(r, scol["sku"], "")).strip()
            key = key.lower()
            u = C.to_num(C.col(r, scol["units"], 0)) if scol["units"] else 0
            by[key][d] += u
            max_date = d if max_date is None or d > max_date else max_date
        if max_date:
            for key, dm in by.items():
                w = {}
                for days in (7, 14, 30, 60, 90):
                    start = max_date - dt.timedelta(days=days - 1)
                    w[days] = sum(v for d, v in dm.items() if start <= d <= max_date)
                daily_windows[key] = w

    results = []
    warnings = []
    for i, r in enumerate(rows, start=2):
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip() or f"row{i}"
        asin = str(C.col(r, col["asin"], "")).strip()
        name = str(C.col(r, col["product_name"], "")).strip()
        fba_available = C.to_num(C.col(r, col["fba_available"], 0)) if col["fba_available"] else 0
        fba_inbound = C.to_num(C.col(r, col["fba_inbound"], 0)) if col["fba_inbound"] else 0
        in_transit = C.to_num(C.col(r, col["in_transit"], 0)) if col["in_transit"] else 0
        purchase_days = C.to_num(C.col(r, col["purchase_lead_days"], 0)) if col["purchase_lead_days"] else 0
        shipping_days = C.to_num(C.col(r, col["shipping_days"], 0)) if col["shipping_days"] else 0
        receiving_days = C.to_num(C.col(r, col["receiving_days"], 0)) if col["receiving_days"] else 0
        safety_days = C.to_num(C.col(r, col["safety_stock_days"], 0)) if col["safety_stock_days"] else 0
        moq = C.to_num(C.col(r, col["moq"], 0)) if col["moq"] else 0
        pack = C.to_num(C.col(r, col["pack_size"], 0)) if col["pack_size"] else 0
        unit_cost = C.to_num(C.col(r, col["unit_cost"], 0)) if col["unit_cost"] else 0
        target_cover = C.to_num(C.col(r, col["target_cover_days"], 0), None) if col["target_cover_days"] else None
        target_cover = target_cover if target_cover and target_cover > 0 else args.target_cover_days
        stockout_days = C.to_num(C.col(r, col["stockout_days_30"], 0)) if col["stockout_days_30"] else 0

        sales = {}
        for w in (7, 14, 30, 60, 90):
            if col[f"sales_{w}"]:
                sales[w] = C.to_num(C.col(r, col[f"sales_{w}"], 0))
        if not sales and daily_windows:
            lookup = sku.lower() if sku.lower() in daily_windows else (asin.lower() if asin.lower() in daily_windows else None)
            if lookup:
                sales = daily_windows[lookup]
        if not sales:
            warnings.append(f"{sku}: 无销量数据（sales_7/14/30/60/90 都为空），已跳过")
            continue

        # weighted daily sales
        weights = {7: 0.35, 14: 0.25, 30: 0.25, 60: 0.10, 90: 0.05}
        pairs = []
        for w, wt in weights.items():
            if w in sales and sales[w] is not None:
                denom = w
                if w == 30 and stockout_days and stockout_days > 0:
                    denom = max(1, 30 - stockout_days)
                pairs.append((sales[w] / denom, wt))
        daily_sales = C.weighted_avg(pairs)
        if daily_sales is None:
            warnings.append(f"{sku}: 无法计算日均销量")
            continue
        daily_7 = (sales.get(7, daily_sales * 7) / 7) if sales.get(7) is not None else None
        daily_30 = (sales.get(30, daily_sales * 30) / max(1, 30 - (stockout_days or 0))) if sales.get(30) is not None else None
        if daily_7 and daily_30:
            ratio = daily_7 / daily_30 if daily_30 > 0 else None
            trend = "上升" if (ratio and ratio > 1.2) else ("下降" if (ratio and ratio < 0.8) else "平稳")
        else:
            trend = "未知"

        lead_time = purchase_days + shipping_days + receiving_days
        pipeline = fba_available + fba_inbound + in_transit
        days_onhand = fba_available / daily_sales if daily_sales > 0 else None
        days_total = pipeline / daily_sales if daily_sales > 0 else None
        stockout_date = today + dt.timedelta(days=int(days_onhand)) if days_onhand is not None and daily_sales > 0 else None
        reorder_point = daily_sales * (lead_time + safety_days)
        target_stock = daily_sales * target_cover
        raw_qty = max(0.0, target_stock - pipeline)
        if raw_qty > 0:
            step = pack if pack > 0 else 1
            qty = math.ceil(raw_qty / step) * step
            if moq > 0 and qty < moq:
                qty = math.ceil(moq / step) * step
        else:
            qty = 0.0
        order_date = today + dt.timedelta(days=int(round(days_onhand - lead_time - safety_days))) if days_onhand is not None else None

        if daily_sales <= 0:
            urgency = "无销量/停售"
        elif qty <= 0:
            urgency = "充足/无需补货"
        elif days_onhand is not None and days_onhand < lead_time:
            urgency = "断货风险"
        elif order_date is not None and order_date <= today:
            urgency = "立即下单"
        elif order_date is not None and order_date <= today + dt.timedelta(days=7):
            urgency = "7天内下单"
        elif order_date is not None and order_date <= today + dt.timedelta(days=21):
            urgency = "关注"
        else:
            urgency = "充足"

        results.append({
            "sku": sku, "asin": asin, "product_name": name,
            "daily_sales": round(daily_sales, 2),
            "sales_7": round(sales.get(7, 0), 1) if 7 in sales else None,
            "sales_14": round(sales.get(14, 0), 1) if 14 in sales else None,
            "sales_30": round(sales.get(30, 0), 1) if 30 in sales else None,
            "sales_60": round(sales.get(60, 0), 1) if 60 in sales else None,
            "sales_90": round(sales.get(90, 0), 1) if 90 in sales else None,
            "fba_available": round(fba_available, 0), "fba_inbound": round(fba_inbound, 0), "in_transit": round(in_transit, 0),
            "pipeline": round(pipeline, 0),
            "days_onhand": round(days_onhand, 1) if days_onhand is not None else None,
            "days_total": round(days_total, 1) if days_total is not None else None,
            "stockout_date": stockout_date.isoformat() if stockout_date else None,
            "purchase_days": purchase_days, "shipping_days": shipping_days, "receiving_days": receiving_days,
            "lead_time_days": lead_time, "safety_stock_days": safety_days, "target_cover_days": target_cover,
            "reorder_point": round(reorder_point, 1), "target_stock": round(target_stock, 1),
            "reorder_qty_raw": round(raw_qty, 1), "reorder_qty": int(qty),
            "reorder_amount": round(qty * unit_cost, 2), "unit_cost": unit_cost,
            "order_date": order_date.isoformat() if order_date else None,
            "urgency": urgency, "trend": trend, "stockout_days_30": stockout_days,
        })

    results.sort(key=lambda x: ({"断货风险": 0, "立即下单": 1, "7天内下单": 2, "关注": 3, "充足": 4, "充足/无需补货": 5,
                                 "无销量/停售": 6}.get(x["urgency"], 9), x.get("days_onhand") if x.get("days_onhand") is not None else 1e9))

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    summary = {
        "today": today.isoformat(), "sku_count": len(results),
        "urgent": [x["sku"] for x in results if x["urgency"] in ("断货风险", "立即下单", "7天内下单")],
        "reorder_count": sum(1 for x in results if x["reorder_qty"] > 0),
        "total_reorder_amount": round(sum(x["reorder_amount"] for x in results), 2),
        "total_inventory_value": round(sum(x["pipeline"] * x["unit_cost"] for x in results), 2),
    }
    C.write_json(os.path.join(outdir, "replenishment_plan.json"), {"summary": summary, "warnings": warnings, "plan": results})

    plan_rows = [[x["sku"], x["asin"], x["product_name"], x["daily_sales"], x["sales_7"], x["sales_30"],
                  x["fba_available"], x["fba_inbound"], x["in_transit"], x["pipeline"], x["days_onhand"], x["stockout_date"],
                  x["purchase_days"], x["shipping_days"], x["receiving_days"], x["lead_time_days"], x["safety_stock_days"],
                  x["target_cover_days"], x["order_date"], x["reorder_qty"], x["reorder_amount"], x["urgency"], x["trend"]] for x in results]
    health_rows = [[x["sku"], x["product_name"], x["days_onhand"], x["days_total"], x["reorder_point"], x["target_stock"],
                    round(x["pipeline"] * x["unit_cost"], 2), x["stockout_days_30"], x["urgency"], x["trend"]] for x in results]
    sheets = [
        {"name": "01-补货计划", "headers": ["SKU", "ASIN", "产品", "日均销量", "7日销量", "30日销量", "FBA可售", "FBA待入库", "采购在途",
                                            "库存位置合计", "可售天数", "预计断货日", "采购天数", "物流天数", "入仓天数", "总周期", "安全库存天数",
                                            "目标覆盖天数", "建议下单日", "建议补货量", "建议下单金额", "紧急度", "销量趋势"],
         "rows": plan_rows, "formats": {4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_MONEY0, 8: C.FMT_MONEY0, 9: C.FMT_MONEY0,
                                        10: C.FMT_MONEY0, 11: C.FMT_1, 13: C.FMT_1, 14: C.FMT_1, 15: C.FMT_1, 16: C.FMT_1,
                                        17: C.FMT_1, 18: C.FMT_1, 20: C.FMT_INT, 21: C.FMT_MONEY},
         "widths": [14, 12, 24, 8, 8, 8, 9, 9, 9, 10, 8, 12, 7, 7, 7, 7, 9, 9, 12, 10, 12, 12, 8]},
        {"name": "02-库存健康", "headers": ["SKU", "产品", "可售天数", "含在途覆盖天数", "再订货点", "目标库存", "库存金额", "30天断货天数", "紧急度", "趋势"],
         "rows": health_rows, "formats": {3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_MONEY}},
        {"name": "03-说明", "headers": ["项目", "说明"], "rows": [
            ["日均销量", "7/14/30/60/90 天日均加权：35%/25%/25%/10%/5%；30天窗口按 (30−断货天数) 修正"],
            ["总周期", "采购天数 + 物流天数 + 入仓天数"],
            ["库存位置", "FBA可售 + FBA待入库 + 采购在途"],
            ["目标库存", "日均销量 × 目标覆盖天数（默认 60 天，可用 --target-cover-days 或列指定）"],
            ["建议补货量", "max(0, 目标库存 − 库存位置)，向上取整到装箱数，且不低于 MOQ"],
            ["建议下单日", "今天 + (可售天数 − 总周期 − 安全库存天数)；≤今天则立即下单"],
            ["紧急度", "断货风险：可售天数 < 总周期；立即下单：下单日 ≤ 今天；7天内下单 / 关注 / 充足"],
            ["自动化程度", "上传分析：只输出补货建议，不自动下采购单"],
        ]},
    ]
    if warnings:
        sheets.append({"name": "04-数据提示", "headers": ["提示"], "rows": [[w] for w in warnings]})
    C.write_excel(os.path.join(outdir, "replenishment_plan.xlsx"), sheets, title=f"补货计划（基准日 {today.isoformat()}）")

    lines = [f"# 智能补货计划（老板版）· 基准日 {today.isoformat()}", "",
             f"**一句话结论**：{summary['reorder_count']} 个 SKU 需要补货，预计下单金额 {summary['total_reorder_amount']:,.2f}；"
             f"需立即处理：{', '.join(summary['urgent']) or '无'}。",
             "", "| SKU | 产品 | 日均销量 | 可售 | 可售天数 | 总周期 | 建议下单日 | 建议补货量 | 下单金额 | 紧急度 |",
             "|---|---|---:|---:|---:|---:|---|---:|---:|---|"]
    for x in results:
        lines.append(f"| {x['sku']} | {x['product_name']} | {C.fmt_num(x['daily_sales'], 1)} | {C.fmt_num(x['fba_available'], 0)} | "
                     f"{C.fmt_num(x['days_onhand'], 1)} | {C.fmt_num(x['lead_time_days'], 0)} | {x['order_date'] or '—'} | "
                     f"{x['reorder_qty']} | {C.fmt_num(x['reorder_amount'])} | {x['urgency']} |")
    lines += ["", "> 补货量按目标覆盖天数、装箱数、MOQ 计算；如遇旺季/船期延误，请上调安全库存天数后重算。"]
    if warnings:
        lines += ["", "## 数据提示"] + [f"- {w}" for w in warnings]
    C.write_text(os.path.join(outdir, "replenishment_report.md"), "\n".join(lines))

    print(f"SKUs: {len(results)}  Reorder: {summary['reorder_count']}  Amount: {summary['total_reorder_amount']:.2f}  Urgent: {summary['urgent']}")
    for x in results[:6]:
        print(f"  {x['sku']} daily={x['daily_sales']} onhand={x['fba_available']} days={x['days_onhand']} lead={x['lead_time_days']} qty={x['reorder_qty']} order={x['order_date']} {x['urgency']}")
    print("Wrote:", os.path.join(outdir, "replenishment_plan.xlsx"), "| replenishment_report.md | replenishment_plan.json")


if __name__ == "__main__":
    main()
