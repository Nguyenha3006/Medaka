"""Tìm chữ mà người mở tệp không nhìn thấy: trùng hoặc gần trùng màu nền, trong suốt, quá nhỏ, nằm ngoài trang, bị che, ở slide bị ẩn.

Phần đọc tệp trong loi/ đã khóa và chỉ bắt chữ trắng tuyệt đối trên slide. Ở đây đọc lại chính tệp đó rồi gắn cờ "chu_an" cho dòng nào có chữ ẩn;
dòng có cờ này không tới AI, không vào bản cho giám khảo, và người xem lỗi thấy một cảnh báo. Chữ trắng trên nền tối là chữ thấy được.
"""
import colorsys
import ctypes
import io
import math
import re
from datetime import date, time, timedelta
from pathlib import Path

import pdfplumber
import pypdfium2
import pypdfium2.raw as pdfium
from lxml import etree
from openpyxl import load_workbook
from openpyxl.cell.cell import ERROR_CODES
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.formatting.rule import Rule
from openpyxl.formula import Tokenizer
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.styles import GradientFill
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.utils import column_index_from_string
from openpyxl.utils.datetime import to_excel
from openpyxl.worksheet.cell_range import CellRange, MultiCellRange
from openpyxl.worksheet.table import Table, TableStyleInfo
from PIL import Image, ImageChops, ImageDraw
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn

import split_lines as chia_dong
import pdf_lock as khoa_pdf
import chinese_text as tieng_trung
from doc_tep import _co_anh, _khung_chu, _trang_pdf
from shape_outlines import duong_bao
from so_cai import LoiSo

A, P = "{http://schemas.openxmlformats.org/drawingml/2006/main}", "{http://schemas.openxmlformats.org/presentationml/2006/main}"
TUONG_PHAN = 1.3   # dưới mức này mắt thường không đọc được; xám nhạt D9D9D9 trên nền trắng là 1,4
CO_SLIDE, CO_PDF = 5, 4   # cỡ chữ nhỏ hơn mức này (pt) thì không ai đọc được
THAY = "\ue000"
LUOI = [((i + 0.5) / 16, (j + 0.5) / 6) for i in range(16) for j in range(6)]   # các điểm đem so màu trong vùng có chữ
PT = 12700
NET_DAY = 6 * PT   # đường kẻ dày từ mức này trở lên thì che được chữ, hoặc làm nền cho chữ
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
TRONG_SUOT = (0, 0, 0, 0)
ANH_NEN = 64_000_000   # điểm ảnh; ảnh lớn hơn thì mở ra tốn vài trăm MB, để người mở trang xem
# Kiểu bảng có sẵn của PowerPoint mà tệp không ghi lại cách tô: Medium Style 2 (kiểu mặc định), và hai kiểu không tô.
BANG_CO_SAN = {"{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}": "accent1", "{21E4AEA4-8DFA-4A89-87EB-49C32662AFE0}": "accent2", "{F5AB1C69-6EDB-4FF4-983F-18BD219EF322}": "accent3", "{00A15C55-8517-42AA-B614-E9B94910E393}": "accent4",
               "{7DF18680-E054-41AD-8BC1-D1AEF772440D}": "accent5", "{93296810-A885-4BE3-A3E7-6D5BEEA58F35}": "accent6", "{073A0DAA-6AF3-43AB-8588-CEC1D06C72B9}": "dk1",
               "{2D5ABB26-0587-4C30-8999-92F81FD0307C}": None, "{5940675A-B579-460E-94D1-54222C63F5DA}": None}


def xet(ten, noi_dung, dong):
    """dong: các dòng doc_tep() đã tách từ chính tệp này. Trả danh sách cùng dạng, đã gắn cờ chữ ẩn."""
    duoi = Path(ten).suffix.lower()
    try:
        with tieng_trung.han(2 * tieng_trung.HAN_DOC, tieng_trung.cua_nop(ten, noi_dung)):   # còn phải vẽ trang và so màu nên lâu gấp đôi lõi
            if duoi not in (".pptx", ".pdf"):
                return _cat_dai(_bang_an(noi_dung, dong) if duoi == ".xlsx" else dong)
            cac = list((_pptx if duoi == ".pptx" else _pdf)(noi_dung))
    except Exception as e:
        if q := tieng_trung.qua_lon(e):
            raise LoiSo(f"{ten}: {q}.") from e
        raise
    return _cat_dai([{"tep": ten, "vi_tri": v, "chu": tieng_trung.chuan(c), "co": co, **({"bang": b} if b else {}), **({"dau_muc": them[0]} if them and them[0] else {})} for v, c, co, b, *them in cac])


DAI = 2000   # một dòng dài hơn mức này thì chia nhỏ: các mẫu tìm chữ chạy chậm dần theo độ dài dòng, và tệp cố ý làm dòng rất dài có thể làm máy đứng
_DAY_SO = re.compile(r"\d(?:[.,]?\d){39,}")   # không số liệu nào có tới 40 chữ số


