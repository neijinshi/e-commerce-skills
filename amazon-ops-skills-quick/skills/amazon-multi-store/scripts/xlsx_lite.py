"""Minimal pure-stdlib .xlsx reader/writer.

Drop-in fallback for the small subset of the openpyxl API used by the
amazon-* skills: Workbook/create_sheet/cell/column_dimensions/row_dimensions/
freeze_panes/auto_filter/save, styles (Font, PatternFill, Alignment, Border,
Side) and load_workbook(...).worksheets[0].iter_rows(values_only=True).

Used automatically when openpyxl is not installed (for example in Amazon
Quick's code-execution sandbox, where pip install is not available).
Set AMAZON_OPS_FORCE_XLSX_LITE=1 to force this fallback for testing.
"""

import math
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL_DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"

_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")
_REF_RE = re.compile(r"^\$?([A-Za-z]{1,3})\$?(\d+)$")


# ---------------------------------------------------------------------------
# style objects (openpyxl-compatible attributes)
# ---------------------------------------------------------------------------
class Font:
    def __init__(self, name=None, size=None, bold=False, italic=False, color=None, **kwargs):
        self.name = name or "Calibri"
        self.size = size if size is not None else 11
        self.bold = bool(bold)
        self.italic = bool(italic)
        self.color = color


class PatternFill:
    def __init__(self, patternType=None, fgColor=None, bgColor=None,
                 fill_type=None, start_color=None, end_color=None, **kwargs):
        self.patternType = patternType or fill_type or "none"
        self.fgColor = fgColor if fgColor is not None else start_color
        self.bgColor = bgColor if bgColor is not None else end_color


class Alignment:
    def __init__(self, horizontal=None, vertical=None, wrap_text=False, **kwargs):
        self.horizontal = horizontal
        self.vertical = vertical
        self.wrap_text = bool(wrap_text)


class Side:
    def __init__(self, style=None, color=None, **kwargs):
        self.style = style
        self.color = color


class Border:
    def __init__(self, left=None, right=None, top=None, bottom=None, **kwargs):
        self.left = left
        self.right = right
        self.top = top
        self.bottom = bottom


class ColorScaleRule:  # never applied; present so imports succeed
    def __init__(self, *args, **kwargs):
        pass


