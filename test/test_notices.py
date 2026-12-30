"""Chạy: python -m unittest test_notices. Quyết định hội đồng và điểm ở đây đều là giả lập."""
import json
import re
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import notice_ledger as so_bao
import build_sample_scores as tao_diem_thu
import letters as thu
from build_sample_pack import doi_khac_nop, quyet_dat
from app import dung_demo, tao_app
from so_cai import LoiSo
from review_ledger import LoiCanDoc
from build_sample_judges import giao_thu

DAY = Path(__file__).parent


class Nen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"
        dung_demo(self.td)
        self.so, self.c = so_bao.SoBao(self.td), TestClient(tao_app(self.td))

    def toi_diem(self, ma="B04"):
        quyet_dat(self.so, ma)
        self.so.duyet_bo(ma, 1, self.so.bo(ma)["bam"], "An")
        giao_thu(self.so, ma)
        self.so.nap_bang("thu.xlsx", tao_diem_thu.tao({ma: tao_diem_thu.DIEM["B04"]}), "Chi", True)

    def quyet(self, ma="B04", ket_qua="duoc_chon", ma_loi=200, **k):
        t = self.so.thong_bao(ma)
        k = {"can_cu_da_xem": t["can_cu"] or "", "quyet_da_xem": t["hoi_dong"] and t["hoi_dong"]["id"], **k}
        r = self.c.post("/api/hoi-dong", json={"ho_so": ma, "phien_ban": 1, "ket_qua": ket_qua, "nguoi": "Chủ tịch thử", "ly_do": "lý do nội bộ XYZ", "nguoi_phu_trach": "Dung", "du_lieu_thu": True,
                                               "phan_hoi": "" if ket_qua == "duoc_chon" else "Đội cần nói rõ cách thử nghiệm.", **k})
        self.assertEqual(r.status_code, ma_loi, r.text)
        return r.json() if ma_loi == 200 else r.json()["detail"]

    def duyet(self, t, ma_loi=200, **k):
        r = self.c.post("/api/duyet-thu", json={"ho_so": t["ho_so"], "hoi_dong": t["hoi_dong"]["id"], "thu_may": t["thu"]["may"], "noi_dung": t["thu"]["may"], "nguoi": "Dung", **k})
        self.assertEqual(r.status_code, ma_loi, r.text)
        return r.json() if ma_loi == 200 else r.json()["detail"]


