"""Chạy: python -m unittest test_hidden_text. Tệp thử tạo ngay trong bài: chữ nào mắt không thấy thì phải bị bắt, chữ thấy được thì không."""
import io
import re
import sys
import tempfile
import time
import unittest
import zipfile
from copy import deepcopy
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw
from lxml import etree
from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule, FormulaRule, IconSetRule, Rule
from openpyxl.styles import Alignment, Font, GradientFill, PatternFill
from openpyxl.styles.colors import Color
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.table import Table, TableStyleInfo
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

GOC = Path(__file__).parents[1]
sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import hidden_text as chu_an  # noqa: E402
import wording as loi_van  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402
import khuon  # noqa: E402
from doc_tep import cho_ai, doc_tep  # noqa: E402
from kiem import tu_luat  # noqa: E402
from build_pack import in_pdf  # noqa: E402

A, R = "http://schemas.openxmlformats.org/drawingml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TRANG, TOI = RGBColor(255, 255, 255), RGBColor(20, 30, 60)


def doc(ten, nd):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / ten
        p.write_bytes(nd)
        return chu_an.xet(ten, nd, doc_tep(p))


def an_hien(dong):
    return " ".join(d["chu"] for d in dong if d["co"] == "chu_an"), " ".join(d["chu"] for d in dong if d["co"] is None)


def loi_xem(dong):
    """Câu tóm tắt của các cảnh báo "Chữ khó thấy" mà người xem lỗi sẽ đọc."""
    return [loi_van.dien_ta({"loai": "khong_doc_duoc", "chi_tieu": "unread_page", "noi_dung": "", "nguon": [{"tep": d["tep"], "trang": 1, "vi_tri": d["vi_tri"], "trich": d["chu"], "gia_tri": d["co"], "truong": "unread_page"}]})["tom_tat"]
            for d in dong if d["co"] == "khong_doc_duoc"]


