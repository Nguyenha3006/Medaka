"""Chạy: python -m unittest test_sheet_languages. Bảng Excel mẫu bằng tiếng Anh, tiếng Trung: không sót chữ Việt, điền xong nạp lại thì máy đọc y như bảng tiếng Việt. Không gọi AI."""
import io
import sys
import unittest
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import sheet_languages as bang_tieng
import programmes as chuong_trinh
import translate_text as dich
import rulebook_excel as luat_excel
import app as may_chu
import check_score_table as soat_bang
import build_sample_scores as tao_diem_thu
import build_sample_reports as tao_du_lieu
import build_sample_judges as tao_giam_khao
import tracking_checks as tinh
from fastapi.testclient import TestClient
from test_tracking import Nen

HAI = ("en", "zh")
CHUNG = {"id", "ten", "nguon"}


def chu(noi_dung):
    return [(w.title, o.coordinate, o.value) for w in load_workbook(io.BytesIO(noi_dung)) for h in w.iter_rows() for o in h if isinstance(o.value, str)]


def dien(noi_dung, o):
    """Điền vài ô rồi lưu lại, như người dùng làm trong Excel. o: {(thứ tự trang, ô): giá trị}."""
    wb = load_workbook(io.BytesIO(noi_dung))
    for (t, cho), v in o.items():
        wb.worksheets[t][cho] = v
    wb.save(ra := io.BytesIO())
    return ra.getvalue()


class TuDien(unittest.TestCase):
    def test_nhan_trong_mot_trang_khong_trung_nhau(self):
        tc = [t["ten"] for m in chuong_trinh.cac_ma() for t in chuong_trinh.khuon.nap(m)["tieu_chi"]]
        cac = [{t: [c[1] for c in cot] for t, cot in tinh.TRANG.items()}, {**luat_excel.THE, **luat_excel.THE_TIEN, "Thông tin": [*luat_excel.CHUNG, *luat_excel.TIEN]},
               {"Điểm": [*soat_bang.COT, *tc], "Tổng hợp": ["Hồ sơ", "Trung bình", "Hạng"]}]
        for tieng in HAI:
            for bo in cac:
                self.assertEqual(len({bang_tieng.cau(t, tieng) for t in bo}), len(bo))
                for t, cot in bo.items():
                    self.assertEqual(len({bang_tieng.cau(c, tieng, t) for c in cot}), len(set(cot)), (tieng, t))
                    self.assertLessEqual(len(bang_tieng.cau(t, tieng)), 31)
                    self.assertEqual([c for c in (t, *cot) if dich.con_viet(bang_tieng.cau(c, tieng, t))], [])


class BoLuat(unittest.TestCase):
    def test_khong_sot_chu_viet(self):
        for tieng in HAI:
            for ma in chuong_trinh.cac_ma():
                self.assertEqual([x for x in chu(luat_excel.mau(ma, tieng)) if dich.con_viet(x[2])], [], (tieng, ma))

    def test_nap_lai_ra_cung_mot_bo_luat(self):
        for ma in chuong_trinh.cac_ma():
            goc, loi = luat_excel.doc(luat_excel.mau(ma))
            for tieng in HAI:
                d, loi2 = luat_excel.doc(luat_excel.mau(ma, tieng))
                self.assertEqual(loi2, loi, (ma, tieng))
                self.assertEqual({k: v for k, v in d["muc"].items() if k not in ("tieu-chi", "lich-tien", "nhan-ho-so")}, {k: v for k, v in goc["muc"].items() if k not in ("tieu-chi", "lich-tien", "nhan-ho-so")})
                self.assertEqual([(q["id"], q["gia_tri"]) for q in d["dieu_kien"] if q["truong"] in luat_excel.DIEU_KIEN.values()], [(q["id"], q["gia_tri"]) for q in goc["dieu_kien"] if q["truong"] in luat_excel.DIEU_KIEN.values()])
                self.assertEqual(len(d["dieu_kien"]), len(goc["dieu_kien"]))
                self.assertEqual([p["id"] for p in d["phan_bat_buoc"]], [p["id"] for p in goc["phan_bat_buoc"]])
                self.assertEqual([(t["diem"], x["truong"]) for t, x in zip(d["tieu_chi"], d["muc"]["tieu-chi"])], [(t["diem"], x["truong"]) for t, x in zip(goc["tieu_chi"], goc["muc"]["tieu-chi"])])
                self.assertEqual([m["ngay"] for m in d["moc"]], [m["ngay"] for m in goc["moc"]])
                tien = lambda x: [(k["phan_tram"], k["sau_thang"]) for k in x["muc"].get("lich-tien", {}).get("dot", [])]  # noqa: E731
                self.assertEqual(tien(d), tien(goc))
                if loi == []:
                    ten_dot = [x["ten"] for x in d["muc"].get("lich-tien", {}).get("dot", [])]
                    self.assertTrue(all(k["dot"] in (None, *ten_dot) for k in d["muc"].get("lich-tien", {}).get("ky", [])))

    def test_tra_loi_co_khong_bang_ba_tieng(self):
        for co, khong in (("Có", "Không"), ("Yes", "No"), ("是", "否"), ("有", "沒有")):
            self.assertEqual((luat_excel._co_khong(co), luat_excel._co_khong(khong)), (True, False))


