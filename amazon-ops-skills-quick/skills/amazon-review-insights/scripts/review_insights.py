#!/usr/bin/env python3
"""Review / VOC insights from an Amazon review export.

Usage:
    python3 review_insights.py --input reviews.csv --outdir out
    python3 review_insights.py --input reviews.xlsx --returns returns.csv --outdir out
    python3 review_insights.py --input reviews.csv --inspect

Outputs:
    review_insights.xlsx, review_insights.json, review_insights_report.md
"""

import argparse
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "asin": ["asin", "ASIN", "产品ASIN", "父ASIN"],
    "sku": ["sku", "msku", "seller_sku", "SKU", "MSKU"],
    "review_id": ["review_id", "review id", "评论id", "评论ID", "id"],
    "rating": ["rating", "星级", "评分", "rating_stars", "star", "stars", "星级评分"],
    "title": ["title", "标题", "review_title", "评论标题"],
    "body": ["body", "review_body", "正文", "评论内容", "content", "评论", "review"],
    "date": ["date", "评论日期", "日期", "review_date", "time", "评论时间"],
    "verified": ["verified", "verified_purchase", "是否验证购买", "已验证", "vp"],
    "variant": ["variant", "变体", "规格", "color", "size", "颜色", "尺寸"],
    "helpful": ["helpful_votes", "有用", "helpful", "点赞", "helpful_count"],
    "language": ["language", "语言"],
}

RETURN_ALIASES = {
    "asin": ["asin", "ASIN", "产品ASIN"],
    "sku": ["sku", "msku", "seller_sku", "SKU"],
    "reason": ["reason", "退货原因", "return_reason", "原因", "return reason"],
    "quantity": ["quantity", "数量", "qty", "退货数量"],
    "refund": ["refund", "退款金额", "refund_amount", "金额", "amount"],
    "date": ["date", "日期", "return_date", "退货日期"],
}

THEMES = {
    "质量/做工": r"\b(quality|cheap|cheaply|flimsy|durable|sturdy|well made|well-made|broke|broken|tear|torn|rip|ripped|defect|defective|fall apart|falls apart)\b|质量|做工|劣质|便宜|耐用|结实|坏了|破了|撕裂|瑕疵",
    "尺寸/贴合": r"\b(size|sizes|fit|fits|fitting|too small|too large|too big|too short|too long|true to size|wrong size|dimensions|measurement)\b|尺寸|大小|太小|太大|太长|太短|不合|偏短|偏长",
    "颜色/色差": r"\b(color|colour|fade|faded|bleach|different than picture|as pictured|as described|shade|off.?white)\b|颜色|色差|褪色|掉色|发黄|和图片|与图片|偏色",
    "材质/手感": r"\b(material|fabric|soft|thin|thick|linen|cotton|polyester|scratchy|itchy|rough|texture|waffle|lightweight|heavyweight)\b|材质|面料|柔软|偏薄|太薄|偏厚|棉|麻|粗糙|扎皮肤|手感|纹理",
    "安装/挂钩": r"\b(install|installed|installation|hang|hanging|hooks|rings|easy to hang|instructions|hard to install|rod)\b|安装|挂钩|难装|说明书|浴帘杆|挂环",
    "清洁/防霉": r"\b(wash|washable|washed|clean|cleaning|machine wash|stain|mold|mildew|smell|odor|odour|dirty)\b|清洗|机洗|清洁|发霉|霉斑|味道|异味|脏|污渍",
    "包装/物流": r"\b(package|packaging|shipping|shipped|arrived|delivery|damaged|dent|missing|box)\b|包装|物流|快递|到货|破损|压坏|缺件|盒子",
    "价格/价值": r"\b(price|value|worth|expensive|overpriced|affordable|money)\b|价格|性价比|值得|太贵|偏贵|便宜",
    "外观/好看": r"\b(beautiful|pretty|love|elegant|gorgeous|looks|look|nice|stylish|aesthetic|chic)\b|好看|漂亮|喜欢|优雅|颜值|美观|高级",
    "功能/防水": r"\b(waterproof|water resistant|leak|leaks|steam|light blocking|wrinkle|wrinkled|absorbent|quick dry)\b|防水|漏水|透光|遮光|皱|速干|吸水",
    "服务/售后": r"\b(seller|service|customer service|return|refund|replacement|exchange|communication)\b|客服|售后|退货|退款|换货|沟通",
    "发错/缺件": r"\b(wrong item|wrong color|wrong size|missing parts|not as described|different from)\b|发错|少件|缺件|与描述不符|货不对板",
}

