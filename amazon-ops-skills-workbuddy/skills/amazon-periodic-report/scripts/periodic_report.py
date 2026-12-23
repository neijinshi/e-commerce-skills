#!/usr/bin/env python3
"""Weekly / monthly business report (周报月报).

Usage:
    python3 periodic_report.py --input daily.csv --period monthly --end-date 2026-11-30 --outdir out
    python3 periodic_report.py --input daily.csv --inspect

Outputs: periodic_report.xlsx, periodic_report.json, periodic_report.md
"""
import argparse
import calendar
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "date": ["date", "日期", "统计日期"],
    "asin": ["asin", "ASIN"],
    "sku": ["sku", "SKU"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "sessions": ["sessions", "会话数", "会话", "买家访问次数"],
    "orders": ["orders", "订单量", "订单数"],
    "units": ["units", "销量", "销售量", "件数"],
    "sales": ["sales", "销售额", "销售金额", "成交额"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "花费"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售"],
    "ad_orders": ["ad_orders", "广告订单", "广告订单量"],
    "refund_amount": ["refund_amount", "退款金额", "退货金额"],
    "refunds": ["refunds", "退款数", "退货数"],
}

METRICS = ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "ad_orders", "refund_amount", "refunds")


def blank():
    return {k: 0.0 for k in METRICS}


