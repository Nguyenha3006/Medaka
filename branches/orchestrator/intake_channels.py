"""Cửa nhận nhiều kênh và nhiều loại tệp: email .eml, tệp nén .zip, Word, ảnh, CSV, bản Office cũ, phụ đề video .srt và .vtt. Mọi việc chạy trên máy này.

Phần lõi đã khóa chỉ đọc PDF, PPTX và XLSX. Tệp loại khác được đổi sang một trong ba loại đó trước khi vào sổ, tên giữ cả đuôi cũ:
“proposal.docx” thành “proposal.docx.pdf”. Tệp gốc vẫn nằm trong kho tệp của sổ. Tệp máy không dùng được thì ghi lại kèm lý do, không lặng lẽ bỏ.
"""
import base64
import binascii
import csv
import hashlib
import io
import re
import subprocess
import sys
import warnings
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from email import message_from_bytes, policy
from email.utils import parsedate_to_datetime
from itertools import chain
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import slides_to_pdf as doi_slide  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402
from doc_tep import DOC  # noqa: E402
from so_cai import LoiSo  # noqa: E402

OFFICE = {**dict.fromkeys((".docx", ".doc", ".odt", ".rtf"), ".pdf"), **dict.fromkeys((".ppt", ".odp"), ".pptx"), **dict.fromkeys((".xls", ".ods"), ".xlsx")}
ANH = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
GOI = (".eml", ".zip")
PHU_DE = (".srt", ".vtt")
VIDEO = (".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v")
NHAN = (*DOC, *OFFICE, *ANH, ".csv", *PHU_DE, *GOI)
TOI_DA, TOI_DA_TEP, TOI_DA_SAU = 200 * 2**20, 40, 5   # tổng dung lượng sau khi mở gói, số tệp, số lớp gói lồng nhau
TOI_DA_XML = 40 * 2**20   # phần chữ và số trong một tệp Office; bảng tính 40 MB chữ đã có hàng trăm nghìn dòng
TOI_DA_O, TOI_DA_O_TRONG = 100_000, 600_000   # số ô có chữ hay số của một tệp Excel hay CSV, và số ô kể cả ô trống chỉ có định dạng; mỗi mức đọc mất chừng 10 giây
# Số thẻ XML trong một tệp Office. Thẻ trống nén được cả nghìn lần, mà thư viện nào mở cũng tốn vài trăm byte tới 1 kB bộ nhớ cho mỗi thẻ. Slide và bảng mẫu trong kho này có 3.000 tới 5.000 thẻ.
TOI_DA_THE, TOI_DA_THE_EXCEL, TOI_DA_THUOC = 400_000, 120_000, 4_000_000   # mọi thẻ của Word, PowerPoint và phần chuỗi chữ của Excel; phần còn lại của Excel (kiểu ô, vùng gộp, điều kiện) đọc chậm hơn; số thuộc tính
TOI_DA_DOAN = 40_000   # đoạn văn, ô bảng Word, dấu xuống dòng, ngắt trang; tài liệu 500 trang có chừng 20.000, bảng 3.000 hàng 10 cột có 30.000
TOI_DA_ANH, TOI_DA_ANH_PDF = 64_000_000, 150_000_000   # điểm ảnh của một ảnh; điện thoại chụp 12 tới 50 triệu, bản quét A0 ở 300 dpi là 140 triệu
TOI_DA_ANH_NEN = 2 * 2**30   # các ảnh nén kiểu Flate trong một PDF, tính sau khi bung
QUA_LON = f"Một lần nộp nhận tối đa {TOI_DA_TEP} tệp, tổng cộng {TOI_DA // 2**20} MB sau khi mở gói."
CHUA_CO = "cần LibreOffice để đọc loại tệp này. Cài từ libreoffice.org rồi nộp lại, hoặc nhờ đội gửi bản PDF"
CAC_LOAI = " Medaka nhận .pdf, .pptx, .xlsx, Word, CSV, ảnh, phụ đề video .srt hoặc .vtt, email .eml và tệp nén .zip."
CHUA_XEM = "máy chưa xem được hình trong video. Đội gửi kèm tệp phụ đề .srt hoặc .vtt thì máy đọc được lời nói"
bam = lambda nd: hashlib.sha256(nd).hexdigest()  # noqa: E731


class KhongDoi(ValueError):
    """Tệp này không đổi được sang loại máy đọc được."""


def _duoi(ten):
    return Path(ten).suffix.lower()


def _ten(ten):
    """Chỉ lấy tên tệp, bỏ đường dẫn, ký tự điều khiển và ký tự ẩn (có loại làm "xptp.exe" hiện thành "xexe.ptp"), để tên trong gói không trỏ ra chỗ khác hay đánh lừa mắt."""
    return re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", str(ten or "")).replace("\\", "/").rsplit("/", 1)[-1].strip()[:150] or "khong-ten"


# --- Mở gói

def _email(nd):
    if nd.count(b"\n--") > 5000:   # mỗi phần của thư mở ra tốn vài kB bộ nhớ
        raise KhongDoi("email có quá nhiều phần. Lưu các tệp đính kèm ra rồi nộp thẳng các tệp đó")
    try:
        return _tach_email(nd)
    except RecursionError as e:
        raise KhongDoi("gói lồng trong nhau quá nhiều lớp") from e


def _phan_thu(t):
    """Các phần của một thư, không đi vào ruột thư đính kèm: thư đó được mở riêng, đi vào nữa thì mỗi tệp bị lấy nhiều lần."""
    yield t
    if t.is_multipart() and t.get_content_type() != "message/rfc822":
        for p in t.get_payload():
            yield from _phan_thu(p)


