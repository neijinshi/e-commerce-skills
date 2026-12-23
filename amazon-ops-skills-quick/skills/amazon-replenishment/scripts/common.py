"""Shared helpers for Amazon operations skills.

Copied into each skill's scripts/ folder so every skill is self-contained.
Only dependency: openpyxl (plus the Python standard library).
"""

import csv
import difflib
import json
import os
import re
import unicodedata
import datetime as dt
from collections import defaultdict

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
# reading
# ---------------------------------------------------------------------------
def _clean_header(value):
    if value is None:
        return ""
    s = unicodedata.normalize("NFKC", str(value)).replace("\u3000", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return s


def norm_key(value):
    """Normalise a header / label for alias matching."""
    s = _clean_header(value).lower()
    s = re.sub(r"[\s_\-–—（）()【】\[\]：:/\\|,，.。;；'\"“”‘’·•]+", "", s)
    return s


_CJK_RE = re.compile(r"[\u3400-\u9fff]")


def _words(value):
    """Split a raw header into Latin/digit words and single CJK characters."""
    s = _clean_header(value).lower()
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", s)


def _tokenize(norm):
    # Latin/digit runs stay together; each CJK character is its own token.
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", norm)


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
    return "".join(_stem_token(t) for t in _tokenize(norm))


def _match_score(header, alias):
    """Fuzzy similarity score 0-100 between one header and one alias.

    Handles: exact (after normalisation), singular/plural, containment
    (中文包含/带单位后缀), token overlap and small typos / near synonyms.
    """
    hn = norm_key(header)
    an = norm_key(alias)
    if not hn or not an:
        return 0.0
    if hn == an:
        return 100.0 - min(2.0, len(hn) * 0.05)
    hs, as_ = _stem_key(hn), _stem_key(an)
    if hs == as_:
        return 96.0 - min(2.0, len(hs) * 0.05)
    best = 0.0
    ta = [t for t in _words(header) if len(t) > 1]
    tb = [t for t in _words(alias) if len(t) > 1]
    sa, sb = {_stem_token(t) for t in ta}, {_stem_token(t) for t in tb}
    for a, b in ((hn, an), (hs, as_)):
        if not a or not b:
            continue
        # token-boundary containment (e.g. "report_date" ~ "date", "广告销售额" ~ "销售额")
        if sa and sb and (sa <= sb or sb <= sa):
            shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
            cjk = len(_CJK_RE.findall(shorter))
            min_len = 2 if cjk >= 2 else 3
            ratio = len(shorter) / max(1, len(longer))
            if len(shorter) >= min_len and ratio >= 0.30:
                best = max(best, min(80.0 + 12.0 * ratio + 4.0, 95.0))
        # raw substring containment (guards against tiny fragments)
        if a in b or b in a:
            shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
            cjk = len(_CJK_RE.findall(shorter))
            min_len = 2 if cjk >= 2 else 3
            ratio = len(shorter) / max(1, len(longer))
            if len(shorter) >= min_len and ratio >= 0.45:
                best = max(best, min(80.0 + 12.0 * ratio, 95.0))
        # token jaccard for multi-word English headers
        if len(sa) >= 2 or len(sb) >= 2:
            inter = len(sa & sb)
            union = len(sa | sb)
            if inter and union:
                jac = inter / union
                if jac >= 0.6:
                    best = max(best, 60.0 + 25.0 * jac)
        # sequence similarity for typos and near-synonym Chinese labels
        if min(len(a), len(b)) >= 2:
            ratio = difflib.SequenceMatcher(None, a, b).ratio()
            if ratio >= 0.72 and (min(len(a), len(b)) >= 3 or ratio >= 0.85):
                best = max(best, 60.0 + 26.0 * ratio)
    return best


# Extra common aliases appended to each skill's own alias lists.
COMMON_EXTRA_ALIASES = {
    "date": ["统计日期", "数据日期", "report_date", "日期", "date", "时间", "day", "dt"],
    "asin": ["asin", "产品ASIN", "子ASIN", "parent_asin", "父ASIN", "child_asin"],
    "sku": ["sku", "msku", "seller_sku", "商品sku", "货号", "sku编码", "seller sku", "本地sku"],
    "product_name": ["产品名称", "品名", "商品名称", "product_name", "product name", "title", "产品", "item", "item_name", "product", "产品名"],
    "sessions": ["sessions", "session", "会话数", "会话", "买家访问次数", "访问次数", "traffic", "visits", "visitors", "uv", "sessions_total", "unique visitors"],
    "page_views": ["page_views", "page views", "页面浏览量", "浏览量", "pv", "浏览次数", "pageviews"],
    "orders": ["orders", "order", "订单量", "订单数", "订单", "deals", "deal", "order_count", "total_orders", "orders_placed", "下单量"],
    "ord": ["7天总订单数(#)", "7 Day Total Orders (#)", "Total Orders", "订单量", "订单数", "orders", "order", "deals"],
    "units": ["units", "unit", "销量", "销售量", "件数", "units_ordered", "total_units", "qty", "quantity", "sold", "销售件数"],
    "sales": ["sales", "sale", "销售额", "销售金额", "成交额", "成交金额", "ordered_product_sales", "revenue", "gmv", "total_sales", "net_sales", "总销售额", "销售收入", "营业额"],
    "ad_spend": ["ad_spend", "广告花费", "广告费", "花费", "广告支出", "广告总花费", "ppc_spend", "ad_cost", "ad spend", "广告成本"],
    "ad_sales": ["ad_sales", "广告销售额", "广告销售", "ad revenue", "广告总销售额", "ad_sales_7d", "7天广告销售额"],
    "ad_orders": ["ad_orders", "广告订单", "广告订单量", "ad orders", "广告订单数"],
    "ad_impressions": ["ad_impressions", "广告曝光", "广告曝光量", "曝光量", "impressions", "广告展示量"],
    "ad_clicks": ["ad_clicks", "广告点击", "广告点击量", "点击量", "clicks", "广告点击次数"],
    "refund_amount": ["refund_amount", "退款金额", "退款总额", "退货金额", "return_amount", "退款额"],
    "refunds": ["refunds", "退款数", "退款订单", "退款量", "return_units", "退货数", "退货量"],
    "fba_available": ["fba_available", "fba可售", "fba库存", "可售库存", "库存", "fba库存可售", "available", "fba available", "可售数量", "fba可售库存"],
    "price": ["price", "售价", "价格", "avg_price", "平均售价", "selling_price", "listing_price", "单价", "卖价"],
    "rating": ["rating", "评分", "星级", "平均星级", "avg_rating", "stars", "ratings"],
    "reviews": ["reviews", "review_count", "评论数", "评价数", "评论数量", "总评论数", "ratings_count", "reviews_count"],
    "spend": ["spend", "花费", "广告花费", "cost", "广告费", "广告支出", "广告总花费", "ppc_spend"],
    "impressions": ["impressions", "impression", "展示量", "曝光量", "曝光", "imp", "展示次数", "曝光次数"],
    "clicks": ["clicks", "click", "点击量", "点击", "clk", "点击次数"],
    "ctr": ["ctr", "点击率", "点击率 (CTR)", "Click-Through Rate"],
    "cpc": ["cpc", "单次点击成本", "单次点击成本 (CPC)", "Cost Per Click"],
    "cvr": ["cvr", "转化率", "conversion_rate", "conversion rate", "7天的转化率", "7 Day Conversion Rate"],
    "acos": ["acos", "ACOS", "广告投入产出比 (ACOS) 总计", "Total ACOS"],
    "roas": ["roas", "ROAS", "总广告投资回报率 (ROAS)", "Total ROAS"],
    "campaign": ["广告活动名称", "campaign", "campaign_name", "campaign name", "活动名称", "广告活动", "活动"],
    "ad_group": ["广告组名称", "ad_group", "ad group", "adgroup", "广告组"],
    "keyword": ["关键词", "keyword", "搜索词", "search term", "search_term", "query", "客户搜索词", "投放", "targeting", "target", "词"],
    "term": ["客户搜索词", "Customer Search Term", "search term", "搜索词", "query"],
    "imp": ["展示量", "曝光量", "曝光", "impressions", "imp", "展示次数", "曝光次数", "广告曝光量"],
    "clk": ["点击量", "点击", "clicks", "click", "clk", "点击次数", "广告点击量"],
    "match": ["匹配类型", "match type", "match", "匹配方式"],
    "targeting": ["投放", "targeting", "target", "keyword", "关键词", "投放词"],
    "body": ["body", "review_body", "正文", "评论内容", "content", "评论", "review", "评价内容"],
    "quantity": ["quantity", "数量", "qty", "退货数量", "件数"],
    "refund": ["refund", "退款金额", "refund_amount", "金额", "amount"],
}


def pick_col(headers, aliases):
    """Find the header best matching any alias (exact, stem, containment, fuzzy)."""
    best_h, best_score, best_len = None, 0.0, 10 ** 9
    for a in aliases or []:
        if not a:
            continue
        for h in headers:
            s = _match_score(h, a)
            if s < 72.0:
                continue
            hl = len(norm_key(h))
            if s > best_score + 1e-9 or (abs(s - best_score) <= 1e-9 and hl < best_len):
                best_h, best_score, best_len = h, s, hl
    return best_h


def resolve_columns(headers, alias_map, threshold=72.0):
    """Map every field in alias_map to at most one header (one-to-one).

    Runs a global greedy assignment by similarity score so a single column is
    never consumed by two fields (e.g. "Revenue" → sales only, not ad_sales),
    and a field never steals a column that exactly matches another field.
    Returns {field: header or None}.
    """
    fields = list(alias_map.keys())
    candidates = []
    for fi, field in enumerate(fields):
        aliases = list(alias_map.get(field) or [])
        aliases += COMMON_EXTRA_ALIASES.get(field, [])
        seen = set()
        for alias in aliases:
            if not alias or alias in seen:
                continue
            seen.add(alias)
            for hi, h in enumerate(headers):
                s = _match_score(h, alias)
                if s >= threshold:
                    candidates.append((s, len(norm_key(h)), fi, hi, field, h))
    candidates.sort(key=lambda x: (-x[0], x[1], x[2], x[3]))
    assigned = {}
    used_headers = set()
    for s, _, _, hi, field, h in candidates:
        if field in assigned or h in used_headers:
            continue
        assigned[field] = h
        used_headers.add(h)
    return {field: assigned.get(field) for field in fields}


def _load_raw(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".csv", ".tsv", ".txt"):
        delimiter = "\t" if ext == ".tsv" else ","
        last = None
        for enc in ("utf-8-sig", "gb18030", "utf-16"):
            try:
                with open(path, "r", encoding=enc, newline="") as fh:
                    return [tuple(r) for r in csv.reader(fh, delimiter=delimiter)]
            except (UnicodeDecodeError, UnicodeError) as exc:
                last = exc
        raise SystemExit(f"Could not decode {path}: {last}")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    return rows


def _is_header_row(row):
    cells = [_clean_header(c) for c in row]
    non_empty = [c for c in cells if c]
    if len(non_empty) < 2:
        return False
    # at least one cell with a letter or CJK character
    return any(re.search(r"[A-Za-z一-鿿]", c) for c in non_empty)


def read_table(path, header_search_rows=20):
    """Return (headers, rows) where rows is a list of dicts.

    headers keeps the original display text; duplicate headers get a suffix.
    """
    raw = _load_raw(path)
    if not raw:
        raise SystemExit(f"Empty file: {path}")
    header_idx = None
    for i, row in enumerate(raw[:header_search_rows]):
        if _is_header_row(row):
            header_idx = i
            break
    if header_idx is None:
        header_idx = 0
    raw_headers = [_clean_header(c) for c in raw[header_idx]]
    headers = []
    seen = defaultdict(int)
    for h in raw_headers:
        if not h:
            h = f"column_{len(headers) + 1}"
        base = h
        seen[base] += 1
        if seen[base] > 1:
            h = f"{base}_{seen[base]}"
        headers.append(h)
    rows = []
    for row in raw[header_idx + 1:]:
        if row is None:
            continue
        if all(c is None or str(c).strip() == "" for c in row):
            continue
        item = {}
        for i, h in enumerate(headers):
            item[h] = row[i] if i < len(row) else None
        rows.append(item)
    return headers, rows


def pick_col(headers, aliases):
    """Find the first header matching any alias (exact, then startswith, then contains)."""
    normed = [(h, norm_key(h)) for h in headers]
    alias_norm = [norm_key(a) for a in aliases if a]
    for a in alias_norm:
        for h, n in normed:
            if n == a:
                return h
    for a in alias_norm:
        for h, n in normed:
            if n.startswith(a) or a.startswith(n):
                return h
    for a in alias_norm:
        if len(a) < 2:
            continue
        for h, n in normed:
            if a in n or n in a:
                return h
    return None


def col(row, name, default=""):
    if not name:
        return default
    v = row.get(name, default)
    return default if v is None else v


def to_num(value, default=0.0):
    if value is None:
        return default
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if s in ("", "-", "--", "—", "N/A", "n/a", "NA", "null", "None"):
        return default
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    s = s.replace(",", "").replace("，", "").replace(" ", "")
    s = re.sub(r"^(US\$|CA\$|AU\$|£|€|¥|￥|\$|USD|CAD|RMB|CNY)", "", s, flags=re.I)
    s = re.sub(r"(USD|CAD|RMB|CNY|元|美元|加元)$", "", s, flags=re.I)
    is_pct = s.endswith("%")
    if is_pct:
        s = s[:-1]
    try:
        v = float(s)
    except ValueError:
        return default
    if neg:
        v = -v
    return v / 100.0 if is_pct else v


def to_rate(value, default=0.0):
    """Parse a rate. Accepts 0.15, '15%', or 15 (meaning 15%)."""
    if value is None:
        return default
    if isinstance(value, str):
        s = value.strip()
        if s.endswith("%"):
            try:
                return float(s[:-1].replace(",", "").strip()) / 100.0
            except ValueError:
                return default
    v = to_num(value, default=None)
    if v is None:
        return default
    if v > 1.5:  # 15 -> 0.15
        v = v / 100.0
    return v


def _is_float(s):
    try:
        float(s.replace(",", ""))
        return True
    except Exception:
        return False


def parse_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("1", "y", "yes", "true", "是", "有", "✓", "√", "t"):
        return True
    if s in ("0", "n", "no", "false", "否", "无", "×", "f"):
        return False
    return default


def parse_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)):
        # Excel serial date
        try:
            return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(value))).date()
        except Exception:
            return None
    s = str(value).strip()
    if not s:
        return None
    s = s.replace("年", "-").replace("月", "-").replace("日", "")
    s = s.replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%m-%d-%Y", "%d-%m-%Y", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except Exception:
            continue
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except Exception:
            return None
    return None