class HoiDong(Nen):
    def test_chua_co_quyet_dinh_thi_khong_co_thu(self):
        for lam in (lambda: None, lambda: quyet_dat(self.so, "B04")):
            lam()
            t = self.c.get("/api/thong-bao/B04").json()
            self.assertEqual((t["thu"], t["viec"], t["chon_duoc"]), (None, [], []))
            self.quyet(ma_loi=409)
        self.so.duyet_bo("B04", 1, self.so.bo("B04")["bam"], "An")
        self.assertIn("Chưa có điểm gộp", self.quyet(ma_loi=409))

    def test_bat_buoc_ten_ly_do_va_phan_hoi(self):
        self.toi_diem()
        self.assertIn("tên người quyết", self.quyet(ma_loi=409, nguoi=" "))
        self.assertIn("lý do", self.quyet(ma_loi=409, ly_do=""))
        self.assertIn("người phụ trách", self.quyet(ma_loi=409, nguoi_phu_trach=""))
        self.assertIn("phản hồi gửi đội", self.quyet(ket_qua="khong_duoc_chon", ma_loi=409, phan_hoi=""))
        self.assertIn("không hợp với bước", self.quyet(ket_qua="qua_han", ma_loi=409))
        self.assertEqual(self.so.thong_bao("B04")["hoi_dong"], None)

    def test_ho_so_dung_som_van_can_hoi_dong(self):
        self.so.quyet("B02", 1, "An", "khong_dat_hoac_qua_han", "nộp muộn", vi_sao="qua_han")
        self.assertIsNone(self.so.thong_bao("B02")["thu"])
        self.quyet("B02", "khong_dat", 409)
        t = self.quyet("B02", "qua_han", phan_hoi="Hồ sơ nộp sau hạn trong thể lệ.")
        self.assertIn("nộp quá hạn", t["thu"]["may"])

    def test_diem_doi_sau_khi_mo_trang_thi_phai_xem_lai(self):
        self.toi_diem()
        cu = self.so.thong_bao("B04")["can_cu"]
        self.so.nap_bang("moi.xlsx", tao_diem_thu.tao({"B04": [(5, 5, 5, 5), (6, 5, 5, 5), (6, 5, 5, 5)]}), "Chi", True)
        self.assertIn("vừa thay đổi", self.quyet(ma_loi=409, can_cu_da_xem=cu))
        self.assertIsNone(self.so.hoi_dong("B04"))
        self.quyet()

    def test_trang_cu_khong_ghi_de_quyet_dinh_hoi_dong(self):
        self.toi_diem()
        dau = self.quyet(nguoi="Chủ tịch A")["hoi_dong"]["id"]
        for cu in (None, "mã khác"):
            self.assertIn("Chủ tịch A vừa ghi quyết định “Được chọn”", self.quyet(ket_qua="khong_duoc_chon", ma_loi=409, quyet_da_xem=cu))
        self.assertEqual(self.so.hoi_dong("B04")["ket_qua"], "duoc_chon")
        self.quyet(ket_qua="khong_duoc_chon", quyet_da_xem=dau)

    def test_ho_so_doi_thi_khong_sua_duoc_thu_ma_viec_van_con(self):
        """Hồ sơ vừa đổi thì chưa duyệt thư mới được, nhưng thư đã duyệt và việc đang làm không tự biến mất. Quyết định khác mới thay chúng."""
        self.toi_diem()
        cu = self.duyet(self.quyet())
        self.assertEqual(len(self.so.viec_theo_doi()), 5)
        x = self.so.ho_so("B04")["canh_bao"][0]
        self.so.danh_gia("B04", 1, x["id"], "bao_nham", "An")
        t = self.so.thong_bao("B04")
        self.assertEqual((t["hoi_dong"]["con_dung"], t["thu"], t["thu_cu"]["thu"], len(self.so.viec_theo_doi())), (False, None, cu["thu"]["duyet"]["thu"], 5))
        self.assertIn("quyết lại", t["tam_dung"])
        self.duyet(cu, 409)

    def test_doi_khac_nop_trung_email_khong_lam_mat_thu_va_viec(self):
        self.toi_diem()
        self.duyet(self.quyet())
        self.so.sua_viec(self.so.thong_bao("B04")["viec"][3]["id"], "Dung", nguoi_phu_trach="Tú", han="2027-02-20", xong=True)
        truoc = self.so.thong_bao("B04")
        doi_khac_nop(self.td)
        giua = self.so.thong_bao("B04")
        self.assertEqual((giua["thu"], giua["thu_cu"]["id"], giua["viec"]), (None, truoc["thu"]["duyet"]["id"], truoc["viec"]))
        for x in self.so.ho_so("B04")["canh_bao"]:
            if not x["danh_gia"]:
                self.so.danh_gia("B04", 1, x["id"], "bao_nham", "An")
        self.so.quyet("B04", 1, "An", "dat", "không phải cùng đội")
        sau = self.so.thong_bao("B04")
        self.assertEqual((sau["hoi_dong"]["con_dung"], sau["thu"]["duyet"], sau["viec"], sau["tam_dung"]), (True, truoc["thu"]["duyet"], truoc["viec"], None))

    def test_hoi_dong_quyet_lai_nhu_cu_thi_giu_viec_nguoi_da_sua(self):
        self.toi_diem()
        t = self.duyet(self.quyet())
        viec = {v["ma_viec"]: v["id"] for v in t["viec"]}
        self.so.sua_viec(viec["gui_thu"], "Dung", nguoi_phu_trach="Hà", xong=True)
        self.so.sua_viec(viec["ke_hoach"], "Dung", nguoi_phu_trach="Tú", han="2027-02-20", xong=True)
        lay = lambda t: {v["ma_viec"]: (v["nguoi_phu_trach"], v["han"], v["xong"]) for v in t["viec"]}  # noqa: E731
        moi = lay(self.quyet(nguoi_phu_trach="Lan"))
        self.assertEqual((moi["ke_hoach"], moi["gui_thu"][0], moi["gui_thu"][2], moi["xac_nhan"][0]), (("Tú", "2027-02-20", True), "Hà", False, "Lan"))
        self.assertIn("quyết định mới", self.c.post("/api/viec", json={"viec": viec["mo_theo_doi"], "nguoi": "Dung", "xong": True}).json()["detail"])
        self.assertNotIn("Tú", {v[0] for v in lay(self.quyet(ket_qua="khong_duoc_chon")).values()})

    def test_ho_so_khac_co_ten_bat_dau_bang_ngoac(self):
        """Tên dự án của một đội không được làm hỏng thư của đội khác."""
        self.toi_diem()
        t = self.quyet()
        doi_khac_nop(self.td)
        that = self.so._chay
        for ten in ("[Edu] Sao Mai", '"Sao Mai" cho em'):
            with self.subTest(ten):
                self.so._chay = lambda c, lenh, *k: [*that(c, lenh, *k), *([{"ho_so": "K9", "truong": "project_name", "gia_tri": ten}] if "danh_sach_thanh_vien" in lenh else [])]
                self.assertTrue(any("đội khác" in x for x in self.so._soat("B04", t["thu"]["may"] + f"\nHồ sơ {ten} làm tốt hơn.")))


