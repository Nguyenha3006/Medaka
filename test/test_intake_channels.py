"""Chạy: python -m unittest test_intake_channels. Nhận hồ sơ qua email, tệp nén và các loại tệp khác PDF, PPTX, XLSX. Không gọi AI, không cần LibreOffice."""
import base64
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from email import message_from_bytes, policy
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import intake_channels as kenh
import app as may_chu
import intake as nhan
import auto_intake as tiep_nhan
from fastapi.testclient import TestClient
from so_cai import LoiSo
from tracking_ledger import SoTheoDoi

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
        for _ in range(5):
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

    def test_libreoffice_hong_thi_noi_ro_ly_do(self):
        docx = dict(kenh._email(EML.read_bytes())[0])["proposal.docx"]
        for loi, cau in ((kenh.doi_slide.QuaBoNho("x"), "cần hơn 2,5 GB bộ nhớ"), (subprocess.TimeoutExpired("soffice", 180), "hơn 3 phút chưa xong"), (subprocess.CalledProcessError(1, "soffice"), "máy không mở được tệp này")):
            with self.subTest(cau), mock.patch.object(kenh.doi_slide, "libreoffice", lambda: "soffice"), mock.patch.object(kenh.doi_slide, "doi_tep", side_effect=loi):
                with self.assertRaisesRegex(LoiSo, cau):
                    self.mo(("t.docx", docx))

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


def pdf(noi_dung, kieu=b"/Filter/FlateDecode", anh=b""):
    """PDF một trang. anh: phần khai và ruột của một ảnh vẽ trên trang."""
    vat = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>%s>>>>" % (b"/XObject<</I 6 0 R>>" if anh else b""),
           b"<<%s/Length %d>>stream\n%s\nendstream" % (kieu, len(noi_dung), noi_dung), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>", *([anh] if anh else [])]
    return b"%PDF-1.6\n" + b"".join(b"%d 0 obj%s\nendobj\n" % (i, x) for i, x in enumerate(vat, 1)) + b"trailer<</Size %d/Root 1 0 R>>\n%%%%EOF" % (len(vat) + 1)


def no(mb):
    x = zlib.compressobj(9)
    return b"".join(x.compress(bytes(2**20)) for _ in range(mb)) + x.flush()


def anh_pdf(rong, cao, ruot, kieu=b"/FlateDecode"):
    return b"<</Type/XObject/Subtype/Image/BitsPerComponent 8/ColorSpace/DeviceGray/Width %d/Height %d/Filter%s/Length %d>>stream\n%s\nendstream" % (rong, cao, kieu, len(ruot), ruot)


CHU = b"BT /F1 12 Tf 60 780 Td (We tested with 42 students) Tj ET\n"


def van_phong(phan, loai, cac):
    """Tệp Office chỉ có mục lục và các phần cần thử."""
    khai = f'<Types><Override PartName="/{phan}" ContentType="application/vnd.openxmlformats-officedocument.{loai}.main+xml"/></Types>'.encode()
    ra = io.BytesIO()
    with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
        for ten, nd in (("[Content_Types].xml", khai), *cac):
            z.writestr(ten, nd)
    return ra.getvalue()