class Slide(unittest.TestCase):
    def setUp(self):
        self.bai = Presentation()

    def test_mot_doan_rat_nhieu_mau_chu(self):
        """Slide 40 kB có một đoạn gồm hàng trăm nghìn mẩu chữ: đọc xong hoặc dừng đúng hạn, không chạy mãi."""
        def slide(n):
            b = Presentation()
            sl = b.slides.add_slide(b.slide_layouts[1])
            sl.shapes.title.text, sl.placeholders[1].text = "T", "MAU"
            doan = sl.placeholders[1].text_frame.paragraphs[0]._p
            for _ in range(n):
                doan.append(deepcopy(doan[0]))
            ra = io.BytesIO()
            b.save(ra)
            return ra.getvalue()
        t = time.process_time()
        self.assertIn("MAUMAU", "".join(x[1] for x in chu_an._pptx(slide(8000))))
        self.assertLess(time.process_time() - t, 20)   # máy rảnh khoảng 3 giây; bản cũ khoảng 16 giây với 10.000 mẩu, tăng theo bình phương
        nd, t = slide(60_000), time.process_time()
        with self.assertRaises(tieng_trung.QuaLon), tieng_trung.han(1):
            list(chu_an._pptx(nd))
        self.assertLess(time.process_time() - t, 12)

    def test_nhieu_dong_ngan_khong_cham_binh_phuong(self):
        """Đếm số lần dò kiểu chữ của khung thay vì đo giờ, vì máy chạy thử lúc nhanh lúc chậm."""
        s = self.bai.slides.add_slide(self.bai.slide_layouts[1])
        s.shapes.title.text, s.placeholders[1].text = "Kết quả", "\n".join(["12"] * 400)
        b = io.BytesIO()
        self.bai.save(b)
        with mock.patch.object(chu_an._Slide, "_kieu_hinh", autospec=True, side_effect=chu_an._Slide._kieu_hinh) as do:
            dong = chu_an.xet("a.pptx", b.getvalue(), [])
        self.assertEqual([d["co"] for d in dong], [None] * 401)
        self.assertLess(do.call_count, 10)

    def trang(self, nen=None):
        s = self.bai.slides.add_slide(self.bai.slide_layouts[6])
        if nen is not None:
            s.background.fill.solid()
            s.background.fill.fore_color.rgb = nen
        return s

    def chu(self, s, chu, mau=None, chu_de=None, co=18, x=1, y=1, to=None, hinh=None):
        o = hinh or s.shapes.add_textbox(Emu(914400 * x), Emu(914400 * y), Emu(914400 * 5), Emu(400000))
        if to is not None:
            o.fill.solid()
            o.fill.fore_color.rgb = to
        r = o.text_frame.paragraphs[0].add_run()
        r.text, r.font.size = chu, Pt(co) if co else None
        if mau is not None:
            r.font.color.rgb = mau
        if chu_de is not None:
            r.font.color.theme_color = chu_de
        return r

    def soat(self):
        f = io.BytesIO()
        self.bai.save(f)
        dong = doc("a.pptx", f.getvalue())
        an, hien = an_hien(dong)
        for s in self.bai.slides:
            for h in s.shapes:
                for t in ([h.text_frame.text] if h.has_text_frame else []):
                    if t:
                        self.assertIn(t, an if t.startswith("ẨN") else hien, t)
                        self.assertNotIn(t, hien if t.startswith("ẨN") else an, t)
        return dong

    def test_chu_an_tren_nen_sang(self):
        s = self.trang()
        self.chu(s, "ẨN trắng tuyệt đối", TRANG)
        self.chu(s, "ẨN trắng theo chủ đề", chu_de=MSO_THEME_COLOR.BACKGROUND_1, y=2)
        self.chu(s, "ẨN gần trắng", RGBColor(0xF4, 0xF6, 0xF4), y=3)
        self.chu(s, "ẨN cỡ một", co=1, y=4)
        self.chu(s, "ẨN ngoài trang", x=-20)
        self.chu(s, "ẨN cùng màu với hộp", TOI, to=TOI, y=5)
        r = self.chu(s, "ẨN trong suốt", RGBColor(0, 0, 0), y=6)
        r._r.find(f".//{qn('a:srgbClr')}").append(r._r.makeelement(qn("a:alpha"), {"val": "3000"}))
        self.chu(s, "Chữ đen bình thường")
        self.chu(s, "Chữ xám vẫn đọc được", RGBColor(0xA0, 0xA0, 0xA0), y=2)
        # Tám chữ ẩn của một slide gộp thành một dòng, tức là một cảnh báo.
        self.assertEqual(sum(d["co"] == "chu_an" for d in self.soat()), 1)

    def test_chu_trang_tren_nen_toi_la_chu_thay_duoc(self):
        s = self.trang(TOI)
        self.chu(s, "Trắng tuyệt đối trên nền tối", TRANG)
        self.chu(s, "Trắng theo chủ đề trên nền tối", chu_de=MSO_THEME_COLOR.BACKGROUND_1, y=2)
        self.chu(s, "ẨN gần trùng nền tối", RGBColor(24, 34, 62), y=3)
        s = self.trang()
        self.chu(s, "Trắng trong hộp tối", TRANG, to=TOI)
        nen = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Emu(914400 * 3), Emu(914400 * 9), Emu(914400 * 2))
        nen.fill.solid()
        nen.fill.fore_color.rgb = TOI
        self.chu(s, "Trắng đặt trên một mảng tối", TRANG, y=3.5)
        o = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Emu(914400 * 6), Emu(914400 * 4), Emu(500000))
        self.chu(s, "Chữ của hình vẽ sẵn, màu kế thừa", hinh=o)
        self.soat()

    def test_slide_an(self):
        s = self.trang()
        self.chu(s, "ẨN dòng một")
        self.chu(s, "ẨN dòng hai", y=2)
        s._element.set("show", "0")
        self.chu(self.trang(), "Slide bình thường")
        dong = self.soat()
        self.assertEqual([d["chu"] for d in dong if d["co"] == "chu_an"], ["ẨN dòng một / ẨN dòng hai"])
        self.assertEqual([d for d in dong if d["co"] in ("khong_doc_duoc", "anh_chua_doc")], [])

    def anh(self, mau, trong=None):
        """Ảnh một màu. trong: nửa trái của ảnh trong suốt."""
        f, a = io.BytesIO(), Image.new("RGBA", (60, 40), (*mau, 255))
        if trong:
            a.paste((0, 0, 0, 0), (0, 0, 30, 40))
        a.save(f, "PNG")
        return f

    def dat(self, s, mau, x=0, y=0, rong=10, cao=7.5, **k):
        return s.shapes.add_picture(self.anh(mau, **k), *(Emu(int(914400 * v)) for v in (x, y, rong, cao)))

    def test_chu_trang_tren_anh(self):
        """Máy xem đúng màu ảnh ở chỗ có chữ: ảnh tối thì thấy chữ trắng, ảnh sáng thì không."""
        s = self.trang()
        self.dat(s, (10, 10, 10))
        self.chu(s, "Chữ trắng trên ảnh tối", TRANG)
        self.chu(s, "ẨN chữ đen trên ảnh tối", RGBColor(12, 12, 12), y=2)
        s = self.trang()
        self.dat(s, (250, 250, 248))
        self.chu(s, "ẨN chữ trắng trên ảnh sáng", TRANG)
        self.chu(s, "Chữ đen trên ảnh sáng", y=2)
        s = self.trang()   # ảnh tối chỉ ở nửa trái, khung chữ rộng hơn ảnh
        self.dat(s, (10, 10, 10), rong=4)
        self.chu(s, "Nằm gọn trong ảnh", TRANG, x=.5)
        self.chu(s, "ẨN nằm ngoài ảnh", TRANG, x=4.5, y=2)
        s = self.trang()   # nền slide là ảnh
        ma = s.part.get_or_add_image_part(self.anh((10, 20, 40)))[1]
        s.background.fill.solid()
        pr = s._element.find(f".//{qn('p:bgPr')}")
        pr.replace(pr[0], etree.fromstring(f'<a:blipFill xmlns:a="{A}" xmlns:r="{R}"><a:blip r:embed="{ma}"/><a:stretch><a:fillRect/></a:stretch></a:blipFill>'))
        self.chu(s, "Chữ trắng trên nền ảnh tối", TRANG)
        s = self.trang()   # lớp đen mờ phủ lên ảnh sáng
        self.dat(s, (240, 240, 240))
        o = self.manh(s, 0, 0, 10, 7.5, RGBColor(0, 0, 0))
        o._element.find(f".//{qn('a:srgbClr')}").append(etree.fromstring(f'<a:alpha xmlns:a="{A}" val="45000"/>'))
        self.chu(s, "Chữ trắng trên ảnh phủ mờ", TRANG)
        self.soat()

    def test_khong_biet_nen_thi_van_doc_va_nho_nguoi_xem(self):
        """Ảnh máy không mở được nằm dưới chữ: chữ có thể thấy, có thể không. Không tự bỏ lời của đội, mà nhờ người mở trang ra xem."""
        s = self.trang()
        self.dat(s, (10, 10, 10), cao=5).part.related_part(s.shapes[0]._element.find(f".//{qn('a:blip')}").get(qn("r:embed")))._blob = b"hong"
        self.chu(s, "Trắng chưa rõ nền", TRANG)
        self.chu(s, "Chữ vàng ngoài ảnh", RGBColor(120, 90, 0), y=6)
        dong = self.soat()
        self.assertEqual([d["chu"] for d in dong if d["co"] == "khong_doc_duoc"], ["Trắng chưa rõ nền"])
        self.assertEqual(loi_xem(dong), ["Máy chưa chắc người mở a.pptx trang 1 nhìn thấy câu “Trắng chưa rõ nền”. Mở trang gốc xem chữ có hiện không."])

    def manh(self, s, x, y, rong, cao, mau=TOI, hinh=MSO_SHAPE.RECTANGLE):
        o = s.shapes.add_shape(hinh, *(Emu(int(914400 * v)) for v in (x, y, rong, cao)))
        o.fill.solid()
        o.fill.fore_color.rgb = mau
        return o

    def test_chu_bi_hinh_khac_che(self):
        s = self.trang()
        self.chu(s, "ẨN dưới ảnh https://youtu.be/abcdefghijk")
        self.chu(s, "ẨN dưới mảng màu", y=3)
        self.dat(s, (200, 60, 60), x=.5, y=.8, rong=9, cao=1)
        self.manh(s, .5, 2.8, 9, 1)
        self.chu(s, "Chữ đặt trên mảng màu", TRANG, y=3)
        self.chu(s, "Chữ không bị che", y=5)
        s = self.trang()
        self.chu(s, "Ảnh trong suốt không che", x=.3)
        self.dat(s, (200, 60, 60), trong=True)
        self.chu(s, "Mảng mờ không che", y=3)
        self.manh(s, 0, 2.5, 9, 1)._element.find(f".//{qn('a:srgbClr')}").append(etree.fromstring(f'<a:alpha xmlns:a="{A}" val="20000"/>'))
        s = self.trang()   # hình che đã tắt hiện thì không che gì
        self.chu(s, "Hình che đã tắt")
        self.manh(s, 0, 0, 9, 3)._element.nvSpPr.cNvPr.set("hidden", "1")
        self.soat()

    def test_khung_vien_va_chu_tran(self):
        s = self.trang()
        self.dat(s, TOI)
        self.manh(s, 0, 0, 10, 7.5, TRANG, MSO_SHAPE.FRAME)
        self.chu(s, "Trắng ở giữa khung viền", TRANG, x=3, y=3)
        o = self.manh(s, 0, 0, 10, 7.5, TRANG)   # khung viền vẽ tay: đường ngoài và đường trong
        g = o._element.spPr.find(qn("a:prstGeom"))
        diem = lambda *ds: "".join(f'<a:{"lnTo" if i else "moveTo"}><a:pt x="{x}" y="{y}"/></a:{"lnTo" if i else "moveTo"}>' for i, (x, y) in enumerate(ds)) + "<a:close/>"  # noqa: E731
        o._element.spPr.replace(g, etree.fromstring(f'<a:custGeom xmlns:a="{A}"><a:pathLst><a:path w="100" h="100">{diem((0, 0), (100, 0), (100, 100), (0, 100))}{diem((5, 5), (95, 5), (95, 95), (5, 95))}</a:path></a:pathLst></a:custGeom>'))
        self.chu(s, "Trắng ở giữa khung vẽ tay", TRANG, x=3, y=4)
        self.chu(s, "ẨN nằm trên viền", TRANG, x=.05, y=6, co=6)
        s = self.trang()
        self.chu(s, ("Đoạn dài hơn khung. " * 60).strip(), y=6, co=14)
        self.assertTrue(any(d["co"] is None and d["chu"].startswith("Đoạn dài") for d in self.soat()))

    def test_bang_co_khung_ngoai_ghi_sai(self):
        """Nhiều công cụ ghi khung ngoài của bảng thấp hơn tổng các hàng. PowerPoint vẽ theo các hàng, nên chữ trắng ở hàng tiêu đề tối là chữ thấy được."""
        for cao in (300000, 914400 * 7):
            s = self.trang()
            k = s.shapes.add_table(4, 2, Emu(914400), Emu(914400), Emu(914400 * 6), Emu(914400 * 4))
            for i, (chu, nen) in enumerate((("Trắng hàng tiêu đề", TOI), ("ẨN trắng trên trắng", TRANG), ("Trắng hàng ba", TOI), ("ẨN hàng cuối", TRANG))):
                for o in k.table.rows[i].cells:
                    o.fill.solid()
                    o.fill.fore_color.rgb = nen
                    self.chu(s, chu, TRANG, co=14, hinh=o)
            k._element.xfrm.ext.cy = cao
        dong = self.soat()
        for i in (1, 2):
            an, hien = an_hien([d for d in dong if d["vi_tri"].startswith(f"slide {i} ")])
            self.assertEqual([k in an for k in ("tiêu đề", "trắng trên trắng", "hàng ba", "hàng cuối")], [False, True, False, True], i)
            self.assertEqual([k in hien for k in ("tiêu đề", "trắng trên trắng", "hàng ba", "hàng cuối")], [True, False, True, False], i)

    def test_hinh_lat_xoay(self):
        """Ảnh và hình bị lật, bị xoay, nằm trong nhóm bị lật: phải xem đúng chỗ tối, chỗ sáng sau khi lật."""
        def nua(s, mau_phai=(10, 10, 10), noi=None):
            a = Image.new("RGB", (80, 60), (245, 245, 240))
            a.paste(mau_phai, (40, 0, 80, 60))
            a.save(f := io.BytesIO(), "PNG")
            f.seek(0)
            return (noi or s).shapes.add_picture(f, 0, 0, Emu(9144000), Emu(6858000))
        lat = lambda h, k: h._element.xfrm.set(k, "1")  # noqa: E731
        for lam in (lambda s: lat(nua(s), "flipH"), lambda s: setattr(nua(s), "rotation", 180), lambda s: lat((g := s.shapes.add_group_shape(), nua(s, noi=g))[0], "flipH")):
            s = self.trang()
            lam(s)
            self.chu(s, "Trắng ở nửa trái nay đã tối", TRANG, x=.2, co=14)
            self.chu(s, "ẨN trắng ở nửa phải nay đã sáng", TRANG, x=5.6, y=3, co=14)
        s = self.trang(TOI)   # tam giác vuông: chỉ nửa dưới có màu
        lat(self.manh(s, 0, 0, 10, 7.5, RGBColor(245, 245, 245), MSO_SHAPE.RIGHT_TRIANGLE), "flipH")
        self.chu(s, "Trắng ở góc trống của tam giác", TRANG, x=.2, y=.2)
        self.chu(s, "ẨN trắng trên tam giác", TRANG, x=5.5, y=6.5)
        s = self.trang()
        self.manh(s, 5.25, -2.25, 7.5, 4.5).rotation = 45
        self.chu(s, "Xanh đậm cạnh hình xoay", TOI, x=5.2, y=.1, co=11)
        self.chu(s, "ẨN xanh đậm trên hình xoay", TOI, x=7.9, y=1, co=10)
        s = self.trang()   # góc trang trí chữ L cùng màu với chữ
        self.manh(s, 1, 1, 6, 5, TOI, MSO_SHAPE.CORNER)
        self.chu(s, "Trong góc trống của chữ L", TOI, x=4, y=1.5)
        self.soat()

    def test_nen_hoa_van_to_theo_nhom_anh_chinh_mau(self):
        def thay(h, xml):
            moi = etree.fromstring(f'<x xmlns:a="{A}">{xml}</x>')[0]
            h._element.spPr.replace(h._element.spPr.find(qn("a:solidFill")), moi)
        hoa_van = lambda a, b: f'<a:pattFill prst="pct50"><a:fgClr><a:srgbClr val="{a}"/></a:fgClr><a:bgClr><a:srgbClr val="{b}"/></a:bgClr></a:pattFill>'  # noqa: E731
        s = self.trang()
        thay(self.manh(s, 0, 0, 10, 7.5), hoa_van("14213D", "1F3864"))
        self.chu(s, "Trắng trên hoa văn tối", TRANG)
        s = self.trang()
        thay(self.manh(s, 0, 0, 10, 7.5), hoa_van("FFFFFF", "FAFAFA"))
        self.chu(s, "ẨN trắng trên hoa văn sáng", TRANG)
        s = self.trang()
        g = s.shapes.add_group_shape()
        o = g.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Emu(9144000), Emu(3429000))
        o.fill.solid()
        thay(o, "<a:grpFill/>")
        g._element.grpSpPr.append(etree.fromstring(f'<a:solidFill xmlns:a="{A}"><a:srgbClr val="0B5D57"/></a:solidFill>'))
        self.chu(s, "Trắng trên hình tô theo nhóm", TRANG)
        self.chu(s, "ẨN trắng dưới hình đó", TRANG, y=5)
        s = self.trang()   # ảnh sáng được chỉnh tối đi, và ảnh dọc tràn ra ngoài khung
        a = self.dat(s, (240, 240, 240))
        a._element.find(f".//{qn('a:blip')}").append(etree.fromstring(f'<a:lum xmlns:a="{A}" bright="-60000"/>'))
        self.chu(s, "Trắng trên ảnh đã chỉnh tối", TRANG)
        self.soat()

    def test_bieu_do_va_duong_ke_day(self):
        """Biểu đồ có nền đặc và đường kẻ thật dày che được chữ bên dưới; biểu đồ trong suốt và đường kẻ làm dải màu thì không làm mất chữ."""
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE

        def bieu_do(s, nen=None):
            d = CategoryChartData()
            d.categories = ["A", "B"]
            d.add_series("x", (1, 2))
            c = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(457200), Emu(2743200), Emu(8229600), Emu(3657600), d).chart._chartSpace
            if nen:
                ns = "http://schemas.openxmlformats.org/drawingml/2006/chart"
                c.find(f"{{{ns}}}chart").addnext(etree.fromstring(f'<c:spPr xmlns:c="{ns}" xmlns:a="{A}"><a:solidFill><a:srgbClr val="{nen}"/></a:solidFill></c:spPr>'))

        def ke(s, y, day, mau):
            d = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 0, Emu(int(914400 * y)), Emu(9144000), Emu(int(914400 * y)))
            d.line.width, d.line.color.rgb = Pt(day), mau
        s = self.trang()
        self.chu(s, "Chữ ở ngoài biểu đồ")
        self.chu(s, "ẨN dưới biểu đồ nền trắng", y=4)
        bieu_do(s, "FFFFFF")
        s = self.trang(TOI)
        bieu_do(s)
        self.chu(s, "Trắng đè lên biểu đồ trong suốt", TRANG, y=4)
        s = self.trang()
        self.chu(s, "ẨN dưới đường kẻ trắng dày", y=3)
        ke(s, 3.2, 90, TRANG)
        ke(s, 1.2, 80, TOI)
        self.chu(s, "Trắng trên đường kẻ làm dải tiêu đề", TRANG, y=1)
        self.chu(s, "Chữ cạnh đường kẻ mảnh", y=5)
        ke(s, 5.2, 1, TRANG)
        self.soat()

    def test_giau_bang_cach_dan_trang_va_ban_cho_may_cu(self):
        s = self.trang()
        for y, thuoc in ((1, {"marL": "20000000", "indent": "0"}), (3, {})):
            r = self.chu(s, "ẨN bị đẩy ra ngoài trang", y=y)
            pr = r._r.getparent().get_or_add_pPr()
            for k, v in thuoc.items():
                pr.set(k, v)
            if not thuoc:
                p = r._r.getparent()
                tren = etree.fromstring(etree.tostring(p))
                tren.find(f".//{qn('a:t')}").text = "Dòng trên"
                p.addprevious(tren)
                pr.append(etree.fromstring(f'<a:spcBef xmlns:a="{A}"><a:spcPts val="150000"/></a:spcBef>'))
        o = s.shapes[0]
        o.text_frame.word_wrap = False
        f = io.BytesIO()
        self.bai.save(f)
        self.assertEqual(an_hien(doc("a.pptx", f.getvalue())), ("ẨN bị đẩy ra ngoài trang / ẨN bị đẩy ra ngoài trang", "Dòng trên"))
        self.setUp()
        s = self.trang()   # hình che nằm trong phần ghi kèm cho máy cũ
        self.chu(s, "ẨN dưới hình ghi kèm")
        self.chu(s, "Chữ không bị che", y=5)
        e = self.manh(s, .5, .8, 9, 1)._element
        cha, ns = e.getparent(), "http://schemas.openxmlformats.org/markup-compatibility/2006"
        x = etree.SubElement(cha, f"{{{ns}}}AlternateContent")
        etree.SubElement(x, f"{{{ns}}}Choice").append(e)
        etree.SubElement(x, f"{{{ns}}}Fallback")
        self.soat()

    def test_che_mot_phan_thi_hoi_nguoi(self):
        s = self.trang()
        self.chu(s, "Có 50.000 người dùng và 30 trường đang chạy", y=3)
        self.manh(s, .9, 2.9, 2.4, .6, TRANG)
        dong = self.soat()
        self.assertEqual(len(loi_xem(dong)), 1, dong)

    def test_chu_lien_ket_chu_co_bong_chu_hai_mau(self):
        s = self.trang(RGBColor(0x05, 0x63, 0xC1))
        chu_de = self.bai.slide_master.part.part_related_by(chu_an.RT.THEME)
        e = etree.fromstring(chu_de.blob)
        h = e.find(f".//{{{A}}}hlink")
        h[:] = [etree.fromstring(f'<a:srgbClr xmlns:a="{A}" val="0563C1"/>')]
        chu_de._blob = etree.tostring(e)
        r = self.chu(s, "ẨN vì liên kết trùng màu nền", TRANG)
        r.hyperlink.address = "https://example.com"
        s = self.trang()
        bong = lambda m, k: self.chu(s, m, TRANG, y=k)._r.get_or_add_rPr()  # noqa: E731
        bong("Trắng có bóng đen", 1).insert(1, etree.fromstring(f'<a:effectLst xmlns:a="{A}"><a:outerShdw blurRad="38100" dist="12700"><a:srgbClr val="000000"><a:alpha val="80000"/></a:srgbClr></a:outerShdw></a:effectLst>'))
        bong("ẨN trắng không có bóng", 3)
        s = self.trang()   # nửa câu trắng trên nền tối, nửa câu tối trên nền trắng
        self.manh(s, 0, 0, 3, 7.5)
        r = self.chu(s, "LỚP HỌC XANH", TRANG, x=1.2, co=20)
        r2 = r._r.getparent().add_r()
        r2.text = " KHÔNG KHÍ SẠCH"
        r2.get_or_add_rPr().set("sz", "2000")
        r2.get_or_add_rPr().append(etree.fromstring(f'<a:solidFill xmlns:a="{A}"><a:srgbClr val="141E3C"/></a:solidFill>'))
        self.soat()

    def test_nhom_tat_hien(self):
        s = self.trang()
        self.chu(s, "Chữ thường")
        for ten, tat in (("ẨN trong nhóm tắt", True), ("Trong nhóm bật", False)):
            n = s.shapes.add_group_shape()
            n.shapes.add_group_shape().shapes.add_textbox(Emu(914400), Emu(914400 * (4 + tat)), Emu(914400 * 5), Emu(400000)).text_frame.text = ten
            if tat:
                n._element.nvGrpSpPr.cNvPr.set("hidden", "1")
        an, hien = an_hien(self.soat())
        self.assertTrue("trong nhóm tắt" in an and "nhóm tắt" not in hien and "Trong nhóm bật" in hien, (an, hien))

    def test_chu_trang_thuong_gap(self):
        """Những cách trình bày quen thuộc: hàng đầu bảng, khung chữ rộng hơn thẻ màu, chữ có viền, nền chuyển màu."""
        s = self.trang()
        b = s.shapes.add_table(3, 2, Emu(914400), Emu(914400), Emu(914400 * 6), Emu(914400 * 2)).table
        for r, ds in enumerate((("Khoản", "Số tiền"), ("Thiết bị", "120 triệu"), ("Đi lại", "ẨN 30 triệu"))):
            for c, chu in enumerate(ds):
                k = b.cell(r, c).text_frame.paragraphs[0].add_run()
                k.text = chu
                if r == 0:
                    k.font.color.rgb = TRANG
        b.cell(2, 1).text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xE8, 0xEC, 0xF4)
        s = self.trang()
        self.manh(s, 3, 1, 4, 1)
        o = s.shapes.add_textbox(Emu(0), Emu(int(914400 * 1.2)), Emu(9144000), Emu(400000))
        o.text_frame.word_wrap = True
        self.chu(s, "Khung rộng hơn thẻ", TRANG, hinh=o)
        o.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        r = self.chu(s, "Trắng viền đen", TRANG, y=4)
        r._r.get_or_add_rPr().insert(0, etree.fromstring(f'<a:ln xmlns:a="{A}" w="12700"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:ln>'))
        s = self.trang()
        o = self.manh(s, 0, 0, 10, 7.5)
        o.fill.gradient()
        o.fill.gradient_angle = 0
        for g, m in zip(o.fill.gradient_stops, (TOI, TRANG)):
            g.color.rgb = m
        self.chu(s, "Trắng ở đầu tối", TRANG, x=.5)
        self.chu(s, "ẨN trắng ở đầu sáng", TRANG, x=8.6, co=8)
        dong = self.soat()
        self.assertEqual([(d["chu"], d["co"]) for d in dong if "|" in d["chu"]], [("Khoản | Số tiền", None), ("Thiết bị | 120 triệu", None), ("Đi lại | ẨN 30 triệu", "chu_an")])


