#!/usr/bin/env python3
"""Analyze an Amazon Sponsored Products search term report.

Usage:
    python3 analyze_search_terms.py --input report.xlsx --outdir out
    python3 analyze_search_terms.py --input report.csv --outdir out --target-acos 0.20

Outputs:
    <outdir>/analysis.json          all computed tables, machine-readable
    <outdir>/search_term_analysis.xlsx  human-readable workbook

The script only computes metrics and screens candidates. It does NOT decide
intent, wording, or final bids — the agent reviews the candidates and writes
the report/action workbook.
"""

import argparse
import csv
import difflib
import json
import os
import re
import unicodedata
from collections import defaultdict
from datetime import datetime

try:
    if os.environ.get("AMAZON_OPS_FORCE_XLSX_LITE") == "1":
        raise ImportError("xlsx_lite forced by AMAZON_OPS_FORCE_XLSX_LITE")
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.formatting.rule import ColorScaleRule
except ImportError:  # pragma: no cover - pure-stdlib fallback (e.g. Amazon Quick sandbox)
    import xlsx_lite as openpyxl
    from xlsx_lite import Font, PatternFill, Alignment, Border, Side, ColorScaleRule, get_column_letter


# ---------------------------------------------------------------------------
# column mapping (Chinese Amazon exports + English equivalents)
# ---------------------------------------------------------------------------
ALIASES = {
    "start": ["开始日期", "Start Date", "开始时间", "起始日期"],
    "end": ["结束日期", "End Date", "结束时间", "截止日期"],
    "portfolio": ["广告组合名称", "Portfolio Name", "广告组合"],
    "currency": ["货币", "Currency"],
    "campaign": ["广告活动名称", "Campaign Name", "广告活动", "活动名称", "活动", "campaign", "campaign_name"],
    "ad_group": ["广告组名称", "Ad Group Name", "广告组", "ad_group", "adgroup", "ad group"],
    "country": ["国家/地区", "Country"],
    "targeting": ["投放", "Targeting", "关键词", "投放词", "targeting", "target", "keyword"],
    "match": ["匹配类型", "Match Type", "匹配方式", "match", "match_type"],
    "term": ["客户搜索词", "Customer Search Term", "搜索词", "search term", "search_term", "query"],
    "imp": ["展示量", "Impressions", "曝光量", "曝光", "展示次数", "imp", "impression"],
    "clk": ["点击量", "Clicks", "点击", "点击次数", "clk", "click"],
    "ctr": ["点击率 (CTR)", "CTR", "Click-Through Rate", "点击率", "点击率(CTR)"],
    "cpc": ["单次点击成本 (CPC)", "CPC", "Cost Per Click", "单次点击成本", "单次点击成本(CPC)"],
    "spend": ["花费", "Spend", "广告花费", "广告费", "广告支出", "cost", "广告总花费"],
    "sales": ["7天总销售额", "7 Day Total Sales", "Total Sales", "销售额", "广告销售额", "7天销售额", "7天广告销售额"],
    "acos": ["广告投入产出比 (ACOS) 总计", "Total ACOS", "ACOS", "ACOS 总计"],
    "roas": ["总广告投资回报率 (ROAS)", "Total ROAS", "ROAS", "总 ROAS"],
    "ord": ["7天总订单数(#)", "7 Day Total Orders (#)", "Total Orders", "订单量", "订单数", "7天总订单数", "orders", "order"],
    "units": ["7天总销售量(#)", "7 Day Total Units (#)", "Total Units", "销量", "销售量", "7天总销售量", "units"],
    "cvr": ["7天的转化率", "7 Day Conversion Rate", "Conversion Rate", "转化率", "cvr"],
    "sku_units": ["7天内广告SKU销售量(#)", "7 Day Advertised SKU Units (#)", "广告SKU销售量"],
    "other_units": ["7天内其他SKU销售量(#)", "7 Day Other SKU Units (#)", "其他SKU销售量"],
    "sku_sales": ["7天内广告SKU销售额", "7 Day Advertised SKU Sales", "广告SKU销售额"],
    "other_sales": ["7天内其他SKU销售额", "7 Day Other SKU Sales", "其他SKU销售额"],
}

