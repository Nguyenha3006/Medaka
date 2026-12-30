"""Chạy: python -m unittest test_ai. AI luôn là hàm giả, không gọi mạng."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

GOC = Path(__file__).parents[1]
sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import run_full_cycle as chay_tron  # noqa: E402
import ai_translations as dich_ai  # noqa: E402
import read_reports as doc_bao_cao  # noqa: E402
import careful_read as doc_chac  # noqa: E402
import recheck as hoi_lai  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import match_quotes as noi_trich  # noqa: E402
import letters as thu  # noqa: E402
import write_drafts as viet  # noqa: E402
from ai_doc import LOI_DAN, LoiAI, nap_truong  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from check_pack import kiem  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from app import dung_demo, tao_app  # noqa: E402
from so_cai import LoiSo  # noqa: E402
from progress import SoTheoDoi  # noqa: E402

KIEU = {t["ten"]: t["kieu"] for t in nap_truong()}


def m(truong, gia_tri, trich, trang="P1"):
    return {"truong": truong, "gia_tri": gia_tri, "trich_nguyen_van": trich, "trang_id": trang}


def tham_dinh(sai=()):
    """AI đối chiếu giả: đồng ý hết, trừ bản viết có chứa một chuỗi trong sai."""
    return lambda nd: {"ket_qua": [{"ma": x["ma"], "dung": not any(s in x["ban_viet"] for s in sai), "ly_do": "khác nguồn"} for x in json.loads(nd)]}


def ai_viet(*ban, sai=(), nghe=None):
    """AI viết giả, mỗi lần gọi trả một bản. nghe: danh sách ghi lại mọi thứ đã gửi đi."""
    con = list(ban)

    def goi(loi_dan, noi_dung, khuon):
        if nghe is not None:
            nghe.append(loi_dan + noi_dung)
        return tham_dinh(sai)(noi_dung) if loi_dan == viet.DOI_CHIEU else con.pop(0) if len(con) > 1 else con[0]
    return goi


class NoiTrich(unittest.TestCase):
    TRANG = json.dumps([{"trang_id": "P1", "noi_dung": "Kết quả\nĐến tháng 11/2026 có 690 người học hằng tuần\nGói gia đình 39.000 đồng/tháng"}])

    def noi(self, x):
        kq, _ = noi_trich.noi({"ket_qua": [x]}, self.TRANG, KIEU)
        return kq["ket_qua"][0]["gia_tri"], kq["ket_qua"][0]["trich_nguyen_van"]

    def test_noi_lai_chu_sai_dau(self):
        self.assertEqual(self.noi(m("active_users", "690", "Đến th  ng 11/2026 có 690 ngưồi học hằng tuần")), ("690", "Đến tháng 11/2026 có 690 người học hằng tuần"))

    def test_khac_con_so_thi_khong_noi(self):
        for cau in ("Đến tháng 11/2026 có 960 người học hằng tuần", "Một câu không hề có trong trang này 690"):
            self.assertEqual(self.noi(m("active_users", "690", cau))[1], cau)

    def test_hai_cho_giong_ngang_nhau_thi_khong_doan(self):
        self.assertIsNone(noi_trich.tim_cau("lớp Xa có 30 em", "lớp 0a có 30 em lớp La có 30 em rồi lớp Ma có 30 em"))

    def test_them_loai_tien_theo_cau(self):
        for gt in ("39000", "đồng 39000", "39.000 đồng"):
            self.assertEqual(self.noi(m("price_per_month", gt, "Gói gia đình 39.000 đồng/tháng"))[0], "VND 39000")
        self.assertEqual(noi_trich._them_tien("0,365 tỷ đồng", "Tổng kinh phí 0,365 tỷ đồng"), "VND 365000000")
        self.assertEqual(noi_trich._them_tien("500", "Giá 500 đồng hoặc 500 USD"), "500")


class DocHaiLuot(unittest.TestCase):
    ND = json.dumps([{"trang_id": "P1", "noi_dung": "Có 690 người học hằng tuần. Đối thủ có 3.000.000 người dùng."}])
    A, B = m("active_users", "690", "Có 690 người học hằng tuần"), m("active_users", "3000000", "Đối thủ có 3.000.000 người dùng")

    def gop(self, a, b, tra=()):
        goi = []

        def ai(_, nd, __):
            goi.append(json.loads(nd))
            return {"ket_qua": [{"ma": x["ma"], "dung": d, "ly_do": "của đối thủ"} for x, d in zip(goi[-1]["can_kiem"], tra)]}
        return (*doc_chac.gop({"ket_qua": a}, {"ket_qua": b}, self.ND, nap_truong(), ai), len(goi))

    def test_hai_luot_giong_nhau_thi_khong_goi_them(self):
        self.assertEqual(self.gop([self.A], [{**self.A, "gia_tri": "690 "}]), ([self.A], [], 0))

    def test_mot_luot_thay_thi_doc_lai(self):
        giu, bo, lan = self.gop([self.A, self.B], [self.A], [False])
        self.assertEqual((giu, [(x["gia_tri"], x["ly_do"]) for x in bo], lan), ([self.A], [("3000000", "của đối thủ")], 1))
        self.assertEqual(self.gop([self.A], [self.A, self.B], [True])[:2], ([self.A, self.B], []))

    def test_doc_lai_khong_tra_loi_thi_giu(self):
        self.assertEqual(self.gop([self.A, self.B], [self.A])[:2], ([self.A, self.B], []))

    def test_ai_ban_mot_lan_thi_khong_mat_ca_luot_doc(self):
        def ai(hong):
            dem = []

            def goi(loi_dan, nd, _):
                dem.append(1)
                if len(dem) in hong:
                    raise LoiAI("503")
                return {"ket_qua": [{"ma": "M0", "dung": True, "ly_do": ""}, {"ma": "M1", "dung": False, "ly_do": "x"}] if loi_dan == doc_chac.DOC_LAI else [self.A, self.B]}
            return goi
        for hong, giu, thieu in (((1,), [self.A], ["a.pdf"]), ((1, 3), [self.A, self.B], ["a.pdf"]), ((), [self.A, self.B], [])):
            mot_luot = []
            self.assertEqual(doc_chac.boc(ai(hong), [], ["a.pdf"], mot_luot)("đọc", self.ND, {})["ket_qua"], giu)
            self.assertEqual(mot_luot, thieu)
        with self.assertRaises(LoiAI):
            doc_chac.boc(ai((1, 2)))("đọc", self.ND, {})

    def test_dong_bo_vao_so_va_hien_cho_nguoi_xem(self):
        dem = []

        def ai(loi_dan, nd, _):
            if loi_dan == doc_chac.DOC_LAI:
                return {"ket_qua": [{"ma": x["ma"], "dung": False, "ly_do": "là mốc đo"} for x in json.loads(nd)["can_kiem"]]}
            dem.append(nd)
            trang = next((t for t in json.loads(nd) if "12 tuần" in t["noi_dung"]), None)
            return {"ket_qua": [m("pilot_weeks", "12", "Thử nghiệm 12 tuần tại hai huyện", trang["trang_id"])] if trang and dem.count(nd) == 1 else []}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoTheoDoi(Path(t) / "so")
            tep = [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / "B04").iterdir()) if p.suffix in chay_tron.api.DOC]
            so.nop("B04", chay_tron.api._tach(tep))
            doc_chac.chay_1(so, "B04", 1, goi=ai)
            h = so.ho_so("B04")
            self.assertEqual([(x["ten"], x["tep"], x["trang"], x["ly_do"]) for x in h["ai_bo"]], [("Số tuần thử nghiệm", "slide.pptx", 4, "là mốc đo")])
            self.assertIn(doc_chac.BAN, so.doc_bang_chung("B04", 1)[0]["mo_hinh"])
            with self.assertRaises(Exception), so._mo() as c:
                c.execute("DELETE FROM dong_bo")


class TomTat(unittest.TestCase):
    VAO = [{"id": "x1", "muc": "Vấn đề", "ke_hoach": False, "trich": "Cháu không còn trả lời ông bà bằng tiếng mẹ đẻ"},
           {"id": "x2", "muc": "Số người đang dùng", "ke_hoach": False, "trich": "690 người học hằng tuần (tháng 11/2026)"},
           {"id": "x3", "muc": "Doanh thu", "ke_hoach": True, "trich": "Doanh thu cả năm 2027 đạt 420 triệu đồng"}]
    TOT = {"chu": "Theo hồ sơ, cháu không còn trả lời ông bà bằng tiếng mẹ đẻ.", "nguon": ["E1"]}

    def test_ma_chan_cau_sai(self):
        for chu, nguon, cho in (("Đội có 960 người học hằng tuần.", ["E2"], "số 960 không có trong nguồn"), ("Đội có hai nhóm người học.", ["E2"], "“hai” không có trong nguồn"),
                                ("Đội có sản phẩm rất tốt.", ["E1"], "lời nhận xét"), ("Đội nêu một vấn đề.", [], "không nêu nguồn"), ("Đội đạt 420 triệu đồng năm 2027.", ["E3"], "đọc như việc đã xong"),
                                ("Bạn [tên] dạy tiếng.", ["E1"], "che tên"), ("Đội nêu ba ý.", ["E1", "E2", "E3"], "gộp quá nhiều ý"), ("Đội có 690 người học.", ["E2"], "số 690 đang ghi khác nhau")):
            with self.subTest(chu):
                kq = viet.tom_tat(self.VAO, ["690"], ai_viet({"cau": [self.TOT, {"chu": chu, "nguon": nguon}]}))
                self.assertEqual(kq["cau"], [{"chu": self.TOT["chu"], "nguon": ["x1"]}])
                self.assertIn(cho, kq["bo"][0]["ly_do"])

    def test_thang_ghi_bang_tieng_anh(self):
        goc = "1,240 pupils read with us every week (November 2026). It may grow."
        for cau, la in (("Có 1,240 học sinh vào tháng 11/2026", []), ("Số của tháng 11 năm 2026", []), ("Số của tháng 11", []), ("Số của tháng 10/2026", ["10/2026", "10"]),
                        ("Số của tháng 11/2027", ["11", "2027"]), ("Có 11 học sinh", ["11"]), ("Số của tháng 5", ["5"])):
            ra = viet.so_la(cau, goc)
            self.assertTrue(not ra if not la else ra and set(ra) <= set(la), (cau, ra))

    def test_sua_mot_lan_va_ai_doi_chieu(self):
        nghe = []
        kq = viet.tom_tat(self.VAO, [], ai_viet({"cau": [{"chu": "Đội có 960 người học.", "nguon": ["E2"]}]}, {"cau": [self.TOT, {"chu": "Cháu đã nói lại được tiếng mẹ đẻ.", "nguon": ["E1"]}]}, sai=["nói lại được"], nghe=nghe))
        self.assertEqual([c["nguon"] for c in kq["cau"]], [["x1"]])
        self.assertEqual([b["ly_do"][:12] for b in kq["bo"]], ["số 960 không", "AI đối chiếu"])
        self.assertIn("số 960 không có trong nguồn", nghe[1])
        self.assertFalse(any("x1" in x for x in nghe))

    def test_ban_dich_phai_dung_so_va_dung_tieng(self):
        goc = "Theo hồ sơ, 1.240 học sinh dùng vào tháng 11/2026."
        en, zh = "The application says 1,240 pupils used it in November 2026.", "申請書指 1,240 名學生於 2026 年 11 月使用。"
        self.assertEqual(dich_ai.loc(goc, {"chu_en": en, "chu_zh": zh}, "chu"), {"en": en, "zh": zh})
        for ban in ({"chu_en": en.replace("1,240", "1,204")}, {"chu_en": goc.replace("Theo", "theo")}, {"chu_en": zh}, {"chu_en": "The application says an impressive 1,240 pupils used it in November 2026."},
                    {"chu_zh": en}, {"chu_zh": zh.replace("申請書指", "申請書阅读指")}, {"chu_zh": zh.replace("11 月", "10 月")}, {"chu_en": ""}, {}):
            self.assertEqual(dich_ai.loc(goc, ban, "chu"), {}, ban)

    def test_ban_tieng_trung_ve_dung_kieu_hong_kong(self):
        self.assertEqual(dich_ai.loc("Đội dự kiến thu 420 triệu đồng.", {"chu_zh": "我们的專案預計收入4.2億越南盾。"}, "chu"), {"zh": "我們的項目預計收入 420 百萬越南盾。"})

    def test_ban_dich_hong_thi_van_giu_cau_tieng_viet(self):
        ban = {**self.TOT, "chu_en": "The application says grandchildren no longer answer in their mother tongue.", "chu_zh": "申請書指孫兒不再以母語回答祖父母。"}
        cau = lambda **k: viet.tom_tat(self.VAO, [], ai_viet({"cau": [ban]}, **k))["cau"][0]  # noqa: E731
        self.assertEqual((cau()["chu_en"], cau()["chu_zh"]), (ban["chu_en"], ban["chu_zh"]))
        self.assertEqual(cau(sai=["grandchildren"]), {"chu": ban["chu"], "chu_zh": ban["chu_zh"], "nguon": ["x1"]})

    def test_ai_doi_chieu_bo_qua_thi_khong_dung(self):
        with self.assertRaises(LoiAI):
            viet.tom_tat(self.VAO, [], lambda ld, nd, k: {"ket_qua": []} if ld == viet.DOI_CHIEU else {"cau": [self.TOT]})


class Thu(unittest.TestCase):
    def test_giu_dung_so_va_khong_lo_thong_tin(self):
        goc = ["Số tuần: 12 tuần ở slide.pptx trang 4 và 10 tuần ở thuyet-minh.pdf trang 7.", "Video demo: chưa thấy link."]
        ban = {"phan_hoi": "Phần cách làm của đội còn chung.", "lam_ro": [{"id": "L1", "chu": "Nhờ đội cho biết thử nghiệm 12 tuần."}, {"id": "L2", "chu": "Nhờ đội gửi link video demo."}]}
        kq = viet.thu("Cách làm viết chung chung.", goc, goi=ai_viet(ban))
        self.assertEqual((kq["phan_hoi"], kq["lam_ro"], kq["giu_goc"]), (ban["phan_hoi"], [goc[0], "Nhờ đội gửi link video demo."], ["L1"]))
        self.assertIn("số 10 khác bản gốc", kq["bo"][0]["ly_do"])
        self.assertEqual(kq["dich"], [])
        ban = {**ban, "phan_hoi_en": "The approach section is still general.", "phan_hoi_zh": "做法部分仍較籠統。", "lam_ro": [ban["lam_ro"][0], {**ban["lam_ro"][1], "chu_en": "Please send the demo video link of Team Khác."}]}
        kq = viet.thu("Cách làm viết chung chung.", goc, lambda chu: ["lộ đội khác"] if "Khác" in chu else [], ai_viet(ban))
        self.assertEqual(kq["dich"], [{"vi": ban["phan_hoi"], "en": ban["phan_hoi_en"], "zh": ban["phan_hoi_zh"]}])
        with self.assertRaises(LoiAI):
            viet.thu("Cách làm viết chung chung.", [], lambda chu: ["có tên giám khảo"], ai_viet(ban))
        with self.assertRaises(LoiAI):
            viet.thu(None, [], goi=ai_viet(ban))


class QuaSo(unittest.TestCase):
    """AI nháp đi qua sổ, màn hình và người duyệt."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td, self.nghe, self.hong = Path(t.name) / "so", [], False
        dung_demo(self.td)
        self.so, self.c = SoTheoDoi(self.td), TestClient(tao_app(self.td, self.ai))
        quyet_dat(self.so, "B04")

    def ai(self, loi_dan, nd, khuon):
        if self.hong:
            raise LoiAI("hết hạn mức")
        self.nghe.append(nd)
        if loi_dan == viet.DOI_CHIEU:
            return tham_dinh()(nd)
        vao = json.loads(nd)
        if isinstance(vao, list):
            return {"cau": [{"chu": "Theo hồ sơ, " + vao[0]["trich"][0].lower() + vao[0]["trich"][1:] + ".", "nguon": [vao[0]["id"]]}]}
        return {"phan_hoi": vao["phan_hoi"] and "Chúng tôi gửi đội góp ý: " + vao["phan_hoi"], "lam_ro": [{"id": x["id"], "chu": "Nhờ đội xem giúp. " + x["chu"]} for x in vao["lam_ro"]]}

    def goi(self, duong, cho=200, **k):
        r = self.c.post(duong, json={"ho_so": "B04", "nguoi": "An", **k})
        self.assertEqual(r.status_code, cho, r.text)
        return r.json()

    def toi_thu(self, ket_qua="khong_duoc_chon", phan_hoi="Bảng kinh phí cần ghi rõ. Liên hệ an@example.com."):
        self.so.duyet_bo("B04", 1, self.so.bo("B04")["bam"], "An")
        chay_tron.tao_giam_khao.giao_thu(self.so, "B04")
        self.so.nap_bang("x.xlsx", chay_tron.tao_diem_thu.tao({"B04": chay_tron.tao_diem_thu.DIEM["B04"]}), "Chi", True)
        self.so.ghi_hoi_dong("B04", 1, ket_qua, "Chủ tịch thử", "lý do nội bộ bí mật", "Dung", phan_hoi)

    def test_tom_tat_can_nguoi_duyet(self):
        truoc = self.so.bo("B04")
        b = self.goi("/api/ai/tom-tat")
        self.assertEqual((b["tom_tat"]["so_cau"], b["trang_thai"]), (1, "cho_duyet"))
        self.assertNotEqual(b["bam"], truoc["bam"])
        self.goi("/api/duyet-bo", 409, phien_ban=1, bam=truoc["bam"])
        html = self.so.bo("B04")["ban"]["ban_1_trang"]
        self.assertEqual(kiem(html, self.td / "so.db", "B04"), [])
        self.assertIn("AI viết nháp", html)
        self.goi("/api/duyet-bo", phien_ban=1, bam=b["bam"])
        self.assertIn("đã được duyệt", self.goi("/api/ai/tom-tat", 409)["detail"])

    def test_kiem_ban_bat_cau_bi_sua(self):
        self.goi("/api/ai/tom-tat")
        html = self.so.bo("B04")["ban"]["ban_1_trang"]
        cau, ma = re.search(r'<span class="viet">(.*?)</span>', html)[1], re.search(r'data-cau="(.*?)"', html)[1]
        for cu, moi, cho in ((cau, cau + " Có 960 em.", "số 960"), (f'data-cau="{ma}"', 'data-cau="khong-co"', "không có nguồn"), (f'data-cau="{ma}"', 'data-cau=""', "không có nguồn")):
            loi = kiem(html.replace(cu, moi, 1), self.td / "so.db", "B04")
            self.assertTrue(any(cho in x for x in loi), loi)

    def test_ban_dich_nam_trong_ban_mot_trang(self):
        with self.so._mo():
            du = lap_ban.lay(self.so, "B04")
        nguon = lap_ban.cho_ai(du)["trich"][0]
        cau = {"chu": "Theo hồ sơ, đây là vấn đề đội nêu.", "chu_en": "The application says this is the problem.", "chu_zh": "申請書指這是隊伍提出的問題。", "nguon": [nguon["id"]]}
        html = lap_ban.ban_1_trang({**du, "tom_tat": {"ket_qua": {"cau": [cau]}}})
        self.assertIn('data-en="The application says this is the problem." data-zh="申請書指這是隊伍提出的問題。"', html)
        self.assertEqual(kiem(html, self.td / "so.db", "B04"), [])
        self.assertTrue(any("bản dịch lệch số" in x for x in kiem(html.replace("this is the problem", "this is problem 7"), self.td / "so.db", "B04")))
        self.assertNotIn("data-en", self.so.bo("B04")["ban"]["ban_1_trang"])

    def test_khong_dua_so_dang_lech_va_ten_cho_ai(self):
        self.goi("/api/ai/tom-tat")
        gui = self.nghe[0]
        for x in ("12 tuần", "10 tuần", "81 triệu", "@"):
            self.assertNotIn(x, gui)

    def test_ai_hong_thi_ban_mau_van_dung(self):
        truoc, self.hong = self.so.bo("B04")["bam"], True
        self.assertIn("hết hạn mức", self.goi("/api/ai/tom-tat", 409)["detail"])
        self.assertEqual(self.so.bo("B04")["bam"], truoc)
        with self.so._mo() as c:
            self.assertEqual([r["loi"] for r in self.so._chay(c, "SELECT loi FROM nhap_ai")], ["hết hạn mức"])

    def test_dang_viet_ma_nguoi_da_duyet_thi_khong_ghi_de(self):
        that = self.ai

        def cham(*a):
            self.so.duyet_bo("B04", 1, self.so.bo("B04")["bam"], "Bình")
            return that(*a)
        with self.assertRaisesRegex(LoiSo, "đã được duyệt"):
            self.so.viet_tom_tat("B04", "An", cham)
        self.assertEqual(self.so.bo("B04")["trang_thai"], "da_duyet")

    def test_thu_ai_chi_viet_phan_giua(self):
        self.toi_thu()
        t = self.goi("/api/ai/thu")["thu"]
        self.assertIn("Chúng tôi gửi đội góp ý: Bảng kinh phí cần ghi rõ.", t["may"])
        self.assertEqual([x for x in t["mau"].splitlines() if "góp ý" not in x and "kinh phí" not in x], [x for x in t["may"].splitlines() if "góp ý" not in x and "kinh phí" not in x])
        self.assertIn("Liên hệ an@example.com.", t["may"])
        for x in ("bí mật", "Chủ tịch", "an@example.com"):
            self.assertFalse(any(x in g for g in self.nghe), x)
        self.assertEqual(t["loi"], [])
        self.so.duyet_thu("B04", self.so.thong_bao("B04")["hoi_dong"]["id"], t["may"], t["may"], "An", da_doc=thu.cac_cau(t["may"]))
        self.assertIn("đã được duyệt", self.goi("/api/ai/thu", 409)["detail"])

    def test_thu_duoc_chon_giu_du_diem_can_lam_ro(self):
        self.toi_thu("duoc_chon", "")
        t = self.goi("/api/ai/thu")["thu"]
        so = lambda s: sorted(re.findall(r"\d+", s))  # noqa: E731
        self.assertEqual((so(t["may"]), t["may"].count("Nhờ đội xem giúp.")), (so(t["mau"]), t["mau"].count("\n- ")))

    def test_ca_bay_nhanh_voi_ai_gia(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            rong = {LOI_DAN[:40]: {"ket_qua": []}, hoi_lai.LOI_DAN[:40]: {"tra_loi": []}, doc_bao_cao.LOI_DAN[:40]: {"cot_moc": [], "kho_khan": []}}
            ai = lambda ld, nd, k: rong[ld[:40]] if ld[:40] in rong else self.ai(ld, nd, k)  # noqa: E731
            buoc, so = chay_tron.chay("B04", Path(t) / "so", ai)
            chu = {b[0]: b[2] for b in buoc}
            self.assertTrue(so.thong_bao("B04")["thu"]["ai"])
            self.assertIn("AI viết nháp", chu["6 Thông báo"])


if __name__ == "__main__":
    unittest.main()
