#!/usr/bin/env python3
"""New product launch review (新品推广复盘).

Usage:
    python3 launch_review.py --input daily.csv --launch-date 2026-09-01 --target-daily-units 15 --target-acos 0.25 --outdir out
    python3 launch_review.py --input daily.csv --inspect

Outputs: launch_review.xlsx, launch_review.json, launch_review.md
"""
import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "date": ["date", "日期", "统计日期"],
    "asin": ["asin", "ASIN"],
    "sku": ["sku", "SKU"],
    "sessions": ["sessions", "会话数", "会话", "买家访问次数"],
    "orders": ["orders", "订单量", "订单数"],
    "units": ["units", "销量", "销售量", "件数"],
    "sales": ["sales", "销售额", "销售金额", "成交额"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "花费"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售"],
    "ad_orders": ["ad_orders", "广告订单", "广告订单量"],
    "price": ["price", "售价", "价格", "平均售价"],
    "rating": ["rating", "评分", "星级"],
    "reviews": ["reviews", "评论数", "评价数"],
    "fba_available": ["fba_available", "fba库存", "可售库存", "库存", "fba可售"],
    "refund_amount": ["refund_amount", "退款金额", "退货金额"],
}

STAGES = [
    {"name": "冷启动期", "max_day": 14, "unit_ratio": 0.30, "reviews": 5, "rating": 4.0, "acos_mult": 2.0, "natural": 0.0},
    {"name": "爬坡期", "max_day": 30, "unit_ratio": 0.60, "reviews": 15, "rating": 4.2, "acos_mult": 1.5, "natural": 0.10},
    {"name": "放量期", "max_day": 60, "unit_ratio": 0.90, "reviews": 30, "rating": 4.3, "acos_mult": 1.3, "natural": 0.30},
    {"name": "稳定期", "max_day": 90, "unit_ratio": 1.00, "reviews": 50, "rating": 4.4, "acos_mult": 1.0, "natural": 0.40},
    {"name": "成熟观察期", "max_day": 10 ** 9, "unit_ratio": 1.00, "reviews": 80, "rating": 4.4, "acos_mult": 1.0, "natural": 0.40},
]