def get_column_letter(col_idx):
    col_idx = int(col_idx)
    if col_idx < 1:
        raise ValueError("Column index must be >= 1")
    letters = ""
    while col_idx:
        col_idx, rem = divmod(col_idx - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def column_index_from_string(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def coordinate_to_tuple(ref):
    m = _REF_RE.match(str(ref).strip())
    if not m:
        raise ValueError("Invalid cell reference: %r" % (ref,))
    return int(m.group(2)), column_index_from_string(m.group(1))


def _norm_rgb(color):
    if color is None:
        return None
    if isinstance(color, str):
        c = color.strip().lstrip("#")
        if len(c) == 6 and re.fullmatch(r"[0-9A-Fa-f]{6}", c):
            return ("FF" + c).upper()
        if len(c) == 8 and re.fullmatch(r"[0-9A-Fa-f]{8}", c):
            return c.upper()
        return None
    rgb = getattr(color, "rgb", None)
    if isinstance(rgb, str):
        return _norm_rgb(rgb)
    return None


# ---------------------------------------------------------------------------
# cells and worksheets
# ---------------------------------------------------------------------------
class Cell:
    __slots__ = ("row", "column", "_value", "font", "fill", "border", "alignment", "number_format")

    def __init__(self, row, column, value=None):
        self.row = row
        self.column = column
        self._value = value
        self.font = Font()
        self.fill = PatternFill()
        self.border = Border()
        self.alignment = Alignment()
        self.number_format = "General"

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        self._value = v


class _SheetView:
    def __init__(self):
        self.showGridLines = True


class _AutoFilter:
    def __init__(self):
        self.ref = None


class _Dimension:
    def __init__(self):
        self.width = None
        self.height = None
        self.hidden = False


class _DimensionDict(dict):
    """dict that auto-creates a Dimension on missing key access."""

    def __missing__(self, key):
        dim = _Dimension()
        self[key] = dim
        return dim


class Worksheet:
    def __init__(self, title):
        self.title = str(title)[:31]
        self._cells = {}
        self.column_dimensions = _DimensionDict()
        self.row_dimensions = _DimensionDict()
        self.sheet_view = _SheetView()
        self.auto_filter = _AutoFilter()
        self.freeze_panes = None

    # -- cell access --------------------------------------------------------
    def cell(self, row, column, value=None):
        key = (int(row), int(column))
        cell = self._cells.get(key)
        if cell is None:
            cell = Cell(key[0], key[1])
            self._cells[key] = cell
        if value is not None:
            cell.value = value
        return cell

    def __getitem__(self, ref):
        row, col = coordinate_to_tuple(ref)
        return self.cell(row, col)

    def __setitem__(self, ref, value):
        row, col = coordinate_to_tuple(ref)
        self.cell(row, col, value)

    @property
    def max_row(self):
        return max((r for r, _ in self._cells), default=0)

    @property
    def max_column(self):
        return max((c for _, c in self._cells), default=0)

    def iter_rows(self, min_row=1, max_row=None, min_col=1, max_col=None, values_only=False):
        max_row = self.max_row if max_row is None else max_row
        max_col = self.max_column if max_col is None else max_col
        for r in range(min_row, max_row + 1):
            row_cells = [self._cells.get((r, c), Cell(r, c)) for c in range(min_col, max_col + 1)]
            if values_only:
                yield tuple(c.value for c in row_cells)
            else:
                yield tuple(row_cells)


class Workbook:
    def __init__(self):
        self._sheets = [Worksheet("Sheet")]
        self._active_index = 0

    @property
    def worksheets(self):
        return list(self._sheets)

    @property
    def active(self):
        if not self._sheets:
            return None
        return self._sheets[min(self._active_index, len(self._sheets) - 1)]

    @active.setter
    def active(self, ws):
        if ws in self._sheets:
            self._active_index = self._sheets.index(ws)

    def create_sheet(self, title=None, index=None):
        if title is None:
            title = "Sheet%d" % (len(self._sheets) + 1)
        ws = Worksheet(title)
        if index is None:
            self._sheets.append(ws)
        else:
            self._sheets.insert(index, ws)
        return ws

    def remove(self, ws):
        if ws in self._sheets:
            idx = self._sheets.index(ws)
            self._sheets.remove(ws)
            if self._active_index >= len(self._sheets):
                self._active_index = max(0, len(self._sheets) - 1)
            elif idx < self._active_index:
                self._active_index -= 1

    def close(self):
        pass

    def save(self, filename):
        _save_workbook(self, filename)


# ---------------------------------------------------------------------------
# writer
# ---------------------------------------------------------------------------
_BUILTIN_FMTS = {
    "General": 0,
    "0": 1,
    "0.00": 2,
    "#,##0": 3,
    "#,##0.00": 4,
    "0%": 9,
    "0.00%": 10,
}


def _esc_text(value):
    s = str(value)
    s = _ILLEGAL_XML.sub("", s)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _esc_attr(value):
    return _esc_text(value).replace('"', "&quot;")


def _num_text(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if math.isfinite(v):
        return "%.16g" % float(v)  # match openpyxl.compat.safe_string
    return "0"


class _StyleBook:
    def __init__(self):
        self.fonts = [Font(name="Calibri", size=11)]
        self._font_ids = {self._font_key(self.fonts[0]): 0}
        self.fills = [("none", None), ("gray125", None)]
        self._fill_ids = {("none", None): 0, ("gray125", None): 1}
        self.borders = [(None, None, None, None)]
        self._border_ids = {self.borders[0]: 0}
        self.numfmts = []  # [(numFmtId, formatCode)]
        self._numfmt_ids = {}
        self.xfs = [{"numFmtId": 0, "fontId": 0, "fillId": 0, "borderId": 0,
                     "horizontal": None, "vertical": None, "wrap": False}]
        self._xf_ids = {self._xf_key(self.xfs[0]): 0}

    @staticmethod
    def _font_key(f):
        return (f.name, float(f.size), bool(f.bold), bool(f.italic), _norm_rgb(f.color))

    @staticmethod
    def _xf_key(xf):
        return (xf["numFmtId"], xf["fontId"], xf["fillId"], xf["borderId"],
                xf["horizontal"], xf["vertical"], xf["wrap"])

    def font_id(self, font):
        key = self._font_key(font)
        if key not in self._font_ids:
            self._font_ids[key] = len(self.fonts)
            self.fonts.append(font)
        return self._font_ids[key]

    def fill_id(self, fill):
        if fill is None:
            return 0
        ptype = fill.patternType or "none"
        color = _norm_rgb(fill.fgColor) if ptype == "solid" else None
        if ptype == "none" or not color:
            fill = PatternFill()
            key = ("none", None)
        else:
            key = ("solid", color)
        if key not in self._fill_ids:
            self._fill_ids[key] = len(self.fills)
            self.fills.append(key)
        return self._fill_ids[key]

    def border_id(self, border):
        def side_key(s):
            if s is None or not getattr(s, "style", None):
                return None
            return (s.style, _norm_rgb(s.color))

        key = tuple(side_key(getattr(border, k, None)) for k in ("left", "right", "top", "bottom"))
        if key not in self._border_ids:
            self._border_ids[key] = len(self.borders)
            self.borders.append(key)
        return self._border_ids[key]

    def numfmt_id(self, code):
        if not code or code == "General":
            return 0
        if code in _BUILTIN_FMTS:
            return _BUILTIN_FMTS[code]
        if code not in self._numfmt_ids:
            fid = 164 + len(self.numfmts)
            self._numfmt_ids[code] = fid
            self.numfmts.append((fid, code))
        return self._numfmt_ids[code]

    def xf_id(self, cell):
        align = cell.alignment or Alignment()
        xf = {
            "numFmtId": self.numfmt_id(cell.number_format),
            "fontId": self.font_id(cell.font),
            "fillId": self.fill_id(cell.fill),
            "borderId": self.border_id(cell.border),
            "horizontal": align.horizontal,
            "vertical": align.vertical,
            "wrap": bool(align.wrap_text),
        }
        key = self._xf_key(xf)
        if key not in self._xf_ids:
            self._xf_ids[key] = len(self.xfs)
            self.xfs.append(xf)
        return self._xf_ids[key]

    # -- xml emission -------------------------------------------------------
    def styles_xml(self):
        parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                 '<styleSheet xmlns="%s">' % NS_MAIN]
        if self.numfmts:
            parts.append('<numFmts count="%d">' % len(self.numfmts))
            for fid, code in self.numfmts:
                parts.append('<numFmt numFmtId="%d" formatCode="%s"/>' % (fid, _esc_attr(code)))
            parts.append("</numFmts>")
        parts.append('<fonts count="%d">' % len(self.fonts))
        for f in self.fonts:
            inner = []
            if f.bold:
                inner.append("<b/>")
            if f.italic:
                inner.append("<i/>")
            inner.append('<sz val="%s"/>' % _num_text(f.size))
            rgb = _norm_rgb(f.color)
            if rgb:
                inner.append('<color rgb="%s"/>' % rgb)
            inner.append('<name val="%s"/>' % _esc_attr(f.name))
            parts.append("<font>" + "".join(inner) + "</font>")
        parts.append("</fonts>")
        parts.append('<fills count="%d">' % len(self.fills))
        for ptype, color in self.fills:
            if ptype == "solid" and color:
                parts.append('<fill><patternFill patternType="solid"><fgColor rgb="%s"/>'
                             '<bgColor indexed="64"/></patternFill></fill>' % color)
            else:
                parts.append('<fill><patternFill patternType="%s"/></fill>' % ptype)
        parts.append("</fills>")
        parts.append('<borders count="%d">' % len(self.borders))
        for b in self.borders:
            segs = []
            for name, side in zip(("left", "right", "top", "bottom"), b):
                if side is None:
                    segs.append("<%s/>" % name)
                else:
                    style, rgb = side
                    color_xml = '<color rgb="%s"/>' % rgb if rgb else ""
                    segs.append('<%s style="%s">%s</%s>' % (name, _esc_attr(style), color_xml, name))
            parts.append("<border>" + "".join(segs) + "<diagonal/></border>")
        parts.append("</borders>")
        parts.append('<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>')
        parts.append('<cellXfs count="%d">' % len(self.xfs))
        for xf in self.xfs:
            attrs = ('numFmtId="%d" fontId="%d" fillId="%d" borderId="%d" xfId="0"'
                     ' applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"'
                     % (xf["numFmtId"], xf["fontId"], xf["fillId"], xf["borderId"]))
            if xf["horizontal"] or xf["vertical"] or xf["wrap"]:
                a = []
                if xf["horizontal"]:
                    a.append('horizontal="%s"' % _esc_attr(xf["horizontal"]))
                if xf["vertical"]:
                    a.append('vertical="%s"' % _esc_attr(xf["vertical"]))
                if xf["wrap"]:
                    a.append('wrapText="1"')
                parts.append('<xf %s applyAlignment="1"><alignment %s/></xf>' % (attrs, " ".join(a)))
            else:
                parts.append("<xf %s/>" % attrs)
        parts.append("</cellXfs>")
        parts.append('<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>')
        parts.append("</styleSheet>")
        return "".join(parts)


def _cell_xml(ref, cell, sb):
    xf = sb.xf_id(cell)
    v = cell.value
    if v is None or v == "":
        return '<c r="%s" s="%d"/>' % (ref, xf)
    if isinstance(v, bool):
        return '<c r="%s" s="%d" t="b"><v>%d</v></c>' % (ref, xf, 1 if v else 0)
    if isinstance(v, (int, float)):
        if isinstance(v, float) and not math.isfinite(v):
            return '<c r="%s" s="%d"/>' % (ref, xf)
        return '<c r="%s" s="%d"><v>%s</v></c>' % (ref, xf, _num_text(v))
    if isinstance(v, (datetime, date)):
        v = v.isoformat()
    return '<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (
        ref, xf, _esc_text(v))


def _pane_xml(freeze):
    row, col = coordinate_to_tuple(freeze)
    ysplit, xsplit = row - 1, col - 1
    if ysplit <= 0 and xsplit <= 0:
        return ""
    attrs = []
    if xsplit > 0:
        attrs.append('xSplit="%d"' % xsplit)
    if ysplit > 0:
        attrs.append('ySplit="%d"' % ysplit)
    attrs.append('topLeftCell="%s"' % freeze.upper())
    if xsplit > 0 and ysplit > 0:
        active = "bottomRight"
    elif ysplit > 0:
        active = "bottomLeft"
    else:
        active = "topRight"
    attrs.append('activePane="%s"' % active)
    attrs.append('state="frozen"')
    return "<pane %s/>" % " ".join(attrs)


def _sheet_xml(ws, sb):
    cells = ws._cells
    max_row = ws.max_row
    max_col = ws.max_column
    last_ref = "A1"
    if max_row and max_col:
        last_ref = "%s%d" % (get_column_letter(max_col), max_row)

    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="%s">' % NS_MAIN,
           '<dimension ref="A1:%s"/>' % last_ref]

    grid = "0" if not ws.sheet_view.showGridLines else "1"
    pane = _pane_xml(ws.freeze_panes) if ws.freeze_panes else ""
    out.append('<sheetViews><sheetView showGridLines="%s" workbookViewId="0">%s</sheetView></sheetViews>'
               % (grid, pane))
    out.append('<sheetFormatPr defaultRowHeight="15"/>')

    if ws.column_dimensions:
        cols = []
        resolved = []
        for key, dim in ws.column_dimensions.items():
            idx = key if isinstance(key, int) else column_index_from_string(str(key))
            if dim.width:
                resolved.append((idx, dim))
        for idx, dim in sorted(resolved, key=lambda item: item[0]):
            cols.append('<col min="%d" max="%d" width="%s" customWidth="1"/>'
                        % (idx, idx, _num_text(round(float(dim.width), 2))))
        if cols:
            out.append("<cols>" + "".join(cols) + "</cols>")

    rows_map = {}
    for (r, c), cell in cells.items():
        rows_map.setdefault(r, []).append((c, cell))
    for r in ws.row_dimensions:
        if ws.row_dimensions[r].height and r not in rows_map:
            rows_map.setdefault(r, [])

    out.append("<sheetData>")
    for r in sorted(rows_map):
        r_attrs = ['r="%d"' % r]
        height = ws.row_dimensions.get(r)
        if height is not None and height.height:
            r_attrs.append('ht="%s" customHeight="1"' % _num_text(round(float(height.height), 2)))
        parts = []
        for c, cell in sorted(rows_map[r], key=lambda item: item[0]):
            parts.append(_cell_xml("%s%d" % (get_column_letter(c), r), cell, sb))
        out.append('<row %s>%s</row>' % (" ".join(r_attrs), "".join(parts)))
    out.append("</sheetData>")

    if ws.auto_filter.ref:
        out.append('<autoFilter ref="%s"/>' % _esc_attr(ws.auto_filter.ref))
    out.append('<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>')
    out.append("</worksheet>")
    return "".join(out)