class Thu(Nen):
    def test_ba_loai_thu(self):
        self.toi_diem()
        a = self.quyet()["thu"]
        self.assertEqual(a["loi"], [])
        self.assertIn("đã được chọn", a["may"])
        self.assertIn("nhờ đội làm rõ", a["may"])
        self.assertIn("12 tuần", a["may"])
        b = self.quyet(ket_qua="khong_duoc_chon")["thu"]
        self.assertIn("chưa chọn hồ sơ", b["may"])
        self.assertIn("Đội cần nói rõ cách thử nghiệm.", b["may"])
        for x in (a, b):
            self.assertNotRegex(x["may"], r"XYZ|71[.,]33|Giám khảo|Chủ tịch thử|điểm gộp|B0[1235]")
            self.assertNotIn("—", x["may"])

    def test_chan_lo_diem_giam_khao_va_doi_khac(self):
        self.toi_diem()
        t = self.quyet()
        for them, cho in (("Giám khảo thử 2 chưa đồng ý.", "tên giám khảo"), ("Một giám khảo cho rằng bảng kinh phí sai.", "từng giám khảo"), ("Đội được 61 điểm.", "điểm hoặc thứ hạng"), ("Đội đạt 71,33.", "có điểm “71,33”"),
                          ("Tiêu chí 3 được 11/25.", "điểm hoặc thứ hạng"), ("Đội xếp hạng nhì.", "điểm hoặc thứ hạng"), ("Đội Vườn Chữ làm tốt hơn.", "đội khác"), ("Xem thêm hồ sơ B01.", "đội khác"),
                          ("Đội sẽ được giải ngân trong tháng 1.", "hứa kết quả")):
            with self.subTest(them):
                self.assertIn(cho, self.duyet(t, 409, noi_dung=t["thu"]["may"] + "\n" + them))
                self.assertIn(cho, self.quyet(ket_qua="khong_duoc_chon", ma_loi=409, phan_hoi=them))
        self.assertIsNone(self.so.thong_bao("B04")["thu"]["duyet"])

    def test_chan_ca_khi_viet_kieu_khac(self):
        """Các câu lọt trong lần thử trước: số tròn, thứ hạng bằng chữ, không dấu, lý do nội bộ chép nguyên."""
        self.toi_diem()
        t = self.quyet(ket_qua="khong_duoc_chon", ly_do="Đội này cần theo sát hơn các đội còn lại, chưa vội chọn")
        with self.so._mo() as c:
            phieu = json.loads(self.so._chay(c, "SELECT diem FROM phieu_cham LIMIT 1")[0]["diem"])
        for them, cho in ((f"Điểm của đội là {sum(phieu)}.", "điểm hoặc thứ hạng"), (f"Tiêu chí 1 được {phieu[0]}.", "điểm hoặc thứ hạng"), ("Điểm của đội là 77, đứng thứ 3", "“77”"), ("Đội xếp thứ 3 trong vòng này.", "thứ hạng"),
                          ("Đội được 75 trên 100.", "“75 trên 100”"), ("Diem cua doi la 82", "“82”"), ("Doi dung thu 3", "thứ hạng"), ("Đội đứng cuối bảng.", "thứ hạng"), ("Đội được bảy mươi điểm.", "điểm hoặc"),
                          ("Giam khao thu 1 chấm cao nhất.", "tên giám khảo"), ("GIÁM  KHẢO THỬ 2 khen đội.", "tên giám khảo"), ("Đội Vuon Chu làm tốt hơn.", "đội khác"), ("Xem b01.", "đội khác"),
                          ("Đội này cần theo sát hơn các đội còn lại.", "lý do nội bộ"), ("Hội đồng thấy doi nay can theo sat hon cac doi khac.", "lý do nội bộ"), ("Đội chac chan duoc nhận vòng sau.", "hứa kết quả")):
            with self.subTest(them):
                self.assertIn(cho, self.duyet(t, 409, noi_dung=t["thu"]["may"] + "\n" + them))
        self.assertIn("lý do nội bộ", self.quyet(ket_qua="khong_duoc_chon", ma_loi=409, ly_do="Nhóm quá yếu, khó theo tới cuối", phan_hoi="Nhóm quá yếu, khó theo tới cuối."))

    def test_thu_yeu_cau_bo_sung_cung_bi_soat(self):
        self.toi_diem()
        h = self.so.ho_so("B03")
        for x in h["canh_bao"]:
            h = self.so.danh_gia("B03", 1, x["id"], "hoi_doi", "An")
        gui = lambda chu: self.so.quyet("B03", 1, "An", "yeu_cau_bo_sung", "thiếu", thu_may=h["thu"], thu_duyet=chu)  # noqa: E731
        for them, cho in (("Đội được 71,33 điểm, xếp hạng 5.", "điểm hoặc thứ hạng"), ("Giám khảo thử 2 chấm thấp nhất.", "tên giám khảo"), ("Hồ sơ B02 làm tốt hơn các bạn.", "đội khác")):
            with self.assertRaisesRegex(LoiSo, cho):
                gui(h["thu"] + "\n" + them)
        self.assertEqual(self.so.ho_so("B03")["quyet_dinh"], [])   # bị chặn thì không để lại quyết định dở dang
        gui = lambda chu, da_doc=(): self.so.quyet("B03", 1, "An", "yeu_cau_bo_sung", "thiếu", thu_may=h["thu"], thu_duyet=chu, da_doc=da_doc)  # noqa: E731
        with self.assertRaises(LoiCanDoc) as e:
            gui(h["thu"] + "\nCảm ơn đội.")
        self.assertEqual((e.exception.cau, self.so.ho_so("B03")["quyet_dinh"]), (["Cảm ơn đội."], []))
        self.assertEqual(gui(h["thu"] + "\nCảm ơn đội.", ["Cảm ơn đội."])["trang_thai"], "yeu_cau_bo_sung")

    def test_thu_bo_sung_may_soan_thi_khong_hoi_con_loi_nguoi_them_thi_hoi(self):
        self.toi_diem()
        for ma, them in (("B03", False), ("B05", True)):
            h = self.so.ho_so(ma)
            for x in h["canh_bao"]:
                h = self.so.danh_gia(ma, 1, x["id"], "hoi_doi", "An")
            if them:
                h = self.so.them_loi(ma, 1, h["tep"][0]["ten"], 1, "Phần này viết giống một đội khác", "hoi_doi", "An")
            gui = lambda da_doc=(): self.so.quyet(ma, 1, "An", "yeu_cau_bo_sung", "thiếu", thu_may=h["thu"], thu_duyet=h["thu"], da_doc=da_doc)  # noqa: B023,E731
            if them:
                with self.assertRaises(LoiCanDoc) as e:
                    gui()
                self.assertTrue(all("giống một đội khác" in x or "Nhờ đội làm rõ giúp" in x for x in e.exception.cau), e.exception.cau)
                gui(e.exception.cau)
            else:
                gui()
            self.assertEqual(self.so.ho_so(ma)["trang_thai"], "yeu_cau_bo_sung")

    TC = ["Đổi mới công nghệ và an toàn", "Chức năng và trải nghiệm", "Phù hợp bối cảnh"]

    def xet(self, chu, **k):
        chan, nghi = thu.xet(chu, ["Giám khảo thử 1", "PGS.TS Nguyễn Văn Nam"], ["Vườn Chữ", "B01", "Trần Trọng"], [71.33], [22.0, 18.0, 17.33], [], ["Tiếng Quê", "B04"], self.TC, **k)
        return chan, list(nghi)

    def test_ten_doi_khac_trung_chu_thuong_thi_khong_chan(self):
        """Đội khác đặt tên “2027”, “Đội”, “AI” hay “Hội đồng” không được làm kẹt thư của mọi đội."""
        khac, chung = ["2027", "Đội", "AI", "Hội đồng", "Lớp học vui", "Tran Trong", "a@x.vn"], so_bao._chu_chung()
        xet = lambda chu, **k: thu.xet(chu, [], khac, [], chung=chung, **k)  # noqa: E731
        for chu in ("Kính gửi đội Sao Mai,\nHạn trả lời là 5/1/2027.\nĐội cần nói rõ phần AI.\nHội đồng thấy phần kinh phí chưa rõ.\nTrân trọng,\nBan tổ chức", "Năm 2027 đội nên thử ở hai trường."):
            self.assertEqual(xet(chu), ([], {}), chu)
        for chu in ("Đội 2027 làm tốt hơn.", "Dự án AI đã được nhận.", "Một lớp học vui thì nên có trò chơi.", "Hồ sơ “Hội đồng” nộp trước."):
            chan, nghi = xet(chu)
            self.assertEqual((chan, list(nghi)), ([], [chu]), chu)
        self.assertEqual(xet("Đội Lớp Học Vui làm tốt hơn.")[0], ["có thông tin của đội khác “Lớp học vui”"])
        self.assertEqual(xet("Hỏi thêm a@x.vn")[0], ["có thông tin của đội khác “a@x.vn”"])
        # Tên có trong hồ sơ của chính đội, hoặc đội kia đã đổi tên ở bản sau: hỏi chứ không chặn.
        for k in ({"cua_minh": "Bài hát Lớp Học Vui ở trang 3"}, {"cu": {"Lớp học vui"}}):
            chan, nghi = xet("Đội Lớp Học Vui làm tốt hơn.", **k)
            self.assertEqual((chan, len(nghi)), ([], 1), k)

    def test_ten_chu_trung_viet_lien_trong_cau(self):
        """Chữ Trung không có khoảng trắng quanh tên, nên tên giám khảo và đội khác nằm giữa câu vẫn phải bắt được."""
        for thu_ in ("評審方海晴博士認為方案清晰。", "Giám khảo 方海晴 đánh giá phần kỹ thuật."):
            self.assertIn("có tên giám khảo “方海晴博士（香港大學）”", thu.xet(thu_, ["方海晴博士（香港大學）"], [], [])[0], thu_)
        chac, ngo = thu.xet("貴隊與海韵學堂相比仍有不足。", [], ["海韻學堂"], [])
        self.assertEqual((chac, len(ngo)), ([], 1))
        self.assertEqual(thu.xet("多謝貴隊參加。", ["方海晴博士"], ["海韻學堂"], []), ([], {}))

    def test_ten_giam_khao_ghi_kem_don_vi(self):
        ds = ["Đại học Huế, Vũ Kim Oanh", "PGS.TS. Lê Thị Hoa", "TS. Nguyễn Văn Nam", "Phan Anh", "T.S. Võ Hữu Phước"]
        for chu, chan, hoi in (("Nhờ đội gửi thư xác nhận của Đại học Huế.", 0, 1), ("Vũ Kim Oanh muốn đội làm lại phần kinh phí.", 0, 1), ("Cô Lê Thị Hoa rất thích phần thu âm.", 1, 1), ("Cô Lê Hoa rất thích phần thu âm.", 0, 1),
                               ("Thầy Nguyễn Nam nhận xét kế hoạch chưa rõ.", 0, 1), ("Thầy Võ Hữu Phước nhận xét phần thu âm tốt.", 1, 1), ("Phụ huynh phản ánh ứng dụng hay bị treo.", 0, 0), ("Hình minh họa ở miền Nam chưa rõ.", 0, 0)):
            loi, nghi = thu.xet(chu, ds, [], [], chung=so_bao._chu_chung())
            self.assertEqual((bool(loi), bool(loi or nghi)), (bool(chan), bool(hoi)), (chu, loi, nghi))

    def test_moi_cau_ngoai_mau_deu_phai_co_nguoi_doc(self):
        """10 trên 12 câu lộ của lần thử trước không khớp mẫu nào. Giờ câu nào không phải của thư mẫu thì người duyệt phải đọc và xác nhận."""
        self.toi_diem()
        t = self.quyet()
        self.duyet(t)   # thư máy soạn nguyên bản thì duyệt được ngay
        t = self.quyet(nguoi="Chủ tịch B")
        lo = ["Đội là hồ sơ dự bị số 1 của vòng này.", "Đội là hồ sơ về nhì của vòng này.", "Điểm của đội là bảy mốt.", "Đội bạn cùng bảng đã có hợp đồng với Sở nên được ưu tiên.", "Hội đồng không thống nhất được về phần bối cảnh.", "Có phiếu chỉ cho 11 ở phần Phù hợp bối cảnh."]
        gui = lambda chu, **k: self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": t["thu"]["may"], "noi_dung": chu, "nguoi": "Dung", **k})  # noqa: E731
        for x in lo:
            d = gui(t["thu"]["may"].replace("Trân trọng", x + "\n\nTrân trọng"))
            self.assertEqual(d.status_code, 409, x)
            self.assertTrue(x in (d.json()["can_doc"] or []) or "Chưa duyệt được" in d.json()["detail"], (x, d.json()))
        # Câu đã duyệt trong bản trước của chính thư này thì không hỏi lại, câu mới thì hỏi.
        chu = t["thu"]["may"] + "\nCảm ơn đội."
        d = gui(chu, da_doc=["Cảm ơn đội."]).json()["thu"]["duyet"]
        self.assertEqual(gui(chu + "\nHẹn gặp đội.", duyet_da_xem=d["id"]).json()["can_doc"], ["Hẹn gặp đội."])
        # Đổi thứ tự và đánh lại số các câu của máy thì vẫn là câu của máy.
        self.assertEqual(thu.ngoai_mau("2. Câu A.\n- Câu B. Câu C.", "1. Câu A.\n2. Câu B."), ["Câu C."])
        self.assertEqual(thu.ngoai_mau("71. Câu A.", "1. Câu A."), ["71. Câu A."])

    def test_chan_cau_thuong_van_lo_diem(self):
        """Các câu lọt trong lần thử thứ hai, và vài cách nói gần giống."""
        for chu in ("Đổi mới công nghệ và an toàn: 22\nChức năng và trải nghiệm: 18\nPhù hợp bối cảnh: 17,33", "Đổi mới: 22\nTrải nghiệm: 18", "Phần chức năng và trải nghiệm được 18.", "Đội được 71đ.", "Tổng của đội là 71, mức chọn là 80.",
                    "Kết quả của đội là 71,3.", "Đội đạt 7,1/10.", "Đội được 71 trên 100.", "Đội nằm trong tốp 10.", "Đội xếp 8/12 hồ sơ.", "Có 4 hồ sơ được đánh giá cao hơn hồ sơ của đội.", "Hồ sơ của đội kém 3 đội khác.", "Đội ở nhóm giữa bảng.",
                    "Đội thiếu 5 điểm nữa là được chọn.", "2/3 giám khảo không đồng ý với phần doanh thu.", "Một thành viên hội đồng chưa đồng ý.", "Đa số giám khảo thích ý tưởng.", "Đội đạt bảy mốt điểm.",
                    "Thầy Nguyễn Văn Nam cho rằng phần doanh thu chưa rõ.", "nguyen van nam chưa đồng ý."):
            self.assertTrue(self.xet(chu)[0], chu)

    def test_cau_con_ngo_thi_hoi_chu_khong_im_lang(self):
        """Lời viết tự do thì không mẫu nào bắt hết. Không chắc thì hỏi người duyệt, không chặn hẳn và không cho qua."""
        for chu in ("Đội suýt được chọn.", "Đội đứng ngay sau nhóm được chọn.", "Hồ sơ ở mức trung bình so với các hồ sơ khác.", "Thầy Nam chưa đồng ý.", "Đội đạt 71%.", "Người chấm thứ hai cho thấp.",
                    "18/20 hộp cảm biến đã chạy ổn định.", "Nhờ đội lắp thêm 15 điểm đo không khí.", "Đội cho biết lớp nào sẽ được chọn để thử nghiệm."):
            self.assertEqual(self.xet("Chào đội.\n" + chu + " Cảm ơn đội."), ([], [chu]), chu)
        for chu in ("Cột thứ 3 trong bảng kinh phí chưa có đơn vị.", "Kế hoạch dùng trong năm học 2024/25 cần cập nhật.", "Tổng kinh phí 71 triệu đồng cần tách theo khoản.", "Đơn giá 71.000đ một tháng.", "Độ chính xác đạt 71% ở slide 5.",
                    "Dòng tổng ở cuối bảng kinh phí chưa khớp.", "Nửa đầu năm 2027 đội nên thử ở hai trường.", "Trân trọng,\nBan tổ chức", "Đội có 14 thành viên.", "Hội đồng thấy phần kinh phí chưa rõ."):
            self.assertEqual(self.xet(chu), ([], []), chu)

    def test_nguoi_duyet_xac_nhan_tung_cau_con_ngo(self):
        self.toi_diem()
        t = self.quyet(ket_qua="khong_duoc_chon")
        self.assertEqual(self.so._xet("B04", t["thu"]["may"]), ([], {}))   # thư máy soạn thì không có gì đáng ngờ
        # Câu đáng ngờ đứng trước và có lý do, rồi tới lời của hội đồng.
        chu, cau = t["thu"]["may"] + "\n18/20 hộp cảm biến đã chạy ổn định. Đội suýt được chọn.", ["18/20 hộp cảm biến đã chạy ổn định.", "Đội suýt được chọn.", "Đội cần nói rõ cách thử nghiệm."]
        gui = lambda **k: self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": t["thu"]["may"], "noi_dung": chu, "nguoi": "Dung", **k})  # noqa: E731
        self.assertEqual((gui().status_code, gui().json()["can_doc"], gui(da_doc=cau[:1]).json()["can_doc"]), (409, cau, cau[1:]))
        self.assertEqual(set(gui().json()["vi_sao"]), set(cau[:2]))
        self.assertIsNone(self.so.thong_bao("B04")["thu"]["duyet"])
        d = gui(da_doc=cau).json()["thu"]["duyet"]["id"]
        chu += " Đội được 71 điểm."
        self.assertIn("điểm hoặc thứ hạng", gui(da_doc=[*cau, "Đội được 71 điểm."], duyet_da_xem=d).json()["detail"])   # chắc chắn là điểm thì xác nhận cũng không qua

    def test_ten_doi_trung_chu_voi_ho_so_khac(self):
        """Đội khác đặt tên, mã hay email trùng thì thư của đội này không bị chặn vì chính tên của mình."""
        self.assertEqual(thu.soat("Kính gửi đội Tiếng Quê, hồ sơ B04, a@x.vn", [], ["TIẾNG QUÊ", "a@x.vn"], [], cua_doi=["Tiếng Quê", "B04", "a@x.vn"]), [])
        self.assertIn("đội khác", thu.soat("Đội Tiếng Quê kém đội Vườn Chữ", [], ["TIẾNG QUÊ", "Vườn Chữ"], [], cua_doi=["Tiếng Quê"])[0])

    def test_khong_chan_nham_chu_thuong(self):
        for chu in ("Kết quả tăng 9,5 điểm phần trăm ở 30 điểm lấy mẫu.", "Đã có 20/25 lớp dùng, 75 trên 100 học sinh hài lòng.", "Nhờ đội làm rõ 3 điểm sau:\n1. Kinh phí\n2. Số lớp", "Đội cho dùng thử 3 lớp ở Huế.",
                    "Hội đồng quan tâm điểm mạnh là 71 lớp đã dùng.", "Cuộc họp thứ 3 tuần sau.", "Hãy xếp thứ tự ưu tiên các trường.", "Người đứng đầu nhóm cần nêu vai trò.", "Kinh phí 61 triệu đồng, xem trang 61.","Nhờ đội làm rõ 3 điểm cần sửa, hạn 25/12/2026.", "Đội có 11 điểm trường ở hai huyện.", "Thử nghiệm 12 tuần, 690 người, 39.000 đồng.", "Điểm đội cần nói rõ là bảng kinh phí."):
            self.assertEqual(thu.soat(chu, ["Giám khảo thử 1"], ["Vườn Chữ", "B01"], [71.33, 61.0]), [], chu)

    def test_xoa_cau_bao_ket_qua_hay_han_thi_hoi(self):
        self.toi_diem()
        t = self.quyet()
        may = t["thu"]["may"]
        chinh = thu.cau_chinh(may)
        self.assertTrue(any("được chọn" in c for c in chinh), chinh)
        for c in chinh:
            r = self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": may, "noi_dung": may.replace(c, ""), "nguoi": "Dung"})
            self.assertEqual((r.status_code, "đã bị xóa" in r.text), (409, True), c)
        self.duyet(t)   # để nguyên thì không hỏi gì

    def test_xoa_phan_hoi_hoi_dong_thi_hoi_o_ca_ba_tieng(self):
        self.toi_diem()
        t = self.quyet(ket_qua="khong_duoc_chon", phan_hoi="Đội cần nói rõ cách thử nghiệm. Nên thêm số lớp đã dùng.")
        for tieng in ("vi", "en", "zh"):
            may = t["thu"]["cac"][tieng]["may"]
            loi = "Đội cần nói rõ cách thử nghiệm. Nên thêm số lớp đã dùng."
            self.assertIn(loi, may)
            gui = lambda chu, doc=(): self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": may, "noi_dung": chu, "nguoi": "Dung", "da_doc": list(doc)})  # noqa: B023,E731
            r = gui(may.replace(loi, ""))
            self.assertEqual((r.status_code, "đã bị xóa" in r.text, loi in r.json()["can_doc"]), (409, True, True), (tieng, r.text))
            with self.assertRaises(LoiCanDoc) as e:   # xóa một nửa cũng hỏi
                self.so._soat_het("B04", may.replace(" Nên thêm số lớp đã dùng.", ""), may.replace(loi, ""), (), tieng=tieng, goc=may)
            self.assertIn("Nên thêm số lớp đã dùng.", e.exception.cau)
        # Đọc lại rồi xác nhận thì duyệt được.
        may = t["thu"]["cac"]["vi"]["may"]
        gui = lambda doc: self.c.post("/api/duyet-thu", json={"ho_so": "B04", "hoi_dong": t["hoi_dong"]["id"], "thu_may": may, "noi_dung": may.replace(loi, ""), "nguoi": "Dung", "da_doc": doc})  # noqa: E731
        self.assertEqual(gui(gui([]).json()["can_doc"]).status_code, 200)

    def test_xoa_dong_so_lech_khoi_thu_bo_sung_thi_hoi_o_ca_ba_tieng(self):
        h = self.c.get("/api/ho-so/B05").json()
        for x in h["canh_bao"]:
            self.so.danh_gia("B05", 1, x["id"], "hoi_doi", "An")
        h = self.c.get("/api/ho-so/B05").json()
        gui = lambda may, chu, doc=(): self.c.post("/api/quyet-dinh", json={"ho_so": "B05", "phien_ban": 1, "dau": h["dau"], "nguoi": "An", "huong": "yeu_cau_bo_sung", "ly_do": "cần làm rõ", "thu_may": may, "thu_duyet": chu, "da_doc": list(doc)})  # noqa: E731
        for tieng in ("vi", "en", "zh"):
            may = h["thu_cac"][tieng]
            muc = [d for d in may.split("\n") if re.match(r"\d+[.)] ", d)]
            self.assertGreater(len(muc), 1, may)
            for d in muc:
                r = gui(may, may.replace(d + "\n", ""))
                self.assertEqual((r.status_code, "đã bị xóa" in r.text, len(r.json()["can_doc"] or ())), (409, True, 1), (tieng, d, r.text))
            # Đánh lại số hay đổi thứ tự thì không phải là xóa. Sửa mục 2 rồi xóa mục 1 thì vẫn thấy mục 1 bị xóa.
            self.assertEqual(thu.bi_xoa(may, may.replace(muc[0], "9. " + muc[0].split(" ", 1)[1]), may, tieng), [])
            sua = may.replace(muc[0] + "\n", "").replace(muc[1], muc[1] + " OK")
            self.assertEqual(len(thu.bi_xoa(may, sua, may, tieng)), 1, (tieng, sua))
        bo = may.replace(muc[0] + "\n", "")
        self.assertEqual(gui(may, bo, gui(may, bo).json()["can_doc"]).status_code, 200)

    def test_duyet_tung_thu_va_luu_ca_hai_ban(self):
        self.toi_diem()
        t = self.quyet()
        self.assertIn("tên người duyệt", self.duyet(t, 409, nguoi=""))
        self.assertIn("vừa thay đổi", self.duyet(t, 409, thu_may="khác"))
        self.duyet(t, noi_dung=t["thu"]["may"] + "\nCảm ơn đội.", da_doc=["Cảm ơn đội."])
        d = self.so.thong_bao("B04")["thu"]["duyet"]
        self.assertEqual((d["nguoi"], d["thu_may"], d["thu"]), ("Dung", t["thu"]["may"], t["thu"]["may"] + "\nCảm ơn đội."))
        self.assertIsNone(self.quyet(ket_qua="khong_duoc_chon")["thu"]["duyet"])  # quyết định mới thì thư cũ không còn được tính

    def test_trang_cu_khong_ghi_de_thu_da_duyet(self):
        self.toi_diem()
        t = self.quyet()
        may = t["thu"]["may"]
        hoa = self.duyet(t, nguoi="Hoa", noi_dung=may + "\nChúc đội mạnh khỏe.", da_doc=["Chúc đội mạnh khỏe."])["thu"]["duyet"]
        self.assertIn("Hoa vừa duyệt một bản khác của thư này", self.duyet(t, 409, nguoi="Tú"))
        self.assertEqual(self.so.thong_bao("B04")["thu"]["duyet"], hoa)
        self.assertEqual(self.duyet(t, nguoi="Tú", duyet_da_xem=hoa["id"])["thu"]["duyet"]["nguoi"], "Tú")
        self.quyet(nguoi="Chủ tịch B")
        self.assertIn("Chủ tịch B vừa ghi quyết định mới", self.duyet(t, 409))

    def test_the_le_cam_gui_ly_do(self):
        self.assertFalse(so_bao._cau_hinh()["hkust"]["gui_phan_hoi"])
        chu = thu.soan("khong_duoc_chon", "K1", "Đội K", "TSSSU-O", None, [], date(2027, 1, 5))
        self.assertNotIn("Phản hồi", chu)

    def test_khong_co_duong_gui_thu(self):
        nguon = "".join((duong_dan.THONG_BAO / f).read_text(encoding="utf-8") for f in ("notice_ledger.py", "letters.py")) + (duong_dan.MAY_CHU / "app.py").read_text(encoding="utf-8")
        self.assertNotRegex(nguon, r"smtplib|sendmail|requests\.|httpx|urllib")
        self.assertFalse([r.path for r in self.c.app.routes if re.search(r"gui|send|mail", r.path)])
        # Nút mở Gmail chỉ cần địa chỉ đội đã nộp và một tiêu đề không nói đậu hay trượt. Hồ sơ do người tải lên thì không có địa chỉ.
        self.toi_diem()
        self.assertIsNone(self.quyet(ket_qua="khong_duoc_chon")["thu"]["toi"])
        for gui in ("Đội cũ <cu@vi-du.example>", "Tiếng Quê <Doi@vi-du.example>"):
            self.so.ghi_nguon_nop("B04", 1, "hop_nhan", {"thu": {"gui": gui}})
        self.so.ghi_nguon_nop("B01", 1, "hop_nhan", {"thu": {"gui": "khac@vi-du.example"}})
        t = self.c.get("/api/thong-bao/B04").json()["thu"]
        self.assertEqual((t["toi"], t["tieu_de"]), ("doi@vi-du.example", "Hong Kong AI Agents Challenge: kết quả hồ sơ B04"))
        self.assertEqual({x: self.so.thong_bao("B04", x)["thu"]["tieu_de"].count("B04") for x in thu.TIEU_DE}, {"vi": 1, "en": 1, "zh": 1})


