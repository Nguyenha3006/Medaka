"""Test màn hình Người xem lỗi trên bản sao dữ liệu demo. Không gọi AI, không cần mạng, không cần PowerPoint."""
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import translate_text as dich
import wording as loi_van
import source_pages as trang_goc
from slides_to_pdf import ten_pdf
from app import dung_demo, tao_app
from review_ledger import BANG


class Nen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name) / "so"
        dung_demo(self.tm)
        self.c = TestClient(tao_app(self.tm))

    def hs(self, ma):
        return self.c.get(f"/api/ho-so/{ma}").json()

    def gui(self, duong, ma, ma_loi=200, **k):
        r = self.c.post(duong, json={"ho_so": ma, "phien_ban": 1, "nguoi": "An", **k})
        self.assertEqual(r.status_code, ma_loi, r.text)
        return r.json() if ma_loi == 200 else r.json()["detail"]

    def danh_gia(self, ma, chon, mac_dinh=None):
        """chon: {tên cảnh báo: kết quả}. mac_dinh cho các cảnh báo còn lại."""
        h = self.hs(ma)
        for x in h["canh_bao"]:
            if kq := chon.get(x["ten"], mac_dinh):
                h = self.gui("/api/danh-gia", ma, canh_bao=x["id"], ket_qua=kq, da_xem=x["danh_gia"] and x["danh_gia"]["id"])
        return h

    def quyet(self, ma, huong, ma_loi=200, **k):
        return self.gui("/api/quyet-dinh", ma, ma_loi, **{"huong": huong, "ly_do": "lý do", "dau": self.hs(ma)["dau"], **k})

    def sql(self, s):
        c = sqlite3.connect(self.tm / "so.db")
        try:
            return c.execute(s).fetchall()
        finally:
            c.close()


