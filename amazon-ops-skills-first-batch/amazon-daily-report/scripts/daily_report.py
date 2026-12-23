#!/usr/bin/env python3
"""Amazon daily operations report (老板版每日简报).

Usage:
    python3 daily_report.py --input daily.csv --outdir out
    python3 daily_report.py --input daily.csv --target-acos 0.20 --actions-log actions.csv --outdir out
    python3 daily_report.py --input daily.csv --inspect

Input: one row per date per ASIN (date, asin, sku, sessions, orders, units, sales,
ad_spend, ad_sales, refund_amount, fba_available, price, rating, ...).

Outputs: daily_report.xlsx, daily_report.json, daily_report.md
"""

import argparse
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "date": ["日期", "date", "时间", "day", "统计日期"],
    "asin": ["asin", "ASIN", "产品ASIN", "子ASIN", "parent_asin"],
    "sku": ["sku", "msku", "seller_sku", "SKU", "MSKU"],
    "product_name": ["产品名称", "品名", "商品名称", "product_name", "title", "产品"],
    "sessions": ["sessions", "会话数", "会话", "买家访问次数", "session", "sessions_total"],
    "page_views": ["page_views", "页面浏览量", "浏览量", "pv", "page views"],
    "orders": ["orders", "订单量", "订单数", "订单", "order", "total_orders"],
    "units": ["units", "销量", "销售量", "件数", "units_ordered", "total_units"],
    "sales": ["sales", "销售额", "销售金额", "ordered_product_sales", "revenue", "成交额", "总销售额"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "spend", "广告支出", "广告总花费"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售", "ad revenue", "广告总销售额"],
    "ad_orders": ["ad_orders", "广告订单", "广告订单量", "ad orders"],
    "refunds": ["refunds", "退款数", "退款订单", "退款量", "return_units", "退货数"],
    "refund_amount": ["refund_amount", "退款金额", "退款总额", "退货金额", "return_amount"],
    "fba_available": ["fba_available", "fba库存", "可售库存", "库存", "fba可售", "available", "fba库存可售"],
    "price": ["price", "售价", "价格", "avg_price", "平均售价"],
    "rating": ["rating", "评分", "星级", "平均星级"],
    "reviews": ["reviews", "评论数", "review_count"],
}

ACTION_ALIASES = {
    "date": ["日期", "date", "时间"],
    "asin": ["asin", "ASIN"],
    "sku": ["sku", "SKU"],
    "action": ["动作", "action", "调整内容", "优化动作", "操作"],
    "metric": ["指标", "metric"],
    "before": ["调整前", "before", "前"],
    "after": ["调整后", "after", "后"],
    "note": ["备注", "note", "说明"],
}


def blank():
    return {k: 0.0 for k in ("sessions", "page_views", "orders", "units", "sales", "ad_spend", "ad_sales",
                             "ad_orders", "refunds", "refund_amount")}


def add_metrics(acc, r, col):
    for f in ("sessions", "page_views", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders",
              "refunds", "refund_amount"):
        if col[f]:
            acc[f] += C.to_num(C.col(r, col[f], 0))


def enrich(m):
    m["cvr"] = C.safe_div(m["orders"], m["sessions"])
    m["aov"] = C.safe_div(m["sales"], m["orders"])
    m["acos"] = C.safe_div(m["ad_spend"], m["ad_sales"])
    m["tacos"] = C.safe_div(m["ad_spend"], m["sales"])
    m["ad_sales_share"] = C.safe_div(m["ad_sales"], m["sales"])
    m["refund_rate"] = C.safe_div(m["refund_amount"], m["sales"])
    return m