class Viec(Nen):
    def test_viec_co_nguoi_va_han(self):
        self.toi_diem()
        t = self.quyet()
        self.assertEqual([v["ma_viec"] for v in t["viec"]], ["gui_thu", "xac_nhan", "lam_ro", "ke_hoach", "mo_theo_doi"])
        self.assertEqual({v["nguoi_phu_trach"] for v in t["viec"]}, {"Dung"})
        self.assertEqual(t["viec"][0]["han"], (date.today() + timedelta(days=2)).isoformat())

    def test_sua_viec_va_theo_doi(self):
        self.toi_diem()
        v = self.quyet()["viec"][0]
        gui = lambda ma_loi=200, **k: (r := self.c.post("/api/viec", json={"nguoi": "Dung", **k}), self.assertEqual(r.status_code, ma_loi, r.text), r.json())[2]  # noqa: E731
        self.assertIn("chưa được duyệt", gui(409, viec=v["id"], xong=True)["detail"])
        t = gui(viec=v["id"], nguoi_phu_trach="Hà", han="2026-01-02")
        moi = next(x for x in t["viec"] if x["ma_viec"] == "gui_thu")
        self.assertEqual((moi["nguoi_phu_trach"], moi["han"], moi["tre"]), ("Hà", "2026-01-02", True))
        self.assertEqual(self.c.get("/api/viec").json()[0]["id"], moi["id"])
        self.assertIn("vừa được người khác", gui(409, viec=v["id"], han="2026-01-03")["detail"])
        self.assertIn("một ngày", gui(409, viec=moi["id"], han="mai")["detail"])
        self.duyet(t)
        t = gui(viec=moi["id"], xong=True)
        self.assertEqual(len(self.so.viec_theo_doi()), 4)
        # Duyệt lại y nguyên thì vẫn là đã gửi. Duyệt một bản khác thì bản đó chưa ai gửi, người và hạn giữ như cũ.
        xem = {"duyet_da_xem": t["thu"]["duyet"]["id"]}
        gui_thu = lambda t: next((x["xong"], x["nguoi_phu_trach"], x["han"]) for x in t["viec"] if x["ma_viec"] == "gui_thu")  # noqa: E731
        self.assertEqual(gui_thu(self.duyet(t, **xem)), (True, "Hà", "2026-01-02"))
        self.assertEqual(gui_thu(self.duyet(t, noi_dung=t["thu"]["may"] + "\nCảm ơn đội.", da_doc=["Cảm ơn đội."], **xem)), (False, "Hà", "2026-01-02"))

    def test_so_chi_them(self):
        self.toi_diem()
        self.duyet(self.quyet())
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        for b in so_bao.BANG:
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}", f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError, msg=lenh):
                    c.execute(lenh)

    def test_thong_bao_khong_mang_ten_giam_khao(self):
        self.toi_diem()
        self.assertNotIn("Giám khảo thử", json.dumps(self.quyet(), ensure_ascii=False))
        with self.assertRaises(LoiSo):
            self.so.thong_bao("X9")


if __name__ == "__main__":
    unittest.main()