class HienThi(Nen):
    def test_danh_sach_dem_dung_theo_muc(self):
        ds = {h["ho_so"]: (*h["so_muc"].values(), h["trang_thai"]) for h in self.c.get("/api/ho-so").json()}
        self.assertEqual(ds, {"B01": (2, 3, 1, "chua_xem"), "B02": (2, 2, 0, "chua_xem"), "B03": (0, 1, 0, "chua_xem"), "B04": (5, 2, 0, "chua_xem"), "B05": (3, 2, 0, "chua_xem")})

    def test_moi_cau_trich_deu_to_sang_dung_cho(self):
        """Cắt lại chữ trong khung tô sáng từ PDF: phải ra đúng câu trích."""
        import pypdfium2
        dem = 0
        for ma in ("B01", "B02", "B03", "B04", "B05"):
            for x in self.hs(ma)["canh_bao"]:
                for n in x["nguon"]:
                    if not n["tep"]:
                        continue
                    self.assertTrue(n["co_anh"] and n["to_sang"], (ma, n))
                    p = self.tm / "slide-pdf" / ten_pdf(n["bam"]) if n["tep"].endswith("pptx") else self.tm / "tep" / n["bam"]
                    pdf = pypdfium2.PdfDocument(p)
                    t = pdf[n["trang"] - 1]
                    w, h = t.get_size()
                    tp = t.get_textpage()
                    chu = "".join(tp.get_text_bounded(a * w - 1, h - d * h - 1, c * w + 1, h - b * h + 1) for a, b, c, d in n["to_sang"])
                    tp.close()
                    t.close()
                    pdf.close()
                    self.assertIn("".join(trang_goc._chu(n["trich"])), "".join(trang_goc._chu(chu)))
                    dem += 1
        self.assertGreater(dem, 40)

    def test_to_duoc_dong_co_gach_noi_cuoi_dong_va_bieu_tuong(self):
        """pdfium trả gạch nối cuối dòng thành \\x02, trả biểu tượng cảm xúc thành hai nửa ký tự."""
        t = next(t for t in self.hs("B03")["tep"] if t["ten"].endswith(".pptx"))
        self.assertEqual(len(trang_goc.to_sang(str(self.tm / "slide-pdf" / ten_pdf(t["bam"])), 8, "Video demo: https://example.com/lop-hoc-xanh")), 2)
        self.assertEqual(trang_goc._chu("\ud83d\ude80 Đã thử lop-hoc\x02xanh"), trang_goc._chu("🚀 Đã thử lop-hoc-xanh"))
        self.assertEqual(trang_goc._chu("✔️"), ["✔"])

    def test_xep_lai_ky_hieu_bi_ghi_xuong_cuoi_dong(self):
        """LibreOffice vẽ "9 → 12" đúng chỗ nhưng ghi mũi tên sau số 12, và chỉ xếp lại trong từng dòng."""
        o = lambda x, y: (x, y, x + .01, y + .02)  # noqa: E731
        self.assertEqual(trang_goc._theo_dong("912→ab", [o(.1, .1), o(.3, .1), o(.31, .1), o(.2, .1), o(.1, .2), o(.2, .2)])[0], "9→12ab")

    def test_khong_thay_cau_thi_khong_to_bua(self):
        t = next(t for t in self.hs("B04")["tep"] if t["ten"].endswith(".pdf"))
        p = str(self.tm / "tep" / t["bam"])
        self.assertEqual(trang_goc.to_sang(p, 6, "câu này không có trong trang"), [])
        self.assertEqual(trang_goc.to_sang(p, 6, "Tiếng Tày | Tháng 9/2026 | 71%"), [])
        self.assertEqual(trang_goc.to_sang(p, 6, ""), [])

    def test_anh_trang_va_slide_chua_doi(self):
        s = next(t for t in self.hs("B04")["tep"] if t["ten"].endswith(".pptx"))
        self.assertEqual(s["so_trang"], 7)
        r = self.c.get(f"/trang/{s['bam']}/4.png")
        self.assertEqual((r.status_code, r.content[:4]), (200, b"\x89PNG"))
        for duong in (f"/trang/{s['bam']}/8.png", f"/trang/{s['bam']}/0.png", "/trang/..%2Fso.db/1.png", "/trang/abc/1.png"):
            self.assertEqual(self.c.get(duong).status_code, 404, duong)
        (self.tm / "slide-pdf" / ten_pdf(s["bam"])).unlink()
        x = next(x for x in self.hs("B04")["canh_bao"] if x["ten"] == "Số tuần thử nghiệm")
        self.assertEqual([n["co_anh"] for n in x["nguon"]], [False, True])
        self.assertIn("Thử nghiệm 12 tuần tại hai huyện", self.c.get(f"/api/chu/{s['bam']}/4").json())

    def test_trang_khong_goi_ra_ngoai_va_ghi_ro_ban_thu(self):
        for duong in ("/man-hinh-cu", "/quy-trinh", "/mo-vong"):
            s = self.c.get(duong).text
            self.assertNotRegex(s + self.c.get("/chung.js").text + self.c.get("/chung.css").text, r"https?://|//cdn|@import|innerHTML")
            self.assertIn("Bản thử, dữ liệu giả lập", s)
        self.assertEqual(self.c.get("/", headers={"host": "la.example.com"}).status_code, 400)

    def test_trang_nao_cung_co_logo_tren_the_trinh_duyet(self):
        trang = {t: self.c.get(t).text for t in ("/", "/man-hinh-cu", "/quy-trinh", "/mo-vong")} | {"trang nộp": (duong_dan.GIAO_DIEN / "public" / "applicant-portal.html").read_text(encoding="utf-8")}
        for t, s in trang.items():
            with self.subTest(t):
                self.assertRegex(s, r'<link rel="icon" type="image/svg\+xml" href="(/assets/|data:image/svg\+xml;base64,)')

    def test_trang_chinh_la_giao_dien_moi(self):
        s = self.c.get("/").text
        tep = re.findall(r'(?:src|href)="([^"]+)"', s)
        self.assertGreaterEqual(len(tep), 2, s)
        for t in tep:   # mọi tệp trang cần đều nằm trên máy này
            self.assertRegex(t, r"^/assets/")
            self.assertEqual(self.c.get(t).status_code, 200, t)
            self.assertRegex(self.c.get(t).headers["content-type"], r"^(text/(javascript|css)|image/svg\+xml)")
        self.assertNotRegex(s, r"https?://|//cdn")
        self.assertEqual(self.c.get("/assets/../../server/app.py").status_code, 404)
        self.assertEqual(self.c.get("/assets/%2e%2e/%2e%2e/.env").status_code, 404)

    def test_thieu_ban_dung_thi_mo_man_hinh_cu(self):
        with patch("app.BAN_DUNG", Path("khong-co")):
            self.assertIn("Bản thử, dữ liệu giả lập", self.c.get("/").text)