def _cat_dai(dong):
    ra = []
    for d in dong:
        c = d["chu"]
        if len(c) >= 40:
            c = _DAY_SO.sub("(dãy số dài hơn 40 chữ số)", c)
        while len(c) > DAI:
            i = c.rfind(" ", DAI // 2, DAI)
            i = DAI if i < 0 else i
            ra.append({**d, "chu": c[:i].strip()})
            c = c[i:].strip()
        if c or not d["chu"]:
            ra.append(d if c == d["chu"] else {**d, "chu": c})
    return ra


def _gop(cac_dong, vi_tri):
    """Mọi chữ ẩn của một trang gộp thành một dòng, để người xem chỉ gặp một cảnh báo cho mỗi trang."""
    an, ra = [c for _, c, co, _ in cac_dong if co == "chu_an"], []
    for d in cac_dong:
        if d[2] != "chu_an":
            ra.append(d)
        elif an:
            ra.append((vi_tri, " / ".join(an), "chu_an", None))
            an = []
    return ra


# --- XLSX: hàng, cột, trang bị ẩn; chữ trùng màu ô, kể cả do định dạng có điều kiện; chữ quá nhỏ; định dạng ;;;; ô nằm dưới ô gộp

TRANG, DEN = (255,) * 3, (0,) * 3
CHU_DE = ("lt1", "dk1", "lt2", "dk2", *(f"accent{i}" for i in range(1, 7)), "hlink", "folHlink")   # thứ tự Excel đánh số màu chủ đề
MAU_TEN = {"BLACK": DEN, "WHITE": TRANG, "RED": (255, 0, 0), "GREEN": (0, 255, 0), "BLUE": (0, 0, 255), "YELLOW": (255, 255, 0), "MAGENTA": (255, 0, 255), "CYAN": (0, 255, 255)}
X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
HEP = 0.5   # cột hẹp hơn mức này (đơn vị của Excel) thì không thấy chữ nào
THUT = 40   # bậc thụt lề đẩy chữ đi xa hơn nửa màn hình; người làm bảng dùng một tới năm bậc. Mỗi bậc rộng chừng 1,3 chữ
NHIEU_VIEC = 2_000_000   # số lần so ô với vùng trong một tệp; tệp người làm ra không tới một phần mười
NHIEU_TINH = 60_000   # số công thức điều kiện tính thử trong một tệp; quá mức này thì coi là chưa chắc


def _mau_chu_de(wb):
    """Mười hai màu chủ đề của tệp. Không đọc được thì chỉ biết hai màu đầu là trắng và đen."""
    ra = [TRANG, DEN, *[None] * 10]
    try:
        bo = etree.fromstring(wb.loaded_theme, etree.XMLParser(resolve_entities=False, no_network=True)).find(f".//{A}clrScheme")
        for i, t in enumerate(CHU_DE):
            x = bo.find(A + t)[0]
            v = {"window": "FFFFFF", "windowText": "000000"}.get(x.get("val")) or x.get("lastClr") or x.get("val")
            ra[i] = tuple(bytes.fromhex(v))
    except (etree.XMLSyntaxError, TypeError, ValueError, AttributeError, IndexError):
        pass
    return ra


def _mau_o(m, mac_dinh, mau):
    """Màu (r, g, b) của chữ hay nền một ô. mau: (màu chủ đề, bảng màu đánh số). None là không tính được, coi như thấy được."""
    if m is None or m.type == "auto":
        return mac_dinh
    ra = None
    if m.type == "rgb" and re.fullmatch(r"[0-9A-Fa-f]{8}", str(m.rgb)):
        ra = tuple(bytes.fromhex(m.rgb[2:])) if m.rgb != "00000000" else mac_dinh
    elif m.type == "theme" and 0 <= m.theme < len(mau[0]):
        ra = mau[0][m.theme]
    elif m.type == "indexed":
        ra = {64: DEN, 65: TRANG}.get(m.indexed) or (tuple(bytes.fromhex(mau[1][m.indexed][-6:])) if 0 <= m.indexed < len(mau[1]) else None)
    if ra and m.tint:   # tint kéo màu về phía trắng hoặc đen
        h, l, s = colorsys.rgb_to_hls(*(k / 255 for k in ra))
        ra = tuple(255 * k for k in colorsys.hls_to_rgb(h, min(1, max(0, l * (1 + m.tint) if m.tint < 0 else l * (1 - m.tint) + m.tint)), s))
    return ra


def _nen_o(ve, mau):
    """Các màu có trong nền một ô: một màu, hai màu của hoa văn, hoặc các mốc của nền chuyển màu."""
    if isinstance(ve, GradientFill):
        return [_mau_o(k.color, TRANG, mau) for k in ve.stop] or [TRANG]
    if ve is None or ve.patternType in (None, "none"):
        return [TRANG]
    return [_mau_o(ve.fgColor, TRANG, mau)] if ve.patternType == "solid" else [_mau_o(ve.fgColor, DEN, mau), _mau_o(ve.bgColor, TRANG, mau)]


def _nen_dk(ve, mau):
    """Nền do định dạng có điều kiện: Excel ghi màu tô ở bgColor, vài phần mềm ghi ở fgColor. None là luật này không đổi nền."""
    if ve is None or isinstance(ve, GradientFill):
        return _nen_o(ve, mau) if ve else None
    cac = [_mau_o(m, None, mau) for m in (ve.bgColor, ve.fgColor) if m is not None and not (m.type == "rgb" and m.rgb == "00000000")]
    return (cac[:1] if ve.patternType in (None, "solid") else cac) or None


def _dau_so(gt):
    """'+', '-', '0' cho số và ngày; 'chu' cho chữ. Excel chọn phần nào của định dạng số theo dấu này."""
    if isinstance(gt, (int, float)) and not isinstance(gt, bool):
        return "+" if gt > 0 else "-" if gt < 0 else "0"
    return "+" if isinstance(gt, (date, time, timedelta)) else "chu"


def _o_an(dau, co, chu, nen, dinh_dang, mau):
    """Người mở tệp không thấy giá trị: chữ quá nhỏ, định dạng số không in gì, hoặc chữ trùng màu với mọi màu có trong nền."""
    if co and co < CO_PDF:
        return True
    tho = str(dinh_dang or "").split(";")
    phan = [re.sub(r'"|[_*].|\\ ', "", x).strip() for x in tho]
    i = (3 if len(phan) > 3 else None) if dau == "chu" else {"+": 0, "-": 1, "0": 2}[dau]
    i = 0 if dau != "chu" and i >= len(phan) else i
    if i is not None and dau != "0" and not phan[i] and dinh_dang:
        return True
    if m := re.match(r"\s*\[(?:(black|white|red|green|blue|yellow|magenta|cyan)|color ?(\d{1,2}))\]", tho[i or 0], re.I) if i is not None or phan[0].endswith(("General", "@")) else None:   # "[White]General"
        chu = MAU_TEN[m[1].upper()] if m[1] else tuple(bytes.fromhex(mau[1][int(m[2]) + 7][-6:])) if int(m[2]) + 7 < len(mau[1]) else chu
    return bool(chu) and all(n and _tuong_phan(chu, n) < TUONG_PHAN for n in nen)


# Tính thử công thức của định dạng có điều kiện. Chỉ biết phép tính và hàm thường gặp; gặp cái khác thì ném _ChuaBiet và nơi gọi coi là chưa chắc.
class _ChuaBiet(Exception):
    pass


LOI_O = object()   # ô hoặc phép tính đang báo lỗi, như #N/A
_BAC = {"=": 1, "<>": 1, "<": 1, ">": 1, "<=": 1, ">=": 1, "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5}


def _gt(v):
    return LOI_O if isinstance(v, str) and v in ERROR_CODES else to_excel(v) if isinstance(v, (date, time, timedelta)) else str(v) if isinstance(v, CellRichText) else v


def _la(v, kieu):
    """Đổi về số hoặc chữ như Excel tự đổi."""
    if kieu is str:
        return "" if v is None else str(v).upper() if isinstance(v, bool) else f"{v:.15g}" if isinstance(v, float) else str(v)
    try:
        return float(v or 0)
    except ValueError:
        return LOI_O


def _phep(p, a, b):
    if LOI_O in (a, b):
        return LOI_O
    if p == "&":
        return _la(a, str) + _la(b, str)
    if p in "+-*/^":
        a, b = _la(a, float), _la(b, float)
        try:
            v = LOI_O if LOI_O in (a, b) else a + b if p == "+" else a - b if p == "-" else a * b if p == "*" else a / b if p == "/" else a ** b
        except ArithmeticError:
            v = LOI_O
        return LOI_O if isinstance(v, complex) else v
    a, b = ({str: "", bool: False}.get(type(y), 0) if x is None else x for x, y in ((a, b), (b, a)))
    x, y = ((2, v) if isinstance(v, bool) else (1, v.casefold()) if isinstance(v, str) else (0, round(v, 9)) for v in (a, b))   # số đứng trước chữ, chữ đứng trước TRUE, FALSE
    return {"=": x == y, "<>": x != y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}[p]


def _tim(can, chu, tu=1):
    if re.search(r"[?*~]", _la(can, str)):
        raise _ChuaBiet
    i = _la(chu, str).casefold().find(_la(can, str).casefold(), int(_la(tu, float)) - 1)
    return i + 1 if i >= 0 else LOI_O


_HAM = {"TRUE": lambda: True, "FALSE": lambda: False, "NOT": lambda a: not a, "AND": lambda *a: all(a), "OR": lambda *a: any(a), "ISBLANK": lambda a: a is None, "ISNUMBER": lambda a: type(a) in (int, float),
        "ISTEXT": lambda a: isinstance(a, str), "ISNONTEXT": lambda a: not isinstance(a, str), "ISLOGICAL": lambda a: isinstance(a, bool), "LEN": lambda a: len(_la(a, str)), "TRIM": lambda a: " ".join(_la(a, str).split()),
        "UPPER": lambda a: _la(a, str).upper(), "LOWER": lambda a: _la(a, str).lower(), "LEFT": lambda a, n=1: _la(a, str)[:int(n)], "RIGHT": lambda a, n=1: _la(a, str)[-int(n):] if n else "", "EXACT": lambda a, b: _la(a, str) == _la(b, str),
        "SEARCH": _tim, "ABS": lambda a: abs(_la(a, float)), "MOD": lambda a, b: _la(a, float) % _la(b, float), "ISEVEN": lambda a: int(_la(a, float)) % 2 == 0, "ISODD": lambda a: int(_la(a, float)) % 2 == 1}


def _tinh(ct, o, goc, gia_tri):
    """Giá trị của công thức ct tại ô o. goc: (hàng, cột) góc trên trái của vùng áp luật, vì ô ghi trong công thức tính lệch theo góc này."""
    if len(ct) > 500:
        raise _ChuaBiet
    ds = [t for t in Tokenizer("=" + ct.lstrip("=")).items if t.type != "WHITE-SPACE"][::-1]

    def o_nhac(s):
        m = re.fullmatch(r"(\$?)([A-Z]{1,3})(\$?)(\d{1,7})", s)
        if not m:
            raise _ChuaBiet
        return _gt(gia_tri.get((int(m[4]) + (0 if m[3] else o.row - goc[0]), column_index_from_string(m[2]) + (0 if m[1] else o.column - goc[1]))))

    def doc(bac=0):
        t = ds.pop()
        if t.type == "OPERATOR-PREFIX":
            v = _phep(t.value, 0, doc(9))
        elif t.type == "OPERAND":
            v = (t.value[1:-1].replace('""', '"') if t.subtype == "TEXT" else float(t.value) if t.subtype == "NUMBER" else t.value.upper() == "TRUE" if t.subtype == "LOGICAL" else LOI_O if t.subtype == "ERROR" else o_nhac(t.value))
        elif t.type == "PAREN" and t.subtype == "OPEN":
            v = doc()
            ds.pop()
        elif t.type == "FUNC" and t.subtype == "OPEN":
            v = ham(t.value[:-1].upper().removeprefix("_XLFN."))
        else:
            raise _ChuaBiet
        while ds and ds[-1].type in ("OPERATOR-INFIX", "OPERATOR-POSTFIX"):
            if ds[-1].type == "OPERATOR-POSTFIX":
                ds.pop()
                v = _phep("/", v, 100)
            elif (b := _BAC.get(ds[-1].value, 0)) > bac:
                v = _phep(ds.pop().value, v, doc(b))
            else:
                break
        return v

    def ham(ten):
        dau = []
        while not (ds[-1].type == "FUNC" and ds[-1].subtype == "CLOSE"):
            if ds[-1].type == "SEP":
                ds.pop()
            dau.append(None if ds[-1].type == "SEP" or ds[-1].type == "FUNC" and ds[-1].subtype == "CLOSE" else doc())
        ds.pop()
        if ten in ("ISERROR", "ISERR", "ISNA"):   # ISNA chỉ đúng với #N/A, còn ở đây không giữ loại lỗi
            if ten != "ISERROR" and dau[0] is LOI_O:
                raise _ChuaBiet
            return dau[0] is LOI_O
        if ten == "IFERROR":
            return dau[1] if dau[0] is LOI_O else dau[0]
        if ten == "IF":
            return LOI_O if dau[0] is LOI_O else dau[1] if dau[0] else dau[2] if len(dau) > 2 else False
        if ten in ("ROW", "COLUMN") and not dau:
            return o.row if ten == "ROW" else o.column
        if ten not in _HAM:
            raise _ChuaBiet
        try:
            return LOI_O if LOI_O in dau else _HAM[ten](*dau)
        except (ArithmeticError, ValueError):
            return LOI_O
    v = doc()
    if ds:
        raise _ChuaBiet
    return v


class _Trang:
    """Một trang tính: các ô có thật và mọi thứ quyết định người mở tệp có thấy ô đó không."""

    def __init__(self, wb, ws, mau, nho):
        self.wb, self.mau, self.nho, self.hang = wb, mau, nho, list(tieng_trung.hang_that(ws, True))
        bo = ws.bo_doc
        co = lambda x, k: x.get(k) in ("1", "true")  # noqa: E731
        self.kin, kho = ws.sheet_state != "visible", bo.__dict__.get("sheet_format")
        self.cot, co_ghi, self.rong = set(), set(), {}
        for d in bo.column_dimensions.values():
            cot = range(int(d["min"]), min(int(d.get("max", d["min"])), 16384) + 1)
            co_ghi.update(cot)
            if d.get("width") is not None:
                self.rong.update(dict.fromkeys(cot, float(d["width"])))
            if co(d, "hidden") or d.get("width") is not None and float(d["width"]) < HEP:
                self.cot.update(cot)
        if kho is not None and kho.defaultColWidth is not None and kho.defaultColWidth < HEP:   # trang đặt sẵn mọi cột rộng 0, trừ cột ghi riêng
            self.cot |= set(range(1, 16385)) - co_ghi
        thap = kho is not None and kho.customHeight and kho.defaultRowHeight is not None and kho.defaultRowHeight < 2
        self.hang_an = {i for i, _ in self.hang if (d := bo.row_dimensions.get(str(i), {})) is not None and (co(d, "hidden") or (float(d["ht"]) < 2 if d.get("ht") is not None else thap))}
        self.hang_dk = {int(i) for i, d in bo.row_dimensions.items() if co(d, "hidden")}
        # Ba loại vùng: ô gộp, bảng có kiểu (Excel tự tô nền khi mở, tệp không ghi màu đó vào ô), định dạng có điều kiện.
        vung = [(k.min_row, k.min_col, k.max_row, k.max_col, "gop", None) for g in (bo.merged_cells.mergeCell if bo.merged_cells else ()) for k in (CellRange(g.ref),)]
        vung += [(k.min_row, k.min_col, k.max_row, k.max_col, "bang", t) for t in self._bang(ws, bo) for k in (CellRange(t.ref),)]
        for cac, luat in self._dieu_kien(bo):
            goc = min(k.min_row for k in cac), min(k.min_col for k in cac)
            vung += [(k.min_row, k.min_col, k.max_row, k.max_col, "dk", (q, goc)) for k in cac for q in luat]
        self.vung = self._theo_hang(sorted(vung, key=lambda v: v[0]))
        self.gia_tri = {(o.row, o.column): o.value for _, h in self.hang for o in h} if any(v[4] == "dk" for v in vung) else {}

    def _bang(self, ws, bo):
        if not bo.tables.tablePart:
            return []
        noi = get_dependents(self.wb._archive, get_rels_path(ws._worksheet_path))
        return [Table.from_tree(etree.fromstring(self.wb._archive.read(noi.get(t.id).target), etree.XMLParser(resolve_entities=False, no_network=True))) for t in bo.tables.tablePart]

    def _dieu_kien(self, bo):
        """[(các vùng, các luật có thể làm đổi cách hiện của ô)], cả kiểu cũ lẫn kiểu mới ghi ở phần mở rộng của trang."""
        ra = []
        for cf in bo.formatting:
            for q in cf.rules:
                q.dxf = self.wb._differential_styles[q.dxfId] if q.dxfId is not None and q.dxfId < len(self.wb._differential_styles.styles) else None
            ra.append((list(cf.sqref.ranges), cf.rules))
        for e in bo.mo_rong.iter(f"{X14}conditionalFormatting") if bo.mo_rong is not None else ():
            luat = []
            for x in e.iter(f"{X14}cfRule"):
                q = Rule(type=x.get("type"), priority=int(x.get("priority", "0")), operator=x.get("operator"), formula=[f.text or "" for f in x.iter(f"{XM}f")], stopIfTrue=x.get("stopIfTrue") in ("1", "true"))
                q.dxf = DifferentialStyle.from_tree(d) if (d := x.find(f"{X14}dxf")) is not None else None
                luat.append(q)
            ra.append((list(MultiCellRange(e.findtext(f"{XM}sqref") or "").ranges), luat))
        dung = lambda q: q.dxf and (q.dxf.font and q.dxf.font.color or q.dxf.fill or q.dxf.numFmt) or q.colorScale or any(k is not None and k.showValue is False for k in (q.dataBar, q.iconSet))  # noqa: E731
        return [(cac, luat) for cac, ds in ra if cac and (luat := [q for q in ds if dung(q)])]

    def _theo_hang(self, vung):
        """{số hàng: các vùng chạm hàng đó}, chỉ tính những hàng có ô."""
        ra, mo, k, viec = {}, [], 0, 0
        for i, hang in self.hang if vung else ():
            while k < len(vung) and vung[k][0] <= i:
                mo.append(vung[k])
                k += 1
            mo = [v for v in mo if v[2] >= i]
            if mo:
                ra[i] = mo
            viec += len(mo) * len(hang)
            if viec > NHIEU_VIEC:
                raise tieng_trung.QuaLon("bảng tính có quá nhiều vùng gộp ô hoặc định dạng có điều kiện. Bỏ bớt định dạng rồi nộp lại")
        return ra

    def _bi_day(self, o, chu, co, gop, ke):
        """Thụt lề hoặc "thu nhỏ cho vừa ô" làm chữ ra khỏi chỗ nhìn thấy. ke: ô bên phải có chữ, nên chữ không tràn sang được."""
        khoa = "lề", o._style_id
        if khoa not in self.nho:
            a = o.alignment
            self.nho[khoa] = (a.indent or 0, bool(a.shrink_to_fit) and not a.wrap_text) if a else (0, False)
        thut, thu = self.nho[khoa]
        if not thut and not thu:
            return False
        rong = sum(self.rong.get(c, 8.43) for c in (range(gop[1], gop[3] + 1) if gop else (o.column,)))
        return thut >= THUT or ke and 1.3 * thut >= rong or thu and (co or 11) * max(0, rong - 1.3 * thut) / max(1, len(chu)) < 1.5

    def _nen_bang(self, t, o):
        """Nền do kiểu bảng tô ở ô này; (None,) là tô đậm, None là không tô hoặc tô nhạt. Chỗ nào tô đậm thì lấy theo màu Excel hiện ra ở cả 60 kiểu có sẵn."""
        k, r = t.tableStyleInfo or TableStyleInfo(name="TableStyleMedium2"), CellRange(t.ref)   # tệp không ghi kiểu thì coi như kiểu mặc định của Excel
        dau, tong = o.row == r.min_row and t.headerRowCount != 0, o.row == r.max_row and bool(t.totalsRowCount)
        ria = [ten for ten, co, cot in (("firstColumn", k.showFirstColumn, r.min_col), ("lastColumn", k.showLastColumn, r.max_col)) if co and o.column == cot]
        if m := re.fullmatch(r"TableStyle(Light|Medium|Dark)(\d+)", k.name or ""):
            so = int(m[2])
            dam = {"Light": dau and 8 <= so <= 14, "Medium": dau and so <= 21 or ria and 8 <= so <= 21 or tong and 8 <= so <= 14, "Dark": dau and so <= 11 or so <= 7}[m[1]]
            return (None,) if dam else None
        kieu = self._kieu_rieng().get(k.name, {})
        for ten in ["headerRow"] * dau + ["totalRow"] * tong + ria:
            if ten in kieu:
                return kieu[ten]
        soc = [x for x, co in (("firstRowStripe", k.showRowStripes), ("secondRowStripe", k.showRowStripes), ("firstColumnStripe", k.showColumnStripes), ("secondColumnStripe", k.showColumnStripes)) if co and x in kieu]
        return (None,) if soc else kieu.get("wholeTable")   # không tính ô rơi vào sọc nào

    def _kieu_rieng(self):
        """{tên kiểu bảng tự đặt: {phần của bảng: các màu nền}}, chỉ các phần có tô nền."""
        if "kiểu bảng" not in self.nho:
            goc, dxf, ra = etree.fromstring(self.wb._archive.read("xl/styles.xml"), etree.XMLParser(resolve_entities=False, no_network=True)), self.wb._differential_styles, {}
            for k in goc.iterfind("{*}tableStyles/{*}tableStyle"):
                for x in k:
                    so = int(x.get("dxfId") or -1)
                    if 0 <= so < len(dxf.styles) and (nen := _nen_dk(dxf[so].fill, self.mau)):
                        ra.setdefault(k.get("name"), {})[x.get("type")] = tuple(nen)
            self.nho["kiểu bảng"] = ra
        return self.nho["kiểu bảng"]

    def _dung(self, q, goc, o):
        """Luật q có áp vào ô o không. None: máy không tính được."""
        so_, self.nho["tinh"] = _dau_so(o.value) != "chu", self.nho.get("tinh", 0) + 1
        if q.type in ("colorScale", "dataBar", "iconSet", "top10", "aboveAverage", "timePeriod"):
            return so_ and (True if q.type in ("colorScale", "dataBar", "iconSet") else None)
        if self.nho["tinh"] > NHIEU_TINH:
            return None
        try:
            gt = [_tinh(f, o, goc, self.gia_tri) for f in q.formula or ()]
            if q.type == "cellIs":
                x = _gt(o.value)
                if q.operator in ("between", "notBetween"):
                    trong = any(_phep(">=", x, a) is True and _phep("<=", x, b) is True for a, b in (gt[:2], gt[1::-1]))
                    return trong == (q.operator == "between") and LOI_O not in (x, *gt)
                p = {"equal": "=", "notEqual": "<>", "lessThan": "<", "lessThanOrEqual": "<=", "greaterThan": ">", "greaterThanOrEqual": ">="}[q.operator]
                return _phep(p, x, gt[0]) is True
            if gt and q.type not in ("duplicateValues", "uniqueValues"):
                return gt[0] is not LOI_O and bool(_la(gt[0], float) is not LOI_O and gt[0])
            if q.text and (v := _la(_gt(o.value), str).casefold()) is not None:
                c = q.text.casefold()
                return {"containsText": c in v, "notContainsText": c not in v, "beginsWith": v.startswith(c), "endsWith": v.endswith(c)}.get(q.type)
        except Exception:   # công thức sai cú pháp, hoặc dùng thứ máy chưa biết
            pass
        return None

    def _an(self, o, co, chu, luat, nen_bang):
        """Ô có bị giấu không khi đúng các luật này được áp. luat xếp theo thứ tự ưu tiên: luật đứng trước quyết trước."""
        dau, dinh_dang, nen = _dau_so(o.value), o.number_format, None
        mau_chu = None
        for q in luat:
            if dau != "chu" and any(k is not None and k.showValue is False for k in (q.dataBar, q.iconSet)):
                return True   # chỉ hiện thanh màu hoặc biểu tượng, không hiện số
            if q.colorScale and nen is None:
                nen = [_mau_o(m, None, self.mau) for m in q.colorScale.color]
            if q.dxf:
                mau_chu = mau_chu or q.dxf.font and _mau_o(q.dxf.font.color, None, self.mau)
                nen = nen or _nen_dk(q.dxf.fill, self.mau)
                dinh_dang = q.dxf.numFmt.formatCode if q.dxf.numFmt and dinh_dang == o.number_format else dinh_dang
        if nen is None:
            nen = nen_bang if nen_bang and getattr(o.fill, "patternType", None) in (None, "none") and not isinstance(o.fill, GradientFill) else _nen_o(o.fill, self.mau)
        return _o_an(dau, co, mau_chu or chu, nen, dinh_dang, self.mau)

    def _thay(self, o, co, chu, dk, nen_bang):
        """'an', 'hien' hoặc 'chua_ro'."""
        khoa = o._style_id, _dau_so(o.value), co, chu, nen_bang
        def thu(luat):
            k = (*khoa, *(id(q) for q in luat))
            if k not in self.nho:
                self.nho[k] = self._an(o, co, chu, luat, nen_bang)
            return self.nho[k]
        dk = sorted(dk, key=lambda x: x[0].priority or 0)
        moi = lambda ds: [[q for j, q in enumerate(ds) if n >> j & 1] for n in range(2 ** len(ds))]  # noqa: E731
        if len(dk) <= 5 and len({thu(x) for x in moi([q for q, _ in dk])}) == 1:   # luật nào áp cũng ra như nhau, không cần tính công thức
            return "an" if thu([]) else "hien"
        chac, ngo = [], []
        for q, goc in dk:
            kq = self._dung(q, goc, o)
            if kq is not False:
                chac.append(q)
                ngo += [q] * (kq is None)
            if kq and q.stopIfTrue:
                break
        cach = {thu([q for q in chac if q not in bo]) for bo in moi(ngo[:5])}
        return "chua_ro" if len(cach) > 1 else "an" if cach.pop() else "hien"

    def xet(self):
        """[(số hàng, [chữ còn thấy], [cột ẩn], [chữ ẩn], [chữ chưa chắc])] của các hàng có gì đó không thấy."""
        for i, hang in self.hang:
            tieng_trung.con_gio()
            con, cot, an, ngo = [], [], [], []
            vung, co_chu = self.vung.get(i, ()), {o.column for o in hang if o.value is not None}
            for o in hang:
                if o.value is None:
                    continue
                cua = [v for v in vung if v[1] <= o.column <= v[3]]
                gop = next((v for v in cua if v[4] == "gop"), None)
                kin, chu = self.kin or i in self.hang_an or o.column in self.cot, str(o.value).replace("x005F_", "")
                if gop:   # chữ của ô gộp hiện ở góc trên trái và trải ra cả vùng; giá trị ghi ở các ô khác trong vùng thì không ai thấy
                    kin = self.kin or (o.row, o.column) != gop[:2] or all(c in self.cot for c in range(gop[1], gop[3] + 1)) or i in self.hang_an and all(r in self.hang_dk for r in range(gop[0] + 1, gop[2] + 1))
                dk, nen_bang = [v[5] for v in cua if v[4] == "dk"], next((n for v in cua if v[4] == "bang" and (n := self._nen_bang(v[5], o))), None)
                f = o.font
                goc = f and f.sz, f and _mau_o(f.color, DEN, self.mau) if f and f.color else DEN
                if kin or self._bi_day(o, chu, goc[0], gop, (gop[3] if gop else o.column) + 1 in co_chu):
                    tt = "an"
                elif isinstance(o.value, CellRichText):   # một ô có nhiều đoạn chữ, mỗi đoạn một màu
                    doan = [(str(x), self._thay(o, *((x.font.sz or goc[0], _mau_o(x.font.color, DEN, self.mau) if x.font.color else goc[1]) if isinstance(x, TextBlock) else goc), dk, nen_bang)) for x in o.value]
                    if giau := "".join(c for c, t in doan if t == "an").strip():
                        chu = "".join(c for c, t in doan if t != "an").strip()
                        an.append(giau)
                        if not chu:
                            cot.append(o.column)
                            continue
                    tt = "chua_ro" if any(t == "chua_ro" and c.strip() for c, t in doan) else "hien"
                else:
                    tt = self._thay(o, *goc, dk, nen_bang)
                if tt == "an":
                    cot.append(o.column)
                    an.append(chu)
                else:
                    con.append(chu)
                    ngo += [chu] * (tt == "chua_ro")
            if an or ngo:
                yield i, con, cot, an, ngo


def _bang_an(noi_dung, dong):
    """Tách ô người mở tệp không thấy ra khỏi các dòng. Mỗi trang tính gộp thành một dòng có cờ, để người xem chỉ gặp một cảnh báo."""
    hien, an, ngo = {}, {}, {}   # {"Trang, hàng 3": (chữ còn thấy, các cột ẩn)}, {trang: [chữ ẩn]}, {trang: [chữ chưa chắc]}
    try:
        wb = load_workbook(io.BytesIO(noi_dung), data_only=True, read_only=True, rich_text=True)
        mau, nho = (_mau_chu_de(wb), wb._colors), {}
        for ws in wb:
            for i, con, cot, a, n in _Trang(wb, ws, mau, nho).xet():
                if a:
                    hien[f"{ws.title}, hàng {i}"] = " | ".join(con), cot
                    an.setdefault(ws.title, []).append(" | ".join(a))
                if n:
                    hien.setdefault(f"{ws.title}, hàng {i}", (None, []))
                    ngo.setdefault(ws.title, []).append(" | ".join(n))
        wb.close()
    except tieng_trung.QuaLon:
        raise
    except Exception:   # lõi đã mở được tệp này theo cách khác; không soi được thì để như cũ
        return dong
    ra, da = [], set()
    for d in dong:
        if d["vi_tri"] not in hien or d["co"] is not None:
            ra.append(d)
            continue
        trang = d["vi_tri"].rsplit(", hàng ", 1)[0]
        chu, cot = hien[d["vi_tri"]]
        if chu is None:
            ra.append(d)
        elif chu:
            ra.append({**d, "chu": chu, "cot_an": cot})
        if trang not in da:
            da.add(trang)
            if trang in an:
                ra.append({**d, "chu": " / ".join(an[trang]), "co": "chu_an"})
            if trang in ngo:   # máy không chắc người xem thấy chữ này: vẫn đọc như lời của đội, nhưng nhờ người mở trang ra xem
                ra.append({**d, "chu": " / ".join(ngo[trang]), "co": "khong_doc_duoc"})
    return ra


# --- PPTX: tính màu chữ, màu nền và các hình nằm trên từ tệp

def _sang(mau):
    x = [v / 255 for v in mau[:3]]
    return sum(k * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), x))


