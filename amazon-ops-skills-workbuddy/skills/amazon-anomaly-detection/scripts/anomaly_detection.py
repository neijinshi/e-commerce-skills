#!/usr/bin/env python3
"""Business anomaly detection (经营异常诊断).

Usage:
    python3 anomaly_detection.py --input daily.csv --outdir out --window 14 --z-threshold 3.5
    python3 anomaly_detection.py --input daily.csv --inspect

Outputs: anomaly_detection.xlsx, anomaly_detection.json, anomaly_detection.md
"""
import argparse
import os
import statistics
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
    "price": ["price", "售价", "价格", "平均售价"],
    "rating": ["rating", "评分", "星级"],
    "fba_available": ["fba_available", "fba库存", "可售库存", "库存"],
    "refund_amount": ["refund_amount", "退款金额", "退货金额"],
}

METRIC_CFG = {
    "sales": {"cn": "销售额", "min_rel": 0.20, "dirs": (-1, 1), "skill": "amazon-sales-diagnosis",
              "cause": "断货/广告停投/排名下滑/竞品降价/Buy Box 丢失"},
    "sessions": {"cn": "会话", "min_rel": 0.25, "dirs": (-1, 1), "skill": "amazon-sales-diagnosis / amazon-ranking-diagnosis",
                 "cause": "自然排名下滑/广告曝光减少/断货/被跟卖"},
    "cvr": {"cn": "转化率", "min_rel": 0.25, "dirs": (-1,), "skill": "amazon-listing-audit",
            "cause": "价格变动/差评/主图或 Listing 被改/竞品促销"},
    "acos": {"cn": "ACOS", "min_rel": 0.30, "dirs": (1,), "skill": "amazon-ads-search-term-analysis",
             "cause": "搜索词变差/竞价被抬/转化率下降/广告位变化"},
    "price": {"cn": "售价", "min_rel": 0.03, "dirs": (-1, 1), "skill": "amazon-pricing-strategy",
              "cause": "改价/促销/跟卖压价/优惠券生效"},
    "rating": {"cn": "评分", "min_rel": 0.0, "dirs": (-1,), "skill": "amazon-review-insights",
               "cause": "新增差评/质量问题/描述不符"},
    "refund_amount": {"cn": "退款金额", "min_rel": 0.50, "dirs": (1,), "skill": "amazon-return-analysis",
                      "cause": "质量问题/描述不符/物流破损"},
}