class DanhGia(Nen):
    def test_ba_nut_va_doi_y_giu_dong_cu(self):
        self.danh_gia("B04", {"Tháng ra mắt": "dung_la_loi"})
        h = self.danh_gia("B04", {"Tháng ra mắt": "hoi_doi"})
        self.assertEqual((h["da_xem"], h["trang_thai"]), (1, "dang_xem"))
        self.danh_gia("B04", {"Tháng ra mắt": "hoi_doi"})
        self.assertEqual(self.sql("SELECT ket_qua, nguoi FROM danh_gia ORDER BY id"), [("dung_la_loi", "An"), ("hoi_doi", "An")])

    def test_bat_buoc_ten_va_dung_canh_bao(self):
        x = self.hs("B04")["canh_bao"][0]["id"]
        self.assertIn("tên người xem", self.gui("/api/danh-gia", "B04", 409, canh_bao=x, ket_qua="bao_nham", nguoi="  "))
        self.gui("/api/danh-gia", "B04", 409, canh_bao=x, ket_qua="linh_tinh")
        self.gui("/api/danh-gia", "B05", 409, canh_bao=x, ket_qua="bao_nham")
        self.gui("/api/danh-gia", "B04", 409, canh_bao=x, ket_qua="bao_nham", phien_ban=2)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM danh_gia"), [(0,)])

    def test_cho_may_doc_chua_chac_cung_danh_gia_duoc(self):
        h = self.danh_gia("B01", {"Tháng ra mắt": "hoi_doi"})
        self.assertIn("có phải là tháng 12/2027 không", h["thu"])

    def test_khong_phai_so_cua_doi(self):
        x = next(x for x in self.hs("B01")["canh_bao"] if x["chi_tieu"] == "accuracy")
        doi, doi_thu = x["chon_so"]
        self.assertEqual([n["chu"] for n in x["nguon"]], ["89% (tháng 11/2026)", "97%"])
        dang = lambda: next(y["danh_gia"] and y["danh_gia"]["id"] for y in self.hs("B01")["canh_bao"] if y["id"] == x["id"])  # noqa: E731
        gui = lambda ma_loi=200, **k: self.gui("/api/danh-gia", "B01", ma_loi, **{"canh_bao": x["id"], "ket_qua": "khong_cua_doi", "da_xem": dang(), **k})  # noqa: E731
        self.assertIn("Chỉ ra ít nhất một số", gui(409))
        self.assertIn("Chỉ ra ít nhất một số", gui(409, so_sai=["ma-la"]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM danh_gia"), [(0,)])
        h = gui(so_sai=[doi_thu])
        self.assertEqual((h["khong_cua_doi"], h["da_xem"], h["con_loi"]), ([doi_thu], 1, []))
        self.assertFalse(h["thu"])
        self.assertEqual(gui(so_sai=[doi])["khong_cua_doi"], [doi])  # chọn lại số khác cũng là đổi ý
        self.assertEqual(gui(ket_qua="bao_nham")["khong_cua_doi"], [])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM danh_gia"), [(3,)])
        trung = next(x for x in self.hs("B01")["canh_bao"] if x["loai"] == "trung_ho_so")
        self.assertIn("không có số nào", self.gui("/api/danh-gia", "B01", 409, canh_bao=trung["id"], ket_qua="khong_cua_doi", so_sai=[doi]))

    def test_trang_cu_khong_ghi_de_danh_gia(self):
        x = self.hs("B02")["canh_bao"][0]["id"]
        lay = lambda: next(y["danh_gia"] for y in self.hs("B02")["canh_bao"] if y["id"] == x)  # noqa: E731
        self.gui("/api/danh-gia", "B02", canh_bao=x, ket_qua="dung_la_loi", nguoi="Hoa")
        r = self.c.post("/api/danh-gia", json={"ho_so": "B02", "phien_ban": 1, "nguoi": "Tú", "canh_bao": x, "ket_qua": "bao_nham"})
        self.assertEqual((r.status_code, r.json()["da_doi"]), (409, True))
        self.assertIn("Hoa vừa đánh giá cảnh báo này là “Đúng là lỗi”", r.json()["detail"])
        self.assertEqual((lay()["ket_qua"], lay()["nguoi"]), ("dung_la_loi", "Hoa"))
        self.gui("/api/danh-gia", "B02", canh_bao=x, ket_qua="dung_la_loi", nguoi="Tú")   # cùng ý thì không có gì bị ghi đè
        self.assertEqual(self.sql("SELECT COUNT(*) FROM danh_gia"), [(1,)])
        self.gui("/api/danh-gia", "B02", canh_bao=x, ket_qua="bao_nham", nguoi="Tú", da_xem=lay()["id"])
        self.assertEqual(lay()["nguoi"], "Tú")
        self.assertEqual(self.c.post("/api/danh-gia", json={"ho_so": "B02", "phien_ban": 1, "nguoi": "Tú", "canh_bao": "không còn", "ket_qua": "bao_nham"}).json()["da_doi"], True)

    def test_so_chi_them(self):
        h = self.danh_gia("B04", {}, "dung_la_loi")
        x = next(x for x in self.hs("B01")["canh_bao"] if x["chi_tieu"] == "accuracy")
        self.gui("/api/danh-gia", "B01", canh_bao=x["id"], ket_qua="khong_cua_doi", so_sai=x["chon_so"][1:])
        h = self.gui("/api/them-loi", "B04", tep="slide.pptx", trang=2, noi_dung="x", xu_ly="hoi_doi")
        h = self.gui("/api/rut-loi", "B04", loi=h["nguoi_them"][0]["id"])
        self.quyet("B04", "yeu_cau_bo_sung", thu_may=h["thu"], thu_duyet=h["thu"])
        c = sqlite3.connect(self.tm / "so.db")
        self.addCleanup(c.close)
        for b in BANG:
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}", f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError, msg=lenh):
                    c.execute(lenh)


class Thu(Nen):
    def test_hai_loi_van_khac_nhau_va_bao_nham_khong_vao_thu(self):
        h = self.danh_gia("B04", {"Doanh thu một tháng": "dung_la_loi", "Tháng ra mắt": "hoi_doi", "Độ chính xác": "bao_nham"})
        sua, hoi = h["thu"].split("Những điểm nhờ đội làm rõ:")
        self.assertIn("Doanh thu một tháng: slide.pptx trang 4 ghi 81 triệu đồng", sua)
        self.assertIn("Đề nghị đội sửa", sua)
        self.assertIn("Tháng ra mắt: chúng tôi đọc thấy tháng 6/2027", hoi)
        self.assertNotRegex(hoi, "Đề nghị|sai|lỗi")
        self.assertNotIn("Độ chính xác", h["thu"])

    def test_cau_hoi_khong_bao_gio_khang_dinh_doi_sai(self):
        for ma in ("B01", "B02", "B03", "B04", "B05"):
            for x in self.hs(ma)["canh_bao"]:
                if x["vao_thu"]:
                    self.assertRegex(x["hoi"], r"[Nn]hờ đội|không\?", x["ten"])
                    self.assertNotRegex(x["hoi"], "Đề nghị|sai|lỗi|không đúng", x["ten"])
                    self.assertIn("Đề nghị đội", x["sua"])
                self.assertNotRegex(x["ten"] + x["tom_tat"] + x["sua"] + x["hoi"], r"[a-z]+_[a-z]+|Expected|VND|\[")

    def test_chuyen_doi_khac_khong_vao_thu(self):
        h = self.danh_gia("B05", {}, "dung_la_loi")
        self.assertNotRegex(h["thu"], "B01|Vườn Chữ|vuonchu|[Tt]rùng email")
        self.assertNotIn("99%", h["thu"])  # không nhắc lại nội dung chữ ẩn

    def test_chua_chon_gi_thi_chua_co_thu(self):
        self.assertIsNone(self.hs("B04")["thu"])
        h = self.danh_gia("B04", {}, "bao_nham")
        self.assertIsNone(h["thu"])
        self.assertIn("chưa có mục nào", self.quyet("B04", "yeu_cau_bo_sung", 409))

    def test_duyet_dung_ban_dang_thay(self):
        cu = self.danh_gia("B04", {}, "dung_la_loi")["thu"]
        moi = self.danh_gia("B04", {"Độ chính xác": "bao_nham"})["thu"]
        self.assertIn("vừa thay đổi", self.quyet("B04", "yeu_cau_bo_sung", 409, thu_may=cu, thu_duyet=cu))
        self.assertIn("vừa thay đổi", self.quyet("B04", "yeu_cau_bo_sung", 409))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM quyet_dinh"), [(0,)])
        h = self.quyet("B04", "yeu_cau_bo_sung", thu_may=moi, thu_duyet=moi)
        self.assertEqual((h["trang_thai"], h["quyet_dinh"][-1]["thu_duyet"], h["quyet_dinh"][-1]["nguoi"]), ("yeu_cau_bo_sung", moi, "An"))


    def test_sua_tay_thi_luu_ca_hai_ban(self):
        may = self.danh_gia("B04", {}, "dung_la_loi")["thu"]
        sua = may.replace("Chào đội", "Thân gửi đội") + "\r\nHạn trả lời: thứ Sáu."
        for trong in (None, "", "  \n "):
            self.assertIn("nội dung thư", self.quyet("B04", "yeu_cau_bo_sung", 409, thu_may=may, thu_duyet=trong))
        cau = ["Thân gửi đội Tiếng Quê,", "Hạn trả lời: thứ Sáu."]   # câu người duyệt tự viết thì phải đọc lại một lần
        self.assertIn("không có trong thư mẫu", self.quyet("B04", "yeu_cau_bo_sung", 409, thu_may=may, thu_duyet=sua))
        self.assertIn("không có trong thư mẫu", self.quyet("B04", "yeu_cau_bo_sung", 409, thu_may=may, thu_duyet=sua, da_doc=cau[:1]))
        q = self.quyet("B04", "yeu_cau_bo_sung", thu_may=may, thu_duyet=sua, da_doc=cau)["quyet_dinh"][-1]
        self.assertEqual((q["thu_may"], q["thu_duyet"]), (may, sua.replace("\r\n", "\n")))
        self.assertEqual(self.sql("SELECT thu_may, thu_duyet FROM quyet_dinh_them"), [(may, sua.replace("\r\n", "\n"))])

    def test_huong_khac_thi_khong_luu_thu(self):
        may = self.danh_gia("B04", {}, "hoi_doi")["thu"]
        self.quyet("B04", "dat", thu_may=may, thu_duyet="x")
        self.assertEqual(self.sql("SELECT thu_may, thu_duyet FROM quyet_dinh_them"), [(None, None)])


class NguoiThem(Nen):
    def test_luu_rieng_khong_tinh_cho_may(self):
        truoc = self.hs("B04")
        may = self.sql("SELECT COUNT(*) FROM phat_hien")
        h = self.gui("/api/them-loi", "B04", tep="thuyet-minh.pdf", trang=9, noi_dung="Dự kiến 420 triệu dựa vào đâu?", xu_ly="hoi_doi")
        self.assertEqual((h["so_muc"], len(h["canh_bao"]), h["da_xem"]), (truoc["so_muc"], 7, 0))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM phat_hien"), may)
        self.assertEqual([(x["nguoi"], x["tep"], x["trang"]) for x in h["nguoi_them"]], [("An", "thuyet-minh.pdf", 9)])
        self.assertIn("thuyet-minh.pdf trang 9: Dự kiến 420 triệu dựa vào đâu?", h["thu"])
        h = self.gui("/api/rut-loi", "B04", loi=h["nguoi_them"][0]["id"])
        self.assertEqual((h["nguoi_them"], h["thu"]), ([], None))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loi_nguoi_them"), [(1,)])

    def test_thieu_noi_dung_tep_trang_ten_thi_khong_ghi(self):
        dung = {"tep": "slide.pptx", "trang": 2, "noi_dung": "x", "xu_ly": "dung_la_loi"}
        for sai in ({"noi_dung": " "}, {"tep": "khac.pdf"}, {"trang": 0}, {"trang": 8}, {"xu_ly": "bao_nham"}, {"nguoi": ""}):
            self.gui("/api/them-loi", "B04", 409, **{**dung, **sai})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loi_nguoi_them"), [(0,)])


class QuyetDinh(Nen):
    def test_bat_buoc_ten_ly_do_huong(self):
        self.danh_gia("B03", {}, "bao_nham")
        self.assertIn("tên người quyết", self.quyet("B03", "dat", 409, nguoi=" "))
        self.assertIn("lý do", self.quyet("B03", "dat", 409, ly_do=" "))
        self.quyet("B03", "tu_choi", 409)
        self.quyet("B03", "khong_dat_hoac_qua_han", 409)
        self.quyet("B03", "dat", 409, vi_sao="qua_han")
        h = self.quyet("B03", "dat")
        self.assertEqual((h["trang_thai"], h["quyet_dinh"][-1]["thu_duyet"]), ("dat", None))

    def test_chi_qua_han_moi_duoc_quyet_khi_chua_xem_het(self):
        self.danh_gia("B02", {"Độ chính xác": "dung_la_loi"})
        for huong, vs in (("dat", None), ("yeu_cau_bo_sung", None), ("khong_dat_hoac_qua_han", "khong_dat")):
            self.assertIn("Còn 3 cảnh báo chưa xem", self.quyet("B02", huong, 409, vi_sao=vs))
        for thieu in ({"nguoi": ""}, {"ly_do": ""}):
            self.quyet("B02", "khong_dat_hoac_qua_han", 409, vi_sao="qua_han", **thieu)
        q = self.quyet("B02", "khong_dat_hoac_qua_han", vi_sao="qua_han")
        self.assertEqual((q["trang_thai"], q["quyet_dinh"][-1]["so_chua_xem"], q["quyet_dinh"][-1]["so_canh_bao"]), ("qua_han", 3, 4))

    def test_dat_khi_con_loi_phai_co_ly_do_cho_qua(self):
        self.danh_gia("B03", {}, "hoi_doi")
        self.gui("/api/them-loi", "B03", tep="slide.pptx", trang=1, noi_dung="Người thấy lỗi", xu_ly="dung_la_loi")
        self.assertIn("lý do cho qua 1 mục", self.quyet("B03", "dat", 409))
        self.quyet("B03", "dat", 409, ly_do_cho_qua="  ")
        q = self.quyet("B03", "dat", ly_do_cho_qua="Lỗi nhỏ")["quyet_dinh"][-1]
        self.assertEqual((q["ly_do_cho_qua"], q["so_con_loi"]), ("Lỗi nhỏ", 1))

    def test_doi_danh_gia_sau_quyet_dinh_thi_bao_quyet_lai(self):
        self.danh_gia("B03", {}, "bao_nham")
        self.quyet("B03", "dat")
        h = self.gui("/api/them-loi", "B03", tep="slide.pptx", trang=1, noi_dung="x", xu_ly="dung_la_loi")
        self.assertEqual(h["trang_thai"], "can_quyet_lai")
        self.assertIn("không phải báo cáo", self.quyet("B03", "bao_cao_sau_xet_chon", 409))
        self.assertNotIn("bao_cao_sau_xet_chon", h["huong"])
        self.assertEqual(self.quyet("B03", "khong_dat_hoac_qua_han", vi_sao="khong_dat")["trang_thai"], "khong_dat")
        h = self.gui("/api/rut-loi", "B03", loi=h["nguoi_them"][0]["id"])
        self.assertEqual((h["trang_thai"], len(h["quyet_dinh"])), ("can_quyet_lai", 2))

    def test_trang_cu_khong_ghi_de_quyet_dinh_moi_hon(self):
        self.danh_gia("B03", {}, "bao_nham")
        cu = self.hs("B03")["dau"]   # hai người cùng mở trang này
        self.quyet("B03", "dat", nguoi="Bình")
        r = self.c.post("/api/quyet-dinh", json={"ho_so": "B03", "phien_ban": 1, "nguoi": "Chi", "huong": "khong_dat_hoac_qua_han", "vi_sao": "khong_dat", "ly_do": "x", "dau": cu})
        self.assertEqual((r.status_code, r.json()["da_doi"]), (409, True))
        self.assertIn("của Bình", r.json()["detail"])
        self.assertEqual(self.hs("B03")["trang_thai"], "dat")
        self.quyet("B03", "khong_dat_hoac_qua_han", vi_sao="khong_dat")   # đọc lại rồi thì vẫn đổi được

    def test_co_nguoi_doi_danh_gia_thi_trang_cu_phai_doc_lai(self):
        h = self.danh_gia("B03", {}, "bao_nham")
        self.danh_gia("B03", {h["canh_bao"][0]["ten"]: "dung_la_loi"})
        self.assertIn("vừa thay đổi", self.quyet("B03", "dat", 409, dau=h["dau"]))
        self.gui("/api/them-loi", "B03", tep="slide.pptx", trang=1, noi_dung="thiếu nguồn", xu_ly="hoi_doi")
        self.assertNotEqual(self.hs("B03")["dau"], h["dau"])

    def test_thieu_dau_thi_khong_nhan(self):
        self.assertEqual(self.c.post("/api/quyet-dinh", json={"ho_so": "B03", "phien_ban": 1, "nguoi": "An", "huong": "dat", "ly_do": "x"}).status_code, 422)

    def test_ghi_hong_nua_chung_thi_khong_con_gi(self):
        from review_ledger import SoXem
        so, goc = SoXem(self.tm), SoXem._them
        for x in so.ho_so("B03")["canh_bao"]:
            so.danh_gia("B03", 1, x["id"], "bao_nham", "An")
        so._them = lambda c, bang, **cot: (_ for _ in ()).throw(RuntimeError("mất điện")) if bang == "quyet_dinh_them" else goc(so, c, bang, **cot)
        with self.assertRaises(RuntimeError):
            so.quyet("B03", 1, "An", "dat", "lý do")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM quyet_dinh"), [(0,)])


class LoiVan(unittest.TestCase):
    def test_gia_tri(self):
        for truong, vao, ra in (("monthly_revenue", "VND 81000000", "81 triệu đồng"), ("x", "VND 1500000", "1,5 triệu đồng"), ("x", "VND 59000", "59.000 đồng"), ("x", "VND 2000000000", "2 tỷ đồng"),
                                ("x", "HKD 120000", "120.000 HKD"), ("accuracy", "88.5", "88,5%"), ("active_users", "1860", "1.860 người"), ("launch_date", "2027-06", "tháng 6/2027"), ("x", "Nguyễn An", "Nguyễn An")):
            self.assertEqual(loi_van.gia_tri(truong, vao), ra)

    def test_moi_loai_canh_bao_deu_co_loi(self):
        ng = {"tep": "a.pdf", "trang": 3, "vi_tri": "trang 3", "thoi_diem": None, "truong": "budget_row", "gia_tri": "5"}
        for loai, nd in (("trung_dong", "'Máy chủ' 90 xuất hiện hai lần"), ("khong_doc_duoc", "trang ảnh"), ("doc_lech", "AI và luật đọc cùng một câu ra 1 và 2"), ("thieu", "không thấy phần 'Technical solution' trong đề án"), ("dieu_kien", "[người quyết] Điều kiện mới")):
            d = loi_van.dien_ta({"loai": loai, "chi_tieu": "budget", "noi_dung": nd, "nguon": [ng, ng]})
            self.assertTrue(all(d.values()), (loai, d))
            self.assertNotRegex(" ".join(d.values()), r"\[|Technical")

    def test_khong_thay_so_thanh_vien_thi_noi_la_chua_thay(self):
        """Máy không tìm thấy thì trong sổ có một dòng rỗng. Trước đây câu đó thành "None ghi None"."""
        rong = {"tep": None, "trang": None, "vi_tri": None, "thoi_diem": None, "truong": "so_thanh_vien", "gia_tri": None}
        for ng in ([rong], [], [rong, {**rong, "truong": "danh_sach_thanh_vien"}]):
            d = loi_van.dien_ta({"loai": "dieu_kien", "chi_tieu": "so_thanh_vien", "noi_dung": "[hỏi lại] số thành viên", "nguon": ng})
            self.assertTrue(d["tom_tat"].startswith("Chưa tệp nào nêu số thành viên. Thể lệ"), d)
            self.assertNotRegex(" ".join(d.values()), "None|ghi ,|thấy chưa")
        co = {**rong, "tep": "a.pdf", "trang": 2, "vi_tri": "trang 2", "gia_tri": "6"}
        d = loi_van.dien_ta({"loai": "dieu_kien", "chi_tieu": "so_thanh_vien", "noi_dung": "quá 5 người", "nguon": [rong, co]})
        self.assertTrue(d["tom_tat"].startswith("a.pdf trang 2 ghi 6 người. Thể lệ"), d)

    def test_ai_chua_doc_thi_khong_noi_la_ho_so_khong_ghi(self):
        p = {"loai": "dieu_kien", "chi_tieu": "so_thanh_vien", "noi_dung": "[hỏi lại] Đội không quá 5 người; chưa tệp nào nêu số thành viên", "nguon": [], "ai_chua_doc": True}
        d = loi_van.dien_ta(p)
        self.assertNotIn("Chưa tệp nào", " ".join(d.values()))
        self.assertIn("AI chưa đọc hồ sơ này", d["tom_tat"])
        d = loi_van.dien_ta({**p, "goi_y": [{"tep": "a.pdf", "vi_tri": "trang 2", "trang": 2, "trich": "Nhóm có 6 thành viên."}]})
        for c in ("tom_tat", "sua", "hoi"):
            self.assertIn("a.pdf trang 2 viết “Nhóm có 6 thành viên”. Thể lệ", d[c])
            self.assertIn("Thể lệ: Đội không quá 5 người.", d[c])

    def test_tim_cau_noi_ve_so_nguoi_va_video(self):
        tim = lambda c, co=None: [x["trich"] for x in loi_van.cau_so_nguoi([{"tep": "a.pdf", "vi_tri": "trang 2", "chu": c, "co": co}])]  # noqa: E731
        for c in ("Nhóm có 6 thành viên, gồm sinh viên ngành sinh học.", "Đội gồm 4 thành viên", "Đội thực hiện có 4 người, đều đã làm việc cùng nhau.", "Nhóm sáng lập có ba người", "We are a team of 5.", "Our 4-member team", "Chúng em gồm năm bạn"):
            self.assertEqual(tim(c), [c], c)
        self.assertEqual(tim("Mở đầu. Nhóm có 6 thành viên. Hết."), ["Nhóm có 6 thành viên."])
        for c in ("Đã phỏng vấn 20 người ở ba trường", "Dự kiến nhóm có 8 thành viên vào năm sau", "Mỗi lớp có 35 học sinh", "Có 1.860 người dùng"):
            self.assertEqual(tim(c), [], c)
        self.assertEqual(tim("Nhóm có 6 thành viên", "chu_an"), [])
        # Nhắc lại thể lệ thì không phải số người của đội.
        for c in ("This challenge is the first example: five members at most, a PPT proposal, a demo video and four criteria weighted 30, 25, 25 and 20.", "Teams of up to 5 members", "A team of five members at most",
                  "Each team has 4 people", "Teams have 3-5 members", "Between three and five members", "Maximum of 5 members", "5 members or fewer", "Đội tối đa 5 thành viên", "Không quá 5 thành viên", "Mỗi đội có 5 người",
                  "Từ 3 đến 5 thành viên", "5 thành viên trở xuống", "Một thành viên phụ trách phần cứng", "One member handles the data"):
            self.assertEqual(tim(c), [], c)
        for c in ("Individual entry, application AB-0001", "A one-person team", "Dự thi cá nhân", "Nhóm chỉ có một người", "The limit is five members at most; our team has 4 people."):
            self.assertEqual(tim(c), [c], c)
        dai = "Phần mở đầu nói về trường học và các lớp đang dùng thử, chưa nhắc gì tới đội, " * 2 + "Individual entrant, Hanoi University"
        self.assertTrue(tim(dai)[0].endswith("Individual entrant, Hanoi University") and tim(dai)[0] in dai and len(tim(dai)[0]) < 100, tim(dai))
        # Nhắc tới video mà không thấy link: chỉ rõ chỗ để người mở ra xem.
        dong = [{"tep": "a.pdf", "vi_tri": "trang 25", "chu": "Demo video Google Drive, 2 min 47 s", "co": None}, {"tep": "a.pdf", "vi_tri": "trang 26", "chu": "Demo videos", "co": None},
                {"tep": "a.pdf", "vi_tri": "trang 27", "chu": "Demo video", "co": "chu_an"}]
        gy = loi_van.cau_video(dong, ["demo video", "示範影片"])
        self.assertEqual([(x["trang"], x["trich"]) for x in gy], [(25, "Demo video Google Drive, 2 min 47 s")])
        ke = {"tep": "a.pdf", "vi_tri": "trang 7", "chu": "The rules ask for a PPT proposal and a demo video.", "co": None}
        self.assertEqual(loi_van.cau_video([ke, *dong], ["demo video"]), gy)   # câu chỉ kể tới video thì nhường dòng có tên gọi đứng đầu
        self.assertEqual([x["trang"] for x in loi_van.cau_video([ke], ["demo video"])], [7])
        self.assertEqual(loi_van.cau_video(dong, []), [])
        self.assertEqual(len(loi_van.cau_video([{**dong[0], "chu": "請看示範影片連結"}], ["示範影片"])), 1)
        p = {"loai": "dieu_kien", "chi_tieu": "video", "noi_dung": "[người quyết] Có video demo", "nguon": []}
        self.assertEqual((loi_van.muc_do(p), loi_van.muc_do({**p, "goi_y": gy})), ("ro", "xem"))
        self.assertEqual(loi_van.dien_ta(p)["tom_tat"], "Không tìm thấy link video demo trong các tệp")
        d = loi_van.dien_ta({**p, "goi_y": gy})
        for c in ("tom_tat", "sua", "hoi"):
            self.assertIn("a.pdf trang 25 viết “Demo video Google Drive, 2 min 47 s”", d[c])
            for t in ("en", "zh"):
                self.assertFalse(dich.con_viet(dich.dich(d[c], t)), dich.dich(d[c], t))

    def test_goi_dung_ten_phan_con_thieu(self):
        for nd, phan in (("không thấy phần 'Technical solution' trong đề án", "Giải pháp kỹ thuật"), ("không thấy phần 'Kết quả mong đợi' trong đề án", "Kết quả mong đợi"),
                         ("[hỏi lại] chưa nhận ra phần 'Industry pain points', 'Cách làm' trong đề án; slide chưa rõ thuộc phần nào: 'Kết quả mong đợi'", "Vấn đề cần giải quyết và Cách làm")):
            d = loi_van.dien_ta({"loai": "thieu", "chi_tieu": "x", "noi_dung": nd, "nguon": []})
            self.assertEqual(d["ten"], f"Phần {phan}")
            self.assertIn(f"phần {phan}", d["sua"])
            self.assertIn(f"phần {phan}", d["hoi"])

    def test_gioi_han_so_nguoi_lay_tu_dieu_luat(self):
        ng = {"tep": "a.pdf", "trang": 2, "vi_tri": "trang 2", "thoi_diem": None, "truong": "so_thanh_vien", "gia_tri": "6"}
        for luat, nd, nguon in (("Đội không quá 4 người", "[người quyết] Đội không quá 4 người", [ng]), ("Đội có ít nhất 7 người", "[hỏi lại] Đội có ít nhất 7 người.", [ng]),
                                ("Đội không quá 4 người", "[hỏi lại] Đội không quá 4 người; chưa tệp nào nêu số thành viên, danh sách có 3 tên", [])):
            d = loi_van.dien_ta({"loai": "dieu_kien", "chi_tieu": "so_thanh_vien", "noi_dung": nd, "nguon": nguon})
            for cau in ("tom_tat", "sua", "hoi"):
                self.assertIn(f"Thể lệ: {luat}.", d[cau])
                self.assertNotRegex(d[cau], r"5 người|người hướng dẫn|\.\.|\[")


if __name__ == "__main__":
    unittest.main()