NUMERIC = ["imp", "clk", "spend", "sales", "ord", "units", "sku_sales", "other_sales", "sku_units", "other_units"]


def norm_header(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def _nkey(value):
    s = unicodedata.normalize("NFKC", str(value or "")).lower()
    return re.sub(r"[\s_\-–—（）()【】\[\]：:/\\|,，.。;；'\"“”‘’·•]+", "", s)


def _words(value):
    s = unicodedata.normalize("NFKC", str(value or "")).lower()
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", s)


def _stem_token(tok):
    if tok.isascii() and tok.isalpha() and len(tok) > 3:
        if tok.endswith("ies") and len(tok) > 4:
            return tok[:-3] + "y"
        if tok.endswith(("ches", "shes", "xes", "zes", "ses")):
            return tok[:-2]
        if tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
            return tok[:-1]
    return tok


def _stem_key(norm):
    return "".join(_stem_token(t) for t in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", norm))


def header_score(header, alias):
    """Fuzzy score 0-100 between a header cell and one alias."""
    hn, an = _nkey(header), _nkey(alias)
    if not hn or not an:
        return 0.0
    if hn == an:
        return 100.0 - min(2.0, len(hn) * 0.05)
    hs, as_ = _stem_key(hn), _stem_key(an)
    if hs == as_:
        return 96.0 - min(2.0, len(hs) * 0.05)
    sa = {_stem_token(x) for x in _words(header) if len(x) > 1}
    sb = {_stem_token(x) for x in _words(alias) if len(x) > 1}
    best = 0.0
    if sa and sb and (sa <= sb or sb <= sa):
        shorter, longer = (hn, an) if len(hn) <= len(an) else (an, hn)
        cjk = len(re.findall(r"[\u3400-\u9fff]", shorter))
        min_len = 2 if cjk >= 2 else 3
        ratio = len(shorter) / max(1, len(longer))
        if len(shorter) >= min_len and ratio >= 0.30:
            best = max(best, min(80.0 + 12.0 * ratio + 4.0, 95.0))
    if hn in an or an in hn:
        shorter, longer = (hn, an) if len(hn) <= len(an) else (an, hn)
        cjk = len(re.findall(r"[\u3400-\u9fff]", shorter))
        min_len = 2 if cjk >= 2 else 3
        ratio = len(shorter) / max(1, len(longer))
        if len(shorter) >= min_len and ratio >= 0.45:
            best = max(best, min(80.0 + 12.0 * ratio, 95.0))
    if min(len(hs), len(as_)) >= 2:
        ratio = difflib.SequenceMatcher(None, hs, as_).ratio()
        if ratio >= 0.72 and (min(len(hs), len(as_)) >= 3 or ratio >= 0.85):
            best = max(best, 60.0 + 26.0 * ratio)
    return best


def find_header(rows):
    """Return (header_row_index, {key: col_index}) for the first row that
    contains a search-term header (fuzzy + one-to-one column assignment)."""
    for i, row in enumerate(rows[:50]):
        cells = [str(c) if c is not None else "" for c in row]
        if not any(c.strip() for c in cells):
            continue
        candidates = []
        for ki, (key, aliases) in enumerate(ALIASES.items()):
            for j, cell in enumerate(cells):
                if not cell.strip():
                    continue
                for alias in aliases:
                    s = header_score(cell, alias)
                    if s >= 72.0:
                        candidates.append((s, len(_nkey(cell)), ki, j, key))
        candidates.sort(key=lambda x: (-x[0], x[1], x[2], x[3]))
        mapping = {}
        used_cols = set()
        for s, _, _, j, key in candidates:
            if key in mapping or j in used_cols:
                continue
            mapping[key] = j
            used_cols.add(j)
        if "term" in mapping and ("campaign" in mapping or "spend" in mapping):
            return i, mapping
    raise SystemExit("Could not find a search term header row in the first 50 rows.")


def to_num(value):
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("$", "").replace("￥", "")
    if s in ("", "-", "—", "N/A", "n/a"):
        return 0.0
    if s.endswith("%"):
        try:
            return float(s[:-1]) / 100.0
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def load_rows(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".csv", ".tsv"):
        delimiter = "\t" if ext == ".tsv" else ","
        last_error = None
        for enc in ("utf-8-sig", "gb18030", "utf-16"):
            try:
                with open(path, "r", encoding=enc, newline="") as fh:
                    return [tuple(r) for r in csv.reader(fh, delimiter=delimiter)]
            except (UnicodeDecodeError, UnicodeError) as exc:
                last_error = exc
        raise SystemExit(f"Could not decode CSV: {last_error}")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    return [tuple(r) for r in ws.iter_rows(values_only=True)]


def blank():
    return dict(imp=0.0, clk=0.0, spend=0.0, sales=0.0, ord=0.0, units=0.0,
                sku=0.0, other=0.0, n=0)


def add(acc, row, c):
    acc["imp"] += to_num(row[c["imp"]]) if "imp" in c else 0
    acc["clk"] += to_num(row[c["clk"]]) if "clk" in c else 0
    acc["spend"] += to_num(row[c["spend"]]) if "spend" in c else 0
    acc["sales"] += to_num(row[c["sales"]]) if "sales" in c else 0
    acc["ord"] += to_num(row[c["ord"]]) if "ord" in c else 0
    acc["units"] += to_num(row[c["units"]]) if "units" in c else 0
    acc["sku"] += to_num(row[c["sku_sales"]]) if "sku_sales" in c else 0
    acc["other"] += to_num(row[c["other_sales"]]) if "other_sales" in c else 0
    acc["n"] += 1


def finish(acc):
    acc["ctr"] = acc["clk"] / acc["imp"] if acc["imp"] else 0
    acc["cpc"] = acc["spend"] / acc["clk"] if acc["clk"] else 0
    acc["cvr"] = acc["ord"] / acc["clk"] if acc["clk"] else 0
    acc["acos"] = acc["spend"] / acc["sales"] if acc["sales"] else None
    acc["roas"] = acc["sales"] / acc["spend"] if acc["spend"] else 0
    acc["aov"] = acc["sales"] / acc["ord"] if acc["ord"] else 0
    acc["sku_acos"] = acc["spend"] / acc["sku"] if acc["sku"] else None
    acc["other_share"] = acc["other"] / acc["sales"] if acc["sales"] else 0
    return acc


def mtype(targeting, match):
    m = str(match or "").strip()
    t = str(targeting or "").strip()
    if m in ("", "-", "—"):
        return "ASIN_PRODUCT" if t.lower().startswith("asin=") else "AUTO"
    return m.upper()


ASIN_RE = re.compile(r"^b0[a-z0-9]{8}$")

INTENT_HINTS = {
    "liner": r"liner",
    "hotel": r"hotel|\bspa\b|resort",
    "clear_sheer": r"\b(clear|sheer)\b",
    "accessory": r"\b(hook|hooks|ring|rings|rod|rail)\b",
    "decor": r"\b(decor|decoration|accents)\b",
    "other_color": r"\b(grey|gray|black|yellow|blue|pink|red|purple|brown|orange)\b",
    "set": r"\bset\b",
}


def intent_hints(term):
    return [name for name, pat in INTENT_HINTS.items() if re.search(pat, term)]


SEMANTIC = {
    "waffle": r"waffle",
    "green": r"\b(green|sage|emerald|olive|mint)\b",
    "white_neutrals": r"\b(white|ivory|cream|beige|taupe|off.?white|greige)\b",
    "fabric_material": r"\b(fabric|cloth|cotton|linen|polyester|woven|textured)\b",
    "size_length": r'(\d{2,3}\s*(x|inch|in\b|")|\d{2,3}\s*x\s*\d{2,3}|extra long|\blong\b)',
    "liner": r"liner",
    "hooks_rod": r"\b(hook|hooks|ring|rings|rod|rail)\b",
    "waterproof": r"waterproof|water resistant|water-resistant",
    "hotel_spa": r"hotel|\bspa\b|resort",
    "boho_luxury": r"boho|luxury|designer|elegant|modern|farmhouse",
    "clear_sheer": r"\b(clear|sheer)\b",
    "set": r"\bset\b",
}


def analyze(rows, c, target_acos):
    data = rows[c["__data_start"]:]
    totals = blank()
    for r in data:
        add(totals, r, c)
    totals = finish(totals)

    campaign = defaultdict(blank)
    adgroup = defaultdict(blank)
    match = defaultdict(blank)
    term = defaultdict(blank)
    term_camps = defaultdict(set)
    kw = defaultdict(blank)
    asin_target = defaultdict(blank)

    for r in data:
        add(campaign[str(r[c["campaign"]]) if "campaign" in c else ""], r, c)
        key_ag = (str(r[c["campaign"]]) if "campaign" in c else "",
                  str(r[c["ad_group"]]) if "ad_group" in c else "")
        add(adgroup[key_ag], r, c)
        mt = mtype(r[c["targeting"]] if "targeting" in c else "",
                   r[c["match"]] if "match" in c else "")
        add(match[mt], r, c)
        t = str(r[c["term"]]).strip().lower() if "term" in c else ""
        add(term[t], r, c)
        if "campaign" in c:
            term_camps[t].add(str(r[c["campaign"]]))
        if "targeting" in c:
            add(kw[(str(r[c["campaign"]]) if "campaign" in c else "",
                    str(r[c["targeting"]]),
                    str(r[c["match"]]) if "match" in c else "")], r, c)
            if str(r[c["targeting"]]).lower().startswith("asin="):
                asin_target[str(r[c["targeting"]]).lower()] = asin_target.get(str(r[c["targeting"]]).lower(), blank())
                add(asin_target[str(r[c["targeting"]]).lower()], r, c)

    campaign = {k: finish(v) for k, v in campaign.items()}
    adgroup = {k: finish(v) for k, v in adgroup.items()}
    match = {k: finish(v) for k, v in match.items()}
    term = {k: finish(v) for k, v in term.items()}
    kw = {k: finish(v) for k, v in kw.items()}
    asin_target = {k: finish(v) for k, v in asin_target.items()}

    # semantic groups
    semantic = []
    for name, pat in SEMANTIC.items():
        rx = re.compile(pat)
        sel = [v for k, v in term.items() if rx.search(k)]
        acc = blank()
        for v in sel:
            for f in ("imp", "clk", "spend", "sales", "ord", "units", "sku", "other"):
                acc[f] += v[f]
            acc["n"] += 1
        acc = finish(acc)
        semantic.append({"group": name, **acc})

    # ACOS buckets
    buckets = defaultdict(lambda: {"n": 0, "spend": 0.0, "sales": 0.0, "ord": 0.0, "clk": 0.0})
    for v in term.values():
        if not v["sales"]:
            b = "no_sale"
        else:
            ac = v["spend"] / v["sales"]
            if ac <= target_acos * 0.5:
                b = "0-50%_target"
            elif ac <= target_acos * 0.75:
                b = "50-75%_target"
            elif ac <= target_acos * 1.25:
                b = "75-125%_target"
            elif ac <= target_acos * 2:
                b = "125-200%_target"
            else:
                b = "200%+_target"
        buckets[b]["n"] += 1
        buckets[b]["spend"] += v["spend"]
        buckets[b]["sales"] += v["sales"]
        buckets[b]["ord"] += v["ord"]
        buckets[b]["clk"] += v["clk"]

    # zero-order stats
    zero = [v for v in term.values() if v["ord"] == 0]
    zero_stats = {}
    for threshold in (1, 3, 5, 8, 10):
        sel = [v for v in zero if v["clk"] >= threshold]
        zero_stats[str(threshold)] = {"n": len(sel),
                                      "spend": round(sum(v["spend"] for v in sel), 2),
                                      "clk": sum(v["clk"] for v in sel)}

    bucket_order = ["0-50%_target", "50-75%_target", "75-125%_target",
                    "125-200%_target", "200%+_target", "no_sale"]
    buckets = {k: buckets[k] for k in bucket_order if k in buckets}

    # exact keywords already in the account
    exact_keywords = set()
    for (camp, targeting, m), _ in kw.items():
        if str(m).strip().upper() == "EXACT":
            exact_keywords.add(str(targeting).strip().lower())

    # negative candidates: 0 orders, clicks >= 5
    neg = []
    for k, v in term.items():
        if v["ord"] == 0 and v["clk"] >= 5:
            neg.append({"term": k, "clk": v["clk"], "imp": v["imp"], "spend": round(v["spend"], 2),
                        "is_exact_keyword": k in exact_keywords,
                        "is_asin": bool(ASIN_RE.match(k)),
                        "intent_hints": intent_hints(k),
                        "camps": sorted(term_camps[k])})
    neg.sort(key=lambda x: -x["spend"])

    # harvest candidates (keyword-like terms only; ASIN terms go to ASIN targeting)
    harvest = []
    for k, v in term.items():
        if not v["sales"] or k in exact_keywords or ASIN_RE.match(k):
            continue
        ac = v["spend"] / v["sales"]
        if (v["ord"] >= 2 and ac <= target_acos * 0.75) or \
           (v["ord"] >= 1 and v["clk"] >= 8 and ac <= target_acos * 0.75):
            harvest.append({"term": k, "clk": v["clk"], "imp": v["imp"], "spend": round(v["spend"], 2),
                            "sales": round(v["sales"], 2), "ord": v["ord"], "acos": round(ac, 4),
                            "cvr": round(v["cvr"], 4), "camps": sorted(term_camps[k])})
    harvest.sort(key=lambda x: (-x["ord"], -x["sales"]))

    # top terms
    top_terms = []
    for k, v in sorted(term.items(), key=lambda x: -x[1]["spend"])[:30]:
        top_terms.append({"term": k, **v, "camps": sorted(term_camps[k])})

    # all terms
    all_terms = []
    for k, v in sorted(term.items(), key=lambda x: -x[1]["spend"]):
        all_terms.append({"term": k, **v, "camps": sorted(term_camps[k])})

    return {
        "totals": totals,
        "campaign": {k: v for k, v in sorted(campaign.items(), key=lambda x: -x[1]["spend"])},
        "adgroup": {f"{k[0]} | {k[1]}": v for k, v in sorted(adgroup.items(), key=lambda x: -x[1]["spend"])},
        "match": match,
        "asin_target": {k: v for k, v in sorted(asin_target.items(), key=lambda x: -x[1]["spend"])},
        "semantic": semantic,
        "buckets": buckets,
        "zero_stats": zero_stats,
        "negatives": neg,
        "harvest": harvest,
        "top_terms": top_terms,
        "all_terms": all_terms,
        "meta": {
            "rows": len(data),
            "terms": len(term),
            "campaigns": len(campaign),
            "target_acos": target_acos,
        },
    }


# ---------------------------------------------------------------------------
# excel output
# ---------------------------------------------------------------------------
FONT = "Arial"
NAVY = "1F3864"
BLUE = "2F5597"
LIGHT = "D9E2F3"
BAND = "EEF3FA"
TOTAL = "DDEBF7"
WHITE = "FFFFFF"
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
MONEY = "#,##0.00"
PCT = "0.0%"
INT = "#,##0"


def style_header(ws, row, headers):
    for i, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=i, value=h)
        cell.font = Font(name=FONT, size=10, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=BLUE)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[row].height = 28


def style_rows(ws, start, rows, formats=None):
    for ri, row in enumerate(rows):
        r = start + ri
        for ci, v in enumerate(row, 1):
            cell = ws.cell(row=r, column=ci, value=v)
            cell.font = Font(name=FONT, size=10)
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="center" if ci >= 2 else "left",
                                       vertical="center", wrap_text=True)
            if formats and ci in formats:
                cell.number_format = formats[ci]
            if ri % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=BAND)
    return start + len(rows) - 1


