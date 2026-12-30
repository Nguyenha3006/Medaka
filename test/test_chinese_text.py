"""Hồ sơ tiếng Trung và tiêu đề dính vào câu. Hai tệp PDF giả lập ở test/chinese/, in từ Edge nên có cả mã bộ thủ và câu xuống dòng giữa chừng."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402, F401
import split_lines as chia_dong
import intake as nhan
import chinese_text as tt
import source_pages as trang_goc
import app as may_chu
from ai_doc import LOI_DAN, LoiAI
from kiem import _bang_ngan_sach, khuon, _goi_la, nhanh_3
from so import KE_HOACH, ngay

MAU = Path(__file__).parent / "chinese"
# Câu trả lời giả như AI hay viết: cắt giữa câu, thêm hoặc bớt khoảng trắng, đổi dấu câu.
AI = {
    "traditional.pdf": [("accuracy", "88", "語音辨識的準確率為百分之八十八", 1), ("partner_schools", "3", "目前已有三所合作學校", 1), ("price_per_month", "HKD 38", "每月收費為每名學生 38 港元", 1),
                     ("active_users", "1260", "2026年10月共有一千二百六十名學生每星期使用本系統,當中超過一半來自小學高年級", 1), ("active_users", "8000", "目標是在 2027 年 12 月達到 8,000 名學生。", 1),
                     ("so_thanh_vien", "5", "團隊共有五名成員", 2), ("launch_date", "2027-06", "產品將於2027年6月正式推出。", 2), ("total_budget", "HKD 385000", "合計 | 38.5", 2),
                     *(("danh_sach_thanh_vien", t, f"{t} | {v}", 2) for t, v in (("方海晴", "負責人"), ("馬立言", "工程師"), ("龍青", "設計師"), ("黃角", "老師")))],
    "simplified.pdf": [("partner_schools", "2", "现有2所合作学校", 1), ("active_users", "1500", "2026年10月有1500名学生每星期使用。", 1), ("launch_date", "2027-09", "产品将于2027年9月上线", 1),
                     ("partner_schools", "20", "我们计划在2028年与20所学校合作。", 1)],
}


class HoSoTiengTrung(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.tam.cleanup)
        cls.so, cls.gui = may_chu.SoTheoDoi(Path(cls.tam.name)), []
        cls.so.duyet_luat(cls.so.luat()["bam"], "Người thử")

        def goi(loi_dan, noi_dung, khuon_, *_):
            if not loi_dan.startswith(LOI_DAN[:60]):
                raise LoiAI("AI giả không làm việc này")
            cls.gui.append(noi_dung)
            ten = "traditional.pdf" if "潮語拾光" in noi_dung else "simplified.pdf"
            return {"ket_qua": [{"truong": t, "gia_tri": g, "trich_nguyen_van": c, "trang_id": f"P{n}"} for t, g, c, n in AI[ten]]}
        r = nhan.ho_so(cls.so, "H1", [(p.name, p.read_bytes()) for p in sorted(MAU.glob("*.pdf"))])
        nhan.ca_ba(cls.so, "H1", r["phien_ban"], goi=goi)
        cls.dong = cls.so.dong("H1", 1)
        cls.ph = cls.so.phieu("H1")["phat_hien"]
        cls.bc = cls.so.doc_bang_chung("H1", 1)[1]

    def test_tach_cau(self):
        chu = [d["chu"] for d in self.dong]
        self.assertIn("學校沒有潮州話課堂，家長想教也找不到合適的教材，日子一長，很多家庭的故事便失傳了。", chu)   # câu dài xuống dòng giữa chừng
        self.assertIn("一、行業痛點", chu)
        self.assertFalse([c for c in chu if tt._LA.search(c)])

    def test_moi_cau_trich_deu_khop(self):
        """Câu AI chép lệch khoảng trắng, số viết bằng chữ: vẫn tìm về đúng chữ gốc, không bắt người xem lại."""
        self.assertEqual([(m["chi_tieu"], m["gia_tri"], m["trich"]) for m in self.bc if m["cach_doc"] == "AI" and m["trang_thai"] == "can_nguoi_xem"], [])
        self.assertEqual(len([m for m in self.bc if m["cach_doc"] == "AI" and m["trang_thai"] == "khop"]), sum(map(len, AI.values())))

    def test_bao_du_loi(self):
        loi = {(p["loai"], p["chi_tieu"]): p["noi_dung"] for p in self.ph}
        self.assertEqual(loi["tong_sai", "budget"], "cộng các mục được 36.5, bảng ghi 38.5")
        self.assertEqual(set(loi["mau_thuan", "active_users"].split(" và ")), {"1260", "1500"})
        self.assertEqual(set(loi["mau_thuan", "partner_schools"].split(" và ")), {"2", "3"})
        self.assertIn(("mau_thuan", "launch_date"), loi)
        self.assertEqual(loi["mau_thuan", "so_thanh_vien"], "ghi 5 người, danh sách có 4 tên")

    def test_khong_bao_nham(self):
        """Mục tiêu 8.000 học sinh và kế hoạch 20 trường không được đem so với số đang có."""
        self.assertFalse([p for p in self.ph if "8000" in p["noi_dung"] or "20 " in p["noi_dung"] + " " and p["chi_tieu"] == "partner_schools"])
        self.assertFalse([p for p in self.ph if p["loai"] in ("can_hoi", "doc_lech")])

    def test_che_lien_lac(self):
        gui = "".join(self.gui)
        self.assertNotIn("91234567", gui)
        self.assertNotIn("chaoyu", gui)
        self.assertEqual([m["gia_tri"] for m in self.bc if m["chi_tieu"] == "contact_email"], ["chaoyu@example.com"])

    def test_to_sang_dung_cho(self):
        p = str(MAU / "traditional.pdf")
        self.assertEqual(len(trang_goc.to_sang(p, 1, "學校沒有潮州話課堂，家長想教也找不到合適的教材，日子一長，很多家庭的故事便失傳了。")), 2)   # hai dòng in
        self.assertTrue(trang_goc.to_sang(p, 2, "龍青 | 設計師"))


class TuNgu(unittest.TestCase):
    def test_so(self):
        for s, n in (("三十二", 32), ("十", 10), ("一百零五", 105), ("一萬二千", 12000), ("兩千", 2000), ("三十五萬", 350000), ("二零二六", 2026), ("一億", 10**8)):
            self.assertEqual(tt.so_han(s), n, s)
        for s, co in (("現有1.2萬名學生", "12000"), ("九成半學生", "95 %"), ("百分之八十八", "88 %"), ("共有４人", "4"), ("撥款35 萬港元", "350000")):
            self.assertIn(co, tt.doi_so(s), s)
        self.assertNotIn("%", tt.doi_so("三成果"))

    def test_ngay(self):
        for s, n in (("2026年11月", ["2026-11"]), ("二零二六年十一月起", ["2026-11"]), ("於2027 年 5 月推出", ["2027-05"]), ("截至2026/11/30的數字", ["2026-11"]), ("2026年13月", []), ("2026年", [])):
            self.assertEqual(ngay(s), n, s)
        self.assertEqual(ngay("IP 2026.11 in English"), [])

    def test_ke_hoach(self):
        for s in ("預計有500名學生", "计划在2028年推出", "目標是8,000名學生", "产品将于2027年9月上线", "預計用戶達5000"):
            self.assertTrue(KE_HOACH.search(s), s)
        for s in ("本計劃現有500名學生", "目標用戶是小四學生", "辦公室在將軍澳", "目标用户共300人"):
            self.assertFalse(KE_HOACH.search(s), s)

    def test_tieu_de(self):
        phan = {ma: p["cach_goi"] for ma, p in khuon.nap("hk-agents")["phan_bat_buoc"].items()}
        for tua, ma in (("基本資料", "basic_information"), ("五、團隊", "basic_information"), ("行業痛點", "pain_points"), ("（二）行业痛点", "pain_points"), ("技術方案：系統架構", "technical_solution"),
                        ("第三部分 解決方案", "technical_solution"), ("預期成果及價值", "expected_outcomes"), ("4. 预期效益", "expected_outcomes"), ("痛點 Pain points", "pain_points")):
            self.assertEqual([m for m, c in phan.items() if _goi_la(tua, c)], [ma], tua)
        for tua in ("市場情況", "財務預算", "競爭對手", "團隊合作學習的好處", "問題解答", "潮語拾光"):
            self.assertEqual([m for m, c in phan.items() if _goi_la(tua, c)], [], tua)
        self.assertTrue(_goi_la("示範影片", khuon.nap("hk-agents")["slide_khac"]))
        self.assertTrue(_goi_la("團隊介紹", khuon.nap("sample-fund")["slide_khac"]))

    def test_bang_tien(self):
        def bang(*hang):
            return _bang_ngan_sach([{"tep": "a.pdf", "vi_tri": "trang 1", "chu": h, "co": None, "bang": 1} for h in hang])
        tong = lambda bc: [p["noi_dung"] for p in nhanh_3(bc, {}) if p["loai"] == "tong_sai"]  # noqa: E731
        self.assertEqual(tong(bang("项目 | 费用", "语音 | 12万", "开发 | 8万", "合计 | 25万元")), ["cộng các mục được 200000, bảng ghi 250000"])
        self.assertEqual(tong(bang("項目 | 預算（港元）", "語音 | 120,000港元", "開發 | 80,000港元", "總計 | 200,000港元")), [])
        self.assertEqual(bang("項目 | 預算", "語音 | 120,000", "小計 | 120,000", "開發 | 80,000", "總計 | 200,000"), [])   # có tổng phụ thì không cộng kiểm

    def test_cau_khong_co_chu_trung_giu_nguyen(self):
        for s in ("Dự án có 9 trường, tháng 11/2026.", "1,180 active users in November 2026"):
            self.assertEqual((tt.chuan(s), tt.ngay(s)), (s, []))


class TieuDeDinhVaoCau(unittest.TestCase):
    @staticmethod
    def trang(*dong):
        """Trang giả: [(chữ, cỡ chữ, đậm)]."""
        ds = [{"text": c, "x1": 400, "chars": [{"text": x, "size": co, "fontname": "Arial-Bold" if dam else "Arial"} for x in c]} for c, co, dam in dong]
        return SimpleNamespace(width=600, extract_text_lines=lambda **k: ds)

    def xet(self, tua, cau, chi_tieu, **k):
        trang = self.trang((tua, k.get("co", 14), k.get("dam", True)), (cau, 11, False))
        d = [{"tep": "a.pdf", "vi_tri": v, "chu": c, "co": co, "dau_muc": m} for v, c, co, _, m in chia_dong.xep(trang, [("trang 1", f"{tua} {cau}", None, None)])]
        self.assertEqual(d[0]["chu"], f"{tua} {cau}")   # chữ gửi AI không đổi, nên câu trả lời đã lưu vẫn dùng được
        return chia_dong.xet_lai([{"chi_tieu": chi_tieu, "loai": "kế hoạch", "tep": "a.pdf", "vi_tri": "trang 1", "trich": cau}], d)[0]["loai"]

    def test_gia_va_so_nguoi_la_so_that(self):
        self.assertEqual(self.xet("Expected outcomes", "Schools pay HK$49 per month.", "price_per_month"), "thực tế")
        self.assertEqual(self.xet("Kế hoạch và nhân sự", "Nhóm có 5 thành viên.", "so_thanh_vien", co=11), "thực tế")

    def test_so_khac_can_cau_noi_la_da_co(self):
        self.assertEqual(self.xet("Kế hoạch triển khai", "Hiện có 9 trường tham gia.", "partner_schools"), "thực tế")
        self.assertEqual(self.xet("Kết quả dự kiến", "Có 40 trường tham gia.", "partner_schools"), "kế hoạch")

    def test_cau_tu_noi_la_ke_hoach(self):
        self.assertEqual(self.xet("Expected outcomes", "We will charge HK$49 per month.", "price_per_month"), "kế hoạch")
        self.assertEqual(self.xet("Mục tiêu 5.000 học sinh", "Nhóm có 5 thành viên.", "so_thanh_vien"), "kế hoạch")   # tiêu đề có số thì không đoán

    def test_khong_phai_tieu_de(self):
        self.assertEqual(self.xet("We plan to work with", "schools at HK$49 per month.", "price_per_month"), "kế hoạch")   # câu in đậm xuống dòng
        self.assertEqual(self.xet("Expected outcomes", "Schools pay HK$49 per month.", "price_per_month", co=11, dam=False), "kế hoạch")
        self.assertEqual(json.dumps(chia_dong.xep(self.trang(("Giá", 14, True)), [("trang 1", "Giá 49 đồng.", None, None)])), json.dumps([("trang 1", "Giá 49 đồng.", None, None, None)]))


if __name__ == "__main__":
    unittest.main()