def safe_div(a, b, default=None):
    try:
        if b in (0, None) or a is None:
            return default
        return a / b
    except Exception:
        return default


def pct_change(new, old):
    if old in (0, None) or new is None:
        return None
    return (new - old) / abs(old)


def weighted_avg(pairs):
    """pairs: [(value, weight)] -> weighted average or None."""
    num = 0.0
    den = 0.0
    for v, w in pairs:
        if v is None or w is None:
            continue
        num += v * w
        den += w
    return num / den if den else None


# ---------------------------------------------------------------------------
# excel output
# ---------------------------------------------------------------------------
FONT_NAME = "Arial"
NAVY = "1F3864"
BLUE = "2F5597"
LIGHT = "D9E2F3"
BAND = "EEF3FA"
TOTAL = "DDEBF7"
WHITE = "FFFFFF"
RED_TEXT = "9C0006"
GREEN_TEXT = "006100"
AMBER_TEXT = "9C6500"

THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

FMT_MONEY = "#,##0.00"
FMT_MONEY0 = "#,##0"
FMT_PCT = "0.0%"
FMT_INT = "#,##0"
FMT_2 = "0.00"
FMT_1 = "0.0"


def _style_header(ws, row, headers, fill=BLUE):
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=i, value=h)
        c.font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
        c.fill = PatternFill("solid", fgColor=fill)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[row].height = 30