def pct(new, old):
    if old in (None, 0) or new is None:
        return None
    return (new - old) / abs(old)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--actions-log", default="")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:14s} -> {v}")
        return
    if not col["date"] or not col["sales"]:
        raise SystemExit("Need at least date and sales columns. Run --inspect.")

    # parse
    records = []
    for r in rows:
        d = C.parse_date(C.col(r, col["date"], None))
        if not d:
            continue
        asin = str(C.col(r, col["asin"], "")).strip() or str(C.col(r, col["sku"], "")).strip() or "UNKNOWN"
        sku = str(C.col(r, col["sku"], "")).strip()
        name = str(C.col(r, col["product_name"], "")).strip()
        m = blank()
        add_metrics(m, r, col)
        rec = {"date": d, "asin": asin, "sku": sku, "name": name, **m,
               "fba_available": C.to_num(C.col(r, col["fba_available"], 0)) if col["fba_available"] else None,
               "price": C.to_num(C.col(r, col["price"], 0)) if col["price"] else None,
               "rating": C.to_num(C.col(r, col["rating"], 0), None) if col["rating"] else None,
               "reviews": C.to_num(C.col(r, col["reviews"], 0), None) if col["reviews"] else None}
        records.append(rec)

    if not records:
        raise SystemExit("No dated rows found.")

    dates = sorted({r["date"] for r in records})
    latest = dates[-1]
    prev_date = dates[-2] if len(dates) >= 2 else None
    baseline_dates = [d for d in dates if latest - dt.timedelta(days=7) <= d < latest]
    if not baseline_dates:
        baseline_dates = dates[:-1]

    def aggregate(recs, key="asin"):
        out = defaultdict(blank)
        extra = defaultdict(lambda: {"fba_available": 0.0, "has_stock": False, "rating": None, "price": None, "name": ""})
        for r in recs:
            k = r.get(key, "TOTAL") if key else "TOTAL"
            a = out[k]
            for f in ("sessions", "page_views", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders",
                      "refunds", "refund_amount"):
                a[f] += r[f]
            if r.get("fba_available") is not None:
                extra[k]["fba_available"] += r["fba_available"]
                extra[k]["has_stock"] = True
            if r.get("rating"):
                extra[k]["rating"] = r["rating"]
            if r.get("price"):
                extra[k]["price"] = r["price"]
            if r.get("name"):
                extra[k]["name"] = r["name"]
        for k, a in out.items():
            enrich(a)
            a.update({kk: vv for kk, vv in extra[k].items() if kk != "name"})
            a["name"] = extra[k]["name"]
        return out

    today_all = aggregate([r for r in records if r["date"] == latest], key=None)["TOTAL"]
    prev_all = aggregate([r for r in records if r["date"] == prev_date], key=None)["TOTAL"] if prev_date else None
    base_all = aggregate([r for r in records if r["date"] in baseline_dates], key=None)["TOTAL"]
    for f in ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders", "refunds", "refund_amount"):
        base_all[f] = base_all[f] / max(1, len(baseline_dates))
    enrich(base_all)
    # stock & rating averages for baseline
    base_recs = [r for r in records if r["date"] in baseline_dates]
    if col["fba_available"]:
        base_all["fba_available"] = sum((r.get("fba_available") or 0) for r in base_recs) / max(1, len(base_recs))
    if col["rating"]:
        ratings = [r["rating"] for r in base_recs if r.get("rating")]
        base_all["rating"] = sum(ratings) / len(ratings) if ratings else None

    asins = sorted({r["asin"] for r in records})
    today_by = aggregate([r for r in records if r["date"] == latest])
    base_by = aggregate([r for r in records if r["date"] in baseline_dates])
    for k in base_by:
        for f in ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders", "refunds", "refund_amount"):
            base_by[k][f] = base_by[k][f] / max(1, len(baseline_dates))
        enrich(base_by[k])

    # stock days: today's fba_available / avg daily units (baseline)
    def stock_days(t, b):
        if t.get("fba_available") is None or not b or not b.get("units"):
            return None
        return t["fba_available"] / (b["units"]) if b["units"] > 0 else None

    anomalies = []
    for a in asins:
        t = today_by.get(a)
        b = base_by.get(a)
        if not t:
            continue
        name = t.get("name") or a
        base_sales = b["sales"] if b else 0
        # sales drop / spike
        ch = pct(t["sales"], base_sales)
        if ch is not None and ch <= -0.20:
            anomalies.append({"asin": a, "name": name, "type": "销售额下降", "current": t["sales"], "baseline": base_sales,
                              "change": ch, "impact": max(0.0, base_sales - t["sales"]),
                              "action": "查流量/转化/广告/竞品/库存，先看会话与 CVR 哪个掉", "skill": "amazon-sales-diagnosis"})
        elif ch is not None and ch >= 0.50:
            anomalies.append({"asin": a, "name": name, "type": "销售额突增", "current": t["sales"], "baseline": base_sales,
                              "change": ch, "impact": max(0.0, t["sales"] - base_sales),
                              "action": "确认库存能否承接、广告是否撞预算、是否需要临时补货", "skill": "amazon-replenishment"})
        # sessions
        sch = pct(t["sessions"], b["sessions"] if b else 0)
        if sch is not None and sch <= -0.30:
            anomalies.append({"asin": a, "name": name, "type": "会话数下降", "current": t["sessions"], "baseline": b["sessions"],
                              "change": sch, "impact": max(0.0, (b["sessions"] - t["sessions"]) * (b["cvr"] or 0) * (b["aov"] or 0)),
                              "action": "查自然排名/广告曝光/是否断货/是否被跟卖", "skill": "amazon-sales-diagnosis"})
        # CVR
        cch = pct(t["cvr"], b["cvr"] if b else 0)
        if cch is not None and cch <= -0.20 and (t["sessions"] or 0) >= 20:
            anomalies.append({"asin": a, "name": name, "type": "转化率下降", "current": t["cvr"], "baseline": b["cvr"],
                              "change": cch, "impact": max(0.0, t["sessions"] * ((b["cvr"] or 0) - (t["cvr"] or 0)) * (b["aov"] or 0)),
                              "action": "查价格/Buy Box/评分/差评/Listing/竞品降价", "skill": "amazon-listing-audit"})
        # ACOS
        if t["ad_spend"] > 0 and t["ad_sales"] > 0:
            ac = t["acos"]
            base_ac = b["acos"] if b and b["acos"] else None
            if ac > max(args.target_acos * 1.5, (base_ac or 0) * 1.3):
                anomalies.append({"asin": a, "name": name, "type": "ACOS 升高", "current": ac, "baseline": base_ac,
                                  "change": pct(ac, base_ac), "impact": max(0.0, t["ad_spend"] - t["ad_sales"] * args.target_acos),
                                  "action": "拉搜索词报告，查高花费低转化词与竞价", "skill": "amazon-ads-search-term-analysis"})
        # stock
        sd = stock_days(t, b)
        if sd is not None and sd < 7:
            impact = max(0.0, (7 - sd) * (b["units"] if b else 0) * ((t.get("price") or 0) or (b.get("aov") or 0)))
            anomalies.append({"asin": a, "name": name, "type": "库存不足", "current": sd, "baseline": 7.0,
                              "change": None, "impact": impact,
                              "action": "确认在途/可补货量，评估空运或提价控速", "skill": "amazon-replenishment"})
        # rating
        if t.get("rating") and b and b.get("rating"):
            if t["rating"] - b["rating"] <= -0.2:
                anomalies.append({"asin": a, "name": name, "type": "评分下降", "current": t["rating"], "baseline": b["rating"],
                                  "change": pct(t["rating"], b["rating"]), "impact": None,
                                  "action": "看最新差评，判断是否集中出现新问题", "skill": "amazon-review-insights"})
        # refund
        if t["refund_amount"] > 0 and t["sales"] > 0:
            rr = t["refund_rate"]
            base_rr = b["refund_rate"] if b else None
            if rr > 0.05 or (base_rr is not None and rr > base_rr * 2 and rr > 0.02):
                anomalies.append({"asin": a, "name": name, "type": "退款率升高", "current": rr, "baseline": base_rr,
                                  "change": pct(rr, base_rr), "impact": t["refund_amount"],
                                  "action": "看退货原因与差评原话", "skill": "amazon-review-insights"})

    # priority: impact normalized + severity
    impacts = [x["impact"] for x in anomalies if x["impact"]]
    max_imp = max(impacts) if impacts else 1.0
    for x in anomalies:
        x["priority_score"] = round((x["impact"] or 0) / max_imp * 70 + (10 if x["type"] in ("库存不足", "销售额下降") else 0), 1)
    anomalies.sort(key=lambda x: -(x["priority_score"] or 0))

    # KPI rows
    def delta_row(label, cur, base, fmt, inverse=False):
        ch = pct(cur, base) if isinstance(cur, (int, float)) and isinstance(base, (int, float)) else None
        return [label, cur, base, ch]

    kpi_rows = [
        ["销售额", today_all["sales"], base_all["sales"], pct(today_all["sales"], base_all["sales"])],
        ["订单数", today_all["orders"], base_all["orders"], pct(today_all["orders"], base_all["orders"])],
        ["销量", today_all["units"], base_all["units"], pct(today_all["units"], base_all["units"])],
        ["会话数", today_all["sessions"], base_all["sessions"], pct(today_all["sessions"], base_all["sessions"])],
        ["转化率 CVR", today_all["cvr"], base_all["cvr"], pct(today_all["cvr"], base_all["cvr"])],
        ["客单价 AOV", today_all["aov"], base_all["aov"], pct(today_all["aov"], base_all["aov"])],
        ["广告花费", today_all["ad_spend"], base_all["ad_spend"], pct(today_all["ad_spend"], base_all["ad_spend"])],
        ["广告销售额", today_all["ad_sales"], base_all["ad_sales"], pct(today_all["ad_sales"], base_all["ad_sales"])],
        ["ACOS", today_all["acos"], base_all["acos"], pct(today_all["acos"], base_all["acos"])],
        ["TACOS", today_all["tacos"], base_all["tacos"], pct(today_all["tacos"], base_all["tacos"])],
        ["广告销售占比", today_all["ad_sales_share"], base_all["ad_sales_share"], None],
        ["退款金额", today_all["refund_amount"], base_all["refund_amount"], pct(today_all["refund_amount"], base_all["refund_amount"])],
    ]

    # ASIN detail
    detail_rows = []
    for a in asins:
        t = today_by.get(a, {})
        b = base_by.get(a, {})
        if not t:
            continue
        detail_rows.append([a, t.get("name", ""), round(t["sales"], 2), round(b.get("sales", 0), 2), pct(t["sales"], b.get("sales", 0)),
                            int(t["orders"]), int(t["units"]), int(t["sessions"]), t["cvr"], t["aov"],
                            round(t["ad_spend"], 2), round(t["ad_sales"], 2), t["acos"], t["tacos"],
                            stock_days(t, b), t.get("rating"), round(t["refund_amount"], 2)])

    # actions log
    action_rows = []
    if args.actions_log:
        ah, ar = C.read_table(args.actions_log)
        acol = C.resolve_columns(ah, ACTION_ALIASES)
        for r in ar:
            d = C.parse_date(C.col(r, acol["date"], None))
            if not d:
                continue
            if (latest - d).days <= 7:
                before = C.to_num(C.col(r, acol["before"], None), None)
                after = C.to_num(C.col(r, acol["after"], None), None)
                action_rows.append([d.isoformat(), str(C.col(r, acol["asin"], "")), str(C.col(r, acol["action"], "")),
                                    str(C.col(r, acol["metric"], "")), before, after,
                                    pct(after, before) if (before and after is not None) else None,
                                    str(C.col(r, acol["note"], ""))])

    summary = {
        "report_date": latest.isoformat(), "baseline_dates": [d.isoformat() for d in baseline_dates],
        "asin_count": len(asins), "anomaly_count": len(anomalies),
        "top_anomaly": anomalies[0] if anomalies else None,
        "total_sales": round(today_all["sales"], 2), "base_sales": round(base_all["sales"], 2),
        "sales_change": pct(today_all["sales"], base_all["sales"]),
    }

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    C.write_json(os.path.join(outdir, "daily_report.json"), {
        "summary": summary, "kpi": kpi_rows, "anomalies": anomalies, "asin_detail": detail_rows,
        "actions_log": action_rows, "target_acos": args.target_acos,
    })

    sheets = [
        {"name": "01-每日简报", "headers": ["指标", "今日", "近7日均值", "较7日均值"], "rows": kpi_rows,
         "formats": {2: C.FMT_MONEY, 3: C.FMT_MONEY, 4: C.FMT_PCT}, "widths": [18, 14, 14, 12]},
        {"name": "02-异常清单", "headers": ["优先级分", "ASIN", "产品", "异常类型", "当前值", "对比值", "变化", "预估影响金额", "建议动作", "调用技能"],
         "rows": [[x["priority_score"], x["asin"], x["name"], x["type"], x["current"], x["baseline"], x["change"],
                   x["impact"], x["action"], x["skill"]] for x in anomalies],
         "formats": {1: C.FMT_1, 5: C.FMT_2, 6: C.FMT_2, 7: C.FMT_PCT, 8: C.FMT_MONEY},
         "widths": [9, 14, 22, 14, 12, 12, 10, 13, 44, 28]},
        {"name": "03-ASIN明细", "headers": ["ASIN", "产品", "今日销售额", "7日均销售额", "变化", "订单", "销量", "会话", "CVR", "AOV",
                                            "广告花费", "广告销售额", "ACOS", "TACOS", "库存可售天数", "评分", "退款金额"],
         "rows": detail_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_PCT, 6: C.FMT_INT, 7: C.FMT_INT, 8: C.FMT_INT,
                                          9: C.FMT_PCT, 10: C.FMT_MONEY, 11: C.FMT_MONEY, 12: C.FMT_MONEY, 13: C.FMT_PCT, 14: C.FMT_PCT,
                                          15: C.FMT_1, 16: C.FMT_2, 17: C.FMT_MONEY}},
        {"name": "04-今日待办", "headers": ["序号", "优先级", "事项", "ASIN", "预估影响金额", "调用技能", "状态"],
         "rows": [[i + 1, "P0" if i < 3 else "P1", f"{x['type']}：{x['action']}", x["asin"], x["impact"], x["skill"], "待确认"]
                  for i, x in enumerate(anomalies[:8])], "formats": {5: C.FMT_MONEY}},
    ]
    if action_rows:
        sheets.append({"name": "05-近7日动作跟踪", "headers": ["日期", "ASIN", "动作", "指标", "调整前", "调整后", "变化", "备注"],
                       "rows": action_rows, "formats": {5: C.FMT_2, 6: C.FMT_2, 7: C.FMT_PCT}})
    sheets.append({"name": "06-说明", "headers": ["项目", "说明"], "rows": [
        ["今日", latest.isoformat()], ["对比基准", "过去 7 天日均（不含今日）"],
        ["异常阈值", "销售额 ±20%、会话 -30%、CVR -20%、ACOS > max(1.5×目标, 1.3×7日均)、库存 <7天、评分 -0.2、退款率 >5%"],
        ["自动化程度", "上传分析：只输出建议，不自动改价/改广告/下采购单"],
    ]})
    C.write_excel(os.path.join(outdir, "daily_report.xlsx"), sheets, title=f"每日运营简报 {latest.isoformat()}")

    # Markdown
    lines = [f"# 每日运营简报 · {latest.isoformat()}", "",
             f"**一句话结论**：今日销售额 {today_all['sales']:,.2f}（较近7日均值 {C.fmt_pct(pct(today_all['sales'], base_all['sales']))}），"
             f"发现 {len(anomalies)} 个异常，最优先：{anomalies[0]['asin']} {anomalies[0]['type']}。" if anomalies else
             f"**一句话结论**：今日销售额 {today_all['sales']:,.2f}（较近7日均值 {C.fmt_pct(pct(today_all['sales'], base_all['sales']))}），无重大异常。",
             "", "| 指标 | 今日 | 近7日均值 | 变化 |", "|---|---:|---:|---:|"]
    for row in kpi_rows:
        lines.append(f"| {row[0]} | {C.fmt_num(row[1])} | {C.fmt_num(row[2])} | {C.fmt_pct(row[3])} |")
    if anomalies:
        lines += ["", "## 今日重点异常", "", "| ASIN | 异常 | 当前 | 对比 | 预估影响金额 | 建议 |", "|---|---|---:|---:|---:|---|"]
        for x in anomalies[:5]:
            lines.append(f"| {x['asin']} | {x['type']} | {C.fmt_num(x['current'])} | {C.fmt_num(x['baseline'])} | {C.fmt_money(x['impact'])} | {x['action']} |")
    lines += ["", "> 异常为规则初筛，具体原因需调用对应技能进一步诊断。"]
    C.write_text(os.path.join(outdir, "daily_report.md"), "\n".join(lines))

    print(f"Report date: {latest}  Sales: {today_all['sales']:.2f} ({C.fmt_pct(pct(today_all['sales'], base_all['sales']))} vs 7d avg)  Anomalies: {len(anomalies)}")
    for x in anomalies[:5]:
        print(f"  {x['asin']} {x['type']} cur={C.fmt_num(x['current'])} base={C.fmt_num(x['baseline'])} impact={C.fmt_num(x['impact'])} -> {x['skill']}")
    print("Wrote:", os.path.join(outdir, "daily_report.xlsx"), "| daily_report.md | daily_report.json")


if __name__ == "__main__":
    main()
