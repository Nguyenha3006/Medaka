"""Lớp tập chấm. Chạy: python -m unittest test_practice_scoring. Bài mẫu, giám khảo và điểm đều giả lập."""
import base64
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh
import practice_ledger as so_tap
import build_sample_judges as tao_giam_khao
import source_pages as trang_goc
from app import dung_demo, tao_app
from so_cai import LoiSo
from tracking_ledger import SoTheoDoi
from review_ledger import LoiDaDoi
from build_sample_scores import khuon, tao

K, TC = "hk-agents", [[t["ten"], t["diem"]] for t in khuon.nap("hk-agents")["tieu_chi"]]
CH = chuong_trinh.muc("cham-diem", K)
G1, G2, G3 = (f"giám khảo thử {i}" for i in (1, 2, 3))
PDF = {t: (so_tap.MAU / t).read_bytes() for t in ("lab-corner-vi.pdf", "lab-corner.pdf")}
CHUAN = [{"diem": x, "ly_do": "lý do thử", "nguon": []} for x in (20, 15, 15, 10)]


def b64(nd):
    return base64.b64encode(nd).decode()


class Tinh(unittest.TestCase):
    def test_lech_va_nguong(self):
        """Tiêu chí 30 điểm, ngưỡng 30%: lệch 9 là chưa quá, 9,5 là quá. Hai phía như nhau."""
        kq = so_tap.so_lech([29, 5.5, 15, 10], CHUAN, TC, CH)
        self.assertEqual([(t["lech"], t["nhieu"]) for t in kq["tieu_chi"]], [(9, False), (-9.5, True), (0, False), (0, False)])
        self.assertTrue(so_tap.so_lech([29.5, 15, 15, 10], CHUAN, TC, CH)["tieu_chi"][0]["nhieu"])
        self.assertEqual((kq["tong"], kq["tong_chuan"], kq["lech_tong"], kq["nhieu_tong"]), (59.5, 60, -0.5, False))
        self.assertTrue(so_tap.so_lech([28, 20, 18, 10], CHUAN, TC, CH)["nhieu_tong"])

    def test_so_le_khong_bi_sai_so(self):
        self.assertEqual(so_tap.so_lech([20.1, 15.2, 15, 10], CHUAN, TC, CH)["lech_tong"], 0.3)

    def test_bai_mau_san_khop_voi_pdf(self):
        """Mỗi điểm chuẩn nằm trong khung, và câu trích tìm được đúng trên trang đã ghi."""
        d = json.loads((so_tap.MAU / "practice.json").read_text(encoding="utf-8"))
        for ma, ds in d["chuan"].items():
            tc = khuon.nap(ma)["tieu_chi"]
            self.assertEqual(len(ds), len(tc), ma)
            for t, x in zip(tc, ds):
                self.assertTrue(0 < x["diem"] < t["diem"])
                self.assertEqual({n["tep"] for n in x["nguon"]}, set(PDF))
                for n in x["nguon"]:
                    self.assertTrue(trang_goc.to_sang(str(so_tap.MAU / n["tep"]), n["trang"], n["trich"]), n["trich"])
        self.assertEqual({trang_goc.so_trang(str(so_tap.MAU / t)) for t in PDF}, {4})


class Nen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.goc = Path(cls.tam.name) / "goc"
        dung_demo(cls.goc)

    @classmethod
    def tearDownClass(cls):
        cls.tam.cleanup()

    def setUp(self):
        import shutil
        self.thu_muc = Path(self.tam.name) / self.id().rsplit(".", 1)[1]
        shutil.copytree(self.goc, self.thu_muc)
        self.so = SoTheoDoi(self.thu_muc)
        self.so.ghi_giam_khao(tao_giam_khao.DS, "Người thử", True)

    def bai(self, bat_buoc=True):
        return self.so.dat_mau_san(bat_buoc, "Phụ trách")["bai"]["id"]

    def nop(self, bai, gk=G1, diem=(19, 15, 20, 9)):
        return self.so.nop_tap(bai, gk, list(diem), [""] * 4, "Phụ trách")


