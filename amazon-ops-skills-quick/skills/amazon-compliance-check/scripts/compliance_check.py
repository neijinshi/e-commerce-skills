#!/usr/bin/env python3
"""Listing compliance risk check (合规风险检查).

Usage:
    python3 compliance_check.py --input listings.csv --outdir out
    python3 compliance_check.py --input listings.csv --inspect

Outputs: compliance_check.xlsx, compliance_check.json, compliance_check.md
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN"],
    "sku": ["sku", "SKU", "msku"],
    "brand": ["brand", "品牌"],
    "title": ["title", "标题", "product_title"],
    "bullets": ["bullets", "bullet_points", "五点", "卖点", "bullet_1", "五点描述"],
    "description": ["description", "描述", "产品描述", "product_description"],
    "search_terms": ["search_terms", "search terms", "后台搜索词", "搜索词", "generic_keywords", "st"],
    "main_image_text": ["main_image_text", "主图文字", "main_image_notes", "主图描述"],
    "image_notes": ["image_notes", "图片描述", "副图描述", "image_text"],
    "aplus_content": ["aplus_content", "a+文案", "aplus", "a+"],
}

RULES = [
    ("R1", "绝对化/排名用语", "高",
     [r"\bbest seller\b", r"\bbestseller\b", r"\bbest[- ]in[- ]class\b", r"\bbest in class\b", r"#\s*1\b",
      r"\bno\.?\s*1\b", r"\btop[- ]rated\b", r"\btop seller\b", r"\bworld'?s best\b", r"\bcheapest\b",
      r"\bguarantee[d]?\b", r"\b100\s*%", r"最", r"第一", r"全网最低", r"绝对"],
     "删除或改为可验证的客观描述（如 trusted / quality / designed for）"),
    ("R2", "医疗/功效宣称", "高",
     [r"\bcures?\b", r"\btreats?\b", r"\bheals?\b", r"\bprevent disease\b", r"\bfda approved\b",
      r"\bmedical[- ]grade\b", r"\bantibacterial\b", r"\bantimicrobial\b", r"\bantifungal\b",
      r"\bdisinfects?\b", r"\bkills 99", r"\bpain relief\b", r"治疗", r"杀菌", r"抗菌", r"医用"],
     "删除医疗/功效宣称；无 EPA/FDA 注册不要写抗菌/杀菌/治疗"),
    ("R3", "侵权/品牌词", "高",
     [r"\bvelcro\b", r"\bteflon\b", r"\blycra\b", r"\bkeurig\b", r"\biphone\b", r"\bipad\b",
      r"\bairpods\b", r"\bdisney\b", r"\blego\b", r"\bnike\b", r"\badidas\b", r"\byeti\b", r"\bstanley\b",
      r"\btupperware\b", r"\bas seen on tv\b"],
     "删除他人商标；兼容性描述用 'for iPhone' 等中性写法，并请人工复核"),
    ("R4", "联系方式/站外引流", "高",
     [r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", r"https?://", r"www\.", r"\b[a-z0-9-]+\.(com|net|cn)\b",
      r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b", r"\bqr code\b", r"\bwhatsapp\b", r"\bcontact us\b",
      r"\bvisit our website\b", r"\bfollow us\b", r"二维码", r"微信号"],
     "删除联系方式与站外引流信息"),
    ("R5", "促销/价格/物流承诺", "中",
     [r"\bfree shipping\b", r"\b\d+\s*%\s*off\b", r"\bdiscount\b", r"\bon sale\b", r"\bcoupon\b",
      r"\bbuy 1 get 1\b", r"\blimited time\b", r"\bbest price\b", r"包邮", r"折扣", r"促销", r"秒杀"],
     "删除促销/价格/物流承诺；相关设置在后台配置"),
    ("R6", "农药/EPA 管控宣称", "高",
     [r"\bpesticide\b", r"\binsecticide\b", r"\brepell?ent\b", r"\bflea\b", r"\bbed bug\b",
      r"\bmold killer\b", r"杀虫", r"驱蚊"],
     "删除农药/驱虫类宣称（可能触发 EPA 管控审核）"),
    ("R7", "环保/有机宣称", "中",
     [r"\beco[- ]friendly\b", r"\bbiodegradable\b", r"\b100%\s*organic\b", r"\bnon[- ]toxic\b", r"环保", r"有机"],
     "需有真实认证文件再写；否则删除"),
]

STOP_BRAND_CHECK = {"ourbrand", "generic", "unbranded"}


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
        print("HEADERS:", headers)
        return
    if not col["title"] and not col["bullets"] and not col["description"]:
        raise SystemExit("Need at least title / bullets / description column. Run --inspect.")

    # pick bullet columns: bullet_1..5 or bullets
    bullet_cols = sorted([h for h in headers if re.search(r"(bullet|五点)\s*[_\-]?\s*[1-5]", str(h), re.I)])
    if not bullet_cols and col["bullets"]:
        bullet_cols = [col["bullets"]]

    listings = []
    for r in raw_rows:
        asin = str(C.col(r, col["asin"], "")).strip() or str(C.col(r, col["sku"], "")).strip() or "UNKNOWN"
        brand = str(C.col(r, col["brand"], "")).strip()
        fields = {}
        if col["title"]:
            fields["标题"] = str(C.col(r, col["title"], "")).strip()
        if len(bullet_cols) > 1:
            for i, bc in enumerate(bullet_cols, 1):
                v = str(C.col(r, bc, "")).strip()
                if v:
                    fields[f"五点{i}"] = v
        elif bullet_cols:
            fields["五点"] = str(C.col(r, bullet_cols[0], "")).strip()
        if col["description"]:
            fields["描述"] = str(C.col(r, col["description"], "")).strip()
        if col["search_terms"]:
            fields["SearchTerms"] = str(C.col(r, col["search_terms"], "")).strip()
        if col["main_image_text"]:
            fields["主图文字"] = str(C.col(r, col["main_image_text"], "")).strip()
        if col["image_notes"]:
            fields["图片描述"] = str(C.col(r, col["image_notes"], "")).strip()
        if col["aplus_content"]:
            fields["A+文案"] = str(C.col(r, col["aplus_content"], "")).strip()
        issues = []

        def add(rule_id, rule_name, severity, field, matched, snippet, suggestion):
            issues.append({"rule_id": rule_id, "rule_name": rule_name, "severity": severity, "field": field,
                           "matched": matched, "snippet": snippet, "suggestion": suggestion})

        for field, text in fields.items():
            if not text:
                continue
            low = text.lower()
            for rid, rname, sev, patterns, suggestion in RULES:
                for pat in patterns:
                    for m in re.finditer(pat, low, flags=re.I):
                        s = max(0, m.start() - 20)
                        e = min(len(text), m.end() + 20)
                        snippet = text[s:e].strip()
                        eff_sev = sev
                        if rid == "R5" and field == "标题":
                            eff_sev = "高"
                        if rid == "R7" and any(c in low for c in ("certified", "certification", "oeko", "organic certified")):
                            eff_sev = "低"
                        if rid == "R6" and re.search(r"(water|stain|wrinkle|oil|dirt)\s*$", low[max(0, m.start() - 12):m.start()]):
                            continue  # "water repellent" / "stain repellent" is not a pesticide claim
                        add(rid, rname, eff_sev, field, text[m.start():m.end()], snippet, suggestion)
                        break  # one hit per pattern per field

        # title format
        title = fields.get("标题", "")
        if title:
            if len(title) > 200:
                add("R8", "标题格式", "高", "标题", f"长度 {len(title)} 字符", title[:80], "精简标题到 200 字符以内（主标题≤75 + 副标题≤125）")
            elif len(title) > 180:
                add("R8", "标题格式", "中", "标题", f"长度 {len(title)} 字符", title[:80], "接近 200 字符上限，建议精简")
            words = re.findall(r"[A-Za-z]{2,}", title)
            if words:
                caps = sum(1 for w in words if w.isupper() and len(w) > 1)
                if caps / len(words) > 0.6 and len(words) >= 4:
                    add("R8", "标题格式", "中", "标题", "全大写单词占比高", title[:80], "避免全大写，正常大小写书写")
            if re.search(r"[\U0001F300-\U0001FAFF☀-➿]", title):
                add("R8", "标题格式", "中", "标题", "含 emoji/特殊符号", title[:80], "删除 emoji 与特殊符号")
            if re.search(r"[!?$*~^]", title):
                add("R8", "标题格式", "中", "标题", "含特殊符号 ! ? $ * ~ ^", title[:80], "删除促销类特殊符号")
            freq = {}
            for w in re.findall(r"[a-z]+", title.lower()):
                if len(w) > 2:
                    freq[w] = freq.get(w, 0) + 1
            dup = [w for w, n in freq.items() if n > 3]
            if dup:
                add("R8", "标题格式", "中", "标题", f"重复词: {', '.join(dup[:3])}", title[:80], "删除重复堆砌的关键词")
            if len(title) < 30:
                add("R8", "标题格式", "低", "标题", f"长度仅 {len(title)} 字符", title, "标题过短：补充核心属性与关键词")

        # search terms
        st = fields.get("SearchTerms", "")
        if st:
            if "," in st or "，" in st:
                add("R9", "Search Terms 格式", "低", "SearchTerms", "含逗号", st[:80], "Search Terms 用空格分隔，不要逗号")
            b_len = len(st.encode("utf-8"))
            if b_len > 250:
                add("R9", "Search Terms 格式", "中", "SearchTerms", f"{b_len} 字节（>250）", st[:80], "精简到 250 字节以内")
            if brand and brand.lower() not in STOP_BRAND_CHECK and brand.lower() in st.lower():
                add("R9", "Search Terms 格式", "低", "SearchTerms", f"含品牌名 {brand}", st[:80], "Search Terms 不必重复品牌名")
            for other in ("velcro", "teflon", "phone", "disney", "lego", "keurig"):
                if re.search(r"\b" + other + r"\b", st.lower()):
                    add("R3", "侵权/品牌词", "高", "SearchTerms", other, st[:80], "Search Terms 中不要放他人品牌词")
            st_words = re.findall(r"[A-Za-z]+", st.lower())
            if len(st_words) != len(set(st_words)):
                add("R9", "Search Terms 格式", "低", "SearchTerms", "单词重复", st[:80], "删除重复单词")

        # image notes
        img = fields.get("主图文字", "") + " " + fields.get("图片描述", "")
        if img.strip():
            for pat, label in ((r"文字|text|watermark|水印", "主图/图片含文字或水印"), (r"边框|border|拼图|collage", "图片含边框或拼图"), (r"logo", "图片含 logo")):
                if re.search(pat, img, re.I):
                    add("R10", "主图违规描述", "中", "主图/图片", label, img.strip()[:80], "主图改为纯白底、无文字/水印/边框/拼图")

        # missing fields
        bullet_count = sum(1 for k in fields if k.startswith("五点"))
        if bullet_count < 5 and (field_bullets := fields.get("五点")):
            bullet_count = len([x for x in re.split(r"[;\n；]", field_bullets) if x.strip()])
        if bullet_count < 5:
            add("R11", "字段缺失", "低", "五点", f"仅 {bullet_count} 条", "", "补齐 5 条五点描述")
        if not fields.get("描述"):
            add("R11", "字段缺失", "低", "描述", "描述为空", "", "补充产品描述或 A+")

        # dedupe same rule+field+matched
        seen = set()
        uniq = []
        for it in issues:
            key = (it["rule_id"], it["field"], it["matched"].lower())
            if key in seen:
                continue
            seen.add(key)
            uniq.append(it)
        issues = uniq
        sev_rank = {"高": 0, "中": 1, "低": 2}
        issues.sort(key=lambda x: (sev_rank[x["severity"]], x["rule_id"]))
        high = sum(1 for x in issues if x["severity"] == "高")
        mid = sum(1 for x in issues if x["severity"] == "中")
        low = sum(1 for x in issues if x["severity"] == "低")
        if high > 0:
            risk_level = "高风险"
        elif mid >= 2:
            risk_level = "中风险"
        elif mid == 1 or low > 0:
            risk_level = "低风险"
        else:
            risk_level = "通过"
        risk_score = high * 10 + mid * 4 + low * 1
        listings.append({"asin": asin, "brand": brand, "title": title, "risk_level": risk_level,
                         "risk_score": risk_score, "high_count": high, "mid_count": mid, "low_count": low,
                         "issue_count": len(issues), "fields_checked": list(fields.keys()), "issues": issues})
    if not listings:
        raise SystemExit("No listing rows.")

    listings.sort(key=lambda x: (-x["risk_score"], x["asin"]))
    from collections import Counter
    level_counts = dict(Counter(l["risk_level"] for l in listings))
    rule_acc = Counter()
    for l in listings:
        for it in l["issues"]:
            rule_acc[it["rule_name"]] += 1
    all_issues = sum(l["issue_count"] for l in listings)
    summary = {
        "listing_count": len(listings),
        "high_risk_count": level_counts.get("高风险", 0),
        "medium_risk_count": level_counts.get("中风险", 0),
        "low_risk_count": level_counts.get("低风险", 0),
        "clean_count": level_counts.get("通过", 0),
        "issue_count": all_issues,
        "critical_issue_count": sum(l["high_count"] for l in listings),
        "issues_by_rule": dict(rule_acc),
        "top_risk_listing": listings[0]["asin"] if listings and listings[0]["risk_score"] > 0 else None,
        "top_issue": (f"{listings[0]['asin']} {listings[0]['issues'][0]['field']}：{listings[0]['issues'][0]['rule_name']}（{listings[0]['issues'][0]['matched']}）"
                      if listings and listings[0]["issues"] else None),
    }
    payload = {"summary": summary, "listings": listings}

    issue_rows = []
    for l in listings:
        for it in l["issues"]:
            issue_rows.append([l["asin"], l["risk_level"], it["field"], it["rule_id"], it["rule_name"], it["severity"],
                               it["matched"], it["snippet"], it["suggestion"]])
    level_rows = [[l["asin"], l["brand"], l["risk_level"], l["risk_score"], l["high_count"], l["mid_count"], l["low_count"],
                   l["issue_count"], (l["issues"][0]["rule_name"] + "：" + l["issues"][0]["matched"]) if l["issues"] else "—"]
                  for l in listings]
    repl_rows = [["best / best seller / #1", "删除，或 trusted / quality", "绝对化用语"],
                 ["100%", "high quality / premium", "绝对化"],
                 ["cure / treat", "care for / help with", "医疗宣称"],
                 ["FDA approved / antibacterial", "删除（除非有真实批文/EPA 注册）", "功效宣称"],
                 ["free shipping / discount / % off", "删除（后台设置）", "促销信息"],
                 ["velcro / teflon / iPhone 等", "删除或改中性兼容性写法 'for iPhone'", "侵权风险"],
                 ["eco-friendly / non-toxic", "有认证再写，否则删除", "环保宣称"],
                 ["邮箱 / 网址 / 电话 / QR", "删除", "站外引流"]]
    rule_rows = [[rid, rname, sev] for rid, rname, sev, _, _ in RULES] + [
        ["R8", "标题格式（长度/全大写/emoji/符号/堆砌）", "中/高"],
        ["R9", "Search Terms 格式（逗号/字节/品牌词/重复）", "低/中"],
        ["R10", "主图违规描述（文字/水印/边框/拼图）", "中"],
        ["R11", "字段缺失（五点/描述）", "低"],
    ]

    sheets = [
        {"name": "01-合规总览", "headers": ["指标", "数值"], "rows": [
            ["Listing 数", summary["listing_count"]], ["高风险", summary["high_risk_count"]],
            ["中风险", summary["medium_risk_count"]], ["低风险", summary["low_risk_count"]],
            ["通过", summary["clean_count"]], ["问题总数", summary["issue_count"]],
            ["高严重度问题数", summary["critical_issue_count"]],
            ["最高风险 Listing", summary["top_risk_listing"] or "—"],
            ["最严重问题", summary["top_issue"] or "—"],
        ] + [[f"规则：{k}", v] for k, v in rule_acc.most_common()], "widths": [26, 60]},
        {"name": "02-问题清单", "headers": ["ASIN/SKU", "Listing风险", "字段", "规则编号", "规则", "严重度", "命中词", "原文片段", "修改建议"],
         "rows": issue_rows, "widths": [12, 9, 10, 7, 16, 7, 18, 44, 40]},
        {"name": "03-逐Listing风险分级", "headers": ["ASIN/SKU", "品牌", "风险等级", "风险分", "高", "中", "低", "问题数", "首要问题"],
         "rows": level_rows, "formats": {4: C.FMT_INT, 5: C.FMT_INT, 6: C.FMT_INT, 7: C.FMT_INT, 8: C.FMT_INT},
         "widths": [12, 12, 10, 8, 6, 6, 6, 8, 50]},
        {"name": "04-替换建议词库", "headers": ["命中词", "建议替换", "类型"], "rows": repl_rows, "widths": [32, 40, 14]},
        {"name": "05-检查规则与说明", "headers": ["规则编号", "规则", "严重度"], "rows": rule_rows, "widths": [8, 50, 12]},
    ]

    md = ["# Listing 合规风险检查", "",
          f"**一句话结论**：检查 {summary['listing_count']} 个 Listing：高风险 {summary['high_risk_count']}、中风险 {summary['medium_risk_count']}、"
          f"低风险 {summary['low_risk_count']}、通过 {summary['clean_count']}；共 {summary['issue_count']} 个问题（高严重度 {summary['critical_issue_count']}）。"
          + (f" 最严重：{summary['top_issue']}。" if summary["top_issue"] else ""), "",
          "## 问题清单（Top 20）", ""]
    md += C.md_table(["ASIN", "字段", "规则", "严重度", "命中", "原文片段", "建议"],
                     [[r[0], r[2], r[4], r[5], r[6], r[7][:40], r[8]] for r in issue_rows[:20]],
                     ["l", "l", "l", "l", "l", "l", "l"])
    md += ["", "## 逐 Listing 风险", ""]
    md += C.md_table(["ASIN", "风险等级", "风险分", "问题数", "首要问题"],
                     [[l["asin"], l["risk_level"], l["risk_score"], l["issue_count"],
                       (l["issues"][0]["rule_name"] + "：" + l["issues"][0]["matched"]) if l["issues"] else "—"] for l in listings],
                     ["l", "l", "r", "r", "l"])
    md += ["", "> 规则初筛不等于法律意见：商标/专利/类目特殊法规请人工或专业检索确认后再上架。"]

    C.write_outputs(args.outdir, "compliance_check", sheets, payload, md, title="Listing 合规风险检查")
    print(f"Compliance: listings={len(listings)} high={summary['high_risk_count']} medium={summary['medium_risk_count']} low={summary['low_risk_count']} clean={summary['clean_count']} issues={summary['issue_count']}")
    print("Wrote:", os.path.join(args.outdir, "compliance_check.xlsx"), "| compliance_check.md | compliance_check.json")


if __name__ == "__main__":
    main()
