"""Chạy: python -m unittest test_blind_test. Bộ đo trên hồ sơ giả lập, AI là hàm giả."""
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
sys.path.insert(0, str(duong_dan.GOC / "blind-test"))
import blind_test as do_nhom
from ai_doc import LoiAI

GOC = Path(__file__).parents[1]


class DoNhom(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.d = Path(t.name) / "bo"
        for ma in ("B02", "B04"):
            shutil.copytree(duong_dan.HO_SO_MAU / ma, self.d / "ho-so" / ma)
        dap = json.loads((duong_dan.MAU / "moi/dap-an.json").read_text(encoding="utf-8"))
        la = lambda ds: [x for x in ds if x[0] in ("B02", "B04")]  # noqa: E731
        self.dap = {"ten": {k: v for k, v in dap["ten"].items() if k in ("B02", "B04")}, "loi": [*la(dap["loi"]), ["B04", "thieu", "expected_outcomes"]], "loi_khac": [["B04", "lỗi lạ"]], "truong": la(dap["truong"])}
        (self.d / "dap-an.json").write_text(json.dumps(self.dap, ensure_ascii=False), encoding="utf-8")
        self.lan, self.hong = 0, False

    def ai(self, *_, **__):
        self.lan += 1
        if self.hong:
            raise LoiAI("503")
        return {"ket_qua": []}

    def im(self, ham, *a, **k):
        with redirect_stdout(StringIO()) as chu:
            ham(*a, **k)
        return chu.getvalue()

    def test_chay_dung_mot_lan_va_cham_hai_ban(self):
        self.im(do_nhom.khoa, self.d)
        chu = self.im(do_nhom.chay, self.d, self.ai)
        self.assertEqual(self.lan, 4 + 8)  # 4 tệp: bản khóa đọc 1 lượt, bản đang dùng 2 lượt
        self.im(do_nhom.chay, self.d, self.ai)
        self.assertEqual(self.lan, 12)
        self.assertIn("Bản khóa d30b130 | Bản đang dùng", chu)
        kq = self.im(do_nhom.cham, self.d)
        self.assertIn(f"| {len(self.dap['loi']) + 1}".strip("| "), kq)
        self.assertIn("| Thiếu phần, chỉ hỏi | 1 | 1 |", kq)
        self.assertIn("- B04, lỗi lạ", (self.d / "ket-qua/ket-qua.md").read_text(encoding="utf-8"))

    def test_ai_hong_thi_duoc_chay_lai(self):
        self.im(do_nhom.khoa, self.d)
        self.hong = True
        self.assertIn("| Hồ sơ AI chưa đọc được | 2 | 2 |", self.im(do_nhom.chay, self.d, self.ai))
        self.hong = False
        self.assertIn("| Hồ sơ AI chưa đọc được | 0 | 0 |", self.im(do_nhom.chay, self.d, self.ai))
        self.assertEqual(len((self.d / "ket-qua/thoi-gian.jsonl").read_text(encoding="utf-8").splitlines()), 8)

    def test_doi_sau_khi_khoa_thi_dung(self):
        with self.assertRaisesRegex(SystemExit, "chưa khóa"):
            do_nhom.chay(self.d, self.ai)
        self.im(do_nhom.khoa, self.d)
        with self.assertRaisesRegex(SystemExit, "đã khóa"):
            do_nhom.khoa(self.d)
        (self.d / "dap-an.json").write_text(json.dumps({**self.dap, "loi": []}), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "dap_an"):
            do_nhom.chay(self.d, self.ai)
        self.assertEqual(self.lan, 0)

    def test_soat_thong_tin_that(self):
        from pptx import Presentation
        self.assertEqual(do_nhom.thong_tin_that(self.d), [])
        p = Presentation()
        o = p.slides.add_slide(p.slide_layouts[6]).shapes.add_textbox(0, 0, 9000000, 900000)
        o.text_frame.text = "Liên hệ: doi.thi@" + "truong.edu.vn"
        p.save(self.d / "ho-so/B04/them.pptx")
        self.assertEqual(len(do_nhom.thong_tin_that(self.d)), 1)


if __name__ == "__main__":
    unittest.main()