def _tach_email(nd):
    try:
        t = message_from_bytes(nd, policy=policy.default)
    except RecursionError:
        raise
    except Exception as e:
        raise KhongDoi("không mở được email") from e
    if not t["from"] and not t["subject"]:
        raise KhongDoi("tệp này không phải email")
    try:
        luc = parsedate_to_datetime(t["date"]).isoformat() if t["date"] else None
    except (TypeError, ValueError):
        luc = None
    try:   # dòng Received trên cùng do máy chủ thư của người nhận ghi, người gửi không đặt được
        toi = parsedate_to_datetime(str((t.get_all("received") or [""])[0]).rsplit(";", 1)[-1].strip()).isoformat()
    except (TypeError, ValueError, IndexError):
        toi = None
    than = t.get_body(("plain",))
    try:
        chu = " ".join((than.get_content() if than else "").split())[:600]
    except (LookupError, UnicodeError):
        chu = ""
    trong, ngoai = [], []
    for p in _phan_thu(t):
        if p.is_multipart() and p.get_content_type() != "message/rfc822" or p is than:
            continue
        ten = p.get_filename()
        if p.get_content_type() == "message/rfc822":
            trong.append((_ten(ten or "thu-kem.eml"), p.get_payload(0).as_bytes()))
        elif not ten:
            continue
        elif p.get_content_disposition() != "attachment" and p.get_content_maintype() == "image":
            ngoai.append({"ten": _ten(ten), "ly_do": "ảnh nằm trong phần thân hoặc chữ ký của email"})
        else:
            trong.append((_ten(ten), p.get_payload(decode=True) or b""))
    return trong, ngoai, {"gui": str(t["from"] or "")[:200], "tieu_de": str(t["subject"] or "")[:300], "luc": luc, "doan": chu, **({"nhan": toi} if toi else {})}


def _zip(nd, con):
    """con: số tệp và số byte còn được mở trong lần nộp này. Xét trước khi bung, vì vài kB nén có thể bung ra hàng GB."""
    try:
        z = _mo_zip(nd)
        cac = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX/") and not _ten(i.filename).startswith((".", "~$"))]
    except zipfile.BadZipFile as e:
        raise KhongDoi("không mở được tệp nén") from e
    if len(cac) > TOI_DA_TEP or sum(i.file_size for i in cac) > TOI_DA:
        raise KhongDoi(f"tệp nén có quá {TOI_DA_TEP} tệp hoặc lớn hơn {TOI_DA // 2**20} MB sau khi mở")
    con["byte"] -= sum(i.file_size for i in cac)
    if con["byte"] < 0:
        raise LoiSo(QUA_LON)
    trong, ngoai = [], []
    for i in cac:
        if i.flag_bits & 1:
            ngoai.append({"ten": _ten(i.filename), "ly_do": "tệp nén có mật khẩu"})
            continue
        try:
            with z.open(i) as f:
                trong.append((_ten(i.filename), f.read(i.file_size + 1)))   # cỡ ghi trong gói có thể sai, không đọc quá con số đã kiểm
        except (zipfile.BadZipFile, OSError, NotImplementedError, EOFError):
            ngoai.append({"ten": _ten(i.filename), "ly_do": "không mở được tệp trong gói nén"})
    return trong, ngoai, None


# --- Đổi loại tệp

NHIEU_O = f"bảng tính có hơn {TOI_DA_O:,}".replace(",", ".") + " ô, nhiều hơn mức máy đọc được. Giữ lại bảng tóm tắt, bỏ phần dữ liệu thô rồi nộp lại"