class Lop(Nen):
    def test_chua_co_bai(self):
        l = self.so.lop_tap()
        self.assertIsNone(l["bai"])
        self.assertTrue(l["co_mau_san"])
        self.assertEqual([(t["ten"], t["toi_da"]) for t in l["tieu_chi"]], [tuple(t) for t in TC])
        self.assertTrue(all(t["y"] for t in l["tieu_chi"]))
        with self.assertRaisesRegex(LoiSo, "Chưa mở bài"):
            self.so.ca_lop_tap()

    def test_khong_lo_chuan_truoc_khi_nop(self):
        """Phiếu phải trống: không điểm chuẩn, không lý do, không độ lệch của ai trong màn hình chung."""
        bai = self.bai()
        self.nop(bai, G2)
        chu = json.dumps(self.so.lop_tap(), ensure_ascii=False)
        for cam in ("chuan", "ly_do", "lech_", "Nhận ra dụng cụ", '"lech"'):
            self.assertNotIn(cam, chu.replace('"co_mau_san"', ""))
        with self.assertRaisesRegex(LoiSo, "chỉ hiện sau khi nộp"):
            self.so.ket_qua_tap(G1)

    def test_nop_roi_thay_lech_va_can_cu(self):
        kq = self.nop(self.bai(), diem=(29, 15, 20, 9))
        self.assertEqual((kq["tieu_chi"][0]["lech"], kq["tieu_chi"][0]["nhieu"], kq["trang_thai"]), (10, True, "chua_xem"))
        self.assertIn("phụ huynh", kq["tieu_chi"][0]["ly_do"])
        self.assertEqual([n["tieng"] for n in kq["tieu_chi"][0]["nguon"]], ["vi", "en"])

    def test_moi_nguoi_mot_lan(self):
        bai = self.bai()
        self.nop(bai)
        with self.assertRaisesRegex(LoiSo, "đã thấy điểm chuẩn"):
            self.nop(bai, diem=(1, 1, 1, 1))
        self.assertEqual(self.so.ket_qua_tap(G1)["tong"], 63)

    def test_diem_sai_khung(self):
        bai = self.bai()
        for diem, loi in (((31, 1, 1, 1), "từ 0 đến 30"), ((-1, 1, 1, 1), "từ 0"), ((None, 1, 1, 1), "phải là số"), ((1, 1, 1), "đủ 4"), ((float("nan"), 1, 1, 1), "phải là số")):
            with self.assertRaisesRegex(LoiSo, loi):
                self.nop(bai, diem=diem)
        with self.assertRaisesRegex(LoiSo, "không còn trong danh sách"):
            self.nop(bai, "người lạ")

    def test_xem_xong_va_y_kien(self):
        kq = self.nop(self.bai())
        xong = self.so.xem_xong_tap(kq["id"], "  Tiêu chí 2 nên\n nói rõ hơn ", "Phụ trách")
        self.assertEqual((xong["trang_thai"], xong["y_kien"]), ("xong", "Tiêu chí 2 nên nói rõ hơn"))
        self.assertEqual(self.so.xem_xong_tap(kq["id"], "đổi ý", "Phụ trách")["y_kien"], "Tiêu chí 2 nên nói rõ hơn")
        self.assertEqual({g["khoa"]: g["trang_thai"] for g in self.so.lop_tap()["giam_khao"]}[G1], "xong")

    def test_doi_bai_thi_tap_lai(self):
        cu = self.bai()
        self.nop(cu)
        moi = self.bai()
        self.assertNotEqual(cu, moi)
        self.assertEqual({g["trang_thai"] for g in self.so.lop_tap()["giam_khao"]}, {"chua_tap"})
        with self.assertRaises(LoiDaDoi):
            self.nop(cu, G2)
        with self.assertRaises(LoiDaDoi):
            self.so.cai_tap(cu, False, "Phụ trách")

    def test_ca_lop_cung_lech_mot_phia(self):
        bai = self.bai()
        self.nop(bai, G1, (30, 15, 20, 9))
        self.assertFalse(self.so.ca_lop_tap()["tieu_chi"][0]["cung_phia"])   # một người thì chưa nói lên gì
        self.nop(bai, G2, (29, 15, 20, 9))
        self.nop(bai, G3, (19, 15, 20, 9))
        ca = self.so.ca_lop_tap()
        self.assertEqual([(t["cao"], t["thap"], t["cung_phia"]) for t in ca["tieu_chi"]], [(2, 0, True), (0, 0, False), (0, 0, False), (0, 0, False)])
        self.assertEqual([x["ten"] for x in ca["lam"]], sorted(x["ten"] for x in ca["lam"]))
        for x in ca["lam"]:
            self.assertFalse({"hang", "xep_hang", "trong_so"} & set(x))

    def test_so_chi_them(self):
        kq = self.nop(self.bai())
        self.so.xem_xong_tap(kq["id"], "", "Phụ trách")
        c = sqlite3.connect(self.thu_muc / "so.db")
        for bang in so_tap.BANG:
            for lenh in (f"UPDATE {bang} SET luc = 'x'", f"DELETE FROM {bang}"):
                with self.assertRaises(sqlite3.DatabaseError):
                    c.execute(lenh)
        c.close()


