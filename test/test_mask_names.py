"""Chạy: python -m unittest test_mask_names. Mọi tên người ở đây đều bịa. Không gọi AI thật."""
import json
import re
import sys
import time
import unicodedata
import unittest
from functools import partial
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import chinese_text as tieng_trung  # noqa: F401
import ai_doc
import mask_names as che_ten
import call_ai as goi_ai
from ai_doc import LoiAI, tach_trang
from doc_tep import doc_tep

# (đoạn chữ, các tên phải được che)
CAU = [
    ("Trưởng nhóm: Nguyễn Phương Thảo, lo phần mềm.", ["Nguyễn Phương Thảo"]),
    ("Thành viên: Trần Gia Bảo, Lê Thị Công Hạnh, Đỗ Quốc Đạt.", ["Trần Gia Bảo", "Lê Thị Công Hạnh", "Đỗ Quốc Đạt"]),
    ("NGUYỄN PHƯƠNG THẢO\nSáng lập", ["NGUYỄN PHƯƠNG THẢO"]),
    ("Nguyen Phuong Thao leads the team.", ["Nguyen Phuong Thao"]),
    ("Giáo viên hướng dẫn: ThS. Cao Minh Nguyệt", ["Cao Minh Nguyệt"]),
    ("Cô Hạnh dùng thử ở lớp 3.", ["Hạnh"]),
    ("Team lead: Chan Tai Man (陳大文)", ["Chan Tai Man", "陳大文"]),
    ("Members: Wong Siu-ming, Emily Cheung, Priya Raman and Daniel Okafor", ["Wong Siu-ming", "Emily Cheung", "Priya Raman", "Daniel Okafor"]),
    ("Our mentor is Prof. Leung Ka Yan from the faculty.", ["Leung Ka Yan"]),
    ("隊長：李嘉欣\n成員：黃志明、陳詠詩", ["李嘉欣", "黃志明", "陳詠詩"]),
    ("我們感謝王美玲老師的協助。", ["王美玲"]),
    ("Contact: Ms Ho Wing Sze", ["Ho Wing Sze"]),
    ("Lau Wing Sum | Product\nMak Tsz Kiu | Research", ["Lau Wing Sum", "Mak Tsz Kiu"]),
    # tên chữ Hán không đứng sau dấu hai chấm
    ("陳大文負責開發，李小明負責設計。", ["陳大文", "李小明"]), ("由陳大文和李小明開發", ["陳大文", "李小明"]), ("組長陳大文，組員李小明、何家豪", ["陳大文", "李小明", "何家豪"]), ("團隊成員\n陳大文\n李小明\n何家豪", ["陳大文", "李小明", "何家豪"]),
    ("歐陽志明是我們的隊長", ["歐陽志明"]), ("導師：區志偉博士", ["區志偉"]), ("姓名 | 班別\n麥子軒 | 5A\n余思敏 | 5B", ["麥子軒", "余思敏"]),
    # họ Hong Kong hay gặp, tên Anh đi kèm, họ viết hoa hay đứng cuối
    ("Lo Kin Hei leads design. Tam Yiu Ming tests. Choi Ho Yan codes. Lai Ka Fai sells.", ["Kin Hei", "Yiu Ming", "Ho Yan", "Ka Fai"]), ("Team lead: CHAN Tai-man Peter", ["CHAN", "Tai-man", "Peter"]), ("Chan Tai Man, Peter is the lead developer.", ["Tai Man", "Peter"]),
    ("SZETO Wing-sze and AU YEUNG Ka Ho", ["SZETO", "Wing-sze", "YEUNG", "Ka Ho"]), ("Signature: Tai Man CHAN", ["Tai Man"]),
    # tên nước khác, nhận ra nhờ chỗ đứng
    ("Team\nPriya Raman\nMohammed Al-Farsi\nSiddharth Iyer", ["Priya", "Mohammed", "Siddharth"]), ("Written by Priya Raman", ["Priya Raman"]), ("Arjun Mehta, CTO", ["Arjun Mehta"]), ("Name Class Role\nChan Tai Man 5A Leader\nKaur Simran 5C Tester", ["Chan Tai Man", "Kaur Simran"]),
    ("STT | Họ tên | Lớp | Vai trò\n1 | Nguyễn Hoài An | 12A | Lập trình\n2 | Priya Raman | 12B | Thiết kế", ["Nguyễn Hoài An", "Priya Raman"]),
    # tiếng Việt không dấu, dân tộc ít người, gọi tắt
    ("Do Quoc Dat leads, Le Thi Hoa and Vu Minh Anh test", ["Quoc Dat", "Thi Hoa", "Minh Anh"]), ("Thành viên gồm Nguyễn Hoài An (lập trình), Vừ Mí Chá (âm thanh)", ["Hoài An", "Vừ Mí Chá"]), ("Thảo và Bảo cùng làm", ["Thảo", "Bảo"]), ("H'Hen Niê làm tiếng Ê Đê", ["Hen"]),
    ("Trưởng nhóm: Nguyễn Phương Thảo. Thảo phụ trách phần mềm.", ["Thảo"]), ("tệp Nguyen_Van_An_CV.pdf", ["Nguyen_Van_An"]), ("Leader: Chan Tai Man, github.com/chantaiman/app", ["chantaiman"]),
    # chữ có ký tự lạ xen vào
    ("Trưởng nhóm: Nguyễn\u00a0Hoài\u00a0An", ["Hoài"]), ("Trưởng nhóm: Nguyễn  Hoài  An phụ trách", ["Hoài"]), ("Trưởng nhóm: Nguyễn\u200b Hoài An", ["Hoài"]), (unicodedata.normalize("NFD", "Trưởng nhóm: Nguyễn Hoài An"), [unicodedata.normalize("NFD", "Hoài")]), ("Nguyễn\nHoài An", ["Hoài An"]),
]
# Chữ thường gặp trong đề án, che nhầm thì AI đọc sai nội dung.
THUONG = ["Hồ sơ dự thi", "HỒ SƠ DỰ THI 2026", "Đào Tạo Giáo Viên", "ĐÀO TẠO TRỰC TUYẾN", "Cao Đẳng Công Nghệ", "Lý do chọn đề tài", "Thái Nguyên và Hà Nội", "TP. Hồ Chí Minh", "Hong Kong AI Agents Challenge", "Project name: Lingo Harbour",
          "Team name: Reading Buddy", "Dương Lịch 2027", "Thầy cô giáo và học sinh", "Expected Outcomes and Value", "Victoria Harbour", "Chan Road Primary", "Kinh phí: 81 triệu đồng", "Doanh thu một năm", "高中數學", "黃金時段的方案", "Sun Hung Building",
          "Industry Pain Points", "Machine Learning Model", "Google Cloud Platform", "Medaka reads the application",
          "Ho Chi Minh City", "Wong Tai Sin district", "Ma On Shan pilot", "Ho Man Tin School", "Tai Kok Tsui", "The Lee Garden", "Man Kwan QKS College", "Max Pooling Layer", "Grace Period", "Rose Garden", "Ruby Rails Framework", "King George Hospital", "Ma Trận Rủi Ro", "Vi Mạch Điện Tử", "Trang Bị Phòng Học",
          "Tăng Trưởng Người Dùng", "Thái Độ Học Tập", "Đồng Bằng Sông Cửu Long", "Lý Thuyết Đồ Thị", "Đường Nguyễn Trãi", "Trường THPT Trần Phú", "Nhà xuất bản Kim Đồng", "Cao Su Việt Nam", "độ đạt 90%", "黃大仙區", "周末班", "高質量的方案", "金額", "程式設計課程", "何時開始", "許多老師", "馬鞍山", "方便使用"]


