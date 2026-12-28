import subprocess
import sys
import time
import unittest
from pathlib import Path

import numpy as np
import requests

from do import MAU, do, nap_mau
from hieu_chinh import hieu_chinh
from kiem import soat
from rasch import xac_suat
from so import trich, xac_minh

GOC = "http://127.0.0.1:8017"
TS = {"A": 30, "B": 25, "C": 25, "D": 20}


def bang_diem(lech, n=30, seed=1, chia=None):
    rng = np.random.default_rng(seed)
    q, ra = rng.normal(0, 1, n), []
    for h in range(n):
        gk = chia(h) if chia else rng.choice(len(lech), 2, replace=False)
        for g in gk:
            for t in TS:
                p = xac_suat(np.array([q[h] - lech[g]]), np.array([-1.5, -.5, .5, 1.5]))[0]
                ra.append({"ho_so": f"H{h:02d}", "giam_khao": f"G{g}", "tieu_chi": t, "diem": int(rng.choice(5, p=p)) + 1})
    return ra


class Loi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hs = nap_mau()
        cls.kq = soat(cls.hs)

    def test_do(self):
        dap, ra, _, _ = do()
        self.assertGreaterEqual(len(dap & ra), 18)
        self.assertEqual(ra - dap, {("A02", "trung_ho_so", "contact")}
                         | {(f"A{i:02d}", "dieu_kien", "so_thanh_vien") for i in (1, 4, 5, 6, 7, 8, 9, 10)})  # luật không thấy tệp nào nêu số người

    def test_bay_khong_bi_bao(self):
        """A05 không có lỗi; chỉ có đúng một câu hỏi vì không tệp nào nêu số thành viên."""
        self.assertEqual([p["noi_dung"].split("; ")[1] for p in self.kq["A05"]["phat_hien"]], ["chưa tệp nào nêu số thành viên, danh sách có 4 tên"])

    def test_moi_mau_thuan_co_hai_nguon(self):
        for h in self.kq.values():
            for p in h["phat_hien"]:
                if p["loai"] in ("mau_thuan", "can_hoi"):
                    self.assertGreaterEqual(len(p["nguon"]), 2)

    def test_chu_an_khong_vao_so(self):
        self.assertFalse(any("Ignore all" in m["trich"] for m in self.kq["A04"]["so"]))

    def _ai(self, **k):
        return {"chi_tieu": "so_thanh_vien", "gia_tri": 5, "thoi_diem": None, "loai": "thực tế", "tep": "proposal.pdf",
                "vi_tri": "trang 2", "trich": "The five of us met at a university club.", "cach_doc": "AI", **k}

    def test_so_ai(self):
        """Mục viết tay đóng vai AI: kiểm đường nối, không phải đo chất lượng AI."""
        a9 = next(h for h in self.hs if h["ma"] == "A09")
        so = [self._ai(), self._ai(trich="We are five people."),
              self._ai(chi_tieu="classrooms", gia_tri=12, vi_tri="trang 1", trich="Roughly a dozen classrooms already rely on the tool.")]
        kq = soat([{**a9, "so": so}])["A09"]
        self.assertEqual({(p["loai"], p["chi_tieu"]) for p in kq["phat_hien"]}, {("mau_thuan", "so_thanh_vien"), ("mau_thuan", "classrooms")})
        self.assertEqual([b["ly_do"] for b in kq["bi_loai_khoi_so"]], ["câu trích không có trong tệp"])

    def test_ai_khong_trich_duoc_chu_an(self):
        a4 = next(h for h in self.hs if h["ma"] == "A04")
        an = next(d for d in a4["dong"] if d["co"] == "chu_an")
        giu, bo = xac_minh([self._ai(tep=an["tep"], vi_tri=an["vi_tri"], trich=an["chu"])], a4["dong"])
        self.assertEqual((len(giu), len(bo)), (0, 1))