def _save_workbook(wb, filename):
    sheets = wb.worksheets
    if not sheets:
        sheets = [Worksheet("Sheet")]
    sb = _StyleBook()

    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                     '<Types xmlns="%s">' % NS_CT,
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                     '<Default Extension="xml" ContentType="application/xml"/>',
                     '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>']
    for i in range(1, len(sheets) + 1):
        content_types.append(
            '<Override PartName="/xl/worksheets/sheet%d.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % i)
    content_types.append(
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>')
    content_types.append("</Types>")

    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="%s">'
                 '<Relationship Id="rId1" Type="%s/officeDocument" Target="xl/workbook.xml"/>'
                 '</Relationships>' % (NS_PKG_REL, NS_REL_DOC))

    wb_xml = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
              '<workbook xmlns="%s" xmlns:r="%s"><sheets>' % (NS_MAIN, NS_REL_DOC)]
    wb_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
               '<Relationships xmlns="%s">' % NS_PKG_REL]
    for i, ws in enumerate(sheets, 1):
        wb_xml.append('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (_esc_attr(ws.title), i, i))
        wb_rels.append('<Relationship Id="rId%d" Type="%s/worksheet" Target="worksheets/sheet%d.xml"/>'
                       % (i, NS_REL_DOC, i))
    wb_rels.append('<Relationship Id="rId%d" Type="%s/styles" Target="styles.xml"/>'
                   % (len(sheets) + 1, NS_REL_DOC))
    wb_xml.append("</sheets></workbook>")
    wb_rels.append("</Relationships>")

    filename = os.fspath(filename)
    parent = os.path.dirname(os.path.abspath(filename))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with zipfile.ZipFile(filename, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", "".join(wb_xml))
        zf.writestr("xl/_rels/workbook.xml.rels", "".join(wb_rels))
        for i, ws in enumerate(sheets, 1):
            zf.writestr("xl/worksheets/sheet%d.xml" % i, _sheet_xml(ws, sb))
        zf.writestr("xl/styles.xml", sb.styles_xml())


# ---------------------------------------------------------------------------
# reader
# ---------------------------------------------------------------------------
def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _si_text(si):
    parts = []
    for child in si:
        name = _local(child.tag)
        if name == "t":
            parts.append(child.text or "")
        elif name == "r":
            for t in child:
                if _local(t.tag) == "t":
                    parts.append(t.text or "")
    return "".join(parts)


def _convert_number(text):
    if text is None:
        return None
    s = text.strip()
    if s == "":
        return None
    try:
        if any(ch in s for ch in ".eE"):
            return float(s)
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return s


def _parse_sheet_xml(data, ws):
    root = ET.fromstring(data)
    shared = getattr(ws, "_shared", [])
    cells = {}
    max_r = max_c = 0
    for child in root:
        if _local(child.tag) != "sheetData":
            continue
        next_row = 1
        for row_el in child:
            if _local(row_el.tag) != "row":
                continue
            r_attr = row_el.attrib.get("r")
            r_idx = int(r_attr) if r_attr and r_attr.isdigit() else next_row
            next_row = r_idx + 1
            next_col = 1
            for c_el in row_el:
                if _local(c_el.tag) != "c":
                    continue
                ref = c_el.attrib.get("r")
                if ref:
                    try:
                        row, col = coordinate_to_tuple(ref)
                    except ValueError:
                        row, col = r_idx, next_col
                else:
                    row, col = r_idx, next_col
                next_col = col + 1
                t = c_el.attrib.get("t")
                val = None
                for sub in c_el:
                    sname = _local(sub.tag)
                    if sname == "v":
                        txt = sub.text
                        if t == "s":
                            try:
                                val = shared[int(txt)]
                            except (ValueError, IndexError, TypeError):
                                val = None
                        elif t == "b":
                            val = (txt or "").strip() == "1"
                        elif t in ("str", "e"):
                            val = txt or ""
                        elif t == "inlineStr":
                            val = txt or ""
                        else:
                            val = _convert_number(txt)
                    elif sname == "is":
                        val = "".join(x.text or "" for x in sub if _local(x.tag) == "t")
                if val is not None:
                    cells[(row, col)] = val
                    max_r = max(max_r, row)
                    max_c = max(max_c, col)
    for (row, col), val in cells.items():
        ws._cells[(row, col)] = Cell(row, col, val)


def load_workbook(filename, read_only=False, data_only=True, keep_vba=False, **kwargs):
    filename = os.fspath(filename)
    wb = Workbook()
    wb._sheets = []
    with zipfile.ZipFile(filename) as zf:
        names = set(zf.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot:
                if _local(si.tag) == "si":
                    shared.append(_si_text(si))
        rels = {}
        if "xl/_rels/workbook.xml.rels" in names:
            rroot = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rroot:
                rels[rel.attrib.get("Id")] = rel.attrib.get("Target", "")
        wroot = ET.fromstring(zf.read("xl/workbook.xml"))
        sheet_defs = []
        for el in wroot:
            if _local(el.tag) == "sheets":
                for sh in el:
                    if _local(sh.tag) == "sheet":
                        sheet_defs.append((sh.attrib.get("name", "Sheet"),
                                           sh.attrib.get("{%s}id" % NS_REL_DOC)))
        if not sheet_defs:
            sheet_defs = [("Sheet1", None)]
        for idx, (name, rid) in enumerate(sheet_defs, 1):
            target = rels.get(rid) or "worksheets/sheet%d.xml" % idx
            target = target.lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            ws = Worksheet(name)
            ws._shared = shared
            if target in names:
                _parse_sheet_xml(zf.read(target), ws)
            wb._sheets.append(ws)
    if read_only:
        # read-only workbooks are value-only; cells are still usable via iter_rows
        pass
    return wb