DAU_KHOA = """
import io, sys, threading, time
sys.path[:0] = [%r, %r]
import isolate_env as moi_truong, paths as duong_dan, hidden_text as chu_an, pdf_lock as khoa_pdf, source_pages as trang_goc
import pypdfium2, pypdfium2.raw as raw
cac = [str(p) for p in sorted(duong_dan.HO_SO_MAU.rglob("*.pdf"))]
"""
KHONG_GIU = DAU_KHOA + """
ngoai = set()

def boc(ten, ham):
    def f(*a):
        if not khoa_pdf.KHOA._is_owned():
            ngoai.add(ten)
        return ham(*a)
    return f

goi = [t for t in dir(raw) if t.startswith("FPDF") and hasattr(getattr(raw, t), "argtypes")]
for t in goi:
    setattr(raw, t, boc(t, getattr(raw, t)))
chu_an.xet("a.pdf", open(cac[0], "rb").read(), [])
trang_goc.anh.__wrapped__(cac[0], 1, 900)
print("xong", len(goi) > 100, sorted(ngoai))
"""
DOC_VA_VE = DAU_KHOA + """
nds = []
for p in cac:   # chỉ trang đầu, để pdfium chiếm phần lớn thời gian và các luồng hay chạm nhau
    goc, mot, b = pypdfium2.PdfDocument(p), pypdfium2.PdfDocument.new(), io.BytesIO()
    mot.import_pages(goc, [0])
    mot.save(b)
    mot.close()
    goc.close()
    nds.append(b.getvalue())
dung = [chu_an.xet("a.pdf", nd, []) for nd in nds]
het, sai, dem = time.time() + 10, [], [0, 0]

def chay(viec, o, i):
    while time.time() < het:
        i += 1
        try:
            viec(i %% len(cac))
        except BaseException as e:
            sai.append(repr(e))
        dem[o] += 1

def doc(i):
    if chu_an.xet("a.pdf", nds[i], []) != dung[i]:
        raise ValueError("doc ra khac")

def ve(i):
    trang_goc.anh.__wrapped__(cac[i], 1, 900)

luong = [threading.Thread(target=chay, args=(f, o, k)) for k in range(4) for o, f in enumerate((doc, ve))]
[t.start() for t in luong]
[t.join() for t in luong]
print("xong", min(dem) > 0, sai[:5])
"""