def enrich(m):
    m["cvr"] = C.safe_div(m["orders"], m["sessions"])
    m["aov"] = C.safe_div(m["sales"], m["orders"])
    m["acos"] = C.safe_div(m["ad_spend"], m["ad_sales"]) if m["ad_sales"] > 0 else None
    m["tacos"] = C.safe_div(m["ad_spend"], m["sales"])
    m["refund_rate"] = C.safe_div(m["refund_amount"], m["sales"])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--period", choices=["weekly", "monthly"], default="weekly")
    ap.add_argument("--end-date", default="")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["date"] or not col["sales"]:
        raise SystemExit("Need date and sales columns. Run --inspect.")

    warnings = []
    recs = []
    for r in raw_rows:
        d = C.parse_date(C.col(r, col["date"], None))
        if not d:
            continue
        asin = str(C.col(r, col["asin"], "")).strip() or str(C.col(r, col["sku"], "")).strip() or "UNKNOWN"
        m = blank()
        for f in METRICS:
            if col[f]:
                m[f] += C.to_num(C.col(r, col[f], 0), 0)
        recs.append({"date": d, "asin": asin, "name": str(C.col(r, col["product_name"], "")).strip(), **m})
    if not recs:
        raise SystemExit("No dated rows.")

    dates = sorted({r["date"] for r in recs})
    end = C.parse_date(args.end_date) if args.end_date else dates[-1]
    if args.period == "weekly":
        cur_start, cur_end = end - dt.timedelta(days=6), end
        prev_end = cur_start - dt.timedelta(days=1)
        prev_start = prev_end - dt.timedelta(days=6)
    else:
        cur_start = dt.date(end.year, end.month, 1)
        cur_end = end
        prev_end = cur_start - dt.timedelta(days=1)
        prev_start = dt.date(prev_end.year, prev_end.month, 1)
    if not args.end_date and args.period == "monthly" and end != dt.date(end.year, end.month, calendar.monthrange(end.year, end.month)[1]):
        warnings.append(f"数据最新日期 {end} 不是月末：本期为 {cur_start}～{cur_end}（不完整月），与上期整月对比仅供参考。")
    cur_days = (cur_end - cur_start).days + 1
    prev_days = (prev_end - prev_start).days + 1
    if cur_days != prev_days and not warnings:
        warnings.append(f"本期 {cur_days} 天、上期 {prev_days} 天，天数不一致，环比仅供参考。")

    def agg(rs):
        m = blank()
        for r in rs:
            for f in METRICS:
                m[f] += r[f]
        return enrich(m)

    cur_recs = [r for r in recs if cur_start <= r["date"] <= cur_end]
    prev_recs = [r for r in recs if prev_start <= r["date"] <= prev_end]
    if not cur_recs:
        raise SystemExit(f"No data in current period {cur_start}..{cur_end}.")
    if not prev_recs:
        warnings.append("上期无数据：无法对比。")
    cur = agg(cur_recs)
    prev = agg(prev_recs)

    kpi_defs = [("销售额", "sales", "money"), ("订单数", "orders", "int"), ("销量", "units", "int"),
                ("会话数", "sessions", "int"), ("转化率 CVR", "cvr", "pct"), ("客单价 AOV", "aov", "money"),
                ("广告花费", "ad_spend", "money"), ("广告销售额", "ad_sales", "money"), ("ACOS", "acos", "pct"),
                ("TACOS", "tacos", "pct"), ("退款金额", "refund_amount", "money"), ("退款率", "refund_rate", "pct")]
    kpi_rows = []
    kpi_json = []
    for label, key, fmt in kpi_defs:
        c_v, p_v = cur.get(key), prev.get(key)
        ch = C.pct_change(c_v, p_v) if (c_v is not None and p_v not in (None, 0)) else None
        kpi_rows.append([label, c_v, p_v, ch])
        kpi_json.append({"metric": label, "current": c_v, "previous": p_v, "change": ch})
    if cur.get("acos") is not None and cur["acos"] > args.target_acos * 1.2:
        warnings.append(f"本期 ACOS {cur['acos']:.1%} 高于目标 {args.target_acos:.0%} 的 1.2 倍。")

    # per ASIN
    cur_by = defaultdict(lambda: {"sales": 0.0, "orders": 0.0, "units": 0.0, "ad_spend": 0.0, "ad_sales": 0.0, "sessions": 0.0, "name": ""})
    prev_by = defaultdict(lambda: {"sales": 0.0, "orders": 0.0, "units": 0.0, "ad_spend": 0.0, "ad_sales": 0.0, "sessions": 0.0, "name": ""})
    for r in cur_recs:
        for f in ("sales", "orders", "units", "ad_spend", "ad_sales", "sessions"):
            cur_by[r["asin"]][f] += r[f]
        if r["name"]:
            cur_by[r["asin"]]["name"] = r["name"]
    for r in prev_recs:
        for f in ("sales", "orders", "units", "ad_spend", "ad_sales", "sessions"):
            prev_by[r["asin"]][f] += r[f]
        if r["name"]:
            prev_by[r["asin"]]["name"] = r["name"]
    asins = sorted(set(cur_by) | set(prev_by))
    asin_rows = []
    for a in asins:
        c, p = cur_by[a], prev_by[a]
        delta = c["sales"] - p["sales"]
        ch = C.pct_change(c["sales"], p["sales"]) if p["sales"] > 0 else None
        asin_rows.append({"asin": a, "name": c["name"] or p["name"], "sales_cur": round(c["sales"], 2),
                          "sales_prev": round(p["sales"], 2), "delta": round(delta, 2),
                          "change": round(ch, 4) if ch is not None else None,
                          "orders_cur": int(c["orders"]), "units_cur": int(c["units"]),
                          "sessions_cur": int(c["sessions"]),
                          "cvr_cur": round(C.safe_div(c["orders"], c["sessions"]), 4) if c["sessions"] else None,
                          "acos_cur": round(C.safe_div(c["ad_spend"], c["ad_sales"]), 4) if c["ad_sales"] > 0 else None})
    ranked = sorted(asin_rows, key=lambda x: -x["delta"])
    gainers = [x for x in ranked if x["delta"] > 0][:5]
    losers = sorted([x for x in asin_rows if x["delta"] < 0], key=lambda x: x["delta"])[:5]

    # daily trend
    daily_acc = defaultdict(blank)
    for r in cur_recs:
        for f in METRICS:
            daily_acc[r["date"]][f] += r[f]
    daily_rows = []
    for d in sorted(daily_acc):
        m = enrich(daily_acc[d])
        daily_rows.append([d.isoformat(), int(m["sessions"]), int(m["orders"]), int(m["units"]), round(m["sales"], 2),
                           round(m["ad_spend"], 2), m["acos"], m["tacos"]])

    total_delta = cur["sales"] - prev["sales"]
    summary = {
        "period_type": args.period,
        "current_start": cur_start.isoformat(), "current_end": cur_end.isoformat(),
        "prev_start": prev_start.isoformat(), "prev_end": prev_end.isoformat(),
        "current_days": cur_days, "prev_days": prev_days,
        "sales": round(cur["sales"], 2), "prev_sales": round(prev["sales"], 2),
        "sales_change": round(C.pct_change(cur["sales"], prev["sales"]), 4) if prev["sales"] > 0 else None,
        "sales_delta": round(total_delta, 2),
        "orders": int(cur["orders"]), "orders_change": round(C.pct_change(cur["orders"], prev["orders"]), 4) if prev["orders"] > 0 else None,
        "units": int(cur["units"]),
        "sessions": int(cur["sessions"]), "sessions_change": round(C.pct_change(cur["sessions"], prev["sessions"]), 4) if prev["sessions"] > 0 else None,
        "cvr": round(cur["cvr"], 4) if cur["cvr"] is not None else None,
        "cvr_change": round(C.pct_change(cur["cvr"], prev["cvr"]), 4) if prev["cvr"] else None,
        "aov": round(cur["aov"], 2) if cur["aov"] is not None else None,
        "ad_spend": round(cur["ad_spend"], 2),
        "acos": round(cur["acos"], 4) if cur["acos"] is not None else None,
        "acos_change": round(C.pct_change(cur["acos"], prev["acos"]), 4) if prev["acos"] else None,
        "tacos": round(cur["tacos"], 4) if cur["tacos"] is not None else None,
        "refund_amount": round(cur["refund_amount"], 2),
        "refund_rate": round(cur["refund_rate"], 4) if cur["refund_rate"] is not None else None,
        "asin_count": len(asins),
        "top_gainer": {"asin": gainers[0]["asin"], "delta": gainers[0]["delta"]} if gainers else None,
        "top_loser": {"asin": losers[0]["asin"], "delta": losers[0]["delta"]} if losers else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "kpi": kpi_json, "asin_changes": asin_rows, "daily": daily_rows}

    asin_table = [[x["asin"], x["name"], x["sales_cur"], x["sales_prev"], x["delta"], x["change"],
                   x["orders_cur"], x["sessions_cur"], x["cvr_cur"], x["acos_cur"]] for x in ranked]
    sheets = [
        {"name": "01-核心指标对比", "headers": ["指标", "本期", "上期", "变化率"], "rows": kpi_rows,
         "formats": {2: C.FMT_2, 3: C.FMT_2, 4: C.FMT_PCT}, "widths": [16, 14, 14, 12]},
        {"name": "02-ASIN变动榜", "headers": ["ASIN", "产品", "本期销售额", "上期销售额", "变化额", "变化率", "本期订单", "本期会话", "CVR", "ACOS"],
         "rows": asin_table, "formats": {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_PCT, 7: C.FMT_INT,
                                          8: C.FMT_INT, 9: C.FMT_PCT, 10: C.FMT_PCT},
         "widths": [14, 22, 12, 12, 11, 9, 8, 8, 8, 8]},
        {"name": "03-每日趋势", "headers": ["日期", "会话", "订单", "销量", "销售额", "广告花费", "ACOS", "TACOS"],
         "rows": daily_rows, "formats": {2: C.FMT_INT, 3: C.FMT_INT, 4: C.FMT_INT, 5: C.FMT_MONEY, 6: C.FMT_MONEY,
                                         7: C.FMT_PCT, 8: C.FMT_PCT}, "widths": [11, 8, 8, 8, 11, 10, 8, 8]},
        {"name": "04-增长与下滑Top", "headers": ["类型", "ASIN", "产品", "变化额", "变化率"],
         "rows": [["增长", x["asin"], x["name"], x["delta"], x["change"]] for x in gainers] +
                 [["下滑", x["asin"], x["name"], x["delta"], x["change"]] for x in losers],
         "formats": {4: C.FMT_MONEY, 5: C.FMT_PCT}, "widths": [7, 14, 22, 11, 9]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["本期", f"{cur_start} ~ {cur_end}（{cur_days} 天）"],
            ["上期", f"{prev_start} ~ {prev_end}（{prev_days} 天）"],
            ["目标 ACOS", f"{args.target_acos:.0%}"],
            ["自动化程度", "上传分析：只输出复盘报告"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 经营复盘（" + ("周报" if args.period == "weekly" else "月报") + "）", "",
          f"**一句话结论**：{cur_start}～{cur_end} 销售额 {C.fmt_money(cur['sales'])}，较上期 {C.fmt_pct(summary['sales_change'])}"
          f"（{C.fmt_money(total_delta)}）；订单 {int(cur['orders'])}、CVR {C.fmt_pct(cur['cvr'])}、ACOS {C.fmt_pct(cur['acos'])}。"
          + (f" 最大增长：{gainers[0]['asin']}（{C.fmt_money(gainers[0]['delta'])}）；" if gainers else "")
          + (f" 最大下滑：{losers[0]['asin']}（{C.fmt_money(losers[0]['delta'])}）。" if losers else ""), "",
          "## 核心指标对比", ""]
    md += C.md_table(["指标", "本期", "上期", "变化率"],
                     [[r[0], C.fmt_num(r[1], 2), C.fmt_num(r[2], 2), C.fmt_pct(r[3])] for r in kpi_rows],
                     ["l", "r", "r", "r"])
    md += ["", "## 增长 / 下滑 Top", ""]
    md += C.md_table(["类型", "ASIN", "销售额变化额", "变化率"],
                     [["增长", x["asin"], C.fmt_money(x["delta"]), C.fmt_pct(x["change"])] for x in gainers] +
                     [["下滑", x["asin"], C.fmt_money(x["delta"]), C.fmt_pct(x["change"])] for x in losers],
                     ["l", "l", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 下滑 ASIN 请接 `amazon-sales-diagnosis`；广告异常接 `amazon-ads-search-term-analysis`。"]

    C.write_outputs(args.outdir, "periodic_report", sheets, payload, md, title="周报月报")
    print(f"Periodic report ({args.period}): {cur_start}..{cur_end} sales={cur['sales']:.2f} change={summary['sales_change']} top_gainer={summary['top_gainer']} top_loser={summary['top_loser']}")
    print("Wrote:", os.path.join(args.outdir, "periodic_report.xlsx"), "| periodic_report.md | periodic_report.json")


if __name__ == "__main__":
    main()
