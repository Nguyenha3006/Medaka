"""Cửa nhận nhiều kênh và nhiều loại tệp: email .eml, tệp nén .zip, Word, ảnh, CSV, bản Office cũ. Mọi việc chạy trên máy này.

Phần lõi đã khóa chỉ đọc PDF, PPTX và XLSX. Tệp loại khác được đổi sang một trong ba loại đó trước khi vào sổ, tên giữ cả đuôi cũ:
“proposal.docx” thành “proposal.docx.pdf”. Tệp gốc vẫn nằm trong kho tệp của sổ. Tệp máy không dùng được thì ghi lại kèm lý do, không lặng lẽ bỏ.
"""
import csv
import hashlib
import io
import re
import subprocess
import sys
import zipfile
from email import message_from_bytes, policy
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402
import chuong_trinh  # noqa: E402
import doi_slide  # noqa: E402
from doc_tep import DOC  # noqa: E402
from so_cai import LoiSo  # noqa: E402

OFFICE = {**dict.fromkeys((".docx", ".doc", ".odt", ".rtf"), ".pdf"), **dict.fromkeys((".ppt", ".odp"), ".pptx"), **dict.fromkeys((".xls", ".ods"), ".xlsx")}
ANH = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
GOI = (".eml", ".zip")
VIDEO = (".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v")
NHAN = (*DOC, *OFFICE, *ANH, ".csv", *GOI)
TOI_DA, TOI_DA_TEP, TOI_DA_SAU = 200 * 2**20, 40, 3   # tổng dung lượng sau khi mở gói, số tệp, số lớp gói lồng nhau
CHUA_CO = "cần LibreOffice để đọc loại tệp này. Cài từ libreoffice.org rồi nộp lại, hoặc nhờ đội gửi bản PDF"
CAC_LOAI = " Medaka nhận .pdf, .pptx, .xlsx, Word, CSV, ảnh, email .eml và tệp nén .zip."
bam = lambda nd: hashlib.sha256(nd).hexdigest()  # noqa: E731


class KhongDoi(ValueError):
    """Tệp này không đổi được sang loại máy đọc được."""


def _duoi(ten):
    return Path(ten).suffix.lower()


def _ten(ten):
    """Chỉ lấy tên tệp, bỏ đường dẫn và ký tự điều khiển, để tên trong gói không trỏ ra chỗ khác."""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(ten or "")).replace("\\", "/").rsplit("/", 1)[-1].strip()[:150] or "khong-ten"


# --- Mở gói

def _email(nd):
    try:
        t = message_from_bytes(nd, policy=policy.default)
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
    for p in t.walk():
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


def _zip(nd):
    try:
        z = zipfile.ZipFile(io.BytesIO(nd))
        cac = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX/") and not _ten(i.filename).startswith((".", "~$"))]
    except zipfile.BadZipFile as e:
        raise KhongDoi("không mở được tệp nén") from e
    if len(cac) > TOI_DA_TEP or sum(i.file_size for i in cac) > TOI_DA:
        raise KhongDoi(f"tệp nén có quá {TOI_DA_TEP} tệp hoặc lớn hơn {TOI_DA // 2**20} MB sau khi mở")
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

def _bang_csv(nd):
    from openpyxl import Workbook
    chu = next((nd.decode(m) for m in ("utf-8-sig", "utf-16", "cp1258", "latin-1") if _thu(nd, m)), "")
    try:
        kieu = csv.Sniffer().sniff(chu[:4096], ",;\t|")
    except csv.Error:
        kieu = csv.excel
    wb = Workbook()
    for hang in csv.reader(io.StringIO(chu), kieu):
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
    from lap_ban import in_pdf
    import tempfile
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        in_pdf(_html_docx(nd), Path(d) / "a.pdf")
        return (Path(d) / "a.pdf").read_bytes()


def _thu(nd, ma):
    try:
        return ma != "utf-16" and nd.decode(ma) is not None or ma == "utf-16" and nd[:2] in (b"\xff\xfe", b"\xfe\xff")
    except UnicodeError:
        return False


def _trang_anh(nd):
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(nd), formats=("PNG", "JPEG", "GIF", "BMP", "TIFF", "WEBP")) as a:   # đuôi .png mà ruột là loại khác thì không mở
            a = ImageOps.exif_transpose(a).convert("RGB")
            a.thumbnail((2400, 2400))
            ra = io.BytesIO()
            a.save(ra, "PDF", resolution=max(a.size) / 11)   # cạnh dài bằng 11 inch, cỡ một trang giấy
            return ra.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise KhongDoi("không mở được ảnh") from e


