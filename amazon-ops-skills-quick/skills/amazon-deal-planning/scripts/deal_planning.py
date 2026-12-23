#!/usr/bin/env python3
"""Big-deal / event planning (大促运营策划).

Usage:
    python3 deal_planning.py --input deals.csv --event-date 2026-07-15 --outdir out
    python3 deal_planning.py --input deals.csv --event-date 2026-07-15 --inspect

Outputs: deal_planning.xlsx, deal_planning.json, deal_planning.md
"""
import argparse
import datetime as dt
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
    "baseline_daily_units": ["baseline_daily_units", "平时日均销量", "基准日销", "日均销量"],
    "deal_price": ["deal_price", "活动价", "秒杀价", "大促价", "促销价"],
    "discount_rate": ["discount_rate", "折扣率", "折扣力度", "折扣"],
    "deal_type": ["deal_type", "活动类型", "促销类型", "大促类型"],
    "deal_days": ["deal_days", "活动天数", "天数"],
    "deal_fee": ["deal_fee", "活动费用", "报名费", "活动费"],
    "ad_budget_pre": ["ad_budget_pre", "预热期广告预算", "预热广告预算"],
    "ad_budget_deal": ["ad_budget_deal", "活动期广告预算", "活动广告预算"],
    "inventory_available": ["inventory_available", "现有库存", "可售库存", "库存", "fba_available"],
    "lead_time_days": ["lead_time_days", "交期", "交期天数", "生产周期"],
    "unit_lift": ["unit_lift", "销量倍数", "预估增量", "预计提升"],
    "target_acos": ["target_acos", "目标acos", "目标acos比例"],
}

REFERRAL_MIN = 0.30
DEFAULT_LIFT = {"秒杀": 4.0, "ld": 4.0, "deal": 3.0, "大促": 3.0, "prime": 3.5, "专享": 3.5, "coupon": 2.0, "优惠券": 2.0}


