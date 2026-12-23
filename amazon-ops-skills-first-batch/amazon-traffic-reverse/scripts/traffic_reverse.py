#!/usr/bin/env python3
"""Competitor traffic reverse lookup (竞品流量反查).

Usage:
    python3 traffic_reverse.py --input traffic.csv --own own_keywords.csv --outdir out
    python3 traffic_reverse.py --input traffic.csv --inspect

Outputs: traffic_reverse.xlsx, traffic_reverse.json, traffic_reverse.md
"""
import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "keyword": ["keyword", "term", "搜索词", "关键词", "流量词", "query", "search_term"],
    "asin": ["asin", "竞品asin", "competitor_asin", "竞品", "产品asin", "父asin"],
    "search_volume": ["search_volume", "搜索量", "月搜索量", "volume"],
    "traffic_share": ["traffic_share", "流量占比", "流量份额", "traffic_percentage", "traffic%"],
    "clicks": ["clicks", "点击量", "点击", "点击次数"],
    "organic_rank": ["organic_rank", "自然排名", "自然位", "自然", "organic"],
    "ad_rank": ["ad_rank", "广告排名", "广告位", "sponsored_rank", "sponsored", "广告"],
}

OWN_ALIASES = {"keyword": ["keyword", "关键词", "搜索词", "term", "query"]}


