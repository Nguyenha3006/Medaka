"""Chạy: python -m unittest test_phan_cong. Mọi giám khảo ở đây đều bịa."""
import base64
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parent))
import moi_truong  # noqa: E402,F401
import duong_dan  # noqa: E402
from so_bao import SoBao  # noqa: E402
import lien_quan  # noqa: E402
from lam_mau import quyet_dat  # noqa: E402
from may_chu import dung_demo, tao_app  # noqa: E402
from tao_giam_khao import DS, giao_thu  # noqa: E402

HS = {"ma": "X1", "ten": "Vườn Chữ", "thanh_vien": [{"ten": "Trần Thị Đào", "noi": "a.pdf trang 1"}], "email": [{"email": "doi@truong-that.edu", "noi": "a.pdf trang 1"}],
      "dong": [{"tep": "a.pdf", "vi_tri": "trang 2", "chu": "Cảm ơn Trường Đại học Giả lập Một đã cho mượn phòng.", "co": None}, {"tep": "a.pdf", "vi_tri": "trang 3", "chu": "Câu ẩn nhắc tên Lê Văn Ẩn", "co": "chu_an"},
               {"tep": "a.pdf", "vi_tri": "trang 4", "chu": "Khai báo quan hệ lợi ích: không có.", "co": None}]}


def gk(ten="Nguyễn Giám Khảo", don_vi="", email="", khai_bao="Không", chuyen_mon=""):
    return {"ten": ten, "don_vi": don_vi, "email": email, "khai_bao": khai_bao, "chuyen_mon": chuyen_mon}


