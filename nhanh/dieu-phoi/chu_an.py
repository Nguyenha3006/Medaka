"""Tìm chữ mà người mở tệp không nhìn thấy: trùng hoặc gần trùng màu nền, trong suốt, quá nhỏ, nằm ngoài trang, bị che, ở slide bị ẩn.

Phần đọc tệp trong loi/ đã khóa và chỉ bắt chữ trắng tuyệt đối trên slide. Ở đây đọc lại chính tệp đó rồi gắn cờ "chu_an" cho dòng nào có chữ ẩn;
dòng có cờ này không tới AI, không vào bản cho giám khảo, và người xem lỗi thấy một cảnh báo. Chữ trắng trên nền tối là chữ thấy được.
"""
import ctypes
import io
import math
import re
from pathlib import Path

import pdfplumber
import pypdfium2
import pypdfium2.raw as pdfium
from lxml import etree
from PIL import Image, ImageChops, ImageDraw
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn

import chia_dong
import tieng_trung
from doc_tep import _co_anh, _khung_chu, _trang_pdf
from hinh_dang import duong_bao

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
# Kiểu bảng có sẵn của PowerPoint mà tệp không ghi lại cách tô: Medium Style 2 (kiểu mặc định), và hai kiểu không tô.
BANG_CO_SAN = {"{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}": "accent1", "{21E4AEA4-8DFA-4A89-87EB-49C32662AFE0}": "accent2", "{F5AB1C69-6EDB-4FF4-983F-18BD219EF322}": "accent3", "{00A15C55-8517-42AA-B614-E9B94910E393}": "accent4",
               "{7DF18680-E054-41AD-8BC1-D1AEF772440D}": "accent5", "{93296810-A885-4BE3-A3E7-6D5BEEA58F35}": "accent6", "{073A0DAA-6AF3-43AB-8588-CEC1D06C72B9}": "dk1",
               "{2D5ABB26-0587-4C30-8999-92F81FD0307C}": None, "{5940675A-B579-460E-94D1-54222C63F5DA}": None}


def xet(ten, noi_dung, dong):
    """dong: các dòng doc_tep() đã tách từ chính tệp này. Trả danh sách cùng dạng, đã gắn cờ chữ ẩn."""
    duoi = Path(ten).suffix.lower()
    if duoi not in (".pptx", ".pdf"):
        return dong
    return [{"tep": ten, "vi_tri": v, "chu": tieng_trung.chuan(c), "co": co, **({"bang": b} if b else {}), **({"dau_muc": them[0]} if them and them[0] else {})}
            for v, c, co, b, *them in (_pptx if duoi == ".pptx" else _pdf)(noi_dung)]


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
            self.kho[tep.partname] = _thu_nho(tep.blob)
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
    def _kieu_chu(self, sh, tc, doan, run):
        """Các chỗ quy định kiểu chữ, từ gần tới xa."""
        muc = int((doan.find(f"{A}pPr").get("lvl") if doan.find(f"{A}pPr") is not None else None) or 0) + 1
        if run is not None:
            yield run.find(f"{A}rPr")
        if tc is not None:
            for k in self.khung.get((id(tc), "chu"), ()):
                yield k.find(f"{A}tcTxStyle")
        if sh is None or tc is not None:
            return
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
        x, bp = sh if tc is None else None, [than.find(f"{A}bodyPr")] if tc is None else [tc.find(f"{A}tcPr")]
        while tc is None and x is not None and x._element.tag == f"{P}sp" and x.is_placeholder and (x := getattr(x, "_base_placeholder", None)) is not None:
            bp.append(x._element.find(f"{P}txBody/{A}bodyPr"))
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
        *cac, chay, co = cac_doan[doan]
        if run is not None and len(chay) > 1 and cac[4] == 1:
            cac[4:] = sum(_be(k, co) for k in chay[:chay.index(run)]), _be(run, co)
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
        canh = doan.find(f"{A}pPr").get("algn") if doan.find(f"{A}pPr") is not None else None
        canh = canh or next((c for k in self._kieu_chu(sh, tc, doan, None) if k is not None and k.tag == f"{A}defRPr" and (c := k.getparent().get("algn"))), "l")
        trai = l + lech + {"ctr": (rong - cac[2]) / 2, "r": rong - cac[2]}.get(canh, cac[3]) + cac[4]
        return khung, (trai, tren + cac[0], trai + max(cac[2] if cac[5] is None else cac[5], PT), tren + cac[1])

    def _xep(self, sh, tc, than, rong, thu, khong_xuong_dong):
        """Xếp các đoạn của một khung chữ: ({đoạn: [từ y, tới y, bề ngang, lề trái, số dòng, các run, cỡ chữ]}, tổng chiều cao)."""
        ra, y = {}, 0
        for stt, d in enumerate(than.findall(f"{A}p")):
            chay = [k for k in d if k.tag in (f"{A}r", f"{A}fld", f"{A}br")]
            co = max([self._co(sh, tc, d, k) or 18 for k in chay if k.tag != f"{A}br"] or [18]) * thu * PT
            pr = d.find(f"{A}pPr")
            le = int(pr.get("marL", "0")) if pr is not None else 0
            truoc, sau, cao_dong = (self._gian(pr, k, co) for k in ("spcBef", "spcAft", "lnSpc"))
            cao_dong = cao_dong or 1.2 * co
            y += (truoc or 0) if stt else 0
            dai = [0]
            for k in chay:
                if k.tag == f"{A}br":
                    dai.append(0)
                else:
                    dai[-1] += _be(k, co)
            cho = max(rong - le, PT)
            dong = sum(1 if khong_xuong_dong else max(1, math.ceil(z / cho)) for z in dai)
            ra[d] = [y, y + dong * cao_dong, max(dai) if khong_xuong_dong else min(cho, max(dai)), le, dong, chay, co]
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
        khoa = id(doan), vung
        if khoa in self.nho:
            return self.nho[khoa]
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
        self.giu.append(doan)
        self.nho[khoa] = ra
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
        kq = [self._thay_o_diem(d, mau, to) for d in self._nen_va_che(sh, tc, doan, run)]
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


