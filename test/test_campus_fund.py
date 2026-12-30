"""Quỹ khởi nghiệp của trường đi trọn 10 bước bằng tiếng Anh và đô la Hong Kong: từ bộ luật Excel tới lúc giữ đợt tiền cuối."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DAY = Path(__file__).parent


class QuyTruong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(t.cleanup)
        env = {k: v for k, v in os.environ.items() if k != "MEDAKA_THU"} | {"MEDAKA_DU_LIEU": t.name, "PYTHONUTF8": "1"}   # chương trình đang mở chỉ đọc lúc khởi động, nên mở vòng ở một tiến trình riêng
        chay = lambda lenh: subprocess.run([sys.executable, "-W", "ignore", str(DAY / "campus_round.py"), lenh], env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)  # noqa: E731
        cls.mo = chay("mo")
        cls.chay = chay("chay")
        if cls.chay.returncode:
            raise AssertionError(cls.mo.stdout + cls.mo.stderr + cls.chay.stderr[-3000:])
        cls.kq = json.loads(cls.chay.stdout)

    def test_bo_luat_tieng_anh_mo_duoc_vong(self):
        r = json.loads(self.mo.stdout)
        self.assertEqual((r["loi"], r["ma"]), ([], "campus-fund-2027"))
        self.assertEqual(len(r["luu_y"]), 4, "bốn điều kiện máy không tự kiểm được phải nói ra trước khi mở vòng")

    def test_bat_dung_loi_cai_trong_ho_so(self):
        co = [tuple(x) for x in self.kq["canh_bao"]]
        self.assertIn(("tong_sai", "budget"), co)
        self.assertIn(("mau_thuan", "active_users"), co)
        self.assertNotIn("thieu", [x[0] for x in co], "ba phần bắt buộc đều có trong slide")

    def test_diem_lech_va_thu(self):
        self.assertEqual(self.kq["diem"]["can_ban"], ["Innovation and technology"])
        self.assertTrue(self.kq["thu_duyet"])
        for chu in ("Dear HS1 team", "465,000", "480,000", "350 people", "210 people", "Yearly funding ceiling (HK$): 1,500,000"):
            self.assertIn(chu, self.kq["thu"])
        self.assertNotRegex(self.kq["thu"], "[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]")

    def test_tien_chi_theo_bao_cao(self):
        self.assertEqual([x[:2] for x in self.kq["lich"]["dot"]], [["First payment", 144000], ["Second payment", 192000], ["Final payment", 144000]])
        self.assertEqual(self.kq["dot_1"][0], 200)
        self.assertEqual((self.kq["dot_2_khi_chua_co_bao_cao"][0], self.kq["dot_2_khi_chua_nhan_bao_cao"][0]), (409, 409))
        self.assertEqual((self.kq["dot_2"][0], self.kq["dot_cuoi"][0]), (200, 409))

    def test_hoa_don_khac_bang(self):
        cb = self.kq["theo_doi"]["canh_bao"]
        self.assertEqual([x[0] for x in cb], ["chung_tu_lech"])
        self.assertIn("inv-2.pptx", cb[0][2])
        self.assertEqual(self.kq["theo_doi"]["chung_tu"], {"dong": 3, "da_so": 3, "khop": 2, "can_xem": {}})


if __name__ == "__main__":
    unittest.main()
