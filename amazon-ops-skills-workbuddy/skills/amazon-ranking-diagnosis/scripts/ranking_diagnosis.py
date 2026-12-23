#!/usr/bin/env python3
"""Keyword ranking diagnosis (关键词排名诊断).

Usage:
    python3 ranking_diagnosis.py --input rank.csv --outdir out --page-size 16
    python3 ranking_diagnosis.py --input rank.csv --previous prev.csv --outdir out
    python3 ranking_diagnosis.py --input rank.csv --inspect

Outputs: ranking_diagnosis.xlsx, ranking_diagnosis.json, ranking_diagnosis.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "keyword": ["keyword", "关键词", "词", "term", "search_term", "搜索词"],
    "asin": ["asin", "ASIN"],
    "search_volume": ["search_volume", "搜索量", "月搜索量", "volume"],
    "organic_rank": ["organic_rank", "自然排名", "自然位", "排名", "rank", "position"],
    "prev_rank": ["prev_rank", "上期排名", "上次排名", "前期排名", "previous_rank", "last_rank"],
    "target_rank": ["target_rank", "目标排名", "目标位"],
    "date": ["date", "日期", "统计日期", "快照日期"],
}

ACTION = {
    "掉出首页": "查近 7 天销量/转化/广告/库存；补精准广告 + 检查 Listing 相关词",
    "未收录": "检查标题/五点/ST 是否包含该词；开精准广告拉收录",
    "大幅下滑": "查竞品异动/价格/评论；补广告位与优惠券",
    "新进首页": "守住：保持广告与转化，监控排名波动",
    "首页底部": "冲首页：提转化、加广告位，争取进前 10",
    "大幅上升": "排名上升：加大预算承接流量",
    "稳定头部": "保持",
    "稳定": "保持",
    "无上期数据": "补齐上期排名后再判断趋势",
}


def bucket(rank, page_size):
    if rank is None:
        return "未收录"
    if rank <= 10:
        return "首页首屏"
    if rank <= page_size:
        return "首页底部"
    if rank <= 48:
        return "第二页"
    return "第三页+"


def load(path):
    headers, raw = C.read_table(path)
    col = C.resolve_columns(headers, ALIASES)
    rows = []
    for r in raw:
        kw = str(C.col(r, col["keyword"], "")).strip()
        if not kw:
            continue
        rank_raw = C.col(r, col["organic_rank"], None)
        rank = C.to_num(rank_raw, None) if rank_raw not in (None, "") else None
        if rank is not None and rank <= 0:
            rank = None
        prev = C.to_num(C.col(r, col["prev_rank"], None), None) if col["prev_rank"] else None
        if prev is not None and prev <= 0:
            prev = None
        rows.append({
            "key": (kw.lower(), str(C.col(r, col["asin"], "")).strip()),
            "keyword": kw, "asin": str(C.col(r, col["asin"], "")).strip(),
            "search_volume": C.to_num(C.col(r, col["search_volume"], None), None) if col["search_volume"] else None,
            "rank": rank, "prev_rank": prev,
            "target_rank": C.to_num(C.col(r, col["target_rank"], None), None) if col["target_rank"] else None,
            "date": C.parse_date(C.col(r, col["date"], None)) if col["date"] else None,
        })
    return col, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--previous", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--page-size", type=int, default=16)
    ap.add_argument("--drop-threshold", type=int, default=5)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    col, rows = load(args.input)
    if args.inspect:
        C.inspect_columns(col)
        return
    if not col["keyword"]:
        raise SystemExit("Need keyword column. Run --inspect.")
    if not col["organic_rank"]:
        raise SystemExit("Need organic_rank (or rank/自然排名) column. Run --inspect.")

    warnings = []
    prev_map = {}
    if args.previous:
        pcol, prows = load(args.previous)
        for r in prows:
            prev_map[r["key"]] = r["rank"]
    elif col["date"]:
        dates = sorted({r["date"] for r in rows if r["date"]})
        if len(dates) >= 2:
            cur_d, prev_d = dates[-1], dates[-2]
            prev_map = {r["key"]: r["rank"] for r in rows if r["date"] == prev_d}
            rows = [r for r in rows if r["date"] == cur_d]
        elif not col["prev_rank"]:
            warnings.append("date 列不足两个日期且未传 --previous：无法计算排名变化。")
    elif not col["prev_rank"]:
        warnings.append("未提供上期排名（prev_rank / --previous）：仅做当前排名体检。")

    out_rows = []
    for r in rows:
        cur = r["rank"]
        prev = prev_map.get(r["key"], r["prev_rank"]) if prev_map else r["prev_rank"]
        sv = r["search_volume"]
        inv_cur = (1.0 / cur) if cur else 0.0
        inv_prev = (1.0 / prev) if prev else 0.0
        vis_cur = sv * inv_cur if sv is not None else None
        vis_prev = sv * inv_prev if sv is not None else None
        vis_loss = max(0.0, (vis_prev or 0.0) - (vis_cur or 0.0)) if (prev is not None or cur is not None) else 0.0
        flags = []
        if cur is None:
            if prev is not None and prev <= args.page_size:
                flags.append("掉出首页")
            flags.append("未收录")
            action_tag = "未收录"
        else:
            if prev is not None:
                if prev <= args.page_size and cur > args.page_size:
                    flags.append("掉出首页")
                if prev > args.page_size and cur <= args.page_size:
                    flags.append("新进首页")
                delta = cur - prev
                if delta >= args.drop_threshold:
                    flags.append("大幅下滑")
                elif -delta >= args.drop_threshold:
                    flags.append("大幅上升")
                if not flags:
                    flags.append("首页底部" if cur <= args.page_size and cur > 10 else ("稳定头部" if cur <= 10 else "稳定"))
            else:
                flags.append("首页底部" if cur <= args.page_size and cur > 10 else ("稳定头部" if cur <= 10 else "稳定"))
            action_tag = flags[0]
        rank_change = (prev - cur) if (prev is not None and cur is not None) else None
        bonus = 0.0
        if "掉出首页" in flags:
            bonus = max(bonus, 30.0)
        if "未收录" in flags:
            bonus = max(bonus, 20.0)
        if "大幅下滑" in flags:
            bonus = max(bonus, 20.0)
        out_rows.append({
            "keyword": r["keyword"], "asin": r["asin"], "search_volume": sv,
            "prev_rank": prev, "organic_rank": cur, "rank_change": rank_change,
            "bucket_prev": bucket(prev, args.page_size), "bucket_cur": bucket(cur, args.page_size),
            "flags": flags, "primary_flag": action_tag,
            "visibility_loss": round(vis_loss, 2) if vis_loss else 0.0,
            "target_rank": r["target_rank"],
            "action": ACTION.get(action_tag, "保持"),
        })

    max_loss = max([x["visibility_loss"] for x in out_rows] + [0.0])
    for x in out_rows:
        loss_part = (x["visibility_loss"] / max_loss * 70.0) if max_loss > 0 else 0.0
        bonus = 0.0
        if "掉出首页" in x["flags"]:
            bonus = max(bonus, 30.0)
        if "未收录" in x["flags"]:
            bonus = max(bonus, 20.0)
        if "大幅下滑" in x["flags"]:
            bonus = max(bonus, 20.0)
        x["priority_score"] = round(min(100.0, loss_part + bonus), 1)
    out_rows.sort(key=lambda x: (-x["priority_score"], -(x["search_volume"] or 0)))

    lost_fp = [x for x in out_rows if "掉出首页" in x["flags"]]
    sharp_drop = [x for x in out_rows if "大幅下滑" in x["flags"]]
    newly = [x for x in out_rows if "新进首页" in x["flags"]]
    not_indexed = [x for x in out_rows if "未收录" in x["flags"]]
    total_loss = sum(x["visibility_loss"] for x in out_rows)
    top = out_rows[0] if out_rows else None

    summary = {
        "keyword_count": len(out_rows),
        "lost_first_page_count": len(lost_fp),
        "sharp_drop_count": len(sharp_drop),
        "newly_first_page_count": len(newly),
        "not_indexed_count": len(not_indexed),
        "total_visibility_loss": round(total_loss, 1),
        "top_priority": ({"keyword": top["keyword"], "flag": top["primary_flag"],
                          "priority_score": top["priority_score"]} if top else None),
        "page_size": args.page_size,
        "warnings": warnings,
    }
    payload = {"summary": summary, "keywords": out_rows}

    sheets = [
        {"name": "01-排名总览", "headers": ["指标", "数值"], "rows": [
            ["追踪关键词数", summary["keyword_count"]],
            ["掉出首页", summary["lost_first_page_count"]],
            ["大幅下滑（≥{}位）".format(args.drop_threshold), summary["sharp_drop_count"]],
            ["新进首页", summary["newly_first_page_count"]],
            ["未收录", summary["not_indexed_count"]],
            ["总流量损失（可见度）", summary["total_visibility_loss"]],
            ["最优先关键词", f"{top['keyword']}（{top['primary_flag']}，优先级 {top['priority_score']}）" if top else "—"],
            ["首页定义", f"自然排名 ≤ {args.page_size}"],
        ], "widths": [24, 56]},
        {"name": "02-排名变化明细", "headers": ["关键词", "ASIN", "搜索量", "上期排名", "本期排名", "名次变化", "上期位置", "本期位置", "标签", "流量损失"],
         "rows": [[x["keyword"], x["asin"], x["search_volume"], x["prev_rank"], x["organic_rank"], x["rank_change"],
                   x["bucket_prev"], x["bucket_cur"], "、".join(x["flags"]), x["visibility_loss"]] for x in out_rows],
         "formats": {3: C.FMT_INT, 4: C.FMT_INT, 5: C.FMT_INT, 6: C.FMT_INT, 10: C.FMT_1},
         "widths": [28, 12, 10, 9, 9, 9, 10, 10, 18, 10]},
        {"name": "03-优化动作清单", "headers": ["优先级分", "关键词", "主要标签", "流量损失", "建议动作"],
         "rows": [[x["priority_score"], x["keyword"], x["primary_flag"], x["visibility_loss"], x["action"]]
                  for x in out_rows if x["priority_score"] > 0 or len(x["flags"]) > 0],
         "formats": {1: C.FMT_1, 4: C.FMT_1}, "widths": [9, 28, 14, 10, 60]},
        {"name": "04-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input) + (f" vs {os.path.basename(args.previous)}" if args.previous else "")],
            ["可见度公式", "搜索量 ÷ 排名；未收录记 0"],
            ["优先级公式", "流量损失归一化×70 + 异常加分（掉出首页30/未收录20/大幅下滑20）"],
            ["自动化程度", "上传分析：只输出建议，不改 Listing/广告"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 关键词排名诊断", "",
          (f"**一句话结论**：追踪 {summary['keyword_count']} 个词，掉出首页 {summary['lost_first_page_count']} 个、"
           f"大幅下滑 {summary['sharp_drop_count']} 个、未收录 {summary['not_indexed_count']} 个；"
           f"最该救：**{top['keyword']}**（{top['primary_flag']}，优先级 {top['priority_score']}）。" if top else
           "**一句话结论**：无关键词数据。"), ""]
    if out_rows:
        md += ["## 排名变化明细", ""]
        md += C.md_table(["关键词", "上期", "本期", "变化", "标签", "流量损失", "动作"],
                         [[x["keyword"], x["prev_rank"] if x["prev_rank"] is not None else "—",
                           x["organic_rank"] if x["organic_rank"] is not None else "未收录",
                           x["rank_change"] if x["rank_change"] is not None else "—",
                           "、".join(x["flags"]), C.fmt_num(x["visibility_loss"], 1), x["action"]]
                          for x in out_rows[:20]],
                         ["l", "r", "r", "r", "l", "r", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 排名下降先排查库存/断货与广告停投，再改 Listing；不要频繁大改标题。"]

    C.write_outputs(args.outdir, "ranking_diagnosis", sheets, payload, md, title="关键词排名诊断")
    print(f"Ranking: keywords={summary['keyword_count']} lost_fp={summary['lost_first_page_count']} sharp_drop={summary['sharp_drop_count']} new_fp={summary['newly_first_page_count']} top={(top['keyword'] + ' ' + top['primary_flag']) if top else None}")
    print("Wrote:", os.path.join(args.outdir, "ranking_diagnosis.xlsx"), "| ranking_diagnosis.md | ranking_diagnosis.json")


if __name__ == "__main__":
    main()