class DatBai(Nen):
    def dat(self, tep=None, chuan=CHUAN, **k):
        return self.so.dat_bai(k.get("ten", "Bài năm trước"), tep or [("bai.pdf", PDF["lab-corner.pdf"], None)], chuan, False, k.get("nguoi", "Phụ trách"), False)

    def test_bai_cua_minh(self):
        chuan = [{**CHUAN[0], "nguon": [{"tep": "bai.pdf", "trang": 2, "trich": " Video is  processed on the phone "}]}, *CHUAN[1:]]
        b = self.dat(chuan=chuan)["bai"]
        self.assertEqual((b["ten"], b["bat_buoc"], b["du_lieu_thu"]), ("Bài năm trước", False, False))
        self.assertEqual(self.nop(b["id"])["tieu_chi"][0]["nguon"][0]["noi"], "bai.pdf trang 2")

    def test_bai_mau_khong_lan_vao_ho_so(self):
        truoc = {h["ho_so"] for h in self.so.cac_ho_so()}
        self.dat()
        self.assertEqual({h["ho_so"] for h in self.so.cac_ho_so()}, truoc)

    def test_khong_dung_ho_so_dang_xet(self):
        t = next(t for h in self.so.cac_ho_so() for t in h["tep"] if t["ten"].endswith(".pdf"))
        with self.assertRaisesRegex(LoiSo, "đang xét trong vòng này"):
            self.dat([("ten-khac.pdf", (self.thu_muc / "tep" / t["bam"]).read_bytes(), None)])
        self.assertIsNone(self.so.lop_tap()["bai"])

    def test_dat_sai(self):
        nd = PDF["lab-corner.pdf"]
        co = lambda **x: [{**CHUAN[0], **x}, *CHUAN[1:]]  # noqa: E731
        for tep, chuan, loi in ((("a.pptx", nd), CHUAN, "không phải PDF"), (("a.pdf", b"hong"), CHUAN, "Không mở được"), (("a.pdf", nd), CHUAN[:3], "đủ 4"), (("a.pdf", nd), co(diem=31), "từ 0 đến 30"),
                                (("a.pdf", nd), co(ly_do="  "), "lý do"), (("a.pdf", nd), co(nguon=[{"tep": "a.pdf", "trang": 5}]), "không có trong bài"), (("a.pdf", nd), co(nguon=[{"tep": "b.pdf", "trang": 1}]), "không có trong bài")):
            with self.assertRaisesRegex(LoiSo, loi):
                self.dat([(*tep, None)], chuan)
        with self.assertRaisesRegex(LoiSo, "cùng tên"):
            self.dat([("a.pdf", nd, None), ("a.pdf", PDF["lab-corner-vi.pdf"], None)])
        self.assertIsNone(self.so.lop_tap()["bai"])