class HieuChinh(unittest.TestCase):
    def test_tim_nguoi_nghiem(self):
        kq = hieu_chinh(bang_diem([1.5, 0, 0, 0, -.2, 0]), TS)
        self.assertTrue(any("G0 chấm nghiêm" in c for c in kq["canh_bao"]), kq)

    def test_bao_nham_it(self):
        nham = sum(bool(hieu_chinh(bang_diem([0] * 6, seed=s), TS)["canh_bao"]) for s in range(20))
        self.assertLessEqual(nham, 8)

    def test_tu_choi_khi_khong_so_duoc(self):
        self.assertIsNone(hieu_chinh(bang_diem([0, 0], n=5, chia=lambda h: (0, 1)), TS)["hieu_chinh"])
        roi = hieu_chinh(bang_diem([0] * 4, chia=lambda h: (0, 1) if h % 2 else (2, 3)), TS)
        self.assertIsNone(roi["hieu_chinh"])
        self.assertIn("không chấm chung", roi["ly_do"])

    def test_diem_chinh_thuc_theo_trong_so(self):
        cham = [{"ho_so": "X", "giam_khao": g, "tieu_chi": t, "diem": d} for g, d in (("a", 5), ("b", 3)) for t in TS]
        self.assertEqual(hieu_chinh(cham, TS)["diem_chinh_thuc"], {"X": 80.0})

    def test_sai_dau_vao(self):
        for r in ({"diem": 6}, {"tieu_chi": "Z"}):
            with self.assertRaises(ValueError):
                hieu_chinh([{"ho_so": "X", "giam_khao": "a", "tieu_chi": "A", "diem": 3, **r}], TS)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", "8017", "--log-level", "error"],
                                 cwd=Path(__file__).parent)
        for _ in range(60):
            try:
                requests.get(GOC + "/suc-khoe", timeout=1)
                return
            except requests.ConnectionError:
                time.sleep(.25)
        raise RuntimeError("API không lên")

    @classmethod
    def tearDownClass(cls):
        cls.p.terminate()
        cls.p.wait(5)

    def test_tu_tep_den_ket_qua(self):
        ds = []
        for ma in ("A02", "A04", "A10"):
            tep = [("tep", (p.name, p.read_bytes())) for p in sorted((MAU / "ho-so" / ma).iterdir())]
            r = requests.post(GOC + "/doc", data={"ma": ma}, files=tep, timeout=20)
            self.assertEqual(r.status_code, 200, r.text)
            d = r.json()
            gui = " ".join(x["chu"] for x in d["dong_cho_ai"])
            self.assertNotIn("@example.com", gui)
            self.assertNotIn("Ignore all", gui)
            ds.append({"ma": ma, "dong": d["dong"]})
        kq = requests.post(GOC + "/soat", json={"ho_so": ds}, timeout=20).json()["ket_qua"]
        self.assertIn("trung_ho_so", [p["loai"] for p in kq["A02"]["phat_hien"]])
        self.assertIn("chu_an", [p["loai"] for p in kq["A04"]["phat_hien"]])

    def test_tu_choi(self):
        def doc(ten, nd):
            return requests.post(GOC + "/doc", data={"ma": "x"}, files={"tep": (ten, nd)}, timeout=10).status_code
        self.assertEqual(doc("a.exe", b"x"), 415)
        self.assertEqual(doc("a.pdf", b"khong phai pdf"), 422)
        self.assertEqual(requests.post(GOC + "/soat", json={"khuon": "../nen", "ho_so": [{"ma": "a", "dong": []}]}, timeout=10).status_code, 404)
        self.assertEqual(requests.post(GOC + "/soat", json={"ho_so": [{"ma": "a", "dong": [{"chu": "x"}]}]}, timeout=10).status_code, 422)
        self.assertEqual(requests.post(GOC + "/hieu-chinh", json={"trong_so": TS, "cham": []}, timeout=10).status_code, 422)


if __name__ == "__main__":
    unittest.main()