def _bang_csv(nd):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    chu = ILLEGAL_CHARACTERS_RE.sub("", _giai_ma(nd))
    try:
        kieu = csv.Sniffer().sniff(chu[:4096], ",;\t|")
    except csv.Error:
        kieu = csv.excel
    wb, cac, so_o = Workbook(), [], 0
    try:   # đếm hết rồi mới dựng bảng: dựng một bảng quá rộng tốn hàng GB
        for hang in csv.reader(io.StringIO(chu), kieu):
            cac.append(hang)
            so_o += len(hang)
            if len(hang) > 16384:
                raise KhongDoi("một hàng của tệp CSV có hơn 16.384 cột, Excel không chứa được. Kiểm tra lại dấu ngăn cột rồi nộp lại")
            if so_o > TOI_DA_O:
                raise KhongDoi(NHIEU_O)
            if any(len(o) > 32767 for o in hang):
                raise csv.Error
    except csv.Error as e:
        raise KhongDoi("tệp CSV có ô dài hơn 32.767 chữ, thường do thiếu dấu nháy đóng. Sửa lại rồi nộp lại") from e
    for hang in cac:
        wb.active.append([int(o) if re.fullmatch(r"-?(?:0|[1-9]\d{0,14})", o.strip()) else float(o) if re.fullmatch(r"-?\d{1,14}\.\d{1,2}", o.strip()) else "'" + o if o.startswith("=") else o for o in hang])
    ra = io.BytesIO()
    wb.save(ra)
    return ra.getvalue()


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _html_docx(nd):
    """Chữ, tiêu đề, danh sách, bảng và ảnh của tệp Word thành HTML để in ra PDF, dùng khi máy không có LibreOffice. Số trang theo bản in này.

    Giữ màu chữ và màu nền để phần tìm chữ ẩn vẫn thấy chữ trùng màu nền. Chữ đã xóa khi sửa có theo dõi và chữ đặt là ẩn thì không lấy, giống như bản in của Word.
    """
    import base64
    from html import escape
    from lxml import etree
    doc_xml = lambda b: etree.fromstring(b, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))  # noqa: E731
    try:
        z = zipfile.ZipFile(io.BytesIO(nd))
        if sum(i.file_size for i in z.infolist()) > TOI_DA:
            raise KhongDoi("tệp Word quá lớn sau khi mở")
        than = doc_xml(z.read("word/document.xml")).find(W + "body")
        co = set(z.namelist())
        noi = {r.get("Id"): "word/" + r.get("Target", "").lstrip("/") for r in doc_xml(z.read("word/_rels/document.xml.rels"))} if "word/_rels/document.xml.rels" in co else {}
        kieu = {s.get(W + "styleId"): ((s.find(W + "name").get(W + "val") if s.find(W + "name") is not None else "") or "").lower() for s in doc_xml(z.read("word/styles.xml")).iter(W + "style")} if "word/styles.xml" in co else {}
    except (KeyError, zipfile.BadZipFile, etree.XMLSyntaxError, OSError, ValueError, AttributeError) as e:
        raise e if isinstance(e, KhongDoi) else KhongDoi("không mở được tệp Word") from e

    def mau(x):
        c, n = _con(x, "color"), _con(x, "shd")
        c, n = c is not None and c.get(W + "val"), n is not None and n.get(W + "fill")
        return "".join(f"{k}:#{v};" for k, v in (("color", c), ("background", n)) if v and re.fullmatch("[0-9A-Fa-f]{6}", v))

    def doan(p):
        ra = []
        for r in p.iter(W + "r"):
            if any(a.tag in (W + "del", W + "moveFrom") for a in r.iterancestors()) or next(r.iterancestors(W + "p")) is not p:
                continue
            tt, chu = r.find(W + "rPr"), []
            if tt is not None and (v := tt.find(W + "vanish")) is not None and v.get(W + "val") not in ("0", "false"):
                continue
            for o in r:
                if o.tag == W + "t":
                    chu.append(escape(o.text or ""))
                elif o.tag == W + "tab":
                    chu.append(" &emsp;")
                elif o.tag == W + "br":
                    chu.append('<span style="break-after:page;display:block"></span>' if o.get(W + "type") == "page" else "<br/>")
                elif o.tag == W + "drawing":
                    for b in o.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
                        t = noi.get(b.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"), "")
                        if t in co and _duoi(t) in ANH[:3]:
                            chu.append(f'<img src="data:image/{"png" if _duoi(t) == ".png" else "jpeg"};base64,{base64.b64encode(z.read(t)).decode()}"/>')
            if chu:
                css = mau(tt) + ("font-weight:bold;" if tt is not None and tt.find(W + "b") is not None else "")
                ra.append(f'<span style="{css}">{"".join(chu)}</span>' if css else "".join(chu))
        return "".join(ra)

    def khoi(cha):
        ra = []
        for x in cha:
            if x.tag == W + "p":
                tt, ten = x.find(W + "pPr"), ""
                if (s := _con(tt, "pStyle")) is not None:
                    ten = kieu.get(s.get(W + "val"), "") or (s.get(W + "val") or "").lower()
                m, moc = re.match(r"(?:heading|title)\s*(\d?)", ten), _con(tt, "numPr") is not None
                the = f"h{min(int(m[1] or 1), 4)}" if m else "p"
                css = mau(tt) + ("break-before:page;" if _con(tt, "pageBreakBefore") is not None else "") + ("margin-left:18pt;" if moc else "")
                ra.append(f'<{the} style="{css}">{"• " if moc else ""}{doan(x)}</{the}>')
            elif x.tag == W + "tbl":
                ra.append("<table>" + "".join("<tr>" + "".join(f'<td colspan="{_so_cot(o)}" style="{mau(o.find(W + "tcPr"))}">{khoi(o)}</td>' for o in h.iter(W + "tc") if next(o.iterancestors(W + "tbl")) is x) + "</tr>" for h in x.iter(W + "tr") if next(h.iterancestors(W + "tbl")) is x) + "</table>")
            elif x.tag in (W + "sdt", W + "sdtContent", W + "ins", W + "customXml"):
                ra.append(khoi(x))
        return "".join(ra)
    return ('<html><head><meta charset="utf-8"/><style>@page{size:A4;margin:20mm}body{font:11pt/1.5 Arial,"Segoe UI",sans-serif}table{border-collapse:collapse;margin:6pt 0}td{border:.5pt solid #888;padding:3pt 6pt;vertical-align:top}'
            f"td p{{margin:0}}img{{max-width:100%}}h1,h2,h3{{break-after:avoid}}</style></head><body>{khoi(than)}</body></html>")


def _con(x, *ten):
    for t in ten:
        x = x.find(W + t) if x is not None else None
    return x


def _so_cot(o):
    g = _con(o, "tcPr", "gridSpan")
    return int(g.get(W + "val")) if g is not None and (g.get(W + "val") or "").isdigit() else 1


def _word_bang_trinh_duyet(nd):
    from build_pack import in_pdf
    import tempfile
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        in_pdf(_html_docx(nd), Path(d) / "a.pdf")
        return (Path(d) / "a.pdf").read_bytes()


def _vi_sao(e, lo):
    """Quá giờ hoặc cần quá nhiều bộ nhớ thì nói đúng lý do, để người nộp biết phải làm tệp nhẹ đi. lo: lỗi do LibreOffice, không phải trình duyệt."""
    return str(doi_slide._vi_sao(e)) if lo and isinstance(e, (doi_slide.QuaBoNho, subprocess.TimeoutExpired)) else "máy không mở được tệp này"


def _html_ra_pdf(html):
    """In HTML ra PDF bằng trình duyệt trên máy, không có thì nhờ LibreOffice."""
    from build_pack import in_pdf
    import tempfile
    try:
        if duong_dan.trinh_duyet():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                in_pdf(html, Path(d) / "a.pdf")
                return (Path(d) / "a.pdf").read_bytes()
        if lo := doi_slide.libreoffice():
            return doi_slide.doi_tep(lo, html.encode("utf-8"), ".html", ".pdf")
    except (OSError, subprocess.SubprocessError, SystemExit) as e:
        raise KhongDoi(_vi_sao(e, not duong_dan.trinh_duyet())) from e
    raise KhongDoi("cần Chrome, Edge hoặc LibreOffice để đọc tệp phụ đề")


_MOC_GIO = re.compile(r"\s*(?:(\d{1,3}):)?([0-5]?\d):([0-5]\d)[.,]\d{1,3}\s*-->")
# Chỉ bỏ đúng các thẻ của phụ đề. "accuracy <90% on noisy data, but >95%" không phải thẻ, bỏ đi là mất số.
_THE = re.compile(r"</?(?:[bisu]|c|v|lang|ruby|rt|font)(?:[\s.][^<>]{0,200})?>|<\d{1,3}:[\d:.]{4,12}>|\{\\[^{}]{0,100}\}", re.I)
PHU_DE_TOI_DA = 2 * 2**20   # phụ đề của một video dài hai giờ chừng 200 kB


PHU_DE_CHU = 200_000   # số chữ của mọi phụ đề trong một lần nộp; người nói liền ba tiếng chừng 180.000 chữ
CAU_DAI = 1000
PHU_DE_PHUT = 300   # mỗi phút video thành một trang, mà trang nào cũng phải đọc
PHU_DE_DAI = f"dài hơn {PHU_DE_PHUT // 60} giờ hoặc {PHU_DE_CHU:,}".replace(",", ".") + " chữ. Giữ lại phụ đề của video chính rồi nộp lại"


def _giai_ma(nd):
    """Chữ trong tệp .srt, .vtt hoặc .csv. Bảng mã chữ Trung thử trước bảng mã tiếng Việt cũ, vì cp1258 mở được gần như mọi tệp và cho ra chữ rác."""
    for m in ("utf-8-sig", "utf-16"):
        if _thu(nd, m):
            return nd.decode(m)
    return nd.decode(tieng_trung.doan_ma(nd) or ("cp1258" if _thu(nd, "cp1258") else "latin-1"))


def phu_de(nd):
    """[(giây, lời)] từ tệp .srt hoặc .vtt. Bỏ số thứ tự, thẻ định dạng và phần đầu của WebVTT; câu lặp lại y hệt liền nhau thì giữ một. Câu quá dài thì cắt thành nhiều câu cùng giờ: trình duyệt xếp chữ chậm dần theo bình phương độ dài một đoạn."""
    if len(nd) > PHU_DE_TOI_DA:
        raise KhongDoi(f"tệp phụ đề lớn hơn {PHU_DE_TOI_DA // 2**20} MB")
    ra, luc, loi, so = [], None, [], None   # so: số thứ tự của câu gần nhất
    la_so = lambda x: int(x) if re.fullmatch(r"\d{1,7}", x := x.strip()) and x.isascii() else None  # noqa: E731

    def dong_lai():
        c = " ".join(" ".join(_THE.sub("", x) for x in loi).split())
        if luc is not None and c and not (ra and ra[-1][1] == c):
            ra.append((luc, c))
    truoc = None
    for x in _giai_ma(nd).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if "-->" in x and (m := _MOC_GIO.match(x)):
            if loi and (n := la_so(loi[-1])) is not None and (so is None or n == so + 1):   # số thứ tự của câu sau, trong tệp .srt không có dòng trống ngăn cách; số khác thì là lời nói
                loi.pop()
                truoc = n
            dong_lai()
            luc, loi, so, truoc = int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]), [], truoc, None
        elif not x.strip():
            dong_lai()
            luc, loi = None, []
        elif luc is not None:
            loi.append(x)
        else:
            truoc = la_so(x)
    dong_lai()
    if _phu_de_dai([ra]):
        raise KhongDoi("phụ đề " + PHU_DE_DAI)
    return [(s, x) for s, c in ra for x in _cat_cau(c)]


