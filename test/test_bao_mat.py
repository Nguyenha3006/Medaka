"""Bảo mật: trang web lạ không điều khiển được Medaka, tệp giả đuôi không được mở, khóa không lọt lên git."""
import io
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moi_truong  # noqa: E402,F401
from test_ban_ve import Nen  # noqa: E402

import kenh  # noqa: E402

GOC = Path(__file__).resolve().parent.parent
LA = {"Origin": "https://trang-la.example", "Sec-Fetch-Site": "cross-site"}


class TrangLa(Nen):
    def ghi(self, app):
        return [re.sub(r"\{[^}]+\}", "1", r.path) for r in app.routes if "POST" in (getattr(r, "methods", None) or ())]

    def test_moi_lenh_ghi_deu_tu_choi_trang_la(self):
        for may in (self.may, self.cong):
            duong = self.ghi(may.app)
            self.assertTrue(duong)
            for d in duong:
                self.assertEqual(may.post(d, json={}, headers=LA).status_code, 403, d)
                self.assertNotEqual(may.post(d, json={}, headers={"Sec-Fetch-Site": "same-origin"}).status_code, 403, d)
        for d in self.ghi(self.may.app):   # trình duyệt cũ không gửi Sec-Fetch-Site: trang lạ chỉ gửi được kiểu chữ thường, và bị từ chối
            self.assertEqual(self.may.post(d, content="{}", headers={"Content-Type": "text/plain"}).status_code, 422, d)

    def test_ten_may_la_va_nhung_khung(self):
        self.assertEqual(self.may.get("/", headers={"Host": "trang-la.example"}).status_code, 400)
        self.assertEqual(self.may.get("/api/luat").headers["x-frame-options"], "SAMEORIGIN")
        self.assertNotIn("access-control-allow-origin", self.may.get("/api/luat", headers=LA).headers)


class TepGia(unittest.TestCase):
    def test_duoi_anh_ma_ruot_loai_khac(self):
        for ruot in (b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n%%EndComments\n", b"P6 1 1 255\n\x00\x00\x00"):
            with self.assertRaises(kenh.KhongDoi):
                kenh._trang_anh(ruot)

    def test_anh_that_van_mo_duoc(self):
        from PIL import Image
        for loai in ("PNG", "JPEG", "WEBP", "TIFF", "BMP"):
            Image.new("RGB", (40, 30), "white").save(b := io.BytesIO(), loai)
            self.assertEqual(kenh._trang_anh(b.getvalue())[:4], b"%PDF", loai)


class KhoaKhongLenGit(unittest.TestCase):
    def test_env_bi_bo_qua_va_ban_mau_trong(self):
        self.assertIn(".env", (GOC / ".gitignore").read_text(encoding="utf-8").split())
        for dong in (GOC / ".env.example").read_text(encoding="utf-8").splitlines():
            if m := re.match(r"\w*(?:API_KEY|MAT_KHAU|PASSWORD)\w*=(.*)", dong):
                self.assertEqual(m[1].strip(), "", dong.split("=")[0])


if __name__ == "__main__":
    unittest.main()