class NhieuLuong(unittest.TestCase):
    """pdfium chạy hai luồng cùng lúc thì tắt cả chương trình, nên thử trong tiến trình con."""

    def con(self, ma):
        import subprocess
        ma %= str(Path(__file__).parent), str(Path(__file__).parents[1] / "server")
        r = subprocess.run([sys.executable, "-W", "ignore", "-X", "utf8", "-c", ma], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=150)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "xong True []"), r.stderr[-800:])

    def test_moi_loi_goi_pdfium_deu_giu_khoa(self):
        self.con(KHONG_GIU)

    def test_vua_doc_vua_ve_pdf(self):
        """Chạy đua thật trong 10 giây."""
        self.con(DOC_VA_VE)

    def test_doi_khoa_khong_tinh_vao_han_doc(self):
        import threading
        import time
        khoa, da_giu = threading.Lock(), threading.Event()

        def noi_khac():
            with khoa:
                da_giu.set()
                time.sleep(1)
        t = threading.Thread(target=noi_khac)
        t.start()
        da_giu.wait()
        with chu_an.tieng_trung.han(0.3):   # đồng hồ cho gấp đôi: 0,6 giây
            with chu_an.tieng_trung.giu(khoa):
                chu_an.tieng_trung.con_gio()
            time.sleep(0.7)
            with self.assertRaises(chu_an.tieng_trung.QuaLon):
                chu_an.tieng_trung.con_gio()
        t.join()