class LienQuan(unittest.TestCase):
    def test_tung_kieu(self):
        for g, chu in ((gk(ten="tran  thi dao"), "Trùng tên"), (gk(email="DOI@truong-that.edu"), "Trùng email"), (gk(email="gk@truong-that.edu"), "cùng tên miền"),
                       (gk(don_vi="trường đại học giả lập một"), "nhắc đơn vị"), (gk(khai_bao="Là cố vấn của Vuon Chu"), "tự khai")):
            ds = lien_quan.soat(g, HS)
            self.assertEqual(len(ds), 1, (g, ds))
            self.assertIn(chu, ds[0]["chu"])
            self.assertTrue(ds[0]["noi"] and ds[0]["trich"])

    def test_ten_kem_hoc_ham_hoac_don_vi(self):
        hs = {**HS, "thanh_vien": [{"ten": "ThS. Lê Văn Bình", "noi": "a.pdf trang 1"}], "dong": [{"tep": "a.pdf", "vi_tri": "trang 2", "chu": "Cảm ơn thầy Mạc Văn Hưng đã góp ý.", "co": None}]}
        for ten in ("TS. Mạc Văn Hưng", "Thầy Mạc Văn Hưng", "Mạc Văn Hưng (ĐH Huế)", "PGS.TS.Mạc Văn Hưng", "GS.TSKH. Mạc Văn Hưng, ĐH Huế", "Mạc Văn Hưng - Đại học Huế", "Phó giáo sư Tiến sĩ Mạc Văn Hưng", "TS Mac Van Hung", "Mạc Văn Hưng, TS", "Dr. Mạc Văn Hưng"):
            self.assertEqual([x["chu"] for x in lien_quan.soat(gk(ten=ten), hs)], ["Hồ sơ có nhắc tên giám khảo này"], ten)
        self.assertIn("Trùng tên", lien_quan.soat(gk(ten="TS. Lê Văn Bình"), hs)[0]["chu"])
        for ten, tran in (("Anh Thư", "Anh Thư"), ("Bà Triệu", "Bà Triệu"), ("Cô Lan", "Cô Lan"), ("Giám khảo thử 1", "Giám khảo thử 1"), ("Trần Thị Đ", "Trần Thị Đ"), ("Nguyễn Văn Nam", "Nguyễn Văn Nam"), ("(ĐH Huế)", "(ĐH Huế)"), ("", "")):
            self.assertEqual(lien_quan.ten_tran(ten), tran)

    def test_ten_ghi_khac_kieu_trong_o_giam_khao(self):
        """Ô tên ghi kèm đơn vị, chức vụ, số thứ tự, đảo thứ tự hay viết tắt thì vẫn phải nhắc. Tên khác thì không."""
        hs = {**HS, "thanh_vien": [{"ten": "Lê Văn Bình", "noi": "a.pdf trang 1"}], "dong": [{"tep": "a.pdf", "vi_tri": "trang 2", "chu": "Cảm ơn thầy Mạc Văn Hưng đã góp ý.", "co": None}]}
        chu = lambda ten: [x["chu"] for x in lien_quan.soat(gk(ten=ten), hs)]  # noqa: E731
        for ten in ("ĐH Huế - Mạc Văn Hưng", "Mạc Văn Hưng ĐH Huế", "Giám khảo Mạc Văn Hưng", "1. Mạc Văn Hưng", "Trường Đại học Huế, TS Mạc Văn Hưng", "Mạc Văn Hưng <a@b.vn>"):
            self.assertEqual(chu(ten), ["Hồ sơ có nhắc tên giám khảo này"], ten)
        for ten in ("Hưng Mạc", "Mạc V. Hưng", "Mạc Hưng"):
            self.assertRegex(" ".join(chu(ten)), "gần giống tên giám khảo này", ten)
        self.assertEqual(chu("ĐH Huế - Lê Văn Bình"), ["Trùng tên với một thành viên của đội"])
        for ten in ("Mạc Văn Hùng", "ĐH Huế - Trần Quốc Toản", "Giám khảo thử 1", "Lê Văn Bính"):
            self.assertEqual(chu(ten), [], ten)
        for ten, ro in (("Mạc Văn Hưng", True), ("TS. Mạc Văn Hưng", True), ("Giám khảo thử 1", True), ("ĐH Huế - Mạc Văn Hưng", False), ("Thầy Hưng", False), ("Hưng", False)):
            self.assertEqual(not lien_quan.ten_chua_ro(ten), ro, ten)

    def test_nhac_ten(self):
        n = lien_quan.nhac_ten
        self.assertTrue(n("Trần Trọng", "Bạn TRẦN  TRỌNG và nhóm") and n("Trần Trọng", "ban tran trong") and n("Nguyen Van Nam", "thầy Nguyễn Văn Nam") and n("Lê Hoà", "Lê Hòa") and n("Vườn Chữ", "đội vuon chu."))
        self.assertFalse(n("Trần Trọng", "Trân trọng,") or n("Lê Hoa", "Lê Hòa") or n("Lê Hoa", "Lê Hoan") or n("", "x"))

    def test_khong_lien_quan(self):
        for g in (gk(), gk(email="x@gmail.com"), gk(don_vi="Trường Đại học Giả lập Hai"), gk(ten="Trần Thị Đ"), gk(ten="Lê Văn Ẩn"), gk(khai_bao="n/a")):
            self.assertEqual(lien_quan.soat(g, HS), [], g)

    def test_khai_co_quan_he_ma_khong_ro_doi_nao(self):
        """Không biết là đội nào thì có thể chính là đội này, nên phải nhắc. Khai rõ một đội khác, hoặc khai là không, thì thôi."""
        hs = {**HS, "doi_khac": ["B04", "Tiếng Quê"]}
        chu = lambda khai: [x["chu"] for x in lien_quan.soat(gk(khai_bao=khai), hs)]  # noqa: E731
        for khai in ("Là cố vấn của một đội trong vòng này, chưa nhớ mã hồ sơ", "Có", "Có quen một đội", "Không nhớ rõ", "Không có quan hệ tài chính, nhưng từng dạy một bạn", "Không. Có họ hàng dự thi", "Từng hướng dẫn đội Z99"):
            self.assertEqual(chu(khai), ["Giám khảo khai có quan hệ nhưng máy không rõ với đội nào"], khai)
        for khai in ("Không", "không có.", "Không có quan hệ nào với các đội trong vòng này.", "Chưa từng làm việc với đội nào", "Tôi không quen ai", "None", "No conflict of interest", "", "Từng hướng dẫn hồ sơ B04", "Cố vấn của tiếng quê"):
            self.assertEqual(chu(khai), [], khai)
        self.assertIn("tự khai", chu("Cố vấn của Vườn Chữ và B04")[0])

    def test_khai_bao_va_chuyen_mon(self):
        self.assertEqual([x["noi"] for x in lien_quan.khai_bao(HS["dong"])], ["a.pdf trang 4"])
        self.assertEqual(lien_quan.hop(gk(chuyen_mon="phòng, cảm biến"), HS["dong"]), ["phòng"])


