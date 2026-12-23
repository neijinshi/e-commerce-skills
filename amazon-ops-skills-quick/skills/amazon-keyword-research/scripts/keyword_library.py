#!/usr/bin/env python3
"""Build a standard Amazon keyword library from one or more exports.

Usage:
    python3 keyword_library.py --input kw.csv --outdir out
    python3 keyword_library.py --input a.csv b.xlsx --outdir out --own-brand "MyBrand" --brands "BrandA,BrandB"
    python3 keyword_library.py --input kw.csv --outdir out --rules category_rules.json --target-acos 0.20
    python3 keyword_library.py --input kw.csv --inspect

Outputs:
    keyword_library.xlsx, keyword_library.json, keyword_library_report.md
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "keyword": ["关键词", "搜索词", "keyword", "search term", "search_term", "query", "客户搜索词", "词"],
    "source": ["来源", "source", "渠道", "报告", "数据来源"],
    "search_volume": ["搜索量", "月搜索量", "search_volume", "volume", "搜索量(月)", "月搜索", "搜索指数"],
    "impressions": ["曝光量", "展示量", "impressions", "imp", "曝光"],
    "clicks": ["点击量", "clicks", "click", "点击"],
    "orders": ["订单量", "订单数", "orders", "order", "订单"],
    "spend": ["花费", "spend", "广告花费", "cost", "广告费"],
    "sales": ["销售额", "sales", "广告销售额", "7天总销售额", "销售"],
    "relevance": ["相关性", "relevance", "相关度", "相关"],
    "competition": ["竞争度", "competition", "竞争", "竞争程度"],
    "suggested_bid": ["建议竞价", "suggested_bid", "建议出价", "bid", "cpc", "CPC", "单次点击成本"],
    "brand": ["品牌", "brand", "品牌名"],
    "asin": ["asin", "ASIN", "产品ASIN", "投放ASIN"],
    "type_hint": ["类型", "分类", "category", "type", "词类型", "词性"],
    "language": ["语言", "language"],
}

DEFAULT_RULES = {
    "unrelated": r"\b(curtain rod|shower rod|rod|bath mat|bathroom mat|bath rug|towel|decor|decoration|wall art|faucet|shower head|toilet|sink|soap dispenser)\b",
    "competitor_brand": None,
    "pain_point": r"\b(leak|leaks|leaking|mold|mildew|smell|odor|odour|wrinkle|wrinkles|heavy|weight|fade|fades|shrink|tear|tears|stain|stains|rust|slip|slippery|scratch|itchy|noise|broken|damaged)\b",
    "function": r"\b(waterproof|water resistant|water-resistant|quick dry|quick-dry|washable|machine washable|hookless|no hook|anti.?mold|mildew resistant|wrinkle free|wrinkle-free|weighted|absorbent|anti.?slip|easy clean|stain resistant|uv|thermal|blackout|noise|cordless|rechargeable|portable|foldable|adjustable|removable|reusable|eco|organic)\b",
    "audience": r"\b(kids?|children|toddler|baby|women|woman|men|man|girls?|boys?|family|couple|elderly|seniors?|students?|adults?|pets?|dog|cat)\b",
    "scenario": r"\b(hotel|spa|resort|apartment|dorm|gym|pool|beach|camper|rv|guest room|kids room|master bathroom|kitchen|travel|camping|rental|airbnb)\b",
    "attribute": r"\b(white|black|grey|gray|green|pink|blue|beige|cream|ivory|taupe|red|brown|yellow|purple|orange|gold|silver|inch|inches|cm|extra long|long|short|thick|thin|cotton|linen|polyester|fabric|cloth|microfiber|bamboo|silk|velvet|waffle|woven|floral|boho|striped|geometric|solid|plaid|leaves|ocean|modern|vintage|luxury|farmhouse|cute|aesthetic|large|small|mini|wireless|usb|led|silicone|stainless|steel|wood|plastic|glass|ceramic)\b",
}

HINT_MAP = {
    "核心大词": "core_head", "大词": "core_head", "core_head": "core_head", "head": "core_head",
    "精准长尾": "long_tail", "长尾": "long_tail", "long_tail": "long_tail", "long tail": "long_tail",
    "属性词": "attribute", "attribute": "attribute",
    "功能词": "function", "function": "function",
    "场景词": "scenario", "scenario": "scenario",
    "人群词": "audience", "audience": "audience",
    "痛点词": "pain_point", "痛点": "pain_point", "pain_point": "pain_point",
    "竞品词": "competitor_brand", "竞品品牌": "competitor_brand", "competitor_brand": "competitor_brand", "brand": "competitor_brand",
    "无关词": "unrelated", "unrelated": "unrelated", "否定词": "unrelated",
    "机会词": "opportunity", "opportunity": "opportunity",
}

CATEGORY_CN = {
    "core_head": "核心大词", "long_tail": "精准长尾", "attribute": "属性词", "function": "功能词",
    "scenario": "场景词", "audience": "人群词", "pain_point": "痛点词", "competitor_brand": "竞品品牌词",
    "unrelated": "无关词",
}

ASIN_RE = re.compile(r"^b0[a-z0-9]{8}$")
STOPWORDS = set("""a an the and or for with without of to in on at by from is are be this that it its as your you our
best top new hot sale cheap good great premium quality""".split())


def first_nonempty(vals):
    for v in vals:
        if v not in (None, ""):
            return v
    return None


def percentile_map(values):
    """Return {value: percentile 0..1} for a list of numbers (ties share rank)."""
    vals = sorted(values)
    n = len(vals)
    if n == 0:
        return {}
    out = {}
    for v in set(vals):
        # rank of last occurrence
        lo = vals.index(v)
        hi = n - 1 - vals[::-1].index(v)
        out[v] = (lo + hi) / 2 / max(1, n - 1) if n > 1 else 0.5
    return out


def parse_competition(v):
    if v is None or v == "":
        return None
    s = str(v).strip().lower()
    if s in ("低", "low", "l"):
        return 0.2
    if s in ("中", "medium", "mid", "m"):
        return 0.5
    if s in ("高", "high", "h"):
        return 0.8
    return C.to_num(v, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--own-brand", default="")
    ap.add_argument("--brands", default="", help="comma-separated competitor brand names")
    ap.add_argument("--rules", default="", help="JSON file overriding category regexes")
    ap.add_argument("--target-acos", type=float, default=0.20)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    rules = dict(DEFAULT_RULES)
    if args.rules:
        with open(args.rules, encoding="utf-8") as fh:
            rules.update(json.load(fh))
    competitor_brands = [b.strip().lower() for b in args.brands.split(",") if b.strip()]
    if rules.get("competitor_brand"):
        competitor_brands += [b.strip().lower() for b in re.split(r"[|,]", rules["competitor_brand"]) if b.strip()]
    own_brand = args.own_brand.strip().lower()

    # merge rows from all inputs
    merged = {}
    all_headers = []
    for path in args.input:
        headers, rows = C.read_table(path)
        all_headers.append((path, headers))
        col = C.resolve_columns(headers, ALIASES)
        if args.inspect:
            print("FILE:", path)
            print("  HEADERS:", headers)
            for k, v in col.items():
                print(f"    {k:14s} -> {v}")
        if not col["keyword"]:
            raise SystemExit(f"No keyword column found in {path}. Run --inspect.")
        for r in rows:
            kw_raw = str(C.col(r, col["keyword"], "")).strip()
            if not kw_raw:
                continue
            key = re.sub(r"\s+", " ", kw_raw.lower()).strip()
            if key not in merged:
                merged[key] = {
                    "keyword": key, "raw": kw_raw, "sources": set(), "products": set(),
                    "search_volume": None, "impressions": 0.0, "clicks": 0.0, "orders": 0.0,
                    "spend": 0.0, "sales": 0.0, "relevance": None, "competition": None,
                    "suggested_bid": None, "brand": "", "asin": "", "type_hint": "", "language": "",
                }
            m = merged[key]
            if col["source"]:
                v = str(C.col(r, col["source"], "")).strip()
                if v:
                    m["sources"].add(v)
            else:
                m["sources"].add(os.path.basename(path))
            if col["asin"]:
                v = str(C.col(r, col["asin"], "")).strip()
                if v:
                    m["asin"] = v
            if col["brand"]:
                v = str(C.col(r, col["brand"], "")).strip()
                if v and not m["brand"]:
                    m["brand"] = v
            if col["type_hint"]:
                v = str(C.col(r, col["type_hint"], "")).strip()
                if v and not m["type_hint"]:
                    m["type_hint"] = v
            if col["language"]:
                v = str(C.col(r, col["language"], "")).strip()
                if v and not m["language"]:
                    m["language"] = v
            for f in ("impressions", "clicks", "orders", "spend", "sales"):
                if col[f]:
                    m[f] += C.to_num(C.col(r, col[f], 0))
            if col["search_volume"]:
                v = C.to_num(C.col(r, col["search_volume"], 0))
                if v > 0:
                    m["search_volume"] = max(m["search_volume"] or 0, v)
            if col["relevance"] and m["relevance"] is None:
                v = C.to_num(C.col(r, col["relevance"], None), None)
                if v is not None:
                    m["relevance"] = v
            if col["competition"] and m["competition"] is None:
                v = parse_competition(C.col(r, col["competition"], None))
                if v is not None:
                    m["competition"] = v
            if col["suggested_bid"] and m["suggested_bid"] is None:
                v = C.to_num(C.col(r, col["suggested_bid"], None), None)
                if v is not None:
                    m["suggested_bid"] = v

    if args.inspect:
        return

    terms = list(merged.values())
    if not terms:
        raise SystemExit("No keywords found.")

    # distributions for scoring
    vols = [t["search_volume"] for t in terms if t["search_volume"]]
    imp_vals = [t["impressions"] for t in terms if t["impressions"] > 0]
    cvrs = [t["orders"] / t["clicks"] for t in terms if t["clicks"] > 0]
    vol_pct = percentile_map(vols)
    imp_pct = percentile_map(imp_vals)
    cvr_pct = percentile_map(cvrs)
    vol_p75 = sorted(vols)[int(0.75 * (len(vols) - 1))] if vols else None
    vol_p50 = sorted(vols)[int(0.50 * (len(vols) - 1))] if vols else None
    comp_p25 = None
    comps = [t["competition"] for t in terms if t["competition"] is not None]
    if comps:
        comp_p25 = sorted(comps)[int(0.25 * (len(comps) - 1))]

    for t in terms:
        kw = t["keyword"]
        acos = C.safe_div(t["spend"], t["sales"]) if t["sales"] > 0 else None
        cvr = C.safe_div(t["orders"], t["clicks"]) if t["clicks"] > 0 else None
        t["acos"] = acos
        t["cvr"] = cvr
        t["ctr"] = C.safe_div(t["clicks"], t["impressions"]) if t["impressions"] > 0 else None
        t["cpc"] = C.safe_div(t["spend"], t["clicks"]) if t["clicks"] > 0 else None

        hint = HINT_MAP.get(str(t["type_hint"]).strip().lower()) or HINT_MAP.get(str(t["type_hint"]).strip())
        category = None
        if hint and hint != "opportunity":
            category = hint
        tokens = kw.split()
        brand_hit = any(b and b in kw for b in competitor_brands)
        if not category:
            if re.search(rules["unrelated"], kw):
                category = "unrelated"
            elif brand_hit or (t["brand"] and own_brand and t["brand"].strip().lower() != own_brand):
                category = "competitor_brand"
            elif ASIN_RE.match(kw):
                category = "competitor_brand"
            elif re.search(rules["pain_point"], kw):
                category = "pain_point"
            elif re.search(rules["function"], kw):
                category = "function"
            elif re.search(rules["audience"], kw):
                category = "audience"
            elif re.search(rules["scenario"], kw):
                category = "scenario"
            elif re.search(rules["attribute"], kw):
                category = "attribute"
            elif len(tokens) <= 2:
                category = "core_head"
            else:
                category = "long_tail"
        t["category"] = category
        t["category_cn"] = CATEGORY_CN.get(category, category)

        # opportunity
        opp = False
        if category not in ("unrelated", "competitor_brand"):
            if t["orders"] >= 2 and acos is not None and acos <= args.target_acos * 0.75:
                opp = True
            if t["orders"] >= 1 and t["clicks"] >= 8 and acos is not None and acos <= args.target_acos * 0.75:
                opp = True
            if t["search_volume"] and vol_p75 and t["search_volume"] >= vol_p75 and t["competition"] is not None and t["competition"] <= (comp_p25 if comp_p25 is not None else 0.25):
                opp = True
            if (t["relevance"] or 0) >= 4 and t["search_volume"] and vol_p50 and t["search_volume"] >= vol_p50:
                opp = True
            if hint == "opportunity":
                opp = True
        t["is_opportunity"] = opp

        # score
        parts = []
        if t["search_volume"] and vol_pct:
            parts.append(("volume", vol_pct.get(t["search_volume"], 0.5), 0.25))
        elif t["impressions"] > 0 and imp_pct:
            parts.append(("volume", imp_pct.get(t["impressions"], 0.5), 0.25))
        if t["relevance"] is not None:
            parts.append(("relevance", min(1.0, max(0.0, t["relevance"] / 5.0)), 0.15))
        if cvr is not None and cvr_pct:
            parts.append(("conversion", cvr_pct.get(cvr, 0.5), 0.25))
        if acos is not None:
            eff = max(0.0, min(1.0, 1 - acos / max(1e-9, args.target_acos * 2)))
            parts.append(("efficiency", eff, 0.20))
        if t["competition"] is not None:
            parts.append(("competition", max(0.0, min(1.0, 1 - t["competition"])), 0.15))
        wsum = sum(w for _, _, w in parts)
        score = sum(v * w for _, v, w in parts) / wsum * 100 if wsum else 50.0
        t["score"] = round(score, 1)

        if category in ("unrelated", "competitor_brand"):
            t["priority"] = "否词/竞品"
        elif opp:
            t["priority"] = "P0 主推"
        elif category == "core_head":
            t["priority"] = "P1 核心"
        elif t["score"] >= 65:
            t["priority"] = "P1 重点"
        else:
            t["priority"] = "P2 长尾/观察"

    # token stats
    token_stats = defaultdict(lambda: {"count": 0, "volume": 0.0, "spend": 0.0, "sales": 0.0, "orders": 0.0})
    for t in terms:
        toks = [w for w in re.findall(r"[a-z0-9]+", t["keyword"]) if w not in STOPWORDS and len(w) > 1]
        for w in set(toks):
            s = token_stats[w]
            s["count"] += 1
            s["volume"] += t["search_volume"] or 0
            s["spend"] += t["spend"]
            s["sales"] += t["sales"]
            s["orders"] += t["orders"]
    tokens_sorted = sorted(token_stats.items(), key=lambda x: (-x[1]["count"], -x[1]["volume"]))[:50]

    # category summary
    cat_summary = defaultdict(lambda: {"count": 0, "opp": 0, "volume": 0.0, "spend": 0.0, "sales": 0.0, "orders": 0.0, "score": 0.0})
    for t in terms:
        s = cat_summary[t["category_cn"]]
        s["count"] += 1
        s["opp"] += 1 if t["is_opportunity"] else 0
        s["volume"] += t["search_volume"] or 0
        s["spend"] += t["spend"]
        s["sales"] += t["sales"]
        s["orders"] += t["orders"]
        s["score"] += t["score"]

    summary = {
        "keyword_count": len(terms),
        "opportunity_count": sum(1 for t in terms if t["is_opportunity"]),
        "unrelated_count": sum(1 for t in terms if t["category"] == "unrelated"),
        "competitor_brand_count": sum(1 for t in terms if t["category"] == "competitor_brand"),
        "categories": {k: v["count"] for k, v in cat_summary.items()},
        "target_acos": args.target_acos,
    }

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)

    # JSON
    for t in terms:
        t["sources"] = sorted(t["sources"])
    C.write_json(os.path.join(outdir, "keyword_library.json"), {
        "summary": summary, "keywords": terms,
        "token_stats": [{"token": k, **v} for k, v in tokens_sorted],
        "rules": rules,
    })

    # Excel
    lib_headers = ["关键词", "分类", "机会词", "优先级", "综合分", "搜索量", "曝光", "点击", "订单", "花费",
                   "销售额", "CTR", "CPC", "CVR", "ACOS", "相关性", "竞争度", "建议竞价", "来源", "品牌", "ASIN"]
    lib_rows = []
    for t in sorted(terms, key=lambda x: (-x["score"], x["keyword"])):
        lib_rows.append([t["keyword"], t["category_cn"], "是" if t["is_opportunity"] else "", t["priority"],
                         t["score"], t["search_volume"], int(t["impressions"]), int(t["clicks"]), int(t["orders"]),
                         round(t["spend"], 2), round(t["sales"], 2), t["ctr"], t["cpc"], t["cvr"], t["acos"],
                         t["relevance"], t["competition"], t["suggested_bid"], "; ".join(t["sources"]),
                         t["brand"], t["asin"]])
    cat_rows = []
    for k, v in sorted(cat_summary.items(), key=lambda x: -x[1]["count"]):
        cat_rows.append([k, v["count"], v["opp"], round(v["volume"]), round(v["spend"], 2), round(v["sales"], 2),
                         int(v["orders"]), round(v["score"] / v["count"], 1) if v["count"] else 0])
    opp_rows = [[t["keyword"], t["category_cn"], t["priority"], t["score"], t["search_volume"], int(t["orders"]),
                 round(t["spend"], 2), round(t["sales"], 2), t["acos"], t["suggested_bid"]] for t in
                sorted([t for t in terms if t["is_opportunity"]], key=lambda x: -x["score"])]
    neg_rows = [[t["keyword"], t["category_cn"], int(t["impressions"]), int(t["clicks"]), round(t["spend"], 2),
                 int(t["orders"])] for t in sorted([t for t in terms if t["category"] in ("unrelated", "competitor_brand")],
                                                    key=lambda x: -x["spend"])]
    tok_rows = [[k, v["count"], round(v["volume"]), round(v["spend"], 2), round(v["sales"], 2), int(v["orders"])]
                for k, v in tokens_sorted]

    sheets = [
        {"name": "01-标准词库", "headers": lib_headers, "rows": lib_rows,
         "formats": {5: C.FMT_1, 6: C.FMT_INT, 7: C.FMT_INT, 8: C.FMT_INT, 9: C.FMT_INT, 10: C.FMT_MONEY, 11: C.FMT_MONEY,
                     12: C.FMT_PCT, 13: C.FMT_MONEY, 14: C.FMT_PCT, 15: C.FMT_PCT, 18: C.FMT_MONEY}},
        {"name": "02-分类汇总", "headers": ["分类", "词数", "机会词数", "搜索量合计", "花费", "销售额", "订单", "平均分"],
         "rows": cat_rows, "formats": {2: C.FMT_INT, 3: C.FMT_INT, 4: C.FMT_INT, 5: C.FMT_MONEY, 6: C.FMT_MONEY, 7: C.FMT_INT, 8: C.FMT_1}},
        {"name": "03-拓词候选", "headers": ["关键词", "分类", "优先级", "综合分", "搜索量", "订单", "花费", "销售额", "ACOS", "建议竞价"],
         "rows": opp_rows, "formats": {4: C.FMT_1, 5: C.FMT_INT, 6: C.FMT_INT, 7: C.FMT_MONEY, 8: C.FMT_MONEY, 9: C.FMT_PCT, 10: C.FMT_MONEY}},
        {"name": "04-否词候选", "headers": ["关键词", "分类", "曝光", "点击", "花费", "订单"], "rows": neg_rows,
         "formats": {3: C.FMT_INT, 4: C.FMT_INT, 5: C.FMT_MONEY, 6: C.FMT_INT}},
        {"name": "05-词根统计", "headers": ["词根", "出现词数", "搜索量合计", "花费", "销售额", "订单"], "rows": tok_rows,
         "formats": {2: C.FMT_INT, 3: C.FMT_INT, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_INT}},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["分类优先级", "用户 type_hint > 无关词 > 竞品品牌 > 痛点 > 功能 > 人群 > 场景 > 属性 > 核心大词(≤2词) > 精准长尾"],
            ["机会词", "订单≥2且ACOS≤0.75×目标；或订单≥1且点击≥8且ACOS≤0.75×目标；或高搜索量+低竞争；或相关性≥4+搜索量≥中位数"],
            ["综合分", "搜索量25% + 相关性15% + 转化25% + ACOS效率20% + 竞争度15%（缺失项自动重加权）"],
            ["规则", "可用 --rules JSON 覆盖各类别正则；竞品品牌用 --brands 传入"],
            ["注意", "分类是规则初筛，最终归类需结合产品实际属性人工复核"],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "keyword_library.xlsx"), sheets, title="标准关键词库")

    # Markdown
    lines = ["# 关键词词库简报（老板版）", "",
             f"- 关键词总数：{summary['keyword_count']}；机会词：{summary['opportunity_count']}；否词候选：{summary['unrelated_count']}；竞品品牌词：{summary['competitor_brand_count']}",
             "", "## 分类分布", "", "| 分类 | 词数 | 机会词 | 花费 | 销售额 | 订单 |", "|---|---:|---:|---:|---:|---:|"]
    for row in cat_rows:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[4]:.2f} | {row[5]:.2f} | {row[6]} |")
    lines += ["", "## Top 10 拓词候选", "", "| 关键词 | 分类 | 综合分 | 搜索量 | 订单 | 销售额 | ACOS |", "|---|---|---:|---:|---:|---:|---:|"]
    for t in sorted([t for t in terms if t["is_opportunity"]], key=lambda x: -x["score"])[:10]:
        lines.append(f"| {t['keyword']} | {t['category_cn']} | {t['score']} | {t['search_volume'] or '—'} | {int(t['orders'])} | {t['sales']:.2f} | {C.fmt_pct(t['acos'])} |")
    lines += ["", "## 下一步", "1. 人工复核分类（尤其是无关词/竞品词）。",
              "2. 拓词候选 → 交给 amazon-bid-optimizer 或新建精准广告组。",
              "3. 否词候选 → 结合产品实际确认后，再交广告技能执行。"]
    C.write_text(os.path.join(outdir, "keyword_library_report.md"), "\n".join(lines))

    print(f"Keywords: {summary['keyword_count']}  Opportunities: {summary['opportunity_count']}  "
          f"Negative candidates: {summary['unrelated_count']}  Competitor brand: {summary['competitor_brand_count']}")
    print("Categories:", summary["categories"])
    print("Wrote:", os.path.join(outdir, "keyword_library.xlsx"), "| keyword_library_report.md | keyword_library.json")


if __name__ == "__main__":
    main()
