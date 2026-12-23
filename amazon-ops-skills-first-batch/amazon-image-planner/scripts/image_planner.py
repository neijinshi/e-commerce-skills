#!/usr/bin/env python3
"""Main/secondary image planner (主图副图策划).

Usage:
    python3 image_planner.py --input product_facts.csv --outdir out
    python3 image_planner.py --input product_facts.csv --inspect
    python3 image_planner.py --input product_facts.csv --shots 7 --outdir out

Outputs: image_plan.xlsx, image_plan.json, image_plan.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名", "产品"],
    "category": ["category", "类目", "品类", "产品类型"],
    "material": ["material", "材质", "面料", "材料"],
    "size": ["size", "尺寸", "规格", "大小"],
    "color": ["color", "颜色", "色系"],
    "target_audience": ["target_audience", "目标人群", "人群", "适用人群", "受众"],
    "pain_points": ["pain_points", "痛点", "用户痛点"],
    "usage_scenarios": ["usage_scenarios", "使用场景", "场景", "适用场景"],
    "main_usp": ["main_usp", "核心卖点", "卖点", "selling_points"],
    "brand_tone": ["brand_tone", "品牌调性", "风格", "视觉风格"],
    "keywords": ["keywords", "关键词", "核心关键词", "核心词"],
    "accessories": ["accessories", "附件", "配件", "包装清单"],
    "care_instructions": ["care_instructions", "洗护", "清洗", "保养", "安装", "使用说明"],
    "certifications": ["certifications", "认证", "证书"],
}

MAIN_CHECKLIST = [
    ("背景", "纯白背景 RGB(255,255,255)", "待执行"),
    ("占比", "产品占画面 ≥85%，居中完整不裁切", "待执行"),
    ("禁止元素", "无文字、水印、logo、边框、拼图、道具", "待执行"),
    ("商品一致性", "只展示实际售卖商品；非标配附件不出现", "待执行"),
    ("分辨率", "长边 ≥2000px（支持放大镜），≤10000px", "待执行"),
    ("格式", "JPG/PNG，sRGB，清晰对焦、打光均匀", "待执行"),
]

SIZE_WORDS = ["size", "尺寸", "inch", "cm", "72x72", "72\"", "84", "long", "extra long", "ft"]
MATERIAL_WORDS = ["material", "材质", "waffle", "linen", "cotton", "polyester", "fabric", "棉", "麻", "涤纶"]
FEATURE_WORDS = ["hookless", "mold", "waterproof", "washable", "resistant", "防霉", "防水", "可机洗", "无钩"]
SCENE_WORDS = ["bathroom", "hotel", "kids", "farmhouse", "boho", "shower", "浴室", "酒店", "儿童", "家用"]


def split_list(v):
    if v is None:
        return []
    s = str(v).strip()
    if not s:
        return []
    for sep in ("；", ";", "|", "、", "\n"):
        s = s.replace(sep, ";")
    return [x.strip() for x in s.split(";") if x.strip()]


def classify_keyword(kw):
    k = kw.lower()
    if any(w in k for w in SIZE_WORDS):
        return "尺寸图"
    if any(w in k for w in MATERIAL_WORDS):
        return "材质图"
    if any(w in k for w in FEATURE_WORDS):
        return "功能图"
    if any(w in k for w in SCENE_WORDS):
        return "场景/人群图"
    return "主图/场景图"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--shots", type=int, default=7)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["product_name"] and not col["sku"]:
        raise SystemExit("Need product_name or sku column. Run --inspect.")

    warnings = []
    for f in ("material", "size"):
        if not col[f]:
            warnings.append(f"缺少 {f} 字段：对应的材质/尺寸图内容需人工补充。")
    if not col["keywords"]:
        warnings.append("缺少 keywords 字段：关键词映射为空，建议补充核心关键词。")

    plans = []
    for r in raw_rows:
        name = str(C.col(r, col["product_name"], "")).strip()
        sku = str(C.col(r, col["sku"], "")).strip()
        if not name and not sku:
            continue
        fields = {k: str(C.col(r, col[k], "")).strip() for k in ALIASES}
        materials = split_list(fields["material"])
        sizes = split_list(fields["size"])
        pains = split_list(fields["pain_points"])
        scenarios = split_list(fields["usage_scenarios"])
        usps = split_list(fields["main_usp"])
        kws = split_list(fields["keywords"])
        shots_cap = max(3, min(7, args.shots))
        slots = []

        # main image
        slots.append({
            "no": "主图", "type": "主图", "priority": "P0",
            "goal": "高点击：白底清晰全貌，符合亚马逊主图规范",
            "content": f"{fields['product_name'] or sku} 全貌，白底，展示 {fields['color'] or ''} {fields['size'] or ''}".strip(),
            "copy": "(主图禁止任何文字)",
            "keywords": [k for k in kws if classify_keyword(k) == "主图/场景图"][:3],
            "note": "纯白底、占比≥85%、无文字水印边框",
        })

        # secondary candidates
        cands = []
        if scenarios:
            cands.append({"type": "场景图", "goal": "代入感：展示真实使用场景", "content": f"场景：{scenarios[0]}",
                          "copy": f"Perfect for {scenarios[0]}", "keywords": [k for k in kws if classify_keyword(k) == "场景/人群图"][:3],
                          "note": "场景与实物一致，不夸大尺寸；可加 1 行短语"})
        if sizes:
            cands.append({"type": "尺寸规格图", "goal": "消除尺寸顾虑：尺寸标注+适配说明", "content": f"标注：{fields['size']}",
                          "copy": f"Size: {fields['size']}", "keywords": [k for k in kws if classify_keyword(k) == "尺寸图"][:3],
                          "note": "必须标单位（inch/cm）"})
        if materials:
            cands.append({"type": "材质细节图", "goal": "建立品质信任：微距展示材质与做工", "content": f"材质：{fields['material']}",
                          "copy": f"{fields['material']} material — soft, durable detail",
                          "keywords": [k for k in kws if classify_keyword(k) == "材质图"][:3],
                          "note": "微距实拍/渲染，避免过度修图"})
        if usps:
            cands.append({"type": "功能/对比图", "goal": "核心卖点可视化，对比普通款", "content": "卖点：" + "；".join(usps[:2]),
                          "copy": " vs ".join(usps[:2]) + " — see the difference",
                          "keywords": [k for k in kws if classify_keyword(k) == "功能图"][:3],
                          "note": "对比不做贬低、不用竞品商标"})
        if fields["care_instructions"] or fields["usage_scenarios"]:
            cands.append({"type": "使用步骤/洗护图", "goal": "降低使用门槛：步骤/安装/洗护说明",
                          "content": fields["care_instructions"] or f"使用步骤：{scenarios[0] if scenarios else ''}",
                          "copy": "Easy to use & care: step 1-2-3", "keywords": [], "note": "步骤 ≤3 步，图标+短句"})
        if fields["target_audience"] or pains:
            cands.append({"type": "人群/痛点图", "goal": "对号入座：谁用、解决什么痛点",
                          "content": f"人群：{fields['target_audience']}；痛点：{'、'.join(pains[:2])}",
                          "copy": f"Made for {fields['target_audience']}" + (f" — solves {pains[0]}" if pains else ""),
                          "keywords": [], "note": "痛点用场景化表达，不贬低用户"})
        if fields["accessories"] or fields["certifications"]:
            cands.append({"type": "附件/认证信任图", "goal": "信任背书：包装清单/认证",
                          "content": f"附件：{fields['accessories']}；认证：{fields['certifications']}",
                          "copy": "What's in the box" + (f" · {fields['certifications']}" if fields["certifications"] else ""),
                          "keywords": [], "note": "认证需有真实证书，不得虚标"})
        if not cands:
            cands.append({"type": "卖点图", "goal": "补充核心卖点", "content": fields["main_usp"] or fields["product_name"],
                          "copy": "(补充英文文案)", "keywords": kws[:3], "note": "由运营补充产品事实后完善"})

        for i, c in enumerate(cands[:shots_cap], 2):
            slots.append({"no": f"副图{i - 1:02d}", "type": c["type"], "priority": "P1" if i <= 4 else "P2",
                          "goal": c["goal"], "content": c["content"], "copy": c["copy"],
                          "keywords": c["keywords"], "note": c["note"]})

        kw_map = []
        for kw in kws:
            slot_type = classify_keyword(kw)
            kw_map.append({"keyword": kw, "image_type": slot_type,
                           "use": f"{slot_type}文案/ALT/搜索词"})
        plans.append({
            "sku": sku, "product_name": name, "category": fields["category"],
            "brand_tone": fields["brand_tone"], "fields": fields,
            "slots": slots, "keyword_map": kw_map,
            "main_checklist": [{"item": a, "requirement": b, "status": c} for a, b, c in MAIN_CHECKLIST],
        })

    if not plans:
        raise SystemExit("No valid product rows.")

    all_slots = sum(len(p["slots"]) for p in plans)
    summary = {
        "product_count": len(plans),
        "top_sku": plans[0]["sku"] or None,
        "top_product": plans[0]["product_name"],
        "image_slot_count": len(plans[0]["slots"]),
        "slot_count_total": all_slots,
        "keyword_count": len(plans[0]["keyword_map"]),
        "main_checklist_count": len(MAIN_CHECKLIST),
        "core_strategy": (f"主图白底高占比抢点击；副图主线："
                          + " → ".join(s["type"] for s in plans[0]["slots"][1:4])),
        "warnings": warnings,
    }
    payload = {"summary": summary, "plans": plans}

    # sheets for first product (details); all products listed in 01
    p0 = plans[0]
    plan_rows = [[p["sku"] or p["product_name"], s["no"], s["type"], s["priority"], s["goal"], s["content"],
                  s["copy"], "、".join(s["keywords"]) or "—", s["note"]] for p in plans for s in p["slots"]]
    checklist_rows = [[c["item"], c["requirement"], c["status"]] for c in p0["main_checklist"]]
    kw_rows = [[k["keyword"], k["image_type"], k["use"]] for k in p0["keyword_map"]]
    brief_rows = [[s["no"], s["type"], s["priority"], s["content"], s["copy"], s["note"]] for s in p0["slots"]]

    sheets = [
        {"name": "01-图片规划总表", "headers": ["SKU/产品", "图片编号", "图片类型", "优先级", "目标", "画面内容", "英文文案要点", "对应关键词", "合规/执行注意"],
         "rows": plan_rows, "widths": [16, 8, 14, 7, 26, 34, 34, 22, 30]},
        {"name": "02-主图合规检查", "headers": ["检查项", "要求", "状态"], "rows": checklist_rows, "widths": [14, 50, 10]},
        {"name": "03-关键词与卖点映射", "headers": ["关键词", "建议放在哪张图", "用法"], "rows": kw_rows,
         "widths": [28, 16, 34]},
        {"name": "04-拍摄设计需求单", "headers": ["图片编号", "类型", "优先级", "需求描述", "文案需求", "注意"],
         "rows": brief_rows, "widths": [8, 14, 7, 40, 34, 30]},
        {"name": "05-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["副图数量上限", str(args.shots)],
            ["自动化程度", "上传分析：只输出策划与需求单，不生成/不上传图片"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 主图副图策划", "",
          f"**一句话结论**：{p0['product_name'] or p0['sku']} 共规划 {len(p0['slots'])} 张图；{summary['core_strategy']}。", "",
          "## 图片分镜", ""]
    md += C.md_table(["编号", "类型", "目标", "画面内容", "文案要点"],
                     [[s["no"], s["type"], s["goal"], s["content"], s["copy"]] for s in p0["slots"]],
                     ["l", "l", "l", "l", "l"])
    md += ["", "## 主图合规检查", ""]
    md += C.md_table(["检查项", "要求"], [[c["item"], c["requirement"]] for c in p0["main_checklist"]], ["l", "l"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 图片需求确认后：Listing 文案接 `amazon-listing-writer`，A+ 用图接 `amazon-aplus-planner`。"]

    C.write_outputs(args.outdir, "image_plan", sheets, payload, md, title="主图副图策划")
    print(f"Image plan: {len(plans)} product(s), {len(p0['slots'])} slots for {p0['product_name'] or p0['sku']}; keywords={len(p0['keyword_map'])}")
    print("Wrote:", os.path.join(args.outdir, "image_plan.xlsx"), "| image_plan.md | image_plan.json")


if __name__ == "__main__":
    main()
