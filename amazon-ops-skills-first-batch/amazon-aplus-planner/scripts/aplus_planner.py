#!/usr/bin/env python3
"""A+ brand content planner (A+ 品牌内容策划).

Usage:
    python3 aplus_planner.py --input brand.csv --outdir out
    python3 aplus_planner.py --input brand.csv --inspect

Outputs: aplus_plan.xlsx, aplus_plan.json, aplus_plan.md
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "brand_name": ["brand_name", "brand", "品牌", "品牌名"],
    "product_name": ["product_name", "product", "产品名称", "品名", "产品"],
    "category": ["category", "类目", "品类"],
    "brand_story": ["brand_story", "品牌故事", "品牌介绍", "品牌定位"],
    "target_audience": ["target_audience", "目标人群", "人群", "受众"],
    "pain_points": ["pain_points", "痛点", "用户痛点"],
    "differentiators": ["differentiators", "main_usp", "核心卖点", "卖点", "差异化"],
    "keywords": ["keywords", "关键词", "核心关键词"],
    "material": ["material", "材质"],
    "size": ["size", "尺寸", "规格"],
    "certifications": ["certifications", "认证", "证书"],
    "review_highlights": ["review_highlights", "好评亮点", "评论亮点", "voc"],
    "competitor_aplus_notes": ["competitor_aplus_notes", "竞品a+", "竞品观察"],
    "video_available": ["video_available", "是否有视频", "品牌视频", "video"],
}

BANNED_PHRASES = ["best seller", "#1", "best ", "top rated", "100%", "guarantee", "free shipping",
                  "fda approved", "cure", "treat", "money back", "warranty", "www.", ".com", "@",
                  "covid", "antibacterial", "organic", "non-toxic", "eco-friendly"]


def split_list(v):
    if v is None:
        return []
    s = str(v).strip()
    if not s:
        return []
    for sep in ("；", ";", "|", "、", "\n"):
        s = s.replace(sep, ";")
    return [x.strip() for x in s.split(";") if x.strip()]


def scan_banned(fields):
    hits = []
    for field, value in fields.items():
        text = str(value or "").lower()
        if not text:
            continue
        for phrase in BANNED_PHRASES:
            if phrase.strip() and phrase in text:
                idx = text.find(phrase)
                snippet = str(value)[max(0, idx - 20): idx + len(phrase) + 20].strip()
                hits.append({"field": field, "phrase": phrase.strip(), "snippet": snippet})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["brand_name"] and not col["product_name"]:
        raise SystemExit("Need brand_name or product_name column. Run --inspect.")

    plans = []
    warnings = []
    for r in raw_rows:
        f = {k: str(C.col(r, col[k], "")).strip() for k in ALIASES}
        if not f["brand_name"] and not f["product_name"] and not f["brand_story"]:
            continue
        diffs = split_list(f["differentiators"])
        pains = split_list(f["pain_points"])
        kws = split_list(f["keywords"])
        reviews = split_list(f["review_highlights"])
        brand = f["brand_name"] or "Our Brand"
        product = f["product_name"] or "This Product"

        modules = []
        # M1 brand story
        modules.append({
            "no": 1, "module": "品牌故事 Banner", "amazon_type": "Standard Image Header with Text",
            "goal": "建立品牌信任与调性", "priority": "P0",
            "copy_points": f["brand_story"] or f"讲清 {brand} 为什么做这个产品、为谁而做",
            "asset": "品牌 Logo（透明底）+ 1 张品牌生活场景大图", "size": "970×600",
            "headline": f"{brand}: designed for everyday life",
            "subhead": f["brand_story"][:120] if f["brand_story"] else f"Meet {brand} — quality you can feel every day",
            "body": f["brand_story"] or f"{brand} focuses on thoughtful design and reliable quality for {f['target_audience'] or 'every home'}.",
        })
        # M2 three selling points
        points = (diffs + ["", "", ""])[:3]
        modules.append({
            "no": 2, "module": "核心卖点三栏", "amazon_type": "Standard Three Images & Text",
            "goal": "把 3 个核心卖点可视化", "priority": "P0",
            "copy_points": "；".join([p for p in points if p]) or "补充 3 个核心卖点",
            "asset": "3 张卖点图 300×300（细节/功能/场景）", "size": "3×(300×300)",
            "headline": f"Three reasons to choose {product}",
            "subhead": "",
            "body": " | ".join([p for p in points if p]),
        })
        # M3 comparison chart
        modules.append({
            "no": 3, "module": "产品对比表", "amazon_type": "Standard Comparison Chart",
            "goal": "与普通款/系列对比，突出差异", "priority": "P1",
            "copy_points": ("对比项：" + "、".join(diffs[:4])) if diffs else "对比普通款：材质/耐用/功能/包装",
            "asset": "对比表底图 970×300 + 产品小图 200×200", "size": "970×300",
            "headline": f"{product} vs ordinary alternatives",
            "subhead": "",
            "body": "对比维度建议：材质 / 使用寿命 / 易清洁 / 配件清单",
        })
        # M4 scenario / audience
        scenes = "；".join([x for x in [f["target_audience"], "、".join(pains[:3])] if x])
        modules.append({
            "no": 4, "module": "场景/人群", "amazon_type": "Standard Single Image & Sidebar",
            "goal": "代入真实使用场景，直击痛点", "priority": "P1",
            "copy_points": scenes or "补充使用场景与目标人群",
            "asset": "场景大图 970×600 + 1 张细节小图", "size": "970×600",
            "headline": f"Made for {f['target_audience'] or 'your everyday routine'}",
            "subhead": (f"Solves {pains[0]}" if pains else "")[:120],
            "body": f"Thoughtful details that fit {f['target_audience'] or 'real life'}.",
        })
        # M5 specs
        spec_text = "；".join([x for x in [f["material"] and f"材质：{f['material']}", f["size"] and f"尺寸：{f['size']}"] if x])
        modules.append({
            "no": 5, "module": "规格/材质", "amazon_type": "Standard Technical Specifications",
            "goal": "参数透明，减少尺寸/材质纠纷", "priority": "P1",
            "copy_points": spec_text or "补充材质、尺寸、重量、洗护",
            "asset": "规格图 970×300（含尺寸标注）", "size": "970×300",
            "headline": "Specifications & materials",
            "subhead": "",
            "body": spec_text or "Add material, dimensions and care details.",
        })
        # M6 reviews
        modules.append({
            "no": 6, "module": "口碑/评价", "amazon_type": "Standard Product Description Text",
            "goal": "社会证明：真实评价与痛点解决", "priority": "P2",
            "copy_points": "；".join(reviews[:3]) if reviews else ("突出解决痛点：" + "、".join(pains[:2]) if pains else "补充好评原话/评分"),
            "asset": "评价截图（需真实）+ 图标", "size": "970×auto",
            "headline": "What customers say",
            "subhead": "",
            "body": reviews[0] if reviews else "Real feedback from everyday users.",
        })
        # M7 certifications / box
        if f["certifications"] or col["certifications"]:
            modules.append({
                "no": 7, "module": "认证/包装清单", "amazon_type": "Standard Image Header with Text",
                "goal": "信任背书：认证与包装清单", "priority": "P2",
                "copy_points": (f"认证：{f['certifications']}" if f["certifications"] else "包装清单"),
                "asset": "认证证书图 + 包装清单图 970×300", "size": "970×300",
                "headline": "Certified quality",
                "subhead": "",
                "body": f"Certifications: {f['certifications']}" if f["certifications"] else "What's in the box",
            })
        if C.parse_bool(f["video_available"], False):
            modules.append({
                "no": len(modules) + 1, "module": "品牌视频", "amazon_type": "Standard Brand Video",
                "goal": "动态演示使用过程与效果", "priority": "P2",
                "copy_points": "15–30 秒：痛点 → 产品演示 → 场景 → 品牌",
                "asset": "16:9 视频 1 条", "size": "16:9",
                "headline": f"See {product} in action", "subhead": "", "body": "",
            })

        hits = scan_banned(f)
        compliance = [
            {"item": "无价格/促销/免运费信息", "status": "通过" if not any(h["phrase"] in ("free shipping",) for h in hits) else "需修改"},
            {"item": "无联系方式/网址/邮箱", "status": "通过" if not any(h["field"] in ("brand_story", "competitor_aplus_notes") and h["phrase"] in ("www.", ".com", "@") for h in hits) else "需修改"},
            {"item": "无绝对化用语", "status": "通过" if not any(h["phrase"] in ("best seller", "#1", "best ", "top rated", "100%", "guarantee") for h in hits) else "需修改"},
            {"item": "无医疗/功效宣称", "status": "通过" if not any(h["phrase"] in ("fda approved", "cure", "treat", "antibacterial") for h in hits) else "需确认依据"},
            {"item": "认证/环保宣称有证书", "status": ("需确认：环保/有机宣称需有证书" if any(h["phrase"] in ("organic", "non-toxic", "eco-friendly") for h in hits) and not f["certifications"] else ("通过（需核对证书真实）" if f["certifications"] else "通过"))},
            {"item": "图片含文字在移动端可读（≥24px 等效）", "status": "待设计确认"},
            {"item": "未贬低竞品/未用他人商标", "status": "通过"},
        ]

        keyword_map = [{"keyword": k, "module": ("M2 三栏卖点" if i < 3 else "M1 品牌故事/文本")} for i, k in enumerate(kws)]
        plans.append({
            "brand_name": brand, "product_name": product, "category": f["category"],
            "modules": modules, "compliance": compliance, "banned_hits": hits,
            "keyword_map": keyword_map,
            "assets": [{"module": m["no"], "asset": m["asset"], "size": m["size"]} for m in modules],
        })
        if hits:
            warnings.append(f"{product}: 输入文本命中 {len(hits)} 个敏感词/绝对化用语（见合规检查）。")

    if not plans:
        raise SystemExit("No valid brand/product rows.")

    p0 = plans[0]
    summary = {
        "plan_count": len(plans),
        "brand_name": p0["brand_name"],
        "product_name": p0["product_name"],
        "module_count": len(p0["modules"]),
        "module_types": [m["amazon_type"] for m in p0["modules"]],
        "asset_count": len(p0["assets"]),
        "priority_modules": [m["module"] for m in p0["modules"] if m["priority"] == "P0"],
        "keyword_count": len(p0["keyword_map"]),
        "banned_hit_count": sum(len(p["banned_hits"]) for p in plans),
        "headline": p0["modules"][0]["headline"],
        "warnings": warnings,
    }
    payload = {"summary": summary, "plans": plans}

    mod_rows = [[m["no"], m["module"], m["amazon_type"], m["priority"], m["goal"], m["copy_points"], m["asset"], m["size"]]
                for m in p0["modules"]]
    copy_rows = [[m["no"], m["module"], m["headline"], m["subhead"], m["body"]] for m in p0["modules"]]
    comp_rows = [[c["item"], c["status"]] for c in p0["compliance"]]
    for h in p0["banned_hits"]:
        comp_rows.append([f"命中敏感词：「{h['phrase']}」", f"{h['field']}：{h['snippet']}"])
    asset_rows = [[a["module"], a["asset"], a["size"]] for a in p0["assets"]]

    sheets = [
        {"name": "01-A+模块规划", "headers": ["序号", "模块", "亚马逊模块类型", "优先级", "目标", "文案要点", "素材需求", "尺寸参考"],
         "rows": mod_rows, "widths": [6, 16, 34, 7, 26, 40, 34, 14]},
        {"name": "02-文案草稿(英文)", "headers": ["序号", "模块", "Headline", "Subhead", "Body / Bullets"],
         "rows": copy_rows, "widths": [6, 16, 36, 40, 50]},
        {"name": "03-合规检查", "headers": ["检查项", "结果"], "rows": comp_rows, "widths": [34, 60]},
        {"name": "04-素材清单", "headers": ["模块序号", "素材需求", "尺寸参考"], "rows": asset_rows, "widths": [10, 48, 16]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["模块类型", "以 A+ Content Manager 当前版本为准"],
            ["自动化程度", "上传分析：只输出方案与文案草稿，不上传后台"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# A+ 品牌内容策划", "",
          f"**一句话结论**：{p0['brand_name']} · {p0['product_name']} 规划 {len(p0['modules'])} 个 A+ 模块，"
          f"重点：{'、'.join(summary['priority_modules'])}；素材 {len(p0['assets'])} 项。"
          + (f" 合规提示：{len(p0['banned_hits'])} 个敏感词待处理。" if p0["banned_hits"] else ""), "",
          "## 模块规划", ""]
    md += C.md_table(["序号", "模块", "模块类型", "优先级", "目标", "文案要点"],
                     [[m["no"], m["module"], m["amazon_type"], m["priority"], m["goal"], m["copy_points"]] for m in p0["modules"]],
                     ["r", "l", "l", "l", "l", "l"])
    md += ["", "## 英文文案草稿", ""]
    md += C.md_table(["模块", "Headline", "Subhead"],
                     [[m["module"], m["headline"], m["subhead"]] for m in p0["modules"]],
                     ["l", "l", "l"])
    md += ["", "## 合规检查", ""]
    md += C.md_table(["检查项", "结果"], [[c["item"], c["status"]] for c in p0["compliance"]], ["l", "l"])
    if p0["banned_hits"]:
        md += ["", "**命中敏感词：** " + "；".join(f"{h['phrase']}（{h['field']}）" for h in p0["banned_hits"])]
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 文案为草稿：请人工润色并核对事实与认证后再在 A+ 后台提交审核。"]

    C.write_outputs(args.outdir, "aplus_plan", sheets, payload, md, title="A+ 品牌内容策划")
    print(f"A+ plan: {p0['brand_name']} / {p0['product_name']}; modules={len(p0['modules'])} assets={len(p0['assets'])} banned_hits={len(p0['banned_hits'])}")
    print("Wrote:", os.path.join(args.outdir, "aplus_plan.xlsx"), "| aplus_plan.md | aplus_plan.json")


if __name__ == "__main__":
    main()
