"""Lịch báo cáo và đợt tiền. Chạy: python -m unittest test_payments. Dự án, số tiền và người duyệt đều giả lập."""
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh
import payment_schedule as L
import rulebook_excel as luat_excel
import rulebook_ledger as so_luat
import letters as thu
import progress as tong
from app import dung_demo, tao_app
from so_cai import LoiSo
from tracking_ledger import SoTheoDoi
from review_ledger import LoiCanDoc, LoiDaDoi
from build_sample_reports import co_san, mau_trong
from test_tracking import ai_gia, chon

NAY = date.today()
CHUNG, QUY = chuong_trinh.muc("lich-tien")["mac_dinh"], chuong_trinh.muc("lich-tien", "startup-fund")
xa = lambda n: (NAY + timedelta(days=n)).isoformat()  # noqa: E731


def lich(giua=30, cuoi=120, tong=300_000_000, te="VND"):
    """Ba đợt 10/45/45. giua, cuoi: hai báo cáo tới hạn sau bao nhiêu ngày kể từ hôm nay."""
    return {"bat_dau": xa(-60), "tien_te": te, "tong": tong, "dot": [{"ma": None, "ten": f"Đợt {i}", "tien": tong * p // 100, "ngay": n} for i, p, n in ((1, 10, xa(-60)), (2, 45, xa(giua + 30)), (3, 45, xa(cuoi + 30)))],
            "ky": [{"ten": "Báo cáo giữa kỳ", "han": xa(giua), "dot": 1, "can_nop": "Báo cáo tiến độ; chứng từ chi"}, {"ten": "Báo cáo cuối kỳ", "han": xa(cuoi), "dot": 2, "can_nop": ""}]}


TAM = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def setUpModule():
    """Dựng một lần cho cả tệp: sổ mẫu có B02 đã được chọn. Mỗi bài thử chép ra dùng riêng."""
    goc = Path(TAM.name) / "goc"
    dung_demo(goc)
    so = SoTheoDoi(goc)
    so.duyet_luat(so.luat()["bam"], "Trưởng ban thử")
    chon(so, "B02")


def tearDownModule():
    TAM.cleanup()


class Tinh(unittest.TestCase):
    def test_cong_thang_khong_nhay_qua_thang_sau(self):
        self.assertEqual([L.cong_thang(date(2027, 1, 31), n) for n in (0, 1, 3, 12, 13)], [date(2027, 1, 31), date(2027, 2, 28), date(2027, 4, 30), date(2028, 1, 31), date(2028, 2, 29)])

    def test_chia_tien_luon_cong_lai_dung_bang_tong(self):
        for tong, te in ((100_000, "HKD"), (100_000.55, "HKD"), (298_500_001, "VND"), (7, "VND")):
            for pt in ((10, 45, 45), (33.33, 33.33, 33.34), (100,)):
                ds = L.chia(tong, pt, te)
                self.assertAlmostEqual(sum(ds), tong, places=6)
                self.assertTrue(te != "VND" or all(isinstance(x, int) for x in ds), ds)
        self.assertEqual(L.chia(100_000, (10, 45, 45), "HKD"), [10_000, 45_000, 45_000])

    def test_nhap_tu_mau_duyet_duoc_ngay(self):
        for mau in (CHUNG, QUY):
            self.assertEqual(L.loi_mau(mau), [])
            moi, loi = L.chuan(L.tu_mau(mau, 100_000, date(2027, 1, 31)))
            self.assertEqual(loi, [])
            self.assertEqual([(x["ma"], x["tien"], x["ngay"]) for x in moi["dot"]], [("D1", 10_000, "2027-01-31"), ("D2", 45_000, "2027-05-31"), ("D3", 45_000, "2027-08-31")])
            self.assertEqual([(x["han"], x["dot"]) for x in moi["ky"]], [("2027-04-30", "D2"), ("2027-07-31", "D3")])

    def test_lich_sai_thi_noi_ro_cho_sai(self):
        def loi(**k):
            return " ".join(L.chuan({**lich(), **k})[1])
        self.assertIn("nhiều hơn tổng tài trợ 290 triệu đồng là 10 triệu đồng", loi(tong=290_000_000))
        self.assertIn("ít hơn tổng tài trợ", loi(tong=310_000_000))
        self.assertIn("ít nhất một đợt", loi(dot=[]))
        d = lich()
        d["ky"][0]["han"] = xa(200)
        self.assertIn("sau ngày dự kiến chi Đợt 2", " ".join(L.chuan(d)[1]))
        d = lich()
        d["dot"][1]["ten"], d["ky"][1]["ten"] = " đợt  1", "BÁO CÁO GIỮA KỲ"
        self.assertIn("Có hai đợt tiền cùng tên", " ".join(L.chuan(d)[1]))
        self.assertIn("Có hai kỳ báo cáo cùng tên", " ".join(L.chuan(d)[1]))
        for k, v in (("bat_dau", "2027-02-30"), ("tien_te", "đồng"), ("tong", 0), ("tong", True), ("dot", [{"ten": "Đợt 1", "tien": -5, "ngay": xa(1)}]), ("ky", [{"ten": "", "han": xa(1)}]), ("ky", [{"ten": "Kỳ", "han": xa(1), "dot": 9}])):
            self.assertTrue(loi(**{k: v}), (k, v))

    def test_mau_sai_trong_tep_chuong_trinh(self):
        sua = lambda **k: " ".join(L.loi_mau({**CHUNG, **k}))  # noqa: E731
        self.assertIn("cộng lại là 90%", sua(dot=[{**x, "phan_tram": 30} for x in CHUNG["dot"]]))
        self.assertIn("không có đợt tiền tên đó", sua(ky=[{**CHUNG["ky"][0], "dot": "Đợt 9"}]))
        self.assertIn("hạn sau ngày chi", sua(ky=[{**CHUNG["ky"][0], "han_thang": 5}]))
        self.assertIn("ba chữ in hoa", sua(tien_te="vnd"))
        for k, v in (("dot", []), ("dot", "x"), ("tong", "nhiều"), ("ky", [{"ten": "Kỳ"}])):
            self.assertTrue(sua(**{k: v}), (k, v))
        self.assertTrue(L.loi_mau([]))


class BoLuat(unittest.TestCase):
    def test_quy_khoi_nghiep_dung_duoc_va_nguoi_duyet_luat_doc_thay_dot_tien(self):
        self.assertEqual(chuong_trinh.kiem_tep("startup-fund"), [])
        dong = {d["ten"]: (d["gia_tri"], d["nguon"]) for n in so_luat.gom("startup-fund")["nhom"] for d in n["dong"]}
        self.assertEqual(dong["Tổng tiền mỗi dự án"][0], "100.000 HKD")
        self.assertEqual(dong["Đợt 2"], ("45%, sau 4 tháng, cần Báo cáo giữa kỳ", "Thể lệ mẫu, điều 6"))

    def test_chuong_trinh_khong_cap_tien_thi_dau_bo_luat_khong_doi(self):
        """Vòng đã duyệt luật từ trước không được báo là luật vừa đổi."""
        for ma in ("hk-agents", "sample-fund"):
            self.assertIsNone(chuong_trinh.muc("lich-tien", ma))
            self.assertNotIn("Đợt 1", [d["ten"] for n in so_luat.gom(ma)["nhom"] for d in n["dong"]])

    def _tep(self, goc, sua=lambda wb: None):
        wb = openpyxl.load_workbook(io.BytesIO(luat_excel.mau(goc)))
        next(h for h in wb["Thông tin"].iter_rows(min_row=2) if h[0].value == "Mã chương trình")[1].value = "quy-thu"
        sua(wb)
        ra = io.BytesIO()
        wb.save(ra)
        return luat_excel.doc(ra.getvalue())

    def test_excel_di_ve_giu_nguyen_dot_tien(self):
        d, loi = self._tep("startup-fund")
        self.assertEqual(loi, [])
        self.assertEqual({k: d["muc"]["lich-tien"][k] for k in ("tien_te", "tong", "dot", "ky")}, {k: QUY[k] for k in ("tien_te", "tong", "dot", "ky")})
        d, loi = self._tep("hk-agents")
        self.assertEqual((loi, "lich-tien" in d["muc"]), ([], False))

    def test_excel_mau_cu_khong_co_the_dot_tien_van_doc_duoc(self):
        def bo(wb):
            del wb["Đợt tiền"], wb["Kỳ báo cáo"]
        d, loi = self._tep("sample-fund", bo)
        self.assertEqual((loi, "lich-tien" in d["muc"]), ([], False))

    def test_excel_o_phan_tram_va_o_sai(self):
        def phan_tram(wb):
            for i, x in enumerate((0.1, 0.45, 0.45), 2):
                wb["Đợt tiền"].cell(i, 2).value = x
        self.assertEqual([x["phan_tram"] for x in self._tep("startup-fund", phan_tram)[0]["muc"]["lich-tien"]["dot"]], [10, 45, 45])

        def sai(wb):
            wb["Đợt tiền"]["B3"], wb["Kỳ báo cáo"]["B2"] = "gần nửa", "mùa hè"
        self.assertEqual([x.split(":")[0] for x in self._tep("startup-fund", sai)[1]], ["Thẻ Đợt tiền, hàng 3", "Thẻ Kỳ báo cáo, hàng 2"])


class Nen(unittest.TestCase):
    def setUp(self):
        self.td = Path(TAM.name) / self.id().rsplit(".", 1)[1]
        shutil.copytree(Path(TAM.name) / "goc", self.td)
        self.so, self.c = SoTheoDoi(self.td), TestClient(tao_app(self.td, ai_gia))

    def lap(self, **k):
        return self.so.duyet_lich("B02", lich(**k), "Dung")

    def dot(self, i, hom_nay=None):
        return self.so.lich("B02", hom_nay)["dot"][i - 1]

    def quyet(self, i, viec, ly_do="", **k):
        return self.so.quyet_dot("B02", f"D{i}", viec, "Trưởng quỹ thử", ly_do, **k)["dot"][i - 1]

    def goi(self, duong, cho=200, **k):
        r = self.c.post("/api/dot-tien/" + duong, json=k)
        self.assertEqual(r.status_code, cho, r.text)
        return r.json()

    def nop(self, ky=None):
        """Nộp báo cáo giả qua đúng đường của màn hình. Có lịch thì vào kỳ đang chờ."""
        r = self.c.post("/api/bao-cao-thu", json={"ho_so": "B02", "nguoi": "Dung"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["ho_so"]

    def nhan(self, ma, huong="bao_cao_sau_xet_chon"):
        h = self.so.ho_so(ma)
        for x in h["canh_bao"]:
            self.so.danh_gia(ma, h["phien_ban"], x["id"], "bao_nham", "An")
        self.so.quyet(ma, h["phien_ban"], "An", huong, "đủ")


class Lap(Nen):
    def test_chi_du_an_duoc_chon_moi_co_lich(self):
        with self.assertRaisesRegex(LoiSo, "chưa có quyết định được chọn"):
            self.so.duyet_lich("B01", lich(), "Dung")
        d = self.so.lich("B02")
        self.assertEqual((d["lich"], d["viec"], d["dot"]), (None, [], []))
        self.assertEqual([x["ho_so"] for x in self.so.cac_lich()["du_an"]], ["B02"])
        self.assertEqual([(x["gia_tri"], x["noi"]) for x in d["xin"]], [("VND 298500000", "slide.pptx trang 6, thuyet-minh.pdf trang 10")])   # hai tệp ghi cùng số thì vẫn là một số

    def test_duyet_lich_la_xong_viec_chot_ke_hoach(self):
        viec = lambda: next(v for v in self.so.thong_bao("B02")["viec"] if v["ma_viec"] == "ke_hoach")  # noqa: E731
        self.assertFalse(viec()["xong"])
        d = self.lap()
        self.assertEqual((d["lich"]["nguoi"], d["lich"]["lan"]), ("Dung", 1))
        self.assertEqual((viec()["xong"], viec()["nguoi"]), (True, "Dung"))

    def test_phai_co_ten_nguoi_duyet(self):
        with self.assertRaisesRegex(LoiSo, "tên người duyệt lịch"):
            self.so.duyet_lich("B02", lich(), " ")
        self.assertIsNone(self.so.lich("B02")["lich"])

    def test_doi_lich_can_ly_do_va_khong_de_len_ban_nguoi_khac_vua_duyet(self):
        cu = self.lap()["lich"]["id"]
        d = lich(giua=45)
        for x, ma in zip(d["dot"], ("D1", "D2", "D3")):
            x["ma"] = ma
        with self.assertRaisesRegex(LoiSo, "lý do đổi lịch"):
            self.so.duyet_lich("B02", d, "Dung")
        with self.assertRaises(LoiDaDoi):
            self.so.duyet_lich("B02", d, "Dung", "đội xin lùi", None)
        moi = self.so.duyet_lich("B02", d, "Mai", "đội xin lùi", cu)
        self.assertEqual((moi["lich"]["lan"], moi["lich"]["ly_do"], moi["ky"][0]["han"]), (2, "đội xin lùi", xa(45)))
        self.assertEqual(self.so.duyet_lich("B02", d, "Mai")["lich"]["lan"], 2)   # bấm lại y hệt thì không ghi thêm
        self.assertEqual([x["viec"] for x in moi["lich_su"]], ["Đổi lịch", "Lập lịch"])

    def test_dot_da_duyet_va_ky_da_nop_thi_khong_doi_duoc(self):
        self.lap()
        self.quyet(1, "duyet")
        self.nop()
        d = lich()
        for x, ma in zip(d["dot"], ("D1", "D2", "D3")):
            x["ma"] = ma
        d["dot"][0]["tien"] -= 1_000_000
        d["dot"][1]["tien"] += 1_000_000
        d["ky"][0]["ten"] = "Báo cáo quý 1"
        with self.assertRaises(LoiSo) as e:
            self.so.duyet_lich("B02", d, "Dung", "chia lại")
        self.assertIn("Đợt 1 đã được duyệt chi", str(e.exception))
        self.assertIn("Báo cáo giữa kỳ đã có báo cáo", str(e.exception))
        self.quyet(1, "giu", "chờ xem lại")   # giữ lại sau khi duyệt: lần duyệt vẫn còn, nên vẫn không đổi được số tiền
        d["ky"][0]["ten"] = "Báo cáo giữa kỳ"
        with self.assertRaisesRegex(LoiSo, "Đợt 1 đã được duyệt chi"):
            self.so.duyet_lich("B02", d, "Dung", "chia lại")

    def test_ma_dot_da_bo_khong_dung_lai(self):
        self.lap()
        d = lich()
        d["dot"], d["ky"] = [{**d["dot"][0], "ma": "D1", "tien": 300_000_000}], []
        self.so.duyet_lich("B02", d, "Dung", "gộp một đợt")
        d = lich()
        d["dot"][0]["ma"] = "D1"
        self.assertEqual([x["ma"] for x in self.so.duyet_lich("B02", d, "Dung", "chia lại")["dot"]], ["D1", "D4", "D5"])


class DiHetVong(Nen):
    def test_bao_cao_duoc_nhan_thi_dot_tien_cho_nguoi_duyet(self):
        self.lap()
        self.assertEqual((self.dot(1)["trang_thai"], self.dot(2)["trang_thai"], self.dot(2)["thieu"]), ("cho_duyet", "cho_bao_cao", ["Báo cáo giữa kỳ"]))
        ma = self.nop()
        ky = self.so.lich("B02")["ky"][0]
        self.assertEqual((ky["trang_thai"], ky["bao_cao"], ky["cho_ngay"], self.dot(2)["trang_thai"]), ("quy_xem", ma, 0, "cho_bao_cao"))
        self.assertIn("quy_xem", [v["loai"] for v in self.so.lich("B02", NAY + timedelta(days=9))["viec"]])
        self.assertEqual(self.so.lich("B02", NAY + timedelta(days=9))["ky"][0]["cho_ngay"], 9)
        self.nhan(ma)
        self.assertEqual((self.dot(2)["trang_thai"], self.dot(2)["ghi"], self.dot(3)["trang_thai"]), ("cho_duyet", None, "cho_bao_cao"))   # máy không tự duyệt
        self.assertEqual((self.dot(2)["cho_dot"], self.dot(2)["duoc"]), ("Đợt 1", ["giu"]))   # đủ báo cáo rồi vẫn phải chờ đợt trước
        self.assertNotIn("Đợt 2", " ".join(v["noi_dung"] for v in self.so.lich("B02")["viec"]))
        with self.assertRaisesRegex(LoiSo, "Đợt 1 chưa được duyệt"):
            self.quyet(2, "duyet")
        self.quyet(1, "duyet")
        self.assertEqual((self.dot(2)["cho_dot"], self.dot(2)["duoc"]), (None, ["duyet", "giu"]))
        self.assertEqual(self.quyet(2, "duyet")["trang_thai"], "da_duyet")
        x = self.quyet(2, "da_chuyen", ngay=NAY.isoformat(), chung_tu="CK-002")
        self.assertEqual((x["trang_thai"], x["ghi"]["chung_tu"], x["duoc"]), ("da_chuyen", "CK-002", ["rut"]))
        d = self.so.lich("B02")
        self.assertEqual((d["tien"]["da_chuyen"], d["tien"]["con_lai"], d["tien"]["chu"]["da_chuyen"]), (135_000_000, 165_000_000, "135 triệu đồng"))
        self.assertEqual([x["viec"] for x in d["lich_su"]], ["Ghi đã chuyển", "Duyệt chi", "Duyệt chi", "Nhận báo cáo", "Nộp báo cáo", "Lập lịch"])

    def test_con_thieu_bao_cao_thi_khong_duyet_duoc_ke_ca_co_ly_do(self):
        self.lap()
        self.quyet(1, "duyet")
        for ly_do in ("", "ứng trước để kịp mua thiết bị"):
            with self.assertRaisesRegex(LoiSo, "chưa nhận xong Báo cáo giữa kỳ"):
                self.quyet(2, "duyet", ly_do)
        self.assertEqual((self.dot(2)["trang_thai"], self.dot(2)["ghi"], self.dot(2)["duoc"]), ("cho_bao_cao", None, ["giu"]))

    def test_giu_bo_giu_va_bo_lan_ghi_nham(self):
        self.lap()
        with self.assertRaisesRegex(LoiSo, "lý do"):
            self.quyet(1, "giu")
        self.assertEqual(self.quyet(1, "giu", "chờ hợp đồng")["trang_thai"], "dang_giu")
        self.assertEqual(self.quyet(1, "rut", "đã có hợp đồng")["trang_thai"], "cho_duyet")
        self.quyet(1, "duyet")
        self.quyet(1, "da_chuyen", ngay=xa(-1), chung_tu="CK-1")
        self.assertEqual(self.quyet(1, "rut", "ghi nhầm đợt")["trang_thai"], "da_duyet")
        self.assertEqual(self.quyet(1, "rut", "chưa ký")["trang_thai"], "cho_duyet")
        self.assertEqual(len(self.so.lich("B02")["lich_su"]), 7)   # ghi nhầm vẫn còn trong nhật ký

    def test_khong_nhay_buoc_va_khong_ghi_ngay_tuong_lai(self):
        self.lap()
        with self.assertRaisesRegex(LoiSo, "chưa ở bước này"):
            self.quyet(1, "da_chuyen", ngay=NAY.isoformat(), chung_tu="CK")
        self.quyet(1, "duyet")
        for ngay, ct in ((xa(1), "CK"), (None, "CK"), ("hôm qua", "CK"), (xa(-1), " ")):
            with self.assertRaises(LoiSo):
                self.quyet(1, "da_chuyen", ngay=ngay, chung_tu=ct)
        with self.assertRaises(LoiSo):
            self.quyet(1, "duyet")
        with self.assertRaises(LoiSo):
            self.quyet(1, "tu_duyet")

    def test_bao_cao_bi_mo_lai_sau_khi_duyet_chi_thi_nhac(self):
        self.lap()
        ma = self.nop()
        self.nhan(ma)
        self.quyet(1, "duyet")
        self.quyet(2, "duyet")
        h = self.so.them_loi(ma, 1, "bao-cao-quy-2.pdf", 1, "Thiếu hóa đơn tập huấn", "dung_la_loi", "An")
        self.so.quyet(ma, 1, "An", "yeu_cau_bo_sung", "thiếu hóa đơn", thu_may=h["thu"], thu_duyet=h["thu"], da_doc=thu.cac_cau(h["thu"]))
        x = self.dot(2)
        self.assertEqual((x["trang_thai"], x["mo_lai"]), ("da_duyet", ["Báo cáo giữa kỳ"]))   # không tự rút lần duyệt của người
        self.assertIn("Xem lại trước khi chuyển", self.so.lich("B02")["viec"][0]["noi_dung"])

    def test_hai_nguoi_cung_bam(self):
        d = self.lap()
        k = {"ho_so": "B02", "dot": "D1", "viec": "duyet", "nguoi": "A", "da_xem": None, "lich_da_xem": d["lich"]["id"]}
        self.goi("quyet", **k)
        self.assertIn("vừa được người khác cập nhật", self.goi("quyet", 409, **{**k, "viec": "giu", "ly_do": "x"})["detail"])

    def test_bao_cao_nop_ngoai_lich_van_hien(self):
        self.nop()   # nộp trước khi có lịch: kỳ "quý 2/2027"
        d = self.lap()
        self.assertEqual(d["ngoai_lich"], ["quý 2/2027"])
        self.assertEqual(d["ky"][0]["trang_thai"], "chua_toi")


class Han(Nen):
    def test_sap_toi_va_qua_han(self):
        self.lap(giua=20)
        loai = lambda n: [(v["loai"], v["gap"]) for v in self.so.lich("B02", NAY + timedelta(days=n))["viec"] if v.get("ky")]  # noqa: E731
        self.assertEqual((loai(0), loai(5)), ([], []))
        self.assertEqual((loai(6), loai(20), loai(21)), ([("bao_cao_sap_toi", False)], [("bao_cao_sap_toi", False)], [("bao_cao_tre", True)]))
        viec = {v["loai"]: v for v in self.so.lich("B02", NAY + timedelta(days=25))["viec"]}
        self.assertEqual(viec["bao_cao_tre"]["noi_dung"], "Báo cáo giữa kỳ quá hạn 5 ngày. Đợt 2 đang chờ báo cáo này")
        self.assertEqual(self.so.lich("B02", NAY + timedelta(days=20))["ky"][0]["con_ngay"], 0)

    def test_nop_tre_tinh_theo_ngay_so_nhan_duoc(self):
        self.lap(giua=-10)
        self.nop()
        self.assertEqual(self.so.lich("B02")["ky"][0]["nop_tre"], 10)

    def test_man_tong_noi_viec_theo_lich(self):
        self.so.duyet_thu("B02", self.so.hoi_dong("B02")["id"], (t := self.so.thong_bao("B02")["thu"])["may"], t["may"], "Dung")
        self.so.sua_viec(next(v["id"] for v in self.so.thong_bao("B02")["viec"] if v["ma_viec"] == "gui_thu"), "Dung", xong=True)
        self.assertIn("báo cáo và chứng từ đầu tiên", tong.mot(self.so, "B02")["viec"])
        self.lap()
        self.assertEqual(tong.mot(self.so, "B02")["viec"], "Quyết Đợt 1, 30 triệu đồng. Đợt này không cần báo cáo")
        self.quyet(1, "duyet")
        self.quyet(1, "da_chuyen", ngay=NAY.isoformat(), chung_tu="CK-1")
        x = tong.mot(self.so, "B02")
        self.assertEqual((x["viec"], x["han"], x["buoc"]), ("Chuẩn bị Báo cáo giữa kỳ", xa(30), "theo_doi"))

    def test_du_an_gap_len_truoc_va_cong_theo_tung_loai_tien(self):
        self.lap(te="HKD", tong=100_000)
        d = self.c.get("/api/dot-tien").json()
        self.assertEqual(d["tong"], [{"tien_te": "HKD", "so_du_an": 1, "tong": "100.000 HKD", "da_chuyen": "0 HKD", "da_duyet": "0 HKD", "cho_duyet": "10.000 HKD"}])
        self.assertEqual((d["mau"]["rieng"], d["nhac_ngay"]), (False, 14))


class ThuNhac(Nen):
    def test_thu_nhac_nguoi_duyet_moi_ghi_va_khong_hua_tien(self):
        self.lap(giua=-3)
        ky = self.so.lich("B02")["ky"][0]
        self.assertIn("Tới nay chúng tôi chưa nhận được báo cáo này", ky["thu_may"])
        self.assertIn("- chứng từ chi", ky["thu_may"])
        self.assertIn("Đợt 2 chỉ được xem xét sau khi", ky["thu_may"])
        self.assertIsNone(ky["nhac"])
        d = self.so.duyet_nhac("B02", "Báo cáo giữa kỳ", ky["thu_may"], ky["thu_may"], "Dung")
        self.assertEqual(d["ky"][0]["nhac"]["nguoi"], "Dung")
        self.assertEqual(d["lich_su"][0]["viec"], "Duyệt thư nhắc")

    def test_cau_nguoi_them_phai_doc_lai_va_cau_hua_tien_thi_chan(self):
        self.lap(giua=5)
        may = self.so.lich("B02")["ky"][0]["thu_may"]
        them = may.replace("Trân trọng", "Đội gọi cho văn phòng nếu cần.\n\nTrân trọng")
        with self.assertRaises(LoiCanDoc) as e:
            self.so.duyet_nhac("B02", "Báo cáo giữa kỳ", may, them, "Dung")
        self.assertEqual(self.so.duyet_nhac("B02", "Báo cáo giữa kỳ", may, them, "Dung", e.exception.cau)["ky"][0]["nhac"]["thu"], them)
        with self.assertRaisesRegex(LoiSo, "hứa"):
            self.so.duyet_nhac("B02", "Báo cáo giữa kỳ", may, may + "\nĐội sẽ được giải ngân ngay.", "Dung")

    def test_het_can_nhac_thi_khong_duyet_duoc(self):
        self.lap(giua=5)
        may = self.so.lich("B02")["ky"][0]["thu_may"]
        self.nop()
        with self.assertRaises(LoiDaDoi):
            self.so.duyet_nhac("B02", "Báo cáo giữa kỳ", may, may, "Dung")
        self.assertIsNone(self.so.lich("B02")["ky"][1]["thu_may"])   # còn xa hạn thì chưa soạn


class SoVoiDoi(Nen):
    def test_so_cua_quy_khac_bang_cua_doi_thi_neu_ca_hai(self):
        """Bảng giả của B02 ghi đã nhận Đợt 1 và Đợt 2, mỗi đợt 120 triệu đồng; quỹ chỉ mới chuyển Đợt 1 là 30 triệu đồng."""
        self.lap()
        self.quyet(1, "duyet")
        self.quyet(1, "da_chuyen", ngay=NAY.isoformat(), chung_tu="CK-1")
        self.nhan(self.nop())
        n = {x["dot"]: x["noi_dung"] for x in self.so.lich("B02")["khac_doi"]}
        self.assertEqual(n["D1"], f"Đợt 1: sổ của quỹ ghi đã chuyển 30 triệu đồng ngày {L._ngay(NAY.isoformat())}, bảng của đội ghi đã nhận 120 triệu đồng")
        self.assertEqual(n["D2"], "Đợt 2: sổ của quỹ chưa ghi chuyển, bảng của đội ghi đã nhận 120 triệu đồng")
        self.assertNotIn("D3", n)
        self.assertTrue(all("trang Giải ngân, dòng" in x for d in self.so.lich("B02")["khac_doi"] for x in d["nguon"]))

    def test_o_chua_ro_thi_khong_ket_luan_va_lan_chuyen_sau_ngay_xet_thi_bo_qua(self):
        dot = [{"ma": "D1", "ten": "Đợt 1", "tien": 10, "trang_thai": "da_chuyen", "ghi": {"ngay": "2027-05-02"}}]
        self.assertEqual(L.so_voi_doi(dot, [{"ten": "Đợt 1", "da_chuyen": None, "chua_ro": True, "nguon": "x"}], "2027-06-01", "HKD"), [])
        self.assertEqual(L.so_voi_doi(dot, [], "2027-05-01", "HKD"), [])
        self.assertIn("chưa ghi đã nhận", L.so_voi_doi(dot, [], "2027-06-01", "HKD")[0]["noi_dung"])
        self.assertEqual(L.so_voi_doi(dot, [{"ten": "đợt 1", "da_chuyen": 10, "chua_ro": False, "nguon": "x"}], "2027-06-01", "HKD"), [])

    def test_canh_bao_va_mau_excel_theo_loai_tien_cua_lich(self):
        self.lap(te="HKD", tong=100_000)
        self.nhan(self.nop())
        kq = self.so.theo_doi("B02")["ket_qua"]
        self.assertTrue(kq["chu"]["da_chuyen"].endswith("HKD"), kq["chu"])
        self.assertNotIn("đồng", " ".join(x["noi_dung"].split(", hồ sơ gốc")[0] for x in kq["canh_bao"]))
        wb = openpyxl.load_workbook(io.BytesIO(mau_trong(self.so.theo_doi("B02"), self.so.lich("B02"))))
        self.assertEqual([(h[0].value, h[1].value, h[4].value) for h in wb["Giải ngân"].iter_rows(min_row=2)], [("Đợt 1", 10_000, None), ("Đợt 2", 45_000, None), ("Đợt 3", 45_000, None)])
        self.assertEqual([h[0].value for h in wb["Báo cáo"].iter_rows(min_row=2)], ["Báo cáo giữa kỳ", "Báo cáo cuối kỳ"])
        self.assertIn("HKD", " ".join(str(h[0].value) for h in wb["Ghi chú"].iter_rows()))

    def test_chua_co_lich_thi_moi_thu_nhu_cu(self):
        self.so.nap_theo_doi("B02", co_san("B02"), "Dung", "2027-09-15", True)
        self.assertEqual(self.so.theo_doi("B02")["ket_qua"]["chu"]["da_chuyen"], "240 triệu đồng")
        self.assertEqual(self.so.lich("B02")["khac_doi"], [])


class QuaManHinh(Nen):
    def test_lap_nhap_khong_ghi_gi_va_duyet_qua_api(self):
        n = self.goi("nhap", tong=100_000, tien_te="HKD", bat_dau="2027-01-31")
        self.assertEqual([x["tien"] for x in n["dot"]], [10_000, 45_000, 45_000])
        self.assertIsNone(self.c.get("/api/dot-tien/B02").json()["lich"])
        self.goi("nhap", 409, tong=0, tien_te="HKD", bat_dau="2027-01-31")
        d = self.goi("lich", ho_so="B02", lich=n, nguoi="Dung", lich_da_xem=None)
        self.assertEqual((d["lich"]["tong"], d["lich"]["tien_te"], d["ky"][0]["han"]), (100_000, "HKD", "2027-04-30"))

    def test_chi_nguoi_ghi_duoc_va_so_chi_them(self):
        """Đi hết đường đọc của mọi màn hình rồi mới đếm: không dòng quyết định nào tự sinh ra."""
        self.lap(giua=-5)
        self.nhan(self.nop())
        for duong in ("/api/dot-tien", "/api/dot-tien/B02", "/api/tong", "/api/theo-doi/B02", "/api/vong", "/api/viec"):
            self.assertEqual(self.c.get(duong).status_code, 200, duong)
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        self.assertEqual(c.execute("SELECT count(*) FROM quyet_dot").fetchone()[0], 0)
        self.assertEqual(c.execute("SELECT count(*) FROM thu_nhac").fetchone()[0], 0)
        with self.assertRaisesRegex(LoiSo, "tên người quyết"):
            self.so.quyet_dot("B02", "D1", "duyet", "")
        self.quyet(1, "duyet")
        for b in ("lich_tien", "quyet_dot"):
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(lenh)

    def test_tai_mau_bo_luat_cua_quy_khoi_nghiep(self):
        r = self.c.get("/mau-bo-luat.xlsx?ma=startup-fund")
        self.assertEqual([h[0].value for h in openpyxl.load_workbook(io.BytesIO(r.content))["Đợt tiền"].iter_rows(min_row=2)], ["Đợt 1", "Đợt 2", "Đợt 3"])
        self.assertEqual(self.c.get("/mau-bo-luat.xlsx?ma=khong-co").status_code, 404)

    def test_hoi_dong_doi_quyet_dinh_dung_luc_mo_danh_sach(self):
        """Dự án vừa bị rút khỏi danh sách được chọn thì chỉ mình nó biến mất, màn hình vẫn mở được."""
        goc, lan = self.so._neu_con_chon, []

        def chen(ma, hom_nay):
            lan.append(ma)
            self.so.ghi_hoi_dong(ma, 1, "khong_duoc_chon", "Chủ tịch thử", "xét lại", "Dung", phan_hoi="Cảm ơn đội.")
            return goc(ma, hom_nay)
        self.so._neu_con_chon = chen
        self.assertEqual(self.so.cac_lich()["du_an"], [])
        self.assertEqual(lan, ["B02"])

    def test_ket_qua_doi_khong_lam_mat_lich(self):
        """Hội đồng quyết lại không chọn thì hết phần theo dõi, chọn lại thì lịch và các lần chi vẫn còn."""
        self.lap()
        self.quyet(1, "duyet")
        self.so.ghi_hoi_dong("B02", 1, "khong_duoc_chon", "Chủ tịch thử", "xét lại", "Dung", phan_hoi="Cảm ơn đội.")
        self.assertEqual(self.so.cac_lich()["du_an"], [])
        self.so.ghi_hoi_dong("B02", 1, "duoc_chon", "Chủ tịch thử", "xét lại lần nữa", "Dung")
        self.assertEqual(self.dot(1)["trang_thai"], "da_duyet")


if __name__ == "__main__":
    unittest.main()
