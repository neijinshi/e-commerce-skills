#!/usr/bin/env python3
"""Amazon sales decline diagnosis (销量下滑归因).

Usage:
    python3 sales_diagnosis.py --input daily.csv --outdir out
    python3 sales_diagnosis.py --input daily.csv --recent 7 --baseline 7 --outdir out
    python3 sales_diagnosis.py --input daily.csv --inspect

Input: one row per date per ASIN, with sales / sessions / orders / units / price,
and optional ad metrics, buy_box_pct, fba_available, rating, competitor_price.

Outputs: sales_diagnosis.xlsx, sales_diagnosis.json, sales_diagnosis_report.md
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
    "ad_impressions": ["ad_impressions", "广告曝光", "广告曝光量", "impressions", "曝光量"],
    "ad_clicks": ["ad_clicks", "广告点击", "广告点击量", "clicks", "点击量"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "spend", "广告支出", "广告总花费"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售", "ad revenue", "广告总销售额"],
    "ad_orders": ["ad_orders", "广告订单", "广告订单量", "ad orders"],
    "buy_box_pct": ["buy_box_pct", "buybox", "buy_box", "buybox占比", "购物车占比", "buy box"],
    "price": ["price", "售价", "价格", "avg_price", "平均售价"],
    "fba_available": ["fba_available", "fba库存", "可售库存", "库存", "fba可售", "available", "fba库存可售"],
    "rating": ["rating", "评分", "星级", "平均星级"],
    "reviews": ["reviews", "评论数", "review_count"],
    "competitor_price": ["competitor_price", "竞品价格", "竞品最低价", "competitor price", "竞品售价"],
    "refund_amount": ["refund_amount", "退款金额", "退款总额", "退货金额"],
}

METRICS = ["sessions", "page_views", "orders", "units", "sales", "ad_impressions", "ad_clicks", "ad_spend",
           "ad_sales", "ad_orders", "refund_amount"]
AVG_FIELDS = ["buy_box_pct", "price", "rating", "reviews", "competitor_price"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--recent", type=int, default=7)
    ap.add_argument("--baseline", type=int, default=7)
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:16s} -> {v}")
        return
    if not col["date"] or not col["sales"]:
        raise SystemExit("Need date and sales columns. Run --inspect.")

    records = []
    for r in rows:
        d = C.parse_date(C.col(r, col["date"], None))
        if not d:
            continue
        asin = str(C.col(r, col["asin"], "")).strip() or str(C.col(r, col["sku"], "")).strip() or "UNKNOWN"
        rec = {"date": d, "asin": asin, "name": str(C.col(r, col["product_name"], "")).strip()}
        for m in METRICS:
            rec[m] = C.to_num(C.col(r, col[m], 0)) if col[m] else 0.0
        for f in AVG_FIELDS:
            v = C.to_num(C.col(r, col[f], None), None) if col[f] else None
            rec[f] = v
        rec["fba_available"] = C.to_num(C.col(r, col["fba_available"], None), None) if col["fba_available"] else None
        records.append(rec)
    if not records:
        raise SystemExit("No dated rows found.")

    dates = sorted({r["date"] for r in records})
    recent_dates = dates[-args.recent:]
    baseline_dates = dates[-(args.recent + args.baseline):-args.recent] if len(dates) > args.recent else dates[:max(1, len(dates) - args.recent)]
    if not baseline_dates:
        raise SystemExit("Not enough days for a baseline window.")

    def agg(recs):
        out = defaultdict(lambda: {m: 0.0 for m in METRICS})
        extras = defaultdict(lambda: {f: [] for f in AVG_FIELDS + ["fba_available"]})
        names = {}
        for r in recs:
            a = out[r["asin"]]
            for m in METRICS:
                a[m] += r[m]
            for f in AVG_FIELDS + ["fba_available"]:
                if r.get(f) is not None:
                    extras[r["asin"]][f].append(r[f])
            if r.get("name"):
                names[r["asin"]] = r["name"]
        res = {}
        for asin, a in out.items():
            n = len({r["date"] for r in recs if r["asin"] == asin}) or 1
            per_day = {m: a[m] / n for m in METRICS}
            per_day["days"] = n
            per_day["name"] = names.get(asin, "")
            for f in AVG_FIELDS + ["fba_available"]:
                vals = extras[asin][f]
                per_day[f] = sum(vals) / len(vals) if vals else None
            res[asin] = per_day
        return res

    recent = agg([r for r in records if r["date"] in recent_dates])
    baseline = agg([r for r in records if r["date"] in baseline_dates])
    asins = sorted(set(recent) | set(baseline))

    def pct(new, old):
        if old in (None, 0) or new is None:
            return None
        return (new - old) / abs(old)

    results = []
    for asin in asins:
        r = recent.get(asin, {m: 0.0 for m in METRICS})
        b = baseline.get(asin, {m: 0.0 for m in METRICS})
        name = r.get("name") or b.get("name") or asin
        def rate(d, num, den):
            return C.safe_div(d.get(num, 0), d.get(den, 0)) if d and d.get(den) else None
        cvr_r, cvr_b = rate(r, "orders", "sessions"), rate(b, "orders", "sessions")
        aov_r, aov_b = rate(r, "sales", "orders"), rate(b, "sales", "orders")
        acos_r, acos_b = rate(r, "ad_spend", "ad_sales"), rate(b, "ad_spend", "ad_sales")
        tacos_r, tacos_b = rate(r, "ad_spend", "sales"), rate(b, "ad_spend", "sales")
        ad_share_r, ad_share_b = rate(r, "ad_sales", "sales"), rate(b, "ad_sales", "sales")
        ad_ctr_r, ad_ctr_b = rate(r, "ad_clicks", "ad_impressions"), rate(b, "ad_clicks", "ad_impressions")
        ad_cvr_r, ad_cvr_b = rate(r, "ad_orders", "ad_clicks"), rate(b, "ad_orders", "ad_clicks")

        sales_r, sales_b = r.get("sales", 0), b.get("sales", 0)
        sessions_r, sessions_b = r.get("sessions", 0), b.get("sessions", 0)
        c_b = cvr_b or 0
        a_b = aov_b or 0
        c_r = cvr_r or 0
        a_r = aov_r or 0
        eff_sessions = (sessions_r - sessions_b) * c_b * a_b
        eff_cvr = sessions_r * (c_r - c_b) * a_b
        eff_aov = sessions_r * c_r * (a_r - a_b)
        delta_sales = sales_r - sales_b
        # window totals (recent window length)
        win = len(recent_dates)
        total_effect = {"sessions": eff_sessions * win, "cvr": eff_cvr * win, "aov": eff_aov * win}

        signals = []
        def add_sig(name_, value, detail):
            signals.append({"signal": name_, "value": value, "detail": detail})

        ds = pct(sales_r, sales_b)
        if ds is not None and ds <= -0.10:
            add_sig("销售额下滑", ds, f"日均 {sales_b:.2f} → {sales_r:.2f}")
        ss = pct(sessions_r, sessions_b)
        if ss is not None and ss <= -0.20:
            add_sig("会话/流量下滑", ss, f"{sessions_b:.1f} → {sessions_r:.1f}/天")
        cs = pct(cvr_r, cvr_b)
        if cs is not None and cs <= -0.15:
            add_sig("转化率下滑", cs, f"{C.fmt_pct(cvr_b)} → {C.fmt_pct(cvr_r)}")
        aos = pct(aov_r, aov_b)
        if aos is not None and aos <= -0.10:
            add_sig("客单价下滑", aos, f"{aov_b:.2f} → {aov_r:.2f}")
        if r.get("price") and b.get("price"):
            ps = pct(r["price"], b["price"])
            if ps is not None and abs(ps) >= 0.05:
                add_sig("售价变化", ps, f"{b['price']:.2f} → {r['price']:.2f}")
        if r.get("buy_box_pct") is not None and b.get("buy_box_pct") is not None:
            diff = r["buy_box_pct"] - b["buy_box_pct"]
            if diff <= -0.05:
                add_sig("Buy Box 占比下降", diff, f"{C.fmt_pct(b['buy_box_pct'])} → {C.fmt_pct(r['buy_box_pct'])}")
        if r.get("rating") is not None and b.get("rating") is not None:
            diff = r["rating"] - b["rating"]
            if diff <= -0.2:
                add_sig("评分下降", diff, f"{b['rating']:.2f} → {r['rating']:.2f}")
        if r.get("competitor_price") and b.get("competitor_price"):
            cp = pct(r["competitor_price"], b["competitor_price"])
            if cp is not None and cp <= -0.05:
                add_sig("竞品降价", cp, f"{b['competitor_price']:.2f} → {r['competitor_price']:.2f}")
        ads_spend = pct(r.get("ad_spend", 0), b.get("ad_spend", 0))
        if ads_spend is not None and ads_spend <= -0.30:
            add_sig("广告花费收缩", ads_spend, f"{b.get('ad_spend', 0):.2f} → {r.get('ad_spend', 0):.2f}/天")
        ads_sales = pct(r.get("ad_sales", 0), b.get("ad_sales", 0))
        if ads_sales is not None and ads_sales <= -0.30:
            add_sig("广告销售额下滑", ads_sales, f"{b.get('ad_sales', 0):.2f} → {r.get('ad_sales', 0):.2f}/天")
        if ad_ctr_r is not None and ad_ctr_b is not None and ad_ctr_b > 0:
            c = pct(ad_ctr_r, ad_ctr_b)
            if c is not None and c <= -0.20:
                add_sig("广告 CTR 下滑", c, f"{C.fmt_pct(ad_ctr_b)} → {C.fmt_pct(ad_ctr_r)}")
        if ad_cvr_r is not None and ad_cvr_b is not None and ad_cvr_b > 0:
            c = pct(ad_cvr_r, ad_cvr_b)
            if c is not None and c <= -0.20:
                add_sig("广告 CVR 下滑", c, f"{C.fmt_pct(ad_cvr_b)} → {C.fmt_pct(ad_cvr_r)}")
        # stockout / low stock
        stock_days = None
        if r.get("fba_available") is not None and r.get("units", 0) > 0:
            stock_days = r["fba_available"] / r["units"]
            if stock_days < 7:
                add_sig("库存不足", stock_days, f"可售 {r['fba_available']:.0f} 件，约 {stock_days:.1f} 天")

        # top driver
        effects = [("流量（会话）", eff_sessions * win, eff_sessions),
                   ("转化率（CVR）", eff_cvr * win, eff_cvr),
                   ("客单价（AOV）", eff_aov * win, eff_aov)]
        if delta_sales < 0:
            top = min(effects, key=lambda x: x[1])
        else:
            top = max(effects, key=lambda x: x[1])
        top_driver = top[0] if abs(top[1]) > 1e-9 else "无明显变化"

        # verdict & actions
        actions = []
        if ds is not None and ds <= -0.10:
            if top_driver.startswith("流量"):
                verdict = "流量下滑主导"
                actions = ["查自然排名/关键词排名是否掉位、广告曝光是否减少、是否断货或被跟卖",
                           "拉搜索词/广告报告看曝光与点击（调用 amazon-ads-search-term-analysis）"]
            elif top_driver.startswith("转化"):
                verdict = "转化下滑主导"
                actions = ["查价格/Buy Box/评分/差评/竞品降价/Listing 改动",
                           "对照近 7 日差评与竞品价格（调用 amazon-review-insights / amazon-listing-audit）"]
            elif top_driver.startswith("客单价"):
                verdict = "客单价下滑主导"
                actions = ["查是否降价/促销/变体结构变化/优惠券叠加", "核对价格与促销记录"]
            else:
                verdict = "小幅波动"
                actions = ["继续观察 3 天"]
        else:
            verdict = "未达下滑阈值"
            actions = ["继续观察；如环比继续走弱，扩大窗口到 14/28 天"]
        if any(s["signal"] == "库存不足" for s in signals):
            actions.append("库存不足：确认在途/可补货量（调用 amazon-replenishment）")
        if any(s["signal"] == "评分下降" for s in signals):
            actions.append("评分下降：查看最新差评（调用 amazon-review-insights）")
        if any(s["signal"] == "竞品降价" for s in signals):
            actions.append("竞品降价：评估是否跟价/加券/加强卖点")
        if any(s["signal"] in ("广告花费收缩", "广告销售额下滑", "广告 CTR 下滑", "广告 CVR 下滑") for s in signals):
            actions.append("广告侧异常：拉广告报告诊断（调用 amazon-ads-search-term-analysis）")

        results.append({
            "asin": asin, "name": name,
            "recent_dates": [d.isoformat() for d in recent_dates],
            "baseline_dates": [d.isoformat() for d in baseline_dates],
            "sales_recent_daily": round(sales_r, 2), "sales_baseline_daily": round(sales_b, 2),
            "sales_change": ds, "sales_delta_window": round(delta_sales * win, 2),
            "sessions_recent": round(sessions_r, 1), "sessions_baseline": round(sessions_b, 1), "sessions_change": ss,
            "orders_recent": round(r.get("orders", 0), 1), "orders_baseline": round(b.get("orders", 0), 1),
            "cvr_recent": cvr_r, "cvr_baseline": cvr_b, "cvr_change": cs,
            "aov_recent": aov_r, "aov_baseline": aov_b, "aov_change": aos,
            "ad_spend_recent": round(r.get("ad_spend", 0), 2), "ad_spend_baseline": round(b.get("ad_spend", 0), 2),
            "ad_sales_recent": round(r.get("ad_sales", 0), 2), "ad_sales_baseline": round(b.get("ad_sales", 0), 2),
            "acos_recent": acos_r, "acos_baseline": acos_b, "tacos_recent": tacos_r, "tacos_baseline": tacos_b,
            "ad_sales_share_recent": ad_share_r, "ad_sales_share_baseline": ad_share_b,
            "price_recent": r.get("price"), "price_baseline": b.get("price"),
            "buy_box_recent": r.get("buy_box_pct"), "buy_box_baseline": b.get("buy_box_pct"),
            "rating_recent": r.get("rating"), "rating_baseline": b.get("rating"),
            "competitor_price_recent": r.get("competitor_price"), "competitor_price_baseline": b.get("competitor_price"),
            "stock_days": stock_days,
            "effect_sessions": round(eff_sessions * win, 2), "effect_cvr": round(eff_cvr * win, 2),
            "effect_aov": round(eff_aov * win, 2),
            "top_driver": top_driver, "verdict": verdict, "signals": signals, "actions": actions,
            "daily_sales_recent": [round(x.get("sales", 0), 2) for x in
                                   [next((rr for rr in records if rr["asin"] == asin and rr["date"] == d), {}) for d in recent_dates]],
            "daily_sales_baseline": [round(x.get("sales", 0), 2) for x in
                                     [next((rr for rr in records if rr["asin"] == asin and rr["date"] == d), {}) for d in baseline_dates]],
        })

    results.sort(key=lambda x: (x["sales_change"] if x["sales_change"] is not None else 0))

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    summary = {"asin_count": len(results), "recent_dates": [d.isoformat() for d in recent_dates],
               "baseline_dates": [d.isoformat() for d in baseline_dates],
               "declining_asins": [x["asin"] for x in results if x["sales_change"] is not None and x["sales_change"] <= -0.10],
               "worst": results[0]["asin"] if results else None}
    C.write_json(os.path.join(outdir, "sales_diagnosis.json"), {"summary": summary, "asin": results})

    # Excel
    ov_rows = []
    for x in results:
        ov_rows.append([x["asin"], x["name"], x["sales_baseline_daily"], x["sales_recent_daily"], x["sales_change"],
                        x["sessions_baseline"], x["sessions_recent"], x["sessions_change"],
                        x["cvr_baseline"], x["cvr_recent"], x["cvr_change"],
                        x["aov_baseline"], x["aov_recent"], x["aov_change"],
                        x["top_driver"], x["verdict"], "；".join(s["signal"] for s in x["signals"])])
    cmp_rows = []
    for x in results:
        for label, key in [("日均销售额", "sales"), ("日均会话", "sessions"), ("CVR", "cvr"), ("AOV", "aov"),
                           ("广告花费/天", "ad_spend"), ("广告销售额/天", "ad_sales"), ("ACOS", "acos"), ("TACOS", "tacos"),
                           ("广告销售占比", "ad_sales_share")]:
            cmp_rows.append([x["asin"], label, x.get(key + "_baseline"), x.get(key + "_recent"),
                             pct(x.get(key + "_recent"), x.get(key + "_baseline"))])
        cmp_rows.append([x["asin"], "售价", x.get("price_baseline"), x.get("price_recent"), None])
        cmp_rows.append([x["asin"], "Buy Box 占比", x.get("buy_box_baseline"), x.get("buy_box_recent"), None])
        cmp_rows.append([x["asin"], "评分", x.get("rating_baseline"), x.get("rating_recent"), None])
        cmp_rows.append([x["asin"], "竞品价格", x.get("competitor_price_baseline"), x.get("competitor_price_recent"), None])
        cmp_rows.append([x["asin"], "库存可售天数", None, x.get("stock_days"), None])
    eff_rows = [[x["asin"], x["sales_delta_window"], x["effect_sessions"], x["effect_cvr"], x["effect_aov"], x["top_driver"]]
                for x in results]
    sig_rows = [[x["asin"], s["signal"], s["value"], s["detail"]] for x in results for s in x["signals"]]
    act_rows = [[x["asin"], x["verdict"]] + [a for a in x["actions"][:4]] for x in results]

    sheets = [
        {"name": "01-诊断总览", "headers": ["ASIN", "产品", "基期日均销售额", "近期日均销售额", "变化", "基期会话", "近期会话", "会话变化",
                                            "基期CVR", "近期CVR", "CVR变化", "基期AOV", "近期AOV", "AOV变化", "首要归因", "结论", "异常信号"],
         "rows": ov_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_PCT, 6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_PCT,
                                      9: C.FMT_PCT, 10: C.FMT_PCT, 11: C.FMT_PCT, 12: C.FMT_MONEY, 13: C.FMT_MONEY, 14: C.FMT_PCT},
         "widths": [14, 24, 12, 12, 8, 9, 9, 8, 8, 8, 8, 9, 9, 8, 14, 16, 30]},
        {"name": "02-指标对比", "headers": ["ASIN", "指标", "基期", "近期", "变化"], "rows": cmp_rows,
         "formats": {3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_PCT}},
        {"name": "03-归因分解", "headers": ["ASIN", "销售额变化(窗口)", "流量效应", "转化率效应", "客单价效应", "首要归因"], "rows": eff_rows,
         "formats": {2: C.FMT_MONEY, 3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_MONEY}},
        {"name": "04-异常信号", "headers": ["ASIN", "信号", "数值/变化", "明细"], "rows": sig_rows,
         "formats": {3: C.FMT_2}},
        {"name": "05-行动清单", "headers": ["ASIN", "结论", "动作1", "动作2", "动作3", "动作4"], "rows": act_rows},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["基期 / 近期", f"近期=最近 {len(recent_dates)} 天，基期=之前 {len(baseline_dates)} 天；均为日均值"],
            ["销售额分解", "销售额 = 会话 × CVR × AOV；三效应相加 = 日均销售额变化 × 近期天数"],
            ["阈值", "销售额 ≤−10%、会话 ≤−20%、CVR ≤−15%、AOV ≤−10%、售价 ±5%、Buy Box −5pp、评分 −0.2、竞品降价 −5%、广告花费/销售额 −30%、CTR/CVR −20%"],
            ["自动化程度", "上传分析：只输出归因与建议，不自动改价/改广告"],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "sales_diagnosis.xlsx"), sheets, title="销量下滑诊断")

    # Markdown
    lines = ["# 销量下滑诊断简报（老板版）", "",
             f"**窗口**：近期 {len(recent_dates)} 天（{recent_dates[0]} ~ {recent_dates[-1]}） vs 基期 {len(baseline_dates)} 天",
             "", "| ASIN | 产品 | 基期日均销售额 | 近期日均销售额 | 变化 | 首要归因 | 结论 |",
             "|---|---|---:|---:|---:|---|---|"]
    for x in results:
        lines.append(f"| {x['asin']} | {x['name']} | {x['sales_baseline_daily']:.2f} | {x['sales_recent_daily']:.2f} | "
                     f"{C.fmt_pct(x['sales_change'])} | {x['top_driver']} | {x['verdict']} |")
    lines += ["", "## 最需要处理的 ASIN", ""]
    for x in results[:3]:
        lines.append(f"### {x['asin']}（{x['verdict']}）")
        lines.append(f"- 销售额：{x['sales_baseline_daily']:.2f} → {x['sales_recent_daily']:.2f}/天（{C.fmt_pct(x['sales_change'])}），窗口影响约 {x['sales_delta_window']:.2f}")
        lines.append(f"- 分解：流量 {x['effect_sessions']:.2f}；转化率 {x['effect_cvr']:.2f}；客单价 {x['effect_aov']:.2f}")
        if x["signals"]:
            lines.append("- 信号：" + "；".join(f"{s['signal']}（{s['detail']}）" for s in x["signals"]))
        for a in x["actions"][:4]:
            lines.append(f"- 动作：{a}")
        lines.append("")
    lines.append("> 结论基于上传的聚合数据；具体原因需结合广告搜索词、评论、竞品价格等进一步验证。")
    C.write_text(os.path.join(outdir, "sales_diagnosis_report.md"), "\n".join(lines))

    print(f"ASINs: {len(results)}  Declining: {summary['declining_asins']}")
    for x in results:
        print(f"  {x['asin']} {x['verdict']} sales {x['sales_baseline_daily']:.2f}->{x['sales_recent_daily']:.2f} ({C.fmt_pct(x['sales_change'])}) top={x['top_driver']} effects S={x['effect_sessions']} C={x['effect_cvr']} A={x['effect_aov']}")
    print("Wrote:", os.path.join(outdir, "sales_diagnosis.xlsx"), "| sales_diagnosis_report.md | sales_diagnosis.json")


if __name__ == "__main__":
    main()