class ChuTrung(unittest.TestCase):
    """Tên và đơn vị viết bằng chữ Trung: chữ viết liền, có phồn thể và giản thể, hay ghi kèm chức danh. Mọi tên đều bịa."""
    HS = {"ma": "T06", "ten": "海韻學堂", "thanh_vien": [{"ten": "陳大文", "noi": "a.pdf trang 1"}], "email": [], "doi_khac": ["智慧教室"],
          "dong": [{"tep": "a.pdf", "vi_tri": "trang 2", "chu": "鳴謝香港大學方海晴博士借出場地。", "co": None}, {"tep": "a.pdf", "vi_tri": "trang 3", "chu": "利益申報：沒有。", "co": None}]}

    def chu(self, **k):
        return [x["chu"] for x in lien_quan.soat(gk(**{"ten": "李思", "khai_bao": "無", **k}), self.HS)]

    def test_o_ten_ghi_kem_chuc_danh_va_don_vi(self):
        for ten in ("方海晴", "方海晴博士", "方海晴教授，香港教育大學", "香港教育大學教育系副教授方海晴博士", "教育局方海晴", "评审：方海晴", "方 海 晴", "方海晴博士 Dr. FONG Hoi Ching", "1. 方海晴"):
            self.assertEqual(self.chu(ten=ten), ["Hồ sơ có nhắc tên giám khảo này"], ten)
            self.assertFalse(lien_quan.ten_chua_ro(ten), ten)
        for ten in ("陈大文老师", "陳大文", "陳大文 Chan Tai Man"):
            self.assertEqual(self.chu(ten=ten), ["Trùng tên với một thành viên của đội"], ten)
        for ten in ("李海晴", "陳大明", "方海明博士", "評審1"):
            self.assertEqual(self.chu(ten=ten), [], ten)
        for ten in ("陳教授", "阿里木江", "李大文、方海晴", "科技園"):
            self.assertTrue(lien_quan.ten_chua_ro(ten), ten)

    def test_tim_ten_trong_cau(self):
        for ten, cau, mong in (("方海晴教授", "感謝方教授的指導", (1, "方教授")), ("王明", "國王明天會到訪", None), ("王明", "感謝王明老師", (2, "王明")), ("李明", "李明珠同學負責設計", (1, "李明")),
                               ("陈大文", "團隊成員陳大文同學", (2, "陳大文")), ("Fong Hoi Ching", "鳴謝Dr. Fong Hoi-ching的協助", (2, "Fong Hoi-ching")), ("阿里木江", "感謝阿里木江先生", (1, "阿里木江"))):
            self.assertEqual(lien_quan.tim_nguoi(ten, cau), mong, (ten, cau))

    def test_hai_thu_chu_thi_noi_la_khong_so_duoc(self):
        khac = lambda a, b: lien_quan.ten_khac_chu(a, [{"ten": b}])  # noqa: E731
        self.assertTrue(khac("Fong Hoi Ching", "方海晴") and khac("方海晴", "Chan Tai Man"))
        self.assertFalse(khac("方海晴 Fong Hoi Ching", "方海晴") or khac("Mạc Văn Hưng", "Lê Văn Bình") or khac("方海晴", "陳大文 Chan Tai Man") or khac("Giám khảo thử 1", "Lê Văn Bình"))

    def test_don_vi(self):
        for dv in ("香港大學", "香港大学教育学院", "The University of Hong Kong", "HKU"):
            self.assertEqual(self.chu(don_vi=dv), [f"Hồ sơ có nhắc đơn vị của giám khảo, {dv}"], dv)
        for dv in ("香港中文大學", "香港教育大學", "Google", ""):
            self.assertEqual(self.chu(don_vi=dv), [], dv)

    def test_khai_bao(self):
        for khai, mong in (("曾指導海韵学堂", "nhắc tới 海韻學堂"), ("曾與陈大文合作", "nhắc tới 陳大文"), ("曾任其中一隊的顧問", "không rõ với đội nào"), ("沒有收取報酬，擔任一隊的顧問", "không rõ với đội nào"),
                           ("本人是無限學堂的顧問", "không rõ với đội nào"), ("沒有，但曾指導其中一位成員", "không rõ với đội nào"),
                           ("除其中一隊外沒有任何關係", "không rõ với đội nào"), ("與方舟隊以外的隊伍沒有關係", "không rõ với đội nào")):
            self.assertIn(mong, " ".join(self.chu(khai_bao=khai)), khai)
        for khai in ("無", "沒有。", "与所有参赛队伍没有任何关系", "本人與所有參賽者，均無利益關係", "不認識任何參賽者", "沒有利益衝突，無需申報", "曾任智慧教室顧問"):
            self.assertEqual(self.chu(khai_bao=khai), [], khai)
        self.assertEqual([x["noi"] for x in lien_quan.khai_bao(self.HS["dong"])], ["a.pdf trang 3"])
        self.assertEqual(lien_quan.hop(gk(chuyen_mon="場地、語音"), self.HS["dong"]), ["場地"])


