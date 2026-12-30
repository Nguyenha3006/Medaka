"""Chạy: python -m unittest test_scoring. Mọi điểm ở đây là giả lập."""
import base64
import json
import sqlite3
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh
import scoring_ledger as so_cham
from combine_scores import gop, soat_phieu
from build_sample_pack import quyet_dat
from app import dung_demo, tao_app
from check_score_table import LoiBang, doc_bang
from build_sample_scores import DIEM, khuon, tao
from build_sample_judges import giao_thu

TC = khuon.nap("hk-agents")["tieu_chi"]
CH = chuong_trinh.muc("cham-diem", "hk-agents")
MOT = {"B04": DIEM["B04"]}


def loi_cua(sua, diem=MOT):
    phieu, loi = doc_bang(tao(diem, sua), TC)
    return {(x["loai"], x["noi"]): x["noi_dung"] for ds in loi.values() for x in ds}, phieu


class SoatBang(unittest.TestCase):
    def test_bang_sach_thi_khong_bao_loi(self):
        for diem in (MOT, DIEM):
            self.assertEqual(loi_cua(None, diem)[0], {})

    def test_cong_thuc_tro_nham_cot(self):
        """Loại lỗi có thật ở một bảng chung kết: tổng cộng nhầm cột nên hiện điểm khác."""
        loi, _ = loi_cua(lambda d, t: d.__setitem__("H4", "=SUM(D4:F4)"))
        self.assertIn("thiếu G4", loi["sai_tham_chieu", "trang Điểm, ô H4"])
        self.assertIn("đang hiện 48, tính lại là 61", loi["sai_tham_chieu", "trang Điểm, ô H4"])
        self.assertIn(("tong_sai", "trang Tổng hợp, ô B2"), loi)
        loi, _ = loi_cua(lambda d, t: t.__setitem__("B2", "=AVERAGE('Điểm'!H3:H4)"))
        self.assertIn("thiếu H5", loi["sai_tham_chieu", "trang Tổng hợp, ô B2"])

    def test_cong_thuc_tro_nham_hang_doi_khac(self):
        loi, _ = loi_cua(lambda d, t: t.__setitem__("B3", "=AVERAGE('Điểm'!H3:H5)"), DIEM)
        self.assertIn("đọc nhầm H3, H4, H5", loi["sai_tham_chieu", "trang Tổng hợp, ô B3"])

    def test_go_tay_tong_sai_va_hang_sai(self):
        def sua(d, t):
            d["H3"] = 75
            t["C1"] = "Hạng"
            t["C2"], t["C3"], t["C4"] = 1, 1, 3
        loi, _ = loi_cua(sua, DIEM)
        self.assertIn("đang hiện 75, tính lại là 80", loi["tong_sai", "trang Điểm, ô H3"])
        self.assertIn("đang ghi 1, tính lại là 2", loi["sai_hang", "trang Tổng hợp, ô C3"])
        self.assertNotIn(("sai_hang", "trang Tổng hợp, ô C2"), loi)

    def test_khac_thang(self):
        loi, _ = loi_cua(lambda d, t: d.__setitem__("D2", 20))
        self.assertIn("ghi tối đa 20, thể lệ là 30", loi["khac_thang", "trang Điểm, ô D2"])
        loi, _ = loi_cua(None, {"B04": [DIEM["B04"][0], (8, 7, 9, 6), DIEM["B04"][2]]})
        self.assertIn("thang 10", loi["khac_thang", "trang Điểm, dòng 4"])
        with self.assertRaisesRegex(LoiBang, "tiêu chí khác thể lệ"):
            loi_cua(lambda d, t: d.__setitem__("D1", "Sáng tạo"))

    def test_o_trong_chu_va_vuot_khung(self):
        def sua(d, t):
            d["D3"], d["E4"], d["F5"], d["C5"] = None, "17 điểm", 26, None
        loi, phieu = loi_cua(sua)
        self.assertIn(("bo_trong", "trang Điểm, dòng 5"), loi)
        ra = {(x["loai"], x["noi"]) for x in soat_phieu(phieu["B04"], TC, CH)}
        self.assertLessEqual({("bo_trong", "dòng 3"), ("khong_phai_so", "dòng 4"), ("vuot_khung", "dòng 5")}, ra)

    def test_tep_hong(self):
        with self.assertRaises(LoiBang):
            doc_bang(b"khong phai excel", TC)