class NhanDiemThat(Nen):
    """Dùng hồ sơ B04 đã duyệt bộ tài liệu và đã giao ba giám khảo thử."""

    def setUp(self):
        super().setUp()
        from build_sample_pack import quyet_dat
        quyet_dat(self.so, "B04")
        b = self.so.bo("B04")
        self.so.duyet_bo("B04", b["phien_ban"], b["bam"], "Người thử")
        tao_giam_khao.giao_thu(self.so, "B04")

    def nap(self):
        return self.so.nap_bang("bang.xlsx", tao({"B04": [(22, 18, 20, 14), (20, 17, 18, 13), (24, 19, 21, 15)]}), "Người thử", True)["ho_so"]["B04"]

    def tap_xong(self, bai, gk):
        self.so.xem_xong_tap(self.nop(bai, gk)["id"], "", "Phụ trách")

    def test_khong_mo_lop_thi_nhu_cu(self):
        self.assertEqual(self.nap()["loi"], [])
        self.assertEqual({g["tap"] for g in self.so.phan_cong("B04")["giam_khao"]}, {None})

    def test_bat_buoc_thi_cho_tap_xong(self):
        bai = self.bai()
        self.tap_xong(bai, G1)
        self.nop(bai, G2)   # đã chấm nhưng chưa đọc chỗ lệch thì chưa tính là xong
        d = self.nap()
        self.assertEqual([(x["loai"], x["noi"]) for x in d["loi"]], [("chua_tap", "dòng 4"), ("chua_tap", "dòng 5")])
        self.assertIsNone(d["ket_qua"])
        self.assertNotIn("Giám khảo thử", json.dumps(d["loi"], ensure_ascii=False))
        p = self.so.phan_cong("B04")
        self.assertTrue(p["tap_bat_buoc"])
        self.assertEqual({g["khoa"]: g["tap"] for g in p["giam_khao"] if g["chon"]}, {G1: "xong", G2: "chua_xem", G3: "chua_tap"})
        self.so.xem_xong_tap(self.so.ket_qua_tap(G2)["id"], "", "Phụ trách")
        self.tap_xong(bai, G3)
        self.assertEqual(self.nap()["loi"], [])

    def test_khong_bat_buoc_thi_chi_nhac(self):
        bai = self.bai()
        self.so.cai_tap(bai, False, "Phụ trách")
        self.assertEqual(self.nap()["loi"], [])
        self.assertEqual({g["tap"] for g in self.so.phan_cong("B04")["giam_khao"]}, {"chua_tap"})

    def test_lech_khong_sua_diem_that(self):
        truoc = self.nap()["ket_qua"]
        bai = self.bai()
        for g in (G1, G2, G3):
            self.so.xem_xong_tap(self.nop(bai, g, (30, 0, 25, 0))["id"], "", "Phụ trách")
        self.assertEqual(self.nap()["ket_qua"], truoc)


class QuaMang(Nen):
    def setUp(self):
        super().setUp()
        self.c = TestClient(tao_app(self.thu_muc, goi=None))

    def test_tron_viec(self):
        l = self.c.post("/api/tap/mau-san", json={"bat_buoc": True, "nguoi": "Phụ trách"}).json()
        self.assertEqual([t["so_trang"] for t in l["bai"]["tep"]], [4, 4])
        anh = self.c.get(f"/trang/{l['bai']['tep'][0]['bam']}/1.png")
        self.assertEqual((anh.status_code, anh.headers["content-type"]), (200, "image/png"))
        self.assertEqual(self.c.get(f"/trang/{l['bai']['tep'][0]['bam']}/9.png").status_code, 404)
        self.assertEqual(self.c.get(f"/api/tap/bai-lam/{G1}").status_code, 409)
        r = self.c.post("/api/tap/nop", json={"bai": l["bai"]["id"], "giam_khao": G1, "diem": [29.5, 15, 20, 9], "ghi_chu": ["", "", "", ""], "nguoi": "Phụ trách"}).json()
        n = r["tieu_chi"][0]["nguon"][0]
        self.assertTrue(n["co_anh"] and n["to_sang"] and n["moc"])
        self.assertNotIn("goc", n)
        self.assertEqual(self.c.post("/api/tap/xem", json={"lam": r["id"], "y_kien": "", "nguoi": "Phụ trách"}).json()["trang_thai"], "xong")
        self.assertTrue(self.c.get("/api/tap/ca-lop").json()["tieu_chi"][0]["nguon"][0]["co_anh"])
        self.assertFalse(self.c.post("/api/tap/cai", json={"bai": l["bai"]["id"], "bat_buoc": False, "nguoi": "Phụ trách"}).json()["bai"]["bat_buoc"])

    def test_tai_bai_len(self):
        yc = {"ten": "Bài cũ", "tep": [{"ten": "bai.pdf", "b64": b64(PDF["lab-corner.pdf"])}], "chuan": CHUAN, "bat_buoc": False, "du_lieu_thu": False, "nguoi": "Phụ trách"}
        self.assertEqual(self.c.post("/api/tap/bai", json=yc).json()["bai"]["tep"][0]["so_trang"], 4)
        r = self.c.post("/api/tap/bai", json={**yc, "nguoi": " "})
        self.assertEqual(r.status_code, 409)


if __name__ == "__main__":
    unittest.main()
