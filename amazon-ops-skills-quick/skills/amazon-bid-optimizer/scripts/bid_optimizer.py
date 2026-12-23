#!/usr/bin/env python3
"""Amazon bid & budget optimizer (竞价与预算优化).

Usage:
    python3 bid_optimizer.py --input keywords.csv --outdir out --target-acos 0.20
    python3 bid_optimizer.py --input keywords.csv --profit-json profit_model.json --outdir out
    python3 bid_optimizer.py --input keywords.csv --inspect

Input (keyword/target level): campaign, ad_group, keyword/target, match_type,
impressions, clicks, orders, sales, spend, current_bid, price/AOV, daily_budget,
sample_days, sku (optional).

Outputs: bid_optimizer.xlsx, bid_optimizer.json, bid_optimizer_report.md
"""

import argparse
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "campaign": ["广告活动名称", "campaign", "campaign_name", "活动", "广告活动"],
    "ad_group": ["广告组名称", "ad_group", "adgroup", "广告组"],
    "keyword": ["关键词", "投放", "keyword", "targeting", "target", "target_word", "词"],
    "match_type": ["匹配类型", "match_type", "match", "匹配方式", "match type"],
    "impressions": ["曝光量", "展示量", "impressions", "imp", "曝光"],
    "clicks": ["点击量", "clicks", "click", "点击"],
    "orders": ["订单量", "订单数", "orders", "order", "订单"],
    "sales": ["销售额", "sales", "7天总销售额", "广告销售额", "销售"],
    "spend": ["花费", "spend", "广告花费", "cost", "广告费"],
    "current_bid": ["当前竞价", "current_bid", "竞价", "bid", "出价", "当前出价"],
    "suggested_bid": ["建议竞价", "suggested_bid", "建议出价", "amazon_suggested_bid"],
    "price": ["售价", "price", "客单价", "aov", "平均售价"],
    "target_acos": ["目标acos", "target_acos", "目标acos比例"],
    "cvr": ["转化率", "cvr", "conversion_rate"],
    "status": ["状态", "status", "投放状态"],
    "daily_budget": ["日预算", "daily_budget", "预算", "budget", "活动预算"],
    "sample_days": ["天数", "sample_days", "样本天数", "统计天数", "days"],
    "sku": ["sku", "SKU", "msku", "MSKU"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--profit-json", default="", help="profit_model.json to map sku -> target_acos")
    ap.add_argument("--min-clicks", type=int, default=10)
    ap.add_argument("--waste-aov-multiple", type=float, default=1.5)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:14s} -> {v}")
        return
    if not col["clicks"] or not col["spend"]:
        raise SystemExit("Need clicks and spend columns. Run --inspect.")

    # optional profit mapping: sku -> target_acos
    profit_map = {}
    if args.profit_json:
        with open(args.profit_json, encoding="utf-8") as fh:
            pj = json.load(fh)
        for p in pj.get("products", []):
            if p.get("sku") and p.get("target_acos") is not None:
                profit_map[str(p["sku"]).strip().lower()] = float(p["target_acos"])

    items = []
    for i, r in enumerate(rows, start=2):
        kw = str(C.col(r, col["keyword"], "")).strip() or f"row{i}"
        campaign = str(C.col(r, col["campaign"], "")).strip()
        ad_group = str(C.col(r, col["ad_group"], "")).strip()
        match_type = str(C.col(r, col["match_type"], "")).strip()
        sku = str(C.col(r, col["sku"], "")).strip()
        clicks = C.to_num(C.col(r, col["clicks"], 0))
        impressions = C.to_num(C.col(r, col["impressions"], 0)) if col["impressions"] else 0
        orders = C.to_num(C.col(r, col["orders"], 0)) if col["orders"] else 0
        sales = C.to_num(C.col(r, col["sales"], 0)) if col["sales"] else 0
        spend = C.to_num(C.col(r, col["spend"], 0))
        current_bid = C.to_num(C.col(r, col["current_bid"], None), None) if col["current_bid"] else None
        price = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        row_target = C.to_rate(C.col(r, col["target_acos"], 0), 0) if col["target_acos"] else 0
        if row_target and row_target > 0:
            target_acos = row_target
        elif sku and sku.lower() in profit_map:
            target_acos = profit_map[sku.lower()]
        else:
            target_acos = args.target_acos
        cvr = C.safe_div(orders, clicks)
        cpc = C.safe_div(spend, clicks)
        acos = C.safe_div(spend, sales) if sales > 0 else None
        aov = price if price else (C.safe_div(sales, orders) if orders > 0 else None)
        roas = C.safe_div(sales, spend)
        if col["suggested_bid"]:
            amazon_bid = C.to_num(C.col(r, col["suggested_bid"], None), None)
        else:
            amazon_bid = None

        target_cpc_conv = target_acos * aov * cvr if (aov and cvr is not None) else None
        target_cpc_ratio = cpc * target_acos / acos if (cpc and acos and acos > 0) else None
        target_cpc = target_cpc_conv if target_cpc_conv is not None else target_cpc_ratio

        waste_cutoff = (aov or 0) * args.waste_aov_multiple if aov else None
        action = ""
        suggested = None
        reason = ""
        if clicks < args.min_clicks:
            action = "观察（样本不足）"
            suggested = current_bid if current_bid is not None else target_cpc
            reason = f"点击 {int(clicks)} < {args.min_clicks}，样本不足，先不动"
        elif orders == 0:
            if waste_cutoff and spend >= waste_cutoff:
                action = "降价/暂停/否定候选"
                base = current_bid if current_bid is not None else target_cpc
                suggested = base * 0.7 if base else None
                reason = f"0 单且花费 {spend:.2f} ≥ {args.waste_aov_multiple}×AOV（{waste_cutoff:.2f}）"
            else:
                action = "降价 10%"
                base = current_bid if current_bid is not None else target_cpc
                suggested = base * 0.9 if base else None
                reason = "0 单但花费未达浪费线，小幅降价控制风险"
        else:
            if acos is not None and acos > target_acos * 1.5:
                action = "降价 15-20%"
                base = current_bid if current_bid is not None else target_cpc
                if base is None:
                    suggested = target_cpc
                elif target_cpc is not None:
                    suggested = min(base * 0.8, target_cpc)
                else:
                    suggested = base * 0.8
                reason = f"ACOS {C.fmt_pct(acos)} > 1.5×目标 {C.fmt_pct(target_acos)}"
            elif acos is not None and acos > target_acos * 1.1:
                action = "降价 10%"
                base = current_bid if current_bid is not None else target_cpc
                suggested = base * 0.9 if base else target_cpc
                reason = f"ACOS {C.fmt_pct(acos)} 高于目标 {C.fmt_pct(target_acos)}"
            elif acos is not None and acos < target_acos * 0.7:
                action = "加价 10-15%"
                base = current_bid if current_bid is not None else target_cpc
                if base is None:
                    suggested = target_cpc
                else:
                    suggested = max(base * 1.12, target_cpc) if target_cpc is not None else base * 1.12
                reason = f"ACOS {C.fmt_pct(acos)} < 0.7×目标 {C.fmt_pct(target_acos)}，可放量"
            else:
                action = "维持"
                suggested = current_bid if current_bid is not None else target_cpc
                reason = f"ACOS {C.fmt_pct(acos)} 在目标附近"

        # cap change per cycle at ±25%
        if suggested is not None and current_bid is not None and current_bid > 0:
            suggested = max(current_bid * 0.75, min(current_bid * 1.25, suggested))
        if suggested is not None:
            suggested = round(suggested, 2)
        change_pct = (suggested - current_bid) / current_bid if (suggested is not None and current_bid) else None

        if clicks >= 30 and orders >= 3:
            confidence = "高"
        elif clicks >= 10 and orders >= 1:
            confidence = "中"
        else:
            confidence = "低"

        items.append({
            "campaign": campaign, "ad_group": ad_group, "keyword": kw, "match_type": match_type, "sku": sku,
            "impressions": int(impressions), "clicks": int(clicks), "orders": int(orders), "sales": round(sales, 2),
            "spend": round(spend, 2), "ctr": C.safe_div(clicks, impressions) if impressions else None,
            "cpc": round(cpc, 3) if cpc else None, "cvr": cvr, "acos": acos, "roas": roas, "aov": aov,
            "current_bid": current_bid, "amazon_suggested_bid": amazon_bid,
            "target_acos": target_acos, "target_cpc_conv": round(target_cpc_conv, 3) if target_cpc_conv is not None else None,
            "target_cpc_ratio": round(target_cpc_ratio, 3) if target_cpc_ratio is not None else None,
            "target_cpc": round(target_cpc, 3) if target_cpc is not None else None,
            "action": action, "suggested_bid": suggested, "change_pct": change_pct,
            "confidence": confidence, "reason": reason,
            "status": str(C.col(r, col["status"], "")).strip() if col["status"] else "",
            "daily_budget": C.to_num(C.col(r, col["daily_budget"], 0), None) if col["daily_budget"] else None,
            "sample_days": C.to_num(C.col(r, col["sample_days"], 0), None) if col["sample_days"] else None,
        })

    # campaign budget recommendations
    campaigns = defaultdict(lambda: {"spend": 0.0, "sales": 0.0, "orders": 0.0, "clicks": 0.0,
                                     "daily_budget": None, "days": None, "rows": 0})
    for x in items:
        c = campaigns[x["campaign"] or "(未填活动)"]
        c["spend"] += x["spend"]
        c["sales"] += x["sales"]
        c["orders"] += x["orders"]
        c["clicks"] += x["clicks"]
        c["rows"] += 1
        if x["daily_budget"]:
            c["daily_budget"] = x["daily_budget"]
        if x["sample_days"]:
            c["days"] = max(c["days"] or 0, x["sample_days"])
    budget_rows = []
    for name, c in campaigns.items():
        if not name or name == "(未填活动)":
            continue
        acos = C.safe_div(c["spend"], c["sales"]) if c["sales"] > 0 else None
        days = c["days"] or 0
        avg_daily = c["spend"] / days if days > 0 else None
        util = (avg_daily / c["daily_budget"]) if (avg_daily is not None and c["daily_budget"]) else None
        target = args.target_acos
        if acos is None:
            action, new_budget = "无成交，先查相关性/否词", c["daily_budget"]
        elif acos > target * 1.5:
            action, new_budget = "降预算 20% 或先降竞价", (c["daily_budget"] * 0.8 if c["daily_budget"] else None)
        elif acos <= target and util is not None and util >= 0.85:
            action, new_budget = "加预算 20%-30%", (c["daily_budget"] * 1.25 if c["daily_budget"] else None)
        elif util is not None and util < 0.5:
            action, new_budget = "预算未用完：先查曝光/竞价/Listing", c["daily_budget"]
        else:
            action, new_budget = "维持", c["daily_budget"]
        budget_rows.append({
            "campaign": name, "rows": c["rows"], "spend": round(c["spend"], 2), "sales": round(c["sales"], 2),
            "orders": int(c["orders"]), "clicks": int(c["clicks"]), "acos": acos,
            "avg_daily_spend": round(avg_daily, 2) if avg_daily is not None else None,
            "daily_budget": c["daily_budget"], "utilization": util,
            "action": action, "suggested_daily_budget": round(new_budget, 2) if new_budget else None,
        })
    budget_rows.sort(key=lambda x: -(x["spend"] or 0))

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    summary = {
        "keyword_count": len(items),
        "actions": {a: sum(1 for x in items if x["action"] == a) for a in sorted({x["action"] for x in items})},
        "total_spend": round(sum(x["spend"] for x in items), 2),
        "total_sales": round(sum(x["sales"] for x in items), 2),
        "target_acos": args.target_acos,
    }
    C.write_json(os.path.join(outdir, "bid_optimizer.json"), {"summary": summary, "keywords": items, "campaign_budget": budget_rows})

    kw_headers = ["活动", "广告组", "关键词/投放", "匹配", "曝光", "点击", "订单", "销售额", "花费", "CTR", "CPC", "CVR", "ACOS",
                  "当前竞价", "目标ACOS", "目标CPC(公式)", "建议竞价", "调整幅度", "动作", "置信度", "原因"]
    kw_rows = [[x["campaign"], x["ad_group"], x["keyword"], x["match_type"], x["impressions"], x["clicks"], x["orders"],
                x["sales"], x["spend"], x["ctr"], x["cpc"], x["cvr"], x["acos"], x["current_bid"], x["target_acos"],
                x["target_cpc"], x["suggested_bid"], x["change_pct"], x["action"], x["confidence"], x["reason"]] for x in items]
    budget_headers = ["活动", "行数", "花费", "销售额", "订单", "点击", "ACOS", "日均花费", "日预算", "预算使用率", "建议", "建议日预算"]
    budget_rows_out = [[b["campaign"], b["rows"], b["spend"], b["sales"], b["orders"], b["clicks"], b["acos"],
                        b["avg_daily_spend"], b["daily_budget"], b["utilization"], b["action"], b["suggested_daily_budget"]]
                       for b in budget_rows]
    sheets = [
        {"name": "01-竞价建议", "headers": kw_headers, "rows": kw_rows,
         "formats": {5: C.FMT_INT, 6: C.FMT_INT, 7: C.FMT_INT, 8: C.FMT_MONEY, 9: C.FMT_MONEY, 10: C.FMT_PCT, 11: C.FMT_MONEY,
                     12: C.FMT_PCT, 13: C.FMT_PCT, 14: C.FMT_MONEY, 15: C.FMT_PCT, 16: C.FMT_MONEY, 17: C.FMT_MONEY, 18: C.FMT_PCT},
         "widths": [28, 18, 26, 9, 8, 7, 7, 9, 8, 7, 7, 7, 7, 8, 8, 9, 9, 8, 16, 7, 34]},
        {"name": "02-活动预算建议", "headers": budget_headers, "rows": budget_rows_out,
         "formats": {2: C.FMT_INT, 3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_INT, 6: C.FMT_INT, 7: C.FMT_PCT, 8: C.FMT_MONEY,
                     9: C.FMT_MONEY, 10: C.FMT_PCT, 12: C.FMT_MONEY}},
        {"name": "03-说明", "headers": ["项目", "说明"], "rows": [
            ["目标 CPC 公式", "目标 ACOS × AOV × CVR（订单/点击）；缺失时用 CPC × 目标ACOS ÷ 实际ACOS 兜底"],
            ["动作规则", "点击<10 观察；0单且花费≥1.5×AOV → 降价/暂停/否定候选；ACOS>1.5×目标 → 降价15-20%；1.1-1.5×目标 → 降价10%；<0.7×目标 → 加价10-15%；其余维持"],
            ["单次调整上限", "相对当前竞价 ±25%，避免一次调过头；7 天后复盘"],
            ["预算规则", "ACOS>1.5×目标 → 降预算20%；ACOS≤目标且预算使用率≥85% → 加预算20-30%；使用率<50% → 先查曝光/竞价；其余维持"],
            ["自动化程度", "上传分析：只输出建议，不自动改后台竞价/预算"],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "bid_optimizer.xlsx"), sheets, title="竞价与预算优化建议")

    lines = ["# 竞价与预算优化简报（老板版）", "",
             f"- 关键词/投放：{summary['keyword_count']}；建议动作分布：{summary['actions']}",
             f"- 总花费 {summary['total_spend']:.2f}，总销售额 {summary['total_sales']:.2f}，目标 ACOS {C.fmt_pct(args.target_acos)}",
             "", "| 关键词/投放 | 点击 | 订单 | 销售额 | 花费 | ACOS | 当前竞价 | 建议竞价 | 动作 | 原因 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    for x in sorted(items, key=lambda z: -(z["spend"] or 0))[:15]:
        lines.append(f"| {x['keyword']} | {x['clicks']} | {x['orders']} | {x['sales']:.2f} | {x['spend']:.2f} | "
                     f"{C.fmt_pct(x['acos'])} | {x['current_bid'] if x['current_bid'] is not None else '—'} | "
                     f"{x['suggested_bid'] if x['suggested_bid'] is not None else '—'} | {x['action']} | {x['reason']} |")
    if budget_rows:
        lines += ["", "## 活动预算", "", "| 活动 | 花费 | 销售额 | ACOS | 日均花费 | 日预算 | 使用率 | 建议 |", "|---|---:|---:|---:|---:|---:|---:|---|"]
        for b in budget_rows:
            lines.append(f"| {b['campaign']} | {b['spend']:.2f} | {b['sales']:.2f} | {C.fmt_pct(b['acos'])} | "
                         f"{b['avg_daily_spend'] if b['avg_daily_spend'] is not None else '—'} | {b['daily_budget'] if b['daily_budget'] else '—'} | "
                         f"{C.fmt_pct(b['utilization'])} | {b['action']} |")
    lines += ["", "> 单次调整上限 ±25%，7 天后复盘；曝光跌 >20% 回调一半。"]
    C.write_text(os.path.join(outdir, "bid_optimizer_report.md"), "\n".join(lines))

    print(f"Keywords: {len(items)}  Actions: {summary['actions']}")
    for x in items:
        print(f"  {x['keyword'][:30]:30s} ACOS {C.fmt_pct(x['acos']):>6s} target {C.fmt_pct(x['target_acos'])} "
              f"targetCPC {x['target_cpc']} cur {x['current_bid']} -> {x['suggested_bid']} {x['action']}")
    print("Wrote:", os.path.join(outdir, "bid_optimizer.xlsx"), "| bid_optimizer_report.md | bid_optimizer.json")


if __name__ == "__main__":
    main()