class Gop(unittest.TestCase):
    def phieu(self, *ds, **k):
        return [{"dong": i + 3, "giam_khao": f"GK{i}", "quan_he": False, "diem": list(d), "nhan_xet": ["", "", "", ""], "tong_ghi": sum(d), **k} for i, d in enumerate(ds)]

    def test_gop_theo_trong_so_da_cong_bo(self):
        g = gop(self.phieu(*DIEM["B04"]), TC, CH)
        self.assertEqual((g["tong"], g["chenh_tong"]), (71.33, 18.0))
        self.assertEqual([(t["trung_binh"], t["chenh"], t["can_ban"]) for t in g["tieu_chi"]], [(22.0, 4.0, False), (18.0, 2.0, False), (17.33, 10.0, True), (14.0, 2.0, False)])
        self.assertAlmostEqual(g["tieu_chi"][2]["do_lech_chuan"], 5.51)

    def test_dung_nguong_thi_chua_can_ban(self):
        g = gop(self.phieu((20, 20, 20, 10), (20, 20, 20, 16), (20, 20, 20, 12)), TC, CH)
        self.assertEqual((g["tieu_chi"][3]["chenh"], g["tieu_chi"][3]["can_ban"], g["can_ban"]), (6.0, False, False))

    def test_nguoi_co_quan_he_khong_duoc_tinh(self):
        p = self.phieu((20, 20, 20, 10), (20, 20, 20, 10), (20, 20, 20, 10), (0, 0, 0, 0))
        p[3]["quan_he"] = True
        self.assertEqual((gop(p, TC, CH)["tong"], gop(p, TC, CH)["co_quan_he"]), (70.0, 1))
        p[2]["quan_he"] = True
        self.assertIn("thieu_giam_khao", {x["loai"] for x in soat_phieu(p, TC, CH)})

    def test_cham_trung(self):
        p = self.phieu(*DIEM["B04"], DIEM["B04"][0])
        p[3]["giam_khao"] = "GK0"
        self.assertEqual([x["loai"] for x in soat_phieu(p, TC, CH)], ["cham_trung"])

    def test_mot_nguoi_viet_ten_nhieu_kieu_van_la_mot_nguoi(self):
        for ten in ("GIÁM khảo  Thử 0 ", unicodedata.normalize("NFD", "Giám khảo thử 0"), "Giám khảo\u00a0thử 0"):
            p = self.phieu(*DIEM["B04"][:2], DIEM["B04"][2])
            for i, x in enumerate(p):
                x["giam_khao"] = f"Giám khảo thử {i}"
            p[2]["giam_khao"] = ten
            self.assertEqual({x["loai"] for x in soat_phieu(p, TC, CH)}, {"cham_trung", "thieu_giam_khao"}, ten)
            p[2]["quan_he"] = True   # khai quan hệ ở dòng này thì dòng kia cũng không được tính
            self.assertIn("có 1 giám khảo chấm được", " ".join(x["noi_dung"] for x in soat_phieu(p, TC, CH)))

    def test_irt_mac_dinh_tat(self):
        self.assertFalse(CH["hieu_chinh_irt"])
        self.assertNotIn("hieu_chinh", (duong_dan.CHAM_DIEM / "scoring_ledger.py").read_text(encoding="utf-8"))


