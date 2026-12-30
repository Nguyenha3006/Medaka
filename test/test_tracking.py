"""Chạy: python -m unittest test_tracking. Ba dự án ở đây là dữ liệu giả."""
import base64
import io
import json
import re
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh
import tracking_ledger as so_theo_doi
import intake as nhan
import letters as thu
import build_sample_scores as tao_diem_thu
import tracking_checks as tinh
from management_report import lap
from check_pack import kiem_pdf
from build_sample_pack import quyet_dat
from build_pack import in_pdf
from app import dung_demo, tao_app
from so_cai import LoiSo
from build_sample_reports import DU_AN, KY, NGAY_XET, TR, mau_trong, tao
from build_sample_judges import giao_thu

DAY = Path(__file__).parent


def chon(so, ma):
    """Giả lập mọi bước trước để hồ sơ được chọn."""
    quyet_dat(so, ma)
    so.duyet_bo(ma, 1, so.bo(ma)["bam"], "An")
    giao_thu(so, ma)
    so.nap_bang("thu.xlsx", tao_diem_thu.tao({ma: tao_diem_thu.DIEM["B03"]}), "Chi", True)
    so.ghi_hoi_dong(ma, 1, "duoc_chon", "Chủ tịch thử", "chạy thử", "Dung")


def ai_gia(loi_dan, noi_dung, khuon):
    """AI giả cho phần đọc báo cáo: chép đúng câu có trong tệp, thêm một câu bịa để thử phần kiểm. Nhánh 1 thì không thấy gì."""
    if not loi_dan.startswith("You read a progress report"):
        return {"ket_qua": []} if "ket_qua" in khuon["properties"] else {}
    d = json.loads(noi_dung)
    tim = lambda chu: next(((t["trang_id"], chu) for t in d["trang"] if chu in t["noi_dung"]), None)  # noqa: E731
    chua = tim("Bản cho trường học chưa ra mắt, mới chạy thử nội bộ và còn lỗi khi nhiều học sinh dùng cùng lúc.")
    kho = tim("Khó khăn: phần thu âm tốn hơn dự tính vì phải thu lại ở ba xã.")
    return {"cot_moc": [{"ma": "M1", "tinh_trang": "chua_xong", "trich": "Câu này không có trong báo cáo nào.", "trang_id": "T1"}] + ([{"ma": "M2", "tinh_trang": "chua_xong", "trich": chua[1], "trang_id": chua[0]}] if chua else []),
            "kho_khan": [{"trich": kho[1], "trang_id": kho[0]}] if kho else []}


class Nen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(t.cleanup)
        cls.td = Path(t.name) / "so"
        dung_demo(cls.td)
        cls.so, cls.c = so_theo_doi.SoTheoDoi(cls.td), TestClient(tao_app(cls.td, ai_gia))
        cls.so.duyet_luat(cls.so.luat()["bam"], "Trưởng ban thử")
        for ma in DU_AN:
            chon(cls.so, ma)

    def nap(self, ma, tep=None, ngay=NGAY_XET):
        return self.so.nap_theo_doi(ma, list((tep or tao(ma)).items()), "Dung", ngay.isoformat(), True)

    def loai(self, ma, muc="can_xu_ly", **k):
        return [(x["loai"], x["noi_dung"]) for x in self.nap(ma, **k)["ket_qua"]["canh_bao"] if x["muc"] == muc]


class BaDuAn(Nen):
    def test_dung_tien_do_thi_khong_co_canh_bao(self):
        k = self.nap("B02")["ket_qua"]
        self.assertEqual(k["canh_bao"], [])
        self.assertEqual([x["noi_dung"] for x in k["sap_toi"]], ["Mốc Mở rộng thêm lớp, hạn 25/9/2027"])
        self.assertEqual(k["so"], {"moc_xong": 2, "moc": 3, "bao_cao_nop": 2, "bao_cao_den_han": 2, "ngan_sach": 298.5 * TR, "da_chuyen": 240 * TR, "da_chi": 195 * TR,
                                   "chua_ro": dict.fromkeys(("moc_xong", "bao_cao_nop", "ngan_sach", "da_chuyen", "da_chi"), 0)})

    def test_tre_moc(self):
        self.assertEqual(self.loai("B03"), [("tre_moc", "Mốc Phát hành rộng rãi trễ 15 ngày, hạn 31/8/2027"), ("thieu_bao_cao", "Báo cáo quý 2/2027 chưa nộp, quá hạn 67 ngày"),
                                            ("thieu_chung_tu", "Khoản chi 45 triệu đồng cho Phần mềm chưa có chứng từ")])
        self.assertIn("chưa xong", self.nap("B03")["ket_qua"]["cho_quyet"][0]["noi_dung"])

    def test_chi_vuot_va_khac_ho_so_goc(self):
        ra = dict((n, k) for k, n in self.loai("B04"))
        self.assertEqual(ra["Thu âm đã chi 265 triệu đồng, ngân sách 200 triệu đồng, vượt 65 triệu đồng"], "chi_vuot")
        self.assertEqual(ra["Tổng đã chi 505 triệu đồng, nhiều hơn số đã nhận 480 triệu đồng, chênh 25 triệu đồng"], "chi_vuot")
        self.assertEqual(ra["Doanh thu một năm đang ghi 500 triệu đồng, hồ sơ gốc ghi 420 triệu đồng"], "khac_cam_ket")
        self.assertEqual(len(ra), 4)
        luu = self.loai("B04", "luu_y")
        self.assertTrue(luu and all("tháng 6/2027 và tháng 4/2027" in n for _, n in luu))  # hồ sơ gốc ghi hai số thì nêu cả hai

    def test_moi_canh_bao_deu_co_nguon_dung_dong(self):
        from io import BytesIO

        from openpyxl import load_workbook
        for ma in DU_AN:
            wb = load_workbook(BytesIO(tao(ma)["theo-doi.xlsx"]))
            for x in self.nap(ma)["ket_qua"]["canh_bao"]:
                self.assertTrue(x["nguon"], x)
                for n in x["nguon"]:
                    m = re.fullmatch(r"theo-doi\.xlsx, trang (.+), dòng (\d+)(?: đến \d+)?", n["noi"])
                    self.assertTrue(m or re.fullmatch(r"(slide\.pptx|thuyet-minh\.pdf) trang \d+", n["noi"]), n)
                    if m:
                        self.assertIsNotNone(wb[m[1]].cell(int(m[2]), 1).value)
                    else:
                        self.assertTrue(n["trich"])


