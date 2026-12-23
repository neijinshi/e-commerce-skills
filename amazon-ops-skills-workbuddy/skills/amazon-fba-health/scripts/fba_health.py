#!/usr/bin/env python3
"""FBA inventory health analysis (FBA 库存健康分析).

Usage:
    python3 fba_health.py --input fba.csv --outdir out --target-days 45 --lead-time 45
    python3 fba_health.py --input fba.csv --inspect

Outputs: fba_health.xlsx, fba_health.json, fba_health.md
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "fba_available": ["fba_available", "fba可售", "可售库存", "可售数量", "库存", "fba库存"],
    "inbound": ["inbound", "在途", "待入库", "在途库存", "inbound_working", "inbound_total"],
    "reserved": ["reserved", "预留", "reserved_fcw", "预留数量"],
    "unsellable": ["unsellable", "不可售", "不可售数量", "unsellable_quantity"],
    "aged_181_270": ["aged_181_270", "181-270天", "库龄181-270", "aged_181_270_days"],
    "aged_271_365": ["aged_271_365", "271-365天", "库龄271-365", "aged_271_365_days"],
    "aged_365_plus": ["aged_365_plus", "365天以上", "库龄365以上", "aged_365_plus_days", ">365"],
    "units_30": ["units_30", "近30天销量", "30天销量", "月销量", "30天销量合计"],
    "daily_sales": ["daily_sales", "日均销量", "日均销售"],
    "price": ["price", "售价", "价格"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "lead_time_days": ["lead_time_days", "交期", "交期天数", "生产周期"],
}

DEFAULT_LEAD = 45.0


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-days", type=float, default=45.0)
    ap.add_argument("--lead-time", type=float, default=45.0)
    ap.add_argument("--ltsf-271-rate", type=float, default=0.5)
    ap.add_argument("--ltsf-365-rate", type=float, default=1.0)
    ap.add_argument("--today", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["fba_available"]:
        raise SystemExit("Need fba_available column. Run --inspect.")
    today = C.parse_date(args.today) if args.today else dt.date.today()

    warnings = []
    if not col["units_30"] and not col["daily_sales"]:
        warnings.append("缺少 units_30 / daily_sales：无法计算可售天数。")

    skus = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip()
        if not sku:
            continue
        avail = C.to_num(C.col(r, col["fba_available"], 0), 0)
        inbound = C.to_num(C.col(r, col["inbound"], 0), 0) if col["inbound"] else 0.0
        reserved = C.to_num(C.col(r, col["reserved"], 0), 0) if col["reserved"] else 0.0
        unsellable = C.to_num(C.col(r, col["unsellable"], 0), 0) if col["unsellable"] else 0.0
        a1 = C.to_num(C.col(r, col["aged_181_270"], 0), 0) if col["aged_181_270"] else 0.0
        a2 = C.to_num(C.col(r, col["aged_271_365"], 0), 0) if col["aged_271_365"] else 0.0
        a3 = C.to_num(C.col(r, col["aged_365_plus"], 0), 0) if col["aged_365_plus"] else 0.0
        u30 = C.to_num(C.col(r, col["units_30"], None), None) if col["units_30"] else None
        daily_in = C.to_num(C.col(r, col["daily_sales"], None), None) if col["daily_sales"] else None
        if daily_in is not None:
            daily = daily_in
        elif u30 is not None:
            daily = u30 / 30.0
        else:
            daily = 0.0
        price = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        cogs = C.to_num(C.col(r, col["cogs"], None), None) if col["cogs"] else None
        lead = C.to_num(C.col(r, col["lead_time_days"], args.lead_time), args.lead_time) if col["lead_time_days"] else args.lead_time
        if lead <= 0:
            lead = DEFAULT_LEAD

        fos = (avail / daily) if daily > 0 else None
        fos_total = ((avail + inbound) / daily) if daily > 0 else None
        stockout_date = (today + dt.timedelta(days=int(fos))) if fos is not None else None
        excess_units = max(0.0, avail + inbound - daily * args.target_days) if daily > 0 else max(0.0, avail + inbound)
        aged_units = a1 + a2 + a3
        aged_share = aged_units / avail if avail > 0 else 0.0
        ltsf = a2 * args.ltsf_271_rate + a3 * args.ltsf_365_rate
        capital = avail * cogs if cogs is not None else None

        # status
        if daily <= 0 and avail > 0:
            status, action = "滞销/无销量", "接 amazon-excess-inventory 清货评估；停止补货"
        elif fos is not None and fos < 7:
            status, action = "断货风险", "紧急补货/空运；必要时提价控速；核对在途入仓时间"
        elif a3 > 0 or a2 > 0:
            status, action = "库龄风险", "优先对 271+/365+ 天库龄件促销、Deal 或移除"
        elif fos is not None and fos < lead:
            status, action = "库存偏低", f"尽快下单补货（交期 {lead:.0f} 天 > 可售 {fos:.0f} 天）"
        elif (fos_total is not None and fos_total > args.target_days * 2.5) or aged_share > 0.30:
            status, action = "积压", "停止补货；降价促销/清货，接 amazon-excess-inventory"
        elif daily <= 0:
            status, action = "健康", "无销量无库存：按需评估是否补货"
        else:
            status, action = "健康", "按计划补货"

        # IPI estimate
        sell_through = ((u30 if u30 is not None else daily * 30) * 3) / (avail + max(0.0, (u30 if u30 is not None else daily * 30) * 3)) if avail > 0 else 1.0
        s_sell = clamp(sell_through * 100.0)
        s_excess = clamp(100.0 - (excess_units / max(1.0, avail + inbound)) * 100.0)
        s_unsell = clamp(100.0 - (unsellable / max(1.0, avail + unsellable)) * 100.0)
        s_aged = clamp(100.0 - aged_share * 100.0 * 1.5)
        ipi_est = 0.30 * s_sell + 0.30 * s_excess + 0.20 * s_unsell + 0.20 * s_aged
        if ipi_est >= 80:
            ipi_grade = "优"
        elif ipi_est >= 65:
            ipi_grade = "良"
        elif ipi_est >= 50:
            ipi_grade = "风险"
        else:
            ipi_grade = "差"

        skus.append({
            "sku": sku, "asin": str(C.col(r, col["asin"], "")).strip(),
            "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "fba_available": avail, "inbound": inbound, "reserved": reserved, "unsellable": unsellable,
            "aged_181_270": a1, "aged_271_365": a2, "aged_365_plus": a3,
            "units_30": u30, "daily_sales": round(daily, 3), "price": price, "cogs": cogs,
            "lead_time_days": lead, "fos_days": round(fos, 1) if fos is not None else None,
            "fos_with_inbound_days": round(fos_total, 1) if fos_total is not None else None,
            "stockout_date": stockout_date.isoformat() if stockout_date else None,
            "excess_units": round(excess_units, 1), "aged_units": aged_units,
            "aged_share": round(aged_share, 4), "ltsf_est": round(ltsf, 2),
            "capital_tied": round(capital, 2) if capital is not None else None,
            "ipi_est": round(ipi_est, 1), "ipi_grade": ipi_grade,
            "status": status, "action": action,
        })
    if not skus:
        raise SystemExit("No valid SKU rows.")

    order = {"断货风险": 0, "库存偏低": 1, "库龄风险": 2, "积压": 3, "滞销/无销量": 4, "健康": 5}
    skus.sort(key=lambda x: (order.get(x["status"], 9), -(x["fos_days"] if x["fos_days"] is not None else 999)))
    from collections import Counter
    status_counts = dict(Counter(s["status"] for s in skus))
    summary = {
        "sku_count": len(skus),
        "status_counts": status_counts,
        "stockout_risk_count": status_counts.get("断货风险", 0),
        "low_count": status_counts.get("库存偏低", 0),
        "overstock_count": status_counts.get("积压", 0),
        "aged_risk_count": status_counts.get("库龄风险", 0),
        "slow_count": status_counts.get("滞销/无销量", 0),
        "healthy_count": status_counts.get("健康", 0),
        "total_available": round(sum(s["fba_available"] for s in skus), 1),
        "total_inbound": round(sum(s["inbound"] for s in skus), 1),
        "total_excess_units": round(sum(s["excess_units"] for s in skus), 1),
        "total_aged_units": round(sum(s["aged_units"] for s in skus), 1),
        "est_ltsf_total": round(sum(s["ltsf_est"] for s in skus), 2),
        "avg_ipi_est": round(sum(s["ipi_est"] for s in skus) / len(skus), 1),
        "top_priority": skus[0]["sku"] if skus else None,
        "top_status": skus[0]["status"] if skus else None,
        "today": today.isoformat(),
        "warnings": warnings,
    }
    payload = {"summary": summary, "skus": skus}

    detail_rows = [[s["sku"], s["product_name"], s["fba_available"], s["inbound"], s["daily_sales"], s["fos_days"],
                    s["fos_with_inbound_days"], s["stockout_date"], s["excess_units"], s["aged_units"], s["aged_share"],
                    s["ltsf_est"], s["capital_tied"], s["ipi_est"], s["ipi_grade"], s["status"]] for s in skus]
    aged_rows = [[s["sku"], s["fba_available"], s["aged_181_270"], s["aged_271_365"], s["aged_365_plus"],
                  s["aged_units"], s["aged_share"], s["ltsf_est"]] for s in skus if s["aged_units"] > 0]
    action_rows = [[i + 1, "P0" if s["status"] in ("断货风险", "库龄风险") else ("P1" if s["status"] in ("库存偏低", "积压", "滞销/无销量") else "P2"),
                    s["sku"], s["status"], s["fos_days"], s["excess_units"], s["ltsf_est"], s["action"]] for i, s in enumerate(skus)]

    sheets = [
        {"name": "01-库存健康总览", "headers": ["状态", "SKU 数", "SKU"], "rows": [
            [st, status_counts.get(st, 0), "、".join(s["sku"] for s in skus if s["status"] == st)]
            for st in ["断货风险", "库存偏低", "库龄风险", "积压", "滞销/无销量", "健康"]] + [
            ["总可售", summary["total_available"], ""], ["总在途", summary["total_inbound"], ""],
            ["总冗余件数", summary["total_excess_units"], ""], ["总库龄件数", summary["total_aged_units"], ""],
            ["预估长期仓储费", summary["est_ltsf_total"], ""], ["平均 IPI 预估", summary["avg_ipi_est"], ""],
        ], "formats": {2: C.FMT_1}, "widths": [16, 12, 56]},
        {"name": "02-SKU健康明细", "headers": ["SKU", "产品", "可售", "在途", "日均销量", "可售天数FOS", "含在途天数", "断货日期",
                                         "冗余件数", "库龄件数", "库龄占比", "预估长期仓储费", "资金占用", "IPI预估", "IPI等级", "状态"],
         "rows": detail_rows, "formats": {3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_1,
                                          9: C.FMT_1, 10: C.FMT_1, 11: C.FMT_PCT, 12: C.FMT_MONEY, 13: C.FMT_MONEY,
                                          14: C.FMT_1},
         "widths": [12, 22, 8, 7, 8, 9, 9, 11, 8, 8, 8, 11, 10, 8, 6, 11]},
        {"name": "03-库龄风险", "headers": ["SKU", "可售", "181-270天", "271-365天", "365天+", "库龄合计", "库龄占比", "预估长期仓储费"],
         "rows": aged_rows, "formats": {2: C.FMT_1, 3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_PCT, 8: C.FMT_MONEY},
         "widths": [12, 8, 10, 10, 9, 9, 9, 13]},
        {"name": "04-动作清单", "headers": ["序号", "优先级", "SKU", "状态", "可售天数", "冗余件数", "预估长期仓储费", "动作"],
         "rows": action_rows, "formats": {5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_MONEY}, "widths": [5, 7, 12, 11, 9, 9, 12, 50]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["参数", f"目标可售天数 {args.target_days:g}；默认交期 {args.lead_time:g} 天；库龄仓储费估算 271–365 天 {args.ltsf_271_rate}/件/月，365+ {args.ltsf_365_rate}/件/月"],
            ["自动化程度", "上传分析：只输出健康判断与动作建议"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 80]},
    ]

    md = ["# FBA 库存健康分析", "",
          f"**一句话结论**：{len(skus)} 个 SKU：断货风险 {summary['stockout_risk_count']}、偏低 {summary['low_count']}、"
          f"库龄风险 {summary['aged_risk_count']}、积压 {summary['overstock_count']}、滞销 {summary['slow_count']}、健康 {summary['healthy_count']}；"
          f"总库龄件数 {C.fmt_num(summary['total_aged_units'], 0)}，预估长期仓储费 {C.fmt_money(summary['est_ltsf_total'])}；"
          f"最优先：{summary['top_priority']}（{summary['top_status']}）。", "",
          "## SKU 健康明细", ""]
    md += C.md_table(["SKU", "可售", "日均", "FOS", "含在途", "冗余", "库龄", "预估仓储费", "IPI", "状态"],
                     [[s["sku"], C.fmt_num(s["fba_available"], 0), C.fmt_num(s["daily_sales"], 2), C.fmt_num(s["fos_days"], 1),
                       C.fmt_num(s["fos_with_inbound_days"], 1), C.fmt_num(s["excess_units"], 0), C.fmt_num(s["aged_units"], 0),
                       C.fmt_money(s["ltsf_est"]), C.fmt_num(s["ipi_est"], 1), s["status"]] for s in skus],
                     ["l", "r", "r", "r", "r", "r", "r", "r", "r", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 断货风险 SKU 接 `amazon-replenishment` 紧急补货；积压/滞销 SKU 接 `amazon-excess-inventory` 清货方案。"]

    C.write_outputs(args.outdir, "fba_health", sheets, payload, md, title="FBA 库存健康分析")
    print(f"FBA health: {len(skus)} skus statuses={status_counts} ltsf={summary['est_ltsf_total']:.2f} avg_ipi={summary['avg_ipi_est']}")
    print("Wrote:", os.path.join(args.outdir, "fba_health.xlsx"), "| fba_health.md | fba_health.json")


if __name__ == "__main__":
    main()