STOPWORDS = set("""the a an and or but if then this that these those it its is are was were be been being to of in on for with
without from by at as so very too much more most really just very i my me we our you your they their he she his her
not no yes do does did have has had will would can could should would there here when what which who how all any both
each few other some such only own same than also into over under again further once during before after above below
between out off up down about""".split())

PRAISE_WORDS = set("love loves loved beautiful pretty great good nice soft easy perfect recommend happy gorgeous elegant nice".split())
NEG_WORDS = set("bad poor cheap broke broken torn damaged disappointed disappointed terrible worst hate returned return waste flimsy thin rough".split())


def parse_rating(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    val = float(m.group(1))
    return val


def detect_themes(text):
    return [name for name, pat in THEMES.items() if re.search(pat, text, flags=re.I)]


def analyze_reviews(rows, headers, args):
    col = C.resolve_columns(headers, ALIASES)
    reviews = []
    for i, r in enumerate(rows, start=2):
        title = str(C.col(r, col["title"], "")).strip()
        body = str(C.col(r, col["body"], "")).strip()
        if not title and not body:
            continue
        rating = parse_rating(C.col(r, col["rating"], None))
        if rating is None:
            rating = 0.0
        rating = max(0.0, min(5.0, rating))
        text = f"{title} {body}"
        date = C.parse_date(C.col(r, col["date"], None))
        helpful = int(C.to_num(C.col(r, col["helpful"], 0))) if col["helpful"] else 0
        verified = C.parse_bool(C.col(r, col["verified"], None), False) if col["verified"] else None
        themes = detect_themes(text)
        reviews.append({
            "row": i,
            "asin": str(C.col(r, col["asin"], "")).strip(),
            "sku": str(C.col(r, col["sku"], "")).strip(),
            "review_id": str(C.col(r, col["review_id"], "")).strip(),
            "rating": rating,
            "title": title,
            "body": body,
            "date": date.isoformat() if date else "",
            "verified": verified,
            "variant": str(C.col(r, col["variant"], "")).strip(),
            "helpful": helpful,
            "themes": themes,
            "word_count": len(text.split()),
        })

    n = len(reviews)
    neg = [x for x in reviews if 0 < x["rating"] <= 2]
    neu = [x for x in reviews if 2 < x["rating"] < 4]
    pos = [x for x in reviews if x["rating"] >= 4]
    rated = [x for x in reviews if x["rating"] > 0]
    avg_rating = sum(x["rating"] for x in rated) / len(rated) if rated else None
    dist = Counter(int(round(x["rating"])) for x in rated)

    # theme stats
    def theme_stats(subset, total):
        stats = []
        for name in THEMES:
            hits = [x for x in subset if name in x["themes"]]
            if not hits:
                continue
            hits_sorted = sorted(hits, key=lambda x: (-x["helpful"], -x["word_count"]))
            quotes = [((h["title"] + " — " + h["body"]).strip(" —"))[:160] for h in hits_sorted[:3]]
            stats.append({
                "theme": name, "mentions": len(hits),
                "share": len(hits) / total if total else 0,
                "avg_rating": sum(h["rating"] for h in hits) / len(hits),
                "quotes": quotes,
            })
        stats.sort(key=lambda x: -x["mentions"])
        return stats

    neg_themes = theme_stats(neg, len(neg)) if neg else []
    pos_themes = theme_stats(pos, len(pos)) if pos else []

    # n-grams from negative reviews
    def ngrams(texts, n=2):
        cnt = Counter()
        for t in texts:
            words = [w for w in re.findall(r"[a-zA-Z']+", t.lower()) if w not in STOPWORDS and len(w) > 2]
            for i in range(len(words) - n + 1):
                g = " ".join(words[i:i + n])
                cnt[g] += 1
        return cnt

    neg_texts = [f"{x['title']} {x['body']}" for x in neg]
    bigrams = ngrams(neg_texts, 2).most_common(15)
    trigrams = ngrams(neg_texts, 3).most_common(10)

    # rating trend
    dates = sorted([x["date"] for x in reviews if x["date"]])
    trend = {}
    if dates and rated:
        from datetime import date
        try:
            latest = date.fromisoformat(dates[-1])
            recent_cut = (latest - __import__("datetime").timedelta(days=90)).isoformat()
            recent = [x for x in rated if x["date"] >= recent_cut]
            older = [x for x in rated if x["date"] < recent_cut]
            if recent and older:
                trend = {
                    "recent_90d_avg": sum(x["rating"] for x in recent) / len(recent),
                    "recent_90d_count": len(recent),
                    "older_avg": sum(x["rating"] for x in older) / len(older),
                    "older_count": len(older),
                }
        except Exception:
            trend = {}

    summary = {
        "review_count": n, "rated_count": len(rated),
        "avg_rating": avg_rating,
        "negative_count": len(neg), "negative_rate": len(neg) / len(rated) if rated else None,
        "neutral_count": len(neu), "positive_count": len(pos),
        "positive_rate": len(pos) / len(rated) if rated else None,
        "rating_distribution": {str(k): dist.get(k, 0) for k in (1, 2, 3, 4, 5)},
        "verified_share": (sum(1 for x in reviews if x["verified"]) / sum(1 for x in reviews if x["verified"] is not None)) if any(x["verified"] is not None for x in reviews) else None,
        "date_range": [dates[0], dates[-1]] if dates else None,
        "trend": trend,
        "asin_count": len({x["asin"] for x in reviews if x["asin"]}),
    }
    return reviews, summary, neg_themes, pos_themes, bigrams, trigrams


def analyze_returns(path):
    headers, rows = C.read_table(path)
    col = C.resolve_columns(headers, RETURN_ALIASES)
    groups = defaultdict(lambda: {"qty": 0.0, "refund": 0.0, "orders": 0})
    for r in rows:
        reason = str(C.col(r, col["reason"], "未填写")).strip() or "未填写"
        qty = C.to_num(C.col(r, col["quantity"], 0)) if col["quantity"] else 1
        refund = C.to_num(C.col(r, col["refund"], 0)) if col["refund"] else 0
        g = groups[reason]
        g["qty"] += qty
        g["refund"] += refund
        g["orders"] += 1
    total_qty = sum(g["qty"] for g in groups.values())
    total_refund = sum(g["refund"] for g in groups.values())
    out = []
    for reason, g in sorted(groups.items(), key=lambda x: -x[1]["refund"]):
        out.append({"reason": reason, "records": g["orders"], "qty": g["qty"],
                    "qty_share": g["qty"] / total_qty if total_qty else 0,
                    "refund": round(g["refund"], 2),
                    "refund_share": g["refund"] / total_refund if total_refund else 0})
    return out, {"total_records": sum(g["orders"] for g in groups.values()), "total_qty": total_qty,
                 "total_refund": round(total_refund, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--returns", default="")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, rows = C.read_table(args.input)
    if args.inspect:
        print("REVIEW HEADERS:", headers)
        for k, v in C.resolve_columns(headers, ALIASES).items():
            print(f"  {k:12s} -> {v}")
        if args.returns:
            rh, _ = C.read_table(args.returns)
            print("RETURN HEADERS:", rh)
            for k, v in C.resolve_columns(rh, RETURN_ALIASES).items():
                print(f"  {k:12s} -> {v}")
        return

    reviews, summary, neg_themes, pos_themes, bigrams, trigrams = analyze_reviews(rows, headers, args)
    if not reviews:
        raise SystemExit("No reviews found. Check --inspect and the rating/body columns.")
    returns, return_summary = ([], {})
    if args.returns:
        returns, return_summary = analyze_returns(args.returns)

    os.makedirs(args.outdir, exist_ok=True)
    result = {
        "summary": summary, "negative_themes": neg_themes, "positive_themes": pos_themes,
        "negative_bigrams": bigrams, "negative_trigrams": trigrams,
        "returns": returns, "return_summary": return_summary,
        "reviews": [{k: v for k, v in r.items() if k != "themes"} | {"themes": r["themes"]} for r in reviews],
    }
    C.write_json(os.path.join(args.outdir, "review_insights.json"), result)

    # Excel
    overview_rows = [
        ["评论总数", summary["review_count"], ""],
        ["有星级评论数", summary["rated_count"], ""],
        ["平均星级", round(summary["avg_rating"], 2) if summary["avg_rating"] else None, ""],
        ["差评数（1–2 星）", summary["negative_count"], f"差评率 {C.fmt_pct(summary['negative_rate'])}"],
        ["好评数（4–5 星）", summary["positive_count"], f"好评率 {C.fmt_pct(summary['positive_rate'])}"],
        ["中评数（3 星）", summary["neutral_count"], ""],
        ["Verified 占比", summary["verified_share"], ""],
        ["日期范围", " ~ ".join(summary["date_range"]) if summary["date_range"] else "", ""],
        ["近 90 天均分", summary["trend"].get("recent_90d_avg") if summary["trend"] else None,
         f"样本 {summary['trend'].get('recent_90d_count')} 条" if summary["trend"] else ""],
        ["更早均分", summary["trend"].get("older_avg") if summary["trend"] else None,
         f"样本 {summary['trend'].get('older_count')} 条" if summary["trend"] else ""],
    ]
    dist_rows = [[f"{k} 星", summary["rating_distribution"][str(k)],
                  summary["rating_distribution"][str(k)] / summary["rated_count"] if summary["rated_count"] else 0]
                 for k in (5, 4, 3, 2, 1)]
    neg_rows = [[t["theme"], t["mentions"], t["share"], round(t["avg_rating"], 2), " | ".join(t["quotes"])] for t in neg_themes]
    pos_rows = [[t["theme"], t["mentions"], t["share"], round(t["avg_rating"], 2), " | ".join(t["quotes"])] for t in pos_themes]
    ret_rows = [[r["reason"], r["records"], r["qty"], r["qty_share"], r["refund"], r["refund_share"]] for r in returns]
    raw_rows = [[r["rating"], r["date"], r["asin"], r["sku"], r["verified"], r["variant"], r["title"], r["body"][:300],
                 ", ".join(r["themes"])] for r in reviews]

    sheets = [
        {"name": "01-总览", "headers": ["指标", "数值", "说明"], "rows": overview_rows,
         "formats": {2: C.FMT_1}, "widths": [24, 20, 40]},
        {"name": "02-星级分布", "headers": ["星级", "评论数", "占比"], "rows": dist_rows,
         "formats": {2: C.FMT_INT, 3: C.FMT_PCT}},
        {"name": "03-差评痛点TOP", "headers": ["痛点主题", "提及数", "占差评比例", "平均星级", "典型原话"],
         "rows": neg_rows, "formats": {2: C.FMT_INT, 3: C.FMT_PCT, 4: C.FMT_2}, "widths": [16, 9, 12, 9, 90]},
        {"name": "04-好评卖点TOP", "headers": ["卖点主题", "提及数", "占好评比例", "平均星级", "典型原话"],
         "rows": pos_rows, "formats": {2: C.FMT_INT, 3: C.FMT_PCT, 4: C.FMT_2}, "widths": [16, 9, 12, 9, 90]},
        {"name": "05-退货原因", "headers": ["退货原因", "记录数", "退货数量", "数量占比", "退款金额", "金额占比"],
         "rows": ret_rows, "formats": {2: C.FMT_INT, 3: C.FMT_INT, 4: C.FMT_PCT, 5: C.FMT_MONEY, 6: C.FMT_PCT}},
        {"name": "06-差评高频词", "headers": ["类型", "词组", "出现次数"],
         "rows": [["2-gram", g, c] for g, c in bigrams] + [["3-gram", g, c] for g, c in trigrams], "formats": {3: C.FMT_INT}},
        {"name": "07-原始评论", "headers": ["星级", "日期", "ASIN", "SKU", "Verified", "变体", "标题", "正文", "命中主题"],
         "rows": raw_rows, "widths": [6, 12, 12, 12, 9, 14, 40, 80, 24]},
    ]
    C.write_excel(os.path.join(args.outdir, "review_insights.xlsx"), sheets, title="Review / VOC 洞察")

    # Markdown boss brief
    lines = ["# Review 评论洞察简报（老板版）", "",
             f"- 评论样本：{summary['review_count']} 条（有星级 {summary['rated_count']} 条）",
             f"- 平均星级：{summary['avg_rating']:.2f}" if summary["avg_rating"] else "- 平均星级：—",
             f"- 差评率（1–2 星）：{C.fmt_pct(summary['negative_rate'])}；好评率（4–5 星）：{C.fmt_pct(summary['positive_rate'])}",
             ""]
    lines += ["## 差评痛点 Top 3", ""]
    for t in neg_themes[:3]:
        lines.append(f"- **{t['theme']}**：{t['mentions']} 次，占差评 {C.fmt_pct(t['share'])}。例：{t['quotes'][0] if t['quotes'] else ''}")
    lines += ["", "## 好评卖点 Top 3", ""]
    for t in pos_themes[:3]:
        lines.append(f"- **{t['theme']}**：{t['mentions']} 次，占好评 {C.fmt_pct(t['share'])}。例：{t['quotes'][0] if t['quotes'] else ''}")
    if returns:
        lines += ["", "## 退货原因 Top 3", ""]
        for r in returns[:3]:
            lines.append(f"- **{r['reason']}**：{r['records']} 条记录，退款占 {C.fmt_pct(r['refund_share'])}")
    lines += ["", "## 建议动作（按优先级）", "",
              "1. **产品/供应链**：优先解决差评 Top 1 的根因（见 03-差评痛点TOP 原话）。",
              "2. **Listing/图片**：把好评 Top 2–3 的卖点写进五点与 A+；用差评痛点做对比图/尺寸图。",
              "3. **广告关键词**：把好评卖点词加入关键词库；把差评提到的失败场景词列为观察/否词候选。",
              "4. **售后**：退货原因 Top 1 对应页面说明或包装改进。",
              "", "> 主题为规则词频统计，原话抽样仅供定位，不代替逐条阅读。"]
    C.write_text(os.path.join(args.outdir, "review_insights_report.md"), "\n".join(lines))

    print(f"Reviews: {summary['review_count']}  Avg rating: {summary['avg_rating']:.2f}" if summary["avg_rating"] else f"Reviews: {summary['review_count']}")
    print(f"Negative: {summary['negative_count']} ({C.fmt_pct(summary['negative_rate'])})  Positive: {summary['positive_count']}")
    print("Top negative themes:", [(t["theme"], t["mentions"]) for t in neg_themes[:5]])
    print("Top positive themes:", [(t["theme"], t["mentions"]) for t in pos_themes[:5]])
    if returns:
        print("Return reasons:", [(r["reason"], r["records"]) for r in returns[:5]])
    print("Wrote:", os.path.join(args.outdir, "review_insights.xlsx"), "| review_insights_report.md | review_insights.json")


if __name__ == "__main__":
    main()
