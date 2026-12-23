#!/usr/bin/env python3
"""Customer complaints & returns analysis (客诉退货分析).

Usage:
    python3 return_analysis.py --input returns.csv --sales sales.csv --complaints complaints.csv --outdir out
    python3 return_analysis.py --input returns.csv --inspect

Outputs: return_analysis.xlsx, return_analysis.json, return_analysis.md
"""
import argparse
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "order_id": ["order_id", "order", "订单号", "订单编号"],
    "sku": ["sku", "SKU", "msku"],
    "asin": ["asin", "ASIN"],
    "return_date": ["return_date", "退货日期", "退款日期", "日期"],
    "quantity": ["quantity", "退货数量", "数量", "qty", "件数"],
    "refund_amount": ["refund_amount", "退款金额", "退货金额", "退款额"],
    "reason": ["reason", "退货原因", "原因", "return_reason"],
    "condition": ["condition", "退货状态", "货物状态", "condition_status", "status"],
    "buyer_comment": ["buyer_comment", "comment", "买家评论", "买家留言", "退货备注", "备注", "feedback"],
}

SALES_ALIASES = {"sku": ["sku", "SKU"], "asin": ["asin", "ASIN"], "units_sold": ["units_sold", "销量", "销售量", "units", "销售数量"]}
COMPLAINT_ALIASES = {"sku": ["sku", "SKU"], "asin": ["asin", "ASIN"], "comment": ["comment", "text", "content", "客诉内容", "内容", "message", "评价内容"],
                     "date": ["date", "日期"]}

ROOT_CAUSES = [
    ("质量/做工", ["quality", "defect", "defective", "broke", "broken", "tear", "torn", "ripped", "thin", "cheap",
               "fell apart", "leak", "leaks", "leaking", "water through", "mold", "mildew", "smell", "质量", "破", "薄", "做工", "漏水", "渗水", "发霉"]),
    ("尺码不符", ["too short", "too long", "size", "smaller", "larger", "doesn't fit", "dimension", "尺寸", "太短", "太长", "偏小", "偏大"]),
    ("描述不符", ["not as described", "different from", "description", "picture", "photo", "color is", "描述不符", "与图片不符", "颜色不对"]),
    ("损坏/瑕疵", ["damaged", "dirty", "stain", "scratch", "crushed", "missing part", "破损", "脏", "瑕疵"]),
    ("发错/漏发", ["wrong item", "wrong size", "missing", "not received", "instead of", "发错", "漏发", "少发"]),
    ("物流/包装", ["late", "shipping delay", "delivery", "packaging", "物流", "包装破损"]),
    ("不喜欢/无需", ["no longer needed", "changed mind", "don't like", "not needed", "不喜欢", "不需要", "不喜欢了"]),
]

COMPLAINT_THEMES = [
    ("漏水/不防水", ["leak", "leaks", "leaking", "water", "wet", "soaked", "漏水", "渗水", "不防水"]),
    ("发霉/异味", ["mold", "mildew", "smell", "odor", "stink", "发霉", "霉", "异味", "臭"]),
    ("尺寸/长度", ["short", "length", "size", "long", "too small", "too big", "尺寸", "太短", "太长", "偏小", "偏大"]),
    ("颜色/色差", ["color", "colour", "faded", "white", "grey", "gray", "颜色", "色差", "褪色"]),
    ("挂钩/配件", ["hook", "hooks", "ring", "rings", "hooks missing", "挂钩", "扣环", "配件"]),
    ("破损/开裂", ["rip", "torn", "broken", "crack", "cracked", "破损", "裂", "断"]),
    ("质量/偏薄", ["quality", "thin", "cheap", "flimsy", "质量", "薄", "廉价"]),
    ("包装/物流", ["packaging", "box", "package", "shipping", "late", "包装", "物流", "延迟"]),
    ("少件/错发", ["missing", "wrong", "少件", "错发", "漏发"]),
]

