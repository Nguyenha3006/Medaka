"""Chạy: python -m unittest test_kenh. Nhận hồ sơ qua email, tệp nén và các loại tệp khác PDF, PPTX, XLSX. Không gọi AI, không cần LibreOffice."""
import io
import sys
import tempfile
import unittest
import zipfile
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import moi_truong  # noqa: E402,F401
import duong_dan  # noqa: E402
import kenh
import may_chu
import nhan
import tiep_nhan
from fastapi.testclient import TestClient
from so_cai import LoiSo
from so_theo_doi import SoTheoDoi

PDF = next((duong_dan.HO_SO_MAU / "B03").glob("*.pdf")).read_bytes()
EML = duong_dan.DEMO / "hop-nhan" / "HK018-readaloud.eml"




def nen_ten(tep):
    ra = io.BytesIO()
    with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
        for ten, nd in tep:
            z.writestr(ten, nd)
    return ra.getvalue()


def thu(tieu_de="[HK042] - AI Agent Challenge Proposal Submission", *dinh_kem):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"] = "Đội thử <doi@vi-du.example>", tieu_de, "Mon, 21 Dec 2026 16:42:00 +0800"
    m.set_content("Gửi ban tổ chức hồ sơ.")
    for ten, nd in dinh_kem:
        m.add_attachment(nd, maintype="application", subtype="octet-stream", filename=ten)
    return m.as_bytes()


def anh(mau="white"):
    ra = io.BytesIO()
    Image.new("RGB", (300, 200), mau).save(ra, "PNG")
    return ra.getvalue()