class TepNo(unittest.TestCase):
    """Tệp nhỏ bung ra hàng GB phải bị từ chối trước khi mở, tệp lớn thật thì vẫn nhận."""

    def tu_choi(self, ten, nd, cau):
        with self.assertRaisesRegex(LoiSo, f"^{ten}: .*{cau}"):
            kenh._mo_goi([(ten, nd)])

    def test_goi_office_co_them_byte_phia_truoc(self):
        bom = nen_ten([("ppt/media/a.png", bytes(210 * 2**20))])
        for dau in (b"", b"rac", b"%PDF-1.4 " + bytes(9)):
            self.tu_choi("a.pptx", dau + bom, "quá lớn")
        self.tu_choi("b.xlsx", nen_ten([("xl/media/anh.png", b"<x>" + b" " * (41 * 2**20))]), "quá lớn")   # phần chữ đội tên ảnh

    def test_pdf_no_lon(self):
        x = no(150)
        for ten, nd in {"một lớp": pdf(x), "hai lớp": pdf(zlib.compress(x)), "ASCII85": pdf(base64.a85encode(x) + b"~>"), "thập lục phân": pdf(x.hex().encode() + b">"), "tên kiểu nén lạ": pdf(x, b"/Filter/Fl#61teDecode"), "bị cắt đuôi": pdf(x[:-9])}.items():
            with self.subTest(ten):
                self.tu_choi("a.pdf", nd, "nở ra quá lớn")

    def test_pdf_co_anh_qua_lon(self):
        self.tu_choi("a.pdf", pdf(CHU, b"", anh_pdf(30000, 30000, no(1))), "điểm ảnh")
        self.tu_choi("a.pdf", pdf(CHU, b"", anh_pdf(1, 1, no(1)).replace(b"/Width 1/Height 1", b"/Width 7 0 R/Height 7 0 R")).replace(b"trailer", b"7 0 obj 30000 endobj trailer"), "điểm ảnh")
        ra = io.BytesIO()
        Image.new("L", (64, 64)).save(ra, "JPEG")
        self.tu_choi("a.pdf", pdf(CHU, b"", anh_pdf(64, 64, ra.getvalue().replace(b"\x00\x40\x00\x40", b"\xea\x60\xea\x60", 1), b"/DCTDecode")), "điểm ảnh")   # khai nhỏ, ruột ảnh ghi 60000 x 60000
        for nd in (pdf(CHU, b""), pdf(zlib.compress(CHU)), pdf(CHU, b"", anh_pdf(9933, 14043, no(134))), PDF):   # ảnh cuối là bản quét khổ A0
            kenh._mo_goi([("a.pdf", nd)])

    def test_anh_nhieu_diem(self):
        for kieu, w, h, nhan in (("PNG", 13000, 13000, False), ("TIFF", 9000, 9000, False), ("PNG", 8000, 6000, True), ("JPEG", 12000, 9000, True)):
            ra = io.BytesIO()
            Image.new("L", (w, h)).save(ra, kieu, **({"compression": "tiff_lzw"} if kieu == "TIFF" else {}))
            with self.subTest(kieu + str(w)):
                if nhan:
                    self.assertTrue(kenh._trang_anh(ra.getvalue()).startswith(b"%PDF"))
                else:
                    with self.assertRaisesRegex(kenh.KhongDoi, "64 triệu điểm ảnh"):
                        kenh._trang_anh(ra.getvalue())

    def test_bang_qua_nhieu_o(self):
        hang = b"".join(b'<row r="%d"><c r="A%d"><v>1</v></c></row>' % (i, i) for i in range(1, 100_002))
        self.tu_choi("b.xlsx", nen_ten([("xl/worksheets/sheet1.xml", b"<worksheet><sheetData>" + hang + b"</sheetData></worksheet>")]), "100.000 ô")
        for nd, cau in ((b"1,2\n" * 50_001, "100.000 ô"), (b"," * 20_000, "16.384 cột"), (b"a" * 200_000, "32.767 chữ"), (b'ten,"' + b"a,b\n" * 9000, "32.767 chữ")):
            with self.assertRaisesRegex(kenh.KhongDoi, cau):
                kenh._bang_csv(nd)
        self.assertEqual(load_workbook(io.BytesIO(kenh._bang_csv(b"ten,so\nBan\0h,5\n"))).active["A2"].value, "Banh")

    def test_qua_nhieu_the(self):
        """Thẻ trống nén được cả nghìn lần: vài chục kB làm openpyxl và LibreOffice ăn nhiều GB."""
        kieu = lambda x: van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/styles.xml", x)])  # noqa: E731
        word = lambda x: van_phong("word/document.xml", "wordprocessingml.document", [("word/document.xml", x)])  # noqa: E731
        for ten, duoi, nd, cau in (
                ("kiểu ô", "xlsx", kieu(b"<styleSheet><cellXfs>" + b"<xf/>" * 1_000_000), "120.000 mục định dạng"),
                ("tiền tố khác, chú thích giả", "xlsx", kieu(b"<!-- <sst > --><x:styleSheet><x:fonts>" + b"<x:font/>" * 200_000), "120.000 mục định dạng"),
                ("mã UTF-16", "xlsx", kieu(("<styleSheet>" + "<xf/>" * 200_000).encode("utf-16")), "120.000 mục định dạng"),
                ("chuỗi chữ", "xlsx", van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/sharedStrings.xml", b"<sst>" + b"<si/>" * 500_000)]), "quá nhiều phần tử"),
                ("đoạn Word", "docx", word(b"<w:document>" + b"<w:p/>" * 1_000_000), "40.000 đoạn văn"),
                ("đoạn Word mã UTF-16", "docx", word(("<w:document>" + "<w:p/>" * 50_000).encode("utf-16")), "40.000 đoạn văn"),
                ("ngắt trang", "docx", word(b"<w:document>" + b'<w:br w:type="page"/>' * 50_000), "40.000 đoạn văn"),
                ("ghi chú slide", "pptx", van_phong("ppt/presentation.xml", "presentationml.presentation", [("ppt/notesSlides/n.xml", b"<p:notes>" + b"<a:p/>" * 50_000)]), "40.000 đoạn văn"),
                ("biểu đồ", "xlsx", van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/charts/chart1.xml", b"<c:chartSpace>" + b"<c:pt/>" * 500_000)]), "quá nhiều phần tử"),
                ("liên kết", "pptx", van_phong("ppt/presentation.xml", "presentationml.presentation", [("ppt/_rels/p.rels", b"<Relationships>" + b"<Relationship/>" * 500_000)]), "quá nhiều phần tử"),
                ("rtf", "rtf", b"{\\rtf1 " + b"\\par\n" * 100_000 + b"}", "40.000 đoạn văn")):
            with self.subTest(ten), mock.patch.object(kenh, "_doi", side_effect=AssertionError("đã mở tệp")):
                self.tu_choi(f"a.{duoi}", nd, cau)
        bom = word(b"<w:document>" + b"<w:p/>" * 1_000_000)
        for ten, nd in (("a.zip", nen_ten([("a.docx", bom), ("t.txt", b"x")])), ("t.eml", thu("[HK042] x", ("a.docx", bom)))):   # tệp nằm trong gói
            with self.subTest(ten):
                self.assertIn("40.000 đoạn văn", kenh._mo_goi([(ten, nd)])[1][0]["ly_do"])

    def test_tep_lon_that_khong_vuong_muc_the(self):
        for ten, nd in {
                "word 20.000 đoạn": van_phong("word/document.xml", "wordprocessingml.document", [("word/document.xml", b"<w:document>" + b"<w:p><w:pPr><w:jc/></w:pPr><w:r><w:rPr><w:b/><w:i/></w:rPr><w:t>We tested it.</w:t></w:r></w:p>" * 20_000)]),
                "word có bảng 3.000 hàng 10 cột": van_phong("word/document.xml", "wordprocessingml.document", [("word/document.xml", b"<w:document><w:tbl>" + (b"<w:tr>" + b"<w:tc><w:p><w:r><w:t>12</w:t></w:r></w:p></w:tc>" * 10 + b"</w:tr>") * 3000)]),
                "excel 40.000 kiểu ô": van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/styles.xml", b"<styleSheet>" + b"<xf><alignment/></xf>" * 40_000)]),
                "excel có bảng tổng hợp 10.000 dòng": van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/pivotCache/pivotCacheRecords1.xml", b"<pivotCacheRecords>" + (b"<r>" + b'<x v="1"/>' * 12 + b"</r>") * 10_000)]),
                "excel có biểu đồ 60.000 điểm": van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/charts/chart1.xml", b"<c:chartSpace>" + b'<c:pt idx="1"><c:v>1</c:v></c:pt>' * 60_000)]),
                "excel 130.000 ô trống tô nền": van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/worksheets/s.xml", b"<worksheet>" + (b"<row>" + b'<c s="1"/>' * 26 + b"</row>") * 5000 + b"<row><c><v>1</v></c></row>")])}.items():
            with self.subTest(ten):
                kenh._bung(nd)

    def test_o_trong_co_dinh_dang(self):
        """Tô nền cả vùng rộng là chuyện thường; chỉ ô có chữ hay số mới tính vào mức 100.000."""
        trang = lambda n, o: van_phong("xl/workbook.xml", "spreadsheetml.sheet", [("xl/worksheets/s.xml", b"<worksheet><row>" + o * n)])  # noqa: E731
        kenh._bung(trang(500_000, b'<c s="1"/>'))
        kenh._bung(trang(90_000, b'<c s="1" t="inlineStr"><is><t>a</t></is></c>'))
        self.tu_choi("b.xlsx", trang(700_000, b'<c s="1"/>'), "600.000 ô đã định dạng")
        self.tu_choi("b.xlsx", trang(100_100, b"<c><f>A1</f><v>1</v></c>"), "100.000 ô")

    def test_thu_chuyen_tiep_lay_tep_mot_lan(self):
        goc, ngoai = thu("[HK042] gốc", ("a.pdf", PDF)), EmailMessage()
        ngoai["From"], ngoai["Subject"] = "a@b.example", "Fwd"
        ngoai.set_content("Chuyển giúp đội")
        ngoai.add_attachment(message_from_bytes(goc, policy=policy.default))
        ra, bo, cac = kenh._mo_goi([("t.eml", ngoai.as_bytes())])
        self.assertEqual(([(t, nd) for t, nd, _ in ra], bo, [x["tieu_de"] for x in cac]), ([("a.pdf", PDF)], [], ["Fwd", "[HK042] gốc"]))

    def test_email_long_nhieu_lop(self):
        nd = b"From: a@b.example\r\nSubject: x\r\n\r\nx"
        for lop in range(1, 301):
            nd = b"From: a@b.example\r\nSubject: x\r\nContent-Type: message/rfc822\r\n\r\n" + nd
            if lop == 60:   # chưa tới mức hỏng: mỗi lớp mở đúng một lần rồi dừng ở lớp thứ năm
                with mock.patch.object(kenh, "_tach_email", side_effect=kenh._tach_email) as mo:
                    self.assertEqual([x["ly_do"] for x in kenh._mo_goi([("t.eml", nd)])[1]], ["gói lồng trong nhau quá nhiều lớp"])
                self.assertEqual(mo.call_count, 5)
        self.tu_choi("t.eml", nd, "quá nhiều lớp")
        self.tu_choi("t.eml", b"From: a@b.example\nContent-Type: multipart/mixed; boundary=b\n\n" + b"--b\n\n" * 6000, "quá nhiều phần")
        self.tu_choi("n.zip", nen_ten([(str(i), b"") for i in range(20_001)]), "quá nhiều mục")

    def test_excel_mo_day_du(self):
        """Dùng chung cho bộ luật, bảng điểm, danh sách giám khảo, sổ theo dõi."""
        from openpyxl import Workbook
        def bang(sua=lambda a: None):
            w = Workbook()
            w.active.append(["Mục", "Điền"])
            sua(w.active)
            ra = io.BytesIO()
            w.save(ra)
            return ra.getvalue()
        for nd in (bang(), bang(lambda a: a.merge_cells("A3:XFD3")), bang(lambda a: a.__setitem__("A5000", 1)), b"khong phai excel"):
            kenh.xet_excel(nd)
        gop = bang(lambda a: a.merge_cells("A3:B4"))
        z = zipfile.ZipFile(io.BytesIO(gop))
        rong = nen_ten([(i, z.read(i).replace(b"A3:B4", b"A3:XFD1048576")) for i in z.namelist()])
        for nd in (bang(lambda a: a.__setitem__("XFD1048576", 1)), bang(lambda a: a.__setitem__("ZZ2000", 1)), rong):
            with self.assertRaisesRegex(LoiSo, "ở quá xa"):
                kenh.xet_excel(nd)
        import rulebook_excel as luat_excel
        with self.assertRaisesRegex(LoiSo, "ở quá xa"):
            luat_excel.doc(rong)


class BangMa(unittest.TestCase):
    GIAN = ["我们的项目为深水埗的长者提供数码培训，预计六个月内服务三百人。", "姓名,电话,金额\n陈大文,91234567,5000\n李小明,98765432,3200\n", "项目,数量,单价\n电脑,5,6000\n宣传单张,2000,1.5\n", "合计,48000\n"]
    PHON = ["我們的項目為深水埗的長者提供數碼培訓，預計六個月內服務三百人。", "姓名,電話,金額\n陳大文,91234567,5000\n", "啲老人家話用咗之後瞓得好啲", "香港仔,鰂魚涌,屯門,荃灣,大埔\n", "測試版，模擬資料", "地址：九龍觀塘鴻圖道，聯絡人：鄺麗貞女士"]

    def test_doc_dung_bang_ma(self):
        for ma, cac in (("gb18030", self.GIAN), ("gbk", self.GIAN), ("gb18030", self.PHON[:2]), ("big5hkscs", self.PHON), ("utf-8", self.GIAN + self.PHON), ("utf-16", self.GIAN + self.PHON)):
            for c in cac:
                self.assertEqual(kenh._giai_ma(c.encode(ma)), c, ma)

    def test_chu_viet_va_chu_tay_au_giu_nhu_cu(self):
        for ma, c in (("cp1258", "Nguyê\u0303n Văn An,5000000\nô\u0309 điê\u0323n, tô\u0309ng cô\u0323ng"), ("cp1252", "Café résumé naïve, 5 000 €"), ("cp1252", "José Muñoz,1200\n")):
            self.assertEqual(kenh._giai_ma(c.encode(ma)), c)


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