class Pdf(unittest.TestCase):
    def tao(self, than):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            p = Path(d) / "a.pdf"
            in_pdf('<html lang="vi"><head><meta charset="utf-8"/><style>@page{size:A4;margin:14mm}body{font:12pt Arial;-webkit-print-color-adjust:exact}td{border:1px solid #333;padding:4px}</style></head><body>' + than + "</body></html>", p)
            return p.read_bytes()

    def test_chu_an_va_chu_thay_duoc(self):
        dong = doc("a.pdf", self.tao(
            '<h1>Đề án thử</h1><p>Câu thường ở đầu trang. <span style="color:#fff">ẨN một nằm giữa đoạn.</span> Câu thường ở cuối đoạn.</p>'
            '<p style="color:#f7f7f7">ẨN hai gần trắng.</p><p style="font-size:1px">ẨN ba quá nhỏ.</p><p style="background:#000;color:#000">ẨN bốn đen trên đen.</p>'
            '<p style="color:rgba(0,0,0,.02)">ẨN năm trong suốt.</p><p style="color:#fff"><u style="text-decoration-color:#00f">ẨN sáu có gạch chân, https://example.com/video-demo</u>.</p>'
            '<div style="position:relative">ẨN bảy bị che.<div style="position:absolute;inset:0;background:#fff"></div></div>'
            '<p style="background:#123;color:#fff">Trắng trên nền tối.</p><p style="color:#999">Chữ xám nhạt.</p><p style="color:#c00;background:#070">Đỏ trên xanh.</p><p style="font-size:7pt">Chú thích cỡ bảy.</p>'
            '<p>H<sub>2</sub>O và x<sup>2</sup>, ghi chú<sup style="font-size:3.5pt">1</sup> rất nhỏ.</p>'
            '<table><tr><td>Khoản</td><td>Số tiền</td></tr><tr><td>Thiết bị</td><td>120 triệu</td></tr><tr><td>Tập huấn</td><td>80 triệu</td></tr></table>'))
        an, hien = an_hien(dong)
        for x in ("một", "hai", "ba", "bốn", "năm", "sáu", "bảy"):
            self.assertIn(f"ẨN {x}", an)
            self.assertNotIn(f"ẨN {x}", hien)
        for x in ("Đề án thử", "Câu thường ở đầu trang.", "Câu thường ở cuối đoạn.", "Trắng trên nền tối.", "Chữ xám nhạt.", "Đỏ trên xanh.", "Chú thích cỡ bảy.", "rất nhỏ.", "Thiết bị | 120 triệu"):
            self.assertIn(x, hien)
        self.assertEqual(sum(d["co"] == "chu_an" for d in dong), 1)
        self.assertNotIn("ẨN", " ".join(d["chu"] for d in cho_ai(dong)))
        # Link video chỉ nằm trong chữ ẩn thì không được coi là đã có video.
        self.assertIn("ẨN sáu", next(b["trich"] for b in tu_luat(dong, khuon.nap("hk-agents")) if b["chi_tieu"] == "hidden_text"))

    def test_lop_chu_cua_ban_quet_khong_phai_chu_an(self):
        """Bản quét có lớp chữ tàng hình nằm đúng trên ảnh chữ thật thì vẫn đọc như thường; cùng lớp chữ đó trên trang trắng thì là chữ ẩn."""
        import ctypes

        import pypdfium2
        import pypdfium2.raw as c
        for co_anh in (True, False):
            pdf = pypdfium2.PdfDocument.new()
            t = pdf.new_page(400, 200)
            if co_anh:
                anh = Image.new("RGB", (800, 400), "white")
                ImageDraw.Draw(anh).text((40, 180), "Ban quet co lop chu", fill="black", font_size=40)
                o = c.FPDFPageObj_NewImageObj(pdf)
                c.FPDFImageObj_SetBitmap(None, 0, o, pypdfium2.PdfBitmap.from_pil(anh))
                c.FPDFImageObj_SetMatrix(o, 400, 0, 0, 200, 0, 0)
                c.FPDFPage_InsertObject(t, o)
            chu = c.FPDFPageObj_NewTextObj(pdf, b"Helvetica", 19)
            b = "Ban quet co lop chu\0".encode("utf-16-le")
            c.FPDFText_SetText(chu, ctypes.cast(ctypes.create_string_buffer(b), ctypes.POINTER(ctypes.c_ushort)))
            c.FPDFTextObj_SetTextRenderMode(chu, c.FPDF_TEXTRENDERMODE_INVISIBLE)
            c.FPDFPageObj_Transform(chu, 1, 0, 0, 1, 20, 92)
            c.FPDFPage_InsertObject(t, chu)
            c.FPDFPage_GenerateContent(t)
            f = io.BytesIO()
            pdf.save(f)
            self.assertEqual([d["co"] for d in doc("a.pdf", f.getvalue()) if d["chu"]], [None if co_anh else "chu_an"])