class QuyTac(Nen):
    def sua(self, ma, sua, **k):
        return [n for _, n in self.loai(ma, tep=tao(ma, sua), **k)]

    def test_o_khong_doc_duoc_thi_noi_ra(self):
        def hong(wb):
            wb["Chi tiêu"]["C2"] = "95 triệu"
            wb["Cột mốc"]["C4"] = "cuối tháng"
        ra = self.sua("B02", hong)
        self.assertTrue(any("“95 triệu”" in x for x in ra) and any("“cuối tháng”" in x for x in ra), ra)

    def test_o_khong_doc_duoc_thi_khong_ket_luan(self):
        """Đợt đã chuyển mà ô ghi chữ thì không được báo là đang chờ giải ngân, báo cáo đã nộp thì không được báo là trễ."""
        cong_thuc = "là công thức chưa có kết quả"
        for chu, ngay_chu, moc_chu in (("240 triệu", "10-7-2027", "28-6-2027"), ("=120000000*2", "=DATE(2027,7,10)", "=DATE(2027,6,28)")):
            def hong(wb):
                wb["Giải ngân"]["E3"], wb["Báo cáo"]["C3"], wb["Cột mốc"]["D3"] = chu, ngay_chu, moc_chu
            kq = self.nap("B04", tep=tao("B04", hong))["ket_qua"]
            nd = [x["noi_dung"] for x in kq["canh_bao"]]
            self.assertEqual(sum(cong_thuc in x if chu[0] == "=" else "máy không đọc được" in x for x in nd), 3, nd)
            self.assertNotIn("ít nhất", " ".join(nd) + kq["chu"]["da_chuyen"])
            self.assertEqual([x for x in nd if "chưa nộp" in x or "trễ" in x or "chưa xong" in x or "nhiều hơn số đã nhận" in x], [])
            self.assertEqual((kq["cho_quyet"], kq["sap_toi"]), ([], []))
            self.assertEqual((kq["chu"]["da_chuyen"], kq["chu"]["moc"], kq["chu"]["bao_cao"]), ("240 triệu đồng, chưa kể 1 ô chưa rõ", "1/2 (1 chưa rõ)", "1/2 (1 chưa rõ)"))
            self.assertIn("240 triệu đồng (chưa chắc)", lap(self.so.cac_du_an()))

    def test_cong_thuc_ra_o_trong_thi_van_la_o_trong(self):
        """=IF(...;"") do Excel đã tính ra chuỗi rỗng là đội để trống thật, không phải ô hỏng."""
        goc = tao("B03", lambda wb: wb["Báo cáo"].__setitem__("C3", '=IF(1=1,"","x")'))["theo-doi.xlsx"]
        ra = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(goc)) as cu, zipfile.ZipFile(ra, "w") as moi:
            for n in cu.namelist():
                moi.writestr(n, re.sub(rb'<c r="C3"([^>]*)><f>IF', rb'<c r="C3"\1 t="str"><f>IF', cu.read(n)))
        self.assertEqual([x["chua_ro"] for x in tinh.doc(ra.getvalue(), "x")["Báo cáo"]], [[], []])
        self.assertEqual([x["chua_ro"] for x in tinh.doc(goc, "x")["Báo cáo"]], [[], ["nop"]])

    def test_dong_tong_khong_phai_mot_khoan(self):
        dung = self.nap("B04")["ket_qua"]["so"]
        def them(wb, ns=600 * TR):
            wb["Ngân sách"].append(["TỔNG CỘNG:", ns])
            wb["Chi tiêu"].append(["Tổng", None, 505 * TR, None])
            wb["Giải ngân"].append(["Tổng", 600 * TR, None, None, 480 * TR])
        kq = self.nap("B04", tep=tao("B04", them))["ket_qua"]
        self.assertEqual((kq["so"], sum(x["muc"] == "can_xu_ly" for x in kq["canh_bao"])), (dung, 4))
        sai = self.sua("B04", lambda wb: them(wb, 650 * TR))
        self.assertIn("Dòng tổng ở trang Ngân sách, cột Số tiền, ghi 650 triệu đồng, cộng các dòng được 600 triệu đồng", sai)
        # Dòng cộng từng nhóm ở giữa bảng thì so với đúng nhóm đó.
        def nhom(wb):
            wb["Ngân sách"].insert_rows(4)
            wb["Ngân sách"]["A4"], wb["Ngân sách"]["B4"] = "Cộng", 450 * TR
            wb["Ngân sách"].append(["Cộng", 150 * TR])
            wb["Ngân sách"].append(["Tổng", 600 * TR])
        self.assertEqual([x for x in self.sua("B04", nhom) if "Dòng tổng" in x], [])
        for ten in ("Tổng đài hỗ trợ", "Công", "Cộng tác viên"):  # khoản thật có tên gần giống
            self.assertIn(f"Đã chi 9 triệu đồng cho {ten}, khoản này không có trong ngân sách", self.sua("B04", lambda wb: wb["Chi tiêu"].append([date(2027, 8, 1), ten, 9 * TR, "hoa-don-1.pdf"])))

    def test_dong_tong_viet_nhieu_kieu(self):
        """Dòng tổng bị cộng như một khoản thì mọi con số gấp đôi."""
        dung = self.nap("B04")["ket_qua"]["so"]
        so = lambda sua: self.nap("B04", tep=tao("B04", sua))["ket_qua"]  # noqa: E731
        for ten in ("Tổng chi tiêu", "Tổng dự toán", "Tạm tính", "Lũy kế", "Tổng 3 đợt", "Tổng kinh phí dự kiến (VND)", "TONG CONG", "Tổng chi quý 1/2027", "Tổng các khoản đã chi", "Tổng nhân sự và thiết bị", None):
            with self.subTest(ten):
                kq = so(lambda wb: wb["Chi tiêu"].append([None, ten, 505 * TR, None]))
                self.assertEqual((kq["so"], [x["noi_dung"] for x in kq["canh_bao"] if "không có trong ngân sách" in x["noi_dung"]]), (dung, []))
        def stt(wb):
            for t, n in (("Ngân sách", [600]), ("Giải ngân", [600, None, None, 480]), ("Chi tiêu", [None, 505])):
                w = wb[t]
                w.insert_cols(1)
                w["A1"] = "STT"
                w.append(["Tổng cộng", None, *(x and x * TR for x in n)])
        self.assertEqual(so(stt)["so"], dung)
        for ten in ("Cộng đồng", "Tổng kết chương trình", "Công", "Tổng đài", "Cộng tác viên"):
            self.assertEqual(so(lambda wb: wb["Chi tiêu"].append([date(2027, 8, 1), ten, 9 * TR, "hoa-don-1.pdf"]))["so"]["da_chi"], 514 * TR, ten)
        def ghi_chu(wb):   # "tạm tính" ở cột ghi chú không biến một khoản thành dòng tổng
            w = wb["Chi tiêu"]
            w["E1"] = "Ghi chú"
            w["E2"] = "tạm tính"
        self.assertEqual(so(ghi_chu)["so"], dung)
        kq = so(lambda wb: wb["Chi tiêu"].append([None, "Tổng nhân sự", 400 * TR, None]))   # không ngày, không khớp tổng nào: ghi cả hai số
        self.assertIn("Dòng “Tổng nhân sự” ở trang Chi tiêu ghi 400 triệu đồng. Máy chưa chắc đây là một khoản hay dòng tổng, nên ghi cả hai số", [x["noi_dung"] for x in kq["canh_bao"]])
        self.assertEqual(kq["chu"]["da_chi"], "505 triệu đồng hoặc 905 triệu đồng, chưa rõ dòng 6 là khoản hay dòng tổng")
        self.assertIn("505 triệu đồng hoặc 905 triệu đồng", lap(self.so.cac_du_an()))
        self.assertEqual(so(lambda wb: wb["Chi tiêu"].append([date(2027, 8, 1), "Tổng nhân sự", 400 * TR, None]))["so"]["da_chi"], 905 * TR)   # có ngày là khoản thật

    def ba_so(self, sua):
        """(ngân sách, đã chuyển, đã chi) tính bằng triệu, các câu cảnh báo, và các đợt chờ quyết."""
        tep = tao("B04", sua)
        kq = tinh.soat(tinh.doc(tep["theo-doi.xlsx"], "theo-doi.xlsx"), NGAY_XET, self.so._goc("B04"), set(tep), chuong_trinh.muc("theo-doi"))
        return tuple(kq["so"][k] / TR for k in ("ngan_sach", "da_chuyen", "da_chi")), [x["noi_dung"] for x in kq["canh_bao"]], kq["cho_quyet"], tinh.chu_so(kq["so"])

    def test_nhan_dong_tong_viet_tat_o_dau_bang_va_bang_mot_khoan(self):
        goc = (600, 480, 505)
        for ten in ("T.Cộng", "T/C", "I. Tổng", "1. Tổng cộng", "* Tổng cộng", "Mang sang", "Lũy kế đến 15/9/2027", "Tổng giá trị", "Tổng kinh phí được duyệt", "Tổng-cộng", "Tồng cộng", "Tổng I + II", "合計", "Grand total"):
            def cuoi(wb):
                wb["Ngân sách"].append([ten, 600 * TR])  # noqa: B023
                wb["Giải ngân"].append([ten, 600 * TR, None, None, 480 * TR])  # noqa: B023
                wb["Chi tiêu"].append([None, ten, 505 * TR])  # noqa: B023
            def dau(wb):
                for t, h in (("Ngân sách", [ten, 600 * TR]), ("Giải ngân", [ten, 600 * TR, None, None, 480 * TR]), ("Chi tiêu", [None, ten, 505 * TR])):  # noqa: B023
                    wb[t].insert_rows(2)
                    for i, x in enumerate(h, 1):
                        wb[t].cell(2, i).value = x
            for sua in (cuoi, dau):
                so, cau, *_ = self.ba_so(sua)
                self.assertEqual((so, [x for x in cau if "òng tổng" in x or ten in x]), (goc, []), (ten, sua.__name__))
        def mot(wb):
            for t, h in (("Chi tiêu", [None, "Tổng giá trị", 140 * TR]), ("Giải ngân", ["Tổng giá trị", 240 * TR, None, None, 240 * TR]), ("Ngân sách", ["Cộng Thu âm", 200 * TR])):
                wb[t].delete_rows(3, 9)
                wb[t].append(h)
        self.assertEqual(self.ba_so(mot)[0], (200, 240, 140))
        def cong_thuc(wb):   # nhãn lạ nhưng ô tiền dùng SUM của chính cột đó
            wb["Chi tiêu"].append([None, "Hết", "=SUM(C2:C5)"])
        self.assertEqual((self.ba_so(cong_thuc)[0], [x for x in self.ba_so(cong_thuc)[1] if "công thức" in x]), (goc, []))
        def duoi(wb):   # các dòng ghi thêm dưới dòng tổng
            for h in (["Tổng cộng", 600 * TR], ["Đã chi", 505 * TR], ["Còn lại", 95 * TR]):
                wb["Ngân sách"].append(h)
        self.assertEqual(self.ba_so(duoi)[0], goc)

    def test_khoan_that_ten_giong_dong_tong(self):
        def ve_sinh(wb):
            w = wb["Chi tiêu"]
            w.delete_rows(2, 9)
            for h in ([date(2027, 2, 12), "Thu âm", 50 * TR, "hoa-don-1.pdf"], [date(2027, 3, 1), "Phần mềm", 50 * TR, "hoa-don-2.pdf"], [date(2027, 8, 1), "Tổng vệ sinh phòng máy", 100 * TR, "hoa-don-3.pdf"]):
                w.append(h)
            wb["Ngân sách"].append(["Tổng vệ sinh phòng máy", 100 * TR])
        self.assertEqual(self.ba_so(ve_sinh)[0], (700, 480, 200))
        def cot_loai(wb):
            wb["Chi tiêu"].insert_cols(1)
            for r, x in enumerate(("Loại", "Tạm tính", "Quyết toán", "Quyết toán", "Tạm tính"), 1):
                wb["Chi tiêu"].cell(r, 1).value = x
            wb["Ngân sách"].insert_cols(1)
            for r, x in enumerate(("Nhóm", "Tổng 1", "Tổng 1", "Tổng 2"), 1):
                wb["Ngân sách"].cell(r, 1).value = x
        so, cau, *_ = self.ba_so(cot_loai)
        self.assertEqual((so, sum("vượt 65" in x or "chênh 25" in x or "chưa có chứng từ" in x for x in cau)), ((600, 480, 505), 3))
        # Trang Ngân sách không có ngày hay chứng từ: tên lạ mà bằng đúng tổng thì ghi cả hai số, có dòng Tổng cộng thì theo dòng đó.
        def tong_dai(wb, them=()):
            wb["Chi tiêu"].delete_rows(2, 9)
            wb["Ngân sách"].delete_rows(2, 9)
            for h in (["Thu âm", 150 * TR], ["Phần mềm", 150 * TR], ["Tổng đài hỗ trợ", 300 * TR], *them):
                wb["Ngân sách"].append(h)
        self.assertEqual(self.ba_so(tong_dai)[3]["ngan_sach"], "300 triệu đồng hoặc 600 triệu đồng, chưa rõ dòng 4 là khoản hay dòng tổng")
        for n in (600, 300):
            so, _, _, chu = self.ba_so(lambda wb: tong_dai(wb, [["Tổng cộng", n * TR]]))  # noqa: B023
            self.assertEqual((so[0], chu["ngan_sach"]), (n, f"{n} triệu đồng"))

    def test_tong_phu_roi_tong_cong(self):
        def bang(cuoi):
            def f(wb):
                w = wb["Chi tiêu"]
                goc = [[o.value for o in r] for r in w.iter_rows(min_row=2)]
                w.delete_rows(2, 9)
                for h in (*goc[:2], [None, "Tổng phụ", 265 * TR], *goc[2:], [None, "Tổng phụ", 240 * TR], [None, "Tổng cộng", cuoi * TR]):
                    w.append(h)
            return f
        for cuoi, bao in ((505, []), (1010, ["Dòng tổng ở trang Chi tiêu, cột Số tiền, ghi 1,01 tỷ đồng, cộng các dòng được 505 triệu đồng"])):
            so, cau, *_ = self.ba_so(bang(cuoi))
            self.assertEqual((so, [x for x in cau if "Dòng" in x]), ((600, 480, 505), bao))

    def test_so_tu_10_ty_van_viet_binh_thuong(self):
        for n, chu in ((10_000 * TR, "10 tỷ đồng"), (11_800 * TR, "11,8 tỷ đồng"), (12_345 * TR, "12,345 tỷ đồng"), (9_900 * TR, "9,9 tỷ đồng"), (298.5 * TR, "298,5 triệu đồng")):
            self.assertEqual(tinh.tien(n), chu)
        goc = {"total_budget": [{"gia_tri": "VND 11800000000", "noi": "slide.pptx trang 5", "trich": "11,8 tỷ đồng"}]}
        def lon(wb):
            w = wb["Ngân sách"]
            w.delete_rows(2, w.max_row)
            w.append(["Thu âm", 11_800 * TR])
        tep = tao("B04", lon)
        kq = tinh.soat(tinh.doc(tep["theo-doi.xlsx"], "theo-doi.xlsx"), NGAY_XET, goc, set(tep), chuong_trinh.muc("theo-doi"))
        self.assertFalse([x for x in kq["canh_bao"] if "Tổng ngân sách" in x["noi_dung"] or "e+" in x["noi_dung"]])

    def ngan_sach(self, hang, chi=()):
        def f(wb):
            for t, ds in (("Ngân sách", hang), ("Chi tiêu", chi)):
                if ds:
                    wb[t].delete_rows(2, wb[t].max_row)
                    for h in ds:
                        wb[t].append(list(h))
        return self.ba_so(f)

    def test_muc_cha_va_muc_con_khong_cong_doi(self):
        ngay = NGAY_XET.replace(month=5)
        chi = [(ngay, "thu âm", 150 * TR, None), (ngay, "Phòng thu", 100 * TR, None)]
        for bang in ([("1. Thu âm", 200), ("1.1. Phòng thu", 120), ("1.2. Người đọc", 80), ("2. In ấn", 100)], [("Thu âm", 200), ("- Phòng thu", 120), ("- Người đọc", 80), ("In ấn", 100)],
                     [("Thu âm", 200), ("   Phòng thu", 120), ("   Người đọc", 80), ("In ấn", 100)], [("Thu âm", None), ("- Phòng thu", 120), ("- Người đọc", 80), ("In ấn", 100)],
                     [("1. Dự án", 300), ("1.1 Thu âm", 200), ("1.1.1 Phòng thu", 120), ("1.1.2 Người đọc", 80), ("1.2 In ấn", 100)], [("Thu âm", 200), ("- Phòng thu", 120), ("- Người đọc", 80), ("In ấn", 100), ("Tổng cộng", 300)]):
            so, cau, _, _ = self.ngan_sach([(t, n and n * TR) for t, n in bang], chi)
            self.assertEqual(so[0], 300, bang)
            self.assertFalse([x for x in cau if "không có trong ngân sách" in x or "đang trống" in x or "mục con" in x], bang)
        so, cau, _, chu = self.ngan_sach([("1. Thu âm", 200 * TR), ("1.1 Phòng thu", 120 * TR), ("1.2 Người đọc", 60 * TR), ("2. In ấn", 100 * TR)], chi)
        self.assertIn("Mục 1. Thu âm ghi 200 triệu đồng, các mục con cộng lại được 180 triệu đồng. Chưa rõ số nào đúng", cau)
        self.assertEqual(chu["ngan_sach"], "280 triệu đồng hoặc 300 triệu đồng, chưa rõ dòng 2 theo mục cha hay mục con")
        # Số thứ tự thường, hoặc mọi dòng đều có gạch đầu dòng, thì không phải cha con.
        for bang in ([("1. Thu âm", 200), ("2. Phòng thu", 120), ("3. Người đọc", 80)], [("- Thu âm", 200), ("- Phòng thu", 120), ("- Người đọc", 80)]):
            self.assertEqual(self.ngan_sach([(t, n * TR) for t, n in bang], chi)[0][0], 400)

    def test_ten_khoan_khac_chu_hoa_la_mot_khoan(self):
        ngay = NGAY_XET.replace(month=5)
        _, cau, _, _ = self.ngan_sach([("Thu Âm", 100 * TR)], [(ngay, "thu âm", 80 * TR, None), (ngay, "THU ÂM ", 70 * TR, None)])
        self.assertIn("thu âm đã chi 150 triệu đồng, ngân sách 100 triệu đồng, vượt 50 triệu đồng", cau)
        self.assertFalse([x for x in cau if "không có trong ngân sách" in x])

    def test_o_tien_trong_o_dong_co_ten_khoan(self):
        ngay = NGAY_XET.replace(month=5)
        for bang in ([("Thu âm", 100 * TR), ("In ấn", None), ("Đi lại", 20 * TR)], [("Thu âm", 100 * TR), ("In ấn", None)], [("Thu âm", 100 * TR), ("Tổng cộng", 100 * TR), ("In ấn", None)]):
            _, cau, _, _ = self.ngan_sach(bang, [(ngay, "In ấn", 5 * TR, None), (ngay, "Thu âm", None, None)])
            self.assertEqual(sum("Ô Số tiền đang trống" in x for x in cau), 2, (bang, cau))

    def test_chi_de_nghi_chuyen_khi_chac_chua_chuyen(self):
        def dot2(wb, *o):
            for c, x in zip("EFGH", (*o, None, None, None, None)):
                wb["Giải ngân"][c + "3"] = x
        def gop(wb):
            w = wb["Giải ngân"]
            w["E2"], w["E3"] = 480 * TR, None
            for c in "FGH":
                w[c + "3"] = None
                w.merge_cells(f"{c}2:{c}3")
        def dong_khac(ten):
            return lambda wb: (dot2(wb), wb["Giải ngân"].append([ten, 240 * TR, date(2027, 7, 5), "M2", 240 * TR, date(2027, 7, 6), "Người duyệt thử", "chuyen-tien-2.pdf"]))
        def mot_phan(wb):
            dot2(wb, 100 * TR, date(2027, 7, 6), "Người duyệt thử", "chuyen-tien-2.pdf")
            wb["Giải ngân"].append(["Đợt 2", 240 * TR, date(2027, 7, 5), "M2"])
        def ghi_chu(wb):
            dot2(wb)
            wb["Giải ngân"]["I1"], wb["Giải ngân"]["I3"] = "Ghi chú", "Đã chuyển 240 triệu ngày 6/7"
        for ten, sua, chu in (("gộp ô", gop, "chưa rõ đã chuyển hay chưa"), ("ngày bằng chữ", lambda wb: dot2(wb, None, "6/7/27"), "có ghi ngày chuyển"), ("ghi chú", ghi_chu, "có ghi chú “Đã chuyển 240 triệu ngày 6/7”"),
                              ("dòng khác", dong_khac("Đợt 2 (thực chuyển)"), "nhưng dòng 5 ghi đã chuyển 240 triệu đồng"), ("tên khác", dong_khac("Chuyển khoản tháng 7"), "có thể là cùng một đợt"),
                              ("một phần", mot_phan, "nhưng dòng 3 ghi đã chuyển 100 triệu đồng"), ("dòng tổng", lambda wb: (dot2(wb), wb["Giải ngân"].append(["Tổng", 600 * TR, None, None, 480 * TR])), "dòng tổng ghi đã chuyển nhiều hơn")):
            with self.subTest(ten):
                _, cau, cho, _ = self.ba_so(sua)
                self.assertEqual(cho, [])
                self.assertTrue(any("Đợt 2" in x and chu in x for x in cau), cau)
        # Chưa chuyển thật thì vẫn nhắc. Ô ghi "-" hay "chưa duyệt" là để trống.
        for sua in (dot2, lambda wb: dot2(wb, "-", "chưa chuyển", "Chưa duyệt", "-")):
            so, cau, cho, _ = self.ba_so(sua)
            self.assertEqual((so[1], [x["noi_dung"] for x in cho]), (240, ["Đợt 2, 240 triệu đồng, tới ngày kế hoạch 5/7/2027. Mốc Ra mắt bản cho trường học đã xong"]))
        # Ghi sẵn người duyệt cho đợt chưa tới ngày thì không làm mất cảnh báo nào.
        self.assertEqual(self.ba_so(lambda wb: wb["Giải ngân"].__setitem__("G4", "Người duyệt thử")), self.ba_so(lambda wb: None))
        self.assertIn("Đợt 2 mới chuyển 100 triệu đồng, kế hoạch là 240 triệu đồng, còn 140 triệu đồng", self.ba_so(lambda wb: dot2(wb, 100 * TR, date(2027, 7, 6), "An", "chuyen-tien-2.pdf"))[1])
        hai_lan = self.ba_so(lambda wb: (dot2(wb, 200 * TR, date(2027, 7, 6), "An", "chuyen-tien-2.pdf"), wb["Giải ngân"].append(["Đợt 2", 240 * TR, date(2027, 7, 5), "M2", 140 * TR, date(2027, 8, 6), "An", "chuyen-tien-2.pdf"])))[1]
        self.assertTrue(any("ghi đã chuyển ở 2 dòng, cộng lại 340 triệu đồng, kế hoạch ghi 240 triệu đồng" in x for x in hai_lan), hai_lan)
        self.assertEqual([tinh._so_dot(x) for x in ("Đợt 2 (thực chuyển)", "Đợt 1 và 2", "đợt I-III", "Đợt 2 - 50 triệu", "Đợt 2, 5/7/2027", "Tạm ứng")], [{2}, {1, 2}, {1, 2, 3}, {2}, {2}, set()])

    def test_dot_khong_ghi_ten(self):
        _, cau, *_ = self.ba_so(lambda wb: (wb["Giải ngân"].__setitem__("A3", None), wb["Giải ngân"].__setitem__("G3", None), wb["Cột mốc"].__setitem__("B3", None)))
        self.assertIn("Đợt ở dòng 3 đã chuyển nhưng không ghi ai duyệt", cau)
        self.assertEqual([x for x in cau if "None" in x], [])

    def test_dieu_chinh_ngan_sach_va_thu_hoi(self):
        so, cau, *_ = self.ba_so(lambda wb: (wb["Ngân sách"].append(["Phần mềm", -80 * TR]), wb["Ngân sách"].append(["Thu âm", 80 * TR])))
        self.assertEqual((so[0], [x for x in cau if "vượt" in x]), (600, ["Phần mềm đã chi 180 triệu đồng, ngân sách 170 triệu đồng, vượt 10 triệu đồng"]))
        so, cau, *_ = self.ba_so(lambda wb: wb["Ngân sách"].append(["Thu âm", -50 * TR]))
        self.assertEqual(so[0], 550)
        self.assertIn("Thu âm đã chi 265 triệu đồng, ngân sách 150 triệu đồng, vượt 115 triệu đồng", cau)
        _, cau, _, chu = self.ba_so(lambda wb: wb["Ngân sách"].append(["Điều chỉnh giảm", -50 * TR]))   # không rõ giảm cho khoản nào
        self.assertEqual(chu["ngan_sach"], "600 triệu đồng, chưa kể 1 ô chưa rõ")
        # Số âm viết bằng chữ: chưa đọc được thì không nói chắc là vượt.
        _, cau, _, chu = self.ba_so(lambda wb: wb["Chi tiêu"].append([date(2027, 8, 20), "Thu âm", "(70.000.000)", "hoa-don-1.pdf"]))
        self.assertEqual(chu["da_chi"], "505 triệu đồng, chưa kể 1 ô chưa rõ")
        self.assertIn("Thu âm đã chi 265 triệu đồng chưa kể 1 ô chưa rõ, ngân sách 200 triệu đồng. Rõ chỗ này rồi mới biết có vượt không", cau)
        self.assertEqual([x for x in cau if "ít nhất" in x or "vượt 65" in x], [])
        def thu_hoi(wb):
            wb["Cột mốc"]["D3"] = wb["Cột mốc"]["E3"] = None
            wb["Giải ngân"].append(["Thu hồi Đợt 2", None, None, "M2", -240 * TR, date(2027, 8, 1), "Người duyệt thử", "chuyen-tien-2.pdf"])
        so, cau, cho, _ = self.ba_so(thu_hoi)
        self.assertEqual((so[1], cho, [x for x in cau if "Thu hồi" in x or "đang trống" in x]), (240, [], ["Thu hồi Đợt 2 ghi số tiền âm 240 triệu đồng, máy trừ ra như tiền thu hồi"]))
        self.assertIn("Phần mềm ghi hoàn lại 300 triệu đồng, nhiều hơn 180 triệu đồng đã chi cho khoản này", self.ba_so(lambda wb: wb["Chi tiêu"].append([date(2027, 8, 20), "Phần mềm", -300 * TR, "hoa-don-1.pdf"]))[1])
        def am_het(wb):
            for r in range(2, 6):
                wb["Chi tiêu"].cell(r, 3).value *= -1
        self.assertEqual(self.ba_so(am_het)[3]["da_chi"], "0 đồng, chưa kể 4 ô chưa rõ")

    def test_dot_da_chuyen_ma_trong_so_tien(self):
        """Có ngày chuyển, người duyệt hay chứng từ thì không được nhắc người quyết chuyển thêm lần nữa."""
        def kq(sua):
            return self.nap("B04", tep=tao("B04", sua))["ket_qua"]
        for gt, chu in ((None, "đang trống"), (0, "ghi 0")):
            x = kq(lambda wb: setattr(wb["Giải ngân"]["E3"], "value", gt))
            self.assertEqual((x["cho_quyet"], [y for y in x["sap_toi"] if "Đợt 2" in y["noi_dung"]], x["chu"]["da_chuyen"]), ([], [], "240 triệu đồng, chưa kể 1 ô chưa rõ"))
            self.assertIn(f"Đợt 2 có ghi ngày chuyển, người duyệt, chứng từ nhưng ô Đã chuyển {chu}, nên chưa rõ đã chuyển hay chưa", [y["noi_dung"] for y in x["canh_bao"]])
        def chua(wb):
            for o in ("E3", "F3", "G3", "H3"):
                wb["Giải ngân"][o].value = None
        self.assertEqual(len(kq(chua)["cho_quyet"]), 1)
        def gop(wb):
            w = wb["Giải ngân"]
            w["E2"], w["E3"].value = 480 * TR, None
            w.merge_cells("E2:E3")
            w.merge_cells("G2:G3")
        x = kq(gop)
        self.assertEqual((x["cho_quyet"], x["so"]["da_chuyen"]), ([], 480 * TR))
        cau = [y["noi_dung"] for y in x["canh_bao"]]
        self.assertIn("Ô Đã chuyển gộp chung với dòng trên nên chưa rõ riêng dòng này là bao nhiêu", cau)
        self.assertEqual([y for y in cau if "kế hoạch là" in y or "không ghi ai duyệt" in y], [])

    def test_hoan_tien_ghi_so_am(self):
        kq = self.nap("B04", tep=tao("B04", lambda wb: wb["Chi tiêu"].append([date(2027, 8, 20), "Thu âm", -70 * TR, "hoa-don-1.pdf"])))["ket_qua"]
        cau = [y["noi_dung"] for y in kq["canh_bao"]]
        self.assertEqual((kq["chu"]["da_chi"], [x for x in cau if "vượt" in x or "nhiều hơn số đã nhận" in x]), ("435 triệu đồng", []))
        self.assertIn("Thu âm ghi số tiền âm 70 triệu đồng, máy trừ ra như một khoản hoàn lại", cau)
        ra = self.sua("B04", lambda wb: wb["Chi tiêu"].append([date(2027, 8, 20), "Tiền cọc", -70 * TR, None]))
        self.assertIn("Tiền cọc ghi hoàn lại 70 triệu đồng nhưng ngân sách không có khoản này, nên chưa rõ hoàn cho khoản nào", ra)
        self.assertIn("Khoản hoàn lại 70 triệu đồng của Tiền cọc chưa có chứng từ", ra)

    def test_bang_trong_thi_khong_nhan(self):
        def rong(wb, trang=tinh.TRANG):
            for t in trang:
                wb[t].delete_rows(2, 50)
        truoc = self.nap("B04")
        with self.assertRaisesRegex(LoiSo, "chưa có dòng nào"):
            self.nap("B04", tep=tao("B04", rong))
        with self.assertRaisesRegex(LoiSo, "chưa có dòng nào"):   # mẫu trống của Medaka có sẵn trang Cam kết
            self.nap("B04", tep=tao("B04", lambda wb: rong(wb, [t for t in tinh.TRANG if t != "Cam kết"])))
        self.assertEqual(self.so.theo_doi("B04")["nap"], truoc["nap"])
        ra = self.sua("B04", lambda wb: rong(wb, ["Cột mốc", "Ngân sách"]))
        self.assertTrue({"Trang Cột mốc chưa có dòng nào nên chưa soát được phần này", "Trang Ngân sách chưa có dòng nào nên chưa soát được phần này"} <= set(ra), ra)
        self.assertEqual([x for x in ra if "không có trong ngân sách" in x or "nhiều hơn ngân sách" in x], [])

    def test_moc_thieu_ma_va_khoan_ghi_hai_dong(self):
        ra = self.sua("B04", lambda wb: (wb["Cột mốc"].append([None, "Khảo sát", date(2027, 12, 1)]), wb["Ngân sách"].append(["Thu âm", 100 * TR])))
        self.assertEqual([x for x in ra if "Khảo sát" in x or "Thu âm đã chi" in x], [])

    def test_chuyen_tien_khi_moc_chua_xong_va_thieu_nguoi_duyet(self):
        def hong(wb):
            wb["Cột mốc"]["D3"] = None
            wb["Giải ngân"]["G3"] = None
        ra = self.sua("B02", hong)
        self.assertIn("Đợt 2 đã chuyển khi mốc Ra mắt chính thức chưa xong", ra)
        self.assertIn("Đợt 2 đã chuyển nhưng không ghi ai duyệt", ra)

    def test_co_ten_chung_tu_nhung_chua_co_tep(self):
        self.nap("B02")
        ra = self.sua("B02", lambda wb: wb["Chi tiêu"].__setitem__("D2", "hoa-don-la.pdf"))
        self.assertEqual(ra, ["Khoản chi 95 triệu đồng cho Phần mềm ghi chứng từ hoa-don-la.pdf nhưng chưa nạp tệp này"])

    def test_tong_ngan_sach_khac_ho_so_goc(self):
        ra = self.sua("B02", lambda wb: wb["Ngân sách"].__setitem__("B2", 200 * TR))
        self.assertIn("Tổng ngân sách đang ghi 348,5 triệu đồng, hồ sơ gốc ghi 298,5 triệu đồng", ra)

    def test_khoan_ngoai_ngan_sach(self):
        self.assertIn("Đã chi 40 triệu đồng cho Đi lại, khoản này không có trong ngân sách", self.sua("B02", lambda wb: wb["Chi tiêu"].__setitem__("B4", "Đi lại")))

    def test_dung_han_thi_chua_tre(self):
        self.assertEqual([x for x in self.loai("B03", ngay=date(2027, 8, 31)) if x[0] == "tre_moc"], [])