def _phu_de_dai(cac):
    return sum(len(c) for ra in cac for _, c in ra) > PHU_DE_CHU or sum(len({s // 60 for s, _ in ra}) for ra in cac) > PHU_DE_PHUT


def _cat_cau(c):
    while len(c) > CAU_DAI:
        i = c.rfind(" ", CAU_DAI // 2, CAU_DAI)
        i = CAU_DAI if i < 0 else i
        yield c[:i].strip()
        c = c[i:].strip()
    if c:
        yield c


def _html_phu_de(nd, ten):
    """Mỗi phút video thành một trang, mỗi câu kèm giờ phút, để câu trích chỉ được đúng chỗ trong video."""
    from html import escape
    cau = phu_de(nd)
    if not cau:
        raise KhongDoi("tệp phụ đề không có câu nào đọc được")
    gio = lambda s: f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"  # noqa: E731
    trang = {}
    for s, c in cau:
        trang.setdefault(s // 60, []).append(f"<p>[{gio(s)}] {escape(c)}</p>")
    than = "".join(f'<div style="page-break-after:{"auto" if p == max(trang) else "always"}"><h2>Lời nói trong video {escape(ten)}, từ {gio(p * 60)} tới {gio(p * 60 + 59)}</h2>{"".join(ds)}</div>' for p, ds in sorted(trang.items()))
    return ('<html><head><meta charset="utf-8"/><style>@page{size:A4;margin:18mm}body{font:12pt/1.5 "Segoe UI","Microsoft JhengHei",Arial,"Noto Sans CJK TC",sans-serif}h2{font-size:13pt}p{margin:0 0 6pt}</style></head>'
            f"<body>{than}</body></html>")


def _thu(nd, ma):
    try:
        return ma != "utf-16" and nd.decode(ma) is not None or ma == "utf-16" and nd[:2] in (b"\xff\xfe", b"\xfe\xff")
    except UnicodeError:
        return False


def _trang_anh(nd):
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(nd), formats=("PNG", "JPEG", "GIF", "BMP", "TIFF", "WEBP")) as a:   # đuôi .png mà ruột là loại khác thì không mở
            if a.width * a.height > TOI_DA_ANH:
                a.draft("RGB", (2400, 2400))   # ảnh JPEG mở thẳng được ở cỡ nhỏ hơn
            if a.width * a.height > TOI_DA_ANH:
                raise KhongDoi(f"ảnh rộng {a.width} và cao {a.height} điểm ảnh, lớn hơn mức {TOI_DA_ANH // 10**6} triệu điểm ảnh máy đọc được. Thu nhỏ ảnh rồi nộp lại")
            a.load()
            ImageOps.exif_transpose(a, in_place=True)
            a = a if a.mode == "RGB" else a.convert("RGB")
            a.thumbnail((2400, 2400))
            ra = io.BytesIO()
            a.save(ra, "PDF", resolution=max(a.size) / 11)   # cạnh dài bằng 11 inch, cỡ một trang giấy
            return ra.getvalue()
    except KhongDoi:
        raise
    except Image.DecompressionBombError as e:
        raise KhongDoi(f"ảnh lớn hơn mức {TOI_DA_ANH // 10**6} triệu điểm ảnh máy đọc được. Thu nhỏ ảnh rồi nộp lại") from e
    except (UnidentifiedImageError, OSError, ValueError) as e:
        raise KhongDoi("không mở được ảnh") from e


def _doi(so, ten, nd):
    """(tên mới, nội dung mới). Kết quả giữ theo mã băm của tệp gốc, nên nộp lại y hệt không thành phiên bản mới."""
    duoi = _duoi(ten)
    if duoi in DOC:
        return ten, nd
    dich = ".xlsx" if duoi == ".csv" else ".pdf" if duoi in (*ANH, *PHU_DE) else OFFICE.get(duoi)
    if not dich:
        raise KhongDoi(CHUA_XEM + ". Người xem lỗi mở tệp gốc để xem" if duoi in VIDEO else "máy chưa đọc được loại tệp này")
    cho = so.thu_muc / "doi" / f"{bam(nd)[:32]}{dich}"
    if not cho.exists():
        if duoi in OFFICE:
            lo = doi_slide.libreoffice()
            if not lo and not (duoi == ".docx" and duong_dan.trinh_duyet()):
                raise KhongDoi(CHUA_CO)
            try:
                moi = doi_slide.doi_tep(lo, nd, duoi, dich) if lo else _word_bang_trinh_duyet(nd)
            except (OSError, subprocess.SubprocessError, SystemExit) as e:
                raise KhongDoi(_vi_sao(e, lo)) from e
            _bung(moi)   # bản .xls hay .ods không phải gói nén nên tới đây mới đếm được số ô
        elif duoi in PHU_DE:
            moi = _html_ra_pdf(_html_phu_de(nd, Path(ten).stem))
        else:
            moi = _bang_csv(nd) if duoi == ".csv" else _trang_anh(nd)
        cho.parent.mkdir(exist_ok=True)
        tam = cho.with_suffix(".tam")
        tam.write_bytes(moi)
        tam.replace(cho)
    return ten + dich, cho.read_bytes()


# --- Mở một lần nộp

def _bung(nd):
    """Xét số thật ghi trong tệp trước khi phần đọc mở nó ra: vài kB nén có thể bung ra hàng GB và làm máy đứng với mọi bài khác."""
    if zipfile.is_zipfile(io.BytesIO(nd)):   # tệp Office mới là một gói nén; phía trước gói có thêm vài byte thì vẫn mở được
        _bung_office(nd)
    if b"%PDF" in nd[:1024]:
        _bung_pdf(nd)
    if nd[:64].lstrip()[:5] == b"{\\rtf" and len(re.findall(rb"\\(?:par|line|page|sect|cell|row)(?![a-z])", nd)) > 2 * TOI_DA_DOAN:   # mỗi ô bảng tính thêm một lần
        raise KhongDoi(NHIEU["đoạn"])


def _mo_zip(nd):
    """Đếm mục lục trước khi mở: zipfile dựng một vật thể cho mỗi mục, một triệu mục là nửa GB."""
    if nd.count(b"PK\x01\x02") > 20_000:
        raise KhongDoi("tệp có quá nhiều mục bên trong. Chỉ nén các tệp cần nộp rồi nộp lại")
    return zipfile.ZipFile(io.BytesIO(nd))


def _bung_office(nd):
    lon = KhongDoi("ruột tệp quá lớn sau khi mở. Giảm cỡ ảnh, video trong tệp rồi nộp lại, hoặc nộp bản PDF")
    try:
        z = _mo_zip(nd)
        cac = z.infolist()
        if sum(i.file_size for i in cac) > TOI_DA:
            raise lon
        chu = [i for i in cac if _la_xml(z, i)]
        if sum(i.file_size for i in chu) > TOI_DA_XML:
            raise lon
        khai = b"".join(z.read(i) for i in cac if i.filename.lower() in ("[content_types].xml", "mimetype") and i.file_size < 2**20)
        la_excel, la_ods = re.search(rb"(?:spreadsheetml|ms-excel)[\w.]*\.main", khai), b"opendocument.spreadsheet" in khai
        con = {"thẻ": TOI_DA_THE, "thẻ khác": TOI_DA_THE_EXCEL if la_excel else TOI_DA_THE, "thuộc tính": TOI_DA_THUOC, "đoạn": TOI_DA_THE if la_excel or la_ods else TOI_DA_DOAN, "ô": TOI_DA_O_TRONG, "ô có chữ": TOI_DA_O, "hàng": 2 * TOI_DA_O_TRONG}
        for i in chu:
            _dem_the(z, i, con)
            if het := next((k for k in ("ô có chữ", "đoạn", "ô", "hàng", "thẻ khác", "thẻ", "thuộc tính") if con[k] < 0), None):
                raise KhongDoi(NHIEU_KIEU if het == "thẻ khác" and la_excel else NHIEU[het])
    except KhongDoi:
        raise
    except (zipfile.BadZipFile, ValueError, OSError, RuntimeError, EOFError, zlib.error):
        return   # phần đọc tệp sẽ báo tệp hỏng hoặc có mật khẩu


def _la_xml(z, i):
    """Nhìn vài byte đầu thay vì đuôi tên: trong tệp Office, phần chữ mang tên gì cũng được."""
    if not i.file_size:
        return False
    with z.open(i) as f:
        return f.read(64).lstrip(b"\xef\xbb\xbf\xff\xfe\x00 \t\r\n")[:1] == b"<"


_so_cham = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731
NHIEU_KIEU = f"bảng tính có hơn {_so_cham(TOI_DA_THE_EXCEL)} mục định dạng, thường do chép qua lại giữa nhiều tệp. Chép phần số liệu sang một tệp Excel mới, chọn dán giá trị, rồi nộp lại"
NHIEU = {"ô có chữ": NHIEU_O, "đoạn": f"tệp có hơn {_so_cham(TOI_DA_DOAN)} đoạn văn, ô bảng và dấu xuống dòng, nhiều hơn một tài liệu 500 trang. Xóa các dòng trống thừa hoặc chia tệp thành nhiều phần rồi nộp lại",
         "ô": f"bảng tính có hơn {_so_cham(TOI_DA_O_TRONG)} ô đã định dạng, phần lớn là ô trống. Xóa hẳn các hàng và cột trống rồi nộp lại"}
NHIEU |= dict.fromkeys(("hàng", "thẻ khác", "thẻ", "thuộc tính"), "ruột tệp có quá nhiều phần tử, máy không mở được. Chia tệp thành nhiều phần nhỏ hơn, hoặc nộp bản PDF")
_GOC_XML = re.compile(rb"<(?:\w+:)?([A-Za-z]\w*)")
_THE_BANG = re.compile(rb"<(?:\w+:)?(?:(c)|(v|is)|row|f|t)[\s/>]")
_THE_DOAN = re.compile(rb"<(?:\w+:)?(?:p|br|cr|sectPr|line-break)[\s/>]")


def _dem_the(z, i, con):
    """Trừ số thẻ của một phần XML vào các mức trong con. Đếm trên từng MB byte, không dựng cây, và dừng ngay khi vượt mức."""
    du, goc = b"", None
    with z.open(i) as f:
        hai_byte = b"\0" in f.read(4)   # UTF-16: bỏ byte 0 thì thẻ hiện ra như thường
        f.seek(0)
        while min(con.values()) >= 0 and (khuc := du + (doc := f.read(2**20).replace(b"\0", b"") if hai_byte else f.read(2**20))):
            cat = khuc.rfind(b"<") if doc else 0
            khuc, du = (khuc[:cat], khuc[cat:]) if cat > 0 and len(khuc) - cat < 4096 else (khuc, b"")   # không cắt đôi một thẻ
            if goc is None:
                m = _GOC_XML.search(re.sub(rb"<!--.*?-->", b"", khuc, flags=re.S))
                goc = m[1] if m else b""
            the = khuc.count(b"<") - khuc.count(b"</")
            con["thuộc tính"] -= khuc.count(b"=")
            if goc == b"worksheet":
                bang = _THE_BANG.findall(khuc)
                con["ô"] -= sum(1 for a, _ in bang if a)
                con["ô có chữ"] -= sum(1 for _, b in bang if b)
                con["hàng"] -= len(bang)
                con["thẻ khác"] -= the - len(bang)
            else:
                con["thẻ" if goc in (b"sst", b"chartSpace", b"pivotCacheRecords") else "thẻ khác"] -= the   # số liệu của biểu đồ và bảng tổng hợp đọc nhanh như chuỗi chữ
                con["đoạn"] -= len(_THE_DOAN.findall(khuc))


_LUONG = re.compile(rb"(?<!end)stream[ \t]*(?:\r\n|\n|\r)")
_SO_CUA = [re.compile(rb"/%s\s+(\d{1,9})(\s+\d+\s+R)?" % k) for k in (b"Width", b"Height")]
_LA_ANH = re.compile(rb"/Subtype\s*/Image\b")


def _bung_pdf(nd):
    """Cộng cỡ mọi luồng nén và xem kích thước mọi ảnh trong PDF. Dò thẳng trên byte của tệp, vì tệp cố ý có thể ghi sai mục lục hay tên kiểu nén."""
    con, truoc = {"chu": TOI_DA // 2, "anh": TOI_DA_ANH_NEN}, 0
    for n, m in enumerate(_LUONG.finditer(nd)):
        if n > 200_000:
            raise KhongDoi(tieng_trung.NO_LON)
        dau, vt = nd[max(truoc, m.start() - 4000):m.start()], m.end()
        dau, truoc = dau[dau.rfind(b"obj") + 1:], vt
        la_anh, co = bool(_LA_ANH.search(dau)), [_so_pdf(nd, k) for t in _SO_CUA if (k := t.search(dau))]
        if nd[vt:vt + 2] in (b"\xff\xd8", b"\xffO") or nd[vt + 4:vt + 8] == b"jP  ":
            co = _co_anh(nd[vt:vt + 2**20]) or co   # cỡ thật ghi trong ảnh JPEG, không phải cỡ PDF khai
        if len(co) == 2 and all(co):
            if la_anh and co[0] * co[1] > TOI_DA_ANH_PDF:
                raise KhongDoi(f"PDF có ảnh rộng {co[0]} và cao {co[1]} điểm ảnh, lớn hơn mức {TOI_DA_ANH_PDF // 10**6} triệu điểm ảnh máy đọc được. Thu nhỏ ảnh rồi xuất lại PDF")
            if la_anh:
                continue   # đã biết cỡ ảnh thì khỏi bung: phần vẽ chỉ lấy đủ số điểm ảnh đó
        cac = (nd[i:i + 65536] for i in range(vt, len(nd), 65536))
        khuc = next(cac, b"")
        if not _la_zlib(khuc) and (chu := _giai_chu(nd, vt)):
            khuc, cac = chu, iter(())
        lop = 0
        while _la_zlib(khuc):   # có thể nhiều lớp nén chồng nhau
            cac, lop = _xa(chain([khuc], cac), con, "anh" if la_anh else "chu"), lop + 1
            khuc = next(cac, b"")
            if lop > 5:
                raise KhongDoi(tieng_trung.NO_LON)
        for _ in cac if lop else ():
            pass


def _so_pdf(nd, m):
    """Số ghi sau /Width; khi ghi gián tiếp "12 0 R" thì tìm vật thể 12. 0 là không biết."""
    if m[2]:
        m = re.search(rb"(?<!\d)%s\s+0\s+obj\s*(\d{1,9})" % m[1], nd)
    return int(m[1]) if m else 0


def _co_anh(nd):
    from PIL import Image
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return Image.open(io.BytesIO(nd), formats=("JPEG", "JPEG2000")).size
    except Image.DecompressionBombError:
        raise KhongDoi(f"PDF có ảnh lớn hơn mức {TOI_DA_ANH_PDF // 10**6} triệu điểm ảnh máy đọc được. Thu nhỏ ảnh rồi xuất lại PDF") from None
    except (OSError, ValueError, SyntaxError):
        return None


def _la_zlib(nd):
    return len(nd) > 1 and nd[0] & 15 == 8 and nd[0] >> 4 < 8 and not (nd[0] * 256 + nd[1]) % 31


def _giai_chu(nd, vt):
    """Nội dung luồng sau khi bỏ lớp chữ hóa ASCII85 hoặc thập lục phân, nếu bên trong là phần nén."""
    for bo, het, ham in ((rb"[^!-uz]", b"~>", base64.a85decode), (rb"[^0-9A-Fa-f]", b">", binascii.unhexlify)):
        try:
            if _la_zlib(ham(re.sub(bo, b"", nd[vt:vt + 200].strip().removeprefix(b"<~"))[:40])):
                chu = re.sub(bo, b"", nd[vt:k if (k := nd.find(het, vt + 2)) >= 0 else None].strip().removeprefix(b"<~"))
                return ham(chu[:len(chu) // 2 * 2] if ham is binascii.unhexlify else chu)
        except ValueError:
            continue
    return b""


def _xa(cac, con, loai):
    """Giải nén dần từng MB, trừ vào phần được phép còn lại, không giữ kết quả."""
    x = zlib.decompressobj()
    try:
        for k in cac:
            while k and not x.eof:
                ra = x.decompress(k, 2**20)
                k = x.unconsumed_tail
                con[loai] -= len(ra)
                if con[loai] < 0:
                    raise KhongDoi(tieng_trung.NO_LON)
                if ra:
                    yield ra
            if x.eof:
                return
    except zlib.error:
        return


O_XA = 500_000   # số ô trong khung từ A1 tới ô xa nhất của một trang tính


def xet_excel(nd):
    """Gọi trước mọi load_workbook mở đầy đủ một tệp tải lên: bộ luật, bảng điểm, danh sách giám khảo, sổ theo dõi.

    Mở kiểu đó thì openpyxl tạo ra mọi ô trong khung từ A1 tới ô xa nhất, và mọi ô của vùng gộp hay vùng gắn liên kết. Một chữ ở XFD1048576 là 17 tỷ ô."""
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter, range_boundaries
    try:
        _bung(nd)
    except KhongDoi as e:
        raise LoiSo(f"Tệp Excel này không đọc được: {e}.") from e
    try:
        wb = load_workbook(io.BytesIO(nd), read_only=True)
        for ws in wb:
            hang = cot = 0
            for hang, o in tieng_trung.hang_that(ws):
                cot = max([cot, *(x.column for x in o)])
            vung = [x.ref for x in (*(ws.bo_doc.merged_cells.mergeCell if ws.bo_doc.merged_cells else ()), *ws.bo_doc.hyperlinks.hyperlink)]
            lon = sum((d - b + 1) * (c - a + 1) for a, b, c, d in map(range_boundaries, vung))
            if hang * cot > O_XA or lon > O_XA:
                raise LoiSo(f"Trang “{ws.title}” có ô ở quá xa ({get_column_letter(cot)}{hang}) hoặc vùng gộp quá rộng, máy không mở được. Xóa các ô đó rồi tải lại.")
    except LoiSo:
        raise
    except Exception:   # tệp hỏng hay có mật khẩu: để nơi gọi mở và báo theo cách của nó
        return


def _mo_goi(cac, sau=0, qua=None, con=None):
    """[(tên, nội dung, nằm trong gói nào)], [tệp bỏ qua], [email]"""
    ra, bo, thu = [], [], []
    con = con or {"byte": TOI_DA}
    for ten, nd in cac:
        ten = _ten(ten)
        if _duoi(ten) not in GOI:
            try:
                _bung(nd)
            except KhongDoi as e:
                if not qua:
                    raise LoiSo(f"{ten}: {e}.") from e
                bo.append({"ten": ten, "ly_do": str(e), "qua": qua})
                continue
            ra.append((ten, nd, qua))
            continue
        try:
            if sau >= TOI_DA_SAU:
                raise KhongDoi("gói lồng trong nhau quá nhiều lớp")
            trong, ngoai, t = _email(nd) if _duoi(ten) == ".eml" else _zip(nd, con)
        except KhongDoi as e:
            if not qua:
                raise LoiSo(f"{ten}: {e}.") from e
            bo.append({"ten": ten, "ly_do": str(e)})
            continue
        r, b, th = _mo_goi(trong, sau + 1, ten, con)
        ra, bo, thu = ra + r, bo + [{**x, "qua": ten} for x in ngoai] + b, thu + ([t] if t else []) + th
    if len(ra) > TOI_DA_TEP or sum(len(nd) for _, nd, _ in ra) > TOI_DA:
        raise LoiSo(QUA_LON)
    return ra, bo, thu


def xem(cac):
    """Nhìn trước một email hay gói nén mà không đổi định dạng: có tệp nào, ai gửi, mã hồ sơ gợi ý."""
    ra, bo, thu = _mo_goi(cac)
    return {"tep": [t for t, _, _ in ra if _duoi(t) in NHAN], "bo_qua": bo + [{"ten": t, "ly_do": CHUA_XEM if _duoi(t) in VIDEO else "máy chưa đọc được loại tệp này"} for t, _, _ in ra if _duoi(t) not in NHAN],
            "thu": thu[0] if thu else None, "ma": next((m for t in thu if (m := ma_goi_y(t["tieu_de"]))), None)}


def ma_goi_y(tieu_de, chuong=None):
    """Mã hồ sơ đọc từ tiêu đề email, theo mẫu ghi trong thể lệ. None khi tiêu đề không theo mẫu; người nhận tự điền."""
    tieu_de = re.sub(r"^(?:\s*(?:re|fwd?|tr)\s*:)+", "", tieu_de or "", flags=re.I)
    mau = (chuong_trinh.muc("nhan-ho-so", chuong or chuong_trinh.DANG_CHAY) or {}).get("tieu_de")
    m = mau and re.search(mau, tieu_de, re.I) or re.match(r"\s*\[(?P<ma>[\w-]{1,40})\]", tieu_de)
    return m["ma"] if m and re.search(r"\d", m["ma"]) else None


def _doi_phu_de(so, ra):
    """Đổi trước các tệp phụ đề, sáu tệp một lúc: tệp nào cũng phải mở trình duyệt một lần, 40 tệp nối đuôi nhau mất cả phút. Tệp hỏng thì vòng chính báo."""
    def thu_doc(t, ham):
        try:
            return ham(*t)
        except KhongDoi:
            return ()
    cac = list({bam(nd): (ten, nd) for ten, nd, _ in ra if _duoi(ten) in PHU_DE}.values())
    if len(cac) < 2:
        return
    if sum(len(nd) for _, nd in cac) > 2 * PHU_DE_TOI_DA or _phu_de_dai([thu_doc((nd,), phu_de) for _, nd in cac]):
        raise LoiSo(f"Các tệp phụ đề cộng lại {PHU_DE_DAI}.")
    with ThreadPoolExecutor(6) as x:
        list(x.map(lambda t: thu_doc((so, *t), _doi), cac))


def mo(so, cac):
    """Mở gói rồi đổi loại tệp. Trả ([(tên, nội dung)], chi tiết để ghi sổ). Không còn tệp nào đọc được thì báo rõ vì sao."""
    ra, bo, thu = _mo_goi(cac)
    _doi_phu_de(so, ra)
    tep, nguon, da_co, ten_co = [], [], {}, set()
    for ten, nd, qua in ra:
        goc = bam(nd)
        if qua and goc in da_co:   # tệp người nộp chọn tay thì giữ nguyên, kể cả khi trùng
            bo.append({"ten": ten, "ly_do": f"giống hệt {da_co[goc]}", **({"qua": qua} if qua else {})})
            continue
        try:
            moi, nd_moi = _doi(so, ten, nd)
        except KhongDoi as e:
            if not qua and _duoi(ten) not in VIDEO:
                raise LoiSo(f"{ten}: {e}." + CAC_LOAI * (_duoi(ten) not in NHAN)) from e
            so._luu_tep(goc, nd)
            bo.append({"ten": ten, "ly_do": str(e), "bam": goc, **({"qua": qua} if qua else {})})
            continue
        goi, i = moi, 2
        while moi.casefold() in ten_co:   # hai tệp khác nhau cùng tên trong hai thư mục của gói nén
            moi, i = f"{Path(goi).stem} ({i}){Path(goi).suffix}", i + 1
        ten_co.add(moi.casefold())
        da_co[goc] = ten
        so._luu_tep(goc, nd)
        tep.append((moi, nd_moi))
        nguon.append({"ten": moi, "ten_goc": ten, "bam_goc": goc, "da_doi": moi != ten and _duoi(ten) not in DOC, **({"qua": qua} if qua else {})})
    if not tep:
        raise LoiSo("Không có tệp nào máy đọc được. " + "; ".join(f"{x['ten']}: {x['ly_do']}" for x in bo[:5]) + ".")
    return tep, {"tep": nguon, "bo_qua": bo, "thu": thu[0] if thu else None}


# --- Hộp nhận: thư mục trên máy. Lưu email hoặc gói nén vào đây, hoặc cho phần mềm thư tự lưu vào.

def thu_muc_hop(so):
    p = so.thu_muc / "hop-nhan"
    p.mkdir(exist_ok=True)
    return p


def _doc_muc(p):
    return [(p.name, p.read_bytes())] if p.is_file() else [(f.name, f.read_bytes()) for f in sorted(p.rglob("*")) if f.is_file() and not f.name.startswith((".", "~$"))]


def _bam_muc(cac):
    return bam("".join(sorted(t + bam(nd) for t, nd in cac)).encode())
