"""Chạy: python -m unittest test_subtitles. Phụ đề .srt và .vtt thành trang đọc được, câu trích có giờ phút. Cần Chrome, Edge hoặc LibreOffice."""
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import hidden_text as chu_an
import intake_channels as kenh
from doc_tep import doc_tep
from so_cai import LoiSo
from review_ledger import SoXem

SRT = """1
00:00:03,000 --> 00:00:06,500
Xin chào, đây là <i>Tiếng Quê</i>.

2
00:01:05,200 --> 00:01:09,000
Ứng dụng có 1.860 người dùng
trong tháng 11.

3
00:01:09,000 --> 00:01:12,000
系統已在十二間學校使用。
"""
VTT = """WEBVTT - demo

intro
00:03.000 --> 00:06.500 align:start
Hello, this is the demo.

1:02:03.000 --> 1:02:05.000
<v An>We ran a pilot for 12 weeks.</v>
"""


class PhuDe(unittest.TestCase):
    def test_tach_cau_va_gio(self):
        self.assertEqual(kenh.phu_de(SRT.encode()), [(3, "Xin chào, đây là Tiếng Quê."), (65, "Ứng dụng có 1.860 người dùng trong tháng 11."), (69, "系統已在十二間學校使用。")])
        self.assertEqual(kenh.phu_de(VTT.replace("\n", "\r\n").encode("utf-8-sig")), [(3, "Hello, this is the demo."), (3723, "We ran a pilot for 12 weeks.")])
        self.assertEqual(kenh.phu_de(SRT.encode("utf-16"))[0][0], 3)

    def test_thanh_trang_doc_duoc_moi_phut_mot_trang(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoXem(Path(t) / "so")
            tep, ct = kenh.mo(so, [("demo.srt", SRT.encode()), ("demo.mp4", b"\x00video")])
            self.assertEqual([x[0] for x in tep], ["demo.srt.pdf"])
            self.assertIn("phụ đề", ct["bo_qua"][0]["ly_do"])
            (p := Path(t) / "demo.srt.pdf").write_bytes(tep[0][1])
            dong = [(x["vi_tri"], x["chu"]) for x in chu_an.xet(p.name, tep[0][1], doc_tep(p))]
        chu = lambda n: " ".join(c for v, c in dong if v.startswith(f"trang {n}"))  # noqa: E731
        self.assertIn("[0:03] Xin chào", chu(1))
        self.assertIn("[1:05] Ứng dụng có 1.860 người dùng", chu(2))
        self.assertIn("系統已在十二間學校使用", chu(2))

    def test_tep_phu_de_rong_thi_noi_ro(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t, self.assertRaisesRegex(LoiSo, "phụ đề không có câu nào"):
            kenh.mo(SoXem(Path(t) / "so"), [("rong.vtt", b"WEBVTT\n\n")])


    def test_cau_rat_dai_khong_lam_may_dung(self):
        """Một dòng 150.000 dấu < từng giữ trình duyệt hơn 20 giây, 400.000 dấu thì quá một phút."""
        dau = b"1\n00:00:01,000 --> 00:00:03,000\n"
        cau = kenh.phu_de(dau + b"<" * 150_000)
        self.assertEqual(("".join(c for _, c in cau), {s for s, _ in cau}, max(len(c) for _, c in cau)), ("<" * 150_000, {1}, kenh.CAU_DAI))
        t = time.monotonic()
        with tempfile.TemporaryDirectory() as d:
            kenh.mo(SoXem(Path(d) / "so"), [("a.srt", dau + b"<" * 150_000)])
        self.assertLess(time.monotonic() - t, 20)
        chu = " ".join(f"từ{i}" for i in range(900))
        self.assertEqual(" ".join(c for _, c in kenh.phu_de(dau + chu.encode())), chu)   # cắt ở khoảng trắng, không mất chữ nào

    def test_phu_de_dai_qua_thi_noi_ro(self):
        moi_phut = lambda n: "".join(f"{i // 60:02d}:{i % 60:02d}:00.000 --> {i // 60:02d}:{i % 60:02d}:05.000\ncâu {i}\n\n" for i in range(n)).encode()  # noqa: E731
        self.assertEqual(len(kenh.phu_de(moi_phut(300))), 300)
        for nd in (moi_phut(301), b"00:01.000 --> 00:03.000\n" + b"<" * 200_001):
            with self.assertRaisesRegex(kenh.KhongDoi, "phụ đề dài hơn 5 giờ hoặc 200.000 chữ"):
                kenh.phu_de(nd)
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(LoiSo, "Các tệp phụ đề cộng lại dài hơn 5 giờ"):
            kenh.mo(SoXem(Path(d) / "so"), [(f"{i}.vtt", moi_phut(60 + i)) for i in range(5)])

    def test_nhieu_tep_phu_de_va_tep_hong(self):
        with tempfile.TemporaryDirectory() as d:
            tep, _ = kenh.mo(SoXem(Path(d) / "so"), [(f"{i}.srt", SRT.replace("1.860", str(i)).encode()) for i in range(4)])
            self.assertEqual([t for t, _ in tep], [f"{i}.srt.pdf" for i in range(4)])
            with self.assertRaisesRegex(LoiSo, "rong.vtt: tệp phụ đề không có câu nào đọc được"):
                kenh.mo(SoXem(Path(d) / "so2"), [("a.srt", SRT.encode()), ("rong.vtt", b"WEBVTT\n\n")])


if __name__ == "__main__":
    unittest.main()