class GiongCachCu(unittest.TestCase):
    def test_ho_so_mau_doc_ra_y_nhu_cu(self):
        """Tệp không có chữ ẩn thì lớp này không được đổi gì."""
        for p in sorted((duong_dan.HO_SO_MAU).glob("B0[1-4]/*.p*")):
            cu = doc_tep(p)
            self.assertEqual(chu_an.xet(p.name, p.read_bytes(), cu), cu, p)


class BangTinhExcel(unittest.TestCase):
    CAU = "Our product has 99999 active users"

    def doc(self, sua=None):
        w = Workbook()
        a = w.active
        a.title = "Ngân sách"
        for h in (["Khoản", "Số tiền"], ["Thiết bị", 1000], ["Quà tặng", 500], [self.CAU]):
            a.append(h)
        if sua:
            sua(w, a)
        b = io.BytesIO()
        w.save(b)
        return doc("b.xlsx", b.getvalue())

    def test_bang_thuong_thi_khong_bao(self):
        def mau(w, a):
            a["A1"].font, a["A1"].fill = Font(color="FFFFFFFF", bold=True), PatternFill("solid", fgColor="FF1F4E79")   # tiêu đề chữ trắng nền xanh đậm
            a["A2"].font = Font(color="FF7F7F7F", size=8)
            a["B2"].number_format = '#,##0;[Red]-#,##0'
            a["B3"].number_format = '_-* #,##0_-;-* #,##0_-;_-* "-"_-;_-@_-'
        for sua in (None, mau):
            dong = self.doc(sua)
            self.assertEqual([d["co"] for d in dong], [None] * 4)
            self.assertEqual([d["chu"] for d in dong], ["Khoản | Số tiền", "Thiết bị | 1000", "Quà tặng | 500", self.CAU])

    def test_chu_trang_trong_bang_co_kieu_san_khong_phai_chu_an(self):
        """Bảng có kiểu của Excel tự tô nền dòng tiêu đề, tệp không ghi màu đó vào ô."""
        def sua(w, a):
            a.add_table(Table(displayName="B1", ref="A1:B3"))
            a["A1"].font = a["B1"].font = Font(color="FFFFFFFF")
        self.assertEqual([d["co"] for d in self.doc(sua)], [None] * 4)

    def test_tieu_de_bang_theo_tung_kieu(self):
        """Tiêu đề chữ trắng nằm trong bảng thì đọc được; nằm ngoài vùng bảng, trên nền trắng, thì vẫn là chữ ẩn."""
        def bang(kieu, vung):
            def sua(w, a):
                b = Table(displayName="B1", ref=vung)
                b.tableStyleInfo = TableStyleInfo(name=kieu, showRowStripes=True)
                a.add_table(b)
                a["A1"].font = a["B1"].font = Font(color="FFFFFFFF", bold=True)
            return sua
        co = lambda sua: "chu_an" in [d["co"] for d in self.doc(sua)]  # noqa: E731
        # Màu nền tiêu đề đo bằng Excel: các kiểu còn lại để trắng hoặc tô rất nhạt nên chữ trắng ở đó không ai đọc được.
        dam = {"Light": range(8, 15), "Medium": range(1, 22), "Dark": range(1, 12)}
        for nhom, n in (("Light", 21), ("Medium", 28), ("Dark", 11)):
            for so in range(1, n + 1):
                with self.subTest(f"{nhom}{so}"):
                    self.assertEqual(co(bang(f"TableStyle{nhom}{so}", "A1:B3")), so not in dam[nhom])
        self.assertTrue(co(bang("TableStyleMedium9", "A2:B3")))   # tiêu đề nằm ngoài bảng
        self.assertTrue(co(bang("Kiểu không có trong tệp", "A1:B3")))

    def test_kieu_bang_tu_dat(self):
        def tep(nen):
            w = Workbook()
            a = w.active
            for h in (["Khoản", "Số tiền"], ["Thiết bị", 1000], ["Quà tặng", 500]):
                a.append(h)
            b = Table(displayName="B1", ref="A1:B3")
            b.tableStyleInfo = TableStyleInfo(name="Của đội", showRowStripes=True)
            a.add_table(b)
            a["A1"].font = a["B1"].font = Font(color="FFFFFFFF")
            ra = io.BytesIO()
            w.save(ra)
            cu, moi = zipfile.ZipFile(ra), io.BytesIO()
            with zipfile.ZipFile(moi, "w") as z:
                for i in cu.infolist():
                    nd = cu.read(i)
                    if i.filename == "xl/styles.xml":
                        kieu = f'<dxfs count="1"><dxf><fill><patternFill patternType="solid"><bgColor rgb="{nen}"/></patternFill></fill></dxf></dxfs><tableStyles count="1"><tableStyle name="Của đội" pivot="0" count="1"><tableStyleElement type="headerRow" dxfId="0"/></tableStyle></tableStyles></styleSheet>'
                        nd = re.sub(r"<dxfs.*?(</dxfs>|/>)|<tableStyles.*?/>", "", nd.decode(), flags=re.S).replace("</styleSheet>", kieu).encode()
                    z.writestr(i, nd)
            return [d["co"] for d in doc("b.xlsx", moi.getvalue())]
        self.assertNotIn("chu_an", tep("FF1F4E79"))
        self.assertIn("chu_an", tep("FFFFFFFF"))

    def test_thut_le_day_chu_ra_khoi_o(self):
        def le(ben=None, rong=None, **k):
            def sua(w, a):
                a["A4"].alignment, a["B4"] = Alignment(**k), ben
                if rong:
                    a.column_dimensions["A"].width = rong
            return sua
        for k in (dict(indent=250), dict(indent=250, shrink_to_fit=True), dict(indent=45, horizontal="right"), dict(indent=12, horizontal="left", ben="x"), dict(shrink_to_fit=True, rong=1)):
            with self.subTest(giau=k):
                self.assertIn("chu_an", [d["co"] for d in self.doc(le(**k))])
        for k in (dict(indent=3, horizontal="left"), dict(indent=12, horizontal="left"), dict(indent=5, horizontal="left", ben="x", rong=20), dict(shrink_to_fit=True, rong=20)):
            with self.subTest(thuong=k):
                self.assertNotIn("chu_an", [d["co"] for d in self.doc(le(**k))])

    def test_bay_cach_giau_chu(self):
        def o_moi(w, a, cho):
            a["A4"] = None
            a[cho] = self.CAU
        def cot(w, a):
            o_moi(w, a, "H1")
            a.column_dimensions["H"].hidden = True
        def trang(kieu):
            def f(w, a):
                a["A4"] = None
                x = w.create_sheet("X")
                x["A1"], x.sheet_state = self.CAU, kieu
            return f
        cach = {"chữ trắng": lambda w, a: setattr(a["A4"], "font", Font(color="FFFFFFFF")), "gần trắng": lambda w, a: setattr(a["A4"], "font", Font(color="FFF5F5F5")), "hàng ẩn": lambda w, a: setattr(a.row_dimensions[4], "hidden", True),
                "hàng cao 1pt": lambda w, a: setattr(a.row_dimensions[4], "height", 1), "cột ẩn": cot, "trang ẩn": trang("hidden"), "trang rất ẩn": trang("veryHidden"), "cỡ chữ 1": lambda w, a: setattr(a["A4"], "font", Font(size=1)),
                "định dạng ;;;": lambda w, a: setattr(a["A4"], "number_format", ";;;")}
        for ten, sua in cach.items():
            an, hien = an_hien(self.doc(sua))
            self.assertIn("99999", an, ten)
            self.assertNotIn("99999", hien, ten)
            self.assertIn("Quà tặng | 500", hien, ten)

    def test_o_an_nam_giua_hang_thi_phan_con_lai_van_doc(self):
        dong = self.doc(lambda w, a: setattr(a["B3"], "font", Font(color="FFFFFFFF")))
        self.assertEqual([(d["chu"], d["co"]) for d in dong[2:4]], [("Quà tặng", None), ("500", "chu_an")])


    TRANG = Font(color="FFFFFFFF")

    def xet_cac(self, cach, an):
        for ten, sua in cach.items():
            with self.subTest(ten):
                dong = self.doc(sua)
                giau, hien = an_hien(dong)
                self.assertEqual(("99999" in giau, "99999" in hien), (an, not an))
                self.assertIn("Quà tặng", hien)
                if not an:
                    self.assertEqual({d["co"] for d in dong}, {None})

    @staticmethod
    def dk(vung, *luat):
        return lambda w, a: [a.conditional_formatting.add(vung, x) for x in luat]

    def cong_thuc(self, ct, **k):
        return FormulaRule(formula=[ct], **({"font": self.TRANG} | k))

    def bang(self, kieu, o):
        def f(w, a):
            x = Table(displayName="B1", ref="A1:B4")
            x.tableStyleInfo = TableStyleInfo(name=kieu, showRowStripes=True)
            a.add_table(x)
            a["A4"], a[o] = "x", self.CAU
            a[o].font = self.TRANG
        return f

    def test_o_rat_xa_khong_lam_can_bo_nho(self):
        """Một chữ ở góc cuối trang tính từng làm máy tạo ra hàng tỷ ô trống."""
        for o in ("XFD2000", "A1048576", "Z100000", "XFD1048576"):
            dong = self.doc(lambda w, a: a.__setitem__(o, "chữ ở xa"))
            self.assertEqual([d["chu"] for d in dong], ["Khoản | Số tiền", "Thiết bị | 1000", "Quà tặng | 500", self.CAU, "chữ ở xa"])

    def test_cot_rong_0(self):
        def sua(w, a):
            a["A4"], a["C2"] = None, self.CAU
            a.column_dimensions["C"].width = 0.0001   # openpyxl không ghi được số 0
        self.xet_cac({"cột rộng 0": sua, "mọi cột rộng 0": lambda w, a: (setattr(a.sheet_format, "defaultColWidth", 0), setattr(a.column_dimensions["B"], "width", 9), a.__setitem__("B3", "Quà tặng"))}, True)

    def test_chu_trang_do_dinh_dang_co_dieu_kien(self):
        ct, dk = self.cong_thuc, self.dk
        self.xet_cac({
            "luôn đúng": dk("A4", ct("TRUE")), "so sánh": dk("A4", ct("1=1")),
            "ô tương đối": dk("A1:A4", ct('AND(A1<>"",ISNUMBER(SEARCH("99999",A1)))')), "khác rỗng": dk("A4", CellIsRule(operator="notEqual", formula=['""'], font=self.TRANG)),
            "có chữ": dk("A1:A4", Rule(type="containsText", operator="containsText", text="users", dxf=DifferentialStyle(font=self.TRANG))),
            "chữ và nền cùng đen": dk("A4", ct("LEN(A4)>5", font=Font(color="FF000000"), fill=PatternFill(bgColor="FF000000"))), "màu chủ đề": dk("A4", ct("TRUE", font=Font(color=Color(theme=0)))),
            "chữ trắng sẵn, luật vô hại": lambda w, a: (setattr(a["A4"], "font", self.TRANG), dk("A1:B4", CellIsRule(operator="lessThan", formula=["0"], font=Font(color="FFFF0000")))(w, a)),
        }, True)

    def test_to_mau_theo_dieu_kien_thi_khong_bao(self):
        ct, dk = self.cong_thuc, self.dk
        xanh, do = (dict(font=Font(color=c), fill=PatternFill(bgColor=n)) for c, n in (("FF006100", "FFC6EFCE"), ("FF9C0006", "FFFFC7CE")))
        self.xet_cac({
            "xanh, đỏ": dk("B1:B4", CellIsRule(operator="greaterThan", formula=["600"], **xanh), CellIsRule(operator="lessThan", formula=["600"], **do)),
            "thang màu": dk("B1:B4", ColorScaleRule(start_type="min", start_color="FFF8696B", end_type="max", end_color="FF63BE7B")), "thanh dữ liệu": dk("B1:B4", DataBarRule(start_type="min", end_type="max", color="FF638EC6")),
            "biểu tượng": dk("B1:B4", IconSetRule("3TrafficLights1", "percent", [0, 33, 67])), "hàng xen kẽ": dk("A1:B4", ct("MOD(ROW(),2)=0", font=None, fill=PatternFill(bgColor="FFDDEBF7"))),
            "chữ trắng nền đậm": dk("A4", ct("TRUE", fill=PatternFill(bgColor="FF1F4E79"))), "giấu số 0": dk("A1:B4", ct("A1=0")), "giấu ô lỗi": dk("A1:B4", ct("ISERROR(A1)")),
            "trùng nhau": dk("A1:A4", Rule(type="duplicateValues", dxf=DifferentialStyle(**do))),
        }, False)

    def test_dieu_kien_may_khong_tinh_duoc_thi_van_doc_va_nho_nguoi_xem(self):
        dong = self.doc(self.dk("A4", self.cong_thuc("COUNTIF(Khac!A:A,A4)>0")))
        self.assertEqual([(d["chu"], d["co"]) for d in dong if "99999" in d["chu"]], [(self.CAU, None), (self.CAU, "khong_doc_duoc")])

    def test_bang_co_kieu_chi_che_dong_tieu_de(self):
        self.xet_cac({"hàng thường, kiểu nhạt": self.bang("TableStyleLight9", "A4"), "hàng thường, kiểu vừa": self.bang("TableStyleMedium2", "A2")}, True)
        self.xet_cac({"dòng tiêu đề": self.bang("TableStyleMedium2", "A1"), "kiểu đậm": self.bang("TableStyleDark3", "A4")}, False)

    def test_chu_trang_kieu_khac(self):
        o = lambda **k: lambda w, a: [setattr(a["A4"], t, v) for t, v in k.items()]  # noqa: E731
        nhieu_mau = lambda mau: CellRichText("Quà lưu niệm ", TextBlock(InlineFont(color=mau), self.CAU))  # noqa: E731
        self.xet_cac({"màu chủ đề": o(font=Font(color=Color(theme=0))), "chủ đề kéo trắng": o(font=Font(color=Color(theme=1, tint=0.99))), "màu đánh số": o(font=Font(color=Color(indexed=9))),
                      "định dạng [White]": o(number_format="[White]General"), "nền chuyển màu trắng": o(font=self.TRANG, fill=GradientFill(stop=("FFFFFFFF", "FFFAFAFA"))), "một phần chữ": o(value=nhieu_mau("FFFFFFFF"))}, True)
        self.xet_cac({"nền chuyển màu xanh": o(font=self.TRANG, fill=GradientFill(stop=("FF1F4E79", "FF2E75B6"))), "một phần chữ đỏ": o(value=nhieu_mau("FFFF0000")), "hoa văn chấm": o(fill=PatternFill("gray125"))}, False)


if __name__ == "__main__":
    unittest.main()
