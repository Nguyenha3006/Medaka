"""Chạy: python -m unittest test_panel_pack. Không gọi AI, không mở mạng."""
import re
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import criteria_map as doi_chieu
import build_pack as lap_ban
from check_pack import doc_nguoc, kiem, kiem_pdf
from build_sample_pack import NGUOI, quyet_dat
from app import dung_demo
from so_cai import LoiSo
from review_ledger import SoXem

HO_SO = ("B01", "B02", "B03", "B04", "B05")


class HoiDong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.td = Path(cls.tam.name) / "so"
        dung_demo(cls.td)
        cls.so, cls.db = SoXem(cls.td), cls.td / "so.db"
        with cls.so._mo():
            for ma in HO_SO:
                quyet_dat(cls.so, ma, {"accuracy": "bao_nham"} if ma == "B04" else None)
        cls.d = {ma: lap_ban.lay(cls.so, ma) for ma in HO_SO}
        cls.html = {ma: lap_ban.ban_1_trang(cls.d[ma]) for ma in HO_SO}

    @classmethod
    def tearDownClass(cls):
        cls.tam.cleanup()

    def so_moi(self):
        tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tam.cleanup)
        dung_demo(Path(tam.name) / "so")
        return SoXem(Path(tam.name) / "so")

    def hong(self, cu, moi, cho, ma="B04"):
        self.assertIn(cu, self.html[ma])
        self.assertTrue(any(cho in x for x in kiem(self.html[ma].replace(cu, moi, 1), self.db, ma)), kiem(self.html[ma].replace(cu, moi, 1), self.db, ma))

    def test_moi_ho_so_deu_khop_so(self):
        for ma in HO_SO:
            for html in (self.html[ma], lap_ban.bo_tai_lieu(self.d[ma])):
                with self.subTest(ma):
                    self.assertEqual(kiem(html, self.db, ma), [])

    def test_ban_gioi_thieu_vua_mot_trang(self):
        def thu(ma):
            pdf = self.td / f"{ma}.pdf"
            lap_ban.in_pdf(self.html[ma], pdf)
            return kiem_pdf(pdf, self.html[ma], True)
        with ThreadPoolExecutor(3) as nhom:
            self.assertEqual(dict(zip(HO_SO, nhom.map(thu, HO_SO))), {ma: [] for ma in HO_SO})

    def test_chua_dat_thi_khong_chay(self):
        so = self.so_moi()
        with self.assertRaises(LoiSo):
            lap_ban.lay(so, "B03")
        self.assertEqual(kiem(self.html["B03"], so.thu_muc / "so.db", "B03"), ["hồ sơ chưa được người quyết Đạt"])
        quyet_dat(so, "B03")
        lap_ban.lay(so, "B03")
        x = so.ho_so("B03")["canh_bao"][0]
        so.danh_gia("B03", 1, x["id"], "dung_la_loi", NGUOI)
        with self.assertRaises(LoiSo):  # có thay đổi sau quyết định
            lap_ban.lay(so, "B03")

    def test_mau_thuan_ghi_ca_hai_so(self):
        for so in ("12 tuần", "10 tuần", "81 triệu đồng", "18 triệu đồng", "tháng 6/2027", "tháng 4/2027"):
            self.assertIn(f'<b class="gt">{so}</b>', self.html["B04"])
        ben = re.search(r'<div class="o" data-bc="\w[^"]*" data-truong="monthly_revenue">.*?</div>', self.html["B04"])[0]
        self.hong(ben, "", "thiếu một bên")

    def test_so_cua_doi_thu_khong_thanh_so_lieu_cua_doi(self):
        so = self.so_moi()
        for x in so.ho_so("B01")["canh_bao"]:
            if x["chi_tieu"] in ("accuracy", "active_users"):
                so.danh_gia("B01", 1, x["id"], "khong_cua_doi", NGUOI, [n["id"] for n in x["nguon"] if n["trang"] == 7])
        quyet_dat(so, "B01", giu=True)
        d, db = lap_ban.lay(so, "B01"), so.thu_muc / "so.db"
        for html in (lap_ban.ban_1_trang(d), lap_ban.bo_tai_lieu(d)):
            self.assertNotRegex(html, "97%|3.000.000|3 triệu người")
            self.assertRegex(html, r'<b class="gt">89%</b>')
            self.assertRegex(html, r'<b class="gt">1.860 người</b>')
            self.assertEqual(kiem(html, db, "B01"), [])
        # Bản dựng trước khi đánh dấu vẫn có 97%: bộ kiểm phải chặn.
        self.assertTrue(any("không phải của đội" in x for x in kiem(self.html["B01"], db, "B01")))

    def test_bao_nham_khong_xac_nhan_so_dung(self):
        self.assertIn("chưa ai xác nhận các số này là đúng", self.html["B04"])

    def test_noi_ro_tep_goc_con_ten_va_cho_xac_nhan_tieu_chi(self):
        bo = lap_ban.bo_tai_lieu(self.d["B04"])
        self.assertIn("Tệp gốc vẫn còn các thông tin đó", bo)
        self.assertIn("Cách xếp: đã được chủ dự án xác nhận", bo)
        self.assertEqual((lap_ban.DAY / "criteria-map.md").read_text(encoding="utf-8"), doi_chieu.lap())

    def test_bat_duoc_ban_bi_sua(self):
        self.hong('<b class="gt">690 người</b>', '<b class="gt">960 người</b>', "giá trị khác sổ")
        self.hong("<span>slide.pptx trang 6</span>", "<span>slide.pptx trang 5</span>", "nguồn khác sổ")
        self.hong("Thử nghiệm 12 tuần tại hai huyện", "Thử nghiệm 12 tuần tại ba huyện", "câu trích")
        self.hong("được 640", "được 650", "không có trong sổ")
        self.hong("<footer>", "<p>Có 3 khách hàng lớn</p><footer>", "không gắn mã")
        self.hong("<footer>", "<p>Giải pháp ấn tượng</p><footer>", "khen chê")
        self.hong('<span data-co="ngay">', '<span data-co="ngay">9', "khác sổ")

    def test_tong_kinh_phi_khong_dung_o_phan_chac_chan(self):
        truoc = self.html["B04"].split('class="khac"')[0]
        self.assertNotIn("Tổng kinh phí", truoc)
        self.assertNotIn("600 triệu đồng", truoc)

    def test_khong_lo_nguoi_va_viec_cua_doi_khac(self):
        for ma in HO_SO:
            ten = {b["gia_tri_goc"] for b in self.so.doc_bang_chung(ma, 1)[1] if b["truong"] == "danh_sach_thanh_vien" and b["gia_tri_goc"]}
            for html in (self.html[ma], lap_ban.bo_tai_lieu(self.d[ma])):
                self.assertNotIn("@", html.split("<body")[1])
                self.assertNotIn("99%", html)  # chữ ẩn trong B05
                self.assertFalse([t for t in ten if t in html])
                self.assertFalse([k for k in HO_SO if k != ma and k in html])

    def test_loi_nguoi_them_giu_nguyen_loi(self):
        so = self.so_moi()
        so.them_loi("B03", 1, "slide.pptx", 5, "Giá 250.000 đồng chưa nói theo lớp <hay> trường", "hoi_doi", NGUOI)
        quyet_dat(so, "B03")
        html = lap_ban.ban_1_trang(lap_ban.lay(so, "B03"))
        self.assertIn("Người xem ghi thêm", html)
        self.assertEqual(kiem(html, so.thu_muc / "so.db", "B03"), [])

    def test_chu_an_bi_bao_nham_thi_noi_la_chua_doc(self):
        """Người xem nói máy báo nhầm “Chữ ẩn” thì chữ đó vẫn chưa được máy đọc, nên bản cho giám khảo phải nói ra."""
        so = self.so_moi()
        an = [x for x in so.ho_so("B05")["canh_bao"] if x["loai"] == "chu_an"]
        self.assertTrue(an)
        for danh, co in (("bao_nham", True), ("dung_la_loi", False)):
            for x in an:
                so.danh_gia("B05", 1, x["id"], danh, NGUOI)
            quyet_dat(so, "B05", giu=True)
            html = lap_ban.ban_1_trang(lap_ban.lay(so, "B05"))
            self.assertEqual("Chữ máy chưa đọc" in html, co)
            self.assertNotIn("99%", html)
            self.assertEqual(kiem(html, so.thu_muc / "so.db", "B05"), [])

    def test_so_doc_tu_anh_van_duyet_duoc(self):
        """Trang quét ảnh: nơi ghi trên bản in có thêm “đọc từ ảnh”, phép soát phải coi là khớp sổ, và vẫn bắt được khi sai trang."""
        import io
        import json
        import intake as nhan
        from ai_doc import LOI_DAN, LoiAI
        from PIL import Image
        from tracking_ledger import SoTheoDoi
        f, lan = io.BytesIO(), []
        anh = [Image.new("RGB", (300, 400), m) for m in ("white", "#fefefe")]
        anh[0].save(f, "PDF", save_all=True, append_images=anh[1:])

        def goi_anh(_):
            lan.append(1)
            return [f"Hiện có {('1.240', '1.500')[len(lan) - 1]} học sinh dùng đều mỗi tuần"]

        def goi(loi_dan, noi_dung, *_):
            if not loi_dan.startswith(LOI_DAN[:60]):
                raise LoiAI("AI giả chỉ đọc hồ sơ")
            return {"ket_qua": [{"truong": "active_users", "gia_tri": n.replace(".", ""), "trich_nguyen_van": t["noi_dung"].strip(), "trang_id": t["trang_id"]}
                                for t in json.loads(noi_dung) for n in ("1.240", "1.500") if n in t["noi_dung"]]}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            so = SoTheoDoi(Path(d))
            so.duyet_luat(so.luat()["bam"], "Người thử")
            nhan.ho_so(so, "A1", [("quet.pdf", f.getvalue())])
            nhan.ca_ba(so, "A1", 1, goi=goi, goi_anh=goi_anh)
            quyet_dat(so, "A1")
            ban = lap_ban.ban_1_trang(lap_ban.lay(so, "A1"))
            self.assertIn("quet.pdf trang 2, đọc từ ảnh", ban)
            self.assertEqual(kiem(ban, Path(d) / "so.db", "A1"), [])
            self.assertTrue(kiem(ban.replace("trang 2, đọc từ ảnh", "trang 1, đọc từ ảnh", 1), Path(d) / "so.db", "A1"))
            so.duyet_bo("A1", 1, so.bo("A1")["bam"], "Bình")

    def test_doc_nguoc(self):
        for chu, so in (("81 triệu đồng", "81000000 VND"), ("0,365 tỷ đồng", "365000000 VND"), ("39.000 đồng", "39000 VND"), ("88,5%", "88.5"), ("1.120 người", "1120"), ("tháng 6/2027", "2027-06"), ("500.000 HKD", "500000 HKD")):
            self.assertEqual(doc_nguoc(chu), so)


if __name__ == "__main__":
    unittest.main()