def _tuong_phan(a, b):
    x, y = sorted((_sang(a), _sang(b)))
    return (y + 0.05) / (x + 0.05)


def _chong(duoi, tren):
    """Màu nhìn thấy khi đặt lớp tren (r, g, b, độ đục) lên màu duoi. None là không tính được màu."""
    if tren is None or duoi is None and tren[3] < 0.95:
        return None
    return tuple(t * tren[3] + d * (1 - tren[3]) for t, d in zip(tren, duoi or tren))


def _bi_tat(e):
    """Hình này, hoặc nhóm chứa nó, đã bị tắt hiện."""
    while e is not None:
        if e.tag in (f"{P}sp", f"{P}graphicFrame", f"{P}pic", f"{P}cxnSp", f"{P}grpSp") and any(x.get("hidden") in ("1", "true") for x in e[0].iter(f"{P}cNvPr")):
            return True
        e = e.getparent()
    return False


def _noi(p, q):
    """Làm phép đổi q rồi tới p. Mỗi phép đổi là (a, b, c, d, e, f): x' = ax + cy + e, y' = bx + dy + f."""
    return (p[0] * q[0] + p[2] * q[1], p[1] * q[0] + p[3] * q[1], p[0] * q[2] + p[2] * q[3], p[1] * q[2] + p[3] * q[3], p[0] * q[4] + p[2] * q[5] + p[4], p[1] * q[4] + p[3] * q[5] + p[5])