def default_lift(deal_type):
    t = str(deal_type or "").lower()
    for k, v in DEFAULT_LIFT.items():
        if k in t:
            return v
    return 3.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--event-date", required=True, help="大促开始日期 YYYY-MM-DD")
    ap.add_argument("--prep-days", type=int, default=30)
    ap.add_argument("--safety-factor", type=float, default=1.2)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--today", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    event = C.parse_date(args.event_date)
    if not event:
        raise SystemExit("Invalid --event-date (need YYYY-MM-DD).")
    today = C.parse_date(args.today) if args.today else dt.date.today()
    if not col["price"] or not col["cogs"] or not col["baseline_daily_units"]:
        raise SystemExit("Need price, cogs and baseline_daily_units columns. Run --inspect.")

    warnings = []
    skus = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip()
        price = C.to_num(C.col(r, col["price"], None), None)
        cogs = C.to_num(C.col(r, col["cogs"], None), None)
        base_units = C.to_num(C.col(r, col["baseline_daily_units"], None), None)
        if not sku or price is None or price <= 0 or cogs is None or base_units is None:
            continue
        freight = C.to_num(C.col(r, col["freight"], 0), 0) if col["freight"] else 0
        packaging = C.to_num(C.col(r, col["packaging"], 0), 0) if col["packaging"] else 0
        fba = C.to_num(C.col(r, col["fba_fee"], 0), 0) if col["fba_fee"] else 0
        rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        deal_type = str(C.col(r, col["deal_type"], "Deal")).strip() or "Deal"
        deal_days = C.to_num(C.col(r, col["deal_days"], 2), 2) if col["deal_days"] else 2.0
        deal_days = max(1.0, deal_days)
        deal_price_in = C.to_num(C.col(r, col["deal_price"], None), None) if col["deal_price"] else None
        disc = C.to_rate(C.col(r, col["discount_rate"], 0.15), 0.15) if col["discount_rate"] else 0.15
        if deal_price_in is not None and deal_price_in > 0:
            deal_price = deal_price_in
        else:
            deal_price = price * (1 - disc)
        disc_eff = (price - deal_price) / price if price > 0 else 0.0
        fee = C.to_num(C.col(r, col["deal_fee"], 0), 0) if col["deal_fee"] else 0
        ad_pre = C.to_num(C.col(r, col["ad_budget_pre"], 0), 0) if col["ad_budget_pre"] else 0
        ad_deal = C.to_num(C.col(r, col["ad_budget_deal"], 0), 0) if col["ad_budget_deal"] else 0
        inv = C.to_num(C.col(r, col["inventory_available"], 0), 0) if col["inventory_available"] else 0
        lead = C.to_num(C.col(r, col["lead_time_days"], 45), 45) if col["lead_time_days"] else 45
        lift_in = C.to_num(C.col(r, col["unit_lift"], None), None) if col["unit_lift"] else None
        lift = lift_in if lift_in is not None else default_lift(deal_type)
        target_acos = C.to_rate(C.col(r, col["target_acos"], 0.20), 0.20) if col["target_acos"] else 0.20

        cost = cogs + freight + packaging + fba
        normal_unit_profit = price - max(price * rate, REFERRAL_MIN) - cost
        deal_unit_profit = deal_price - max(deal_price * rate, REFERRAL_MIN) - cost
        forecast_units = base_units * lift * deal_days
        need_stock = forecast_units * args.safety_factor
        gap = max(0.0, need_stock - inv)
        latest_order = event - dt.timedelta(days=int(round(lead)))
        prep_order = event - dt.timedelta(days=args.prep_days)
        deal_profit_before_ad = forecast_units * deal_unit_profit - fee
        deal_profit = deal_profit_before_ad - ad_deal
        baseline_profit = base_units * deal_days * normal_unit_profit
        delta = deal_profit - baseline_profit
        be_acos = deal_unit_profit / deal_price if deal_price > 0 else None
        skus.append({
            "sku": sku, "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "deal_type": deal_type, "price": price, "deal_price": round(deal_price, 2),
            "discount_rate": round(disc_eff, 4), "deal_days": deal_days, "lift": lift,
            "unit_profit_normal": round(normal_unit_profit, 4), "unit_profit_deal": round(deal_unit_profit, 4),
            "forecast_units": round(forecast_units, 1), "need_stock": round(need_stock, 1),
            "inventory_available": inv, "stock_gap": round(gap, 1),
            "post_deal_excess": round(max(0.0, inv - forecast_units), 1),
            "latest_order_date": latest_order.isoformat(), "prep_order_date": prep_order.isoformat(),
            "deal_fee": fee, "ad_budget_pre": ad_pre, "ad_budget_deal": ad_deal,
            "deal_profit_before_ad": round(deal_profit_before_ad, 2),
            "deal_profit": round(deal_profit, 2), "baseline_profit": round(baseline_profit, 2),
            "profit_delta": round(delta, 2),
            "break_even_acos": round(be_acos, 4) if be_acos is not None else None,
            "target_acos": target_acos,
            "deal_daily_ad_budget": round(ad_deal / deal_days, 2),
            "deal_revenue": round(forecast_units * deal_price, 2),
        })
    if not skus:
        raise SystemExit("No valid SKU rows.")

    # timeline
    offsets = [
        (-args.prep_days, "备货下单；确认活动报名资格与价格规则"),
        (-21, "头程发出；确认 FBA 入仓时效"),
        (-14, "活动报名截止；Listing/图片/A+ 检查；库存到仓确认"),
        (-7, "价格/优惠券核对；广告预热预算生效；否词清理"),
        (-3, "库存盘点；竞价预热上调 10–20%"),
        (-1, "价格/优惠券生效检查；广告预算/库存确认"),
        (0, "活动开始：每小时监控销量/预算/库存/Buy Box"),
        (1, "中期调整：加预算/提竞价/补库存"),
        (3, "复盘：销量/ACOS/利润/退货，接 amazon-periodic-report"),
    ]
    timeline = []
    for off, action in offsets:
        d = event + dt.timedelta(days=off)
        timeline.append({"day": f"T{off:+d}" if off else "T0", "date": d.isoformat(), "action": action,
                         "status": "已过期" if d < today else ("进行中" if d == today else "待执行")})

    risks = []
    for s in skus:
        if s["stock_gap"] > 0:
            sev = "P0" if C.parse_date(s["latest_order_date"]) <= today else "P1"
            risks.append({"priority": sev, "sku": s["sku"], "risk": "备货缺口",
                          "detail": f"需要 {s['need_stock']:.0f} 件，现有 {s['inventory_available']:.0f}，缺口 {s['stock_gap']:.0f}",
                          "action": f"建议下单日 {s['prep_order_date']}，最晚下单日 {s['latest_order_date']}"})
        if C.parse_date(s["latest_order_date"]) <= today and s["stock_gap"] > 0:
            risks.append({"priority": "P0", "sku": s["sku"], "risk": "最晚下单日已到/已过",
                          "detail": f"最晚下单日 {s['latest_order_date']} ≤ 今天 {today.isoformat()}",
                          "action": "改空运/减量参加/改报其他活动"})
        if s["unit_profit_deal"] <= 0:
            risks.append({"priority": "P1", "sku": s["sku"], "risk": "活动价单件亏损",
                          "detail": f"活动价 {s['deal_price']} 单件利润 {s['unit_profit_deal']}",
                          "action": "重谈折扣或取消该 SKU 活动"})
        if s["profit_delta"] < 0:
            risks.append({"priority": "P1", "sku": s["sku"], "risk": "活动利润低于平时",
                          "detail": f"利润变化 {s['profit_delta']:.2f}",
                          "action": "核对销量倍数/折扣/费用假设，不划算则调整"})
        if s["post_deal_excess"] > s["forecast_units"]:
            risks.append({"priority": "P2", "sku": s["sku"], "risk": "大促后积压",
                          "detail": f"活动后预计剩余 {s['post_deal_excess']:.0f} 件",
                          "action": "提前设计大促后清仓/价格回归方案"})
        if s["target_acos"] and s["break_even_acos"] is not None and s["target_acos"] > s["break_even_acos"]:
            risks.append({"priority": "P2", "sku": s["sku"], "risk": "目标 ACOS 高于盈亏平衡",
                          "detail": f"目标 {s['target_acos']:.0%} > 盈亏平衡 {s['break_even_acos']:.1%}",
                          "action": "活动期控制广告 ACOS 在盈亏平衡以内"})
    if not risks:
        risks.append({"priority": "—", "sku": "ALL", "risk": "无主要风险", "detail": "备货、利润与时间节点均通过检查", "action": "按计划执行"})

    total_gap = sum(s["stock_gap"] for s in skus)
    summary = {
        "sku_count": len(skus), "event_date": event.isoformat(),
        "prep_order_date": (event - dt.timedelta(days=args.prep_days)).isoformat(),
        "latest_order_date": min(s["latest_order_date"] for s in skus),
        "total_forecast_units": round(sum(s["forecast_units"] for s in skus), 1),
        "total_forecast_revenue": round(sum(s["deal_revenue"] for s in skus), 2),
        "total_stock_gap": round(total_gap, 1),
        "skus_with_gap": [s["sku"] for s in skus if s["stock_gap"] > 0],
        "total_deal_profit": round(sum(s["deal_profit"] for s in skus), 2),
        "total_baseline_profit": round(sum(s["baseline_profit"] for s in skus), 2),
        "total_profit_delta": round(sum(s["profit_delta"] for s in skus), 2),
        "total_ad_budget": round(sum(s["ad_budget_pre"] + s["ad_budget_deal"] for s in skus), 2),
        "risk_count": len([r for r in risks if r["priority"] != "—"]),
        "p0_count": len([r for r in risks if r["priority"] == "P0"]),
        "warnings": warnings,
    }
    payload = {"summary": summary, "skus": skus, "timeline": timeline, "risks": risks}

    sku_rows = [[s["sku"], s["product_name"], s["deal_type"], s["price"], s["deal_price"], s["discount_rate"],
                 s["deal_days"], s["forecast_units"], s["need_stock"], s["inventory_available"], s["stock_gap"],
                 s["latest_order_date"], s["unit_profit_deal"], s["deal_profit"], s["profit_delta"]] for s in skus]
    ad_rows = [[s["sku"], s["deal_type"], s["ad_budget_pre"], s["ad_budget_deal"], s["deal_daily_ad_budget"],
                s["target_acos"], s["break_even_acos"]] for s in skus]

    sheets = [
        {"name": "01-作战时间表", "headers": ["节点", "日期", "状态", "动作"], "rows": [[t["day"], t["date"], t["status"], t["action"]] for t in timeline],
         "widths": [7, 11, 8, 70]},
        {"name": "02-SKU备货与活动盈亏", "headers": ["SKU", "产品", "活动类型", "平时价", "活动价", "折扣", "天数", "预估销量",
                                            "建议备货", "现有库存", "备货缺口", "最晚下单日", "活动单件利润", "活动利润", "利润变化"],
         "rows": sku_rows, "formats": {4: C.FMT_2, 5: C.FMT_2, 6: C.FMT_PCT, 8: C.FMT_1, 9: C.FMT_1, 10: C.FMT_1, 11: C.FMT_1,
                                       13: C.FMT_2, 14: C.FMT_MONEY, 15: C.FMT_MONEY},
         "widths": [12, 22, 10, 8, 8, 7, 5, 9, 9, 9, 9, 11, 11, 11, 11]},
        {"name": "03-广告预算与出价", "headers": ["SKU", "活动类型", "预热期广告预算", "活动期广告预算", "活动期日均预算", "目标ACOS", "盈亏平衡ACOS"],
         "rows": ad_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_PCT, 7: C.FMT_PCT},
         "widths": [12, 10, 13, 13, 13, 9, 11]},
        {"name": "04-风险清单", "headers": ["优先级", "SKU", "风险", "详情", "应对"], "rows": [[r["priority"], r["sku"], r["risk"], r["detail"], r["action"]] for r in risks],
         "widths": [7, 12, 16, 40, 40]},
        {"name": "05-监控指标", "headers": ["指标", "频率", "预警线", "动作"],
         "rows": [["活动期每小时销量", "每 1–2 小时", "低于日均目标 50%", "查广告预算/Buy Box/价格"],
                  ["广告预算使用率", "每 2–4 小时", "> 90%", "加预算或提价控速"],
                  ["ACOS", "每日", "> 盈亏平衡 ACOS", "降竞价/否词"],
                  ["库存可售天数", "每日", "< 活动剩余天数", "控速/补空运"],
                  ["Buy Box 拥有率", "每日", "< 90%", "查跟卖/价格"],
                  ["退款/差评", "每日", "退款率 > 5%", "查质量与描述"]], "widths": [18, 12, 22, 40]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["大促日期", event.isoformat()],
            ["安全系数", f"建议备货 = 预估销量 × {args.safety_factor:g}"],
            ["自动化程度", "上传分析：只输出作战计划，不报名活动/不改价/不下单"],
        ], "widths": [16, 70]},
    ]

    md = ["# 大促运营作战计划", "",
          f"**一句话结论**：大促日 {summary['event_date']}，共 {summary['sku_count']} 个 SKU；预估销量 {C.fmt_num(summary['total_forecast_units'], 0)} 件、"
          f"活动销售额 {C.fmt_money(summary['total_forecast_revenue'])}；备货缺口合计 {C.fmt_num(summary['total_stock_gap'], 0)} 件"
          + (f"（{('、'.join(summary['skus_with_gap']))}）" if summary["skus_with_gap"] else "") +
          f"；最晚下单日 {summary['latest_order_date']}；利润变化 {C.fmt_money(summary['total_profit_delta'])}。", "",
          "## 倒排时间表", ""]
    md += C.md_table(["节点", "日期", "状态", "动作"], [[t["day"], t["date"], t["status"], t["action"]] for t in timeline],
                     ["l", "l", "l", "l"])
    md += ["", "## SKU 备货与盈亏", ""]
    md += C.md_table(["SKU", "活动价", "折扣", "预估销量", "建议备货", "缺口", "最晚下单日", "活动利润", "利润变化"],
                     [[s["sku"], C.fmt_money(s["deal_price"]), C.fmt_pct(s["discount_rate"]), C.fmt_num(s["forecast_units"], 0),
                       C.fmt_num(s["need_stock"], 0), C.fmt_num(s["stock_gap"], 0), s["latest_order_date"],
                       C.fmt_money(s["deal_profit"]), C.fmt_money(s["profit_delta"])] for s in skus],
                     ["l", "r", "r", "r", "r", "r", "l", "r", "r"])
    md += ["", "## 风险清单", ""]
    md += C.md_table(["优先级", "SKU", "风险", "应对"], [[r["priority"], r["sku"], r["risk"], r["action"]] for r in risks],
                     ["l", "l", "l", "l"])
    md += ["", "> 最晚下单日早于今天且仍有缺口的 SKU，请立即决定空运/减量/退出活动。"]

    C.write_outputs(args.outdir, "deal_planning", sheets, payload, md, title="大促运营作战计划")
    print(f"Deal planning: event={summary['event_date']} skus={len(skus)} forecast_units={summary['total_forecast_units']:.0f} gap={summary['total_stock_gap']:.0f} profit_delta={summary['total_profit_delta']:.2f} risks={summary['risk_count']}")
    print("Wrote:", os.path.join(args.outdir, "deal_planning.xlsx"), "| deal_planning.md | deal_planning.json")


if __name__ == "__main__":
    main()