def status_from_ratio(ratio):
    if ratio is None:
        return "未知"
    if ratio >= 1.0:
        return "达标"
    if ratio >= 0.7:
        return "预警"
    return "未达标"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--launch-date", default="")
    ap.add_argument("--target-daily-units", type=float, default=10.0)
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["date"] or not (col["sales"] or col["units"]):
        raise SystemExit("Need date and (sales or units) columns. Run --inspect.")

    warnings = []
    if not col["ad_orders"]:
        warnings.append("缺少 ad_orders：自然单占比按 广告销售额占比 反推近似或记 —。")
    if not col["reviews"]:
        warnings.append("缺少 reviews：评价数进度无法判断。")
    if not col["rating"]:
        warnings.append("缺少 rating：评分进度无法判断。")

    recs = []
    for r in raw_rows:
        d = C.parse_date(C.col(r, col["date"], None))
        if not d:
            continue
        rec = {"date": d}
        for f in ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders", "refund_amount"):
            rec[f] = C.to_num(C.col(r, col[f], 0), 0) if col[f] else 0.0
        rec["rating"] = C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None
        rec["reviews"] = C.to_num(C.col(r, col["reviews"], None), None) if col["reviews"] else None
        rec["fba_available"] = C.to_num(C.col(r, col["fba_available"], None), None) if col["fba_available"] else None
        rec["price"] = C.to_num(C.col(r, col["price"], None), None) if col["price"] else None
        recs.append(rec)
    if not recs:
        raise SystemExit("No dated rows found.")

    recs.sort(key=lambda x: x["date"])
    dates = sorted({r["date"] for r in recs})
    latest = dates[-1]
    first = dates[0]
    launch_date = (C.parse_date(args.launch_date) if args.launch_date else None) or first
    days = (latest - launch_date).days + 1
    stage = next(s for s in STAGES if days <= s["max_day"])

    def agg(rs):
        out = {f: sum(r[f] for r in rs) for f in ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders", "refund_amount")}
        return out

    total = agg(recs)
    total["cvr"] = C.safe_div(total["orders"], total["sessions"])
    total["aov"] = C.safe_div(total["sales"], total["orders"])
    total["acos"] = C.safe_div(total["ad_spend"], total["ad_sales"]) if total["ad_sales"] > 0 else None
    total["tacos"] = C.safe_div(total["ad_spend"], total["sales"])
    if col["ad_orders"] and total["orders"] > 0:
        natural_share = max(0.0, (total["orders"] - total["ad_orders"]) / total["orders"])
    elif total["sales"] > 0 and col["ad_sales"]:
        natural_share = max(0.0, 1.0 - total["ad_sales"] / total["sales"])
    else:
        natural_share = None
    total["natural_share"] = natural_share
    total["refund_rate"] = C.safe_div(total["refund_amount"], total["sales"])

    # last 7 days avg units
    last7_dates = [d for d in dates if (latest - d).days < 7]
    last7_recs = [r for r in recs if r["date"] in last7_dates]
    last7_units = sum(r["units"] for r in last7_recs)
    last7_daily_units = last7_units / max(1, len(last7_dates))
    prev7_dates = [d for d in dates if 7 <= (latest - d).days < 14]
    prev7_recs = [r for r in recs if r["date"] in prev7_dates]
    prev7_daily_units = (sum(r["units"] for r in prev7_recs) / len(prev7_dates)) if prev7_dates else None
    wow = C.pct_change(last7_daily_units, prev7_daily_units) if prev7_daily_units else None

    ratings = [r["rating"] for r in recs if r["rating"] is not None]
    rating_latest = ratings[-1] if ratings else None
    review_vals = [r["reviews"] for r in recs if r["reviews"] is not None]
    reviews_gained = (max(review_vals) - min(review_vals)) if len(review_vals) >= 2 else (review_vals[0] if review_vals else None)
    inventory_latest = next((r["fba_available"] for r in reversed(recs) if r["fba_available"] is not None), None)
    stock_days = (inventory_latest / last7_daily_units) if (inventory_latest is not None and last7_daily_units > 0) else None

    # KPI checks
    unit_target = args.target_daily_units * stage["unit_ratio"]
    kpi_results = []
    unit_ratio = last7_daily_units / unit_target if unit_target > 0 else None
    kpi_results.append({"metric": "日均单量（近7天）", "actual": round(last7_daily_units, 2), "target": round(unit_target, 2),
                        "ratio": round(unit_ratio, 3) if unit_ratio is not None else None, "status": status_from_ratio(unit_ratio)})
    if total["acos"] is not None:
        acos_limit = args.target_acos * stage["acos_mult"]
        acos_ratio = acos_limit / total["acos"] if total["acos"] > 0 else None
        kpi_results.append({"metric": "ACOS", "actual": round(total["acos"], 4), "target": round(acos_limit, 4),
                            "ratio": round(acos_ratio, 3) if acos_ratio is not None else None,
                            "status": status_from_ratio(acos_ratio)})
    if rating_latest is not None:
        r_target = stage["rating"]
        r_ratio = rating_latest / r_target if r_target > 0 else None
        st = "达标" if rating_latest >= r_target else ("预警" if rating_latest >= r_target - 0.2 else "未达标")
        kpi_results.append({"metric": "评分", "actual": round(rating_latest, 2), "target": r_target, "ratio": round(r_ratio, 3), "status": st})
    if reviews_gained is not None:
        rev_target = stage["reviews"]
        rev_ratio = reviews_gained / rev_target if rev_target else None
        kpi_results.append({"metric": "评价数（新增）", "actual": int(reviews_gained), "target": rev_target,
                            "ratio": round(rev_ratio, 3) if rev_ratio is not None else None, "status": status_from_ratio(rev_ratio)})
    if natural_share is not None and stage["natural"] > 0:
        nat_ratio = natural_share / stage["natural"]
        kpi_results.append({"metric": "自然单占比", "actual": round(natural_share, 4), "target": stage["natural"],
                            "ratio": round(nat_ratio, 3), "status": status_from_ratio(nat_ratio)})

    failed = [k for k in kpi_results if k["status"] == "未达标"]
    warn = [k for k in kpi_results if k["status"] == "预警"]
    if len(failed) >= 2:
        verdict = "未达标"
    elif len(failed) == 1 or len(warn) >= 2:
        verdict = "预警"
    else:
        verdict = "达标"

    issues = []
    for k in kpi_results:
        if k["status"] in ("未达标", "预警"):
            m = k["metric"]
            if m.startswith("日均单量"):
                action = "查会话与转化：分别接 amazon-sales-diagnosis；检查主图/价格/评价"
            elif m == "ACOS":
                action = "拉搜索词报告：降竞价/否词/收预算，接 amazon-ads-search-term-analysis"
            elif m == "评分":
                action = "查最新差评，接 amazon-review-insights；排查质量/描述不符"
            elif m.startswith("评价数"):
                action = "上 Vine/站内请求评论；跟进订单售后"
            else:
                action = "降低广告依赖：优化 Listing 与关键词排名（amazon-listing-audit / amazon-ranking-diagnosis）"
            issues.append({"metric": m, "status": k["status"], "actual": k["actual"], "target": k["target"], "action": action})
    if stock_days is not None and stock_days < 7:
        issues.append({"metric": "库存可售天数", "status": "预警", "actual": round(stock_days, 1), "target": 7,
                       "action": "库存不足 7 天：接 amazon-replenishment 紧急补货/控速"})
    if total["refund_rate"] and total["refund_rate"] > 0.05:
        issues.append({"metric": "退款率", "status": "预警", "actual": round(total["refund_rate"], 4), "target": 0.05,
                       "action": "查退货原因与差评，接 amazon-return-analysis"})

    # weekly trend
    weeks = defaultdict(lambda: {"units": 0.0, "sales": 0.0, "ad_spend": 0.0, "ad_sales": 0.0, "orders": 0.0, "days": set()})
    for r in recs:
        wk = ((r["date"] - launch_date).days // 7) + 1
        w = weeks[max(1, wk)]
        w["units"] += r["units"]; w["sales"] += r["sales"]; w["ad_spend"] += r["ad_spend"]
        w["ad_sales"] += r["ad_sales"]; w["orders"] += r["orders"]; w["days"].add(r["date"])
    weekly = []
    for wk in sorted(weeks):
        w = weeks[wk]
        weekly.append({
            "week": f"W{wk}", "days": len(w["days"]), "units": round(w["units"], 1), "sales": round(w["sales"], 2),
            "daily_units": round(w["units"] / max(1, len(w["days"])), 2),
            "ad_spend": round(w["ad_spend"], 2), "acos": round(C.safe_div(w["ad_spend"], w["ad_sales"]), 4) if w["ad_sales"] > 0 else None,
            "tacos": round(C.safe_div(w["ad_spend"], w["sales"]), 4) if w["sales"] > 0 else None,
        })

    summary = {
        "launch_date": launch_date.isoformat(), "latest_date": latest.isoformat(), "days_since_launch": days,
        "stage": stage["name"], "target_daily_units": args.target_daily_units, "target_acos": args.target_acos,
        "total_sales": round(total["sales"], 2), "total_orders": int(total["orders"]), "total_units": round(total["units"], 1),
        "total_ad_spend": round(total["ad_spend"], 2), "total_ad_sales": round(total["ad_sales"], 2),
        "overall_acos": round(total["acos"], 4) if total["acos"] is not None else None,
        "tacos": round(total["tacos"], 4) if total["tacos"] is not None else None,
        "cvr": round(total["cvr"], 4) if total["cvr"] is not None else None,
        "aov": round(total["aov"], 2) if total["aov"] is not None else None,
        "natural_share": round(natural_share, 4) if natural_share is not None else None,
        "last7_daily_units": round(last7_daily_units, 2), "wow_daily_units": round(wow, 4) if wow is not None else None,
        "rating_latest": round(rating_latest, 2) if rating_latest is not None else None,
        "reviews_gained": int(reviews_gained) if reviews_gained is not None else None,
        "inventory_latest": inventory_latest, "stock_days": round(stock_days, 1) if stock_days is not None else None,
        "failed_count": len(failed), "warn_count": len(warn),
        "verdict": verdict,
        "kpi_results": kpi_results,
        "issues": issues,
        "warnings": warnings,
    }
    payload = {"summary": summary, "weekly": weekly, "kpi_results": kpi_results, "issues": issues}

    kpi_rows = [[k["metric"], k["actual"], k["target"], k["ratio"], k["status"]] for k in kpi_results]
    wk_rows = [[w["week"], w["days"], w["units"], w["sales"], w["daily_units"], w["ad_spend"], w["acos"], w["tacos"]] for w in weekly]
    issue_rows = [[i["metric"], i["status"], i["actual"], i["target"], i["action"]] for i in issues]

    sheets = [
        {"name": "01-复盘总览", "headers": ["指标", "数值"], "rows": [
            ["上市日期", summary["launch_date"]], ["最新日期", summary["latest_date"]], ["上市天数", days],
            ["所处阶段", stage["name"]], ["综合判定", verdict],
            ["目标日均单量（稳定期）", args.target_daily_units], ["本阶段日均单量目标", round(unit_target, 2)],
            ["近 7 天日均单量", summary["last7_daily_units"]], ["较前 7 天变化", summary["wow_daily_units"]],
            ["累计销售额", summary["total_sales"]], ["累计订单", summary["total_orders"]], ["累计广告花费", summary["total_ad_spend"]],
            ["综合 ACOS", summary["overall_acos"]], ["TACOS", summary["tacos"]], ["CVR", summary["cvr"]], ["AOV", summary["aov"]],
            ["自然单占比", summary["natural_share"]], ["最新评分", summary["rating_latest"]], ["评价新增", summary["reviews_gained"]],
            ["库存可售天数", summary["stock_days"]],
        ], "widths": [24, 40]},
        {"name": "02-阶段KPI对照", "headers": ["指标", "实际", "阶段目标", "达成比", "判定"], "rows": kpi_rows,
         "formats": {2: C.FMT_2, 3: C.FMT_2, 4: C.FMT_2}, "widths": [20, 12, 12, 10, 10]},
        {"name": "03-周度趋势", "headers": ["周", "天数", "销量", "销售额", "日均单量", "广告花费", "ACOS", "TACOS"], "rows": wk_rows,
         "formats": {3: C.FMT_1, 4: C.FMT_MONEY, 5: C.FMT_2, 6: C.FMT_MONEY, 7: C.FMT_PCT, 8: C.FMT_PCT},
         "widths": [7, 6, 8, 11, 9, 10, 8, 8]},
        {"name": "04-问题与下一步", "headers": ["指标", "状态", "实际", "目标", "下一步动作"], "rows": issue_rows,
         "widths": [18, 8, 10, 10, 56]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["阶段规则", "≤14 冷启动期；≤30 爬坡期；≤60 放量期；≤90 稳定期；>90 成熟观察期"],
            ["判定规则", "0 项未达标=达标；1 项=预警；≥2 项=未达标"],
            ["自动化程度", "上传分析：只输出复盘与建议"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 新品推广复盘", "",
          f"**一句话结论**：{summary['launch_date']} 上市，第 {days} 天（{stage['name']}）→ 综合判定 **{verdict}**。"
          f"近 7 天日均 {summary['last7_daily_units']} 单（阶段目标 {C.fmt_num(unit_target, 1)}），"
          f"累计销售 {C.fmt_money(summary['total_sales'])}，ACOS {C.fmt_pct(summary['overall_acos'])}，"
          f"评分 {C.fmt_num(summary['rating_latest'], 2)}。", "",
          "## 阶段 KPI 对照", ""]
    md += C.md_table(["指标", "实际", "阶段目标", "达成比", "判定"],
                     [[k["metric"], C.fmt_num(k["actual"], 2), C.fmt_num(k["target"], 2),
                       C.fmt_pct(k["ratio"]) if k["ratio"] is not None else "—", k["status"]] for k in kpi_results],
                     ["l", "r", "r", "r", "l"])
    md += ["", "## 周度趋势", ""]
    md += C.md_table(["周", "销量", "日均单量", "销售额", "ACOS"],
                     [[w["week"], C.fmt_num(w["units"], 1), C.fmt_num(w["daily_units"], 2), C.fmt_money(w["sales"]), C.fmt_pct(w["acos"])] for w in weekly],
                     ["l", "r", "r", "r", "r"])
    if issues:
        md += ["", "## 问题与下一步", ""]
        md += C.md_table(["指标", "状态", "实际", "目标", "下一步动作"],
                         [[i["metric"], i["status"], C.fmt_num(i["actual"], 2), C.fmt_num(i["target"], 2), i["action"]] for i in issues],
                         ["l", "l", "r", "r", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 判定为规则模型；连续两个阶段“未达标”时建议重新评估定价/Listing 或止损。"]

    C.write_outputs(args.outdir, "launch_review", sheets, payload, md, title="新品推广复盘")
    print(f"Launch review: day={days} stage={stage['name']} verdict={verdict} last7={last7_daily_units:.2f}/day (target {unit_target:.1f}) acos={total['acos']} issues={len(issues)}")
    print("Wrote:", os.path.join(args.outdir, "launch_review.xlsx"), "| launch_review.md | launch_review.json")


if __name__ == "__main__":
    main()