def _doi(so, ten, nd):
    """(tên mới, nội dung mới). Kết quả giữ theo mã băm của tệp gốc, nên nộp lại y hệt không thành phiên bản mới."""
    duoi = _duoi(ten)
    if duoi in DOC:
        return ten, nd
    dich = ".xlsx" if duoi == ".csv" else ".pdf" if duoi in ANH else OFFICE.get(duoi)
    if not dich:
        raise KhongDoi("máy chưa xem được video. Người xem lỗi mở tệp gốc để xem" if duoi in VIDEO else "máy chưa đọc được loại tệp này")
    cho = so.thu_muc / "doi" / f"{bam(nd)[:32]}{dich}"
    if not cho.exists():
        if duoi in OFFICE:
            lo = doi_slide.libreoffice()
            if not lo and not (duoi == ".docx" and duong_dan.trinh_duyet()):
                raise KhongDoi(CHUA_CO)
            try:
                moi = doi_slide.doi_tep(lo, nd, duoi, dich) if lo else _word_bang_trinh_duyet(nd)
            except (OSError, subprocess.SubprocessError, SystemExit) as e:
                raise KhongDoi("máy không mở được tệp này") from e
        else:
            moi = _bang_csv(nd) if duoi == ".csv" else _trang_anh(nd)
        cho.parent.mkdir(exist_ok=True)
        tam = cho.with_suffix(".tam")
        tam.write_bytes(moi)
        tam.replace(cho)
    return ten + dich, cho.read_bytes()


# --- Mở một lần nộp

def _mo_goi(cac, sau=0, qua=None):
    """[(tên, nội dung, nằm trong gói nào)], [tệp bỏ qua], [email]"""
    ra, bo, thu = [], [], []
    for ten, nd in cac:
        ten = _ten(ten)
        if _duoi(ten) not in GOI:
            ra.append((ten, nd, qua))
            continue
        try:
            if sau >= TOI_DA_SAU:
                raise KhongDoi("gói lồng trong nhau quá nhiều lớp")
            trong, ngoai, t = (_email if _duoi(ten) == ".eml" else _zip)(nd)
        except KhongDoi as e:
            if not qua:
                raise LoiSo(f"{ten}: {e}.") from e
            bo.append({"ten": ten, "ly_do": str(e)})
            continue
        r, b, th = _mo_goi(trong, sau + 1, ten)
        ra, bo, thu = ra + r, bo + [{**x, "qua": ten} for x in ngoai] + b, thu + ([t] if t else []) + th
    if len(ra) > TOI_DA_TEP or sum(len(nd) for _, nd, _ in ra) > TOI_DA:
        raise LoiSo(f"Một lần nộp nhận tối đa {TOI_DA_TEP} tệp, tổng cộng {TOI_DA // 2**20} MB sau khi mở gói.")
    return ra, bo, thu


def xem(cac):
    """Nhìn trước một email hay gói nén mà không đổi định dạng: có tệp nào, ai gửi, mã hồ sơ gợi ý."""
    ra, bo, thu = _mo_goi(cac)
    return {"tep": [t for t, _, _ in ra if _duoi(t) in NHAN], "bo_qua": bo + [{"ten": t, "ly_do": "máy chưa xem được video" if _duoi(t) in VIDEO else "máy chưa đọc được loại tệp này"} for t, _, _ in ra if _duoi(t) not in NHAN],
            "thu": thu[0] if thu else None, "ma": next((m for t in thu if (m := ma_goi_y(t["tieu_de"]))), None)}


def ma_goi_y(tieu_de, chuong=None):
    """Mã hồ sơ đọc từ tiêu đề email, theo mẫu ghi trong thể lệ. None khi tiêu đề không theo mẫu; người nhận tự điền."""
    tieu_de = re.sub(r"^(?:\s*(?:re|fwd?|tr)\s*:)+", "", tieu_de or "", flags=re.I)
    mau = (chuong_trinh.muc("nhan-ho-so", chuong or chuong_trinh.DANG_CHAY) or {}).get("tieu_de")
    m = mau and re.search(mau, tieu_de, re.I) or re.match(r"\s*\[(?P<ma>[\w-]{1,40})\]", tieu_de)
    return m["ma"] if m and re.search(r"\d", m["ma"]) else None


def mo(so, cac):
    """Mở gói rồi đổi loại tệp. Trả ([(tên, nội dung)], chi tiết để ghi sổ). Không còn tệp nào đọc được thì báo rõ vì sao."""
    ra, bo, thu = _mo_goi(cac)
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
