"""Chạy: python -m unittest test_assignment. Mọi giám khảo ở đây đều bịa."""
import base64
import io
import sqlite3
import sys
import tempfile
import time
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
from notice_ledger import SoBao  # noqa: E402
import conflict_check as lien_quan  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from app import dung_demo, tao_app  # noqa: E402
from build_sample_judges import DS, giao_thu  # noqa: E402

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

    def test_khai_khong_nhung_kem_mot_quan_he(self):
        """Câu mở đầu bằng "không" mà vế sau lại có quan hệ thì vẫn phải nhắc."""
        chu = lambda khai: [x["chu"] for x in lien_quan.soat(gk(khai_bao=khai), HS)]  # noqa: E731
        for khai in ("Không có quan hệ họ hàng với đội nào, đang hướng dẫn một đội tham gia", "Tôi không quen ai (trừ em trai tôi đang thi)", "Không có xung đột lợi ích. Học trò của tôi có tham gia",
                     "No conflict, my student is on one of the teams", "沒有利益衝突，但我女兒參賽"):
            self.assertEqual(len(chu(khai)), 1, khai)
        for khai in ("Tôi không có quan hệ với đội nào", "I have no relationship with any team", "I do not have any conflicts of interest", "本人與所有參賽者，均無利益關係"):
            self.assertEqual(chu(khai), [], khai)

    def test_khai_khong_phai_doc_duoc_tron_cau(self):
        """Từ phủ định phải đứng trước và phủ lên đúng điều được khai. Câu nào máy không đọc trọn được thì đưa người đọc."""
        for khai in ("Tôi có quan hệ họ hàng với đội không xung đột lợi ích", "Có hướng dẫn đội không xung đột", "Quen các thành viên, không xung đột", "Tôi trong đội không xung đột",   # phủ định gắn vào "xung đột", phần trước khẳng định
                     "Quan hệ họ hàng: không xung đột", "I have a family member in the team not a conflict", "I have a professional relationship with the team not a conflict", "I am with the team no conflict",
                     "I have worked with this team not at present", "Tôi chưa khai quan hệ họ hàng với đội này", "I have not declared my relationship with this team",   # phủ định việc khai, không phủ định quan hệ
                     "I have never not worked with this team", "Không phải là không quen đội này", "Chưa bao giờ không làm việc với đội này", "Not without a conflict",   # hai lần phủ định
                     "Không có quan hệ / em họ tôi dự thi", "Không có quan hệ em tôi dự thi", "Không xung đột, thành viên của đội", "No conflict, member of the team", "Không, họ hàng với đội này", "No conflict I know the team",   # vế sau khẳng định
                     "Không có xung đột, quen đội nào đó", "Không có quan hệ với đội nào khác", "Không quen hết các đội", "I do not know all the teams", "Không có quan hệ gì đáng kể", "Không biết", "I don't know", "Không khai", "Chưa"):
            self.assertFalse(lien_quan.khai_khong(khai), khai)
        for khai in ("Không có quan hệ họ hàng hay công việc với đội nào", "Không có quan hệ họ hàng, công việc hoặc tài chính với bất kỳ đội nào trong vòng này.", "I have no personal or professional relationship with any team", "Không có, tính đến hiện tại",
                     "Tôi độc lập với các đội", "Với các đội trong vòng này, tôi không có quan hệ gì", "Xung đột lợi ích: không có", "Quan hệ họ hàng: không. Quan hệ công việc: không", "Conflict of interest: none", "Không / None", "Không có người thân dự thi",
                     "Không đội nào có quan hệ với tôi", "Tôi không quen biết hay làm việc với đội nào cả", "Không quen đội nào và không có xung đột lợi ích", "No conflicts to declare", "None that I know of", "I am not related to any of the applicants",
                     "I do not know anyone in these teams", "I have neither a personal nor a professional relationship with any team", "To the best of my knowledge, I have no conflict of interest.", "Dạ không", "N/A."):
            self.assertTrue(lien_quan.khai_khong(khai), khai)
        self.assertTrue(lien_quan.khai_khong("Không có quan hệ với đội Vườn Chữ", ("Vườn Chữ",)))

    def test_day_nguoi_quen_sau_khong_co(self):
        """"hay" ở cuối dãy cho biết cả dãy nằm trong lời phủ định. Dãy bỏ lửng, hay đứng sau "không xung đột" thì người đọc lại."""
        for khai in ("Tôi không có người thân, học trò hay đồng nghiệp trong các đội", "Không có người thân, bạn bè, học trò hoặc đồng nghiệp trong đội này", "ko", "Tôi ko có quan hệ với đội nào", "ko có xung đột lợi ích"):
            self.assertTrue(lien_quan.khai_khong(khai), khai)
        for khai in ("Không có người thân, học trò trong đội", "Không, học trò hay đồng nghiệp trong đội", "Không xung đột, học trò hay đồng nghiệp trong đội", "Không có người thân, học trò hay đồng nghiệp trong đội, em tôi dự thi", "Tôi quen Ko, trưởng nhóm", "ko phải là ko quen", "ko biết"):
            self.assertFalse(lien_quan.khai_khong(khai), khai)

    def test_cung_mot_nguoi_ghi_hai_kieu_ten(self):
        """Tên sau khi bỏ chức danh, hoa thường, dấu cách, dạng Unicode."""
        nam, chan = "Nguyễn Văn Nam", "Peter Chan"
        for a, b in ((nam, "TS. Nguyễn Văn Nam"), (nam, "PGS.TS. Nguyễn Văn Nam"), ("ThS. " + nam, "GS.TS " + nam), (nam, "NGUYỄN  VĂN NAM"), (nam, unicodedata.normalize("NFD", "TS." + nam)), (nam, nam + "\u200b"), (nam, "Nguyen Van Nam"), (nam, nam + ", PhD"),
                     (chan, "Dr. Peter Chan"), (chan, "Prof Peter Chan"), (chan, "Ir. Peter Chan"), (chan, "Mr PETER CHAN"), ("Mary Wong", "Ms Mary Wong"), ("方海晴", "方海晴博士"), ("方海晴女士", "方海晴教授"), ("陳大文先生", "陈大文"), ("Giám khảo thử 1", "TS. Giám khảo thử 1"), ("Chan Tai Man", "Tai Man Chan"), ("Lee Ka Yan", "Ka-yan Lee"), ("陳大文 Chan Tai Man", "陳大文")):
            self.assertEqual((lien_quan.cung_ten(a, b), lien_quan.cung_ten(b, a)), (2, 2), (a, b))
        for a, b in ((nam, "Ngyễn Văn Nam"), (nam, "Nguyễn Nam"), ("Trần Văn Hùng", "Trần Văn Hưng"), (chan, "Peter Chen"), ("Lê Thị Hồng", "Lê Thị Hồng Hạnh"), ("Nguyễn Thị Lan", "TS. Nguyễn Thị Lan Anh"), ("Chan Tai Man", "Peter Chan Tai Man")):
            self.assertEqual((lien_quan.cung_ten(a, b), lien_quan.cung_ten(b, a)), (1, 1), (a, b))
        for a, b in ((nam, "Trần Văn Nam"), (nam, "Nguyễn Thị Hoa"), (chan, "Mary Chan"), ("方海晴", "方海明"), ("Giám khảo thử 1", "Giám khảo thử 2")):
            self.assertEqual((lien_quan.cung_ten(a, b), lien_quan.cung_ten(b, a)), (0, 0), (a, b))

    def test_khai_dai_khong_lam_may_dung(self):
        for khai, cuoi in (("không quen ai, ", "có"), ("không có người thân hay bạn bè ", "có"), ("no relatives or friends, ", "have"), ("沒有與任何隊伍有利益、親屬關係，", "有"), ("沒有，", "有")):
            luc = time.perf_counter()
            self.assertFalse(lien_quan.khai_khong(khai * 25 + cuoi))
            self.assertLess(time.perf_counter() - luc, 1, khai)

    def test_ten_va_don_vi_viet_kieu_khac(self):
        co = lambda ten, tv: bool(lien_quan.soat(gk(ten=ten), {**HS, "thanh_vien": [{"ten": tv, "noi": "a.pdf trang 1"}]}))  # noqa: E731
        for ten, tv in (("Lee Ka Yan", "Lee Kayan"), ("Peter Chan", "Chan Tai Man, Peter"), ("Trần Ðại Nghĩa", "Trần Đại Nghĩa")):
            self.assertTrue(co(ten, tv), (ten, tv))
        for ten, tv in (("Wong Ka Yan", "Lee Ka Yan"), ("Chan Tai Man", "Chan Siu Ming"), ("Phạm Thu Hà", "Phạm Thu Hằng")):
            self.assertFalse(co(ten, tv), (ten, tv))
        self.assertEqual(len(lien_quan.soat(gk(email="gk@cs.hku.hk"), {**HS, "email": [{"email": "team@hku.hk", "noi": "a"}]})), 1)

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
        for khai in ("我不是沒有關係", "與隊伍有親屬關係但沒有利益衝突", "與隊伍有親屬關係沒有利益衝突", "指導該隊沒有利益衝突", "我的隊伍沒有利益衝突", "我在隊伍中沒有利益衝突", "沒有不認識的隊伍", "未有申報親屬關係",   # như lỗi của câu tiếng Việt
                     "沒有利益衝突我太太是隊員", "沒有利益衝突、認識隊員", "不認識所有隊伍", "沒有與其他隊伍合作", "唔係冇關係", "我識得隊員冇利益衝突", "沒有 / 我是導師"):
            self.assertFalse(lien_quan.khai_khong(khai), khai)
        for khai in ("冇", "冇利益衝突", "我同任何一隊都冇關係", "我冇同任何隊伍有關係", "唔識任何一隊", "冇嘢要申報", "從未指導任何參賽隊伍", "沒有任何直接或間接的利益關係", "本人聲明，與各參賽隊伍並無任何利益衝突。", "利益衝突：沒有", "沒有 / None", "冇 conflict"):
            self.assertTrue(lien_quan.khai_khong(khai), khai)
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

    def test_phan_cong_ca_vong(self):
        """Một lần bấm cho mọi hồ sơ đang chờ. Máy chỉ đề nghị người không có dấu hiệu liên quan và chia đều."""
        self.assertEqual(self.c.get("/api/phan-cong-vong").json()["de_nghi"], [])   # chưa bộ nào duyệt
        self.san_sang("B04")
        for ma in ("B01", "B03"):
            quyet_dat(self.so, ma)
            self.so.duyet_bo(ma, self.so.ho_so(ma)["phien_ban"], self.so.bo(ma)["bam"], "An")
        truoc = self.so.cac_giam_khao()
        d = self.c.get("/api/phan-cong-vong").json()
        self.assertEqual(self.so.cac_giam_khao(), truoc)   # xem đề nghị thì chưa giao ai
        self.assertEqual(sorted([x["ho_so"] for x in d["de_nghi"]] + [x["ho_so"] for x in d["tu_lam"]]), ["B01", "B03", "B04"])
        for x in d["de_nghi"]:
            p = self.c.get("/api/phan-cong/" + x["ho_so"]).json()
            sach = {g["khoa"] for g in p["giam_khao"] if not g["lien_quan"] and not g["ten_chua_ro"]}
            self.assertEqual(len(x["giam_khao"]), p["toi_thieu"])
            self.assertLessEqual({g["khoa"] for g in x["giam_khao"]}, sach)
            self.assertEqual(set(x["tranh"]), {g["ten"] for g in p["giam_khao"] if g["lien_quan"]})
        self.assertEqual(sum(t["them"] for t in d["tai"]), sum(len(x["giam_khao"]) for x in d["de_nghi"]))
        gui = [{"ho_so": x["ho_so"], "phien_ban": x["phien_ban"], "bam": x["bam"], "giam_khao": [g["khoa"] for g in x["giam_khao"]]} for x in d["de_nghi"]]
        self.assertIn("tên người phân công", self.gui("/api/phan-cong-vong", 409, ds=gui, nguoi=" "))
        self.assertIn("Chưa chọn", self.gui("/api/phan-cong-vong", 409, ds=[]))
        self.assertIn("hai lần", self.gui("/api/phan-cong-vong", 409, ds=gui[:1] * 2))
        hong = [*gui[:-1], {**gui[-1], "bam": "cu"}]   # một hồ sơ đã đổi thì không hồ sơ nào được ghi
        self.assertIn("vừa thay đổi", self.gui("/api/phan-cong-vong", 409, ds=hong))
        self.assertEqual(self.so.cac_giam_khao(), truoc)
        sau = self.gui("/api/phan-cong-vong", ds=gui[:1])
        self.assertNotIn(gui[0]["ho_so"], [x["ho_so"] for x in sau["de_nghi"]])
        p = self.c.get("/api/phan-cong/" + gui[0]["ho_so"]).json()
        self.assertEqual((p["trang_thai"], p["giao"]["nguoi"], [g["khoa"] for g in p["giao"]["ds"]]), ("da_phan_cong", "An", sorted(gui[0]["giam_khao"])))
        self.assertIn("vừa được người khác phân công", self.gui("/api/phan-cong-vong", 409, ds=gui))

    def test_chia_deu_ke_ca_khi_mot_ho_so_it_nguoi_hop(self):
        """Hồ sơ còn ít người sạch được xếp trước, để người hiếm không bị hồ sơ khác dùng hết. Kết quả vẫn theo thứ tự mã."""
        nguoi = [{"khoa": k, "ten": f"Giám khảo {k}", "ten_chua_ro": False, "hop": [], "don_vi": "", "khai_bao": "Không", "dang_giao": []} for k in "abcdef"]
        dong = [{"ho_so": f"H{i:02}", "ten": f"H{i:02}", "trang_thai": "dat"} for i in range(12)]
        it = {"H10": "abc", "H11": "abd"}   # hai hồ sơ cuối chỉ có ba người sạch

        def xem(ma):
            return {"phien_ban": 1, "bam": ma, "trang_thai": "chua_phan_cong", "toi_thieu": 3,
                    "giam_khao": [{**g, "lien_quan": [] if g["khoa"] in it.get(ma, "abcdef") else [{"chu": "x", "noi": "y", "trich": ""}]} for g in nguoi]}
        with mock.patch.multiple(self.so, cac_ho_so=lambda: dong, bo=lambda ma: {"trang_thai": "da_duyet"}, phan_cong=xem, cac_giam_khao=lambda: nguoi):
            ra = self.so.goi_y_vong()
        self.assertEqual([x["ho_so"] for x in ra["de_nghi"]], [x["ho_so"] for x in dong])
        for ma, sach in it.items():
            self.assertEqual({g["khoa"] for g in next(x for x in ra["de_nghi"] if x["ho_so"] == ma)["giam_khao"]}, set(sach))
        self.assertEqual({t["them"] for t in ra["tai"]}, {6})

    def test_ca_vong_khong_tu_giao_lai_va_khong_du_nguoi(self):
        self.san_sang()
        d = self.c.get("/api/phan-cong-vong").json()["de_nghi"][0]
        self.gui("/api/phan-cong-vong", ds=[{"ho_so": "B04", "phien_ban": 1, "bam": d["bam"], "giam_khao": [g["khoa"] for g in d["giam_khao"]]}])
        self.so.bo_giam_khao(d["giam_khao"][0]["khoa"], "An")   # một người rút: người giao phải tự đọc vì sao đổi
        v = self.c.get("/api/phan-cong-vong").json()
        self.assertEqual(v["de_nghi"], [])
        self.assertIn("không còn trong danh sách", v["tu_lam"][0]["vi_sao"])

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
