#!/usr/bin/env python3
"""Competitor change monitor (竞品动态监控).

Usage:
    python3 competitor_monitor.py --input current.csv --previous previous.csv --outdir out
    python3 competitor_monitor.py --input snapshots_long.csv --outdir out   # date column with >=2 dates
    python3 competitor_monitor.py --input current.csv --previous prev.csv --inspect

Outputs: competitor_monitor.xlsx, competitor_monitor.json, competitor_monitor.md
"""
import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "title", "产品名称", "品名"],
    "price": ["price", "售价", "价格"],
    "rating": ["rating", "评分", "星级"],
    "reviews": ["reviews", "评论数", "评价数", "review_count"],
    "bsr": ["bsr", "best_sellers_rank", "类目排名", "排名"],
    "monthly_sales": ["monthly_sales", "月销量", "月销售量", "30天销量"],
    "coupon": ["coupon", "优惠券", "促销", "promotion"],
    "a_plus": ["a_plus", "a+", "aplus", "是否有a+"],
    "video": ["video", "视频", "是否有视频"],
    "date": ["date", "日期", "snapshot_date", "快照日期", "统计日期"],
    "brand": ["brand", "品牌"],
}


def load_snapshot(path):
    headers, raw = C.read_table(path)
    col = C.resolve_columns(headers, ALIASES)
    rows = []
    for i, r in enumerate(raw, 1):
        asin = str(C.col(r, col["asin"], "")).strip()
        if not asin:
            continue
        rows.append({
            "asin": asin,
            "name": str(C.col(r, col["product_name"], "")).strip(),
            "brand": str(C.col(r, col["brand"], "")).strip(),
            "price": C.to_num(C.col(r, col["price"], None), None) if col["price"] else None,
            "rating": C.to_num(C.col(r, col["rating"], None), None) if col["rating"] else None,
            "reviews": C.to_num(C.col(r, col["reviews"], None), None) if col["reviews"] else None,
            "bsr": C.to_num(C.col(r, col["bsr"], None), None) if col["bsr"] else None,
            "monthly_sales": C.to_num(C.col(r, col["monthly_sales"], None), None) if col["monthly_sales"] else None,
            "coupon": (str(C.col(r, col["coupon"], "")).strip() if col["coupon"] else ""),
            "a_plus": C.parse_bool(C.col(r, col["a_plus"], None), False) if col["a_plus"] else None,
            "video": C.parse_bool(C.col(r, col["video"], None), False) if col["video"] else None,
            "date": C.parse_date(C.col(r, col["date"], None)) if col["date"] else None,
        })
    return col, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--previous", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--price-threshold", type=float, default=0.03)
    ap.add_argument("--bsr-threshold", type=float, default=0.20)
    ap.add_argument("--rating-threshold", type=float, default=0.2)
    ap.add_argument("--sales-threshold", type=float, default=0.30)
    ap.add_argument("--reviews-surge", type=float, default=100.0)
    ap.add_argument("--elasticity", type=float, default=1.5)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    col, cur_rows = load_snapshot(args.input)
    if args.inspect:
        C.inspect_columns(col)
        return
    if not col["asin"]:
        raise SystemExit("Need asin column. Run --inspect.")
    if not col["price"]:
        raise SystemExit("Need price column. Run --inspect.")
    if not cur_rows:
        raise SystemExit("No rows in current snapshot.")

    if args.previous:
        pcol, prev_rows = load_snapshot(args.previous)
        cur_date = max([r["date"] for r in cur_rows if r["date"]], default=None)
        prev_date = max([r["date"] for r in prev_rows if r["date"]], default=None)
    else:
        dated = [r for r in cur_rows if r["date"]]
        dates = sorted({r["date"] for r in dated})
        if len(dates) < 2:
            raise SystemExit("Need --previous file, or a date column covering >=2 dates.")
        cur_date, prev_date = dates[-1], dates[-2]
        prev_rows = [r for r in cur_rows if r["date"] == prev_date]
        cur_rows = [r for r in cur_rows if r["date"] == cur_date]
        pcol = col

    prev_by = {}
    for r in prev_rows:
        prev_by[r["asin"]] = r

    events = []
    detail_rows = []
    for c in cur_rows:
        p = prev_by.get(c["asin"])
        row = [c["asin"], c["name"] or (p["name"] if p else ""), c["price"],
               p["price"] if p else None, None, c["rating"], p["rating"] if p else None,
               c["bsr"], p["bsr"] if p else None, c["monthly_sales"], p["monthly_sales"] if p else None]
        if not p:
            for ev_type in []:
                pass
            events.append({"asin": c["asin"], "name": c["name"], "type": "新进监控", "prev": "—", "cur": "—",
                           "change": None, "severity": 1, "impact": None,
                           "detail": "上期快照中无此 ASIN（新增竞品或新上榜）", "suggestion": "确认是否新上架/新进榜，评估威胁"})
            detail_rows.append(row + ["新进监控"])
            continue
        changes = []
        # price
        if c["price"] and p["price"] and p["price"] > 0:
            chg = (c["price"] - p["price"]) / p["price"]
            row[4] = chg
            if abs(chg) >= args.price_threshold:
                sev = 3 if abs(chg) >= 0.10 else (2 if abs(chg) >= 0.05 else 1)
                direction = "降价" if chg < 0 else "涨价"
                est_sales = -chg * args.elasticity
                changes.append({"type": f"竞品{direction}", "severity": sev,
                                "detail": f"{p['price']:.2f} → {c['price']:.2f}（{chg:+.1%}），预估对方销量变化 {est_sales:+.0%}",
                                "impact": abs(chg) * (c["monthly_sales"] or 0) * (c["price"] or 0) if c["monthly_sales"] else None,
                                "suggestion": ("评估是否跟价/用优惠券应对，避免 Buy Box 与转化流失" if chg < 0
                                               else "对方提价，可观察是否跟进提价或抢量")})
        # rating
        if c["rating"] is not None and p["rating"] is not None:
            delta = c["rating"] - p["rating"]
            if abs(delta) >= args.rating_threshold - 1e-9:
                sev = 3 if abs(delta) >= 0.4 else 2
                changes.append({"type": "评分下降" if delta < 0 else "评分上升", "severity": sev,
                                "detail": f"{p['rating']:.2f} → {c['rating']:.2f}（{delta:+.2f}）",
                                "impact": None,
                                "suggestion": "查看最新差评（对方出问题是我方机会）" if delta < 0 else "对方口碑提升，检查自家差评与评分"})
        # reviews
        if c["reviews"] is not None and p["reviews"] is not None and (c["reviews"] - p["reviews"]) >= args.reviews_surge:
            changes.append({"type": "评论激增", "severity": 2,
                            "detail": f"{p['reviews']:.0f} → {c['reviews']:.0f}（+{c['reviews'] - p['reviews']:.0f}）",
                            "impact": None, "suggestion": "确认是否上 Vine/站外/合并变体，评估评论壁垒提升"})
        # bsr
        if c["bsr"] and p["bsr"] and p["bsr"] > 0:
            chg = (c["bsr"] - p["bsr"]) / p["bsr"]
            if abs(chg) >= args.bsr_threshold:
                sev = 3 if abs(chg) >= 0.40 else 2
                if c["bsr"] < p["bsr"]:
                    changes.append({"type": "BSR 上升（排名变好）", "severity": sev,
                                    "detail": f"BSR {p['bsr']:.0f} → {c['bsr']:.0f}（{chg:+.1%}）",
                                    "impact": None, "suggestion": "对方排名上升：查其广告/促销/评论动作"})
                else:
                    changes.append({"type": "BSR 下降（排名变差）", "severity": sev,
                                    "detail": f"BSR {p['bsr']:.0f} → {c['bsr']:.0f}（{chg:+.1%}）",
                                    "impact": None, "suggestion": "可能断货或降权：确认对方库存与广告，抓抢量窗口"})
        # sales
        if c["monthly_sales"] and p["monthly_sales"] and p["monthly_sales"] > 0:
            chg = (c["monthly_sales"] - p["monthly_sales"]) / p["monthly_sales"]
            if abs(chg) >= args.sales_threshold:
                changes.append({"type": "月销变化", "severity": 3,
                                "detail": f"{p['monthly_sales']:.0f} → {c['monthly_sales']:.0f}（{chg:+.1%}）",
                                "impact": abs(c["monthly_sales"] - p["monthly_sales"]) * (c["price"] or 0),
                                "suggestion": "查看对方流量与促销来源，判断是短期活动还是趋势"})
        # coupon
        if (c["coupon"] or "") != (p["coupon"] or ""):
            changes.append({"type": "优惠券/促销变化", "severity": 2,
                            "detail": f"'{p['coupon'] or '无'}' → '{c['coupon'] or '无'}'",
                            "impact": None,
                            "suggestion": "促销期间对方转化会提升：评估是否用优惠券/秒杀应对"})
        # a_plus / video
        for key, label in (("a_plus", "A+"), ("video", "视频")):
            if p.get(key) is not None and c.get(key) is not None and (not p[key]) and c[key]:
                changes.append({"type": f"新增{label}", "severity": 1,
                                "detail": f"{label}：无 → 有", "impact": None,
                                "suggestion": f"对方补齐{label}，检查自家是否缺失"})
        # title
        if p["name"] and c["name"] and p["name"].strip() != c["name"].strip():
            changes.append({"type": "标题修改", "severity": 1,
                            "detail": f"'{p['name'][:40]}…' → '{c['name'][:40]}…'",
                            "impact": None, "suggestion": "对比新旧标题关键词变化，判断对方是否在抢核心词"})
        if not changes:
            detail_rows.append(row + ["无变化"])
            continue
        max_sev = max(x["severity"] for x in changes)
        detail_rows.append(row + ["；".join(x["type"] for x in changes)])
        for ch in changes:
            events.append({"asin": c["asin"], "name": c["name"] or p["name"], "type": ch["type"],
                           "prev": None, "cur": None, "change": None, "severity": ch["severity"],
                           "impact": ch["impact"], "detail": ch["detail"], "suggestion": ch["suggestion"]})

    # severity score: severity*10 + normalized impact*20
    max_imp = max([e["impact"] or 0 for e in events] + [1.0])
    for e in events:
        e["severity_score"] = round(e["severity"] * 10 + (e["impact"] or 0) / max_imp * 20, 1)
    events.sort(key=lambda x: (-x["severity_score"], x["asin"]))

    changed_asins = sorted({e["asin"] for e in events if e["type"] != "新进监控"})
    high_events = [e for e in events if e["severity"] >= 3]
    summary = {
        "current_date": cur_date.isoformat() if cur_date else None,
        "previous_date": prev_date.isoformat() if prev_date else None,
        "compared_count": len(cur_rows),
        "matched_count": sum(1 for c in cur_rows if c["asin"] in prev_by),
        "changed_asin_count": len(changed_asins),
        "event_count": len(events),
        "high_severity_count": len(high_events),
        "top_event": events[0] if events else None,
        "changed_asins": changed_asins,
        "thresholds": {"price": args.price_threshold, "bsr": args.bsr_threshold,
                       "rating": args.rating_threshold, "sales": args.sales_threshold,
                       "elasticity": args.elasticity},
    }
    payload = {"summary": summary, "events": events,
               "detail": [{"asin": r[0], "name": r[1], "price_cur": r[2], "price_prev": r[3], "price_change": r[4],
                           "rating_cur": r[5], "rating_prev": r[6], "bsr_cur": r[7], "bsr_prev": r[8],
                           "sales_cur": r[9], "sales_prev": r[10], "changes": r[11]} for r in detail_rows]}

    sheets = [
        {"name": "01-异动总览", "headers": ["项目", "数值"], "rows": [
            ["本期日期", summary["current_date"] or "—"], ["上期日期", summary["previous_date"] or "—"],
            ["对比 ASIN 数", summary["compared_count"]], ["匹配上期数", summary["matched_count"]],
            ["有异动 ASIN 数", summary["changed_asin_count"]], ["异动事件数", summary["event_count"]],
            ["高严重度事件数", summary["high_severity_count"]],
            ["最优先事件", f"{events[0]['asin']} {events[0]['type']}：{events[0]['detail']}" if events else "无"],
        ], "widths": [18, 80]},
        {"name": "02-异动清单", "headers": ["严重度分", "严重度", "ASIN", "产品", "异动类型", "变化详情", "预估影响金额", "应对建议"],
         "rows": [[e["severity_score"], e["severity"], e["asin"], e["name"], e["type"], e["detail"], e["impact"], e["suggestion"]] for e in events],
         "formats": {1: C.FMT_1, 2: C.FMT_INT, 7: C.FMT_MONEY}, "widths": [10, 7, 14, 26, 18, 40, 12, 44]},
        {"name": "03-全量对比明细", "headers": ["ASIN", "产品", "本期价", "上期价", "价格变化", "本期评分", "上期评分",
                                           "本期BSR", "上期BSR", "本期月销", "上期月销", "异动"],
         "rows": detail_rows, "formats": {3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_PCT, 6: C.FMT_2, 7: C.FMT_2, 8: C.FMT_INT,
                                          9: C.FMT_INT, 10: C.FMT_INT, 11: C.FMT_INT},
         "widths": [14, 26, 9, 9, 9, 9, 9, 9, 9, 9, 9, 26]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input) + (f" vs {os.path.basename(args.previous)}" if args.previous else "（取日期列最新两期）")],
            ["阈值", f"价格 {args.price_threshold:.0%}，BSR {args.bsr_threshold:.0%}，评分 {args.rating_threshold}，月销 {args.sales_threshold:.0%}"],
            ["影响估算", f"降价对销量影响 = −价格变化×弹性({args.elasticity})"],
            ["自动化程度", "上传分析：只输出建议，不改后台"],
        ], "widths": [16, 80]},
    ]

    md = ["# 竞品异动监控", "",
          (f"**一句话结论**：{events[0]['asin']} {events[0]['type']}——{events[0]['detail']}；"
           f"共 {summary['event_count']} 个异动，涉及 {summary['changed_asin_count']} 个竞品，高严重度 {summary['high_severity_count']} 个。"
           if events else "**一句话结论**：两期快照无重大异动。"), "",
          "## 异动清单（按严重度）", ""]
    if events:
        md += C.md_table(["ASIN", "异动", "变化详情", "预估影响", "建议"],
                         [[e["asin"], e["type"], e["detail"], C.fmt_money(e["impact"]), e["suggestion"]] for e in events[:20]],
                         ["l", "l", "l", "r", "l"])
    else:
        md.append("- 无")
    md += ["", "> 竞品降价/促销跟进前，先跑 `amazon-pricing-strategy` 看自家利润能否承受。"]

    C.write_outputs(args.outdir, "competitor_monitor", sheets, payload, md, title="竞品异动监控")
    top = f"{events[0]['asin']} {events[0]['type']}" if events else "none"
    print(f"Monitor: compared={summary['compared_count']} changed_asins={summary['changed_asin_count']} events={summary['event_count']} top={top}")
    print("Wrote:", os.path.join(args.outdir, "competitor_monitor.xlsx"), "| competitor_monitor.md | competitor_monitor.json")


if __name__ == "__main__":
    main()