def write_excel(path, sheets, title=None):
    """Write a styled workbook.

    sheets: list of dicts with keys:
      name (str), headers (list[str]), rows (list[list]),
      formats (dict col_index_1based -> number_format, optional),
      widths (list[float], optional),
      note (str, optional),
      freeze (str, optional; default 'A5')
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for spec in sheets:
        ws = wb.create_sheet(str(spec["name"])[:31])
        ws.sheet_view.showGridLines = False
        headers = spec["headers"]
        rows = spec.get("rows", [])
        widths = spec.get("widths") or []
        formats = spec.get("formats") or {}
        note = spec.get("note", "")
        # title row
        if title or spec.get("title"):
            ws.cell(row=1, column=1, value=spec.get("title") or title).font = Font(
                name=FONT_NAME, size=14, bold=True, color=NAVY)
        if note:
            ws.cell(row=2, column=1, value=note).font = Font(name=FONT_NAME, size=9, color="595959")
            ws.cell(row=2, column=1).alignment = Alignment(wrap_text=False)
        _style_header(ws, 4, headers)
        for ri, row in enumerate(rows):
            r = 5 + ri
            for ci, v in enumerate(row, 1):
                c = ws.cell(row=r, column=ci, value=v)
                c.font = Font(name=FONT_NAME, size=10)
                c.border = BORDER
                c.alignment = Alignment(horizontal="center" if ci > 1 else "left",
                                        vertical="center", wrap_text=False)
                if ci in formats:
                    c.number_format = formats[ci]
                if ri % 2 == 1:
                    c.fill = PatternFill("solid", fgColor=BAND)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        if not widths:
            for i, h in enumerate(headers, 1):
                max_len = max([len(str(h))] + [len(str(row[i - 1])) for row in rows if len(row) >= i][:200])
                ws.column_dimensions[get_column_letter(i)].width = min(46, max(10, max_len + 2))
        ws.freeze_panes = spec.get("freeze", "A5")
        if rows:
            ws.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{4 + len(rows)}"
    wb.save(path)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, default=str)


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def fmt_money(v, digits=2):
    if v is None:
        return "—"
    return f"{v:,.{digits}f}"


def fmt_pct(v, digits=1):
    if v is None:
        return "—"
    return f"{v * 100:.{digits}f}%"


def fmt_num(v, digits=2, dash="—"):
    if v is None:
        return dash
    try:
        return f"{float(v):,.{digits}f}"
    except (TypeError, ValueError):
        return str(v)


# ---------------------------------------------------------------------------
# shared helpers for the second-batch skills (markdown / output / inspect)
# ---------------------------------------------------------------------------
def md_cell(value):
    """Render a value as a safe markdown table cell."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def md_table(headers, rows, aligns=None):
    """Build markdown table lines (list[str]). aligns: 'l'/'r'/'c' per column."""
    aligns = aligns or ["l"] * len(headers)
    sep = {"l": "---", "r": "---:", "c": ":---:"}
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(sep.get(a, "---") for a in aligns) + "|"]
    for row in rows:
        out.append("| " + " | ".join(md_cell(c) for c in row) + " |")
    return out


