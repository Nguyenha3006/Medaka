"""Điền thử mẫu bằng 5 hồ sơ đã có rồi so với đáp án cũ; và thử các lỗi người điền hay gặp."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import answer_key_template as M  # noqa: E402
import sample_content as noi_dung  # noqa: E402
import build_b_samples as tao_moi  # noqa: E402

NGUOC = {v[0]: k for k, v in M.SO_LIEU.items()}


def dien(d, sua=lambda s2, s3: None):
    """Chép hồ sơ B01–B05 vào d và điền mẫu như một người điền tay."""
    shutil.copytree(M.DAY / "moi" / "ho-so", d / "ho-so")
    M.tao(d / "dap-an.xlsx")
    wb = load_workbook(d / "dap-an.xlsx")
    s1, s2, s3 = [], [], []
    for ma, h in noi_dung.HO_SO.items():
        loi = {(a, b) for a, b in h["loi"]}
        s1.append([ma, h["ten"], "Có", "Có", "Có", "Có", "Không" if ("dieu_kien", "video") in loi else "Có", "Không" if loi else "Có", "An", "Bình"])
        nguon = [("thuyet-minh.pdf", i, t) for i, t in enumerate(h["pdf"], 1)] + [("slide.pptx", i, "\n".join(ds)) for i, (_, ds) in enumerate(h["slide"], 1)]
        for tep, n, chu in nguon:
            for t, g, cum in tao_moi.tach(chu)[1]:
                kieu, dv = M.SO_LIEU[NGUOC[t]][1], None
                if kieu == "tien":
                    g, dv = g[4:], "đồng"
                if kieu == "thang":
                    g = f"{int(g[5:])}/{g[:4]}"
                s2.append([ma, tep, n, NGUOC[t], g, dv, cum])
        for loai, ct in h["loi"]:
            if (loai, ct) == ("dieu_kien", "video") or (loai, ma) == ("trung_ho_so", "B05"):
                continue
            ten = next(k for k, v in M.LOI.items() if v[0] == loai and v[1] in (None, ct) and (v[1] or ct != "so_thanh_vien"))
            s3.append([ma, ten, NGUOC.get(ct), None, None, "x", "B05" if loai == "trung_ho_so" else None])
    sua(s2, s3)
    for ten, ds in (("1 Hồ sơ", s1), ("2 Số liệu", s2), ("3 Lỗi cài sẵn", s3)):
        dau = next(y for y in range(2, 9) if wb[ten].cell(y, 1).value != "VD")
        for y, hang in enumerate(ds, dau):
            for x, v in enumerate(hang, 1):
                wb[ten].cell(y, x).value = v
    wb.save(d / "dap-an.xlsx")
    return M.nhap(d)


class Mau(unittest.TestCase):
    def chay(self, *a):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        return dien(Path(t.name), *a)

    def test_dien_dung_thi_ra_dung_dap_an_cu(self):
        dap, sai = self.chay()
        cu = json.loads((M.DAY / "moi" / "dap-an.json").read_text(encoding="utf-8"))
        self.assertEqual(sai, [])
        self.assertEqual(dap["ten"], cu["ten"])
        self.assertEqual(sorted(map(str, dap["truong"])), sorted(map(str, cu["truong"])))
        self.assertEqual(sorted(dap["loi"]), sorted(cu["loi"]))

    def test_dien_sai_thi_chi_ro_cho(self):
        def sua(s2, s3):
            s2[0][2], s2[1][4], s2[2][6] = 2, "nhiều", "câu tự nghĩ"
            next(h for h in s2 if h[5])[5] = None
            s3[0][2] = None
            s3.append(["B03", "Lỗi khác", None, None, None, "sai chính tả tên tỉnh", None])
        dap, sai = self.chay(sua)
        chu = "\n".join(sai)
        for x in ("nhưng có ở trang 1", "'nhiều' không phải số", "câu chép không có ở trang này", "chưa chọn đơn vị tiền", "chưa chọn số liệu nào", "Hồ sơ B03 ghi là sạch nhưng vẫn có lỗi"):
            self.assertIn(x, chu)
        self.assertEqual(dap["loi_khac"], [["B03", "sai chính tả tên tỉnh"]])


if __name__ == "__main__":
    unittest.main()
