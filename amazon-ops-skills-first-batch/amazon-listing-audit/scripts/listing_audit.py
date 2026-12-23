#!/usr/bin/env python3
"""Amazon listing audit (Listing 诊断优化) — A9 + COSMO + Alexa for Shopping.

Three dimensions:
  - A9 (search relevance + conversion basics): main title <=75 / subtitle <=125,
    keyword coverage & placement, Search Terms rules, bullets/description,
    images/video/A+, rating/reviews, price, compliance words.
  - COSMO (Amazon semantic common-sense knowledge graph): attribute / scenario /
    audience / problem-solution concepts must be explicitly stated in visible copy
    (title, subtitle, bullets, description).
  - Alexa for Shopping (conversational shopping assistant): can the listing
    directly answer shopper questions (material, size, color, package, care,
    scenario, audience, benefits, install/compatibility, specs)?

Usage:
    python3 listing_audit.py --input current_listing.csv --outdir out
    python3 listing_audit.py --input current_listing.csv --keywords keywords.csv --competitor-median-price 29.99 --outdir out
    python3 listing_audit.py --input current_listing.csv --inspect

Input columns: sku, asin, brand, main_title, subtitle, title, bullets (or
bullet_1..bullet_5), description, search_terms, images, video, a_plus, price,
rating, reviews, category.

Outputs: listing_audit.xlsx, listing_audit.json, listing_audit_report.md
"""

import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

MAIN_TITLE_LIMIT = 75
SUBTITLE_LIMIT = 125
TOTAL_TITLE_LIMIT = 200
TITLE_JOINER = " - "

ALIASES = {
    "sku": ["sku", "SKU", "msku", "MSKU", "货号"],
    "asin": ["asin", "ASIN", "产品ASIN", "子ASIN"],
    "brand": ["品牌", "brand", "品牌名"],
    "main_title": ["主标题", "main_title", "main title", "maintitle", "title_main", "主标题(main title)"],
    "subtitle": ["副标题", "subtitle", "sub title", "sub_title", "副标题(subtitle)"],
    "title": ["标题", "title", "item_name", "产品标题", "完整标题", "full_title"],
    "bullets": ["五点", "bullets", "bullet_points", "五点描述", "卖点", "bullet"],
    "bullet_1": ["bullet_1", "五点1", "五点 1", "bullet1"],
    "bullet_2": ["bullet_2", "五点2", "五点 2", "bullet2"],
    "bullet_3": ["bullet_3", "五点3", "五点 3", "bullet3"],
    "bullet_4": ["bullet_4", "五点4", "五点 4", "bullet4"],
    "bullet_5": ["bullet_5", "五点5", "五点 5", "bullet5"],
    "description": ["描述", "description", "产品描述", "product_description"],
    "search_terms": ["搜索词", "search_terms", "search terms", "generic_keywords", "后台关键词", "关键词"],
    "images": ["图片数", "images", "image_count", "图片数量", "附图数"],
    "video": ["视频", "video", "是否有视频", "有视频"],
    "a_plus": ["a+", "a_plus", "aplus", "A+", "是否有A+", "A+页面"],
    "price": ["价格", "售价", "price", "现价"],
    "rating": ["评分", "星级", "rating", "平均星级"],
    "reviews": ["评论数", "评价数", "reviews", "review_count", "评论数量"],
    "category": ["类目", "category", "分类", "品类"],
}

PROHIBITED = [
    (r"\b(best|number one|#1|top rated|top-rated)\b", "绝对化/排名用语"),
    (r"\b(guaranteed|lifetime warranty|100% (?:satisfaction|safe))\b", "保证/终身质保类用语"),
    (r"\b(fda|ce|rohs|ul) (?:approved|certified)\b", "认证类用语（需证书编号）"),
    (r"\b(antibacterial|antimicrobial|anti-bacterial|medical|heals?|cures?|treats?)\b", "医疗/抗菌功效"),
    (r"\b(eco[- ]friendly|non[- ]toxic|organic|hypoallergenic)\b", "环保/有机/低敏类用语"),
    (r"\b(free shipping|sale|discount|cheap|amazing|hot sale)\b", "促销类用语"),
]
ASIN_RE = re.compile(r"\bB0[A-Z0-9]{8}\b", re.I)
PROMO_RE = re.compile(r"\b(best|#1|number one|sale|free shipping|amazing|hot sale|cheap|guaranteed|top rated)\b", re.I)