def inspect_columns(col, headers=None):
    if headers is not None:
        print("HEADERS:", headers)
    for k, v in col.items():
        print(f"  {str(k):16s} -> {v}")


def missing_columns(col, required=(), optional=()):
    """Return (missing_required, missing_optional) field lists."""
    req = [f for f in required if not col.get(f)]
    opt = [f for f in optional if not col.get(f)]
    return req, opt


def write_outputs(outdir, stem, sheets, payload, md_lines, title=None):
    """Write <stem>.xlsx / <stem>.json / <stem>.md into outdir."""
    ensure_dir(outdir)
    xlsx = os.path.join(outdir, stem + ".xlsx")
    js = os.path.join(outdir, stem + ".json")
    md = os.path.join(outdir, stem + ".md")
    write_excel(xlsx, sheets, title=title)
    write_json(js, payload)
    write_text(md, "\n".join(md_lines).rstrip() + "\n")
    return xlsx, js, md


def rank_desc(values):
    """Map each value to a 0-100 percentile rank (ties share the average rank)."""
    items = [(v, i) for i, v in enumerate(values) if v is not None]
    if not items:
        return [50.0] * len(values)
    items.sort(key=lambda x: x[0])
    ranks = {}
    n = len(items)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][0] == items[i][0]:
            j += 1
        avg_rank = (i + j) / 2.0
        pct = 100.0 * avg_rank / max(1, n - 1) if n > 1 else 100.0
        for k in range(i, j + 1):
            ranks[items[k][1]] = pct
        i = j + 1
    return [ranks.get(i, 50.0) for i in range(len(values))]


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def safe_pct_change(new, old):
    """Alias kept short for report code."""
    return pct_change(new, old)
