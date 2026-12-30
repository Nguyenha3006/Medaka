"""Bảo mật: trang web lạ không điều khiển được Medaka, tệp giả đuôi không được mở, khóa không lọt lên git."""
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolate_env as moi_truong  # noqa: E402,F401
from test_system_diagram import Nen  # noqa: E402

import hidden_text as chu_an  # noqa: E402
import intake_channels as kenh  # noqa: E402
import intake as nhan  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402
from so_cai import LoiSo  # noqa: E402
from test_intake_channels import CHU, PDF, pdf  # noqa: E402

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
            if d == "/api/tai-khoan/ra":   # đăng xuất không có thân; trang lạ có gửi được thì cũng chỉ làm người dùng phải đăng nhập lại, và đã bị chặn 403 khi có Origin
                continue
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


class DocLau(unittest.TestCase):
    """Tệp lọt qua cửa nhận mà vẫn bắt máy đọc mãi thì phải dừng và nói rõ, không giữ máy của người khác."""

    def doc(self, nd, ten="a.pdf"):
        return nhan._tach([(ten, nd)])

    def test_pdf_ve_long_nhau_va_bang_ma_phong_gia(self):
        hinh = [b"<</Type/XObject/Subtype/Form/BBox[0 0 595 842]/Resources<</Font<</F1 5 0 R>>/XObject<</X%d %d 0 R>>>>/Length %d>>stream\n%s\nendstream" % (i, i, len(nd), nd) for i in range(7, 14) for nd in [b"/X%d Do " % i * 20 if i < 13 else CHU]]
        vat = pdf(CHU + b"/X6 Do", b"").replace(b"<</Font<</F1 5 0 R>>>>", b"<</Font<</F1 5 0 R>>/XObject<</X6 6 0 R>>>>")
        vat = vat.replace(b"trailer", b"".join(b"%d 0 obj%s\nendobj\n" % (i, x) for i, x in enumerate(hinh, 6)) + b"trailer")
        with self.assertRaisesRegex(LoiSo, "^a.pdf: một trang có hơn 150.000 chữ và nét vẽ"):
            self.doc(vat)
        ma = b"begincmap 1 begincodespacerange <00000000> <FFFFFFFF> endcodespacerange 1 beginbfrange <00000000> <0FFFFFFF> <0041> endbfrange endcmap"
        phong = pdf(CHU, b"").replace(b"/BaseFont/Helvetica>>", b"/BaseFont/Helvetica/ToUnicode 6 0 R>>").replace(b"trailer", b"6 0 obj<</Length %d>>stream\n%s\nendstream\nendobj\ntrailer" % (len(ma), ma))
        with self.assertRaisesRegex(LoiSo, "nở ra quá lớn"):
            self.doc(phong)

    def test_het_han_thi_noi_ro_o_ca_hai_luot_doc(self):
        with mock.patch.object(tieng_trung, "HAN_DOC", 0), self.assertRaisesRegex(LoiSo, "^a.pdf: máy đọc quá lâu mà chưa xong"):
            self.doc(PDF)
        with mock.patch.object(tieng_trung, "HAN_DOC", -1), self.assertRaisesRegex(LoiSo, "^a.pdf: máy đọc quá lâu mà chưa xong"):
            chu_an.xet("a.pdf", PDF, [])
        tieng_trung.con_gio()   # ra khỏi lượt đọc thì không còn hạn
        self.assertTrue(self.doc(PDF)[0][2])

    def test_mot_lan_nop_nhieu_tep_co_han_chung(self):
        with mock.patch.object(tieng_trung, "HAN_NOP", 0), self.assertRaisesRegex(LoiSo, "máy đọc quá lâu"):
            nhan._tach([("a.pdf", PDF), ("b.pdf", PDF)])

    def test_kieu_nen_cu_van_doc_dung(self):
        """RunLength và LZW được viết lại để dừng được giữa chừng, nên phải ra đúng như cũ."""
        from pdfminer import runlength
        nd = b"\x04hello\xfe!\x00 \x80bo di"
        self.assertEqual(tieng_trung._gop(tieng_trung._doan_lap(nd)), runlength.rldecode(nd))
        self.assertIn("42 students", self.doc(pdf(bytes([len(CHU) - 1]) + CHU + b"\x80", b"/Filter/RunLengthDecode"))[0][2][0]["chu"])
        with self.assertRaisesRegex(LoiSo, "nở ra quá lớn"):
            self.doc(pdf(b"\x81\0" * 600_000 + b"\x80", b"/Filter/RunLengthDecode"))

    def test_rc4_nhanh_giong_ban_cham(self):
        from pdfminer.arcfour import Arcfour
        for n in (5, 6, 10, 12, 16):
            self.assertEqual(tieng_trung._rc4(bytes(range(n))).decrypt(bytes(70_000)), Arcfour(bytes(range(n))).process(bytes(70_000)))


class ExcelCoOXa(unittest.TestCase):
    """Một chữ ở XFD1048576 làm bộ đọc Excel dựng 17 tỷ ô. Nơi nào nhận tệp Excel tải lên cũng phải từ chối ngay, có câu nói rõ ô nào."""

    def test_bang_diem_giam_khao_so_theo_doi_va_bo_luat(self):
        import rulebook_excel as luat_excel
        import check_score_table as soat_bang
        import tracking_checks as tinh
        from tracking_ledger import SoTheoDoi
        wb, tep = openpyxl.Workbook(), io.BytesIO()
        wb.active["A1"], wb.active["XFD1048576"] = "Họ tên", "x"
        wb.save(tep)
        nd = tep.getvalue()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoTheoDoi(Path(t) / "so")
            for ham in (lambda: soat_bang.Bang(nd), lambda: so.nap_giam_khao(nd, "An", True), lambda: tinh.doc(nd, "a.xlsx"), lambda: luat_excel.doc(nd)):
                with self.assertRaisesRegex(LoiSo, "XFD1048576"):
                    ham()


class KhoaKhongLenGit(unittest.TestCase):
    def test_env_bi_bo_qua_va_ban_mau_trong(self):
        self.assertIn(".env", (GOC / ".gitignore").read_text(encoding="utf-8").split())
        for dong in (GOC / ".env.example").read_text(encoding="utf-8").splitlines():
            if m := re.match(r"\w*(?:API_KEY|MAT_KHAU|PASSWORD)\w*=(.*)", dong):
                self.assertEqual(m[1].strip(), "", dong.split("=")[0])


if __name__ == "__main__":
    unittest.main()