REPLIES = [
    ("质量/做工", "品质问题（破损/做工/偏薄）",
     "Dear customer, thank you for your feedback and we are truly sorry the item did not meet your expectations. "
     "Please reply with your order ID and a photo of the issue — we will arrange a full refund or a free replacement right away, "
     "and share the batch details with our quality team so this does not happen again.",
     "感谢您的反馈，非常抱歉产品未达到预期。请提供订单号和问题照片，我们将立即为您安排退款或免费补发，并把批次信息反馈给质检团队。",
     "排查批次/供应商质检报告；加强出厂抽检；核对材质克重与描述一致"),
    ("尺码不符", "尺寸/规格不符（too short / size）",
     "Dear customer, we are sorry for the inconvenience with the size. Our product measures {size} — we have shared the size guide below. "
     "Please let us know whether you prefer a replacement in the correct size or a full refund; we will process it immediately.",
     "非常抱歉尺寸给您带来不便。本产品规格为 {size}，请确认是否需要更换正确尺寸或全额退款，我们会立即处理。",
     "在主图/副图加入带单位的尺寸图；标题与五点写清尺寸；A+ 增加尺寸说明"),
    ("描述不符", "描述不符（颜色/功能/图片）",
     "Dear customer, we apologize that the product did not match your expectation. We are reviewing our listing photos and description "
     "against your feedback. Please let us know if you would like a refund or replacement — we will take care of it.",
     "非常抱歉产品与您的预期不符。我们正在核对 Listing 图片与描述，请告知需要退款还是换货，我们会尽快处理。",
     "核对 Listing 颜色/功能描述与实拍图；补充场景说明与规格参数"),
    ("损坏/瑕疵", "到货破损/脏污/少件",
     "Dear customer, we are very sorry your item arrived damaged/incomplete. Please send us a photo of the package and item — "
     "we will send a free replacement or issue a full refund immediately and report the issue to our warehouse team.",
     "非常抱歉您收到的商品破损/少件。请提供外箱与商品照片，我们将立即免费补发或全额退款，并反馈仓库核查。",
     "加强包装（加厚袋/护角）；核查装箱清单与仓库拣货"),
    ("物流/包装", "物流延迟/包装问题",
     "Dear customer, we apologize for the delivery delay. We are checking the carrier status for your order and will keep you updated. "
     "If you prefer, we can arrange a replacement or a refund right away.",
     "非常抱歉物流延误。我们正在查询物流状态并会及时同步；如需要，也可立即为您安排补发或退款。",
     "更换物流渠道/入仓节奏；包装防潮防压"),
    ("不喜欢/无需", "买家改变主意",
     "Dear customer, thank you for your order. We understand the item may not be what you need. You can follow the standard Amazon return "
     "process for a refund, and we would appreciate any feedback that helps us improve.",
     "感谢您的订购。如商品不符合需求，可按亚马逊标准退货流程申请退款；也欢迎告知原因帮助我们改进。",
     "无需改产品；检查 Listing 是否夸大导致预期偏差"),
    ("发错/漏发", "发错货/漏发",
     "Dear customer, we are sorry you received the wrong or missing item. Please confirm the item you received — we will ship the correct one "
     "or issue a full refund immediately.",
     "非常抱歉发错/漏发。请确认收到的商品，我们将立即补发正确商品或全额退款。",
     "核查仓库拣货/SKU 标签；出货前二次扫描"),
    ("其他", "其他原因",
     "Dear customer, thank you for your feedback. We are sorry for the inconvenience. Please share more details about the issue and we will "
     "do our best to resolve it with a refund or replacement.",
     "感谢您的反馈，很抱歉给您带来不便。请补充具体问题，我们会尽快以退款或换货方式为您解决。",
     "人工复核退货原因并归类"),
]