class _O:
    """Khung của một hình trên slide: đã xoay, đã lật, đã qua các nhóm chứa nó."""

    def __init__(self, f):
        self.f, self.dt = f, f[0] * f[3] - f[1] * f[2]
        goc = [self.ra(u, v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
        self.hop = (*(min(p[i] for p in goc) for i in (0, 1)), *(max(p[i] for p in goc) for i in (0, 1)))
        self.w, self.h = math.hypot(*f[:2]), math.hypot(*f[2:4])

    def ra(self, u, v):
        a, b, c, d, e, f = self.f
        return a * u + c * v + e, b * u + d * v + f

    def vao(self, x, y):
        a, b, c, d, e, f = self.f
        return (d * (x - e) - c * (y - f)) / self.dt, (a * (y - f) - b * (x - e)) / self.dt

    def chu(self, x, y):
        """Điểm (x, y) tính từ góc trên trái của khung chữ -> điểm trên slide. Hình lật gương thì chữ trong đó không bị viết ngược."""
        dau = -1 if self.dt < 0 else 1
        (tx, ty), (a, b, c, d) = self.ra(0.5, 0.5), self.f[:4]
        p, q = dau * (x - self.w / 2) / self.w, (y - self.h / 2) / self.h
        return tx + a * p + c * q, ty + b * p + d * q

    def phan(self, x0, y0, x1, y1):
        """Khung con, toạ độ tính theo tỉ lệ của khung này."""
        return _O(_noi(self.f, (x1 - x0, 0, 0, y1 - y0, x0, y0)))


class _Slide:
    """Màu của một slide: chủ đề, nền, và các hình nằm dưới, nằm trên một khung chữ.

    Mỗi cách tô là một hàm (u, v) -> (r, g, b, độ đục), với u, v từ 0 tới 1 trong khung của hình; trả None khi không tính được màu.
    """

    def __init__(self, s, kho, trang):
        self.s, self.bo_cuc, self.cai, self.kho, self.trang = s, s.slide_layout, s.slide_layout.slide_master, kho, trang
        self.phan_chu_de = self.cai.part.part_related_by(RT.THEME)
        if self.phan_chu_de.partname not in kho:
            kho[self.phan_chu_de.partname] = etree.fromstring(self.phan_chu_de.blob)
        self.chu_de = kho[self.phan_chu_de.partname]
        doi = next((m for x in (s, self.bo_cuc) if (m := x._element.find(f"{P}clrMapOvr/{A}overrideClrMapping")) is not None), None)
        self.doi_ten = dict((doi if doi is not None else self.cai._element.find(f"{P}clrMap")).attrib)
        hien = lambda x: x._element.get("showMasterSp") not in ("0", "false")  # noqa: E731
        duoi = [*(self._phang(self.cai.shapes, True) if hien(self.bo_cuc) else ()), *self._phang(self.bo_cuc.shapes, True)] if hien(s) else []
        self.tren = self._phang(s.shapes)
        self.giu = []   # giữ các phần tử đã dùng id() làm khóa, để id không bị dùng lại cho phần tử khác
        self.khung = {id(e): k for e, _, k in self.tren}
        nen = self._nen_slide() or (lambda u, v: (255, 255, 255, 1))
        # Mỗi lớp: (phần tử, hình chữ nhật bao quanh, hàm (x, y) trên slide -> màu, có nét vẽ mà máy không biết). Xếp từ dưới lên trên.
        self.lop = [(None, (0, 0, *trang), lambda x, y: nen(x / trang[0], y / trang[1]), False), *(x for h in [*duoi, *self.tren] for x in self._lop(*h))]
        self.nho = {}

    # Màu
    def mau(self, cha, ph=None):
        """Phần tử chứa một màu (solidFill, fontRef, gs, bgRef) -> (r, g, b, độ đục), None nếu không tính được. ph: màu thay cho phClr trong kiểu có sẵn."""
        e = next((x for x in cha if isinstance(x.tag, str) and x.tag.endswith("Clr")), None)
        if e is None:
            return None
        loai, v = e.tag.rsplit("}", 1)[1], e.get("val", "")
        if loai == "srgbClr":
            goc = v
        elif loai == "sysClr":
            goc = e.get("lastClr") or {"window": "FFFFFF", "windowText": "000000"}.get(v)
        elif loai == "prstClr":
            goc = {"white": "FFFFFF", "black": "000000", "snow": "FFFAFA", "ivory": "FFFFF0", "whiteSmoke": "F5F5F5", "ghostWhite": "F8F8FF"}.get(v)
        elif loai == "scrgbClr":
            goc = "".join(f"{round(255 * min(1, max(0, int(e.get(k).rstrip('%')) / 100000)) ** (1 / 2.2)):02X}" for k in "rgb")
        elif loai == "schemeClr":
            x = self.chu_de.find(f".//{A}clrScheme/{A}{self.doi_ten.get(v, v)}")
            m = ph if v == "phClr" else self.mau(x) if x is not None else None
            goc = "".join(f"{round(k):02X}" for k in m[:3]) if m else None
        else:
            goc = None
        if not goc or not re.fullmatch(r"[0-9A-Fa-f]{6}", goc):
            return None
        rgb, duc = [int(goc[i:i + 2], 16) for i in (0, 2, 4)], 1.0
        for k in e:
            n, t = int(str(k.get("val", "100000")).rstrip("%") or 0) / 100000, k.tag.rsplit("}", 1)[1]
            if t == "alpha":
                duc = n
            elif t in ("lumMod", "shade"):
                rgb = [x * n for x in rgb]
            elif t == "lumOff":
                rgb = [x + 255 * n for x in rgb]
            elif t == "tint":
                rgb = [x * n + 255 * (1 - n) for x in rgb]
        return (*(min(255, max(0, x)) for x in rgb), duc)

    def son(self, e, phan, ph=None):
        """Phần tử có thể chứa kiểu tô -> hàm tô; None là không tô; False là không ghi gì, phải xem chỗ kế thừa. phan: phần của tệp chứa ảnh được nhắc tới."""
        for x in e if e is not None else ():
            t = x.tag.rsplit("}", 1)[1] if isinstance(x.tag, str) else ""
            if t == "solidFill":
                m = self.mau(x, ph)
                return lambda u, v: m
            if t == "gradFill":
                return self._doi_mau(x, ph)
            if t == "blipFill":
                return self._anh(x, phan)
            if t == "grpFill":   # tô theo nhóm chứa hình này
                nhom = _to_tien(e.getparent().getparent(), f"{P}grpSp")
                return self.son(nhom.find(f"{P}grpSpPr"), phan, ph) or None if nhom is not None else None
            if t == "pattFill":   # hoa văn hai màu: nhìn từ xa là màu ở giữa
                hai = [self.mau(k, ph) if (k := x.find(A + z)) is not None else None for z in ("fgClr", "bgClr")]
                m = None if None in hai else tuple((a + b) / 2 for a, b in zip(*hai))
                return lambda u, v: m
            if t == "noFill":
                return None
        return False

    def _doi_mau(self, x, ph):
        """Tô chuyển màu, theo đúng hướng: chữ trắng ở đầu tối thì thấy, ở đầu sáng thì không."""
        moc = sorted(((int(g.get("pos", "0").rstrip("%")) / 100000, self.mau(g, ph)) for g in x.iter(f"{A}gs")), key=lambda g: g[0])
        if not moc or any(m is None for _, m in moc):
            return lambda u, v: None
        lin = x.find(f"{A}lin")
        goc = math.radians(int(lin.get("ang", "0")) / 60000) if lin is not None else 0
        cx, cy = math.cos(goc), math.sin(goc)
        dai = abs(cx) + abs(cy)

        def f(u, v):
            t = 0.5 + ((u - 0.5) * cx + (v - 0.5) * cy) / dai if x.find(f"{A}path") is None else 2 * max(abs(u - 0.5), abs(v - 0.5))
            sau = next((i for i, (p, _) in enumerate(moc) if p >= t), len(moc) - 1)
            (p0, m0), (p1, m1) = moc[max(0, sau - 1)], moc[sau]
            k = min(1, max(0, (t - p0) / (p1 - p0))) if p1 > p0 else 1
            return tuple(a + (b - a) * k for a, b in zip(m0, m1))
        return f

    def _anh(self, x, phan):
        """Tô bằng ảnh: lấy đúng màu của ảnh ở từng điểm. Ảnh không mở được, hoặc có hiệu ứng đổi màu, thì không tính được màu."""
        blip = x.find(f"{A}blip")
        ma = blip is not None and blip.get(qn("r:embed"))
        if not ma or any(k.tag.rsplit("}", 1)[1] in ("biLevel", "clrChange", "fillOverlay") for k in blip if isinstance(k.tag, str)):
            return lambda u, v: None
        try:
            tep = phan.related_part(ma)
        except KeyError:   # tệp nhắc tới một ảnh không có trong đó
            return lambda u, v: None
        if tep.partname not in self.kho:
            self.kho[tep.partname] = _thu_nho(tep.blob, self.kho)
        anh = self.kho[tep.partname]
        if anh is None:
            return lambda u, v: None
        duc = next((int(k.get("amt", "100000").rstrip("%")) / 100000 for k in blip if k.tag == f"{A}alphaModFix"), 1)
        cat = x.find(f"{A}srcRect")
        l, t, r, b = (int((cat.get(k, "0") if cat is not None else "0").rstrip("%")) / 100000 for k in "ltrb")
        gian = x.find(f"{A}stretch/{A}fillRect")   # số âm là ảnh tràn ra ngoài khung, số dương là ảnh nằm lọt bên trong
        gl, gt, gr, gb = (int((gian.get(k, "0") if gian is not None else "0").rstrip("%")) / 100000 for k in "ltrb")
        if gl + gr >= 1 or gt + gb >= 1:
            return lambda u, v: None
        lum = blip.find(f"{A}lum")
        sang, gat = (int(lum.get(k, "0").rstrip("%")) / 100000 if lum is not None else 0 for k in ("bright", "contrast"))
        gat = 1 + gat if gat < 0 else 1 / max(0.01, 1 - gat)
        chinh = lambda m: [min(255, max(0, (k - 127.5) * gat + 127.5 + 255 * sang)) for k in m]  # noqa: E731
        rong, cao, diem = *anh.size, anh.load()
        hai = blip.find(f"{A}duotone")   # ảnh hai màu: chỗ tối thành màu đầu, chỗ sáng thành màu sau
        hai = [self.mau([k]) for k in hai] if hai is not None else []
        if len(hai) == 1 or None in hai:
            return lambda u, v: None

        def f(u, v):
            u, v = (u - gl) / (1 - gl - gr), (v - gt) / (1 - gt - gb)
            if not (-0.001 <= u <= 1.001 and -0.001 <= v <= 1.001):
                return TRONG_SUOT
            m = diem[min(rong - 1, max(0, int((l + u * (1 - l - r)) * rong))), min(cao - 1, max(0, int((t + v * (1 - t - b)) * cao)))]
            if lum is not None:
                m = (*chinh(m[:3]), m[3])
            if hai:
                k = _sang(m)
                return (*(a + (b - a) * k for a, b in zip(hai[0][:3], hai[1][:3])), m[3] / 255 * duc)
            return (*m[:3], m[3] / 255 * duc)
        return f

    def _kieu_san(self, nhom, i, ref, phan):
        """Kiểu tô có sẵn của chủ đề. ref: phần tử nhắc tới kiểu đó và mang màu thay cho phClr."""
        ds, ph = self.chu_de.find(f".//{A}{nhom}"), self.mau(ref)
        if ds is None or not 0 <= i < len(ds):
            return lambda u, v: ph
        hop = etree.Element("x")
        hop.append(etree.fromstring(etree.tostring(ds[i])))
        return self.son(hop, phan, ph) or None

    def _to_hinh(self, sh):
        e = sh._element
        if e.tag == f"{P}pic":
            return self.son(e, sh.part) or (lambda u, v: None)
        if e.tag not in (f"{P}sp", f"{P}cxnSp"):
            return None
        t = self.son(e.find(f"{P}spPr"), sh.part)
        if t is not False:
            return t
        kieu = e.find(f"{P}style/{A}fillRef")
        if kieu is not None:
            i = int(kieu.get("idx", "0"))
            return None if i in (0, 1000) else self._kieu_san("fillStyleLst", i - 1, kieu, self.phan_chu_de)
        nen = getattr(sh, "_base_placeholder", None) if sh.is_placeholder else None
        return self._to_hinh(nen) if nen is not None else None

    def _lop(self, e, sh, o):
        """Các lớp màu của một hình: phần tô, rồi nét viền dày. Hình không tô gì hoặc đã tắt hiện thì không có lớp nào."""
        if not o or _bi_tat(e):
            return
        if e.tag == f"{P}graphicFrame":
            if getattr(sh, "has_table", False) and sh.has_table:
                t, mo = self._to_bang(sh, o), False
            else:
                t, mo = self._to_bieu_do(sh), True   # biểu đồ, SmartArt: không biết cột, đường nằm chỗ nào
            yield e, o.hop, lambda x, y: t(*self._trong_khung(o.vao(x, y))), mo
            return
        bao, na = self._duong_bao(e, o), None
        if (t := self._to_hinh(sh)) and o.w > 2 and o.h > 2 and not (bao and len(bao[0]) < 3):
            if bao:
                na = self._mat_na(bao).load()

            def to(x, y):
                u, v = o.vao(x, y)
                if not (0 <= u < 1 and 0 <= v < 1) or na and not na[int(u * 96), int(v * 96)]:
                    return TRONG_SUOT
                if bao is False and (2 * u - 1) ** 2 + (2 * v - 1) ** 2 > 0.3:
                    return None   # hình lạ: chỉ chắc phần giữa, không biết đường bao tới đâu
                return t(u, v)
            yield e, o.hop, to, False
        ln = e.find(f"{P}spPr/{A}ln")
        day = int(ln.get("w", "0")) if ln is not None else 0
        if day >= NET_DAY and (son := self.son(ln, sh.part)) is not None:
            m = son(0.5, 0.5) if son else self.mau(k) if (k := e.find(f"{P}style/{A}lnRef")) is not None else None
            net = [[o.ra(*p) for p in ([*d, d[0]] if len(d) > 2 and e.tag != f"{P}cxnSp" else d)] for d in (bao or [[(0, 0), (1, 0), (1, 1), (0, 1)]])]
            doan = [(p, q) for d in net for p, q in zip(d, d[1:])]
            if len(doan) <= 400:
                yield e, (*(k - day / 2 for k in o.hop[:2]), *(k + day / 2 for k in o.hop[2:])), lambda x, y: m if any(_cach(x, y, p, q) <= day / 2 for p, q in doan) else TRONG_SUOT, False

    @staticmethod
    def _trong_khung(p):
        return tuple(min(0.9999, max(0, k)) for k in p)

    def _to_bieu_do(self, sh):
        """Nền của biểu đồ nếu tệp có ghi; không ghi thì biểu đồ trong suốt. SmartArt và đối tượng nhúng cũng coi như trong suốt."""
        if not getattr(sh, "has_chart", False):
            return lambda u, v: TRONG_SUOT
        goc = sh.chart._chartSpace
        ngoai, trong = self.son(goc.find(f"{C}spPr"), sh.chart.part), self.son(goc.find(f"{C}chart/{C}plotArea/{C}spPr"), sh.chart.part)
        return ngoai or ((lambda u, v: None) if trong else (lambda u, v: TRONG_SUOT))

    def _duong_bao(self, e, o):
        """[đường khép kín] của hình; None là hình phủ kín khung; False là hình máy không biết."""
        g = e.find(f"{P}spPr/{A}prstGeom")
        if g is not None:
            chinh = {k.get("name"): int(m[1]) for k in g.iter(f"{A}gd") if (m := re.fullmatch(r"val (-?\d+)", k.get("fmla", "")))}
            return duong_bao(g.get("prst", ""), max(o.w, 1), max(o.h, 1), chinh)
        ve = e.find(f"{P}spPr/{A}custGeom")
        return self._ve_tay(ve, o) if ve is not None else None

    def _mat_na(self, bao):
        """Ảnh 96x96, chỗ nào khác 0 là chỗ được tô. Khung viền có lỗ ở giữa thì chữ ở giữa không nằm trên hình."""
        khoa = ("mat_na", tuple(map(tuple, bao)))
        if khoa not in self.kho:
            na = Image.new("1", (96, 96))
            for d in bao:
                if len(d) > 2:
                    m = Image.new("1", (96, 96))
                    ImageDraw.Draw(m).polygon([(x * 96, y * 96) for x, y in d], fill=1)
                    na = ImageChops.logical_xor(na, m)
            self.kho[khoa] = na
        return self.kho[khoa]

    def _ve_tay(self, ve, o):
        """Đường bao của hình vẽ tự do. False nếu không vẽ lại được."""
        khoa = etree.tostring(ve)
        if khoa not in self.kho:
            ra = []
            try:
                for p in ve.iter(f"{A}path"):
                    if p.get("fill") == "none":
                        continue
                    w, h = int(p.get("w", "0")) or o.w, int(p.get("h", "0")) or o.h
                    diem = lambda k: [(int(x.get("x")) / w, int(x.get("y")) / h) for x in k.iter(f"{A}pt")]  # noqa: E731
                    for k in p:
                        d = diem(k)
                        if k.tag == f"{A}moveTo":
                            ra.append(d)
                        elif k.tag in (f"{A}cubicBezTo", f"{A}quadBezTo"):
                            a = [ra[-1][-1], *d]
                            if len(a) == 3:
                                a = [a[0], *(tuple(z + 2 / 3 * (g - z) for z, g in zip(q, a[1])) for q in (a[0], a[2])), a[2]]
                            ra[-1] += [tuple(sum(c * q[i] for c, q in zip(((1 - s) ** 3, 3 * s * (1 - s) ** 2, 3 * s * s * (1 - s), s ** 3), a)) for i in (0, 1)) for s in (0.25, 0.5, 0.75, 1)]
                        elif k.tag == f"{A}arcTo":
                            rx, ry, dau, quet = int(k.get("wR")) / w, int(k.get("hR")) / h, *(math.radians(int(k.get(z)) / 60000) for z in ("stAng", "swAng"))
                            x, y = ra[-1][-1][0] - rx * math.cos(dau), ra[-1][-1][1] - ry * math.sin(dau)
                            ra[-1] += [(x + rx * math.cos(dau + quet * i / 12), y + ry * math.sin(dau + quet * i / 12)) for i in range(1, 13)]
                        else:
                            ra[-1] += d
            except (ValueError, TypeError, IndexError):
                ra = False
            self.kho[khoa] = ra
        return self.kho[khoa]

    # Bảng
    def _phan_bang(self, tbl):
        """Kiểu bảng ghi trong tệp: hàm (hàng, cột) -> các phần của kiểu đó, từ ưu tiên cao xuống thấp."""
        pr = tbl.find(f"{A}tblPr")
        co = lambda k: pr is not None and pr.get(k) in ("1", "true")  # noqa: E731
        ma, hang, cot = pr.findtext(f"{A}tableStyleId") if pr is not None else None, len(tbl.findall(f"{A}tr")), len(tbl.findall(f"{A}tblGrid/{A}gridCol"))
        kieu = next((k for k in self._cac_kieu_bang() if k.get("styleId") == ma), None)
        if kieu is None and ma in BANG_CO_SAN:
            kieu = _kieu_bang_san(BANG_CO_SAN[ma])

        def f(r, c):
            ten = [("firstRow", r == 0), ("lastRow", r == hang - 1), ("firstCol", c == 0), ("lastCol", c == cot - 1)]
            ten = [k for k, dung in ten if dung and co(k)]
            if co("bandRow") and "firstRow" not in ten:
                ten.append("band1H" if (r - co("firstRow")) % 2 == 0 else "band2H")
            return None if kieu is None and ma else [x for k in [*ten, "wholeTbl"] if kieu is not None and (x := kieu.find(A + k)) is not None]
        return f

    def _cac_kieu_bang(self):
        if "kieu_bang" not in self.kho:
            self.kho["kieu_bang"] = next(([*etree.fromstring(r.target_part.blob)] for r in self.cai.part.package.main_document_part.rels.values() if r.reltype == RT.TABLE_STYLES), [])
        return self.kho["kieu_bang"]

    def _to_o(self, tc, phan_kieu, phan):
        """Hàm tô của một ô. None là ô không tô."""
        t = self.son(tc.find(f"{A}tcPr"), phan)
        if t is not False:
            return t
        if phan_kieu is None:
            return lambda u, v: None   # kiểu bảng có sẵn mà tệp không ghi lại màu
        for k in phan_kieu:
            if (f := k.find(f"{A}tcStyle/{A}fill")) is not None and (t := self.son(f, phan)) is not False:
                return t
        return None

    def _to_bang(self, sh, khung):
        tbl = sh._element.find(f".//{A}tbl")
        kieu, x, y, o = self._phan_bang(tbl), [0], [0], {}
        for g in tbl.findall(f"{A}tblGrid/{A}gridCol"):
            x.append(x[-1] + int(g.get("w", "0")))
        for r, tr in enumerate(tbl.findall(f"{A}tr")):
            y.append(y[-1] + int(tr.get("h", "0")))
            for c, tc in enumerate(tr.findall(f"{A}tc")):
                o[r, c] = self._to_o(tc, kieu(r, c), sh.part)
        for r, tr in enumerate(tbl.findall(f"{A}tr")):
            for c, tc in enumerate(tr.findall(f"{A}tc")):
                cuoi = x[min(len(x) - 1, c + int(tc.get("gridSpan", "1")))], y[min(len(y) - 1, r + int(tc.get("rowSpan", "1")))]
                self.giu.append(tc)
                self.khung[id(tc)] = khung.phan(x[c] / max(khung.w, 1), y[r] / max(khung.h, 1), cuoi[0] / max(khung.w, 1), cuoi[1] / max(khung.h, 1))
                self.khung[id(tc), "chu"] = kieu(r, c) or []
                if tc.get("hMerge") in ("1", "true") or tc.get("vMerge") in ("1", "true"):
                    o[r, c] = next((o[i, j] for i in range(r, -1, -1) for j in range(c, -1, -1) if (t := tbl[tbl.index(tbl.find(f"{A}tr")) + i].findall(f"{A}tc")[j]).get("hMerge") is None and t.get("vMerge") is None), None)

        def f(u, v):
            r, c = (next((i for i in range(len(m) - 1) if m[i + 1] >= w * m[-1]), len(m) - 2) for m, w in ((y, v), (x, u)))
            t = o.get((r, c))
            return t(0.5, 0.5) if t else (0, 0, 0, 0)
        return f

    def _phang(self, cac_hinh, cua_mau=False, doi=(1, 0, 0, 1, 0, 0)):
        """[(phần tử, hình, khung)] từ dưới lên trên, tính cả hình trong nhóm. Ô giữ chỗ của bố cục mẫu không hiện trên slide nên bỏ. doi: phép đổi từ toạ độ trong nhóm ra slide."""
        ra = []
        for h in _cac_hinh(cac_hinh):
            if cua_mau and h.is_placeholder:
                continue
            xf = next((x for x in (h._element.find(f"{P}{k}/{A}xfrm") for k in ("spPr", "grpSpPr")) if x is not None), None)
            lat = [xf is not None and xf.get(k) in ("1", "true") for k in ("flipH", "flipV")]
            try:
                l, t, w, c = (int(x) for x in (h.left, h.top, h.width, h.height))
            except TypeError:
                o = None
            else:
                if (b := h._element.find(f"{A}graphic/{A}graphicData/{A}tbl")) is not None:   # PowerPoint vẽ bảng theo tổng các cột và các hàng; số ghi ở khung ngoài có thể sai
                    w, c = sum(int(g.get("w", "0")) for g in b.iter(f"{A}gridCol")) or w, sum(int(r.get("h", "0")) for r in b.findall(f"{A}tr")) or c
                goc = math.radians(getattr(h, "rotation", 0) or 0)
                w, c, cos, sin, lx, ly = max(w, 1), max(c, 1), math.cos(goc), math.sin(goc), *(-1 if k else 1 for k in lat)
                p = (w * lx * cos, w * lx * sin, -c * ly * sin, c * ly * cos)
                o = _O(_noi(doi, (*p, l + w / 2 - (p[0] + p[2]) / 2, t + c / 2 - (p[1] + p[3]) / 2)))
            if h._element.tag == f"{P}grpSp":
                con = xf is not None and [xf.find(A + k) for k in ("chOff", "chExt")]
                if o and con and None not in con and (cx := int(con[1].get("cx"))) and (cy := int(con[1].get("cy"))):
                    ra += self._phang(h.shapes, cua_mau, _noi(o.f, (1 / cx, 0, 0, 1 / cy, -int(con[0].get("x")) / cx, -int(con[0].get("y")) / cy)))
                else:
                    ra += self._phang(h.shapes, cua_mau, doi)
            else:
                ra.append((h._element, h, o if o and o.dt else None))
        return ra

    def _nen_slide(self):
        for x in (self.s, self.bo_cuc, self.cai):
            bg = x._element.find(f"{P}cSld/{P}bg")
            if bg is None:
                continue
            if (pr := bg.find(f"{P}bgPr")) is not None:
                return self.son(pr, x.part)
            ref = bg.find(f"{P}bgRef")
            i = int(ref.get("idx", "0"))
            return self._kieu_san("bgFillStyleLst", i - 1001, ref, self.phan_chu_de) if i > 1000 else self._kieu_san("fillStyleLst", i - 1, ref, self.phan_chu_de)
        return None

    # Chữ
    def _ppr(self, doan):
        """Phần định dạng đoạn. Nhớ của đoạn đang xét: đoạn không có phần này thì mỗi lần tìm là đi qua mọi mẩu chữ trong đoạn."""
        nho = self.nho.get("pPr")
        if not nho or nho[0] is not doan:
            nho = self.nho["pPr"] = doan, doan.find(f"{A}pPr")
        return nho[1]

    def _kieu_chu(self, sh, tc, doan, run):
        """Các chỗ quy định kiểu chữ, từ gần tới xa."""
        muc = int((pr.get("lvl") if (pr := self._ppr(doan)) is not None else None) or 0) + 1
        if run is not None:
            yield run.find(f"{A}rPr")
        if tc is not None:
            for k in self.khung.get((id(tc), "chu"), ()):
                yield k.find(f"{A}tcTxStyle")
        if sh is None or tc is not None:
            return
        khoa = "kiểu", id(sh._element), muc
        if khoa not in self.nho:   # mọi đoạn trong khung dùng chung; hỏi python-pptx từng đoạn thì slide 4.000 dòng mất nửa phút
            self.giu.append(sh._element)
            self.nho[khoa] = list(self._kieu_hinh(sh, muc))
        yield from self.nho[khoa]

    def _kieu_hinh(self, sh, muc):
        """Phần quy định kiểu chữ nằm ở hình, ở ô giữ chỗ của bố cục và ở slide mẫu."""
        la_o = sh._element.tag == f"{P}sp" and sh.is_placeholder
        x = sh
        while x is not None:
            yield x._element.find(f"{P}txBody/{A}lstStyle/{A}lvl{muc}pPr/{A}defRPr")
            if (f := x._element.find(f"{P}style/{A}fontRef")) is not None:
                yield f
            x = getattr(x, "_base_placeholder", None) if la_o else None
        loai = str(sh.placeholder_format.type) if la_o else ""
        ten = "titleStyle" if "TITLE" in loai and "SUB" not in loai else "bodyStyle" if la_o else "otherStyle"
        yield self.cai._element.find(f"{P}txStyles/{P}{ten}/{A}lvl{muc}pPr/{A}defRPr")

    def _co(self, sh, tc, doan, run):
        return next((int(k.get("sz")) / 100 for k in self._kieu_chu(sh, tc, doan, run) if k is not None and k.get("sz")), None)

    def _vung(self, sh, tc, doan, run=None):
        """(khung, vùng trong khung mà đoạn chữ này chiếm), ước theo cỡ chữ, số chữ, cách canh. Khung chữ thường rộng hơn chữ nhiều nên không lấy cả khung.

        Đoạn chỉ có một dòng thì tính riêng chỗ của run: một câu có thể nửa trắng trên nền tối, nửa đen trên nền sáng."""
        khung = self.khung.get(id(tc)) if tc is not None else self.khung.get(id(sh._element)) if sh is not None else None
        if not khung:
            return None, None
        than = doan.getparent()
        if ("khung", id(than)) not in self.nho:
            x, bp = sh if tc is None else None, [than.find(f"{A}bodyPr")] if tc is None else [tc.find(f"{A}tcPr")]
            while tc is None and x is not None and x._element.tag == f"{P}sp" and x.is_placeholder and (x := getattr(x, "_base_placeholder", None)) is not None:
                bp.append(x._element.find(f"{P}txBody/{A}bodyPr"))
            self.giu.append(than)
            self.nho["khung", id(than)] = bp
        bp = self.nho["khung", id(than)]
        lay = lambda ten, macdinh: next((b.get(ten) for b in bp if b is not None and b.get(ten)), macdinh)  # noqa: E731
        if lay("vert", "horz") != "horz":
            return khung, (0, 0, khung.w, khung.h)
        ten = ("marL", "marT", "marR", "marB") if tc is not None else ("lIns", "tIns", "rIns", "bIns")
        l, t, r, b = (int(lay(k, d)) for k, d in zip(ten, ("91440", "45720", "91440", "45720")))
        thu = next((int(k.get("fontScale", "100000").rstrip("%")) / 100000 for z in bp if z is not None and (k := z.find(f"{A}normAutofit")) is not None), 1)
        cot, ho = max(1, int(lay("numCol", "1"))) if tc is None else 1, int(lay("spcCol", "0"))
        rong = max((khung.w - l - r - (cot - 1) * ho) / cot, PT)
        khong_xuong_dong = lay("wrap", "square") == "none"
        if id(than) not in self.nho:   # xếp cả khung chữ một lần rồi nhớ lại
            self.giu.append(than)
            self.nho[id(than)] = self._xep(sh, tc, than, rong, thu, khong_xuong_dong)
        cac_doan, y = self.nho[id(than)]
        *cac, chay = cac_doan[doan]
        if run is not None and len(chay) > 1 and cac[4] == 1:
            cac[4:] = chay[run]
        else:
            cac[4:] = 0, None
        neo, tren, cao = lay("anchor", "t"), t, khung.h - t - b
        lech = 0
        if cot > 1 and cao > 0:   # chữ chảy hết cột này mới sang cột sau
            thu_tu = min(cot - 1, int(cac[0] // cao))
            lech, cac[:2], y = thu_tu * (rong + ho), [k - thu_tu * cao for k in cac[:2]], min(y, cao)
        elif thu == 1 and y > cao > 0 and any(z is not None and z.find(f"{A}normAutofit") is not None for z in bp):   # PowerPoint sẽ tự thu chữ cho vừa khung
            cac[:2], y = [k * cao / y for k in cac[:2]], cao
        tren += {"ctr": (cao - y) / 2, "b": cao - y}.get(neo, 0)
        canh = pr.get("algn") if (pr := self._ppr(doan)) is not None else None
        canh = canh or next((c for k in self._kieu_chu(sh, tc, doan, None) if k is not None and k.tag == f"{A}defRPr" and (c := k.getparent().get("algn"))), "l")
        trai = l + lech + {"ctr": (rong - cac[2]) / 2, "r": rong - cac[2]}.get(canh, cac[3]) + cac[4]
        return khung, (trai, tren + cac[0], trai + max(cac[2] if cac[5] is None else cac[5], PT), tren + cac[1])

    def _xep(self, sh, tc, than, rong, thu, khong_xuong_dong):
        """Xếp các đoạn của một khung chữ: ({đoạn: [từ y, tới y, bề ngang, lề trái, số dòng, {run: (chỗ bắt đầu trong dòng, bề ngang)}]}, tổng chiều cao)."""
        ra, y = {}, 0
        for stt, d in enumerate(than.findall(f"{A}p")):
            tieng_trung.con_gio()
            chay = [k for k in d if k.tag in (f"{A}r", f"{A}fld", f"{A}br")]
            co = max([self._co(sh, tc, d, k) or 18 for k in chay if k.tag != f"{A}br"] or [18]) * thu * PT
            pr = self._ppr(d)
            le = int(pr.get("marL", "0")) if pr is not None else 0
            truoc, sau, cao_dong = (self._gian(pr, k, co) for k in ("spcBef", "spcAft", "lnSpc"))
            cao_dong = cao_dong or 1.2 * co
            y += (truoc or 0) if stt else 0
            dai, cho_run = [0], {}
            for k in chay:
                if k.tag == f"{A}br":
                    dai.append(0)
                else:
                    cho_run[k] = dai[-1], (be := _be(k, co))
                    dai[-1] += be
            cho = max(rong - le, PT)
            dong = sum(1 if khong_xuong_dong else max(1, math.ceil(z / cho)) for z in dai)
            ra[d] = [y, y + dong * cao_dong, max(dai) if khong_xuong_dong else min(cho, max(dai)), le, dong, cho_run]
            y += dong * cao_dong + (sau or 0)
        return ra, y

    @staticmethod
    def _gian(pr, ten, co):
        """Khoảng cách trước, sau đoạn hoặc giữa hai dòng, nếu tệp có ghi."""
        k = pr.find(A + ten) if pr is not None else None
        if k is None or not len(k):
            return None
        v = int(k[0].get("val", "0").rstrip("%"))
        return v * PT / 100 if k[0].tag == f"{A}spcPts" else v / 100000 * co * 1.2

    def _nen_va_che(self, sh, tc, doan, run):
        """Ở từng điểm trong vùng chữ: (màu nền ngay dưới chữ, các lớp nằm trên chữ, nền có nét vẽ mà máy không biết); None là điểm nằm ngoài slide."""
        khung, vung = self._vung(sh, tc, doan, run)
        cuoi = self.nho.get("nền")   # các run của một đoạn đi liền nhau, nên chỉ nhớ lần tính cuối; nhớ mọi dòng thì tốn 25 kB một dòng
        if cuoi and cuoi[0] is doan and cuoi[1] == vung:
            return cuoi[2]
        ra, goc = [], sh._element if sh is not None else None
        if vung is None:
            ra = [(None, [], False)]
        else:
            i = max((n for n, x in enumerate(self.lop) if x[0] is goc), default=None)   # chữ nằm trên cả phần tô lẫn viền của chính hình đó
            if i is None:   # hình không tô gì: đứng ngay trên các lớp vẽ trước nó
                truoc = {id(e) for e, _, _ in self.tren[:next((n for n, h in enumerate(self.tren) if h[0] is goc), len(self.tren))]}
                cua_slide = {id(e) for e, _, _ in self.tren}
                i = max(n for n, x in enumerate(self.lop) if x[0] is None or id(x[0]) in truoc or id(x[0]) not in cua_slide)
            diem = [khung.chu(vung[0] + u * (vung[2] - vung[0]), vung[1] + v * (vung[3] - vung[1])) for u, v in LUOI]
            bao = [f(p[k] for p in diem) for f in (min, max) for k in (0, 1)]
            gan = [(n, k, f, mo) for n, (_, k, f, mo) in enumerate(self.lop) if k[0] <= bao[2] and k[2] >= bao[0] and k[1] <= bao[3] and k[3] >= bao[1]]
            hop = self.khung[id(goc)].hop
            trong = [max(0, min(self.trang[k], hop[k + 2]) - max(0, hop[k])) for k in (0, 1)]
            # Khung nằm trong slide mà chữ ước ra thấy tràn ra ngoài một ít thì có thể do ước dư: xem như chữ nằm sát mép.
            keo = trong[0] * trong[1] >= 0.5 * (hop[2] - hop[0]) * (hop[3] - hop[1]) and all(-0.25 * z <= k <= 1.25 * z for k, z in zip(khung.chu(*vung[:2]), self.trang))
            for x, y in diem:
                if keo:
                    x, y = (min(self.trang[k] - 1, max(0, z)) for k, z in enumerate((x, y)))
                if not (0 <= x < self.trang[0] and 0 <= y < self.trang[1]):
                    ra.append(None)
                    continue
                nen, tren, la = (255, 255, 255), [], False
                for n, k, f, mo in gan:
                    if k[0] <= x < k[2] and k[1] <= y < k[3]:
                        m = f(x, y)
                        if n > i:
                            tren.append(m)
                        else:
                            nen, la = _chong(nen, m), mo or la and not (m and m[3] >= 0.95)
                ra.append((nen, tren, la))
        self.nho["nền"] = doan, vung, ra
        return ra

    def xet(self, sh, tc, doan, run):
        """'an', 'hien' hoặc 'chua_ro'."""
        mau = co = vien = None   # mau, vien: danh sách màu; [None] là có tô mà không tính được; [] là không tô
        for k in self._kieu_chu(sh, tc, doan, run):
            if k is None:
                continue
            if co is None and k.get("sz"):
                co = int(k.get("sz")) / 100
            if vien is None and (ln := k.find(f"{A}ln")) is not None:
                vien = self._cac_mau(ln) if int(ln.get("w", "9525")) >= 3175 else []
            if mau is None:
                mau = [m] if k.tag in (f"{A}fontRef", f"{A}tcTxStyle") and (m := self.mau(k)) else None if k.tag in (f"{A}fontRef", f"{A}tcTxStyle") else self._cac_mau(k)
        if co is not None and co < CO_SLIDE:
            return "an"
        if mau is None:
            x = self.chu_de.find(f".//{A}clrScheme/{A}{self.doi_ten.get('tx1', 'dk1')}")
            mau = [self.mau(x) if x is not None else None]
        pr = run.find(f"{A}rPr")
        if pr is not None and pr.find(f"{A}hlinkClick") is not None and not any(x.get("val") == "tx" for x in pr.iter("{http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor}hlinkClr")):
            x = self.chu_de.find(f".//{A}clrScheme/{A}{self.doi_ten.get('hlink', 'hlink')}")   # chữ có liên kết luôn mang màu liên kết của chủ đề
            mau = [self.mau(x) if x is not None else None]
        mau = [*mau, *(vien or []), *self._bong(pr)]
        if not mau:
            return "an"   # chữ rỗng ruột, không viền
        to = run.find(f"{A}rPr/{A}highlight")
        to = self.mau(to) if to is not None else (0, 0, 0, 0)
        diem, cuoi = self._nen_va_che(sh, tc, doan, run), self.nho.get("thấy")   # mẩu chữ liền trước cùng chỗ, cùng màu thì khỏi so lại
        if not cuoi or cuoi[0] is not diem or cuoi[1:3] != (mau, to):
            cuoi = self.nho["thấy"] = diem, mau, to, [self._thay_o_diem(d, mau, to) for d in diem]
        kq = cuoi[3]
        che, thay, n = kq.count("che"), kq.count(True), len(kq)
        if che >= 0.6 * n or che + kq.count(False) >= 0.75 * n:
            return "an"
        return "hien" if thay >= 0.5 * n and che < 0.3 * n else "chua_ro"

    def _bong(self, pr):
        """Màu bóng hoặc quầng sáng quanh chữ, nếu đủ đậm để viền chữ nổi lên."""
        ds = [k for t in ("outerShdw", "glow") for k in pr.iter(A + t)] if pr is not None else []
        return [m for k in ds if (m := self.mau(k)) and m[3] >= 0.3 and int(k.get("blurRad", "0")) <= 12 * PT]

    def _cac_mau(self, k):
        f = self.son(k, self.s.part)
        if f is False:
            return None
        return [f(u, 0.5) for u in (0.1, 0.5, 0.9)] if f else []

    @staticmethod
    def _thay_o_diem(diem, mau, to):
        """True: thấy chữ. False: không thấy. "che": có lớp che kín ở trên. None: không tính được."""
        if diem is None:
            return False
        nen, tren, la = diem
        if any(m and m[3] >= 0.9 for m in tren):
            return "che"
        if None in tren:
            return None
        nen, ro = _chong(nen, to), None
        for m in mau:
            chu = _chong(nen, m) if m else None
            if nen is None or chu is None:
                continue
            a, b = nen, chu
            for t in tren:
                a, b = _chong(a, t), _chong(b, t)
            if _tuong_phan(a, b) >= TUONG_PHAN:
                return True
            ro = False
        return ro if None not in mau and not la else None


def _be(k, co):
    """Bề ngang ước chừng của một run."""
    return sum(1 if ord(c) > 0x2E80 else 0.5 for c in "".join(k.itertext(f"{A}t"))) * co


def _cach(x, y, p, q):
    """Khoảng cách từ điểm (x, y) tới đoạn thẳng pq."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t = min(1, max(0, ((x - p[0]) * dx + (y - p[1]) * dy) / (dx * dx + dy * dy))) if dx or dy else 0
    return math.hypot(x - p[0] - t * dx, y - p[1] - t * dy)


def _cac_hinh(cac_hinh):
    """Các hình của một slide hoặc một nhóm. Hình PowerPoint ghi kèm bản cho máy cũ (mc:AlternateContent) thì lấy bản PowerPoint sẽ hiện."""
    for e in cac_hinh._element if hasattr(cac_hinh, "_element") else ():
        cac = [e]
        if e.tag == f"{MC}AlternateContent":
            cac = next(([*x] for x in (*e.findall(f"{MC}Choice"), *e.findall(f"{MC}Fallback")) if len(x)), [])
        for k in cac:
            if k.tag in (f"{P}sp", f"{P}pic", f"{P}cxnSp", f"{P}grpSp", f"{P}graphicFrame"):
                yield cac_hinh._shape_factory(k)


def _thu_nho(du_lieu, kho):
    """Ảnh thu nhỏ để lấy màu. None nếu không mở được, là ảnh vẽ (EMF, WMF), hoặc quá nhiều điểm ảnh. kho["diem"]: số điểm ảnh đã mở trong tệp này."""
    try:
        with Image.open(io.BytesIO(du_lieu), formats=("PNG", "JPEG", "GIF", "BMP", "TIFF", "WEBP")) as anh:
            anh.draft("RGB", (400, 400))
            kho["diem"] = kho.get("diem", 0) + anh.width * anh.height
            if anh.width * anh.height > ANH_NEN or kho["diem"] > 8 * ANH_NEN:
                return None
            anh = anh.convert("RGBA")
            anh.thumbnail((160, 160))
            return anh
    except Exception:
        return None


def _kieu_bang_san(mau):
    """Dựng lại kiểu Medium Style 2: hàng đầu tô màu chính chữ trắng, các hàng dưới tô nhạt. None là kiểu không tô."""
    phan = lambda ten, chu, to: f'<{ten}><tcTxStyle><schemeClr val="{chu}"/></tcTxStyle><tcStyle><fill>{to}</fill></tcStyle></{ten}>'  # noqa: E731
    if mau is None:
        return etree.fromstring(f'<tblStyle xmlns="{A[1:-1]}">{phan("wholeTbl", "tx1", "<noFill/>")}</tblStyle>')
    dam, nhat = f'<solidFill><schemeClr val="{mau}"/></solidFill>', lambda n: f'<solidFill><schemeClr val="{mau}"><tint val="{n}"/></schemeClr></solidFill>'  # noqa: E731
    return etree.fromstring(f'<tblStyle xmlns="{A[1:-1]}">' + phan("wholeTbl", "dk1", nhat(20000)) + phan("band1H", "dk1", nhat(40000)) + "".join(phan(k, "lt1", dam) for k in ("firstRow", "lastRow", "firstCol", "lastCol")) + "</tblStyle>")


def _to_tien(e, *the):
    while e is not None and e.tag not in the:
        e = e.getparent()
    return e


def _pptx(noi_dung):
    bai, kho = Presentation(io.BytesIO(noi_dung)), {}
    trang = (bai.slide_width, bai.slide_height)
    for i, s in enumerate(bai.slides, 1):
        vt, slide_an = f"slide {i} ({s.shapes.title.text if s.shapes.title else ''})", s._element.get("show") in ("0", "false")
        sl, hinh, ds, ngo = None, {}, [], []
        try:
            sl = _Slide(s, kho, trang)
            hinh = {id(e): h for e, h, _ in sl.tren}
        except Exception:   # tệp lạ, không tính được màu: giữ cách cũ và nhờ người mở trang đó
            sl = None
        for doan, la_bang in _khung_chu(s.shapes):
            chu = " | ".join(d.text.strip() for d in doan) if la_bang else doan[0].text.strip()
            if not chu:
                continue
            tt = set()
            for d in doan:
                tieng_trung.con_gio()
                sp, o = _to_tien(d._p, f"{P}sp", f"{P}graphicFrame"), _to_tien(d._p, f"{A}tc")
                for r in d._p.iter(f"{A}r", f"{A}fld"):
                    tieng_trung.con_gio()
                    if not "".join(r.itertext(f"{A}t")).strip():
                        continue
                    try:
                        x = sl.xet(hinh.get(id(sp)), o, d._p, r) if sl else "chua_ro"
                    except Exception:
                        x = "chua_ro"
                    if x == "chua_ro" and not sl:   # không tính được gì về slide này: như cách cũ, chữ trắng hẳn thì coi là ẩn
                        x = "an" if _trang_han(r) else "hien"
                    if _bi_tat(sp):
                        x = "an"
                    tt.add(x)
            ds.append((vt, chu, "chu_an" if slide_an or "an" in tt else None, None))
            if "chua_ro" in tt and ds[-1][2] is None:
                ngo.append(chu)
        if slide_an:
            yield from _gop(ds, vt)
            continue
        if not sl or not any(c and co is None for _, c, co, _ in ds):
            ds.append((vt, "", "khong_doc_duoc", None))
        elif _co_anh(s.shapes):
            ds.append((vt, "", "anh_chua_doc", None))
        if ngo and sl:   # máy không chắc người xem thấy chữ này: vẫn đọc như lời của đội, nhưng nhờ người mở trang ra xem
            ds.append((vt, " / ".join(ngo), "khong_doc_duoc", None))
        yield from _gop(ds, vt)


def _trang_han(r):
    m = r.find(f"{A}rPr/{A}solidFill/{A}srgbClr")
    return m is not None and m.get("val", "").upper() == "FFFFFF"


# --- PDF: vẽ trang ra ảnh rồi xem chỗ có chữ có thật sự hiện chữ không

def _pdf(noi_dung):
    """Chỉ giữ khóa pdfium lúc mở, lúc vẽ và soát từng trang, lúc đóng. pdfplumber đọc lâu hơn nhiều mà không cần khóa."""
    with tieng_trung.giu(khoa_pdf.KHOA):
        ve = pypdfium2.PdfDocument(noi_dung)
    try:
        with pdfplumber.open(io.BytesIO(noi_dung)) as f:
            for i, trang in enumerate(f.pages):
                yield from chia_dong.xep(trang, _gop(_mot_trang(trang, ve, i), f"trang {i + 1}"))
    finally:
        with tieng_trung.giu(khoa_pdf.KHOA):
            ve.close()


def _mot_trang(trang, ve, so):
    vt = f"trang {so + 1}"
    chu = trang.extract_text() or ""
    if not chu.strip():
        return [(vt, "", "khong_doc_duoc", None)]
    goc, hong = _trang_pdf(trang, chu), False
    try:
        an = _chu_an_pdf(trang, ve, so)
    except tieng_trung.QuaLon:
        raise
    except Exception:
        an, hong = [], True
    co = [False] * len(goc)
    if an:
        # Đổi từng chữ ẩn thành một dấu riêng rồi tách câu lại: câu nào có dấu này là câu có chữ ẩn. Dấu câu giữ nguyên nên cách tách không đổi.
        for c in an:
            c["text"] = THAY
        moi = trang.filter(lambda o: True)   # trang cũ còn nhớ chữ đã tách lần trước
        thay = _trang_pdf(moi, moi.extract_text() or "")
        if len(thay) == len(goc) and any(THAY in c for c, _ in thay):
            co = [(n := c.count(THAY)) >= 3 or n * 2 > sum(x.isalnum() for x in c.replace(THAY, "")) + n for c, _ in thay]
        else:
            hong = True
    ds = [(vt, c, "chu_an" if a else None, b) for (c, b), a in zip(goc, co)]
    if hong or not any(x[2] is None for x in ds):
        ds.append((vt, "", "khong_doc_duoc", None))
    elif trang.images:
        ds.append((vt, "", "anh_chua_doc", None))
    return ds


def _ve_trang(ve, ty):
    """Như ve.render(scale=ty), nhưng dừng được giữa chừng: một trang có thể vẽ một ảnh lớn cả nghìn lần."""
    w, h = (max(1, math.ceil(k * ty)) for k in ve.get_size())
    het_gio = []

    def nghi(_):
        try:
            tieng_trung.con_gio()
        except tieng_trung.QuaLon as e:
            het_gio.append(e)
        return bool(het_gio)
    ham = pdfium.IFSDK_PAUSE(1)
    ham.NeedToPauseNow = type(ham.NeedToPauseNow)(nghi)
    anh = pypdfium2.PdfBitmap.new_native(w, h, pdfium.FPDFBitmap_BGR)
    try:
        anh.fill_rect((255, 255, 255, 255), 0, 0, w, h)
        with tieng_trung.han(6):
            pdfium.FPDF_RenderPageBitmap_Start(anh, ve, 0, 0, w, h, 0, pdfium.FPDF_ANNOT, ctypes.byref(ham))
            pdfium.FPDF_RenderPage_Close(ve)
        if het_gio:
            raise het_gio[0]
        return anh.to_pil().convert("RGB")   # bản sao, không dính vào vùng nhớ của pdfium
    finally:
        anh.close()


def _khong_thay(ve, ty):
    """{chữ: [chỗ của nó, theo điểm PDF]} cho mọi ký tự không hiện ra trên trang đã vẽ. Nơi gọi phải đang giữ khóa pdfium."""
    anh = _ve_trang(ve, ty)
    w, h = anh.size
    ky, an = ve.get_textpage(), {}
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    tr, ph, du, tn = (ctypes.c_double() for _ in range(4))
    dx, dy = ctypes.c_int(), ctypes.c_int()

    def diem(x, y):
        pdfium.FPDF_PageToDevice(ve, 0, 0, w, h, 0, x, y, dx, dy)
        return dx.value, dy.value
    try:
        for i in range(ky.count_chars()):
            if not i % 500:
                tieng_trung.con_gio()
            c = chr(pdfium.FPDFText_GetUnicode(ky, i))
            if not c.isalnum() or not pdfium.FPDFText_GetCharBox(ky, i, tr, ph, du, tn):
                continue
            (x0, y0), (x1, y1) = diem(tr.value, tn.value), diem(ph.value, du.value)
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            le = max(2, round(0.15 * max(x1 - x0, y1 - y0)))   # lấy thêm viền quanh chữ để thấy nền
            o = (max(0, x0 - le), max(0, y0 - le), min(w, x1 + le), min(h, y1 + le))
            if o[0] >= o[2] or o[1] >= o[3]:
                thay = False   # ngoài trang
            else:
                manh = anh.crop(o)
                co_net = max(q - p for p, q in manh.getextrema()) > 30
                pdfium.FPDFText_GetFillColor(ky, i, r, g, b, a)
                kieu = pdfium.FPDFTextObj_GetTextRenderMode(pdfium.FPDFText_GetTextObject(ky, i))
                if kieu in (pdfium.FPDF_TEXTRENDERMODE_INVISIBLE, pdfium.FPDF_TEXTRENDERMODE_CLIP, pdfium.FPDF_TEXTRENDERMODE_STROKE, pdfium.FPDF_TEXTRENDERMODE_STROKE_CLIP):
                    thay = co_net   # lớp chữ của bản quét nằm trên ảnh chữ thật thì vẫn là chữ thấy được
                else:
                    d, n = manh.histogram(), (o[2] - o[0]) * (o[3] - o[1])
                    khac = max(1 - sum(d[k * 256 + max(0, v.value - 30):k * 256 + min(255, v.value + 30) + 1]) / n for k, v in enumerate((r, g, b)))
                    thay = co_net and a.value >= 40 and khac >= 0.10
            if not thay:
                an.setdefault(c, []).append(((x0 + x1) / 2 / ty, (y0 + y1) / 2 / ty))
        return an
    finally:
        ky.close()


def _chu_an_pdf(trang, ve, so):
    """Các ký tự (của pdfplumber) mà người xem không thấy trên trang đã vẽ."""
    rong, cao = trang.cropbox[2] - trang.cropbox[0], trang.cropbox[3] - trang.cropbox[1]
    with tieng_trung.giu(khoa_pdf.KHOA):   # đóng trang ngay trong khóa, không để bộ dọn rác đóng ở luồng khác
        t = ve[so]
        try:
            an = _khong_thay(t, min(2, 4000 / max(rong, cao)))
        finally:
            t.close()
    ra = []
    for c in trang.chars:
        if not c["text"].strip() or not any(x.isalnum() for x in c["text"]):
            continue
        x0, x1, t, d = c["x0"] - trang.cropbox[0], c["x1"] - trang.cropbox[0], c["top"] - trang.cropbox[1], c["bottom"] - trang.cropbox[1]
        if 0 < c["size"] < CO_PDF or any(x0 - 1 <= x <= x1 + 1 and t - 1 <= y <= d + 1 for k in c["text"] for x, y in an.get(k, ())):
            ra.append(c)
    return ra
