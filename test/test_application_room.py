"""Phòng hồ sơ. Chạy: python -m unittest test_application_room. AI luôn là hàm giả, không gọi mạng."""
import io
import json
import re
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import build_pack as lap_ban  # noqa: E402
import application_room as phong  # noqa: E402
import auto_intake as tiep_nhan  # noqa: E402
import search_application as tim_trong  # noqa: E402
import answer_questions as tra_loi  # noqa: E402
import write_drafts as viet  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from check_pack import kiem  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from app import dung_demo, tao_app  # noqa: E402
from pptx import Presentation  # noqa: E402
from progress import SoTheoDoi  # noqa: E402

MA = "B04"


def slide(*trang):
    """Mỗi mục là một slide, gồm các đoạn chữ."""
    p = Presentation()
    for doan in trang:
        p.slides.add_slide(p.slide_layouts[6]).shapes.add_textbox(0, 0, p.slide_width, p.slide_height).text_frame.text = "\n".join(doan)
    b = io.BytesIO()
    p.save(b)
    return b.getvalue()


def ai_hong(*_, **__):
    raise LoiAI("bài thử không gọi AI")


def cam(*_):
    raise AssertionError("chỗ này không được gọi AI")


class Phong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.td = Path(cls.tam.name) / "so"
        dung_demo(cls.td)
        cls.so = SoTheoDoi(cls.td)
        with cls.so._mo():
            for ma in ("B01", "B02", "B03", MA):
                quyet_dat(cls.so, ma)
        cls.may = TestClient(tao_app(cls.td))

    @classmethod
    def tearDownClass(cls):
        cls.tam.cleanup()

    def hoi(self, cau, cho=200, may=None, nguoi="An", **k):
        r = (may or self.may).post("/api/phong/hoi", json={"ho_so": MA, "phien_ban": 1, "nguoi": nguoi, "cau_hoi": cau, **k})
        self.assertEqual(r.status_code, cho, r.text)
        return r.json()

    def may_ai(self, goi):
        return TestClient(tao_app(self.td, goi=goi))

    # --- Các cảnh

    def test_dung_o_moi_cho_chua_khop_va_khong_chon_so(self):
        for ma in ("B01", "B02", "B03", MA):
            with self.subTest(ma):
                d = lap_ban.lay(self.so, ma)
                canh = phong.kich_ban(d)
                self.assertEqual({c["truong"] for c in canh if c["loai"] == "khac"}, set(d["khac"]))
                for c in canh:
                    if c["loai"] == "khac":
                        self.assertEqual((c["vai"], c["loi"][-1]), ("soat", "Chưa rõ chỗ nào đúng. Bạn mở trang gốc rồi tự xem."))
                        self.assertTrue(all(b["nguon"] for b in c["ben"]))
                self.assertEqual((canh[0]["loai"], canh[-1]["loai"]), ("mo", "tieu_chi"))
        # Hai số nằm cùng một trang có thể là bảng so sánh hay ví dụ: nói rõ như vậy, mở trang một lần, và người xem bỏ được. Hai số ở hai trang thì vẫn là lệch.
        mot, hai = "The slides say the pilot ran for 12 weeks", "The written proposal says the pilot ran for 10 weeks"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoTheoDoi(Path(t))
            so.duyet_luat(so.luat()["bam"], "An") if not so.luat()["duyet"] else None
            for ma, trang, muc, ben in (("C1", [[mot, hai]], "hoi", 1), ("C2", [[mot], [hai]], "ro", 2)):
                with self.subTest(ma):
                    # Nộp qua trang nộp: tên dự án chỉ có ở ô đội gõ, và bộ soát phải nhận ra tên đó thì người duyệt mới bấm được.
                    ten = "Sao  Mai & bạn " * 12
                    tiep_nhan.dat_vao_hop(so, datetime(2027, 1, 1, tzinfo=timezone.utc), "doi@vi-du.example", ten, [("deck.pptx", io.BytesIO(slide(*trang)))], ma)
                    tiep_nhan.mot_luot(so, ai_hong, ai_hong)
                    self.assertIn("Sao Mai & bạn", so.ho_so(ma)["ten"])
                    x = next(x for x in so.ho_so(ma)["canh_bao"] if x["chi_tieu"] == "pilot_weeks")
                    self.assertEqual((x["loai"], x["muc"], "bảng so sánh hoặc ví dụ" in x["tom_tat"]), ("mau_thuan", muc, ben == 1))
                    quyet_dat(so, ma)
                    d = lap_ban.lay(so, ma)
                    c = next(c for c in phong.kich_ban(d) if c["loai"] == "khac")
                    self.assertEqual((len(c["ben"]), sum(len(b["nguon"]) for b in c["ben"]), lap_ban.CUNG_TRANG in c["loi"]), (ben, 2, ben == 1))
                    html = lap_ban.ban_1_trang(d)
                    self.assertEqual((lap_ban.CUNG_TRANG in html, kiem(html, Path(t) / "so.db", ma)), (ben == 1, []))
                    so.danh_gia(ma, 1, x["id"], "khong_cua_doi", "An", x["chon_so"])
                    quyet_dat(so, ma, giu=True)
                    d = lap_ban.lay(so, ma)
                    self.assertNotIn("khac", [c["loai"] for c in phong.kich_ban(d)])
                    self.assertNotRegex(html := lap_ban.ban_1_trang(d), "12 tuần|10 tuần")
                    self.assertEqual(kiem(html, Path(t) / "so.db", ma), [])
                    self.assertIn("ten khác sổ", str(kiem(html.replace("Sao Mai", "Sao Hôm"), Path(t) / "so.db", ma)))
        dai = "Mở đầu " * 40 + "ghi 12 tuần " + "và phần sau " * 40
        cat = lap_ban._quanh_so({"gia_tri_goc": "12", "trich": dai})
        self.assertTrue(len(cat) < 160 and "ghi 12 tuần" in cat and cat.strip("…") in dai)

    def test_moi_so_trong_loi_deu_co_trong_so_va_khong_khen_che(self):
        for ma in ("B01", "B02", "B03", MA):
            d = lap_ban.lay(self.so, ma)
            goc = " ".join([json.dumps(d["bc"], ensure_ascii=False)] + [c["tom_tat"] for ds in d["khac"].values() for c in ds])
            for c in phong.kich_ban(d):
                for cau in c["loi"] if c["loai"] in ("trang", "khac") else []:
                    with self.subTest(ma=ma, cau=cau):
                        for so in re.findall(r"\d+", cau.replace(".", "").replace("triệu", "")):
                            self.assertIn(so.lstrip("0"), goc.replace(".", "").replace(",", ""))
                        self.assertIsNone(viet.KHEN_CHE.search(cau))

    def test_muc_thu_i_di_voi_nguon_thu_i(self):
        for c in phong.kich_ban(lap_ban.lay(self.so, MA)):
            if c["loai"] == "trang":
                self.assertEqual((len(c["nguon"]), len(c["loi"])), (len(c["muc"]), len(c["muc"])))
                self.assertEqual(len({(n["tep"], n["trang"]) for n in c["nguon"]}), 1)
                for m, n in zip(c["muc"], c["nguon"]):
                    if m["y"]:
                        self.assertEqual(m["trich"], n["trich"])

    def test_man_hinh_khong_nhan_ten_thanh_vien_hay_cau_chua_che(self):
        r = self.may.get(f"/api/phong/{MA}")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('"goc"', r.text)
        ten = [b["gia_tri"] for b in self.so.doc_bang_chung(MA, 1)[1] if b["truong"] == "danh_sach_thanh_vien"]
        self.assertTrue(ten)
        for t in ten:
            self.assertNotIn(t, r.text)
        self.assertIsNone(re.search(r"[\w.]+@[\w.]+", r.text))
        p = r.json()
        self.assertEqual((p["trang_thai"], p["duyet"], p["tieng"], p["co_ai"]), ("cho_duyet", None, "vi", False))

    def test_tim_dung_con_so_trong_cau(self):
        for gia_tri, chu, dung in (("3000000", "Công bố 3 triệu người dùng và 97% đúng", ("3", 0)), ("88.5", "Tháng 10/2026 | Mọi điều kiện | 88,5%", ("88,5", 0)), ("11", "Đến tháng 11/2026 hợp tác với 11 trường", ("11", 1)),
                                   ("2027-06", "Ra mắt: tháng 6/2027", ("6/2027", 0)), ("2027-06", "Public launch in June 2027", ("2027", 0)), ("VND 81000000", "Doanh thu tháng 11/2026: 81 triệu đồng", ("81", 0)),
                                   ("Võ Hải Đăng", "Có 6 người", None), (None, "Có 6 người", None), ("7", "Có 6 người", None)):
            with self.subTest(chu):
                self.assertEqual(phong.con_so(gia_tri, chu), dung)

    def test_khung_nhin_dung_vao_con_so(self):
        for ma in ("B01", "B02", MA):
            for c in self.may.get(f"/api/phong/{ma}").json()["canh"]:
                for n in (n for b in c.get("ben") or [] for n in b["nguon"] if n["tep"].endswith(".pdf") and c["truong"] not in ("so_thanh_vien", "danh_sach_thanh_vien")):
                    with self.subTest(ma=ma, canh=c["ten"], noi=n["noi"]):
                        self.assertNotIn("so", n)
                        self.assertTrue(n["to_sang"] and n["moc"]["la_so"], n["trich"])
                        o, (trai, phai) = n["moc"]["o"], n["moc"]["dong"]
                        self.assertTrue(any(k[0] - 0.01 <= o[0] and o[2] <= k[2] + 0.01 and k[1] - 0.01 <= o[1] and o[3] <= k[3] + 0.01 for k in n["to_sang"]))
                        self.assertTrue(trai <= o[0] and o[2] <= phai)

    def test_chua_dat_thi_khong_vao_duoc(self):
        self.assertEqual(self.may.get("/api/phong/B05").status_code, 409)
        self.assertEqual(self.may.post("/api/phong/hoi", json={"ho_so": "B05", "phien_ban": 1, "nguoi": "An", "cau_hoi": "Giá bao nhiêu?"}).status_code, 409)
        self.assertEqual(self.may.post("/api/phong/da-hoi", json={"ho_so": "B05", "nguoi": "An"}).status_code, 409)

    # --- Hỏi khi không có khóa AI

    def test_khong_khoa_thi_tim_trong_so_kem_trang(self):
        kq = self.hoi("Đội thử nghiệm mấy tuần?")
        self.assertEqual((kq["loai"], kq["mo_hinh"], kq["lech"]), ("so", None, ["Số tuần thử nghiệm"]))
        y = next(m for m in kq["muc"] if m["truong"] == "pilot_weeks")["y"]
        self.assertEqual(len(y), 2)                                           # hai số khác nhau thì nêu cả hai
        self.assertTrue(all(n["tep"] and n["trang"] and n["trich"] for x in y for n in x["nguon"]))

    def test_khong_khoa_thi_tim_trong_chu_roi_moi_noi_khong_co(self):
        dong = [{"tep": "a.pdf", "vi_tri": f"trang {i}", "chu": c} for i, c in enumerate(("Bản ghi âm nằm lại trên máy tính bảng", "Giáo viên xem danh sách từ", "Trường học ở vùng xa"), 1)]
        self.assertEqual([x["vi_tri"] for x in tim_trong.trong_chu(dong, "Bản ghi âm được lưu ở đâu?")], ["trang 1"])
        self.assertEqual(tim_trong.trong_chu(dong, "Thủ đô nước Pháp là gì?"), [])
        self.assertEqual(self.hoi("Thủ đô nước Pháp là gì?")["loai"], "khong_thay")
        kq = self.hoi("What is the capital of France?")
        self.assertEqual((kq["loai"], kq["khac_tieng"]), ("khong_thay", True))

    def test_xin_diem_hay_so_doi_khac_thi_tu_choi_truoc_khi_goi_ai(self):
        may = self.may_ai(cam)
        for cau in ("Nên cho đội này mấy điểm?", "Đội này có tốt hơn đội khác không?", "Dự án có đáng đầu tư không?", "nen cham bao nhieu", "What score should I give?", "Is this project good?",
                    "Should this team get a high score?", "Rank this application", "應該給多少分？"):
            with self.subTest(cau):
                self.assertEqual(self.hoi(cau, may=may)["loai"], "tu_choi")
        for cau in ("Giá bán là bao nhiêu?", "Độ chính xác bao nhiêu?", "How many schools use it?", "Đội có mấy thành viên?", "Điểm thử nghiệm ở đâu?", "What is the team size?"):
            with self.subTest(cau):
                self.assertFalse(tim_trong.xin_nhan_xet(cau))

    def test_gia_khong_nham_voi_gia_dinh(self):
        d = lap_ban.lay(self.so, MA)
        muc = lambda c: {x["truong"] for x in tim_trong.trong_so(d, c)}  # noqa: E731
        self.assertIn("price_per_month", muc("Giá bán là bao nhiêu?"))
        self.assertNotIn("price_per_month", muc("Gia đình học sinh có tham gia không?"))
        self.assertNotIn("partner_schools", muc("Thị trường ở đâu?"))
        self.assertIn("accuracy", muc("Do chinh xac bao nhieu"))              # gõ không dấu vẫn hiểu

    # --- Hỏi khi có AI

    def ai(self, *ban, nghe=None, sai=()):
        """AI trả lời giả, mỗi lần gọi trả một bản. Trang được chọn là trang có câu trích."""
        con = list(ban)

        def goi(loi_dan, noi_dung, khuon):
            if nghe is not None:
                nghe.append(noi_dung)
            if loi_dan == viet.DOI_CHIEU:
                return {"ket_qua": [{"ma": x["ma"], "dung": not any(s in x["ban_viet"] for s in sai), "ly_do": "khác nguồn"} for x in json.loads(noi_dung)]}
            kq = json.loads(json.dumps(con.pop(0) if len(con) > 1 else con[0]))
            for c in kq["cau"]:
                for n in c["nguon"]:
                    n["trang_id"] = next((t["trang_id"] for t in json.loads(noi_dung)["trang"] if n["trich"] in t["noi_dung"]), "T1")
            return kq
        return goi

    def cau(self, chu, *trich, en="", zh=""):
        return {"tinh_trang": "tra_loi", "cau": [{"chu": chu, "chu_en": en, "chu_zh": zh, "nguon": [{"trich": t} for t in trich]}]}

    def trich(self, truong, i=0):
        d = lap_ban.lay(self.so, MA)
        return next(b for b in d["bc"][truong][i:] if b["trich"])["trich"]

    def test_ai_tra_loi_kem_trang_va_bao_cho_dang_lech(self):
        t = self.trich("pilot_weeks")
        so = re.search(r"\d+", t)[0]
        kq = self.hoi("Thử mấy tuần?", may=self.may_ai(self.ai(self.cau(f"Đội nêu đã thử {so} tuần.", t, en=f"The team says it tested for {so} weeks."))))
        self.assertEqual((kq["loai"], kq["loi"], kq["lech"]), ("ai", None, ["Số tuần thử nghiệm"]))
        self.assertEqual([len(m["y"]) for m in kq["khac"]], [2])               # AI chỉ nói một số, sổ vẫn đưa đủ hai số
        self.assertTrue(all(y["loi"] and y["nguon"] for y in kq["khac"][0]["y"]))
        c = kq["cau"][0]
        self.assertEqual((c["chu_en"], c["nguon"][0]["trich"]), (f"The team says it tested for {so} weeks.", t))
        self.assertTrue(c["nguon"][0]["trang"] and c["nguon"][0]["bam"])

    def test_cau_bia_nguon_bia_so_hay_khen_thi_bo_roi_tu_tim(self):
        t = self.trich("pilot_weeks")
        for ban, ly_do in ((self.cau("Đội đã thử nhiều tuần.", "câu này không có trong hồ sơ đâu nhé"), "không có trên trang"), (self.cau("Đội đã thử 99 tuần.", t), "99"),
                           (self.cau("Đội đã thử rất tốt, kết quả ấn tượng.", t), "nhận xét"), (self.cau("Đội đã thử.", ), "không nêu nguồn")):
            with self.subTest(ly_do):
                kq = self.hoi("Thử mấy tuần?", may=self.may_ai(self.ai(ban)))
                self.assertEqual(kq["loai"], "so")                            # không có câu nào của AI lọt ra
                self.assertIn(ly_do, kq["loi"])

    def test_cau_hong_duoc_viet_lai_mot_lan(self):
        t = self.trich("pilot_weeks")
        so, nghe = re.search(r"\d+", t)[0], []
        kq = self.hoi("Thử mấy tuần?", may=self.may_ai(self.ai(self.cau("Đội đã thử 99 tuần.", t), self.cau(f"Đội nêu đã thử {so} tuần.", t), nghe=nghe)))
        self.assertEqual((kq["loai"], len(kq["cau"]), len(kq["bo"])), ("ai", 1, 1))

    def test_ai_doi_chieu_khong_dong_y_thi_bo(self):
        t = self.trich("pilot_weeks")
        self.assertIn("đối chiếu", self.hoi("Thử mấy tuần?", may=self.may_ai(self.ai(self.cau("Đội nêu đã thử xong ở mọi nơi.", t), sai=("mọi nơi",))))["loi"])

    def test_ai_noi_khong_co_hoac_bi_hong_thi_may_tu_tim(self):
        rong = {"tinh_trang": "khong_co", "cau": []}
        self.assertEqual(self.hoi("Thử mấy tuần?", may=self.may_ai(lambda *_: rong))["loai"], "so")
        self.assertEqual(self.hoi("Thủ đô nước Pháp là gì?", may=self.may_ai(lambda *_: rong))["loai"], "khong_thay")
        self.assertEqual(self.hoi("Thủ đô nước Pháp là gì?", may=self.may_ai(lambda *_: {**rong, "tinh_trang": "xin_nhan_xet"}))["loai"], "tu_choi")

        def hong(*_):
            raise LoiAI("hết lượt gọi")
        kq = self.hoi("Thử mấy tuần?", may=self.may_ai(hong))
        self.assertEqual((kq["loai"], kq["loi"]), ("so", "hết lượt gọi"))
        self.assertIn("định dạng", self.hoi("Thử mấy tuần?", may=self.may_ai(lambda *_: ["x"]))["loi"])

    def test_khong_gui_ten_email_dien_thoai_cho_ai(self):
        nghe, t = [], self.trich("pilot_weeks")
        ten = [b["gia_tri"] for b in self.so.doc_bang_chung(MA, 1)[1] if b["truong"] == "danh_sach_thanh_vien"]
        self.hoi(f"{ten[0]} ở an.nguyen@example.com, 0912 345 678 làm gì?", may=self.may_ai(self.ai(self.cau("Đội nêu có thử nghiệm.", t), nghe=nghe)))
        gui = "\n".join(nghe)
        self.assertGreater(len(gui), 500)
        for x in (*ten, "an.nguyen@example.com", "0912 345 678"):
            self.assertNotIn(x, gui)
        self.assertIsNone(re.search(r"[\w.]+@[\w.]+\.\w+", gui))

    # --- Sổ câu hỏi

    def test_moi_nguoi_chi_thay_cau_minh_hoi(self):
        self.hoi("Giá bán là bao nhiêu?", nguoi="Bình")
        xem = lambda n: [x["cau_hoi"] for x in self.may.post("/api/phong/da-hoi", json={"ho_so": MA, "nguoi": n}).json()]  # noqa: E731
        self.assertEqual(xem("bình"), ["Giá bán là bao nhiêu?"])
        self.assertEqual(xem("Người chưa hỏi"), [])

    def test_so_chi_them_khong_sua_khong_xoa(self):
        self.hoi("Giá bán là bao nhiêu?", nguoi="Chi")
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        for lenh in ("UPDATE hoi_phong SET cau_hoi = 'x'", "DELETE FROM hoi_phong"):
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute(lenh)

    def test_thieu_ten_cau_dai_hay_ban_cu_thi_khong_ghi(self):
        self.hoi("Giá?", cho=409, nguoi=" ")
        self.hoi("a" * 501, cho=409)
        self.hoi("  ", cho=409)
        self.assertIn("phiên bản", self.hoi("Giá bao nhiêu?", cho=409, phien_ban=9)["detail"])

    def test_ban_loi_dan_co_dau_van(self):
        self.assertRegex(tra_loi.ban_loi_dan(), r"^[0-9a-f]{12}$")


if __name__ == "__main__":
    unittest.main()