# ---------------------------------------------------------------------------
# COSMO concept lexicons (visible copy only: main title + subtitle + bullets + description)
# ---------------------------------------------------------------------------
CONCEPTS = [
    {
        "key": "material", "label": "材质/用料", "weight": 15, "severity": "中",
        "pattern": r"\b(?:cotton|linen|polyester|microfiber|microfibre|nylon|canvas|bamboo|silk|velvet|wool|leather|wood|wooden|metal|stainless steel|steel|aluminum|aluminium|iron|brass|copper|plastic|abs|glass|ceramic|porcelain|silicone|rubber|foam|memory foam|fabric|cloth|waffle weave|woven|mesh|acrylic|resin|stone|marble|granite|paper|cardboard|kraft|peva|eva|pvc|tpu)\b|材质|面料|材料|纯棉|棉|亚麻|涤纶|聚酯|尼龙|竹|真丝|丝绒|羊毛|皮革|木|金属|不锈钢|钢|铝|塑料|玻璃|陶瓷|硅胶|橡胶|海绵|帆布|树脂|石材|纸质",
        "suggestion": "在五点/描述中写清具体材质（如 cotton / polyester / stainless steel），COSMO 需要明确的材质属性概念",
    },
    {
        "key": "size", "label": "尺寸/规格", "weight": 15, "severity": "中",
        "pattern": r"\b\d+(?:\.\d+)?\s*(?:x|×|\*)\s*\d+(?:\.\d+)?(?:\s*(?:x|×|\*)\s*\d+(?:\.\d+)?)?\s*(?:inch(?:es)?|in\b|cm|mm|ft|feet|\"|'')?|\b\d+(?:\.\d+)?\s*(?:inch(?:es)?|in\b|cm|mm|ft|feet|\")\b|\b(?:size|sizes|dimension|dimensions|measurement|measurements)\b|尺寸|大小|规格|长宽|厘米|英寸|毫米",
        "suggestion": "补充具体尺寸/规格（带单位，如 72 x 72 inch），并说明适配范围",
    },
    {
        "key": "color", "label": "颜色/外观", "weight": 5, "severity": "低",
        "pattern": r"\b(?:white|black|grey|gray|beige|cream|ivory|navy|blue|green|pink|red|yellow|orange|purple|brown|tan|gold|silver|clear|transparent|multicolor|multicolour|color|colour|colored|coloured)\b|颜色|色系|白色|黑色|灰色|米色|蓝色|绿色|粉色|红色|黄色|紫色|棕色|金色|银色|透明",
        "suggestion": "补充颜色/外观描述（如 white / cream / clear），便于语义匹配与问答",
    },
    {
        "key": "pack", "label": "数量/包装清单（COSMO USED_WITH）", "weight": 10, "severity": "低",
        "pattern": r"\b(?:\d+\s*(?:pack|pcs|pieces?|count|sets?|pairs?|rolls?|bottles?|bags?|boxes?)|package includes?|what you get|what's included|includes?|comes with|contains?)\b|包装清单|包装包含|包含|数量|件装|套装|个装|\d+\s*(?:件|个|套|只|条|片)",
        "suggestion": "明确数量与包装清单（如 1 shower curtain + 1 user guide / 2 Pack），智能导购可直接回答“包含什么”",
    },
    {
        "key": "care", "label": "洗护/清洁", "weight": 10, "severity": "低",
        "pattern": r"\b(?:wash(?:able|ing|es)?|machine wash|hand wash|tumble dry|line dry|dry clean|clean(?:ing)?|wipe|care|cold wash|iron|bleach)\b|洗|机洗|手洗|清洁|护理|保养|晾干|烘干|可洗",
        "suggestion": "补充洗护说明（如 machine washable / tumble dry low），回答买家“怎么清洗”的提问",
    },
    {
        "key": "scenario", "label": "使用场景（COSMO USED_IN_LOCATION / USED_FOR_EVENT）", "weight": 15, "severity": "中",
        "pattern": r"\b(?:bathroom|bathrooms|shower|showers|bathtub|bathtubs|tub|spa|hotel|hotels|home|house|apartment|apartments|dorm|dorms|rental|rentals|airbnb|guest room|kids room|bedroom|bedrooms|living room|kitchen|kitchens|office|gym|pool|beach|camper|camping|rv|travel|outdoor|outdoors|patio|garden|balcony|laundry|party|wedding|gift|daily use|everyday)\b|场景|浴室|卫生间|淋浴|浴缸|酒店|家用|公寓|宿舍|出租|民宿|卧室|客厅|厨房|办公室|健身房|泳池|海滩|露营|房车|旅行|户外|阳台|花园|派对|婚礼|礼物",
        "suggestion": "写出 1–2 个真实使用场景（如 bathroom / hotel / apartment / camping），对应 COSMO 的场景概念与长尾语义查询",
    },
    {
        "key": "audience", "label": "适用人群（COSMO USED_FOR_AUD / USED_BY）", "weight": 10, "severity": "低",
        "pattern": r"\b(?:families|family|kids|kid|children|child|baby|babies|toddler|toddlers|women|woman|men|man|girls|girl|boys|boy|adults|adult|elderly|seniors|senior|students|student|pets|pet|renters|renter|couples|couple|guests|guest|travelers|travellers|professionals)\b|人群|适用人群|家庭|儿童|孩子|婴儿|女性|男性|成人|老人|长辈|学生|宠物|租客|情侣|客人",
        "suggestion": "点名适用人群（如 families / renters / kids），对应 COSMO 的人群关系",
    },
    {
        "key": "function", "label": "功能/痛点解决（COSMO CAPABLE_OF / USED_FOR_FUNC）", "weight": 15, "severity": "中",
        "pattern": r"\b(?:waterproof|water[- ]resistant|quick[- ]dry|quick dry|washable|machine washable|hookless|no hooks|anti[- ]?mold|mold[- ]?resistant|mildew[- ]?resistant|wrinkle[- ]?free|wrinkle[- ]?resistant|absorbent|non[- ]?slip|anti[- ]?slip|leak[- ]?proof|leak[- ]?resistant|durable|soft|thick|thickened|breathable|lightweight|heavy[- ]?duty|sturdy|adjustable|foldable|portable|rechargeable|cordless|easy (?:to )?(?:install|clean|use|hang)|easy care|rust[- ]?proof|fade[- ]?resistant|stain[- ]?resistant|uv[- ]?resistant|thermal|insulated|reflective)\b|防水|防渗|速干|快干|可机洗|可水洗|防霉|抗菌|免挂钩|不易皱|吸水|防滑|防漏|耐用|柔软|加厚|透气|轻便|便携|可调节|可折叠|可充电|无线|易安装|易清洁|易清洗",
        "suggestion": "补充核心功能/痛点解决（如 waterproof / quick dry / machine washable），用“功能 → 买家收益”句式",
    },
    {
        "key": "install", "label": "安装/兼容/使用方式", "weight": 5, "severity": "低",
        "pattern": r"\b(?:fits?|fitting|compatible|compatibility|install|installed|installing|installation|hang|hanging|hook|hooks|mount|mounting|attach|attached|tool[- ]?free|no tools|standard rod|rods?|rings?|easy to (?:hang|install|mount)|assembly|assemble)\b|安装|兼容|适用|适配|挂钩|挂环|免工具|组装|固定",
        "suggestion": "补充安装/兼容信息（如 fits standard rods / tool-free install / compatible with …），回答“能不能用、怎么装”",
    },
    {
        "key": "specs", "label": "可量化参数（重量/容量/规格）", "weight": 0, "severity": "低",
        "pattern": r"\b\d+(?:\.\d+)?\s*(?:x|×|\*)\s*\d+|\b\d+(?:\.\d+)?\s*(?:lb|lbs|kg|g|oz|gsm|w|v|volt|volts|mah|wh|ml|liter|liters|litre|cm|mm|inch|inches|ft|feet|hz|watt|watts)\b|\b(?:weight|capacity|voltage|wattage|thickness|dimensions|measurements?|specifications?|specs?)\b|重量|容量|电压|功率|厚度|规格参数",
        "suggestion": "补充可量化参数（重量、容量、厚度、电压等，带单位），Alexa for Shopping 偏好具体数字而非形容词",
    },
]