def classify_root_cause(text):
    low = str(text or "").lower()
    for cause, kws in ROOT_CAUSES:
        for kw in kws:
            if kw in low:
                return cause
    return "其他"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--sales", default="")
    ap.add_argument("--complaints", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--return-shipping", type=float, default=5.0)
    ap.add_argument("--min-return-rate", type=float, default=0.05)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["reason"] and not col["sku"] and not col["asin"]:
        raise SystemExit("Need reason and sku/asin columns. Run --inspect.")

    warnings = []
    if not col["reason"]:
        warnings.append("缺少 reason（退货原因）：无法做原因帕累托，仅按根因/客诉分析。")
    if not col["refund_amount"]:
        warnings.append("缺少 refund_amount：退款金额按 0 处理。")

    returns = []
    for r in raw_rows:
        qty = C.to_num(C.col(r, col["quantity"], 1), 1) if col["quantity"] else 1.0
        if qty <= 0:
            qty = 1.0
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip() or "UNKNOWN"
        reason = str(C.col(r, col["reason"], "")).strip() or "未填写"
        comment = str(C.col(r, col["buyer_comment"], "")).strip() if col["buyer_comment"] else ""
        refund = C.to_num(C.col(r, col["refund_amount"], 0), 0) if col["refund_amount"] else 0.0
        d = C.parse_date(C.col(r, col["return_date"], None)) if col["return_date"] else None
        root = classify_root_cause(reason + " " + comment)
        returns.append({"order_id": str(C.col(r, col["order_id"], "")).strip() if col["order_id"] else "",
                        "sku": sku, "date": d, "quantity": qty, "refund": refund, "reason": reason,
                        "condition": str(C.col(r, col["condition"], "")).strip() if col["condition"] else "",
                        "comment": comment, "root_cause": root})
    if not returns:
        raise SystemExit("No return rows found.")

    # reasons pareto
    reason_acc = defaultdict(lambda: {"quantity": 0.0, "refund": 0.0, "records": 0, "roots": set()})
    for x in returns:
        a = reason_acc[x["reason"]]
        a["quantity"] += x["quantity"]
        a["refund"] += x["refund"]
        a["records"] += 1
        a["roots"].add(x["root_cause"])
    total_refund = sum(x["refund"] for x in returns)
    total_qty = sum(x["quantity"] for x in returns)
    reasons = []
    for reason, a in reason_acc.items():
        reasons.append({"reason": reason, "records": a["records"], "quantity": round(a["quantity"], 1),
                        "refund": round(a["refund"], 2), "root_cause": "、".join(sorted(a["roots"])),
                        "share": round(C.safe_div(a["refund"], total_refund) or (C.safe_div(a["quantity"], total_qty) or 0.0), 4)})
    reasons.sort(key=lambda x: (-x["refund"], -x["quantity"]))
    cum = 0.0
    for r in reasons:
        cum += r["share"]
        r["cum_share"] = round(min(1.0, cum), 4)
        r["pareto_core"] = r["cum_share"] <= 0.8 + 1e-9

    root_acc = defaultdict(lambda: {"quantity": 0.0, "refund": 0.0, "records": 0})
    for x in returns:
        a = root_acc[x["root_cause"]]
        a["quantity"] += x["quantity"]
        a["refund"] += x["refund"]
        a["records"] += 1
    root_causes = sorted([{"root_cause": k, "records": v["records"], "quantity": round(v["quantity"], 1),
                           "refund": round(v["refund"], 2),
                           "share": round(C.safe_div(v["refund"], total_refund) or 0.0, 4)} for k, v in root_acc.items()],
                         key=lambda x: -x["refund"])

    # sales (return rate)
    sales_map = {}
    if args.sales:
        sh, srows = C.read_table(args.sales)
        scol = C.resolve_columns(sh, SALES_ALIASES)
        for r in srows:
            k = str(C.col(r, scol["sku"], "")).strip() or str(C.col(r, scol["asin"], "")).strip()
            if k:
                sales_map[k] = sales_map.get(k, 0.0) + C.to_num(C.col(r, scol["units_sold"], 0), 0)
    sku_acc = defaultdict(lambda: {"quantity": 0.0, "refund": 0.0, "records": 0})
    for x in returns:
        a = sku_acc[x["sku"]]
        a["quantity"] += x["quantity"]
        a["refund"] += x["refund"]
        a["records"] += 1
    skus = []
    for sku, a in sku_acc.items():
        sold = sales_map.get(sku)
        rate = (a["quantity"] / sold) if (sold and sold > 0) else None
        skus.append({"sku": sku, "records": a["records"], "return_units": round(a["quantity"], 1),
                     "refund": round(a["refund"], 2), "units_sold": sold,
                     "return_rate": round(rate, 4) if rate is not None else None,
                     "high_return_rate": bool(rate is not None and rate > args.min_return_rate)})
    skus.sort(key=lambda x: (-x["refund"], -x["return_units"]))
    overall_return_rate = None
    if sales_map:
        total_sold = sum(sales_map.values())
        overall_return_rate = round(total_qty / total_sold, 4) if total_sold > 0 else None

    # monthly trend
    month_acc = defaultdict(lambda: {"quantity": 0.0, "refund": 0.0, "records": 0})
    for x in returns:
        if x["date"]:
            m = x["date"].strftime("%Y-%m")
            month_acc[m]["quantity"] += x["quantity"]
            month_acc[m]["refund"] += x["refund"]
            month_acc[m]["records"] += 1
    monthly = [{"month": m, "records": v["records"], "quantity": round(v["quantity"], 1), "refund": round(v["refund"], 2)}
               for m, v in sorted(month_acc.items())]

    # complaint themes
    texts = []
    for x in returns:
        if x["comment"]:
            texts.append({"sku": x["sku"], "text": x["comment"], "source": "退货评论"})
    if args.complaints:
        ch, crows = C.read_table(args.complaints)
        ccol = C.resolve_columns(ch, COMPLAINT_ALIASES)
        if ccol["comment"]:
            for r in crows:
                t = str(C.col(r, ccol["comment"], "")).strip()
                if t:
                    texts.append({"sku": str(C.col(r, ccol["sku"], "")).strip() or str(C.col(r, ccol["asin"], "")).strip(),
                                  "text": t, "source": "客诉"})
    themes = []
    for theme, kws in COMPLAINT_THEMES:
        hits = [t for t in texts if any(kw in t["text"].lower() for kw in kws)]
        if hits:
            themes.append({"theme": theme, "mentions": len(hits),
                           "samples": [h["text"][:80] for h in hits[:3]],
                           "skus": sorted({h["sku"] for h in hits if h["sku"]})})
    themes.sort(key=lambda x: -x["mentions"])

    total_shipping = total_qty * args.return_shipping
    total_loss = total_refund + total_shipping
    top_reason = reasons[0] if reasons else None
    top_root = root_causes[0] if root_causes else None
    top_sku_refund = skus[0] if skus else None

    # replies per root cause present
    present_roots = {k for k in root_acc}
    replies = []
    for code, label, en, zh, action in REPLIES:
        if code in present_roots or (code == "其他" and not present_roots):
            size_hint = "72x72 inch / 84 inch (see size chart)"
            replies.append({"root_cause": code, "title": label,
                            "reply_en": en.replace("{size}", size_hint), "reply_zh": zh.replace("{size}", size_hint),
                            "action": action,
                            "related_refund": round(root_acc.get(code, {}).get("refund", 0.0), 2),
                            "related_units": round(root_acc.get(code, {}).get("quantity", 0.0), 1)})

    summary = {
        "return_records": len(returns), "return_units": round(total_qty, 1),
        "refund_total": round(total_refund, 2),
        "return_shipping_cost": round(total_shipping, 2),
        "total_loss": round(total_loss, 2),
        "reason_count": len(reasons),
        "top_reason": {"reason": top_reason["reason"], "records": top_reason["records"],
                       "refund": top_reason["refund"], "share": top_reason["share"]} if top_reason else None,
        "top_root_cause": {"root_cause": top_root["root_cause"], "refund": top_root["refund"],
                           "share": top_root["share"]} if top_root else None,
        "top_sku_by_refund": top_sku_refund["sku"] if top_sku_refund else None,
        "overall_return_rate": overall_return_rate,
        "high_return_rate_skus": [s["sku"] for s in skus if s["high_return_rate"]],
        "complaint_text_count": len(texts),
        "top_complaint_theme": themes[0]["theme"] if themes else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "reasons": reasons, "root_causes": root_causes, "skus": skus,
               "monthly": monthly, "themes": themes, "replies": replies}

    reason_rows = [[i + 1, r["reason"], r["root_cause"], r["records"], r["quantity"], r["refund"], r["share"],
                    r["cum_share"], "是" if r["pareto_core"] else ""] for i, r in enumerate(reasons)]
    sku_rows = [[s["sku"], s["records"], s["return_units"], s["refund"], s["units_sold"], s["return_rate"],
                 "是" if s["high_return_rate"] else "否"] for s in skus]
    theme_rows = [[t["theme"], t["mentions"], "；".join(t["samples"]), "、".join(t["skus"])] for t in themes]
    reply_rows = [[r["title"], r["related_units"], r["related_refund"], r["reply_en"], r["reply_zh"], r["action"]] for r in replies]
    month_rows = [[m["month"], m["records"], m["quantity"], m["refund"]] for m in monthly]

    sheets = [
        {"name": "01-退货总览", "headers": ["指标", "数值"], "rows": [
            ["退货记录数", summary["return_records"]], ["退货件数", summary["return_units"]],
            ["退款总额", summary["refund_total"]], ["退货处理成本", summary["return_shipping_cost"]],
            ["总损失", summary["total_loss"]], ["退货原因数", summary["reason_count"]],
            ["最大原因", f"{top_reason['reason']}（{top_reason['records']} 条，退款 {top_reason['refund']}，占 {top_reason['share']:.0%}）" if top_reason else "—"],
            ["最大根因", f"{top_root['root_cause']}（退款 {top_root['refund']}，占 {top_root['share']:.0%}）" if top_root else "—"],
            ["退款最高 SKU", summary["top_sku_by_refund"] or "—"],
            ["整体退货率", summary["overall_return_rate"]],
            ["高退货率 SKU", "、".join(summary["high_return_rate_skus"]) or "无"],
            ["最大客诉主题", summary["top_complaint_theme"] or "—"],
        ], "formats": {2: C.FMT_2}, "widths": [18, 70]},
        {"name": "02-退货原因帕累托", "headers": ["排名", "退货原因", "根因", "记录数", "件数", "退款金额", "占比", "累计占比", "核心原因(80%)"],
         "rows": reason_rows, "formats": {4: C.FMT_INT, 5: C.FMT_1, 6: C.FMT_MONEY, 7: C.FMT_PCT, 8: C.FMT_PCT},
         "widths": [6, 34, 14, 8, 7, 11, 8, 9, 12]},
        {"name": "03-SKU退货率", "headers": ["SKU", "退货记录", "退货件数", "退款金额", "销量", "退货率", "高退货率"],
         "rows": sku_rows, "formats": {2: C.FMT_INT, 3: C.FMT_1, 4: C.FMT_MONEY, 5: C.FMT_INT, 6: C.FMT_PCT},
         "widths": [14, 9, 9, 11, 10, 9, 9]},
        {"name": "04-客诉主题", "headers": ["主题", "提及次数", "原文摘录", "涉及 SKU"],
         "rows": theme_rows, "widths": [16, 9, 60, 20]},
        {"name": "05-回复话术与改进", "headers": ["根因", "涉及件数", "涉及退款", "英文回复草稿", "中文回复草稿", "改进动作"],
         "rows": reply_rows, "widths": [18, 8, 10, 60, 40, 40]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input) + (f" + {os.path.basename(args.sales)}" if args.sales else "") + (f" + {os.path.basename(args.complaints)}" if args.complaints else "")],
            ["损失口径", f"总损失 = 退款金额 + 退货件数 × {args.return_shipping:g}（退货处理成本）"],
            ["高退货率阈值", f">{args.min_return_rate:.0%}"],
            ["自动化程度", "上传分析：只输出分析与回复草稿，不发送/不退款"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 80]},
    ]
    if month_rows:
        sheets.append({"name": "07-月度趋势", "headers": ["月份", "退货记录", "退货件数", "退款金额"], "rows": month_rows,
                       "formats": {2: C.FMT_INT, 3: C.FMT_1, 4: C.FMT_MONEY}, "widths": [10, 9, 9, 11]})

    md = ["# 客诉退货分析", "",
          f"**一句话结论**：{summary['return_records']} 条退货、{summary['return_units']} 件，退款 {C.fmt_money(summary['refund_total'])}，"
          f"总损失 {C.fmt_money(summary['total_loss'])}；最大原因：**{top_reason['reason']}**（退款 {C.fmt_money(top_reason['refund'])}，占 {top_reason['share']:.0%}）"
          if top_reason else f"**一句话结论**：{summary['return_records']} 条退货，总损失 {C.fmt_money(summary['total_loss'])}", "",
          "## 退货原因帕累托", ""]
    md += C.md_table(["排名", "退货原因", "根因", "件数", "退款金额", "占比", "累计占比"],
                     [[i + 1, r["reason"], r["root_cause"], r["quantity"], C.fmt_money(r["refund"]), C.fmt_pct(r["share"]), C.fmt_pct(r["cum_share"])]
                      for i, r in enumerate(reasons[:15])],
                     ["r", "l", "l", "r", "r", "r", "r"])
    if skus:
        md += ["", "## SKU 退货率", ""]
        md += C.md_table(["SKU", "退货件数", "退款金额", "销量", "退货率", "高退货率"],
                         [[s["sku"], s["return_units"], C.fmt_money(s["refund"]), s["units_sold"],
                           C.fmt_pct(s["return_rate"]), "是" if s["high_return_rate"] else "否"] for s in skus],
                         ["l", "r", "r", "r", "r", "l"])
    if themes:
        md += ["", "## 客诉主题", ""]
        md += C.md_table(["主题", "提及次数", "原文摘录"], [[t["theme"], t["mentions"], "；".join(t["samples"][:2])] for t in themes],
                         ["l", "r", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 回复话术为草稿：发送前请人工核对订单信息；站内信 14 天内回复、不索评、不站外引流。"]

    C.write_outputs(args.outdir, "return_analysis", sheets, payload, md, title="客诉退货分析")
    print(f"Return analysis: records={len(returns)} units={total_qty:.0f} refund={total_refund:.2f} loss={total_loss:.2f} top_reason={top_reason['reason'] if top_reason else None} themes={len(themes)}")
    print("Wrote:", os.path.join(args.outdir, "return_analysis.xlsx"), "| return_analysis.md | return_analysis.json")


if __name__ == "__main__":
    main()