class QuaSo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"
        dung_demo(self.td)
        self.so, self.c = so_cham.SoCham(self.td), TestClient(tao_app(self.td))

    def nap(self, nd=None, ma_loi=200, **k):
        r = self.c.post("/api/nap-bang", json={"ten": "bang.xlsx", "nguoi": "Chi", "du_lieu_thu": True, "b64": base64.b64encode(nd or tao(MOT)).decode(), **k})
        self.assertEqual(r.status_code, ma_loi, r.text)
        return r.json() if ma_loi == 200 else r.json()["detail"]

    def duyet(self, ma="B04"):
        quyet_dat(self.so, ma)
        self.so.duyet_bo(ma, 1, self.so.bo(ma)["bam"], "An")
        giao_thu(self.so, ma)

    def test_chua_duyet_bo_thi_khong_nhan_diem(self):
        self.nap(ma_loi=409)
        quyet_dat(self.so, "B04")
        self.assertIn("chưa được người duyệt", self.nap(ma_loi=409))
        self.assertIsNone(self.c.get("/api/diem/B04").json())
        self.assertIn("không có trong sổ", self.nap(tao({"X9": DIEM["B04"]}), 409))

    def test_nap_gop_va_kem_bang_chung(self):
        self.duyet()
        self.assertIn("tên người nạp", self.nap(ma_loi=409, nguoi=" "))
        d = self.nap()["ho_so"]["B04"]
        self.assertEqual((d["trang_thai"], d["ket_qua"]["tong"], d["du_lieu_thu"], d["loi"]), ("can_ban", 71.33, True, []))
        bc = d["ket_qua"]["tieu_chi"][2]["bang_chung"]
        self.assertTrue(any("12 tuần" in x["trich"] for x in bc) and any("10 tuần" in x["trich"] for x in bc), bc)
        self.assertNotIn("Giám khảo thử", json.dumps(d, ensure_ascii=False))  # kết quả không mang tên giám khảo

    def test_bang_loi_thi_dung_gop_nhung_giu_diem_goc(self):
        self.duyet()
        d = self.nap(tao(MOT, lambda d, t: d.__setitem__("H4", "=SUM(D4:F4)")))["ho_so"]["B04"]
        self.assertEqual((d["trang_thai"], d["ket_qua"]), ("bang_co_loi", None))
        self.assertEqual(sum(x["loai"] == "tong_sai" and x["noi"].startswith("dòng") for x in d["loi"]), 0)  # một lỗi không báo hai lần
        self.assertEqual(self.nap()["ho_so"]["B04"]["trang_thai"], "can_ban")
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM bang_cham").fetchone(), (2,))
        self.assertEqual(json.loads(c.execute("SELECT diem FROM phieu_cham ORDER BY id LIMIT 1").fetchone()[0]), list(DIEM["B04"][0]))
        for b in so_cham.BANG:
            for lenh in (f"UPDATE {b} SET rowid = rowid", f"DELETE FROM {b}", f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}"):
                with self.assertRaises(sqlite3.IntegrityError, msg=lenh):
                    c.execute(lenh)

    def test_bo_tai_lieu_doi_thi_diem_thanh_cu(self):
        self.duyet()
        self.nap()
        x = self.so.ho_so("B04")["canh_bao"][0]
        self.so.danh_gia("B04", 1, x["id"], "bao_nham", "An")
        self.assertEqual(self.so.diem("B04")["trang_thai"], "cham_ban_cu")
        self.so.quyet("B04", 1, "An", "dat", "xem lại")
        self.so.duyet_bo("B04", 1, self.so.bo("B04")["bam"], "An")
        self.assertEqual(self.so.diem("B04")["trang_thai"], "cham_ban_cu")
        self.assertIn("đã được duyệt lại sau khi giao", self.nap(ma_loi=409))
        giao_thu(self.so, "B04")
        self.assertEqual(self.nap()["ho_so"]["B04"]["trang_thai"], "can_ban")

    def test_chi_nhan_diem_cua_nguoi_duoc_giao(self):
        quyet_dat(self.so, "B04")
        self.so.duyet_bo("B04", 1, self.so.bo("B04")["bam"], "An")
        self.assertIn("chưa phân công", self.nap(ma_loi=409))
        giao_thu(self.so, "B04", ten=("Giám khảo thử 1", "Giám khảo thử 2", "Giám khảo thử 5"))
        d = self.nap()["ho_so"]["B04"]
        self.assertEqual((d["trang_thai"], sorted(x["loai"] for x in d["loi"])), ("bang_co_loi", ["khong_duoc_giao", "thieu_phieu"]))
        self.assertNotIn("Giám khảo thử", json.dumps(d, ensure_ascii=False))
        giao_thu(self.so, "B04")
        self.assertEqual(self.nap()["ho_so"]["B04"]["trang_thai"], "can_ban")
        giao_thu(self.so, "B04", ten=("Giám khảo thử 1", "Giám khảo thử 2", "Giám khảo thử 5"))
        self.assertEqual(self.so.diem("B04")["trang_thai"], "giao_doi")   # đổi người chấm thì điểm cũ không dùng để quyết

    def test_diem_thu_luon_ghi_la_du_lieu_thu(self):
        self.duyet("B03")
        r = self.c.post("/api/nap-diem-thu", json={"ho_so": "B03", "nguoi": "Chi"}).json()["ho_so"]["B03"]
        self.assertEqual((r["du_lieu_thu"], r["trang_thai"]), (True, "da_gop"))


if __name__ == "__main__":
    unittest.main()
