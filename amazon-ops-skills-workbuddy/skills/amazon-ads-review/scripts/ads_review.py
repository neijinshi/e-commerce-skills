#!/usr/bin/env python3
"""Ads structure review (广告结构复盘).

Usage:
    python3 ads_review.py --input campaigns.csv --outdir out --target-acos 0.20 --days 30
    python3 ads_review.py --input campaigns.csv --inspect

Outputs: ads_review.xlsx, ads_review.json, ads_review.md
"""
import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "campaign": ["campaign", "campaign_name", "广告活动名称", "活动名称", "广告活动", "活动"],
    "campaign_type": ["campaign_type", "广告类型", "类型", "network", "type", "广告网络"],
    "targeting_type": ["targeting_type", "投放类型", "投放方式", "targeting", "匹配类型"],
    "budget": ["budget", "日预算", "daily_budget", "预算"],
    "impressions": ["impressions", "曝光量", "展示量", "曝光"],
    "clicks": ["clicks", "点击量", "点击"],
    "spend": ["spend", "花费", "广告花费", "cost"],
    "sales": ["sales", "销售额", "广告销售额"],
    "orders": ["orders", "订单量", "订单数", "广告订单"],
    "days_active": ["days_active", "投放天数", "天数", "days"],
}


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["campaign"] or not col["spend"]:
        raise SystemExit("Need campaign and spend columns. Run --inspect.")

    warnings = []
    if not col["budget"]:
        warnings.append("缺少 budget（日预算）：无法判断撞预算与预算利用率。")
    if not col["campaign_type"]:
        warnings.append("缺少 campaign_type：无法做类型结构与集中度分析。")

    camps = []
    for i, r in enumerate(raw_rows, 1):
        name = str(C.col(r, col["campaign"], "")).strip()
        if not name:
            continue
        c = {
            "campaign": name,
            "type": (str(C.col(r, col["campaign_type"], "")).strip().upper() or "SP") if col["campaign_type"] else "SP",
            "targeting": str(C.col(r, col["targeting_type"], "")).strip() if col["targeting_type"] else "",
            "budget": C.to_num(C.col(r, col["budget"], None), None) if col["budget"] else None,
            "impressions": C.to_num(C.col(r, col["impressions"], 0), 0) if col["impressions"] else 0.0,
            "clicks": C.to_num(C.col(r, col["clicks"], 0), 0) if col["clicks"] else 0.0,
            "spend": C.to_num(C.col(r, col["spend"], 0), 0),
            "sales": C.to_num(C.col(r, col["sales"], 0), 0) if col["sales"] else 0.0,
            "orders": C.to_num(C.col(r, col["orders"], 0), 0) if col["orders"] else 0.0,
            "days_active": C.to_num(C.col(r, col["days_active"], args.days), args.days) if col["days_active"] else float(args.days),
        }
        c["ctr"] = C.safe_div(c["clicks"], c["impressions"])
        c["cvr"] = C.safe_div(c["orders"], c["clicks"])
        c["cpc"] = C.safe_div(c["spend"], c["clicks"])
        c["acos"] = C.safe_div(c["spend"], c["sales"]) if c["sales"] > 0 else None
        c["roas"] = C.safe_div(c["sales"], c["spend"])
        c["daily_spend"] = c["spend"] / c["days_active"] if c["days_active"] else None
        c["utilization"] = C.safe_div(c["daily_spend"], c["budget"]) if c["budget"] else None
        camps.append(c)
    if not camps:
        raise SystemExit("No campaign rows.")

    total_spend = sum(c["spend"] for c in camps)
    total_sales = sum(c["sales"] for c in camps)
    total_orders = sum(c["orders"] for c in camps)
    total_clicks = sum(c["clicks"] for c in camps)
    overall_acos = C.safe_div(total_spend, total_sales) if total_sales > 0 else None
    for c in camps:
        c["spend_share"] = C.safe_div(c["spend"], total_spend) or 0.0

    # layering
    for c in camps:
        if c["days_active"] < 7:
            layer = "样本不足"
            action = "上线不足 7 天：先观察，不做大调整"
        elif c["spend"] <= 0:
            layer = "未投放"
            action = "检查活动状态/预算/审核是否异常"
        elif c["orders"] == 0 and c["spend"] >= 20:
            layer = "僵尸活动"
            action = "暂停并复盘：查搜索词/竞价/Listing，避免继续烧钱"
        elif c["acos"] is not None and c["acos"] <= args.target_acos:
            if c["spend_share"] >= 0.05:
                capped = c["utilization"] is not None and c["utilization"] >= 0.95
                layer = "明星活动"
                action = ("撞预算：加预算 20–30% 放量" if capped else "维持，监控 ACOS 变化")
            else:
                layer = "潜力活动"
                action = "逐步加预算/提竞价放量"
        elif c["acos"] is None or c["acos"] > 1.5 * args.target_acos:
            layer = "高 ACOS"
            action = "拉搜索词报告：降竞价 20%、否定浪费词、查 Listing 转化"
        else:
            layer = "观察"
            action = "小幅优化：Listing/竞价/否词，1–2 周后复查"
        c["layer"] = layer
        c["action"] = action
        c["capped"] = bool(c["utilization"] is not None and c["utilization"] >= 0.95 and c["spend"] > 0)

    star = [c for c in camps if c["layer"] == "明星活动"]
    zombie = [c for c in camps if c["layer"] == "僵尸活动"]
    high_acos = [c for c in camps if c["layer"] == "高 ACOS"]
    capped_stars = [c for c in star if c["capped"]]
    waste_spend = sum(c["spend"] for c in zombie)
    high_acos_spend = sum(c["spend"] for c in high_acos)
    top1 = max(camps, key=lambda x: x["spend"]) if camps else None
    top1_share = C.safe_div(top1["spend"], total_spend) if top1 else 0.0

    type_acc = defaultdict(float)
    for c in camps:
        type_acc[c["type"]] += c["spend"]
    type_shares = {t: round(C.safe_div(v, total_spend) or 0.0, 4) for t, v in type_acc.items()}
    auto_share = sum(c["spend"] for c in camps if any(k in (c["targeting"] or "").lower() for k in ("auto", "自动"))) / total_spend if total_spend else 0.0

    # structure score
    penalty_conc = clamp((top1_share - 0.40) * 100.0, 0.0, 30.0)
    penalty_waste = clamp(waste_spend / total_spend * 100.0 * 0.5, 0.0, 25.0) if total_spend else 0.0
    penalty_high = clamp(high_acos_spend / total_spend * 100.0 * 0.3, 0.0, 20.0) if total_spend else 0.0
    penalty_single = 0.0
    if len(type_acc) <= 1:
        penalty_single += 15.0
    if auto_share > 0.60:
        penalty_single += 10.0
    penalty_capped = min(15.0, 5.0 * len(capped_stars))
    structure_score = clamp(100.0 - penalty_conc - penalty_waste - penalty_high - penalty_single - penalty_capped)
    if structure_score >= 80:
        health = "健康"
    elif structure_score >= 60:
        health = "需优化"
    else:
        health = "需重构"

    # restructure plan
    target_mix = {"SP 自动": 0.25, "SP 手动": 0.55, "SB": 0.20}
    cur_auto = sum(c["spend"] for c in camps if c["type"] == "SP" and any(k in (c["targeting"] or "").lower() for k in ("auto", "自动")))
    cur_manual = sum(c["spend"] for c in camps if c["type"] == "SP" and not any(k in (c["targeting"] or "").lower() for k in ("auto", "自动")))
    cur_sb = sum(c["spend"] for c in camps if c["type"] in ("SB", "SD"))
    mix_rows = []
    for label, cur, tgt in (("SP 自动", cur_auto, target_mix["SP 自动"]), ("SP 手动", cur_manual, target_mix["SP 手动"]),
                            ("SB/SD 品牌与展示", cur_sb, target_mix["SB"])):
        share = C.safe_div(cur, total_spend) or 0.0
        delta = tgt - share
        if delta > 0.05:
            direction = f"增加约 {delta:.0%}（约 {delta * total_spend:,.0f}）"
        elif delta < -0.05:
            direction = f"压缩约 {-delta:.0%}（约 {-delta * total_spend:,.0f}）"
        else:
            direction = "维持"
        mix_rows.append([label, round(cur, 2), round(share, 4), round(tgt, 2), direction])

    plan_rows = []
    for c in sorted(camps, key=lambda x: -x["spend"]):
        if c["layer"] == "明星活动":
            rec = "加预算 20–30%" if c["capped"] else "维持"
        elif c["layer"] == "潜力活动":
            rec = "加预算 20% 或提竞价 10–15%"
        elif c["layer"] == "高 ACOS":
            rec = "降竞价 20% + 否词；2 周后复查"
        elif c["layer"] == "僵尸活动":
            rec = "暂停，预算转给明星/潜力活动"
        elif c["layer"] == "未投放":
            rec = "检查状态后重启或归档"
        elif c["layer"] == "样本不足":
            rec = "继续观察"
        else:
            rec = "维持并优化转化"
        plan_rows.append([c["campaign"], c["type"], c["layer"], round(c["spend"], 2), round(c["spend_share"], 4),
                          round(c["acos"], 4) if c["acos"] is not None else None,
                          round(c["utilization"], 2) if c["utilization"] is not None else None, rec])
    plan_rows.sort(key=lambda r: -r[3])

    action_rows = []
    for c in sorted(camps, key=lambda x: -x["spend"]):
        pri = "P0" if c["layer"] in ("僵尸活动", "高 ACOS") or (c["layer"] == "明星活动" and c["capped"]) else "P1"
        action_rows.append([pri, c["campaign"], c["layer"], round(c["spend"], 2), c["action"]])

    summary = {
        "campaign_count": len(camps),
        "total_spend": round(total_spend, 2), "total_sales": round(total_sales, 2),
        "total_orders": int(total_orders), "total_clicks": int(total_clicks),
        "overall_acos": round(overall_acos, 4) if overall_acos is not None else None,
        "overall_roas": round(C.safe_div(total_sales, total_spend), 2) if total_spend else None,
        "target_acos": args.target_acos,
        "waste_spend": round(waste_spend, 2),
        "waste_share": round(C.safe_div(waste_spend, total_spend) or 0.0, 4),
        "top_campaign": top1["campaign"] if top1 else None,
        "top_campaign_share": round(top1_share, 4),
        "star_count": len(star), "capped_star_count": len(capped_stars),
        "zombie_count": len(zombie), "high_acos_count": len(high_acos),
        "structure_score": round(structure_score, 1),
        "health": health,
        "penalties": {"concentration": round(penalty_conc, 1), "waste": round(penalty_waste, 1),
                      "high_acos": round(penalty_high, 1), "single_structure": round(penalty_single, 1),
                      "capped": round(penalty_capped, 1)},
        "type_shares": type_shares,
        "top_action": action_rows[0] if action_rows else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "campaigns": camps, "restructure_plan": [
        {"layer": r[0], "current_spend": r[1], "current_share": r[2], "target_share": r[3], "direction": r[4]} for r in mix_rows],
        "actions": [{"priority": r[0], "campaign": r[1], "layer": r[2], "spend": r[3], "action": r[4]} for r in action_rows]}

    sheets = [
        {"name": "01-结构总览", "headers": ["指标", "数值"], "rows": [
            ["活动数", summary["campaign_count"]], ["总花费", summary["total_spend"]], ["总销售额", summary["total_sales"]],
            ["整体 ACOS", summary["overall_acos"]], ["整体 ROAS", summary["overall_roas"]],
            ["僵尸活动花费", summary["waste_spend"]], ["浪费占比", summary["waste_share"]],
            ["第一大活动", summary["top_campaign"]], ["第一大活动花费占比", summary["top_campaign_share"]],
            ["明星活动数 / 撞预算", f"{summary['star_count']} / {summary['capped_star_count']}"],
            ["高ACOS活动数", summary["high_acos_count"]], ["僵尸活动数", summary["zombie_count"]],
            ["结构健康分（0-100）", summary["structure_score"]], ["健康度", summary["health"]],
        ], "formats": {2: C.FMT_MONEY}, "widths": [24, 30]},
        {"name": "02-活动效率分层", "headers": ["活动", "类型", "投放", "曝光", "点击", "CTR", "CPC", "花费", "销售额", "订单", "ACOS", "ROAS", "花费占比", "日预算", "利用率", "分层"],
         "rows": [[c["campaign"], c["type"], c["targeting"], int(c["impressions"]), int(c["clicks"]), c["ctr"], c["cpc"],
                   round(c["spend"], 2), round(c["sales"], 2), int(c["orders"]), c["acos"], c["roas"],
                   round(c["spend_share"], 4), c["budget"], round(c["utilization"], 2) if c["utilization"] is not None else None,
                   c["layer"]] for c in sorted(camps, key=lambda x: -x["spend"])],
         "formats": {4: C.FMT_INT, 5: C.FMT_INT, 6: C.FMT_PCT, 7: C.FMT_2, 8: C.FMT_MONEY, 9: C.FMT_MONEY, 10: C.FMT_INT,
                     11: C.FMT_PCT, 12: C.FMT_2, 13: C.FMT_PCT, 14: C.FMT_MONEY, 15: C.FMT_PCT},
         "widths": [26, 6, 10, 8, 7, 7, 7, 9, 10, 6, 7, 7, 9, 8, 7, 12]},
        {"name": "03-预算集中度与撞预算", "headers": ["活动", "花费", "花费占比", "日预算", "日均花费", "利用率", "是否撞预算"],
         "rows": [[c["campaign"], round(c["spend"], 2), round(c["spend_share"], 4), c["budget"],
                   round(c["daily_spend"], 2) if c["daily_spend"] is not None else None,
                   round(c["utilization"], 2) if c["utilization"] is not None else None,
                   "是" if c["capped"] else "否"] for c in sorted(camps, key=lambda x: -x["spend"])],
         "formats": {2: C.FMT_MONEY, 3: C.FMT_PCT, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_PCT},
         "widths": [26, 10, 9, 9, 9, 8, 9]},
        {"name": "04-重构方案", "headers": ["层级", "当前花费", "当前占比", "目标占比", "方向"],
         "rows": mix_rows, "formats": {2: C.FMT_MONEY, 3: C.FMT_PCT, 4: C.FMT_PCT}, "widths": [18, 12, 10, 10, 34]},
        {"name": "05-执行动作清单", "headers": ["优先级", "活动", "分层", "花费", "动作"], "rows": action_rows,
         "formats": {4: C.FMT_MONEY}, "widths": [7, 26, 12, 10, 56]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["参数", f"目标 ACOS {args.target_acos:.0%}；默认投放天数 {args.days}"],
            ["结构分", "100 − 集中度 − 浪费 − 高ACOS − 结构单一 − 撞预算错失"],
            ["自动化程度", "上传分析：只输出建议，不在后台暂停/改预算"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 74]},
    ]

    md = ["# 广告结构复盘", "",
          f"**一句话结论**：结构健康分 **{summary['structure_score']:.0f}/100（{health}）**；"
          f"整体 ACOS {C.fmt_pct(summary['overall_acos'])}，总花费 {C.fmt_money(total_spend)}；"
          f"明星 {len(star)} 个（撞预算 {len(capped_stars)} 个）、高 ACOS {len(high_acos)} 个、僵尸 {len(zombie)} 个（浪费 {C.fmt_money(waste_spend)}）。", "",
          "## 活动分层", ""]
    md += C.md_table(["活动", "分层", "花费", "占比", "ACOS", "利用率", "动作"],
                     [[r[0], r[2], C.fmt_money(r[3]), C.fmt_pct(r[4]), C.fmt_pct(r[5]), C.fmt_pct(r[6]), r[7]]
                      for r in plan_rows[:15]],
                     ["l", "l", "r", "r", "r", "r", "l"])
    md += ["", "## 重构方向", ""]
    md += C.md_table(["层级", "当前占比", "目标占比", "方向"], [[r[0], C.fmt_pct(r[2]), C.fmt_pct(r[3]), r[4]] for r in mix_rows], ["l", "r", "r", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 具体词级优化：接 `amazon-ads-search-term-analysis` / `amazon-negative-targeting`；出价调整接 `amazon-bid-optimizer`。"]

    C.write_outputs(args.outdir, "ads_review", sheets, payload, md, title="广告结构复盘")
    print(f"Ads review: campaigns={len(camps)} spend={total_spend:.2f} acos={overall_acos} score={structure_score:.1f} ({health}) star={len(star)} capped={len(capped_stars)} zombie={len(zombie)} high_acos={len(high_acos)}")
    print("Wrote:", os.path.join(args.outdir, "ads_review.xlsx"), "| ads_review.md | ads_review.json")


if __name__ == "__main__":
    main()
