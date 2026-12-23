#!/usr/bin/env python3
"""Consolidate action items from downstream skills into a ranked boss action plan.

Usage:
    python3 action_plan.py --input actions.json --outdir out
    python3 action_plan.py --input actions.csv --outdir out
    python3 action_plan.py --input actions.json --inspect

Action fields: id, scenario, asin, issue, action, expected_impact, confidence (0-1),
effort (1-5), urgency (1-5), source_skill, requires_approval (bool), owner, due.

Outputs: action_plan.xlsx, action_plan.json, action_plan.md
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

FIELDS = ["id", "scenario", "asin", "issue", "action", "expected_impact", "confidence",
          "effort", "urgency", "source_skill", "requires_approval", "owner", "due"]


def load_actions(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data = data.get("actions", [])
        return data
    headers, rows = C.read_table(path)
    alias = {
        "id": ["id", "编号", "序号"], "scenario": ["scenario", "场景", "模块"],
        "asin": ["asin", "ASIN", "sku", "SKU"], "issue": ["issue", "问题", "诊断"],
        "action": ["action", "动作", "建议", "行动"], "expected_impact": ["expected_impact", "影响金额", "预估影响金额", "impact"],
        "confidence": ["confidence", "置信度", "把握"], "effort": ["effort", "难度", "工作量"],
        "urgency": ["urgency", "紧急度", "紧迫度"], "source_skill": ["source_skill", "来源技能", "技能"],
        "requires_approval": ["requires_approval", "需确认", "需要确认", "是否需审批"],
        "owner": ["owner", "负责人"], "due": ["due", "截止", "期限"],
    }
    col = C.resolve_columns(headers, alias)
    out = []
    for r in rows:
        item = {}
        for f in FIELDS:
            v = C.col(r, col[f], "") if col[f] else ""
            item[f] = v
        out.append(item)
    return out


def normalize(item):
    impact = C.to_num(item.get("expected_impact", 0), 0)
    conf = C.to_rate(item.get("confidence", 0.5), 0.5)
    if conf is None:
        conf = 0.5
    if isinstance(item.get("confidence"), str) and item["confidence"].strip() in ("高", "high"):
        conf = 0.8
    effort = C.to_num(item.get("effort", 3), 3) or 3
    urgency = C.to_num(item.get("urgency", 3), 3) or 3
    conf = max(0.0, min(1.0, conf))
    effort = max(1.0, min(5.0, effort))
    urgency = max(1.0, min(5.0, urgency))
    approval = C.parse_bool(item.get("requires_approval"), False)
    return {
        "id": str(item.get("id", "")).strip(),
        "scenario": str(item.get("scenario", "")).strip(),
        "asin": str(item.get("asin", "")).strip(),
        "issue": str(item.get("issue", "")).strip(),
        "action": str(item.get("action", "")).strip(),
        "expected_impact": impact,
        "confidence": conf,
        "effort": effort,
        "urgency": urgency,
        "source_skill": str(item.get("source_skill", "")).strip(),
        "requires_approval": approval,
        "owner": str(item.get("owner", "")).strip(),
        "due": str(item.get("due", "")).strip(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    raw = load_actions(args.input)
    if args.inspect:
        print("count:", len(raw))
        for x in raw[:3]:
            print(x)
        return
    items = [normalize(x) for x in raw if str(x.get("action", "")).strip()]
    if not items:
        raise SystemExit("No action items found (need at least action).")

    max_impact = max([x["expected_impact"] for x in items if x["expected_impact"] > 0] or [1.0])
    for x in items:
        imp_score = (max(0.0, x["expected_impact"]) / max_impact) * 100
        x["priority_score"] = round(0.40 * imp_score + 0.20 * x["confidence"] * 100 + 0.25 * (x["urgency"] / 5) * 100
                                    + 0.15 * ((6 - x["effort"]) / 5) * 100, 1)
    items.sort(key=lambda x: (-x["priority_score"], -x["expected_impact"]))
    for i, x in enumerate(items, 1):
        x["rank"] = i
        if x["priority_score"] >= 65:
            x["bucket"] = "今日必做"
        elif x["priority_score"] >= 45:
            x["bucket"] = "本周"
        else:
            x["bucket"] = "观察"

    total_impact = sum(x["expected_impact"] for x in items if x["expected_impact"] > 0)
    today = [x for x in items if x["bucket"] == "今日必做"]
    week = [x for x in items if x["bucket"] == "本周"]
    watch = [x for x in items if x["bucket"] == "观察"]
    approvals = [x for x in items if x["requires_approval"]]
    summary = {
        "action_count": len(items), "today_count": len(today), "week_count": len(week), "watch_count": len(watch),
        "approval_count": len(approvals), "total_expected_impact": round(total_impact, 2),
        "today_impact": round(sum(x["expected_impact"] for x in today), 2),
        "top3": [{"rank": x["rank"], "asin": x["asin"], "action": x["action"], "impact": x["expected_impact"], "score": x["priority_score"]} for x in items[:3]],
    }

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    C.write_json(os.path.join(outdir, "action_plan.json"), {"summary": summary, "actions": items})

    rows = [[x["rank"], x["bucket"], x["priority_score"], x["scenario"], x["asin"], x["issue"], x["action"],
             x["expected_impact"], x["confidence"], x["effort"], x["urgency"], x["source_skill"],
             "是" if x["requires_approval"] else "", x["owner"], x["due"],
             x["confidence"] * 100] for x in items]
    sheets = [
        {"name": "01-行动清单", "headers": ["排名", "分组", "优先级分", "场景", "ASIN", "问题", "动作", "预估影响金额",
                                            "置信度", "难度", "紧急度", "来源技能", "需确认", "负责人", "截止", "置信度%"],
         "rows": rows, "formats": {1: C.FMT_INT, 3: C.FMT_1, 8: C.FMT_MONEY, 9: C.FMT_PCT, 10: C.FMT_1, 11: C.FMT_1, 16: C.FMT_1},
         "widths": [5, 8, 7, 12, 12, 24, 46, 11, 7, 5, 6, 28, 6, 8, 10, 8]},
        {"name": "02-待确认", "headers": ["排名", "ASIN", "动作", "预估影响金额", "来源技能", "需老板拍板"],
         "rows": [[x["rank"], x["asin"], x["action"], x["expected_impact"], x["source_skill"], "是"] for x in approvals],
         "formats": {4: C.FMT_MONEY}},
        {"name": "03-说明", "headers": ["项目", "说明"], "rows": [
            ["优先级分", "40% 影响金额（归一化）+ 20% 置信度 + 25% 紧急度 + 15% 低难度"],
            ["分组", "≥65 今日必做；45–64 本周；<45 观察"],
            ["需确认", "列出需老板拍板的动作（预算/采购/暂停/降价等）"],
            ["自动化程度", "上传分析：只汇总与排序建议，不自动执行任何后台操作"],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "action_plan.xlsx"), sheets, title="运营行动清单（老板版）")

    lines = ["# 运营行动清单（老板版）", "",
             f"**一句话结论**：共 {len(items)} 项行动，今日必做 {len(today)} 项，本周 {len(week)} 项；"
             f"预估影响金额合计 {total_impact:,.2f}；其中 {len(approvals)} 项需你拍板。",
             "", "## 今日必做", ""]
    for x in today:
        lines.append(f"{x['rank']}. **{x['asin']} · {x['action']}**（影响 {x['expected_impact']:,.2f}，置信度 {C.fmt_pct(x['confidence'])}，{x['source_skill']}）")
    if week:
        lines += ["", "## 本周", ""]
        for x in week:
            lines.append(f"- {x['asin']} · {x['action']}（影响 {x['expected_impact']:,.2f}）")
    if watch:
        lines += ["", "## 观察", ""]
        for x in watch:
            lines.append(f"- {x['asin']} · {x['action']}（影响 {x['expected_impact']:,.2f}）")
    if approvals:
        lines += ["", "## 需要老板拍板", ""]
        for x in approvals:
            lines.append(f"- {x['asin']} · {x['action']}（影响 {x['expected_impact']:,.2f}）")
    lines += ["", "> 优先级 = 40% 影响 + 20% 置信度 + 25% 紧急度 + 15% 低难度；只汇总建议，不自动执行。"]
    C.write_text(os.path.join(outdir, "action_plan.md"), "\n".join(lines))

    print(f"Actions: {len(items)}  Today: {len(today)}  Week: {len(week)}  Watch: {len(watch)}  Total impact: {total_impact:,.2f}")
    for x in items[:8]:
        print(f"  #{x['rank']} [{x['bucket']}] score={x['priority_score']} {x['asin']} {x['action'][:50]} impact={x['expected_impact']}")
    print("Wrote:", os.path.join(outdir, "action_plan.xlsx"), "| action_plan.md | action_plan.json")


if __name__ == "__main__":
    main()