class QuaSo(Nen):
    def test_chua_duoc_chon_thi_khong_theo_doi(self):
        self.assertEqual(self.c.get("/api/theo-doi/B01").status_code, 409)
        self.assertIn("chưa có quyết định được chọn", self.gui("B01", tao("B02"), 409))

    def gui(self, ma, tep, cho=200, **k):
        r = self.c.post("/api/nop-bao-cao", json={"ho_so": ma, "ky": "quý 2/2027", "nguoi": "Dung", "ngay_xet": "2027-09-15", "du_lieu_thu": True, "tep": [{"ten": t, "b64": base64.b64encode(x).decode()} for t, x in tep.items()], **k})
        self.assertEqual(r.status_code, cho, r.text)
        return r.json() if cho == 200 else r.json()["detail"]

    def test_khong_co_duong_duyet_hay_dung_giai_ngan(self):
        for duong in (r.path for r in self.c.app.routes):
            self.assertNotRegex(duong, "giai-ngan|chuyen-tien|duyet-tien|dung-tien")
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        self.assertEqual([r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE '%giai_ngan%'")], [])
        for ma in DU_AN:
            self.assertNotRegex(json.dumps(self.nap(ma), ensure_ascii=False), "[Đđ]ề nghị (dừng|duyệt)|nên (dừng|duyệt)|tự động")
        for b in ("nap_theo_doi", "chung_tu"):
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(lenh)

    def test_bao_cao_vua_mot_trang(self):
        for ma in DU_AN:
            self.nap(ma)
        html = lap(self.so.cac_du_an())
        for chu in ("Dữ liệu giả", "xét tới ngày 15/9/2027", "298,5 triệu đồng", "505 triệu đồng", "vượt 65 triệu đồng", "trang Chi tiêu, dòng 2", "Không có cảnh báo."):
            self.assertIn(chu, html)
        pdf = self.td / "bc.pdf"
        in_pdf(html, pdf)
        self.assertEqual(kiem_pdf(pdf, html, True), [])
        self.assertIn("Tình hình các dự án", self.c.get("/bao-cao").text)

    def test_nhieu_canh_bao_thi_noi_ro_con_bao_nhieu(self):
        ds = self.so.cac_du_an()
        self.nap("B04")
        ds = [d for d in self.so.cac_du_an() if d["ho_so"] == "B04"]
        ds[0]["ket_qua"]["canh_bao"] *= 5
        html = lap(ds)
        self.assertIn(f"Còn {len(ds[0]['ket_qua']['canh_bao']) - 16} cảnh báo không vừa trang này", html)
        pdf = self.td / "bc2.pdf"
        in_pdf(html, pdf)
        self.assertEqual(kiem_pdf(pdf, html, True), [])

    def test_so_chua_ro_van_vua_mot_trang(self):
        def sua(wb):
            wb["Chi tiêu"].append([None, "Tổng nhân sự", 400 * TR, None])
            wb["Chi tiêu"].append([date(2027, 8, 20), "Thu âm", "(70.000.000)", "hoa-don-1.pdf"])
            wb["Ngân sách"].append(["Thu âm", -50 * TR])
            wb["Giải ngân"]["E3"] = None
        for ma in DU_AN:
            self.nap(ma, tep=tao(ma, sua) if ma == "B04" else None)
        html, pdf = lap(self.so.cac_du_an()), self.td / "bc3.pdf"
        self.assertIn("505 triệu đồng hoặc 905 triệu đồng (chưa chắc)", html)
        in_pdf(html, pdf)
        self.assertEqual(kiem_pdf(pdf, html, True), [])

    def test_tep_du_lieu_gia_khop_ma(self):
        for ma in DU_AN:
            self.assertEqual({p.name for p in (duong_dan.THEO_DOI / "sample-reports" / ma).iterdir()}, set(tao(ma)))
            self.assertEqual(tinh.doc((duong_dan.THEO_DOI / "sample-reports" / ma / "theo-doi.xlsx").read_bytes(), "x"), tinh.doc(tao(ma)["theo-doi.xlsx"], "x"))

    def test_mot_bao_cao_mau(self):
        self.assertEqual(self.c.get("/mau-theo-doi/B01.xlsx").status_code, 409)


class GiuDuAn(Nen):
    """Dự án đã được chọn thì không tự biến mất khỏi báo cáo quản lý, dù hồ sơ gốc hay bảng điểm đổi về sau."""

    def con(self, nhac):
        d = self.so.theo_doi("B04")
        self.assertEqual((bool(d["nap"]), bool(d["can_quyet_lai"])), (True, nhac))
        html = self.c.get("/bao-cao").text
        self.assertIn("Tiếng Quê", html)
        self.assertEqual("cần người xem và quyết lại" in html, nhac)
        self.assertEqual([x["ho_so"] for x in self.so.cac_du_an()], ["B02", "B03", "B04"])
        return d

    def test_bon_cach_tung_lam_mat_du_an(self):
        nap = self.nap("B04")["nap"]["id"]
        self.con(False)
        # 1. Nộp lại đúng tệp cũ và cho máy chạy lại: không có gì đổi.
        tep = [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / "B04").iterdir()) if p.suffix in (".pdf", ".pptx", ".xlsx")]
        lan = self.so.phieu("B04")["lan_chay"]
        self.assertFalse(nhan.ho_so(self.so, "B04", tep)["moi"])
        nhan.ca_ba(self.so, "B04", 1, goi=ai_gia, goi_anh=ai_gia)
        self.assertEqual((self.so.phieu("B04")["lan_chay"], self.so.ho_so("B04")["trang_thai"]), (lan, "dat"))
        self.con(False)
        # 2. Đội khác nộp trùng email: hồ sơ gốc cần xem lại, các cảnh báo cũ vẫn là đã xem, dự án vẫn còn.
        nhan.ho_so(self.so, "K9", [t for t in tep if t[0] == "slide.pptx"])
        nhan.ca_ba(self.so, "K9", 1, goi=ai_gia, goi_anh=ai_gia)
        h = self.so.ho_so("B04")
        self.assertEqual((h["trang_thai"], [x["chi_tieu"] for x in h["canh_bao"] if not x["danh_gia"]]), ("can_quyet_lai", ["contact"]))
        self.con(True)
        # 3. Người xem đổi một đánh giá. 4. Bảng điểm nạp sau có lỗi.
        self.so.danh_gia("B04", 1, next(x["id"] for x in h["canh_bao"] if x["danh_gia"]), "bao_nham", "An")
        self.con(True)
        # Quyết lại đủ các bước thì hết nhắc và bảng theo dõi cũ vẫn còn.
        chon(self.so, "B04")
        self.assertEqual(self.con(False)["nap"]["id"], nap)
        self.so.nap_bang("hong.xlsx", tao_diem_thu.tao({"B04": tao_diem_thu.DIEM["B04"][:1]}), "Chi", True)
        self.assertEqual(self.so.diem("B04")["trang_thai"], "bang_co_loi")
        self.con(True)
        chon(self.so, "B04")
        # Hội đồng đổi ý thì dự án mới rời phần theo dõi.
        self.so.ghi_hoi_dong("B04", 1, "khong_duoc_chon", "Chủ tịch thử", "đổi ý", "Dung", phan_hoi="Cảm ơn đội đã tham gia.")
        self.assertEqual([x["ho_so"] for x in self.so.cac_du_an()], ["B02", "B03"])
        with self.assertRaisesRegex(LoiSo, "chưa có quyết định được chọn"):
            self.so.theo_doi("B04")