# Alexa for Shopping question-readiness (conversational Q&A; visible copy only)
ALEXA_QUESTIONS = [
    {"key": "material", "question": "What is it made of? / 是什么材质？", "concept": "material", "severity": "中",
     "suggestion": "用一句话写明材质（如 Made with 100% cotton），放在五点或描述"},
    {"key": "size", "question": "What size is it / will it fit? / 多大尺寸、能否适配？", "concept": "size", "severity": "中",
     "suggestion": "写明尺寸（带单位）与适配范围（如 72x72 inch, fits standard rods）"},
    {"key": "color", "question": "What color is it? / 什么颜色？", "concept": "color", "severity": "低",
     "suggestion": "写明颜色/外观"},
    {"key": "pack", "question": "What's included / how many? / 包装里有什么、几件装？", "concept": "pack", "severity": "低",
     "suggestion": "写明数量与包装清单（如 1 shower curtain + 1 user guide）"},
    {"key": "care", "question": "Is it machine washable / how do I clean it? / 怎么清洗？", "concept": "care", "severity": "中",
     "suggestion": "写明洗护方式（如 machine wash cold, tumble dry low）"},
    {"key": "scenario", "question": "Where / when can I use it? / 适合什么场景？", "concept": "scenario", "severity": "中",
     "suggestion": "点名具体场景（如 bathroom, hotel, apartment, camping）"},
    {"key": "audience", "question": "Who is it for? / 适合谁用？", "concept": "audience", "severity": "低",
     "suggestion": "点名适用人群（如 families, renters, kids）"},
    {"key": "function", "question": "What problem does it solve / key benefits? / 有什么功能卖点？", "concept": "function", "severity": "中",
     "suggestion": "用“功能 → 收益”句式写清核心卖点，并给出可验证事实"},
    {"key": "install", "question": "How do I install it / is it compatible? / 怎么安装、是否兼容？", "concept": "install", "severity": "低",
     "suggestion": "写明安装方式与兼容性（如 tool-free, fits standard rods）"},
    {"key": "specs", "question": "What are the specs (weight / capacity / voltage)? / 具体参数是多少？", "concept": "specs", "severity": "低",
     "suggestion": "补充带单位的重量/容量/厚度等参数，替代“premium / high quality”这类空话"},
]
CONCEPT_PATTERNS = {c["key"]: re.compile(c["pattern"], re.I) for c in CONCEPTS}
CONCEPT_BY_KEY = {c["key"]: c for c in CONCEPTS}
SEVERITY_ORDER = {"高": 0, "中": 1, "低": 2}
SCORE_WEIGHTS = {"a9": 0.45, "cosmo": 0.30, "alexa": 0.25}


def split_bullets(r, col):
    if col.get("bullets") and C.col(r, col["bullets"], ""):
        raw = str(C.col(r, col["bullets"], "")).strip()
        parts = re.split(r"\|\||[;；\n]+", raw)
        return [p.strip() for p in parts if p.strip()]
    out = []
    for i in range(1, 6):
        if col.get(f"bullet_{i}"):
            v = str(C.col(r, col[f"bullet_{i}"], "")).strip()
            if v:
                out.append(v)
    return out


