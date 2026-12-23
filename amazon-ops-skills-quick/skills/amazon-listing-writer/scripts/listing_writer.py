#!/usr/bin/env python3
"""Amazon listing copy generator (from product facts only).

Title is split into two fields:
  - main title (主标题):    <= 75 characters
  - subtitle  (副标题):    <= 125 characters
Combined display title "main - subtitle" stays <= 200 characters.

Usage:
    python3 listing_writer.py --input product_facts.csv --outdir out
    python3 listing_writer.py --input product_facts.csv --keywords keywords.csv --outdir out
    python3 listing_writer.py --input product_facts.csv --inspect

Outputs: listing_draft.xlsx, listing_draft.json, listing_draft.md

The script assembles a compliant first draft from the facts supplied. It never
invents features; missing facts are flagged. A human must review before upload.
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
    "brand": ["品牌", "brand", "品牌名", "own_brand"],
    "product_type": ["产品类型", "类目", "品类", "product_type", "category", "核心词", "产品词"],
    "target_site": ["站点", "target_site", "site", "市场"],
    "language": ["语言", "language"],
    "audience": ["人群", "适用人群", "audience", "who", "目标人群"],
    "material": ["材质", "material", "面料"],
    "size": ["尺寸", "size", "规格"],
    "color": ["颜色", "color", "colour"],
    "pack_count": ["数量", "包装数", "pack_count", "件数", "pcs"],
    "key_features": ["卖点", "核心卖点", "features", "feature", "特点", "key_features", "产品卖点", "卖点描述"],
    "feature_1": ["feature_1", "卖点1", "特点1", "功能1"],
    "feature_2": ["feature_2", "卖点2", "特点2", "功能2"],
    "feature_3": ["feature_3", "卖点3", "特点3", "功能3"],
    "feature_4": ["feature_4", "卖点4", "特点4", "功能4"],
    "feature_5": ["feature_5", "卖点5", "特点5", "功能5"],
    "feature_6": ["feature_6", "卖点6", "特点6", "功能6"],
    "specs": ["规格参数", "specs", "参数", "specifications", "规格"],
    "care": ["洗护", "护理", "care", "保养", "清洗说明"],
    "keywords": ["关键词", "keywords", "keyword", "搜索词", "词库"],
    "certifications": ["认证", "certifications", "证书"],
    "claims": ["已证实卖点", "claims", "可宣传卖点", "证据"],
    "main_title": ["主标题", "main_title", "main title", "maintitle", "title_main", "主标题(main title)"],
    "subtitle": ["副标题", "subtitle", "sub title", "sub_title", "副标题(subtitle)"],
    "title_seed": ["标题草稿", "title_seed", "完整标题", "标题", "title", "full_title", "existing_title"],
    "include_brand": ["标题含品牌", "include_brand"],
    "packaging": ["包装清单", "packaging", "包含", "package_includes"],
}

PROHIBITED = [
    (r"\b(best|number one|#1|top rated|top-rated)\b", "绝对化/排名用语，需删除或改为可证实表述"),
    (r"\b(guaranteed|lifetime warranty|100% (?:satisfaction|safe))\b", "保证/终身质保类用语，需有政策依据"),
    (r"\b(fda|ce|rohs|ul) (?:approved|certified)\b", "认证类用语，需有证书且写清认证编号"),
    (r"\b(antibacterial|antimicrobial|anti-bacterial|medical|heals?|cures?|treats?)\b", "医疗/抗菌功效，需有依据且可能违规"),
    (r"\b(eco[- ]friendly|non[- ]toxic|organic|natural|hypoallergenic)\b", "环保/有机/低敏类用语，需有认证或依据"),
    (r"\b(free shipping|sale|discount|cheap|amazing|hot sale)\b", "促销类用语，标题/五点不建议出现"),
]

PROMO = re.compile(r"\b(best|top rated|#1|number one|sale|free shipping|amazing|hot sale|cheap|guaranteed)\b", re.I)


def split_list(v):
    if v is None:
        return []
    s = str(v).strip()
    if not s:
        return []
    return [x.strip() for x in re.split(r"[;；\n]+", s) if x.strip()]


def parse_feature(item):
    """'Header: text' or 'Header|text' or plain -> (header, text)."""
    s = item.strip()
    for sep in (":", "：", "|", "—", "-"):
        if sep in s:
            a, b = s.split(sep, 1)
            a, b = a.strip(), b.strip(" :-—")
            if a and b and len(a) <= 60:
                return a, b
    words = s.split()
    if len(words) > 6:
        return " ".join(words[:4]).title(), s
    return s.title(), s


def dedupe_words(text, max_repeat=2):
    """Return text with words (len>2) appearing more than max_repeat removed from tail."""
    words = text.split()
    counts = Counter(w.lower().strip(".,!?()") for w in words if len(w) > 2)
    out = []
    seen = Counter()
    for w in words:
        key = w.lower().strip(".,!?()")
        if len(w) > 2 and counts.get(key, 0) > max_repeat:
            seen[key] += 1
            if seen[key] > max_repeat:
                continue
        out.append(w)
    return " ".join(out)


def dedupe_against(base_text, text, max_repeat=2):
    """Drop words from text that would push count in base_text + text above max_repeat."""
    counts = Counter(w.lower().strip(".,!?()") for w in base_text.split() if len(w) > 2)
    out = []
    for w in text.split():
        key = w.lower().strip(".,!?()")
        if len(w) > 2:
            counts[key] += 1
            if counts[key] > max_repeat:
                continue
        out.append(w)
    return " ".join(out)


def fit_words(text, limit):
    """Trim text to <= limit chars, preferring phrase/word boundaries."""
    text = re.sub(r"\s+", " ", str(text or "")).strip(" -,;|/:")
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (", ", "; ", " - ", " | ", ": "):
        idx = cut.rfind(sep)
        if idx >= max(12, int(limit * 0.5)):
            return cut[:idx].rstrip(" -,;|/:")
    idx = cut.rfind(" ")
    if idx >= max(8, int(limit * 0.55)):
        return cut[:idx].rstrip(" -,;|/:")
    return cut.rstrip(" -,;|/:")


def split_title_seed(text, main_limit=MAIN_TITLE_LIMIT, sub_limit=SUBTITLE_LIMIT):
    """Split a single (legacy) title into (main_title, subtitle).

    Prefers the longest prefix <= main_limit ending at a natural separator;
    otherwise cuts at a word boundary. The subtitle is trimmed to sub_limit.
    """
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return "", ""
    if len(s) <= main_limit:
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
            if 10 <= len(left) <= main_limit and right:
                if best is None or len(left) > len(best[0]):
                    best = (left, right)
            start = i + 1
        if best:
            break
    if best:
        main, sub = best
    else:
        main = fit_words(s, main_limit)
        sub = s[len(main):].strip(" -,;|/:")
    return main, fit_words(sub, sub_limit)


def clean_part(text, brand, include_brand, max_len):
    """Clean a title/subtitle seed: strip brand (unless allowed), dedupe, trim."""
    text = re.sub(r"\s+", " ", str(text or "")).strip(" -,;|/:")
    if brand and not include_brand:
        text = re.sub(re.escape(str(brand)), "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" -,;|/:")
    text = dedupe_words(text, 2)
    was_long = len(text) > max_len
    text = fit_words(text, max_len)
    return text, was_long


def upper_first(text):
    if text and text[0].islower():
        return text[0].upper() + text[1:]
    return text


def build_main_title(ctx):
    """Assemble main title <= 75 chars: core keyword first, then audience/attributes."""
    product_type = ctx["product_type"].strip()
    base = product_type
    if ctx["pack_count"] > 1:
        base = f"{product_type} {int(ctx['pack_count'])} Pack"
    main = base
    extras = []
    audience = ctx["audience"]
    if audience:
        extras.append(audience if audience.lower().startswith("for ") else f"for {audience}")
    if ctx["material"]:
        extras.append(ctx["material"])
    if ctx["size"]:
        extras.append(ctx["size"])
    if ctx["color"]:
        extras.append(ctx["color"])
    for head, _ in ctx["parsed_features"]:
        if head and head.lower() not in product_type.lower():
            extras.append(head)
    if ctx["claims"]:
        extras.append(ctx["claims"][0])
    for extra in extras:
        extra = str(extra).strip(" ,;-")
        if not extra:
            continue
        if extra.lower() in main.lower():
            continue
        joiner = " " if extra.lower().startswith("for ") else ", "
        cand = f"{main}{joiner}{extra}"
        if len(cand) <= MAIN_TITLE_LIMIT:
            main = cand
    return upper_first(main)


def build_subtitle(ctx, main_title):
    """Assemble subtitle <= 125 chars from supporting facts (no invented claims)."""
    main_l = main_title.lower()
    parts = []

    def add(part):
        part = re.sub(r"\s+", " ", str(part or "")).strip(" ,;-.")
        if not part:
            return False
        existing = ", ".join(parts).lower()
        if part.lower() in main_l or part.lower() in existing:
            return False
        cand = ", ".join(parts + [part]) if parts else part
        if len(cand) > SUBTITLE_LIMIT:
            return False
        parts.append(part)
        return True

    # 1) feature headers not already in main title
    for head, _text in ctx["parsed_features"]:
        if head and head.lower() not in main_l:
            add(head)
    # 2) verified claims
    for c in ctx["claims"]:
        add(c)
    # 3) audience if not in main title
    if ctx["audience"]:
        aud = ctx["audience"] if ctx["audience"].lower().startswith("for ") else f"for {ctx['audience']}"
        add(aud)
    # 4) attributes missing from main title
    for b in (ctx["material"], ctx["size"], ctx["color"]):
        if b:
            add(b)
    # 5) specs / care / packaging / pack count
    for item in ctx["specs"]:
        # "Material: Cotton" — skip when the value is already in main/subtitle
        if ":" in item or "：" in item:
            head_val = item.replace("：", ":").split(":", 1)
            val = head_val[1].strip() if len(head_val) == 2 else ""
            if val and (val.lower() in main_l or val.lower() in ", ".join(parts).lower()):
                continue
        add(item)
    for item in ctx["care"] + ctx["packaging"]:
        add(item)
    if ctx["pack_count"] > 1 and "pack" not in main_l and f"{int(ctx['pack_count'])} pack" not in ", ".join(parts).lower():
        add(f"{int(ctx['pack_count'])} Pack")
    subtitle = ", ".join(parts).strip(" ,;-")
    if not subtitle:
        bits = [ctx["material"], ctx["size"], ctx["color"]] + ctx["specs"] + ctx["care"] + ctx["packaging"]
        bits = [b for b in bits if b and b.strip().lower() not in main_l]
        subtitle = ", ".join(bits)
    return upper_first(subtitle)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--keywords", default="", help="keyword library csv (keyword, search_volume)")
    ap.add_argument("--competitor-brands", default="")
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
    if not rows:
        raise SystemExit("No product rows.")
    r = rows[0]
    sku = str(C.col(r, col["sku"], "SKU")).strip()
    brand = str(C.col(r, col["brand"], "")).strip()
    product_type = str(C.col(r, col["product_type"], "")).strip()
    if not product_type:
        raise SystemExit("product_type/类目 is required. Run --inspect.")
    audience = str(C.col(r, col["audience"], "")).strip()
    material = str(C.col(r, col["material"], "")).strip()
    size = str(C.col(r, col["size"], "")).strip()
    color = str(C.col(r, col["color"], "")).strip()
    pack_count = int(C.to_num(C.col(r, col["pack_count"], 1), 1) or 1)
    site = str(C.col(r, col["target_site"], "")).strip()
    language = str(C.col(r, col["language"], "English")).strip()
    certifications = split_list(C.col(r, col["certifications"], ""))
    claims = split_list(C.col(r, col["claims"], ""))
    specs = split_list(C.col(r, col["specs"], ""))
    care = split_list(C.col(r, col["care"], ""))
    packaging = split_list(C.col(r, col["packaging"], ""))
    main_seed = str(C.col(r, col["main_title"], "")).strip()
    sub_seed = str(C.col(r, col["subtitle"], "")).strip()
    title_seed = str(C.col(r, col["title_seed"], "")).strip()
    include_brand = C.parse_bool(C.col(r, col["include_brand"], None), False) if col["include_brand"] else False

    features_raw = []
    if col["key_features"]:
        features_raw += split_list(C.col(r, col["key_features"], ""))
    for i in range(1, 7):
        if col.get(f"feature_{i}") and col[f"feature_{i}"] != col.get("key_features"):
            features_raw += split_list(C.col(r, col[f"feature_{i}"], ""))
    # de-dup features
    seen = set()
    features = []
    for f in features_raw:
        if f.lower() not in seen:
            seen.add(f.lower())
            features.append(f)
    parsed = [parse_feature(f) for f in features]

    kw_list = []
    if args.keywords:
        kh, kr = C.read_table(args.keywords)
        kcol = C.resolve_columns(kh, {"keyword": ["关键词", "keyword", "搜索词", "词"],
                                      "volume": ["搜索量", "search_volume", "volume", "月搜索量"]})
        for x in kr:
            kw = str(C.col(x, kcol["keyword"], "")).strip()
            if kw:
                kw_list.append((kw, C.to_num(C.col(x, kcol["volume"], 0)) if kcol["volume"] else 0))
    if not kw_list:
        if col["keywords"]:
            kw_list = [(k, 0) for k in split_list(C.col(r, col["keywords"], ""))]

    checks = []

    def add_check(severity, check, evidence, fix):
        checks.append({"severity": severity, "check": check, "evidence": evidence, "fix": fix})

    # ---------- title: main title (<=75) + subtitle (<=125) ----------
    # Seeds: main_title + subtitle columns / legacy title column (split) / facts.
    if not main_seed and not sub_seed and title_seed:
        main_seed, sub_seed = split_title_seed(title_seed)
    elif main_seed and not sub_seed and title_seed and title_seed != main_seed:
        _, sub_seed = split_title_seed(title_seed)

    combined_budget = TOTAL_TITLE_LIMIT - len(TITLE_JOINER)

    main_was_long = False
    if main_seed:
        main_title, main_was_long = clean_part(main_seed, brand, include_brand, MAIN_TITLE_LIMIT)
        if not main_title:
            main_seed = ""
    if not main_seed:
        ctx0 = {"product_type": product_type, "audience": audience, "material": material, "size": size,
                "color": color, "pack_count": pack_count, "parsed_features": parsed, "claims": claims}
        main_title = clean_part(build_main_title(ctx0), brand, include_brand, MAIN_TITLE_LIMIT)[0]
        main_was_long = False
    main_title = upper_first(main_title)

    sub_max = min(SUBTITLE_LIMIT, max(0, combined_budget - len(main_title)))
    sub_was_long = False
    if sub_seed:
        subtitle, sub_was_long = clean_part(sub_seed, brand, include_brand, sub_max)
    else:
        ctx1 = {"audience": audience, "material": material, "size": size, "color": color,
                "pack_count": pack_count, "parsed_features": parsed, "claims": claims,
                "specs": specs, "care": care, "packaging": packaging}
        subtitle = clean_part(build_subtitle(ctx1, main_title), brand, include_brand, sub_max)[0]
    subtitle = dedupe_against(main_title, subtitle, 2).strip(" ,;-")
    subtitle = fit_words(subtitle, sub_max)

    if main_was_long:
        add_check("中", "主标题长度", f"原始主标题超过 {MAIN_TITLE_LIMIT} 字符，已截断到 {len(main_title)}",
                  f"人工润色，确保主标题≤{MAIN_TITLE_LIMIT}字符且前置核心词")
    if sub_was_long or (sub_seed and len(sub_seed) > len(subtitle)):
        add_check("中", "副标题长度", f"原始副标题超过 {SUBTITLE_LIMIT} 字符或组合标题超过 {TOTAL_TITLE_LIMIT}，已截断到 {len(subtitle)}",
                  f"人工润色，确保副标题≤{SUBTITLE_LIMIT}字符")
    if len(main_title) > MAIN_TITLE_LIMIT:
        add_check("高", "主标题超长", f"{len(main_title)} 字符 > {MAIN_TITLE_LIMIT}", "压缩主标题，保留核心类目词")
    elif len(main_title) < 25:
        add_check("低", "主标题偏短", f"主标题仅 {len(main_title)} 字符（建议 40–{MAIN_TITLE_LIMIT}）", "补充核心属性/人群/卖点")
    if len(subtitle) > SUBTITLE_LIMIT:
        add_check("高", "副标题超长", f"{len(subtitle)} 字符 > {SUBTITLE_LIMIT}", "压缩副标题")
    if not subtitle:
        add_check("低", "副标题缺失", "未生成副标题（可补充卖点/场景/规格）", "补充副标题：卖点、场景、规格、洗护等事实")

    combined_title = TITLE_JOINER.join(p for p in (main_title, subtitle) if p)
    for label, part in (("主标题", main_title), ("副标题", subtitle)):
        m = PROMO.search(part)
        if m:
            add_check("高", f"{label}促销词", f"{label}包含“{m.group(1)}”", "删除促销/绝对化用语")
    wc = Counter(w.lower().strip(".,!-") for w in combined_title.split() if len(w) > 2)
    rep = {w: c for w, c in wc.items() if c > 2}
    if rep:
        add_check("中", "标题重复词", f"重复>2次: {rep}", "删除重复词，保留一次")

    # ---------- bullets ----------
    # Order: category & fit -> material -> standout feature -> construction/use -> pack/specs/care
    bullets = []
    # 1) category & fit
    b1_head = "Designed for Your Space"
    b1_text = f"{product_type} designed for {audience.lower() if audience else 'everyday use'}." if audience else f"{product_type} made for everyday use."
    if size:
        b1_text += f" Size: {size}."
    if color:
        b1_text += f" Color: {color}."
    bullets.append((b1_head, b1_text))
    # 2) material
    if material:
        bullets.append(("Quality Material", f"Made with {material}.{(' ' + claims[0] + '.') if claims else ''}"))
    elif parsed:
        h, t = parsed[0]
        bullets.append((h, t))
    # 3..5 features
    fi = 0
    while len(bullets) < 5 and fi < len(parsed):
        h, t = parsed[fi]
        bullets.append((h, t))
        fi += 1
    # fill remaining with specs/care/packaging
    if specs:
        bullets.append(("Specifications", "; ".join(specs) + "."))
    if care and len(bullets) < 5:
        bullets.append(("Easy Care", "; ".join(care) + "."))
    if packaging and len(bullets) < 5:
        bullets.append(("What You Get", "; ".join(packaging) + "."))
    while len(bullets) < 5:
        bullets.append((f"Detail {len(bullets) + 1}", f"See product specifications for details of this {product_type}."))
    bullets = bullets[:5]

    bullet_texts = []
    for i, (h, t) in enumerate(bullets, 1):
        text = f"【{h}】{t}"
        # clean repeated punctuation / spaces
        text = re.sub(r"\s+", " ", text).strip()
        if not text.endswith((".", "!", "?")):
            text += "."
        if len(text) > 300:
            add_check("中", f"五点{i}长度", f"{len(text)} 字符（建议 120–300）", "精简句子")
        if len(text) < 80:
            add_check("低", f"五点{i}长度", f"{len(text)} 字符（偏短）", "补充事实细节")
        bullet_texts.append(text)

    # ---------- description ----------
    desc_sentences = [f"{product_type}" + (f" for {audience}." if audience else ".")]
    if material:
        desc_sentences.append(f"Made with {material}.")
    for h, t in parsed:
        desc_sentences.append(f"{t.rstrip('.')}.")
    if specs:
        desc_sentences.append("Specifications: " + "; ".join(specs) + ".")
    if care:
        desc_sentences.append("Care: " + "; ".join(care) + ".")
    if packaging:
        desc_sentences.append("Package includes: " + "; ".join(packaging) + ".")
    description = " ".join(desc_sentences).strip()
    if len(description) < 300:
        add_check("中", "描述长度", f"{len(description)} 字符（建议≥600，至少≥300）", "补充使用场景、尺寸、材质细节（只写事实）")

    # ---------- search terms ----------
    title_l = combined_title.lower()
    exclude_tokens = set()
    if brand:
        exclude_tokens.update(re.findall(r"[a-z0-9]+", brand.lower()))
    for b in args.competitor_brands.split(","):
        if b.strip():
            exclude_tokens.update(re.findall(r"[a-z0-9]+", b.lower()))
    for c in certifications:
        exclude_tokens.update(re.findall(r"[a-z0-9]+", c.lower()))
    candidates = []
    for kw, vol in sorted(kw_list, key=lambda x: -x[1]):
        k = kw.strip().lower()
        if not k or re.match(r"^b0[a-z0-9]{8}$", k):
            continue
        if any(tok in exclude_tokens for tok in re.findall(r"[a-z0-9]+", k)):
            continue
        if all(tok in title_l for tok in re.findall(r"[a-z0-9]+", k)):
            continue
        if k not in candidates:
            candidates.append(k)
    # add feature/type words not already in title
    for extra in [product_type.lower(), material.lower(), color.lower(), size.lower()]:
        if extra and extra not in title_l and extra not in candidates:
            candidates.append(extra)
    st = " ".join(candidates).strip()
    while len(st.encode("utf-8")) > 250 and candidates:
        candidates.pop()
        st = " ".join(candidates).strip()
    if len(st.encode("utf-8")) > 250:
        st = st.encode("utf-8")[:250].decode("utf-8", errors="ignore").strip()
    if not st:
        add_check("低", "Search Terms", "无可用关键词（未提供关键词表或全部已在标题中）", "上传关键词表或补充同义词")
    if len(st.encode("utf-8")) > 250:
        add_check("高", "Search Terms 超长", "超过 250 字节", "删减低优先级词")

    # ---------- compliance ----------
    full_text = " ".join([main_title, subtitle] + bullet_texts + [description, st])
    for pat, reason in PROHIBITED:
        for m in re.finditer(pat, full_text, flags=re.I):
            add_check("高", "敏感/违规词", f"“{m.group(0)}” — {reason}", "删除或提供可证实依据/认证编号")
    if not material:
        add_check("中", "事实缺失", "未提供材质", "补充材质（只写供应商确认的事实）")
    if not size:
        add_check("中", "事实缺失", "未提供尺寸", "补充尺寸/规格")
    if not care:
        add_check("低", "事实缺失", "未提供洗护说明", "补充 care 说明")
    if not features:
        add_check("高", "事实缺失", "未提供任何卖点", "补充 3–5 条有事实依据的卖点")

    # keyword coverage
    def covered(k):
        kl = k.lower()
        mt = kl in main_title.lower()
        st_sub = kl in subtitle.lower()
        return {
            "main_title": mt,
            "subtitle": st_sub,
            "title": mt or st_sub,
            "bullets": any(kl in b.lower() for b in bullet_texts),
            "description": kl in description.lower(),
            "search_terms": kl in st.lower(),
        }
    coverage = []
    for kw, vol in kw_list:
        c = covered(kw)
        coverage.append({"keyword": kw, "volume": vol, **c,
                         "any": any(c[k] for k in ("main_title", "subtitle", "bullets", "description", "search_terms"))})

    result = {
        "sku": sku, "brand": brand, "product_type": product_type, "site": site, "language": language,
        "main_title": main_title, "main_title_len": len(main_title),
        "subtitle": subtitle, "subtitle_len": len(subtitle),
        "title": combined_title, "title_len": len(combined_title),
        "title_limits": {"main_title": MAIN_TITLE_LIMIT, "subtitle": SUBTITLE_LIMIT, "total": TOTAL_TITLE_LIMIT},
        "bullets": bullet_texts,
        "description": description, "description_len": len(description),
        "search_terms": st, "search_terms_bytes": len(st.encode("utf-8")),
        "checks": checks, "keyword_coverage": coverage,
        "facts": {"audience": audience, "material": material, "size": size, "color": color, "pack_count": pack_count,
                  "features": features, "specs": specs, "care": care, "packaging": packaging,
                  "certifications": certifications, "claims": claims,
                  "main_title_seed": main_seed, "subtitle_seed": sub_seed, "title_seed": title_seed},
    }

    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)
    C.write_json(os.path.join(outdir, "listing_draft.json"), result)

    copy_rows = [
        [f"主标题 Main Title（≤{MAIN_TITLE_LIMIT}）", main_title, len(main_title), "字符"],
        [f"副标题 Subtitle（≤{SUBTITLE_LIMIT}）", subtitle, len(subtitle), "字符"],
        [f"完整标题（主{TITLE_JOINER}副，≤{TOTAL_TITLE_LIMIT}）", combined_title, len(combined_title), "字符"],
        ["五点 1", bullet_texts[0], len(bullet_texts[0]), "字符"],
        ["五点 2", bullet_texts[1], len(bullet_texts[1]), "字符"],
        ["五点 3", bullet_texts[2], len(bullet_texts[2]), "字符"],
        ["五点 4", bullet_texts[3], len(bullet_texts[3]), "字符"],
        ["五点 5", bullet_texts[4], len(bullet_texts[4]), "字符"],
        ["描述 Description", description, len(description), "字符"],
        ["搜索词 Search Terms", st, len(st.encode("utf-8")), "字节"],
    ]
    cov_rows = [[c["keyword"], int(c["volume"]), "是" if c["main_title"] else "", "是" if c["subtitle"] else "",
                 "是" if c["bullets"] else "", "是" if c["description"] else "",
                 "是" if c["search_terms"] else "", "是" if c["any"] else ""] for c in coverage]
    chk_rows = [[c["severity"], c["check"], c["evidence"], c["fix"]] for c in checks]
    sheets = [
        {"name": "01-Listing文案", "headers": ["字段", "内容", "长度", "单位"], "rows": copy_rows,
         "widths": [26, 100, 8, 6]},
        {"name": "02-关键词覆盖", "headers": ["关键词", "搜索量", "主标题", "副标题", "五点", "描述", "Search Terms", "已覆盖"],
         "rows": cov_rows, "formats": {2: C.FMT_INT}},
        {"name": "03-合规检查", "headers": ["级别", "检查项", "证据", "修改建议"], "rows": chk_rows, "widths": [7, 16, 60, 40]},
        {"name": "04-事实清单", "headers": ["字段", "值"], "rows": [
            ["SKU", sku], ["品牌", brand], ["产品类型", product_type], ["站点", site], ["语言", language],
            ["人群", audience], ["材质", material], ["尺寸", size], ["颜色", color], ["包装数", pack_count],
            ["卖点", "; ".join(features)], ["规格", "; ".join(specs)], ["洗护", "; ".join(care)],
            ["包装清单", "; ".join(packaging)], ["认证", "; ".join(certifications)], ["可宣传卖点", "; ".join(claims)],
            ["主标题输入", main_seed], ["副标题输入", sub_seed], ["标题草稿输入", title_seed],
        ]},
    ]
    C.write_excel(os.path.join(outdir, "listing_draft.xlsx"), sheets, title=f"Listing 文案草稿 · {sku}")

    lines = [f"# Listing 文案草稿 · {sku}", "",
             f"**主标题**（{len(main_title)}/{MAIN_TITLE_LIMIT} 字符）：{main_title}", "",
             f"**副标题**（{len(subtitle)}/{SUBTITLE_LIMIT} 字符）：{subtitle}", "",
             f"**完整标题**（{len(combined_title)} 字符，主标题{TITLE_JOINER}副标题）：{combined_title}", "",
             "**五点**："]
    for i, b in enumerate(bullet_texts, 1):
        lines.append(f"{i}. {b}")
    lines += ["", f"**描述**（{len(description)} 字符）：", description, "",
              f"**Search Terms**（{len(st.encode('utf-8'))} 字节）：{st}", ""]
    if checks:
        lines += ["## 合规/质量检查", ""] + [f"- [{c['severity']}] {c['check']}：{c['evidence']} → {c['fix']}" for c in checks]
    lines += ["", "> 这是基于你提供事实的草稿，未补造任何功能/认证。上传前请人工确认事实、品牌词与合规。"]
    C.write_text(os.path.join(outdir, "listing_draft.md"), "\n".join(lines))

    print(f"SKU {sku}: main title {len(main_title)}/{MAIN_TITLE_LIMIT} chars, subtitle {len(subtitle)}/{SUBTITLE_LIMIT} chars, "
          f"{len(bullet_texts)} bullets, desc {len(description)} chars, search terms {len(st.encode('utf-8'))} bytes, checks {len(checks)}")
    for c in checks:
        print(f"  [{c['severity']}] {c['check']}: {c['evidence']}")
    print("Wrote:", os.path.join(outdir, "listing_draft.xlsx"), "| listing_draft.md | listing_draft.json")


if __name__ == "__main__":
    main()