class BaoCao(Nen):
    gui = QuaSo.gui

    def test_nop_bao_cao_thieu_thi_khong_nhan(self):
        dung = tao("B03")
        pdf, rong = dung["bao-cao-quy-1.pdf"], {t: x for t, x in dung.items() if not t.endswith(".xlsx")}
        from openpyxl import Workbook
        Workbook().save(la := io.BytesIO())
        self.assertIn("ngày xét", self.gui("B03", dung, 409, ngay_xet="mai"))
        self.assertIn("kỳ báo cáo", self.gui("B03", dung, 409, ky=" "))
        self.assertIn("đúng một bảng", self.gui("B03", {"a.pdf": pdf}, 409))
        self.assertIn("đúng một bảng", self.gui("B03", {**dung, "bang-2.xlsx": dung["theo-doi.xlsx"]}, 409))
        self.assertIn("chưa dùng được", self.gui("B03", {**rong, "theo-doi.xlsx": la.getvalue()}, 409))
        self.assertEqual(self.so.cac_ma_bao_cao("B03"), [])
        self.assertIsNone(self.so.theo_doi("B03")["nap"])

    def qua(self, ma):
        """Người xem lỗi xem hết cảnh báo rồi cho báo cáo qua."""
        h = self.so.ho_so(ma)
        for x in h["canh_bao"]:
            h = self.so.danh_gia(ma, h["phien_ban"], x["id"], "hoi_doi", "An")
        return self.so.quyet(ma, h["phien_ban"], "An", "bao_cao_sau_xet_chon", "đủ giấy tờ")

    def test_bao_cao_di_qua_nguoi_xem_loi_roi_moi_vao_nhanh_7(self):
        b = self.c.post("/api/bao-cao-thu", json={"ho_so": "B04", "nguoi": "Dung"}).json()
        ma = b["ho_so"]
        h = self.so.ho_so(ma)
        self.assertEqual((ma, b["khuon"], h["ten"], h["may_chua_xong"], h["du_an"]["du_lieu_thu"]), ("B04-BC1", "bao-cao-du-an", "Báo cáo quý 2/2027 của B04", False, True))
        self.assertEqual({t: v for t, v in h["du_an"]["vai"].items() if v != "chung_tu"}, {"theo-doi.xlsx": "bang", "bao-cao-quy-1.pdf": "bao_cao", "bao-cao-quy-2.pdf": "bao_cao"})
        self.assertIsNone(self.so.theo_doi("B04")["nap"])   # chưa ai xem thì chưa tính
        self.assertEqual(self.so.huong_duoc(ma), ("bao_cao_sau_xet_chon", "yeu_cau_bo_sung"))
        with self.assertRaisesRegex(LoiSo, "không quay lại vòng xét"):
            self.so.quyet(ma, 1, "An", "dat", "x")
        self.qua(ma)
        d = self.so.theo_doi("B04")
        self.assertEqual((d["nap"]["bao_cao"], d["nap"]["ngay_xet"]), ({"ma": ma, "phien_ban": 1}, "2027-09-15"))
        self.assertEqual(sum(x["muc"] == "can_xu_ly" for x in d["ket_qua"]["canh_bao"]), 4)
        # AI đọc phần chữ: câu có thật thì thành cảnh báo kèm nguồn, câu bịa bị bỏ.
        d = self.c.post("/api/ai/bao-cao", json={"ho_so": "B04", "nguoi": "Dung"}).json()
        ai = [x for x in d["ket_qua"]["canh_bao"] if x["loai"] in ("bao_cao_khac_bang", "doi_tu_neu")]
        self.assertEqual([x["loai"] for x in ai], ["bao_cao_khac_bang", "doi_tu_neu"])
        self.assertIn("Ra mắt bản cho trường học: bảng ghi xong ngày 28/6/2027, báo cáo viết là chưa xong", ai[0]["noi_dung"])
        self.assertEqual([n["noi"] for n in ai[0]["nguon"]], ["theo-doi.xlsx, trang Cột mốc, dòng 3", "bao-cao-quy-2.pdf trang 1"])
        self.assertEqual(len(d["ket_qua"]["ai"]["bo"]), 1)
        c = sqlite3.connect(self.td / "so.db", isolation_level=None)
        self.addCleanup(c.close)
        for b in ("bao_cao_du_an", "nop_bao_cao", "nap_tu_bao_cao", "doc_bao_cao"):
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}", f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError, msg=lenh):
                    c.execute(lenh)
        # Nộp lại cùng kỳ là phiên bản mới của đúng báo cáo đó, trùng y hệt thì không thêm gì.
        self.assertEqual(self.c.post("/api/bao-cao-thu", json={"ho_so": "B04", "nguoi": "Dung"}).json()["moi"], False)
        self.assertEqual(self.so.ho_so(ma)["trang_thai"], "bao_cao_sau_xet_chon")
        khac = self.gui("B04", {**tao("B04"), "ghi-chu.pdf": tao("B03")["hoa-don-1.pdf"]})
        self.assertEqual((khac["ho_so"], khac["phien_ban"], khac["moi"]), (ma, 2, True))
        self.assertEqual(self.gui("B04", tao("B04"), ky="Quý 3/2027")["ho_so"], "B04-BC2")

    def test_bao_cao_thieu_thi_hoi_du_an(self):
        ma = self.gui("B02", tao("B02"))["ho_so"]
        h = self.so.them_loi(ma, 1, "hoa-don-1.pdf", 1, "Hóa đơn thiếu chữ ký", "dung_la_loi", "An")
        for x in h["canh_bao"]:
            h = self.so.danh_gia(ma, 1, x["id"], "bao_nham", "An")
        self.assertIn("báo cáo", h["thu"].lower())
        self.assertRegex(h["thu"], r"\d+/\d+/\d{4}")   # thư ghi hạn nộp lại
        h = self.so.quyet(ma, 1, "An", "yeu_cau_bo_sung", "thiếu chữ ký", thu_may=h["thu"], thu_duyet=h["thu"], da_doc=thu.cac_cau(h["thu"]))
        self.assertTrue(h["bo_sung"]["han"])
        self.assertIsNone(self.so.theo_doi("B02")["nap"])

    def test_bang_trong_dien_san_cam_ket(self):
        r = self.c.get("/mau-theo-doi/B04.xlsx")
        from io import BytesIO

        from openpyxl import load_workbook
        wb = load_workbook(BytesIO(r.content))
        o = {h[0].value: h[1].value for h in wb["Cam kết"].iter_rows(min_row=2)}
        self.assertEqual((o["Doanh thu một năm"], o["Tháng ra mắt"]), (420 * TR, None))   # hồ sơ ghi hai tháng ra mắt thì để trống
        self.assertIn("tháng 6/2027", " ".join(str(h[0].value) for h in wb["Ghi chú"].iter_rows()))
        self.assertEqual([c.value for c in wb["Cột mốc"][1]], ["Mã", "Tên", "Hạn", "Ngày xong", "Chứng từ"])
        with self.assertRaisesRegex(tinh.LoiBang, "chưa có dòng nào"):   # tải mẫu về rồi nộp lại ngay thì không nhận
            tinh.doc(r.content, "x")


if __name__ == "__main__":
    unittest.main()