class Kenh(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name) / "so"
        self.so = SoTheoDoi(self.tm)
        self.so.duyet_luat(self.so.luat()["bam"], "Trưởng ban thử")

    def mo(self, *cac):
        return kenh.mo(self.so, list(cac))

    def test_tep_thuong_giu_nguyen_tung_byte(self):
        tep, ct = self.mo(("a.pdf", PDF))
        self.assertEqual(tep, [("a.pdf", PDF)])
        self.assertEqual((ct["bo_qua"], ct["thu"], ct["tep"][0]["da_doi"]), ([], None, False))

    def test_email_lay_tep_dinh_kem_nguoi_gui_va_ma(self):
        nd = thu("[HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF), ("clip.mp4", b"0" * 50))
        tep, ct = self.mo(("thu.eml", nd))
        self.assertEqual([t for t, _ in tep], ["a.pdf"])
        self.assertIn("doi@vi-du.example", ct["thu"]["gui"])
        self.assertEqual(ct["thu"]["luc"], "2026-12-21T16:42:00+08:00")
        self.assertEqual([x["ten"] for x in ct["bo_qua"]], ["clip.mp4"])
        self.assertTrue((self.tm / "tep" / ct["bo_qua"][0]["bam"]).exists(), "tệp máy bỏ qua vẫn được giữ")
        self.assertEqual(kenh.xem([("thu.eml", nd)])["ma"], "HK042")

    def test_ma_lay_tu_tieu_de(self):
        for tieu_de, ma in (("[HK042] - AI Agent Challenge Proposal Submission", "HK042"), ("Re: [HK042] - AI Agent Challenge Proposal Submission", "HK042"), ("Fwd: HK-042 - AI Agents Challenge Proposal", "HK-042"),
                            ("[A7] hồ sơ dự thi", "A7"), ("Hồ sơ của đội Sao Mai", None), ("[Application Number] - AI Agent Challenge Proposal Submission", None), ("", None), (None, None)):
            self.assertEqual(kenh.ma_goi_y(tieu_de), ma, tieu_de)

    def test_goi_nen_long_nhau_va_ten_trung(self):
        trong = nen_ten([("x/a.pdf", PDF), ("y/a.pdf", PDF + b"\n%khac"), ("__MACOSX/a.pdf", b"rac"), (".DS_Store", b"rac"), ("y/ban-sao.pdf", PDF)])
        tep, ct = self.mo(("ngoai.zip", nen_ten([("trong.zip", trong)])))
        self.assertEqual([t for t, _ in tep], ["a.pdf", "a (2).pdf"])
        self.assertEqual([(x["ten"], x["ly_do"]) for x in ct["bo_qua"]], [("ban-sao.pdf", "giống hệt a.pdf")])

    def test_ten_trong_goi_khong_tro_ra_ngoai(self):
        tep, _ = self.mo(("g.zip", nen_ten([("../../../x.pdf", PDF), ("C:\\Windows\\y.pdf", PDF + b"\n")])))
        self.assertEqual([t for t, _ in tep], ["x.pdf", "y.pdf"])

    def test_goi_hong_qua_lon_qua_sau(self):
        for ten, nd, chu in (("a.zip", b"khong phai zip", "không mở được tệp nén"), ("a.eml", b"", "không phải email"), ("a.zip", nen_ten([(f"{i}.pdf", b"x") for i in range(41)]), "quá 40 tệp")):
            with self.assertRaisesRegex(LoiSo, chu):
                self.mo((ten, nd))
        with mock.patch.object(kenh, "TOI_DA", 1000), self.assertRaisesRegex(LoiSo, "lớn hơn"):
            self.mo(("bom.zip", nen_ten([("a.pdf", b"0" * 5000)])))
        nd = nen_ten([("a.pdf", PDF)])
        for _ in range(3):
            nd = nen_ten([("g.zip", nd)])
        with self.assertRaisesRegex(LoiSo, "quá nhiều lớp"):
            self.mo(("g.zip", nd))

    def test_csv_thanh_bang_tinh_co_so(self):
        tep, ct = self.mo(("kinh-phi.csv", "Khoản;Số tiền\nThiết bị;1200000\nMã;007\nCông thức;=1+1\n".encode("utf-8-sig")))
        self.assertEqual((tep[0][0], ct["tep"][0]["da_doi"]), ("kinh-phi.csv.xlsx", True))
        ws = load_workbook(io.BytesIO(tep[0][1])).active
        self.assertEqual([[c.value for c in h] for h in ws], [["Khoản", "Số tiền"], ["Thiết bị", 1200000], ["Mã", "007"], ["Công thức", "'=1+1"]])

    def test_anh_thanh_mot_trang_pdf(self):
        tep, _ = self.mo(("chup.png", anh()))
        self.assertEqual(tep[0][0], "chup.png.pdf")
        self.assertTrue(tep[0][1].startswith(b"%PDF"))
        with self.assertRaisesRegex(LoiSo, "không mở được ảnh"):
            self.mo(("hong.png", b"abc"))

    def test_nop_lai_y_het_khong_thanh_phien_ban_moi(self):
        cac = [("a.pdf", PDF), ("chup.png", anh()), ("k.csv", b"a,b\n1,2\n")]
        for moi in (True, False):
            x = nhan.ho_so(self.so, "K1", cac)
            self.assertEqual((x["phien_ban"], x["moi"]), (1, moi))
        self.assertEqual(self.so.nguon_nop("K1", 1)["kenh"], "n8n")

    @unittest.skipUnless(duong_dan.trinh_duyet(), "cần Chrome hoặc Edge")
    def test_word_doc_duoc_khi_khong_co_libreoffice(self):
        docx = dict(kenh._email(EML.read_bytes())[0])["proposal.docx"]
        with mock.patch.object(kenh.doi_slide, "libreoffice", lambda: None):
            ten, nd = self.mo(("t.docx", docx))[0][0]
        self.assertEqual(ten, "t.docx.pdf")
        chu = " ".join(d["chu"] if isinstance(d, dict) else str(d) for _, _, ds in nhan._tach([(ten, nd)]) for d in ds)
        for x in ("Daniel Okafor, designer", "860 pupils", "480,000", "sister works at Cyberport"):
            self.assertIn(x, chu)

    def test_word_khong_lay_chu_an_va_chu_da_xoa(self):
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        than = "".join((f"<w:p><w:r>{tt}<w:t>{chu}</w:t></w:r></w:p>" for tt, chu in (("", "Chu thuong &lt;b&gt;"), ("<w:rPr><w:vanish/></w:rPr>", "Chu dat an"), ('<w:rPr><w:color w:val="FFFFFF"/></w:rPr>', "Chu trang")))) \
            + "<w:p><w:del><w:r><w:delText>Da xoa</w:delText><w:t>Da xoa</w:t></w:r></w:del></w:p>"
        html = kenh._html_docx(nen_ten([("word/document.xml", f"<w:document {w}><w:body>{than}</w:body></w:document>")]))
        self.assertIn("Chu thuong &lt;b&gt;", html)
        self.assertNotIn("Chu dat an", html)
        self.assertNotIn("Da xoa", html)
        self.assertIn('color:#FFFFFF;">Chu trang', html)
        with self.assertRaises(kenh.KhongDoi):
            kenh._html_docx(b"khong phai word")

    def test_khong_co_gi_doc_duoc_thi_noi_ro(self):
        with self.assertRaisesRegex(LoiSo, "clip.mp4"):
            self.mo(("clip.mp4", b"0"))
        with self.assertRaisesRegex(LoiSo, "chưa đọc được loại tệp này"):
            self.mo(("a.exe", b"MZ"), ("a.pdf", PDF))
        with mock.patch.object(kenh.doi_slide, "libreoffice", lambda: None), self.assertRaisesRegex(LoiSo, "LibreOffice"):
            self.mo(("a.odt", b"x"))


class HopNhan(unittest.TestCase):
    """Email mẫu đi trọn đường: có trong hộp là máy tự nhận, không ai bấm."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name) / "demo"
        may_chu.dung_demo(self.tm)
        self.so = SoTheoDoi(self.tm)
        self.c = TestClient(may_chu.tao_app(self.tm))

    def test_email_mau_di_tron_nhanh_1_2_3(self):
        tiep_nhan.mot_luot(self.so)
        self.assertEqual(self.c.get("/api/ho-so/HK018").status_code, 409, "bộ luật chưa duyệt thì chưa nhận")
        self.so.duyet_luat(self.so.luat()["bam"], "An")
        tiep_nhan.mot_luot(self.so)
        h = self.c.get("/api/ho-so/HK018").json()
        self.assertEqual([t["ten"] for t in h["tep"]], ["deck.pptx", "proposal.docx.pdf", "budget.csv.xlsx"])
        self.assertLessEqual({"tong_sai", "mau_thuan"}, {x["loai"] for x in h["canh_bao"]}, "lỗi cài sẵn trong email mẫu")
        self.assertFalse(h["ai_loi"], "máy chưa có khóa thì dùng câu AI đã lưu ở mau/demo")
        self.assertLessEqual({"active_users", "pilot_weeks", "so_thanh_vien"}, {x["chi_tieu"] for x in h["canh_bao"]}, "hai lỗi chỉ thấy khi có AI đọc")
        self.assertTrue(all(d.get("noi_ve") for x in h["canh_bao"] for d in x["doc_lai"] or []), "mọi số lệch đều có lời giải thích")
        self.assertEqual((h["nguon_nop"]["kenh"], len(h["nguon_nop"]["bo_qua"])), ("hop_nhan", 2))
        video = h["nguon_nop"]["bo_qua"][1]["bam"]
        r = self.c.get(f"/tep-goc/HK018/{video}")
        self.assertEqual((r.status_code, r.headers["content-type"]), (200, "application/octet-stream"))
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertEqual([self.c.get(x).status_code for x in (f"/tep-goc/B01/{video}", "/tep-goc/HK018/so.db")], [404, 404])


if __name__ == "__main__":
    unittest.main()