def robust_z(x, baseline):
    if not baseline:
        return None, None, None
    med = statistics.median(baseline)
    mad = statistics.median([abs(v - med) for v in baseline])
    if mad > 0:
        return med, mad, 0.6745 * (x - med) / mad
    mean_ad = sum(abs(v - med) for v in baseline) / len(baseline)
    if mean_ad > 0:
        return med, mean_ad, 0.7979 * (x - med) / mean_ad
    return med, 0.0, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--window", type=int, default=14)
    ap.add_argument("--z-threshold", type=float, default=3.5)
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
    series = defaultdict(list)
    for r in raw_rows:
        d = C.parse_date(C.col(r, col["date"], None))
        if not d:
            continue
        asin = str(C.col(r, col["asin"], "")).strip() or str(C.col(r, col["sku"], "")).strip() or "UNKNOWN"
        rec = {"date": d, "name": str(C.col(r, col["product_name"], "")).strip()}
        for f in ("sessions", "orders", "units", "sales", "ad_spend", "ad_sales", "price", "rating", "fba_available", "refund_amount"):
            rec[f] = C.to_num(C.col(r, col[f], None), None) if col[f] else None
        series[asin].append(rec)
    if not series:
        raise SystemExit("No dated rows.")
    all_dates = sorted({r["date"] for recs in series.values() for r in recs})
    latest = all_dates[-1]
    if len(all_dates) < 7:
        warnings.append(f"数据仅 {len(all_dates)} 天（<7 天），基线可能不稳定。")

    anomalies = []
    detail = []
    for asin, recs in series.items():
        recs.sort(key=lambda x: x["date"])
        by_date = {r["date"]: r for r in recs}
        today = by_date.get(latest)
        if not today:
            continue
        base_recs = [r for r in recs if r["date"] < latest][-args.window:]

        def base_vals(f):
            return [r[f] for r in base_recs if r.get(f) is not None]

        # derive per-day metrics
        def derive(r, f):
            if f == "cvr":
                if r.get("sessions") and r.get("orders") is not None:
                    return (r["orders"] or 0) / r["sessions"]
                return None
            if f == "acos":
                if r.get("ad_spend") is not None and r.get("ad_sales"):
                    return r["ad_spend"] / r["ad_sales"]
                return None
            return r.get(f)

        base_sales = base_vals("sales")
        base_sessions = base_vals("sessions")
        base_orders = base_vals("orders")
        base_cvr = [derive(r, "cvr") for r in base_recs]
        base_cvr = [v for v in base_cvr if v is not None]
        base_aov = [(r["sales"] / r["orders"]) for r in base_recs if r.get("orders") and r.get("sales") is not None]
        med_sales = statistics.median(base_sales) if base_sales else None
        med_sessions = statistics.median(base_sessions) if base_sessions else None
        med_cvr = statistics.median(base_cvr) if base_cvr else None
        med_aov = statistics.median(base_aov) if base_aov else None

        row = {"asin": asin, "name": today["name"], "date": latest.isoformat(),
               "sales": today["sales"], "base_sales": med_sales,
               "sessions": today.get("sessions"), "base_sessions": med_sessions,
               "cvr": round(derive(today, "cvr"), 4) if derive(today, "cvr") is not None else None,
               "base_cvr": round(med_cvr, 4) if med_cvr is not None else None,
               "acos": round(derive(today, "acos"), 4) if derive(today, "acos") is not None else None,
               "base_acos": round(statistics.median([derive(r, "acos") for r in base_recs if derive(r, "acos") is not None]), 4) if any(derive(r, "acos") is not None for r in base_recs) else None,
               "price": today.get("price"), "rating": today.get("rating"), "fba_available": today.get("fba_available")}
        detail.append(row)

        def add(metric, cur, base, rel, z, direction, impact, cause, skill):
            cfg = METRIC_CFG[metric]
            severity = 3 if (z is not None and abs(z) >= args.z_threshold * 2) or (rel is not None and abs(rel) >= 0.5) else (2 if (z is not None and abs(z) >= args.z_threshold * 1.5) or (rel is not None and abs(rel) >= 0.3) else 1)
            anomalies.append({
                "asin": asin, "name": today["name"], "metric": metric, "metric_cn": cfg["cn"],
                "direction": direction, "current": round(cur, 4) if isinstance(cur, float) else cur,
                "baseline": round(base, 4) if isinstance(base, float) else base,
                "change": round(rel, 4) if rel is not None else None,
                "z_score": round(z, 2) if z is not None else None,
                "severity": severity, "impact": round(impact, 2) if impact is not None else None,
                "cause": cause, "next_skill": skill,
            })

        for metric in ("sales", "sessions", "cvr", "acos", "price", "rating", "refund_amount"):
            cfg = METRIC_CFG[metric]
            cur = derive(today, metric)
            if cur is None:
                continue
            base_series = [derive(r, metric) for r in base_recs]
            base_series = [v for v in base_series if v is not None]
            if len(base_series) < 3:
                continue
            med, mad, z = robust_z(cur, base_series)
            rel = C.pct_change(cur, med) if med else None
            direction = 1 if cur > med else -1
            if direction not in cfg["dirs"]:
                continue
            if rel is None:
                continue
            # rating uses absolute delta
            if metric == "rating":
                trigger = (med - cur) >= 0.2
                rel_abs = med - cur
            else:
                trigger_z = z is not None and abs(z) > args.z_threshold
                trigger_rel = abs(rel) >= cfg["min_rel"]
                if metric == "acos":
                    trigger_z = trigger_z and cur > med
                    trigger_rel = (rel >= cfg["min_rel"]) or (cur > args.target_acos * 1.5 and cur > med * 1.15)
                # baseline with zero variance (MAD=0) -> rely on relative change only
                trigger = trigger_rel if z is None else (trigger_z and trigger_rel)
            if not trigger:
                continue
            # impact
            impact = None
            if metric == "sales":
                impact = abs(cur - med)
            elif metric == "sessions" and direction < 0 and med_sessions and med_cvr and med_aov:
                impact = max(0.0, (med - cur) * med_cvr * med_aov)
            elif metric == "sessions" and direction > 0 and med_cvr and med_aov:
                impact = (cur - med) * med_cvr * med_aov
            elif metric == "cvr" and med_cvr and today.get("sessions") and med_aov:
                impact = max(0.0, today["sessions"] * (med_cvr - cur) * med_aov)
            elif metric == "acos" and today.get("ad_spend") is not None and today.get("ad_sales") is not None:
                impact = max(0.0, today["ad_spend"] - today["ad_sales"] * args.target_acos)
            elif metric == "refund_amount":
                impact = max(0.0, cur - med)
            elif metric == "price" and today.get("units"):
                impact = abs(cur - med) * today["units"]
            add(metric, cur, med, rel_abs if metric == "rating" else rel, z, "下降" if direction < 0 else "上升",
                impact, cfg["cause"], cfg["skill"])

        # stock low rule
        if today.get("fba_available") is not None:
            units_series = [r["units"] for r in base_recs if r.get("units") is not None]
            if units_series:
                daily_units = sum(units_series) / len(units_series)
                if daily_units > 0 and today["fba_available"] / daily_units < 7:
                    days = today["fba_available"] / daily_units
                    price = today.get("price") or ((med_sales / max(1.0, sum(units_series) / len(units_series))) if med_sales else 0)
                    impact = max(0.0, (7 - days) * daily_units * price)
                    anomalies.append({
                        "asin": asin, "name": today["name"], "metric": "fba_available", "metric_cn": "库存",
                        "direction": "偏低", "current": today["fba_available"], "baseline": round(daily_units * 7, 1),
                        "change": None, "z_score": None, "severity": 3, "impact": round(impact, 2),
                        "cause": f"可售天数仅 {days:.1f} 天（<7 天）", "next_skill": "amazon-replenishment",
                    })

    # score & sort
    max_imp = max([a["impact"] or 0 for a in anomalies] + [1.0])
    for a in anomalies:
        a["priority_score"] = round(a["severity"] * 10 + (a["impact"] or 0) / max_imp * 40, 1)
    anomalies.sort(key=lambda x: (-x["priority_score"], x["asin"]))
    from collections import Counter
    by_type = dict(Counter(a["metric_cn"] for a in anomalies))
    summary = {
        "report_date": latest.isoformat(),
        "asin_count": len(detail),
        "data_days": len(all_dates),
        "anomaly_count": len(anomalies),
        "high_count": sum(1 for a in anomalies if a["severity"] >= 3),
        "total_impact": round(sum((a["impact"] or 0) for a in anomalies), 2),
        "top_anomaly": {"asin": anomalies[0]["asin"], "metric": anomalies[0]["metric_cn"], "direction": anomalies[0]["direction"],
                        "impact": anomalies[0]["impact"], "next_skill": anomalies[0]["next_skill"]} if anomalies else None,
        "by_type": by_type,
        "warnings": warnings,
    }
    payload = {"summary": summary, "anomalies": anomalies, "detail": detail}

    an_rows = [[a["priority_score"], a["severity"], a["asin"], a["name"], a["metric_cn"], a["direction"], a["baseline"],
                a["current"], a["change"], a["z_score"], a["impact"], a["cause"], a["next_skill"]] for a in anomalies]
    det_rows = [[d["asin"], d["name"], d["sales"], d["base_sales"], d["sessions"], d["base_sessions"], d["cvr"], d["base_cvr"],
                 d["acos"], d["base_acos"], d["price"], d["rating"], d["fba_available"]] for d in detail]

    sheets = [
        {"name": "01-异常总览", "headers": ["指标", "数值"], "rows": [
            ["报告日期", summary["report_date"]], ["ASIN 数", summary["asin_count"]], ["数据天数", summary["data_days"]],
            ["异常条数", summary["anomaly_count"]], ["高严重度条数", summary["high_count"]],
            ["合计预估影响金额", summary["total_impact"]],
            ["最严重异常", f"{anomalies[0]['asin']} {anomalies[0]['metric_cn']}{anomalies[0]['direction']}（影响 {anomalies[0]['impact']}）→ {anomalies[0]['next_skill']}" if anomalies else "无"],
        ] + [[f"按指标：{k}", v] for k, v in by_type.items()], "widths": [22, 70]},
        {"name": "02-异常清单", "headers": ["优先级分", "严重度", "ASIN", "产品", "指标", "方向", "基线", "当日", "变化", "修正Z", "预估影响金额", "可能原因", "下一步技能"],
         "rows": an_rows, "formats": {1: C.FMT_1, 2: C.FMT_INT, 7: C.FMT_2, 8: C.FMT_2, 9: C.FMT_PCT, 10: C.FMT_2, 11: C.FMT_MONEY},
         "widths": [9, 6, 12, 20, 9, 6, 9, 9, 8, 7, 11, 36, 30]},
        {"name": "03-ASIN最新vs基线", "headers": ["ASIN", "产品", "当日销售额", "基线销售额", "当日会话", "基线会话", "当日CVR", "基线CVR",
                                            "当日ACOS", "基线ACOS", "售价", "评分", "可售库存"],
         "rows": det_rows, "formats": {3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_INT, 6: C.FMT_1, 7: C.FMT_PCT, 8: C.FMT_PCT,
                                       9: C.FMT_PCT, 10: C.FMT_PCT, 11: C.FMT_2, 12: C.FMT_2, 13: C.FMT_INT},
         "widths": [12, 20, 11, 11, 8, 8, 8, 8, 9, 9, 8, 6, 8]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["方法", f"前 {args.window} 天滚动中位数 + MAD 修正 Z 分数；阈值 {args.z_threshold}"],
            ["目标 ACOS", f"{args.target_acos:.0%}"],
            ["自动化程度", "上传分析：只输出异常诊断与下一步建议"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 经营异常诊断", "",
          (f"**一句话结论**：{summary['report_date']} 检出 {summary['anomaly_count']} 条异常（高严重度 {summary['high_count']} 条），"
           f"合计预估影响 {C.fmt_money(summary['total_impact'])}；最严重：{anomalies[0]['asin']} {anomalies[0]['metric_cn']}{anomalies[0]['direction']}"
           f"（{anomalies[0]['baseline']} → {anomalies[0]['current']}）→ {anomalies[0]['next_skill']}。" if anomalies else
           f"**一句话结论**：{summary['report_date']} 未检出统计显著异常。"), "",
          "## 异常清单", ""]
    if anomalies:
        md += C.md_table(["ASIN", "指标", "方向", "基线", "当日", "变化", "影响金额", "可能原因", "下一步"],
                         [[a["asin"], a["metric_cn"], a["direction"], C.fmt_num(a["baseline"], 2), C.fmt_num(a["current"], 2),
                           C.fmt_pct(a["change"]) if a["metric_cn"] != "评分" else C.fmt_num(a["change"], 2),
                           C.fmt_money(a["impact"]), a["cause"], a["next_skill"]] for a in anomalies[:20]],
                         ["l", "l", "l", "r", "r", "r", "r", "l", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 统计异常只说明“偏离日常”，需结合大促/断货/改价等运营日历确认原因。"]

    C.write_outputs(args.outdir, "anomaly_detection", sheets, payload, md, title="经营异常诊断")
    print(f"Anomaly detection: date={latest} asins={len(detail)} anomalies={len(anomalies)} total_impact={summary['total_impact']:.2f}")
    for a in anomalies[:6]:
        print(f"  {a['asin']} {a['metric_cn']}{a['direction']} base={a['baseline']} cur={a['current']} z={a['z_score']} impact={a['impact']} -> {a['next_skill']}")
    print("Wrote:", os.path.join(args.outdir, "anomaly_detection.xlsx"), "| anomaly_detection.md | anomaly_detection.json")


if __name__ == "__main__":
    main()