class BangCham(unittest.TestCase):
    TC = chuong_trinh.khuon.nap(chuong_trinh.DANG_CHAY)["tieu_chi"]

    def test_dien_bang_tieng_nao_cung_ra_cung_phieu(self):
        kq = {}
        for tieng, khong in (("vi", "không"), ("en", "No"), ("zh", "沒有")):
            goc = tao_diem_thu.mau_trong("B01", ["Giám khảo thử 1", "Trần Thị Đào"], tieng=tieng)
            if tieng != "vi":
                self.assertEqual({x[2] for x in chu(goc) if dich.con_viet(x[2])}, {"Giám khảo thử 1", "Trần Thị Đào"})   # tên người phải khớp với sổ
            nop = dien(goc, {(0, f"{c}{r}"): v for r in (3, 4) for c, v in zip("CDEFG", (khong, 20, 18 + r, 19, 15))} | {(0, "I3"): "Good evidence"})
            kq[tieng] = soat_bang.doc_bang(nop, self.TC)
        self.assertEqual(kq["en"], kq["vi"])
        self.assertEqual(kq["zh"], kq["vi"])
        phieu, loi = kq["en"]
        self.assertEqual([(p["giam_khao"], p["quan_he"], p["diem"], p["tong_ghi"], p["nhan_xet"][0]) for p in phieu["B01"]], [("Giám khảo thử 1", False, [20, 21, 19, 15], 75, "Good evidence"), ("Trần Thị Đào", False, [20, 22, 19, 15], 76, "")])
        self.assertEqual(loi, {})

    def test_bang_sai_van_bi_bao(self):
        nop = dien(tao_diem_thu.mau_trong("B01", ["An"], tieng="en"), {(0, f"{c}3"): v for c, v in zip("CDEFG", ("Yes", 20, 20, 19, 15))} | {(0, "H3"): 99, (1, "A1"): "Something else"})
        with self.assertRaises(soat_bang.LoiBang):
            soat_bang.doc_bang(nop, self.TC)
        nop = dien(tao_diem_thu.mau_trong("B01", ["An"], tieng="en"), {(0, f"{c}3"): v for c, v in zip("CDEFG", ("No", 20, 20, 19, 15))} | {(0, "H3"): 99})
        self.assertIn("tong_sai", [x["loai"] for x in soat_bang.doc_bang(nop, self.TC)[1]["B01"]])


class QuaMayChu(Nen):
    def test_bang_giam_khao_va_tai_ve(self):
        c = TestClient(may_chu.tao_app(self.so.thu_muc if hasattr(self.so, "thu_muc") else self.tm))
        for tieng in HAI:
            for duong in ("/mau-giam-khao.xlsx", "/mau-bo-luat.xlsx", "/mau-bo-luat.xlsx?ma=startup-fund"):
                r = c.get(duong + ("&" if "?" in duong else "?") + "tieng=" + tieng)
                self.assertEqual(r.status_code, 200, duong)
                self.assertEqual([x for x in chu(r.content) if dich.con_viet(x[2])], [], duong)
            ds = self.so.nap_giam_khao(dien(tao_giam_khao.mau_trong(tieng), {(0, "A3"): f"Chan {tieng}", (0, "B3"): "HKU", (0, "C3"): f"{tieng}@hku.example", (0, "D3"): "education", (0, "E3"): "No" if tieng == "en" else "沒有"}), "An", True)
            self.assertIn(f"Chan {tieng}", [x["ten"] for x in ds])
            self.assertFalse([x for x in ds if x["ten"].startswith(("Example", "例如"))])
        self.assertEqual(c.get("/mau-giam-khao.xlsx?tieng=fr").status_code, 422)


class TheoDoi(unittest.TestCase):
    def test_bang_theo_doi(self):
        d = {"ho_so": "B02", "ten": "ReadAloud HK", "cam_ket": {"total_budget": [{"gia_tri": "HKD 480000", "noi": "slide 4"}], "launch_date": [{"gia_tri": "2027-06", "noi": "slide 5"}]}}
        lich = {"lich": {"tien_te": "HKD"}, "dot": [{"ten": "Đợt 1", "tien": 48000, "ngay": "2027-07-01"}], "ky": [{"ten": "Báo cáo giữa kỳ", "han": "2027-10-01"}]}
        o = {(0, "A2"): "M1", (0, "B2"): "Pilot in two schools", (0, "C2"): date(2027, 9, 30), (0, "D2"): date(2027, 9, 28), (0, "E2"): "M1.pdf", (1, "E2"): 48000, (1, "F2"): date(2027, 7, 2), (1, "G2"): "Lee", (1, "H2"): "pay-1.pdf",
             (2, "A2"): "Software", (2, "B2"): 300000, (3, "A2"): date(2027, 8, 1), (3, "B2"): "Software", (3, "C2"): 20000, (3, "D2"): "inv-1.pdf", (4, "C2"): "not submitted"}
        kq = {t: tinh.doc(dien(tao_du_lieu.mau_trong(d, lich, t), o), "theo-doi.xlsx") for t in ("vi", *HAI)}
        self.assertEqual(kq["en"], kq["vi"])
        self.assertEqual(kq["zh"], kq["vi"])
        self.assertEqual(kq["en"]["Giải ngân"][0]["ten"], "Đợt 1")   # tên đợt lấy từ lịch đã duyệt nên giữ nguyên
        self.assertIsNone(kq["en"]["Báo cáo"][0]["nop"])
        for t in HAI:
            self.assertEqual({x[2] for x in chu(tao_du_lieu.mau_trong(d, lich, t)) if dich.con_viet(x[2])}, {"Đợt 1", "Báo cáo giữa kỳ"})


if __name__ == "__main__":
    unittest.main()
