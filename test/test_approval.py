"""Chạy: python -m unittest test_approval. Người duyệt bộ tài liệu, qua API thật của màn hình."""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import check_pack as kiem_ban
from build_sample_pack import NGUOI, doi_khac_nop, quyet_dat
from app import dung_demo, tao_app
from approval_ledger import NHAP, SoDuyet


class Duyet(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"
        dung_demo(self.td)
        self.so, self.c = SoDuyet(self.td), TestClient(tao_app(self.td))

    def duyet(self, ma_loi=200, **k):
        b = self.c.get("/api/bo/B04").json()
        r = self.c.post("/api/duyet-bo", json={"ho_so": "B04", "phien_ban": 1, "nguoi": "An", "bam": b["bam"], **k})
        self.assertEqual(r.status_code, ma_loi, r.text)
        return r.json() if ma_loi == 200 else r.json()["detail"]

    def test_chua_dat_thi_khong_co_bo(self):
        for duong in ("/api/bo/B04", "/ban-nhap/B04/ban_1_trang", "/giam-khao/B04/bo_tai_lieu"):
            self.assertEqual(self.c.get(duong).status_code, 409)

    def test_chua_duyet_thi_giam_khao_khong_lay_duoc(self):
        quyet_dat(self.so, "B04")
        r = self.c.get("/giam-khao/B04/bo_tai_lieu")
        self.assertEqual(r.status_code, 409)
        self.assertIn("chưa được người duyệt", r.json()["detail"])
        self.assertIn(NHAP, self.c.get("/ban-nhap/B04/bo_tai_lieu").text)
        self.assertIn("tên người duyệt", self.duyet(409, nguoi=" "))
        self.assertIn("vừa thay đổi", self.duyet(409, bam="0" * 64))
        self.assertIn("vừa thay đổi", self.duyet(409, phien_ban=2))
        b = self.duyet()
        self.assertEqual((b["trang_thai"], b["duyet"]["nguoi"]), ("da_duyet", "An"))
        for ten in ("ban_1_trang", "bo_tai_lieu"):
            nhap, that = self.c.get(f"/ban-nhap/B04/{ten}").text, self.c.get(f"/giam-khao/B04/{ten}").text
            self.assertNotIn(NHAP, that)
            self.assertRegex(that, r'<span class="duyet">An duyệt ngày \d')
            self.assertTrue(that.endswith(nhap.split(NHAP)[1]))

    def test_doi_danh_gia_hoac_quyet_lai_thi_phai_duyet_lai(self):
        quyet_dat(self.so, "B04")
        self.duyet()
        x = self.so.ho_so("B04")["canh_bao"][0]
        self.so.danh_gia("B04", 1, x["id"], "bao_nham", NGUOI)
        self.assertEqual(self.c.get("/giam-khao/B04/bo_tai_lieu").status_code, 409)  # hồ sơ cần quyết lại
        self.so.quyet("B04", 1, "Bình", "dat", "xem lại rồi")
        self.assertEqual(self.c.get("/api/bo/B04").json()["trang_thai"], "can_duyet_lai")
        self.assertEqual(self.c.get("/giam-khao/B04/bo_tai_lieu").status_code, 409)
        self.assertEqual(self.duyet(nguoi="Bình")["trang_thai"], "da_duyet")
        self.assertEqual(self.duyet(nguoi="Chi")["duyet"]["nguoi"], "Bình")  # bấm lần nữa không ghi thêm
        c = sqlite3.connect(self.td / "so.db")
        self.addCleanup(c.close)
        self.assertEqual(c.execute("SELECT nguoi, length(luc) > 18 FROM duyet_bo ORDER BY id").fetchall(), [("An", 1), ("Bình", 1)])
        for lenh in ("UPDATE duyet_bo SET nguoi = 'x'", "DELETE FROM duyet_bo", "INSERT OR REPLACE INTO duyet_bo SELECT * FROM duyet_bo"):
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(lenh)

    def test_doi_khac_nop_trung_email_thi_bo_da_duyet_van_dung(self):
        """Máy kiểm lại nên mọi cảnh báo có mã mới, nhưng tài liệu giám khảo đọc không khác chữ nào."""
        for kq in ("bao_nham", "hoi_doi"):
            with self.subTest(kq):
                self.setUp()
                quyet_dat(self.so, "B04", {"accuracy": kq, "launch_date": kq})
                truoc = self.duyet()
                doi_khac_nop(self.td)
                h = self.so.ho_so("B04")
                moi = [x for x in h["canh_bao"] if not x["danh_gia"]]
                self.assertEqual(([x["loai"] for x in moi], h["trang_thai"]), (["trung_ho_so"], "can_quyet_lai"))
                self.assertEqual(self.c.get("/giam-khao/B04/bo_tai_lieu").status_code, 409)  # người xem lỗi phải nhìn cảnh báo mới trước đã
                self.so.danh_gia("B04", 1, moi[0]["id"], "bao_nham", NGUOI)
                self.so.quyet("B04", 1, "Bình", "dat", "không phải cùng đội")
                b = self.c.get("/api/bo/B04").json()
                self.assertEqual((b["trang_thai"], b["duyet"]), ("da_duyet", truoc["duyet"]))
                self.assertEqual(self.c.get("/giam-khao/B04/bo_tai_lieu").status_code, 200)

    def test_doi_khac_nop_truoc_khi_duyet_bo(self):
        """Đánh giá cũ gắn với mã cảnh báo cũ. Phần kiểm phải nhận ra, không báo thiếu một bên của mâu thuẫn."""
        quyet_dat(self.so, "B04", {"accuracy": "bao_nham"})
        doi_khac_nop(self.td)
        quyet_dat(self.so, "B04", giu=True)
        self.assertEqual(self.duyet()["trang_thai"], "da_duyet")

    def test_ten_du_an_bat_dau_bang_ngoac(self):
        """Tên chỉ là chữ. Dấu [ hay " ở đầu không biến nó thành dữ liệu kiểu khác."""
        for g in ("[Edu] Sao Mai", '"Sao Mai" cho em', "{a}", "Sao Mai"):
            self.assertEqual(kiem_ban._trong_so(g), g)

    def test_ban_in_khong_chay_duoc_ma(self):
        quyet_dat(self.so, "B04")
        self.assertIn("default-src 'none'", self.c.get("/ban-nhap/B04/ban_1_trang").headers["content-security-policy"])
        self.assertEqual(self.c.get("/ban-nhap/B04/la").status_code, 404)
        self.assertEqual(self.c.get("/chung.py").status_code, 404)


if __name__ == "__main__":
    unittest.main()