class TimTen(unittest.TestCase):
    def che_het(self, *ca):
        for chu, ten in ca:
            k = che_ten.Kho(chu)
            ra = k.che(chu)
            self.assertEqual([t for t in ten if t in ra], [], (chu, ra))
            self.assertEqual(k.tra(ra), chu)

    def con_nguyen(self, *cau, ca_bo=""):
        self.assertEqual([k for c in cau if (k := che_ten.Kho(c, ca_bo).che(c)) != c], [])

    def test_che_ten_viet_hoa_anh(self):
        for chu, ten in CAU:
            k = che_ten.Kho(chu)
            ra = k.che(chu)
            for t in ten:
                self.assertNotIn(t, ra, (chu, ra))
            self.assertEqual(k.tra(ra), chu)

    def test_chu_thuong_khong_bi_che(self):
        for c in THUONG:
            self.assertEqual(che_ten.Kho(c).che(c), c)

    def test_ten_viet_thuong_sau_nhan_vai_tro(self):
        self.che_het(("trưởng nhóm: nguyễn hoài an", ["hoài an"]), ("Team lead: priya raman\nMembers: kwabena osei, chan tai man", ["priya", "kwabena", "tai man"]), ("nhóm trưởng: trần thị thu hà phụ trách nội dung", ["thu hà"]), ("Captain: siobhan gallagher.", ["siobhan"]))
        self.con_nguyen("Giáo viên: chấm bài nhanh hơn", "Học sinh: luyện nói mỗi ngày", "Teacher: sees the class report", "Leader: to be confirmed", "Trưởng nhóm: chưa chọn", "Contact: see last page", "Members: one from each school", "Giáo viên: tăng hiệu quả, giảm việc giấy tờ")

    def test_email_viet_lach(self):
        self.che_het(*((c, ["chan", "hku", "mai lan", "hoaian", "vidu"]) for c in ("chan.tm (at) hku (dot) hk", "chan [at] hku [dot] hk", "chan at hku dot hk", "chan.tm at hku.hk", "hoaian＠vidu.example", "hoaian@vidu．example", "'mai lan'@vidu.example", "hoaian a còng vidu chấm vn")))
        self.con_nguyen("See us at hku.hk", "Visit the booth at example.com", "@types/node và @app.route", "Room 5. Dot matrix printer")

    def test_ten_trong_dia_chi_mang(self):
        self.che_het(("github.com/chantaiman", ["chantaiman"]), ("@nguyenhoaian", ["nguyenhoaian"]), ("https://nguyenhoaian.github.io/app", ["nguyenhoaian"]), ("linkedin.com/in/kwabena-osei-81b2", ["kwabena", "osei"]), ("IG @lamkayan2008, Telegram: @peterchan_dev", ["lamkayan", "peterchan"]),
                     ("Leader: Chan Tai Man. github.com/tmchan/app, @taiman99", ["tmchan", "taiman"]), ("Trưởng nhóm: Lê Quang Huy, @lqhuy", ["lqhuy"]))
        self.con_nguyen("github.com/vuonchu/app", "https://github.com/tensorflow/models", "huggingface.co/vinai/phobert-base", "https://www.hku.hk/admissions", "facebook.com/hongkongreaders", "https://sunshine.vercel.app", "github.com/champion/solana", "instagram.com/readingbuddyhk")
        k = che_ten.Kho(c := "github.com/chantaiman/vuonchu")
        self.assertEqual(k.che(c), "github.com/[person_1]/vuonchu")

    def test_ten_goi_rieng_khi_da_biet_ten_day_du(self):
        self.che_het(("Leader: Chan Tai Man. Tai Man presented. We thank Chan.", ["Tai Man", "Chan"]), ("CEO: Kwabena Osei. Osei signed 12 schools. Kwabena codes.", ["Osei", "Kwabena"]), ("Trưởng nhóm: Nguyễn Hoài An. Hôm qua anh An trình bày, Hoài An viết mã.", ["An "]), ("Leader: Wong Siu-ming. Siu Ming tests.", ["Siu Ming"]),
                     ("陳大文負責開發。大文表示滿意，我們感謝李老師。", ["大文", "李"]))
        k = che_ten.Kho(c := "Trưởng nhóm: Nguyễn Hoài An. Anh An nói. Hoài An viết.")
        self.assertEqual(k.che(c), "Trưởng nhóm: [person_1]. Anh [person_1b] nói. [person_1c] viết.")

    def test_ten_goi_trung_chu_thuong_thi_chu_thuong_con_nguyen(self):
        """Đội có người tên An, Nam, Bình thì "An toàn", "Việt Nam", "Trung bình" vẫn phải đọc được."""
        bo = "Trưởng nhóm: Nguyễn Hoài An. Thành viên: Lê Thị Bình, Trần Văn Nam, Đỗ Hạnh, Phạm Minh Phương. Anh An, thầy Nam và cô Hạnh góp ý. Members: So Man Kit, Ho May"
        self.con_nguyen("An toàn dữ liệu", "Việt Nam", "trung bình 12 bài", "Bình thường", "Hạnh phúc", "Phương pháp học", "An Giang", "Nam Định", "So we built it", "An app for all", "in May 2027", ca_bo=bo)

    def test_ten_hiem_sau_chuc_danh_giua_cau(self):
        self.che_het(("Our CEO Kwabena Osei says hi. Contact Ifeoma Obi.", ["Kwabena", "Osei", "Ifeoma"]), ("Our team\nMeet the team\nKwabena Osei\nIfeoma Obi", ["Kwabena", "Ifeoma"]), ("cố vấn Thabo Nkosi góp ý", ["Thabo"]), ("Our captain Kwabena said yes", ["Kwabena"]), ("Student ID 21012345D", ["21012345"]))
        self.con_nguyen("Teacher Dashboard View", "Contact Lingo Harbour", "Principal Component Analysis", "Student Union Council", "Hugging Face trained the model", "đều đã làm việc cùng nhau", "Thành viên được đính kèm", "We work with Yau Ma Tei this year.")

    def test_danh_sach_nguoi(self):
        self.che_het(("Built by Tendai Moyo (backend), Saoirse Byrne (design) and Peter Fok.", ["Tendai", "Saoirse", "Fok"]), ("We are Tendai, Priya and Marcus from Form 5.", ["Tendai", "Priya", "Marcus"]), ("Nhóm gồm bốn bạn: Lan, Hùng, Bảo Ngọc và Đức.", ["Lan", "Hùng", "Bảo Ngọc", "Đức"]),
                     ("Đội có An, Bình và Cường cùng lập trình.", ["An", "Bình", "Cường"]), ("組員包括李詩敏、霍俊賢和曾樂瑤。", ["李詩敏", "霍俊賢", "曾樂瑤"]), ("我們的團隊有四人：馮子朗、嘉欣、俊軒及黎芷晴。", ["馮子朗", "嘉欣", "俊軒", "黎芷晴"]), ("Backend: Peter Chan\nVideo: Tendai Moyo", ["Peter", "Tendai"]))
        self.con_nguyen("Members: one from each form", "Special thanks to Cyberport, HKSTP and the Education Bureau.", "Nhóm gồm bốn học sinh lớp 11.", "組員包括學生、老師和家長。", "We are based in Sham Shui Po, Kwun Tong and Sha Tin.", "Raspberry Pi (hardware)\nPyTorch Lite (software)")

    def test_cach_goi(self):
        self.che_het(("Uncle Keung runs the noodle shop.", ["Keung"]), ("Thanks, Ah Ming!", ["Ming"]), ("Poon Sir lent us the room.", ["Poon"]), ("chú Lâm bảo vệ và dì Hiền bán nước", ["Lâm", "Hiền"]), ("多謝潘Sir和何太借出場地。", ["潘", "何"]), ("管理員李伯和清潔工玲姐都說好用。", ["李伯", "玲姐"]), ("由阿俊拍攝和剪接。", ["阿俊"]), ("家長蔣太表示滿意。", ["蔣"]))
        self.con_nguyen("Chú ý: sao lưu mỗi ngày", "Bác sĩ tư vấn", "任何老師都可以使用。感謝老師和同學。", "課程主任會審批。", "阿里巴巴雲和阿爾卑斯山", "太陽能板和生活費", "先生和太太都可以報名", "Uncle and auntie testers", "Dear Sir or Madam,")

    def test_ten_la_khong_co_chu_goi(self):
        self.che_het(("Hazel Kwong takes care of the reading materials and Marcus Yeung the hardware.", ["Hazel", "Kwong", "Marcus", "Yeung"]), ("Rohan Mehta has eight years of experience.", ["Rohan"]), ("Priya Nguyen and Cosmo Pham", ["Priya", "Cosmo"]), ("I have taught Cheuk Lam for three years.", ["Cheuk Lam"]), ("技術總監岑浩文曾參加比賽，梁皓天校對。", ["岑浩文", "梁皓天"]),
                     ("雅雯負責旁白，副隊長是苗詩雅。", ["雅雯", "苗詩雅"]), ("Ý tưởng ban đầu là của Hải Yến.", ["Hải Yến"]), ("Hương phụ trách âm thanh.", ["Hương"]), ("Signed: P. Venkataraman", ["Venkataraman"]), ("<b>Nguyễn</b> Hoài An", ["Hoài An"]))
        self.con_nguyen("Vương Quốc Anh, Hàn Quốc và Buôn Ma Thuột", "Hồ Gươm và Hồ Tây", "Bảng 2. Lưu Lượng Truy Cập Theo Tuần", "Cao Điểm Mùa Thi", "Mục Tiêu Phát Triển Bền Vững Số 4", "Machine Learning Operations Handbook", "Tai Chi and Kung Fu classes", "New Zealand and Costa Rica", "Minh họa ở trang 5. Hướng dẫn cài đặt.", "高年級學生、中年級學生和低年級學生", "開發程式需時六個月。")

    def test_thu_tu(self):
        self.che_het(("Dear Hazel,\nPlease find the form attached.\nBest regards,\nTendai Moyo", ["Hazel", "Tendai"]), ("Hi Mr Yip,\nCherie will call you tomorrow.\nRohan", ["Yip", "Cherie", "Rohan"]), ("Chào Quỳnh Chi,\nMình gửi bản nháp.\nTrân trọng,\nThu Hà", ["Quỳnh Chi", "Thu Hà"]), ("親愛的嘉欣：\n附上表格。\n此致\n敬禮\n陳樂怡", ["嘉欣", "陳樂怡"]))
        self.con_nguyen("Dear Judges,", "Hi everyone,", "Best regards,\nThe Medaka Team", "Yours sincerely,\nVice Principal", "Kính gửi Ban Tổ Chức,", "Trân trọng,\nBan Tổ Chức")

    def test_ten_san_pham_con_nguyen(self):
        """Tên lạ mà hồ sơ dùng như tên sản phẩm thì để nguyên, kể cả khi có chỗ viết "Suggested by Medaka"."""
        self.con_nguyen("Suggested by Medaka, approved by the judges. Open Medaka again. The Medaka server is down.", "Lumora Quill is a reading lamp.", "App name: Vuon Chu", "Vuon Chu\nReading app for children")
        self.che_het(("Tendai Moyo is a student in Form 5.", ["Tendai"]))

    def test_mot_nguoi_mot_nhan_o_moi_trang(self):
        chu = "Trưởng nhóm: Nguyễn Phương Thảo\nNGUYỄN PHƯƠNG THẢO\nNguyễn Phương Thảo viết mã. Trần Gia Bảo thiết kế."
        k = che_ten.Kho(chu)
        ra = k.che(chu)
        self.assertEqual(ra, "Trưởng nhóm: [person_1]\n[person_1b]\n[person_1] viết mã. [person_2] thiết kế.")
        self.assertEqual(k.tra(ra), chu)

    def test_so_can_cuoc(self):
        for c in ("HKID A1234567", "HKID: A123456（7）", "身份證 a123456(7)", "HKID WX123456(A)", "A 123456 (7)", "CCCD: 001 199 012 345", "CMND 123456789", "Passport K12345678", "Student ID 20931234", "chan [at] hku.hk"):
            k = che_ten.Kho(c)
            self.assertFalse(re.search(r"\d{3}|hku", k.che(c)), (c, k.che(c)))
            self.assertEqual(k.tra(k.che(c)), c)
        chu = "HKID A123456(7), CCCD 001199012345, năm 2026"
        k = che_ten.Kho(chu)
        self.assertEqual(k.che(chu), "HKID [id_1], CCCD [id_2], năm 2026")
        self.assertEqual(k.tra(k.che(chu)), chu)

    def test_chu_giong_nhan_co_san_trong_ho_so(self):
        chu = "Câu gốc ghi [person_1] và [phone_1]. Trưởng nhóm: Nguyễn Hoài An. ĐT 0912 345 678"
        k, kho = che_ten.Kho(chu), {}
        ra = ai_doc._che(k.che(chu), kho)
        self.assertEqual(ra, "Câu gốc ghi [person_1] và [phone_1]. Trưởng nhóm: [person_2]. ĐT [phone_2]")
        self.assertEqual(k.tra(ra.replace("[phone_2]", kho["[phone_2]"])), chu)

    def test_so_dien_thoai(self):
        """Số điện thoại viết kiểu nào cũng che, còn ngày giờ, năm, số tiền và số lượng thì để AI đọc."""
        for c in ("9123 4567", "9123-4567", "9123.4567", "(852) 9123 4567", "+852 9123 4567", "91234567", "0912.345.678", "0912 345 678", "+84 (0) 912 345 678", "+1 (415) 555-0137", "138 0013 8000", "電話91234567", "9123 4567 / 6123 4567"):
            self.assertFalse(re.search(r"\d{3}", re.sub(r"\[phone_\d+\]", "", ai_doc._che("Tel " + c, {}))), c)
        for c in ("20 000 000 đồng", "2026-12-24 10:30", "20261224", "24-12-2026", "Năm 2024 2025 2026 2027", "2026-2027", "Kinh phí 12 500 000 VND", "35000000", "HK$ 25000000", "9123 4567 lượt", "31234567 users", "12 345 678 records", "128,500.00", "1.234.567.890 đồng"):
            self.assertEqual(ai_doc._che(c, {}), c)

    def test_ten_chi_co_chuc_danh_o_trang_khac(self):
        """AI thường chỉ nhận vài trang. Người chỉ được giới thiệu ở trang 1 thì trang 3 vẫn phải che."""
        ca_bo = "Team lead: Priya Raman\nMembers: Vừ Mí Chá, Siddharth Iyer\nPriya Raman reports 120 active users."
        trang = "Priya Raman reports 120 active users. Priya signed 12 schools with Siddharth."
        self.assertNotIn("Priya", (k := che_ten.Kho(trang, ca_bo)).che(trang))
        self.assertNotIn("Siddharth", k.che(trang))
        self.assertEqual(k.tra(k.che(trang)), trang)

    def test_chuoi_doc_khong_lam_dung_may(self):
        for k in ("Lee-", "Mr. ", "| ", "Nguyễn ", "由", "A-a", "Name: ", "(", "@a", "a.", "chan at ", "github.com/", "leader: a ", "nguyen", "a at a dot ", "Lan và ", "Aa, ", "由陳大文、", "Regards,\n"):
            t, chu = time.process_time(), "\n".join((k * 2000)[:2000] for _ in range(20))
            che_ten.Kho(chu).che(chu)
            self.assertLess(time.process_time() - t, 8, k)

    def test_ho_so_mau_khong_con_ten_thanh_vien(self):
        """Đo trên 5 hồ sơ thử: mọi tên trong danh sách thành viên của đáp án đều phải được che ở mọi trang."""
        goc = duong_dan.MAU / "moi"
        ten = {x[2] for x in json.loads((goc / "dap-an.json").read_text(encoding="utf-8"))["truong"] if x[1] == "danh_sach_thanh_vien"}
        self.assertGreater(len(ten), 15)
        for d in sorted((goc / "ho-so").iterdir()):
            chu = "\n".join(t["chu"] for f in sorted(d.iterdir()) if f.suffix in (".pdf", ".pptx") for t in tach_trang(doc_tep(f)))
            k = che_ten.Kho(chu)
            self.assertEqual([t for t in ten if t in k.che(chu)], [], d.name)
            self.assertEqual(k.tra(k.che(chu)), chu)

    # Các lớp lỗi do người kiểm độc lập tìm ra, câu ở đây tự soạn chứ không lấy từ đề của họ.

    def test_ho_viet_it_gap(self):
        self.che_het(("Cô giáo dạy nhạc là Khúc Thị Hường.", ["Khúc Thị Hường"]), ("Buổi thử có Nhữ Đình Khang và mẹ của em.", ["Nhữ Đình Khang"]), ("Phần kiểm thử giao cho Lã Bảo Châu.", ["Lã Bảo Châu"]),
                     ("Chung toi cam on Nhu Dinh Khang da giup.", ["Nhu Dinh Khang"]), ("Người đại diện: Bà Triệu Thị Mỹ Duyên", ["Triệu Thị Mỹ Duyên"]))
        self.con_nguyen("Quan trọng nhất là Quang cảnh lớp học.", "Thành phố Hồ Chí Minh có 22 quận.", "Quảng trường Ba Đình đông khách.", "Công Nghệ Thông Tin", "Phường An Phú Đông thử trước.")

    def test_ten_viet_thuong_canh_vai_tro(self):
        self.che_het(("truong nhom: le thu ha", ["le thu ha"]), ("thanh vien: tran gia bao, vo minh khoi", ["tran gia bao", "vo minh khoi"]), ("our mentor is chan siu kei", ["chan siu kei"]), ("ryan tsang (programmer) fixed it", ["ryan tsang"]),
                     ("written by jasmine yip", ["jasmine yip"]), ("tên em là đỗ minh thư, lớp 10a1", ["đỗ minh thư"]), ("our team leader is tendai moyo", ["tendai moyo"]))
        self.con_nguyen("our designer is very careful and our tester is patient", "our mentor is from hong kong", "nhom truong: chua co", "hoc sinh: dung thu 2 tuan", "written by hand on paper", "ứng dụng giúp chị nghe tin thời tiết")

    def test_dan_toc_va_hat_noi(self):
        self.che_het(("Cảm ơn Y Bhăm Êban đã thu âm.", ["Y Bhăm Êban"]), ("Em H'Lim Niê đọc bài rất nhanh.", ["H'Lim Niê"]), ("Lý A Sáng vẽ bìa.", ["Lý A Sáng"]), ("Lù Thị Mây thử bản đầu.", ["Lù Thị Mây"]),
                     ("Photo by Siti Aminah binti Yusof", ["Siti Aminah binti Yusof"]), ("Tutor: Pieter van der Berg", ["Pieter van der Berg"]))
        self.con_nguyen("H'Mông là tiếng mẹ đẻ của nhiều em.", "Người K'Ho sống ở Lâm Đồng.", "Đại học Y Dược Cần Thơ hỗ trợ.", "Tour de France, Rio de Janeiro and Costa del Sol")

    def test_ho_trung_it_gap_va_viet_cach(self):
        self.che_het(("報告由葛詠詩撰寫。", ["葛詠詩"]), ("出席者：陳大文、簡卓然、練詠琪。", ["簡卓然", "練詠琪"]), ("指導教授為孟憲明博士。", ["孟憲明"]), ("司機盤志強每天接送。", ["盤志強"]), ("梁家輝同埋詠琪去咗旺角訪問。", ["梁家輝", "詠琪"]),
                     ("組長：黃 志 強", ["黃 志 強"]), ("顧問 何 家 欣 女士", ["何 家 欣"]), ("程式：李 嘉欣", ["李 嘉欣"]))
        self.con_nguyen("海洋公園提供場地。", "全校學生參加測試。", "顧客滿意度為 90%。", "畢業後繼續使用。", "全港十八區均可使用。", "設計：平面設計和動畫", "高 低 中 三級", "一 二 三 四")

    def test_ten_trong_duong_dan(self):
        self.che_het(("https://a.example/p?user=wong+ka+yan&x=2", ["wong+ka+yan"]), ("https://a.example/team/tran%20gia%20bao", ["tran%20gia%20bao"]), ("https://a.example/%E9%99%B3%E5%A4%A7%E6%96%87", ["%E9%99%B3"]))
        self.con_nguyen("https://a.example/search?q=reading+support+tools", "https://a.example/tim-kiem?q=ban+do+thanh+pho", "https://github.com/vuonchu/app", "C++ and Python", "tăng 20% so với 15%")

    def test_ngay_sinh_va_dia_chi_nha(self):
        self.che_het(("Ngày sinh: 14/02/2009", ["14/02/2009"]), ("Date of birth: 3rd May 2010", ["3rd May 2010"]), ("出生日期：2009年3月5日", ["2009年3月5日"]), ("Em sinh ngày 7 tháng 9 năm 2011 ở Huế", ["7 tháng 9 năm 2011"]),
                     ("Họ tên | Lớp | Ngày sinh\nTrần Gia Bảo | 10A | 01/02/2010", ["01/02/2010"]), ("Địa chỉ nhà: 25/3 đường Lê Lợi, phường 4, Gò Vấp", ["25/3", "Lê Lợi"]), ("Home address: Flat 7C, 15/F, Tower 2, Sunshine Court, Tai Po", ["7C", "Tower 2"]),
                     ("地址：旺角彌敦道688號12樓", ["688號"]), ("Flat 9A, Block 6, Kwong Ming Court", ["9A"]))
        self.con_nguyen("The project was born in March 2025 after a visit.", "Address: the main problem is noise.", "IP address: 10.0.0.12", "Địa chỉ web: xem trang 3", "Room 301 has 20 seats.", "2026年3月5日完成測試。", "Hạn nộp: 14/02/2027")

    def test_dia_danh(self):
        self.con_nguyen("Ngân hàng Hàng Hải tài trợ máy in.", "Đền Bà Chúa Xứ có loa hướng dẫn.", "The pilot covers Kwai Tsing, Yau Tsim Mong and Central and Western.", "Causeway Bay, Happy Valley and Pok Fu Lam are noisy.")

    def test_cum_viet_hoa_khong_phai_nguoi(self):
        self.con_nguyen("Dự án được thử nghiệm tại Trường Đại học Bách khoa Hồng Kông.", "Kế hoạch Quý 1: hoàn thiện sản phẩm mẫu.", "Doanh thu Quý 3/2027 và Quý IV tăng.", "Mục tiêu số 4 của Liên Hợp Quốc là kim chỉ nam.",
                        "Đối tượng là người cao tuổi ở quận Thâm Thủy Bộ và Quan Đường.", "Thử ở Sa Điền, Loan Tử và Tiêm Sa Chủy.")
        self.che_het(("Bạn Quý phụ trách kỹ thuật trong Quý 2.", ["Bạn Quý phụ"]), ("Trưởng nhóm: Hoàng Đại Tiên Phong", ["Tiên Phong"]), ("Cô Trương Đại Nghĩa dạy Toán.", ["Đại Nghĩa"]))

    def test_tep_60kb_day_ten_van_nhanh(self):
        nhieu = ", ".join(f"{a} {b}{c}" for a in ("Nguyen Van", "Tran Thi", "Le Minh", "Chan Siu", "Wong Ka") for b in ("An", "Binh", "Lan", "Hoa", "Man", "Yan", "Kit") for c in ("", "g", "h", "e", "i", "o", "u", "y", "n", "m")) * 11
        for ten, chu in (("nhiều tên", nhieu), ("đường dẫn", "http://" * 8500), ("một tên lặp", "Nguyen Van An, " * 4000), ("dòng số", "1\n" * 30000), ("ô bảng", "| " * 30000)):
            chu = "\n".join(x for d in ("Team lead: Chan Tai Man\n" + chu).split("\n") for x in ([d[i:i + 1900] for i in range(0, len(d), 1900)] or [""]))
            t = time.process_time()
            k = che_ten.Kho(chu, chu + " ")
            self.assertEqual(k.tra(k.che(chu)), chu, ten)
            self.assertLess(time.process_time() - t, 12, ten)   # máy rảnh khoảng 2 giây; bản cũ hơn 15 giây