def fit_words(text, limit):
    text = re.sub(r"\s+", " ", str(text or "")).strip(" -,;|/:")
    if len(text) <= limit:
        return text
    cut = text[:limit]
    idx = cut.rfind(" ")
    if idx >= max(8, int(limit * 0.55)):
        return cut[:idx].rstrip(" -,;|/:")
    return cut.rstrip(" -,;|/:")


def split_full_title(text):
    """Split a single legacy title into (main <=75 if possible, subtitle)."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return "", ""
    if len(s) <= MAIN_TITLE_LIMIT:
        return s, ""
    separators = [" - ", " – ", " — ", " | ", "｜", ": ", "：", ", "]
    best = None
    for sep in separators:
        start = 0
        while True:
            i = s.find(sep, start)
            if i < 0:
                break
            left, right = s[:i].strip(), s[i + len(sep):].strip()
            if 10 <= len(left) <= MAIN_TITLE_LIMIT and right:
                if best is None or len(left) > len(best[0]):
                    best = (left, right)
            start = i + 1
        if best:
            break
    if best:
        return best[0], best[1]
    main = fit_words(s, MAIN_TITLE_LIMIT)
    return main, s[len(main):].strip(" -,;|/:")


def resolve_titles(r, col):
    mt = str(C.col(r, col["main_title"], "")).strip()
    sub = str(C.col(r, col["subtitle"], "")).strip()
    full = str(C.col(r, col["title"], "")).strip()
    derived = False
    if mt or sub:
        if not mt and full:
            mt, s2 = split_full_title(full)
            if not sub:
                sub = s2
        elif mt and not sub and full and full != mt:
            if full.lower().startswith(mt.lower()):
                sub = full[len(mt):].strip(" -–—|:：,，")
        if not full:
            full = TITLE_JOINER.join(p for p in (mt, sub) if p)
    elif full:
        mt, sub = split_full_title(full)
        derived = True
    else:
        return None
    if not full:
        full = TITLE_JOINER.join(p for p in (mt, sub) if p)
    return {"main_title": mt, "subtitle": sub, "title": full, "derived_from_single_title": derived}


def find_match(pattern, text):
    m = pattern.search(text or "")
    return m.group(0).strip() if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--keywords", default="", help="keyword library csv (keyword, search_volume)")
    ap.add_argument("--competitor-median-price", type=float, default=0.0)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        print("HEADERS:", headers)
        for k, v in col.items():
            print(f"  {k:16s} -> {v}")
        return

    kw_list = []
    if args.keywords:
        kh, kr = C.read_table(args.keywords)
        kcol = C.resolve_columns(kh, {"keyword": ["关键词", "keyword", "搜索词", "词"],
                                      "volume": ["搜索量", "search_volume", "volume", "月搜索量"]})
        for x in kr:
            k = str(C.col(x, kcol["keyword"], "")).strip()
            if k:
                kw_list.append((k, C.to_num(C.col(x, kcol["volume"], 0)) if kcol["volume"] else 0))
        kw_list.sort(key=lambda x: -x[1])

    results = []
    for idx, r in enumerate(rows, start=2):
        titles = resolve_titles(r, col)
        if not titles:
            continue
        main_title = titles["main_title"]
        subtitle = titles["subtitle"]
        title = titles["title"]
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip() or f"row{idx}"
        asin = str(C.col(r, col["asin"], "")).strip()
        brand = str(C.col(r, col["brand"], "")).strip()
        bullets = split_bullets(r, col)
        description = str(C.col(r, col["description"], "")).strip()
        st = str(C.col(r, col["search_terms"], "")).strip()
        images = int(C.to_num(C.col(r, col["images"], 0), 0)) if col["images"] else 0
        video = C.parse_bool(C.col(r, col["video"], None), False) if col["video"] else False
        a_plus = C.parse_bool(C.col(r, col["a_plus"], None), False) if col["a_plus"] else False
        price = C.to_num(C.col(r, col["price"], 0), 0) if col["price"] else 0
        rating = C.to_num(C.col(r, col["rating"], 0), None) if col["rating"] else None
        reviews = C.to_num(C.col(r, col["reviews"], 0), 0) if col["reviews"] else 0

        issues = []

        def issue(dimension, sev, check, evidence, fix):
            issues.append({"dimension": dimension, "severity": sev, "check": check, "evidence": evidence, "fix": fix})

        visible_text = " ".join([main_title, subtitle] + bullets + [description]).strip()
        full_text = " ".join([main_title, subtitle] + bullets + [description, st]).strip()
        visible_l = visible_text.lower()

        # ================= A9: title structure (main <=75 + subtitle <=125) =================
        if len(main_title) > MAIN_TITLE_LIMIT:
            issue("A9", "高", "主标题超长", f"{len(main_title)} 字符 > {MAIN_TITLE_LIMIT}",
                  f"压缩主标题到 {MAIN_TITLE_LIMIT} 字符内：核心类目词前置 + 关键属性，其余移到副标题")
        elif not main_title:
            issue("A9", "中", "缺少主标题", "未提供主标题/标题", "补充主标题（≤75 字符），核心类目词前置")
        elif len(main_title) < 25:
            issue("A9", "低", "主标题偏短", f"{len(main_title)} 字符 < 25", f"补充人群/材质/尺寸等，建议 40–{MAIN_TITLE_LIMIT} 字符")
        if len(subtitle) > SUBTITLE_LIMIT:
            issue("A9", "高", "副标题超长", f"{len(subtitle)} 字符 > {SUBTITLE_LIMIT}",
                  f"压缩副标题到 {SUBTITLE_LIMIT} 字符内：保留卖点/场景/规格/问答事实")
        elif not subtitle:
            issue("A9", "低", "缺少副标题", "未提供副标题",
                  "补充副标题（≤125 字符）：卖点、使用场景、规格、洗护等，服务 COSMO 与 Alexa for Shopping")
        if len(title) > TOTAL_TITLE_LIMIT:
            issue("A9", "高", "完整标题超长", f"{len(title)} 字符 > {TOTAL_TITLE_LIMIT}",
                  "精简主/副标题，使主标题+副标题合计≤200 字符")
        if titles["derived_from_single_title"] and (main_title or subtitle):
            issue("A9", "低", "未按主/副标题拆分", "输入只有单一标题，已按分隔符自动拆分",
                  "在后台分别填写主标题（≤75）与副标题（≤125）")
        wc = Counter(w.lower().strip(".,!-") for w in title.split() if len(w) > 2)
        rep = {w: c for w, c in wc.items() if c > 2}
        if rep:
            issue("A9", "中", "标题重复词", f"出现>2次: {rep}", "每个词在完整标题中最多保留 2 次，删除堆词")
        promo = [m.group(1) for m in PROMO_RE.finditer(" ".join([main_title, subtitle]))]
        if promo:
            issue("A9", "高", "标题促销/绝对化词", f"包含: {sorted(set(promo))}", "删除促销/绝对化用语")
        if brand and brand.lower() in title.lower():
            issue("A9", "中", "标题含品牌词", f"品牌“{brand}”出现在标题", "除非品牌备案策略要求，建议从标题移除")

        # ================= A9: bullets =================
        if len(bullets) != 5:
            issue("A9", "高" if len(bullets) < 4 else "中", "五点数量", f"{len(bullets)} 条（应为 5 条）", "补齐 5 条五点")
        short = [i + 1 for i, b in enumerate(bullets) if len(b) < 100]
        long_ = [i + 1 for i, b in enumerate(bullets) if len(b) > 350]
        if short:
            issue("A9", "中", "五点偏短", f"第 {short} 条 < 100 字符", "补充事实细节，建议 120–300 字符")
        if long_:
            issue("A9", "中", "五点偏长", f"第 {long_} 条 > 350 字符", "精简句子，建议 120–300 字符")
        if bullets and not any(re.match(r"^\s*【.+?】", b) for b in bullets):
            issue("A9", "中", "五点无小标题", "五点未使用【小标题】格式", "每条用【卖点/买家问题】开头，便于扫读与智能导购摘录")

        # ================= A9: description =================
        if len(description) < 300:
            issue("A9", "高" if len(description) < 150 else "中", "描述偏短", f"{len(description)} 字符 < 300",
                  "补充材质、尺寸、使用场景、洗护（只写事实）")
        elif len(description) < 600:
            issue("A9", "低", "描述偏短", f"{len(description)} 字符 < 600", "建议补充到 600 字符以上")

        # ================= A9: search terms =================
        st_bytes = len(st.encode("utf-8"))
        if st_bytes > 250:
            issue("A9", "高", "Search Terms 超长", f"{st_bytes} 字节 > 250", "删减低优先级词")
        if brand and brand.lower() in st.lower():
            issue("A9", "高", "Search Terms 含品牌词", f"包含“{brand}”", "删除品牌词")
        if ASIN_RE.search(st):
            issue("A9", "高", "Search Terms 含 ASIN", ASIN_RE.search(st).group(0), "删除 ASIN")
        if "," in st or "，" in st:
            issue("A9", "低", "Search Terms 含逗号", "含逗号/中文逗号", "用空格分隔")
        title_tokens = set(re.findall(r"[a-z0-9]+", title.lower()))
        st_tokens = set(re.findall(r"[a-z0-9]+", st.lower()))
        overlap = len(title_tokens & st_tokens) / len(st_tokens) if st_tokens else 0
        if overlap > 0.3:
            issue("A9", "中", "Search Terms 与标题重复", f"重复词占比 {C.fmt_pct(overlap)}",
                  "换成主/副标题未覆盖的同义词、长尾词、场景词")

        # ================= A9: visual / social proof / price =================
        if images < 5:
            issue("A9", "高", "图片数量不足", f"{images} 张", "至少 7 张；主图白底，附图含场景/尺寸/细节/对比")
        elif images < 7:
            issue("A9", "中", "图片数量偏少", f"{images} 张", "建议补到 7 张以上")
        if not video:
            issue("A9", "低", "无视频", "未检测到视频", "补充主图视频（展示使用场景/安装方式）")
        if not a_plus:
            issue("A9", "中", "无 A+", "未检测到 A+", "补充 A+ 品牌故事/对比表/规格表（COSMO 与 Alexa for Shopping 会读取）")
        if rating is not None and rating < 4.0:
            issue("A9", "中", "评分偏低", f"{rating:.2f} < 4.0", "查差评原因，优先解决产品/Listing 问题")
        if reviews and reviews < 50:
            issue("A9", "低", "评论数偏少", f"{reviews:.0f} < 50", "考虑 Vine/站内促评；评论内容也会被智能导购读取")
        if args.competitor_median_price and price:
            diff = price / args.competitor_median_price - 1
            if diff > 0.10:
                issue("A9", "中", "价格高于竞品中位", f"{price:.2f} vs {args.competitor_median_price:.2f}（+{diff:.0%}）",
                      "核对卖点/评论是否支撑溢价，或考虑优惠券")

        # ================= A9: compliance =================
        for pat, reason in PROHIBITED:
            for m in re.finditer(pat, full_text, flags=re.I):
                issue("A9", "高", "疑似违规词", f"“{m.group(0)}” — {reason}", "删除或提供可证实依据/认证编号")

        # ================= A9: keyword coverage =================
        coverage = []
        for kw, vol in kw_list:
            kl = kw.lower()
            c = {"keyword": kw, "volume": vol,
                 "main_title": kl in main_title.lower(),
                 "subtitle": kl in subtitle.lower(),
                 "title": kl in title.lower(),
                 "bullets": any(kl in b.lower() for b in bullets),
                 "description": kl in description.lower(),
                 "search_terms": kl in st.lower()}
            c["any"] = any(c[k] for k in ("main_title", "subtitle", "bullets", "description", "search_terms"))
            c["partial"] = all(tok in full_text.lower() for tok in re.findall(r"[a-z0-9]+", kl))
            coverage.append(c)
        if kw_list:
            top_uncovered = [c["keyword"] for c in coverage[:5] if not c["any"] and not c["partial"]]
            if top_uncovered:
                issue("A9", "中", "Top5 关键词未覆盖", "、".join(top_uncovered),
                      "把未覆盖词自然写入主标题/副标题/五点/描述或 Search Terms")
            top = coverage[0]
            if top["keyword"] and main_title and top["keyword"].lower() not in main_title.lower():
                where = "副标题/五点" if (top["subtitle"] or top["bullets"] or top["description"] or top["search_terms"]) else "全文"
                issue("A9", "中", "Top 关键词未进主标题", f"“{top['keyword']}” 未出现在主标题（仅在{where}）",
                      "把最高搜索量核心词前置到主标题，提升 A9 相关性与首屏可见性")
            covered_any = sum(1 for c in coverage if c["any"] or c["partial"])
            if len(coverage) >= 3 and covered_any / len(coverage) < 0.5:
                issue("A9", "中", "关键词覆盖率低", f"{covered_any}/{len(coverage)} 个关键词已覆盖",
                      "优先在副标题/五点/描述自然补充高搜索量未覆盖词")

        # ================= COSMO semantic concept coverage =================
        cosmo_coverage = []
        for c in CONCEPTS:
            m = CONCEPT_PATTERNS[c["key"]].search(visible_text)
            covered = bool(m)
            cosmo_coverage.append({
                "key": c["key"], "label": c["label"], "weight": c["weight"],
                "covered": covered, "evidence": m.group(0).strip() if m else "",
                "suggestion": "" if covered else c["suggestion"],
            })
            if not covered:
                issue("COSMO", c["severity"], f"COSMO 概念缺失：{c['label'].split('（')[0]}",
                      "可见文案（主标题/副标题/五点/描述）未出现相关概念",
                      c["suggestion"])
        weighted = [c for c in cosmo_coverage if c["weight"] > 0]
        total_weight = sum(c["weight"] for c in weighted) or 100
        cosmo_score = round(sum(c["weight"] for c in weighted if c["covered"]) / total_weight * 100)

        # ================= Alexa for Shopping Q&A readiness =================
        alexa_qa = []
        answerable = 0
        for q in ALEXA_QUESTIONS:
            m = CONCEPT_PATTERNS[q["concept"]].search(visible_text)
            ok = bool(m)
            answerable += 1 if ok else 0
            alexa_qa.append({
                "key": q["key"], "question": q["question"], "answerable": ok,
                "evidence": m.group(0).strip() if m else "",
                "suggestion": "" if ok else q["suggestion"],
            })
            if not ok:
                short_q = q["question"].split(" / ")[0]
                issue("Alexa导购", q["severity"], f"智能导购无法回答：{short_q}",
                      "可见文案未提供对应事实", q["suggestion"])
        alexa_score = round(answerable / len(ALEXA_QUESTIONS) * 100)
        if not re.search(r"\d", visible_text):
            issue("Alexa导购", "中", "缺少可量化事实", "可见文案没有任何数字/单位",
                  "补充尺寸、重量、数量、时长等具体数字，替代空泛形容词")

        # ================= scores =================
        issues.sort(key=lambda z: (SEVERITY_ORDER.get(z["severity"], 9), z["dimension"], z["check"]))
        sev_count = Counter(i["severity"] for i in issues)
        a9_deduction = sum({"高": 10, "中": 5, "低": 2}.get(i["severity"], 0) for i in issues if i["dimension"] == "A9")
        a9_score = max(0, 100 - a9_deduction)
        total_score = round(a9_score * SCORE_WEIGHTS["a9"] + cosmo_score * SCORE_WEIGHTS["cosmo"]
                            + alexa_score * SCORE_WEIGHTS["alexa"])
        verdict = "需大改" if total_score < 60 else ("需优化" if total_score < 80 else ("基本合格" if total_score < 90 else "良好"))

        results.append({
            "sku": sku, "asin": asin, "brand": brand,
            "main_title": main_title, "main_title_len": len(main_title),
            "subtitle": subtitle, "subtitle_len": len(subtitle),
            "title": title, "title_len": len(title),
            "title_derived_from_single_title": titles["derived_from_single_title"],
            "bullet_count": len(bullets), "bullets": bullets, "bullet_len": [len(b) for b in bullets],
            "description_len": len(description), "search_terms_bytes": st_bytes, "images": images,
            "video": video, "a_plus": a_plus, "rating": rating, "reviews": reviews, "price": price,
            "score": total_score,
            "scores": {"total": total_score, "a9": a9_score, "cosmo": cosmo_score, "alexa": alexa_score},
            "verdict": verdict,
            "counts": {k: sev_count.get(k, 0) for k in ("高", "中", "低")},
            "issues": issues, "coverage": coverage,
            "cosmo_coverage": cosmo_coverage, "alexa_qa": alexa_qa,
            "top_issues": [f"[{i['dimension']}] {i['check']}" for i in issues[:5]],
        })

    if not results:
        raise SystemExit("No listing rows found (need title / main_title).")

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    C.write_json(os.path.join(outdir, "listing_audit.json"), {
        "listings": results,
        "keyword_count": len(kw_list),
        "algorithm": {"name": "A9 + COSMO + Alexa for Shopping",
                      "weights": {"A9": SCORE_WEIGHTS["a9"], "COSMO": SCORE_WEIGHTS["cosmo"],
                                  "Alexa": SCORE_WEIGHTS["alexa"]},
                      "title_limits": {"main_title": MAIN_TITLE_LIMIT, "subtitle": SUBTITLE_LIMIT,
                                       "total": TOTAL_TITLE_LIMIT}},
    })

    ov_rows = [[x["sku"], x["asin"], x["score"], x["scores"]["a9"], x["scores"]["cosmo"], x["scores"]["alexa"],
                x["verdict"], x["counts"]["高"], x["counts"]["中"], x["counts"]["低"],
                x["main_title_len"], x["subtitle_len"], x["bullet_count"], x["description_len"],
                x["search_terms_bytes"], x["images"], "是" if x["video"] else "否", "是" if x["a_plus"] else "否",
                x["rating"], int(x["reviews"] or 0), "；".join(x["top_issues"])] for x in results]
    issue_rows = [[x["sku"], x["asin"], i["dimension"], i["severity"], i["check"], i["evidence"], i["fix"]]
                  for x in results for i in x["issues"]]
    cov_rows = [[x["sku"], c["keyword"], int(c["volume"]), "是" if c["main_title"] else "", "是" if c["subtitle"] else "",
                 "是" if c["bullets"] else "", "是" if c["description"] else "", "是" if c["search_terms"] else "",
                 "是" if (c["any"] or c["partial"]) else ""] for x in results for c in x["coverage"]]
    detail_rows = []
    for x in results:
        detail_rows.append([x["sku"], "主标题", x["main_title"], x["main_title_len"]])
        detail_rows.append([x["sku"], "副标题", x["subtitle"], x["subtitle_len"]])
        detail_rows.append([x["sku"], "完整标题", x["title"], x["title_len"]])
        for i, b in enumerate(x["bullets"], 1):
            detail_rows.append([x["sku"], f"五点{i}", b, len(b)])
    cosmo_rows = [[x["sku"], c["label"], c["weight"], "是" if c["covered"] else "否", c["evidence"], c["suggestion"]]
                  for x in results for c in x["cosmo_coverage"]]
    alexa_rows = [[x["sku"], q["question"], q["key"], "是" if q["answerable"] else "否", q["evidence"], q["suggestion"]]
                  for x in results for q in x["alexa_qa"]]
    sheets = [
        {"name": "01-诊断总览", "headers": ["SKU", "ASIN", "综合分", "A9分", "COSMO分", "Alexa导购分", "结论", "高", "中", "低",
                                            "主标题字符", "副标题字符", "五点条数", "描述字符", "Search Terms字节", "图片数",
                                            "视频", "A+", "评分", "评论数", "主要问题"],
         "rows": ov_rows, "formats": {3: C.FMT_1, 4: C.FMT_INT, 5: C.FMT_INT, 6: C.FMT_INT, 8: C.FMT_INT, 9: C.FMT_INT,
                                      10: C.FMT_INT, 11: C.FMT_INT, 12: C.FMT_INT, 13: C.FMT_INT, 14: C.FMT_INT,
                                      15: C.FMT_INT, 16: C.FMT_INT, 19: C.FMT_2, 20: C.FMT_INT},
         "widths": [12, 12, 7, 6, 7, 9, 10, 4, 4, 4, 8, 8, 7, 7, 9, 6, 4, 4, 5, 7, 44]},
        {"name": "02-问题清单", "headers": ["SKU", "ASIN", "维度", "级别", "检查项", "证据", "修改建议"], "rows": issue_rows,
         "widths": [12, 12, 10, 6, 26, 46, 50]},
        {"name": "03-关键词覆盖", "headers": ["SKU", "关键词", "搜索量", "主标题", "副标题", "五点", "描述", "Search Terms", "已覆盖"],
         "rows": cov_rows, "formats": {3: C.FMT_INT}},
        {"name": "04-文案明细", "headers": ["SKU", "字段", "内容", "长度"], "rows": detail_rows, "formats": {4: C.FMT_INT},
         "widths": [12, 10, 100, 7]},
        {"name": "05-COSMO语义覆盖", "headers": ["SKU", "概念维度", "权重", "是否覆盖", "命中证据", "建议"],
         "rows": cosmo_rows, "formats": {3: C.FMT_INT}, "widths": [12, 36, 6, 8, 22, 56]},
        {"name": "06-Alexa智能导购问答", "headers": ["SKU", "买家问题（Alexa for Shopping）", "意图", "是否可回答", "依据/证据", "建议补充"],
         "rows": alexa_rows, "widths": [12, 48, 12, 9, 22, 50]},
        {"name": "07-说明", "headers": ["项目", "说明"], "rows": [
            ["算法口径", "综合分 = A9×45% + COSMO×30% + Alexa for Shopping×25%"],
            ["A9 分", "100 − 高×10 − 中×5 − 低×2（仅计 A9 维度问题，下限 0）：标题结构/关键词覆盖/Search Terms/五点/描述/图片/评分/价格/合规"],
            ["COSMO 分", "语义概念加权覆盖：材质15、尺寸15、场景15、功能痛点15、人群10、包装10、洗护10、颜色5、安装5；在可见文案（主标题/副标题/五点/描述）中检测"],
            ["Alexa 智能导购分", "10 类买家问题可回答比例（材质/尺寸/颜色/包装/洗护/场景/人群/功能/安装兼容/规格参数）；可见文案需有明确答案"],
            ["标题结构", f"主标题≤{MAIN_TITLE_LIMIT} 字符；副标题≤{SUBTITLE_LIMIT} 字符；主标题{TITLE_JOINER}副标题合计≤{TOTAL_TITLE_LIMIT} 字符；仅给单一 title 时自动拆分并提示"],
            ["结论阈值", "≥90 良好；80–89 基本合格；60–79 需优化；<60 需大改"],
            ["自动化程度", "上传分析：只输出诊断与修改建议，不自动修改 Listing"],
        ], "widths": [18, 110]},
    ]
    C.write_excel(os.path.join(outdir, "listing_audit.xlsx"), sheets, title="Listing 诊断优化（A9 + COSMO + Alexa for Shopping）")

    lines = ["# Listing 诊断简报（老板版 · A9 + COSMO + Alexa for Shopping）", ""]
    for x in results:
        lines += [f"## {x['sku']}（{x['asin'] or '—'}）· 综合分 {x['score']} · {x['verdict']}", "",
                  f"- 分项：A9 {x['scores']['a9']} / COSMO {x['scores']['cosmo']} / Alexa 智能导购 {x['scores']['alexa']}",
                  f"- 高 {x['counts']['高']} / 中 {x['counts']['中']} / 低 {x['counts']['低']}",
                  f"- 主标题 {x['main_title_len']}/{MAIN_TITLE_LIMIT} 字符；副标题 {x['subtitle_len']}/{SUBTITLE_LIMIT} 字符；"
                  f"五点 {x['bullet_count']} 条；描述 {x['description_len']} 字符；Search Terms {x['search_terms_bytes']} 字节；图片 {x['images']} 张", ""]
        if x["issues"]:
            lines += ["### 最该先改的问题", ""]
            for i in x["issues"][:8]:
                lines.append(f"- [{i['severity']}][{i['dimension']}] **{i['check']}**：{i['evidence']} → {i['fix']}")
            lines.append("")
        gaps = [c for c in x["cosmo_coverage"] if not c["covered"] and c["weight"] > 0]
        lines += ["### COSMO 语义覆盖缺口", ""]
        if gaps:
            for c in gaps:
                lines.append(f"- **{c['label']}**（权重 {c['weight']}）：{c['suggestion']}")
        else:
            lines.append("- 无：材质/尺寸/场景/人群/功能等语义概念已覆盖")
        lines.append("")
        qa_gaps = [q for q in x["alexa_qa"] if not q["answerable"]]
        lines += ["### Alexa for Shopping 问答缺口", ""]
        if qa_gaps:
            for q in qa_gaps:
                lines.append(f"- **{q['question']}** → {q['suggestion']}")
        else:
            lines.append("- 无：10 类核心买家问题都可在文案中直接回答")
        lines.append("")
    lines.append("> 诊断基于上传的 Listing 文本与关键词表；具体修改需人工确认后执行。")
    C.write_text(os.path.join(outdir, "listing_audit_report.md"), "\n".join(lines))

    for x in results:
        print(f"{x['sku']}: total {x['score']} (A9 {x['scores']['a9']} / COSMO {x['scores']['cosmo']} / Alexa {x['scores']['alexa']}) "
              f"{x['verdict']} 高{x['counts']['高']} 中{x['counts']['中']} 低{x['counts']['低']}")
        for i in x["issues"][:6]:
            print(f"  [{i['severity']}][{i['dimension']}] {i['check']}: {i['evidence']}")
    print("Wrote:", os.path.join(outdir, "listing_audit.xlsx"), "| listing_audit_report.md | listing_audit.json")


if __name__ == "__main__":
    main()