def norm_kw(s):
    return " ".join(str(s).strip().lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--own", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--high-value-pct", type=float, default=60.0)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["keyword"]:
        raise SystemExit("Need keyword column. Run --inspect.")

    warnings = []
    if not col["traffic_share"] and not col["clicks"]:
        warnings.append("缺少 traffic_share 与 clicks：流量值按 搜索量÷排名 或 搜索量×1% 估算。")
    if not col["search_volume"]:
        warnings.append("缺少 search_volume：流量值将使用 clicks 或无法计算。")

    own = None
    if args.own:
        oh, orows = C.read_table(args.own)
        ocol = C.resolve_columns(oh, OWN_ALIASES)
        if not ocol["keyword"]:
            raise SystemExit("own file needs a keyword column. Run --inspect.")
        own = {norm_kw(C.col(r, ocol["keyword"], "")) for r in orows if str(C.col(r, ocol["keyword"], "")).strip()}

    rows = []
    for i, r in enumerate(raw_rows, 1):
        kw = str(C.col(r, col["keyword"], "")).strip()
        if not kw:
            continue
        asin = str(C.col(r, col["asin"], "")).strip() or "UNKNOWN"
        sv = C.to_num(C.col(r, col["search_volume"], None), None) if col["search_volume"] else None
        share = C.to_rate(C.col(r, col["traffic_share"], None), None) if col["traffic_share"] else None
        clicks = C.to_num(C.col(r, col["clicks"], None), None) if col["clicks"] else None
        org = C.to_num(C.col(r, col["organic_rank"], None), None) if col["organic_rank"] else None
        ad = C.to_num(C.col(r, col["ad_rank"], None), None) if col["ad_rank"] else None
        if org is not None and org <= 0:
            org = None
        if ad is not None and ad <= 0:
            ad = None
        if sv is not None and share is not None:
            value = sv * share
            basis = "搜索量×流量占比"
        elif clicks is not None:
            value = clicks
            basis = "点击量"
        elif sv is not None:
            ranks = [x for x in (org, ad) if x]
            value = sv / min(ranks) if ranks else sv * 0.01
            basis = "搜索量÷排名" if ranks else "搜索量×1%"
        else:
            value = 0.0
            basis = "缺数据"
        if org is not None and ad is not None:
            source = "自然+广告"
        elif org is not None:
            source = "自然"
        elif ad is not None:
            source = "广告"
        else:
            source = "未知"
        rows.append({"keyword": kw, "asin": asin, "search_volume": sv, "traffic_share": share,
                     "clicks": clicks, "organic_rank": org, "ad_rank": ad,
                     "traffic_value": round(value, 2), "source": source, "basis": basis,
                     "norm": norm_kw(kw)})
    if not rows:
        raise SystemExit("No traffic rows found.")

    pct = C.rank_desc([r["traffic_value"] for r in rows])
    for r, p in zip(rows, pct):
        r["value_pct"] = round(p, 1)
        if own is not None:
            r["in_own"] = r["norm"] in own
            high = r["value_pct"] >= args.high_value_pct
            if high and not r["in_own"]:
                quad, prio = "P0 重点抢占", "立刻加入精准/词组广告，并埋进标题与五点"
            elif high and r["in_own"]:
                quad, prio = "P1 守住优化", "检查自然排名与广告位，保住份额"
            elif not high and not r["in_own"]:
                quad, prio = "P2 长尾补充", "词组/自动广告低价补充"
            else:
                quad, prio = "P3 低优先", "维持现状，不额外加预算"
            score = p * (1.0 if not r["in_own"] else 0.4)
        else:
            r["in_own"] = None
            high = r["value_pct"] >= args.high_value_pct
            quad = "P0 高价值词" if high else "P2 长尾词"
            prio = "加入广告投放候选，先过 amazon-keyword-value" if high else "作为长尾补充候选"
            score = p
        r["quadrant"] = quad
        r["advice"] = prio
        r["priority_score"] = round(score, 1)

    # per-ASIN structure
    by_asin = defaultdict(list)
    for r in rows:
        by_asin[r["asin"]].append(r)
    asin_stats = []
    for asin, lst in by_asin.items():
        total = sum(x["traffic_value"] for x in lst)
        top = max(lst, key=lambda x: x["traffic_value"])
        src_values = defaultdict(float)
        for x in lst:
            src_values[x["source"]] += x["traffic_value"]
        asin_stats.append({
            "asin": asin, "keyword_count": len(lst), "total_traffic_value": round(total, 1),
            "top_keyword": top["keyword"], "top1_share": round(C.safe_div(top["traffic_value"], total) or 0.0, 4),
            "natural_share": round(C.safe_div(src_values.get("自然", 0.0) + src_values.get("自然+广告", 0.0), total) or 0.0, 4),
            "ad_share": round(C.safe_div(src_values.get("广告", 0.0) + src_values.get("自然+广告", 0.0), total) or 0.0, 4),
            "both_share": round(C.safe_div(src_values.get("自然+广告", 0.0), total) or 0.0, 4),
        })
    asin_stats.sort(key=lambda x: -x["total_traffic_value"])

    # keyword-level aggregation across ASINs (same keyword may appear for several competitors)
    by_kw = defaultdict(lambda: {"traffic_value": 0.0, "asins": [], "sources": set(), "search_volume": None})
    for r in rows:
        k = by_kw[r["norm"]]
        k["display"] = r["keyword"]
        k["traffic_value"] += r["traffic_value"]
        k["asins"].append(r["asin"])
        k["sources"].add(r["source"])
        if r["search_volume"] is not None:
            k["search_volume"] = r["search_volume"]
        k["in_own"] = r["in_own"]
    kw_totals = sorted(by_kw.values(), key=lambda z: -z["traffic_value"])

    opportunities = sorted([r for r in rows if r["in_own"] is False], key=lambda x: -x["priority_score"])
    if own is not None:
        high_gap = [r for r in opportunities if r["quadrant"] == "P0 重点抢占"]
        gap_count = len(opportunities)
    else:
        high_gap = [r for r in rows if r["quadrant"] == "P0 高价值词"]
        gap_count = None

    total_value = sum(r["traffic_value"] for r in rows)
    summary = {
        "asin_count": len(by_asin), "keyword_count": len(rows), "unique_keyword_count": len(by_kw),
        "total_traffic_value": round(total_value, 1),
        "own_keyword_count": len(own) if own is not None else None,
        "gap_count": gap_count,
        "high_value_gap_count": len(high_gap),
        "top_opportunity": ({"keyword": high_gap[0]["keyword"], "asin": high_gap[0]["asin"],
                             "traffic_value": high_gap[0]["traffic_value"], "quadrant": high_gap[0]["quadrant"],
                             "priority_score": high_gap[0]["priority_score"]} if high_gap else None),
        "top_keyword_by_value": {"keyword": kw_totals[0]["display"], "traffic_value": round(kw_totals[0]["traffic_value"], 1)} if kw_totals else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "keys": [{"asin": x["asin"], "keyword": x["keyword"], "search_volume": x["search_volume"],
                                             "traffic_share": x["traffic_share"], "traffic_value": x["traffic_value"],
                                             "source": x["source"], "organic_rank": x["organic_rank"], "ad_rank": x["ad_rank"],
                                             "in_own": x["in_own"], "quadrant": x["quadrant"],
                                             "priority_score": x["priority_score"], "basis": x["basis"]} for x in rows],
               "opportunities": [{"keyword": x["keyword"], "asin": x["asin"], "traffic_value": x["traffic_value"],
                                  "search_volume": x["search_volume"], "source": x["source"],
                                  "quadrant": x["quadrant"], "priority_score": x["priority_score"]} for x in opportunities[:50]],
               "asin_stats": asin_stats}

    sheets = [
        {"name": "01-流量机会总览", "headers": ["指标", "数值"], "rows": [
            ["竞品 ASIN 数", summary["asin_count"]], ["流量词行数", summary["keyword_count"]],
            ["去重关键词数", summary["unique_keyword_count"]], ["总流量值", summary["total_traffic_value"]],
            ["自家词库词数", summary["own_keyword_count"] if own is not None else "未提供"],
            ["流量缺口词数", summary["gap_count"] if gap_count is not None else "未提供自家词库"],
            ["高价值缺口数(P0)", summary["high_value_gap_count"]],
            ["最该抢的词", f"{high_gap[0]['keyword']}（{high_gap[0]['asin']}，优先级 {high_gap[0]['priority_score']}）" if high_gap else "—"],
            ["流量值最高词", f"{kw_totals[0]['display']}（{kw_totals[0]['traffic_value']:,.0f}）" if kw_totals else "—"],
        ], "widths": [22, 60]},
        {"name": "02-竞品流量词明细", "headers": ["ASIN", "关键词", "搜索量", "流量占比", "流量值", "来源", "自然排名", "广告排名", "是否已覆盖", "象限", "优先级分", "建议"],
         "rows": [[r["asin"], r["keyword"], r["search_volume"], r["traffic_share"], r["traffic_value"], r["source"],
                   r["organic_rank"], r["ad_rank"], "—" if r["in_own"] is None else ("是" if r["in_own"] else "否"),
                   r["quadrant"], r["priority_score"], r["advice"]] for r in sorted(rows, key=lambda x: -x["priority_score"])],
         "formats": {3: C.FMT_INT, 4: C.FMT_PCT, 5: C.FMT_1, 7: C.FMT_INT, 8: C.FMT_INT, 11: C.FMT_1},
         "widths": [12, 28, 10, 9, 10, 10, 9, 9, 9, 14, 9, 40]},
        {"name": "03-流量缺口清单", "headers": ["优先级分", "关键词", "竞品ASIN", "流量值", "搜索量", "来源", "象限", "建议"],
         "rows": [[r["priority_score"], r["keyword"], r["asin"], r["traffic_value"], r["search_volume"], r["source"],
                   r["quadrant"], r["advice"]] for r in opportunities],
         "formats": {1: C.FMT_1, 4: C.FMT_1, 5: C.FMT_INT}, "widths": [9, 28, 12, 10, 10, 10, 14, 40]},
        {"name": "04-流量来源结构", "headers": ["ASIN", "流量词数", "总流量值", "Top1词", "Top1依赖度", "自然流量占比", "广告流量占比"],
         "rows": [[a["asin"], a["keyword_count"], a["total_traffic_value"], a["top_keyword"], a["top1_share"],
                   a["natural_share"], a["ad_share"]] for a in asin_stats],
         "formats": {3: C.FMT_1, 5: C.FMT_PCT, 6: C.FMT_PCT, 7: C.FMT_PCT}, "widths": [14, 9, 11, 28, 10, 12, 12]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["自家词库", os.path.basename(args.own) if args.own else "未提供（只做价值分层）"],
            ["流量值口径", "搜索量×流量占比 → 点击量 → 搜索量÷排名 → 搜索量×1%"],
            ["自动化程度", "上传分析：只输出建议，不改广告"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 竞品流量反查", "",
          (f"**一句话结论**：共 {summary['asin_count']} 个竞品、{summary['keyword_count']} 行流量词；"
           f"最该抢的词：**{high_gap[0]['keyword']}**（{high_gap[0]['asin']}，优先级 {high_gap[0]['priority_score']}）；"
           f"高价值缺口 {len(high_gap)} 个。" if high_gap else
           f"**一句话结论**：共 {summary['asin_count']} 个竞品、{summary['keyword_count']} 行流量词；未发现高价值缺口。"), "",
          "## 竞品流量结构", ""]
    md += C.md_table(["竞品ASIN", "流量词数", "总流量值", "Top1词", "Top1依赖度", "自然占比", "广告占比"],
                     [[a["asin"], a["keyword_count"], C.fmt_num(a["total_traffic_value"], 0), a["top_keyword"],
                       C.fmt_pct(a["top1_share"]), C.fmt_pct(a["natural_share"]), C.fmt_pct(a["ad_share"])] for a in asin_stats],
                     ["l", "r", "r", "l", "r", "r", "r"])
    md += ["", "## 抢词清单（按优先级分）", ""]
    top_list = (opportunities or sorted(rows, key=lambda x: -x["priority_score"]))[:15]
    md += C.md_table(["关键词", "竞品ASIN", "流量值", "搜索量", "来源", "象限", "优先级分"],
                     [[r["keyword"], r["asin"], C.fmt_num(r["traffic_value"], 0), C.fmt_num(r["search_volume"], 0),
                       r["source"], r["quadrant"], r["priority_score"]] for r in top_list],
                     ["l", "l", "r", "r", "l", "l", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 流量值为估算口径；P0 词建议先过 `amazon-keyword-value` 算目标 CPC 再决定出价。"]

    C.write_outputs(args.outdir, "traffic_reverse", sheets, payload, md, title="竞品流量反查")
    print(f"Traffic reverse: asins={summary['asin_count']} rows={summary['keyword_count']} gaps={summary['gap_count']} p0={summary['high_value_gap_count']} top={(high_gap[0]['keyword'] if high_gap else None)}")
    print("Wrote:", os.path.join(args.outdir, "traffic_reverse.xlsx"), "| traffic_reverse.md | traffic_reverse.json")


if __name__ == "__main__":
    main()
