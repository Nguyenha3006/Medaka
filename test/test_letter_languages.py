"""Chạy: python -m unittest test_letter_languages. Lá thư người duyệt ký tên phải đúng là thứ tiếng đội đọc, và bị soát lộ thông tin như thư tiếng Việt."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import translate_text as dich
import payment_schedule as lich
import wording as loi_van
import letters as thu
from build_sample_pack import quyet_dat
from test_notices import Nen

HAN = date(2027, 1, 7)
SACH = {   # câu bình thường của hội đồng, không được chặn nhầm
    "en": ["Please explain how the pilot was run.", "The slides and the report give different numbers of classes, so please send one figure.", "Your budget table adds up to a different total.",
           "Please add the consent form for students under 18.", "We found 3 points to clarify in the technical section.", "Please reply within 7 days."],
    "zh": ["請說明試驗是如何進行的。", "簡報和報告的班級數目不同，請提供一個準確數字。", "預算表的總額加起來不一致。", "請補充 18 歲以下學生的同意書。", "請在 10 分鐘的影片中展示核心功能。", "請於 7 日內回覆。"]}
LO = {     # câu lộ điểm, thứ hạng, giám khảo, đội khác hoặc hứa kết quả
    "en": ["Your team scored 71.3 in this round.", "You received 71 points.", "Your application ranked 4th overall.", "You were in the top 10.", "Two of the judges disagreed with your plan.", "One judge found the pilot weak.",
           "Judge B asked for more evidence.", "Your score was higher than most other teams.", "Your application was weaker than the other applications.", "You will be selected next year.", "We guarantee a place in the next round.",
           "The average score was 68.", "You will receive the funding in March."],
    "zh": ["貴隊得分為 71 分。", "你們的總分是 71.3。", "你們排名第四。", "你們進入前十名。", "兩位評審不同意你們的計劃。", "有評判認為試驗不足。", "你們的申請比其他團隊弱。", "我們保證你們下一輪獲選。", "你們將獲得撥款。", "你們是第 3 名。"]}


def xet(chu):
    return thu.xet(chu, ["Tran Minh"], ["Nhịp Khỏe"], [71.33], [23.0], ["lý do nội bộ rất dài của hội đồng"], ["B04", "Tiếng Quê"])


class MauThu(unittest.TestCase):
    def test_du_cau_o_ca_ba_tieng(self):
        for bo in (thu.LOI_THU, loi_van.THU, lich.NHAC, thu.MO):
            self.assertEqual({t: sorted(bo[t]) for t in dich.TIENG}, {t: sorted(bo["vi"]) for t in dich.TIENG})
        for t in ("en", "zh"):
            for k in thu.KET_QUA:
                self.assertFalse(dich.con_viet(thu.soan(k, "B04", "Reading Buddy", "Hong Kong AI Agents Challenge", "", [], HAN, t)), (t, k))

    def test_thu_theo_mau_khong_tu_chan_minh(self):
        for t in dich.TIENG:
            for k in thu.KET_QUA:
                self.assertEqual(xet(thu.soan(k, "B04", "Tiếng Quê", "Hong Kong AI Agents Challenge", "", [], HAN, t))[0], [], (t, k))

    def test_nhan_ra_thu_tieng_cua_thu_may(self):
        for t in dich.TIENG:
            ky = {"ten": "Báo cáo giữa kỳ", "han": "2027-04-01", "trang_thai": "tre", "can_nop": "Báo cáo tiến độ; chứng từ chi"}
            for x in (thu.soan("duoc_chon", "B04", "Tiếng Quê", "X", "", [], HAN, t), loi_van.thu("Tiếng Quê", ["a"], [], HAN, tieng=t), lich.thu_nhac("Tiếng Quê", ky, "Đợt 2", t)):
                self.assertEqual(loi_van.tieng_thu(x), t)
        self.assertIsNone(loi_van.tieng_thu("Xin chào"))

    def test_ngay_thang(self):
        self.assertEqual([dich.ngay(HAN, t) for t in dich.TIENG], ["7/1/2027", "7 January 2027", "2027 年 1 月 7 日"])

    def test_loi_trich_va_chu_nguoi_viet_giu_nguyen(self):
        x = {"tep": "slide.pptx", "trang": 3, "vi_tri": None, "noi_dung": "Học phí ghi 1.860 đồng", "xu_ly": "hoi_doi"}
        self.assertEqual(loi_van.loi_them(x, "en"), "slide.pptx page 3: Học phí ghi 1.860 đồng. Please clarify this.")
        self.assertEqual(dich.dich("Số thành viên: slide.pptx trang 2 viết “đội có 1.860 người”. Nhờ đội làm rõ giúp.", "en").count("“đội có 1.860 người”"), 1)

    def test_ten_tep_co_dau_cach(self):
        """Tên tệp do đội đặt, có dấu cách hay chữ Việt, vẫn được dịch cả câu quanh nó và giữ nguyên tên."""
        dich.nho_tep(["Pitch deck.pptx", "Hồ sơ dự thi.pdf"])
        for cau, en, zh in (("Pitch deck.pptx trang 5 ghi 1.860 người", "Pitch deck.pptx page 5 says 1,860 people", None), ("Hồ sơ dự thi.pdf trang 2", "Hồ sơ dự thi.pdf page 2", None)):
            ra = dich.dich(cau, "en")
            self.assertEqual(ra, en)
            self.assertFalse(dich.con_viet(ra), ra)
            self.assertIn(cau.split(" trang")[0], dich.dich(cau, "zh"))
        self.assertTrue(dich.con_viet("Pitch deck.pptx trang 5 ghi 120.000"))   # câu không dấu nhưng vẫn là tiếng Việt

    def test_ten_trang_tinh_bat_ky(self):
        """Trang tính trong Excel do đội đặt tên. Tên giữ nguyên, phần "hàng 2 ghi 1.080 người" phải được dịch."""
        dich.nho_tep(["Kinh phí đợt 1.xlsx"])
        for tep in ("kinh-phi.xlsx", "Kinh phí đợt 1.xlsx"):
            for o in ("Budget", "Chi phi", "Chi phí", "Dự toán, đợt 1", "1. Dự toán", "Kinh phí (HKD)", "預算", "trang 1", "A; B", "Đội & bạn", "Dữ liệu!", "Danh sách và kinh phí", "Q1, hàng 3", "Tháng 11!B2"):
                for cho, en, zh in ((f"{o}, hàng 2", f"{o}, row 2", f"{o} 第 2 行"), (f"{o}!B12", f"{o}!B12", f"{o}!B12")):
                    if "!!" in cho:
                        continue
                    d = loi_van.dien_ta({"loai": "mau_thuan", "chi_tieu": "active_users", "noi_dung": "", "quy_tac": None, "nguon": [
                        {"tep": "slide.pptx", "vi_tri": None, "trang": 5, "truong": "active_users", "gia_tri": "1860", "thoi_diem": "2026-11", "trich": "x"}, {"tep": tep, "vi_tri": cho, "trang": None, "truong": "active_users", "gia_tri": "1080", "thoi_diem": None, "trich": "x"}]})
                    for cau in (d["sua"], d["hoi"]):
                        for tieng, dung, so in (("en", en, "1,080 people"), ("zh", zh, "1,080 人")):
                            ra = dich.dich(cau, tieng)
                            self.assertIn(f"{tep} {dung}", ra)
                            self.assertIn(so, ra)
                            self.assertNotRegex(ra.replace(f"{tep} {dung}", ""), r"\b(?:hàng|ghi|người|trang)\b")
                            self.assertFalse([c for c in thu.cac_cau("1. " + ra) if dich.con_viet(c)], ra)
        for cau in ("kinh-phi.xlsx Budget, row 2 ghi 1.080 người", "kinh-phi.xlsx Chi phí, row 2 says 5. Đội cần sửa.", "slide.pptx page 5, Đội cần nói rõ, row 2 nhé"):
            self.assertTrue(dich.con_viet(cau), cau)   # che tên trang tính mà không che luôn câu tiếng Việt

    def test_moi_cau_hoi_may_soan_deu_co_ban_dich(self):
        """Mọi loại cảnh báo máy có thể đưa vào thư. Thiếu một câu là đội Hong Kong nhận thư lẫn tiếng Việt."""
        n = lambda tep, trang, ct, gt, luc=None: {"tep": tep, "trang": trang, "vi_tri": None, "truong": ct, "gia_tri": gt, "thoi_diem": luc, "trich": ""}  # noqa: E731
        p = lambda loai, ct, nd, *ng: {"loai": loai, "chi_tieu": ct, "noi_dung": nd, "quy_tac": None, "nguon": list(ng)}  # noqa: E731
        hai = {"active_users": ("690", "1860"), "accuracy": ("88.5", "91"), "annual_revenue": ("VND 420000000", "VND 1500000000"), "total_budget": ("HKD 300000", "HKD 250000"), "launch_date": ("2027-06", "2027-09"),
               "partner_schools": ("12", "9"), "classrooms": ("20", "25"), "pilot_weeks": ("12", "10"), "registered_users": ("2750", "3000"), "monthly_revenue": ("VND 81000000", "VND 8100000"), "price_per_month": ("HKD 39", "HKD 49"), "so_thanh_vien": ("4", "5")}
        ds = [p(loai, ct, "", n("slide.pptx", 4, ct, a, "2026-11"), n("report.pdf", 8, ct, b)) for ct, (a, b) in hai.items() for loai in ("mau_thuan", "can_hoi")]
        ds += [p("can_nguoi_xem", ct, "", n("slide.pptx", 4, ct, a)) for ct, (a, _) in hai.items()]
        ds += [p("dieu_kien", "video", ""), p("dieu_kien", "de_an_ppt", ""), p("thieu", "", "[hỏi lại] chưa thấy phần 'Technical solution', 'Expected outcomes and value' trong đề án"), p("chu_an", "", "", n("report.pdf", 3, "", "")),
               p("dieu_kien", "so_thanh_vien", "Đội không quá 5 người, không tính người hướng dẫn", n("slide.pptx", 2, "so_thanh_vien", "6")), p("khong_doc_duoc", "", "", n("report.pdf", 3, "", "")),
               p("tong_sai", "", "cộng các mục được 81000000, bảng ghi 90000000", n("budget.xlsx", 1, "", "")), p("trung_dong", "", "'Server' 12000 xuất hiện hai lần", n("budget.xlsx", 1, "", ""))]
        for x in ds:
            d = loi_van.dien_ta(x)
            for t in ("en", "zh"):
                for k in ("sua", "hoi"):
                    self.assertFalse(dich.con_viet(dich.dich(d[k], t)), (t, d[k], dich.dich(d[k], t)))


class ChanLo(unittest.TestCase):
    def test_chan_diem_hang_giam_khao_va_loi_hua(self):
        for t, ds in LO.items():
            for c in ds:
                self.assertTrue(xet(c)[0], (t, c))

    def test_cau_thuong_thi_cho_qua(self):
        for t, ds in SACH.items():
            for c in ds:
                self.assertEqual(xet(c)[0], [], (t, c))

    def test_ten_giam_khao_va_doi_khac_trong_thu_tieng_khac(self):
        self.assertTrue(xet("Tran Minh asked about your pilot.")[0])
        self.assertTrue(any(xet("Nhip Khoe had a clearer plan.")))
        self.assertTrue(xet("Tran Minh 認為試驗不足。")[0])

    def test_noi_ve_hoc_sinh_thi_hoi_chu_khong_chan(self):
        chac, nghi = xet("Students scored 71 on the reading test.")
        self.assertTrue(nghi or chac)
        self.assertEqual(xet("The students used it for 12 weeks.")[0], [])


class DuyetThu(Nen):
    def test_ho_so_tieng_viet_thi_thu_mac_dinh_tieng_viet(self):
        self.toi_diem()
        t = self.quyet()
        self.assertEqual((t["thu"]["tieng"], sorted(t["thu"]["cac"])), ("vi", ["en", "vi", "zh"]))
        self.assertEqual(t["thu"]["cac"]["vi"]["may"], t["thu"]["may"])

    def test_duyet_dung_ban_tieng_anh(self):
        self.toi_diem()
        t = self.quyet()
        en = t["thu"]["cac"]["en"]["may"]
        self.assertTrue(en.startswith("Dear Tiếng Quê team,"))
        self.assertIn("has been selected in Hong Kong AI Agents Challenge", en)
        self.assertEqual(t["thu"]["cac"]["en"]["chua_dich"], [])
        t = self.duyet(t, thu_may=en, noi_dung=en)
        self.assertEqual((t["thu"]["duyet"]["thu"], t["thu"]["tieng"]), (en, "en"))
        self.assertEqual(self.c.get("/api/thong-bao/B04").json()["thu"]["tieng"], "en")   # mở lại vẫn đúng tiếng đã duyệt

    def test_thu_tieng_anh_lo_diem_thi_khong_duyet_duoc(self):
        self.toi_diem()
        t = self.quyet()
        en = t["thu"]["cac"]["en"]["may"]
        self.assertIn("Chưa duyệt được", self.duyet(t, 409, thu_may=en, noi_dung=en + "\nYour application ranked 2nd overall."))
        zh = t["thu"]["cac"]["zh"]["may"]
        self.assertIn("Chưa duyệt được", self.duyet(t, 409, thu_may=zh, noi_dung=zh + "\n你們排名第二。"))

    def test_loi_hoi_dong_con_tieng_viet_thi_nhac(self):
        self.toi_diem()
        t = self.quyet(ket_qua="khong_duoc_chon")
        self.assertEqual(t["thu"]["cac"]["en"]["chua_dich"], ["Đội cần nói rõ cách thử nghiệm."])
        en = t["thu"]["cac"]["en"]["may"]
        r = self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": en, "noi_dung": en, "nguoi": "Dung"})
        self.assertEqual(r.status_code, 409)
        self.assertIn("tiếng Việt", r.json()["vi_sao"]["Đội cần nói rõ cách thử nghiệm."])
        moi = en.replace("Đội cần nói rõ cách thử nghiệm.", "Please explain how the pilot was run.")
        self.assertEqual(self.duyet(t, thu_may=en, noi_dung=moi, da_doc=["Please explain how the pilot was run."])["thu"]["duyet"]["thu"], moi)

    def test_dich_loi_hoi_dong_khong_phai_la_xoa(self):
        self.toi_diem()
        t = self.quyet(ket_qua="khong_duoc_chon")
        may = t["thu"]["cac"]["zh"]["may"]
        moi = may.replace("Đội cần nói rõ cách thử nghiệm.", "請說明試驗是如何進行的。")
        gui = lambda chu: self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": may, "noi_dung": chu, "nguoi": "Dung"})  # noqa: E731
        self.assertEqual(gui(moi).json()["can_doc"], ["請說明試驗是如何進行的。"])
        self.assertIn("Đội cần nói rõ cách thử nghiệm.", gui(may.replace("Đội cần nói rõ cách thử nghiệm.", "")).json()["can_doc"])

    def test_thu_xin_bo_sung_duyet_bang_tieng_trung(self):
        ma = next(m for m in ("B05", "B01", "B02", "B03") if any(x["vao_thu"] for x in self.so.ho_so(m)["canh_bao"]))
        h = self.c.get(f"/api/ho-so/{ma}").json()
        for x in h["canh_bao"]:
            r = self.c.post("/api/danh-gia", json={"ho_so": ma, "phien_ban": h["phien_ban"], "canh_bao": x["id"], "ket_qua": "hoi_doi" if x["vao_thu"] else "bao_nham", "nguoi": "An"})
            self.assertEqual(r.status_code, 200, r.text)
        h = self.c.get(f"/api/ho-so/{ma}").json()
        zh = h["thu_cac"]["zh"]
        self.assertTrue(zh.startswith("致 "))
        self.assertFalse(dich.con_viet(zh.replace(h["ten"], "")), zh)
        r = self.c.post("/api/quyet-dinh", json={"ho_so": ma, "phien_ban": h["phien_ban"], "dau": h["dau"], "nguoi": "An", "huong": "yeu_cau_bo_sung", "ly_do": "cần làm rõ", "thu_may": zh, "thu_duyet": zh})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["quyet_dinh"][-1]["thu_duyet"], zh)


if __name__ == "__main__":
    unittest.main()