class GoiAi(unittest.TestCase):
    def goi(self, noi, noi_dung, tra_loi, tai_cho=False):
        thay = {}

        def gia(*a):
            thay["gui"] = a
            return tra_loi(a) if callable(tra_loi) else tra_loi
        with mock.patch.object(goi_ai, "noi", lambda: noi), mock.patch.object(goi_ai.ai_doc, "goi_gemini", gia), mock.patch.object(goi_ai, "goi_hang", lambda o, *a: gia(*a)), mock.patch.object(goi_ai, "_mac_dinh", lambda: "m"):
            return thay, goi_ai.goi_gemini("Read the pages.", noi_dung, {"type": "object"}, "m")

    def test_ten_khong_roi_khoi_may_va_ve_lai_dung(self):
        trang = json.dumps([{"trang_id": "T1", "noi_dung": "Trưởng nhóm: Nguyễn Phương Thảo\nThành viên: Trần Gia Bảo"}], ensure_ascii=False)
        for noi in ("gemini", "anthropic", "openai"):
            thay, r = self.goi(noi, trang, {"ket_qua": [{"truong": "danh_sach_thanh_vien", "gia_tri": "[person_1]", "trich_nguyen_van": "Trưởng nhóm: [person_1]", "trang_id": "T1"}]})
            gui = " ".join(map(str, thay["gui"]))
            self.assertNotIn("Thảo", gui)
            self.assertNotIn("Gia Bảo", gui)
            self.assertIn("Copy tokens exactly", thay["gui"][0])
            self.assertEqual(json.loads(thay["gui"][1])[0]["trang_id"], "T1")
            self.assertEqual(r["ket_qua"][0]["gia_tri"], "Nguyễn Phương Thảo")
            self.assertEqual(r["ket_qua"][0]["trich_nguyen_van"], "Trưởng nhóm: Nguyễn Phương Thảo")

    def test_ten_o_trang_khong_gui_di(self):
        class So:
            phien_ban_moi_nhat = staticmethod(lambda ma: 1)
            dong = staticmethod(lambda ma, pb: [{"chu": "Team lead: Priya Raman"}, {"chu": "Priya Raman reports 120 users."}])
        thay = {}
        goi = goi_ai.cho_viec(goi_ai.kem_ten(goi_ai.goi_gemini, So, "A"), "doc_ho_so")
        with mock.patch.object(goi_ai, "noi", lambda: "gemini"), mock.patch.object(goi_ai.ai_doc, "goi_gemini", lambda *a: thay.setdefault("gui", a) and {"x": "[person_1]"}):
            r = goi("Read.", "Priya Raman reports 120 users.", {})
        self.assertEqual(thay["gui"][1], "[person_1] reports 120 users.")
        self.assertNotIn("Team lead", " ".join(map(str, thay["gui"])))
        self.assertEqual(r, {"x": "Priya Raman"})
        self.assertIs(goi_ai.kem_ten(gia := lambda *a: None, So, "A"), gia)
        self.assertIsInstance(goi, partial)

    def test_khong_co_ten_thi_gui_y_nguyen(self):
        thay, _ = self.goi("gemini", "Hello", {"reply": "Hi"})
        self.assertEqual(thay["gui"][:2], ("Read the pages.", "Hello"))

    def test_mo_hinh_chay_tren_may_thi_khong_can_che(self):
        thay, _ = self.goi("ollama", "Trưởng nhóm: Nguyễn Phương Thảo", {})
        self.assertIn("Nguyễn Phương Thảo", thay["gui"][1])

    def test_chua_co_khoa_van_dung_cau_tra_loi_da_luu(self):
        with mock.patch.object(goi_ai, "noi", lambda: None), self.assertRaises(LoiAI):
            goi_ai.goi_gemini("x", "Nguyễn Phương Thảo", {})


if __name__ == "__main__":
    unittest.main()