def make_sheet(wb, title, widths):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    return ws


def write_excel(result, path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    t = result["totals"]

    # 00 overview
    ws = make_sheet(wb, "00-总览", [28, 18, 60])
    ws["A1"] = "Search term report — overview"
    ws["A1"].font = Font(name=FONT, size=15, bold=True, color=NAVY)
    ws["A2"] = "Generated by analyze_search_terms.py"
    ws["A2"].font = Font(name=FONT, size=9, color="595959")
    style_header(ws, 4, ["Metric", "Value", "Note"])
    rows = [
        ("Spend", round(t["spend"], 2), "All campaigns"),
        ("Sales (7-day)", round(t["sales"], 2), "Includes other SKUs"),
        ("ACOS", t["acos"], "Spend / total sales"),
        ("ROAS", round(t["roas"], 2), "Sales / spend"),
        ("Orders", int(t["ord"]), ""),
        ("Units", int(t["units"]), ""),
        ("Impressions", int(t["imp"]), ""),
        ("Clicks", int(t["clk"]), ""),
        ("CTR", t["ctr"], ""),
        ("CPC", round(t["cpc"], 2), ""),
        ("CVR", t["cvr"], ""),
        ("AOV", round(t["aov"], 2), ""),
        ("Advertised SKU sales", round(t["sku"], 2), ""),
        ("Other SKU sales", round(t["other"], 2), ""),
        ("Other SKU share", t["other_share"], ""),
        ("Advertised-SKU ACOS", t["sku_acos"], "Spend / advertised SKU sales"),
        ("Campaigns", result["meta"]["campaigns"], ""),
        ("Search terms", result["meta"]["terms"], "Deduplicated"),
        ("Rows", result["meta"]["rows"], ""),
    ]
    for i, (a, b, c) in enumerate(rows):
        r = 5 + i
        ws.cell(row=r, column=1, value=a).font = Font(name=FONT, size=10)
        cell = ws.cell(row=r, column=2, value=b)
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=3, value=c).font = Font(name=FONT, size=9, color="595959")
        for ci in range(1, 4):
            ws.cell(row=r, column=ci).border = BORDER
        if isinstance(b, float):
            cell.number_format = PCT if a in ("ACOS", "CTR", "CVR", "Other SKU share", "Advertised-SKU ACOS") else MONEY

    # 01 campaigns
    ws = make_sheet(wb, "01-活动诊断", [46, 11, 9, 11, 9, 8, 7, 7, 7, 7, 7, 11, 11, 26])
    style_header(ws, 4, ["Campaign", "Spend", "Spend %", "Sales", "Sales %", "ACOS", "ROAS",
                         "Orders", "CVR", "CPC", "CTR", "Other SKU %", "Ad SKU ACOS", "Ad groups"])
    rows = []
    for k, v in result["campaign"].items():
        rows.append([k, round(v["spend"], 2), v["spend"] / t["spend"] if t["spend"] else 0,
                     round(v["sales"], 2), v["sales"] / t["sales"] if t["sales"] else 0,
                     v["acos"], round(v["roas"], 2), int(v["ord"]), v["cvr"], round(v["cpc"], 2),
                     v["ctr"], v["other_share"], v["sku_acos"], v["n"]])
    end = style_rows(ws, 5, rows, {2: MONEY, 3: PCT, 4: MONEY, 5: PCT, 6: PCT, 7: "0.00",
                                   8: INT, 9: PCT, 10: MONEY, 11: PCT, 12: PCT, 13: PCT, 14: INT})
    ws.auto_filter.ref = f"A4:N{end}"

    # 02 match
    ws = make_sheet(wb, "02-匹配方式", [18, 11, 9, 11, 9, 8, 7, 7, 7, 7])
    style_header(ws, 4, ["Match / type", "Spend", "Spend %", "Sales", "ACOS", "CVR", "CPC", "Orders", "Clicks", "Rows"])
    rows = []
    for k, v in result["match"].items():
        rows.append([k, round(v["spend"], 2), v["spend"] / t["spend"] if t["spend"] else 0,
                     round(v["sales"], 2), v["acos"], v["cvr"], round(v["cpc"], 2),
                     int(v["ord"]), int(v["clk"]), v["n"]])
    end = style_rows(ws, 5, rows, {2: MONEY, 3: PCT, 4: MONEY, 5: PCT, 6: PCT, 7: MONEY, 8: INT, 9: INT, 10: INT})
    ws.auto_filter.ref = f"A4:J{end}"

    # 03 semantic
    ws = make_sheet(wb, "03-词根分析", [24, 9, 10, 9, 11, 11, 8, 9, 9])
    style_header(ws, 4, ["Group", "Terms", "Impressions", "Clicks", "Spend", "Sales", "Orders", "ACOS", "CVR"])
    rows = []
    for s in result["semantic"]:
        rows.append([s["group"], s["n"], int(s["imp"]), int(s["clk"]), round(s["spend"], 2),
                     round(s["sales"], 2), int(s["ord"]), s["acos"], s["cvr"]])
    end = style_rows(ws, 5, rows, {2: INT, 3: INT, 4: INT, 5: MONEY, 6: MONEY, 7: INT, 8: PCT, 9: PCT})
    ws.auto_filter.ref = f"A4:I{end}"

    # 04 buckets
    ws = make_sheet(wb, "04-ACOS分布", [22, 9, 11, 11, 8, 9])
    style_header(ws, 4, ["Bucket", "Terms", "Spend", "Sales", "Orders", "Clicks"])
    rows = []
    for k, v in result["buckets"].items():
        rows.append([k, v["n"], round(v["spend"], 2), round(v["sales"], 2), int(v["ord"]), int(v["clk"])])
    end = style_rows(ws, 5, rows, {2: INT, 3: MONEY, 4: MONEY, 5: INT, 6: INT})

    # 05 ASIN targets
    ws = make_sheet(wb, "05-ASIN定投", [18, 11, 11, 8, 7, 8, 9, 9, 9])
    style_header(ws, 4, ["ASIN target", "Spend", "Sales", "Orders", "ACOS", "CVR", "CPC", "Impressions", "Clicks"])
    rows = []
    for k, v in result["asin_target"].items():
        rows.append([k.replace("asin=", "").strip('"'), round(v["spend"], 2), round(v["sales"], 2),
                     int(v["ord"]), v["acos"], v["cvr"], round(v["cpc"], 2), int(v["imp"]), int(v["clk"])])
    end = style_rows(ws, 5, rows, {2: MONEY, 3: MONEY, 4: INT, 5: PCT, 6: PCT, 7: MONEY, 8: INT, 9: INT})

    # 06 all terms
    ws = make_sheet(wb, "06-搜索词明细", [52, 10, 9, 8, 9, 10, 11, 8, 8, 8, 8, 8])
    style_header(ws, 4, ["Search term", "Impressions", "Clicks", "CTR", "CPC", "Spend", "Sales",
                         "ACOS", "Orders", "Units", "CVR", "Campaigns"])
    rows = []
    for v in result["all_terms"]:
        rows.append([v["term"], int(v["imp"]), int(v["clk"]), v["ctr"], round(v["cpc"], 2),
                     round(v["spend"], 2), round(v["sales"], 2), v["acos"], int(v["ord"]),
                     int(v["units"]), v["cvr"], "; ".join(v["camps"])])
    end = style_rows(ws, 5, rows, {2: INT, 3: INT, 4: PCT, 5: MONEY, 6: MONEY, 7: MONEY,
                                   8: PCT, 9: INT, 10: INT, 11: PCT})
    ws.auto_filter.ref = f"A4:L{end}"

    # 07 zero-order
    ws = make_sheet(wb, "07-零成交词", [52, 8, 8, 10, 44])
    style_header(ws, 4, ["Search term", "Clicks", "Impressions", "Spend", "Campaigns"])
    rows = []
    for v in result["all_terms"]:
        if v["ord"] == 0 and v["clk"] >= 5:
            rows.append([v["term"], int(v["clk"]), int(v["imp"]), round(v["spend"], 2), "; ".join(v["camps"])])
    end = style_rows(ws, 5, rows, {2: INT, 3: INT, 4: MONEY})
    ws.auto_filter.ref = f"A4:E{end}"

    # 08 negative candidates
    ws = make_sheet(wb, "08-否定候选", [52, 8, 8, 9, 26, 16, 10, 50])
    style_header(ws, 4, ["Search term", "Clicks", "Impressions", "Spend", "Intent hints",
                         "Already exact keyword?", "ASIN term?", "Campaigns"])
    rows = [[n["term"], int(n["clk"]), int(n["imp"]), n["spend"],
             ", ".join(n.get("intent_hints", [])),
             "YES — review before negating" if n["is_exact_keyword"] else "no",
             "YES" if n.get("is_asin") else "no",
             "; ".join(n["camps"])]
            for n in result["negatives"]]
    end = style_rows(ws, 5, rows, {2: INT, 3: INT, 4: MONEY})
    ws.auto_filter.ref = f"A4:H{end}"

    # 09 harvest candidates
    ws = make_sheet(wb, "09-拓词候选", [52, 8, 8, 9, 10, 8, 8, 9, 50])
    style_header(ws, 4, ["Search term", "Clicks", "Impressions", "Spend", "Sales", "Orders", "ACOS", "CVR", "Campaigns"])
    rows = [[h["term"], int(h["clk"]), int(h["imp"]), h["spend"], h["sales"], int(h["ord"]),
             h["acos"], h["cvr"], "; ".join(h["camps"])] for h in result["harvest"]]
    end = style_rows(ws, 5, rows, {2: INT, 3: INT, 4: MONEY, 5: MONEY, 6: INT, 7: PCT, 8: PCT})
    ws.auto_filter.ref = f"A4:I{end}"

    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Search term report (.xlsx/.csv)")
    ap.add_argument("--outdir", default=".", help="Output directory")
    ap.add_argument("--target-acos", type=float, default=0.20,
                    help="Target ACOS as a decimal (default 0.20)")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    rows = load_rows(args.input)
    header_idx, mapping = find_header(rows)
    mapping["__data_start"] = header_idx + 1
    result = analyze(rows, mapping, args.target_acos)

    json_path = os.path.join(args.outdir, "analysis.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1, default=str)

    xlsx_path = os.path.join(args.outdir, "search_term_analysis.xlsx")
    write_excel(result, xlsx_path)

    t = result["totals"]
    print(f"Rows: {result['meta']['rows']}  Terms: {result['meta']['terms']}  Campaigns: {result['meta']['campaigns']}")
    acos_txt = f"{t['acos']:.1%}" if t["acos"] is not None else "—"
    print(f"Spend: {t['spend']:.2f}  Sales: {t['sales']:.2f}  ACOS: {acos_txt}  Orders: {int(t['ord'])}")
    print(f"Negative candidates: {len(result['negatives'])}  Harvest candidates: {len(result['harvest'])}")
    print(f"Wrote: {json_path}")
    print(f"Wrote: {xlsx_path}")


if __name__ == "__main__":
    main()