def _thu_nho(du_lieu):
    """Ảnh thu nhỏ để lấy màu. None nếu không mở được hoặc là ảnh vẽ (EMF, WMF)."""
    try:
        with Image.open(io.BytesIO(du_lieu), formats=("PNG", "JPEG", "GIF", "BMP", "TIFF", "WEBP")) as anh:
            anh.draft("RGB", (400, 400))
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
                sp, o = _to_tien(d._p, f"{P}sp", f"{P}graphicFrame"), _to_tien(d._p, f"{A}tc")
                for r in d._p.iter(f"{A}r", f"{A}fld"):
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
    ve = pypdfium2.PdfDocument(noi_dung)
    try:
        with pdfplumber.open(io.BytesIO(noi_dung)) as f:
            for i, trang in enumerate(f.pages):
                yield from chia_dong.xep(trang, _gop(_mot_trang(trang, ve[i], f"trang {i + 1}"), f"trang {i + 1}"))
    finally:
        ve.close()


def _mot_trang(trang, ve, vt):
    chu = trang.extract_text() or ""
    if not chu.strip():
        return [(vt, "", "khong_doc_duoc", None)]
    goc, hong = _trang_pdf(trang, chu), False
    try:
        an = _chu_an_pdf(trang, ve)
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


def _chu_an_pdf(trang, ve):
    """Các ký tự (của pdfplumber) mà người xem không thấy trên trang đã vẽ."""
    rong, cao = trang.cropbox[2] - trang.cropbox[0], trang.cropbox[3] - trang.cropbox[1]
    ty = min(2, 4000 / max(rong, cao))
    anh = ve.render(scale=ty).to_pil().convert("RGB")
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
    finally:
        ky.close()
    ra = []
    for c in trang.chars:
        if not c["text"].strip() or not any(x.isalnum() for x in c["text"]):
            continue
        x0, x1, t, d = c["x0"] - trang.cropbox[0], c["x1"] - trang.cropbox[0], c["top"] - trang.cropbox[1], c["bottom"] - trang.cropbox[1]
        if 0 < c["size"] < CO_PDF or any(x0 - 1 <= x <= x1 + 1 and t - 1 <= y <= d + 1 for k in c["text"] for x, y in an.get(k, ())):
            ra.append(c)
    return ra