class QuaSo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"
        dung_demo(self.td)
        self.so, self.c = SoBao(self.td), TestClient(tao_app(self.td))

    def gui(self, duong, cho=200, **k):
        r = self.c.post(duong, json={"nguoi": "An", **k})
        self.assertEqual(r.status_code, cho, r.text)
        return r.json() if cho == 200 else r.json()["detail"]

    def san_sang(self, ma="B04"):
        quyet_dat(self.so, ma)
        self.so.duyet_bo(ma, 1, self.so.bo(ma)["bam"], "An")
        self.gui("/api/giam-khao-thu")
        return self.c.get("/api/phan-cong/" + ma).json()

    def test_chua_duyet_bo_thi_chua_phan_cong(self):
        self.assertIn("chưa được người quyết Đạt", self.c.get("/api/phan-cong/B04").json()["detail"])
        quyet_dat(self.so, "B04")
        self.assertIn("chưa được duyệt", self.c.get("/api/phan-cong/B04").json()["detail"])

    def test_goi_y_va_giao(self):
        p = self.san_sang()
        lq = {x["ten"]: x["lien_quan"] for x in p["giam_khao"] if x["lien_quan"]}
        self.assertEqual(sorted(lq), ["Giám khảo thử 4", "Giám khảo thử 5"])
        self.assertEqual({x["ten"] for x in p["giam_khao"][-2:]}, set(lq))   # người có thể liên quan xếp cuối
        self.assertIn("không rõ với đội nào", lq["Giám khảo thử 5"][0]["chu"])
        self.assertTrue(next(x for x in p["giam_khao"] if x["ten"] == "Giám khảo thử 5")["khai"])   # máy không so được thì đưa bản khai cho người đọc
        ten = {x["ten"][-1]: x["khoa"] for x in p["giam_khao"]}
        giao = lambda chon, cho=200, bam=p["bam"], **k: self.gui("/api/phan-cong", cho, ho_so="B04", phien_ban=1, bam=bam, chon=chon, **k)  # noqa: E731
        self.assertIn("ít nhất 3", giao({ten["1"]: None, ten["2"]: None}, 409))
        for ly_do in (None, "Chỉ dạy một buổi năm 2024"):   # tự khai có quan hệ với chính đội này: ghi lý do cũng không giao được
            self.assertIn("đã khai có quan hệ với đội này", giao({ten["1"]: None, ten["2"]: None, ten["4"]: ly_do}, 409))
        self.assertIn("có thể liên quan", giao({ten["1"]: None, ten["2"]: None, ten["5"]: None}, 409))   # khai "cố vấn của một đội, chưa nhớ mã"
        self.assertIn("tên người phân công", giao({ten["1"]: None, ten["2"]: None, ten["3"]: None}, 409, nguoi=" "))
        self.assertIn("vừa thay đổi", giao({ten["1"]: None, ten["2"]: None, ten["3"]: None}, 409, bam="cu"))
        self.assertIn("không nằm trong danh sách", giao({ten["1"]: None, ten["2"]: None, "người lạ": None}, 409))
        p = giao({ten["1"]: "thừa", ten["2"]: None, ten["5"]: "Đã hỏi lại, là đội khác"})   # máy chưa rõ là đội nào thì người hỏi lại rồi ghi lý do
        self.assertEqual((p["trang_thai"], [(g["ten"][-1], g["ly_do"]) for g in p["giao"]["ds"]]), ("da_phan_cong", [("1", None), ("2", None), ("5", "Đã hỏi lại, là đội khác")]))

    def test_trang_cu_khong_ghi_de_phan_cong(self):
        p, xem = self.san_sang(), lambda: self.c.get("/api/phan-cong/B04").json()
        ten = {x["ten"][-1]: x["khoa"] for x in p["giam_khao"]}
        gui = lambda ai, ng, cho=200, **k: self.gui("/api/phan-cong", cho, ho_so="B04", phien_ban=1, bam=p["bam"], nguoi=ng, chon={ten[a]: "đã hỏi lại" if a == "5" else None for a in ai}, **k)  # noqa: E731
        moi = gui("123", "Hoa")
        self.assertIn("Hoa vừa phân công hồ sơ này cho Giám khảo thử 1, Giám khảo thử 2, Giám khảo thử 3", gui("125", "Tú", 409))
        self.assertEqual(xem()["giao"], moi["giao"])
        gui("123", "Tú")   # cùng kết quả thì không ghi thêm
        self.assertEqual(xem()["giao"]["nguoi"], "Hoa")
        self.assertEqual(gui("125", "Tú", giao_da_xem=moi["giao"]["id"])["giao"]["nguoi"], "Tú")

    def test_doi_thong_tin_giam_khao_thi_phai_giao_lai(self):
        self.san_sang()
        self.assertEqual(giao_thu(self.so, "B04")["trang_thai"], "da_phan_cong")
        self.gui("/api/giam-khao", **{**DS[0], "khai_bao": "Là anh trai của trưởng nhóm B04", "du_lieu_thu": True})
        p = self.so.phan_cong("B04")
        self.assertEqual((p["trang_thai"], len(p["doi"])), ("can_giao_lai", 1))
        self.gui("/api/bo-giam-khao", khoa="giám khảo thử 2")
        self.assertEqual(len(self.so.phan_cong("B04")["doi"]), 2)

    def test_mau_giam_khao_va_mau_bang_cham(self):
        r = self.c.get("/mau-giam-khao.xlsx")
        self.assertEqual(r.status_code, 200)
        self.assertIn("chưa có ai", self.gui("/api/nap-giam-khao", 409, ten="a.xlsx", b64=base64.b64encode(r.content).decode(), du_lieu_thu=True))   # dòng ví dụ không thành giám khảo
        w = load_workbook(io.BytesIO(r.content))
        w.active.append(["Lê Giám Khảo", "Trường C", "", "giáo dục", "Không"])
        ra = io.BytesIO()
        w.save(ra)
        self.assertEqual([x["ten"] for x in self.gui("/api/nap-giam-khao", ten="a.xlsx", b64=base64.b64encode(ra.getvalue()).decode(), du_lieu_thu=True)], ["Lê Giám Khảo"])
        self.san_sang()
        self.assertEqual(self.c.get("/mau-bang-cham/B04.xlsx").status_code, 409)   # chưa giao thì chưa biết tên giám khảo
        giao_thu(self.so, "B04")
        r = self.c.get("/mau-bang-cham/B04.xlsx")
        nap = lambda nd: self.gui("/api/nap-bang", ten="b.xlsx", b64=base64.b64encode(nd).decode(), du_lieu_thu=True)["ho_so"]["B04"]  # noqa: E731
        self.assertTrue(any("chưa có điểm" in x["noi_dung"] for x in nap(r.content)["loi"]))   # để trống thì không gộp
        w = load_workbook(io.BytesIO(r.content))
        d = w["Điểm"]
        self.assertEqual([d.cell(i, 2).value for i in (3, 4, 5)], ["Giám khảo thử 1", "Giám khảo thử 2", "Giám khảo thử 3"])
        for i in (3, 4, 5):
            d.cell(i, 3).value = "không"
            for j, x in enumerate((20, 18, 20, 15), 4):
                d.cell(i, j).value = x
        ra = io.BytesIO()
        w.save(ra)
        kq = nap(ra.getvalue())
        self.assertEqual((kq["loi"], kq["ket_qua"]["tong"]), ([], 73))

    def test_nap_danh_sach_excel(self):
        def tep(*hang, dau=("Tên", "Đơn vị", "Email", "Chuyên môn", "Khai báo quan hệ")):
            wb = Workbook()
            for h in (dau, *hang):
                wb.active.append(h)
            wb.save(ra := io.BytesIO())
            return base64.b64encode(ra.getvalue()).decode()
        nap = lambda b64, cho=200: self.gui("/api/nap-giam-khao", cho, ten="gk.xlsx", b64=b64, du_lieu_thu=True)  # noqa: E731
        self.assertEqual([x["ten"] for x in nap(tep(("Người Một", "A", "", "", "Không"), (None,) * 5, ("Người Hai", None, None, None, None)))], ["Người Hai", "Người Một"])
        self.assertIn("hai giám khảo cùng tên", nap(tep(("Người Một",) * 1 + ("",) * 4, ("người  một",) + ("",) * 4), 409))
        self.assertIn("thiếu cột Email", nap(tep(dau=("Tên", "Đơn vị", "Chuyên môn", "Khai báo quan hệ")), 409))
        self.assertIn("chưa có ai", nap(tep(), 409))
        self.assertIn("Không mở được", nap(base64.b64encode(b"hong").decode(), 409))

    def test_so_chi_them_va_thu_khong_lo_ten(self):
        self.san_sang()
        giao_thu(self.so, "B04")
        c = sqlite3.connect(self.td / "so.db", isolation_level=None)
        self.addCleanup(c.close)
        for b in ("giam_khao", "phan_cong"):
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}", f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError, msg=lenh):
                    c.execute(lenh)
        self.assertTrue(self.so._soat("B04", "Giám khảo thử 5 góp ý thêm."))   # chưa chấm nhưng có trong danh sách thì cũng không được lộ

    def test_khai_bao_loi_ich_hien_cho_nguoi_xem(self):
        self.assertIn("khai_bao", self.c.get("/api/ho-so/B04").json())


if __name__ == "__main__":
    unittest.main()
