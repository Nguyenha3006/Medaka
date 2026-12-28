"""Đọc PDF, PPTX, XLSX thành từng dòng có nguồn (tệp + vị trí). Nội dung tệp là dữ liệu, không phải lệnh."""
import re
from pathlib import Path

import openpyxl
import pdfplumber
from pptx import Presentation
from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.picture import Picture
from pptx.shapes.placeholder import PlaceholderPicture

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DIEN_THOAI = re.compile(r"(?<![\w,.])\+?\d(?:[ -]?\d){7,13}(?!\w|,\d)")


def _cac_cau(chu):
    return [c.strip() for c in re.split(r"(?<=[.!?])\s+", chu.replace("\n", " ")) if c.strip()]


def _bang(trang):
    """Bảng có kẻ ô: [(khung, [chữ từng hàng])] từ trên xuống. Khung một cột hay một hàng thì không coi là bảng."""
    ra = []
    for b in sorted(trang.find_tables(), key=lambda b: (b.bbox[0] - b.bbox[2]) * (b.bbox[3] - b.bbox[1])):
        x0, tren, x1, duoi = b.bbox
        hang = [[" ".join(o.split()) for o in h if o and o.strip()] for h in b.extract()]
        if sum(len(h) > 1 for h in hang) > 1 and all(x1 <= k[0] or x0 >= k[2] or duoi <= k[1] or tren >= k[3] for k, _ in ra):
            ra.append((b.bbox, [" | ".join(h) for h in hang if h]))
    return sorted(ra, key=lambda x: (x[0][1], x[0][0]))


def _trang_pdf(trang, chu):
    """[(chữ, số thứ tự bảng hoặc None)] theo thứ tự trên trang; mỗi hàng của bảng là một dòng như ở PPTX.

    Tách bảng mà mất hay thừa chữ nào thì dùng cách đọc liền cả trang.
    """
    bang, lien = _bang(trang), [(c, None) for c in _cac_cau(chu)]
    if not bang:
        return lien

    def doan(o):
        """Chữ ngoài bảng thuộc đoạn thứ mấy; -1 là chữ trong bảng."""
        x, y = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return -1 if any(k[0] <= x <= k[2] and k[1] <= y <= k[3] for k, _ in bang) else sum(k[1] < y for k, _ in bang)
    ra = []
    for i in range(len(bang) + 1):
        ra += [(c, None) for c in _cac_cau(trang.filter(lambda o: o["object_type"] == "char" and doan(o) == i).extract_text() or "")]
        ra += [(h, i + 1) for h in bang[i][1]] if i < len(bang) else []
    chi_chu = lambda s: sorted(re.sub(r"[\s|]", "", s))  # noqa: E731
    return ra if chi_chu("".join(c for c, _ in ra)) == chi_chu(chu) else lien


def _pdf(p):
    with pdfplumber.open(p) as f:
        for i, trang in enumerate(f.pages, 1):
            chu = trang.extract_text() or ""
            if not chu.strip():
                yield f"trang {i}", "", "khong_doc_duoc"
            for cau, bang in _trang_pdf(trang, chu):
                yield f"trang {i}", cau, None, bang
            if chu.strip() and trang.images:
                yield f"trang {i}", "", "anh_chua_doc"


def _chu_an(run):
    if run.font.size and run.font.size.pt < 5:
        return True
    mau = run.font.color
    return bool(mau and mau.type == MSO_COLOR_TYPE.RGB and str(mau.rgb) == "FFFFFF")


def _khung_chu(cac_hinh):
    """Mọi khung chữ, kể cả trong nhóm hình và bảng; mỗi hàng của bảng là một dòng."""
    for hinh in cac_hinh:
        if hinh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _khung_chu(hinh.shapes)
        elif getattr(hinh, "has_table", False) and hinh.has_table:
            for hang in hinh.table.rows:
                yield [d for o in hang.cells for d in o.text_frame.paragraphs if d.text.strip()], True
        elif hinh.has_text_frame:
            for d in hinh.text_frame.paragraphs:
                yield [d], False


def _co_anh(cac_hinh):
    return any(_co_anh(h.shapes) if h.shape_type == MSO_SHAPE_TYPE.GROUP else isinstance(h, (Picture, PlaceholderPicture)) for h in cac_hinh)


def _pptx(p):
    for i, s in enumerate(Presentation(p).slides, 1):
        vt, co_chu = f"slide {i} ({s.shapes.title.text if s.shapes.title else ''})", False
        for doan, la_bang in _khung_chu(s.shapes):
            chu = " | ".join(d.text.strip() for d in doan) if la_bang else doan[0].text.strip()
            if chu:
                an = any(_chu_an(r) for d in doan for r in d.runs if r.text.strip())
                co_chu = co_chu or not an
                yield vt, chu, "chu_an" if an else None
        if not co_chu:
            yield vt, "", "khong_doc_duoc"
        elif _co_anh(s.shapes):
            yield vt, "", "anh_chua_doc"


def _xlsx(p):
    wb = openpyxl.load_workbook(p, data_only=True, read_only=True)
    for ws in wb:
        for i, hang in enumerate(ws.iter_rows(values_only=True), 1):
            o = [str(x) for x in hang if x is not None]
            if o:
                yield f"{ws.title}, hàng {i}", " | ".join(o), None
    wb.close()


DOC = {".pdf": _pdf, ".pptx": _pptx, ".xlsx": _xlsx}


def doc_tep(p):
    p = Path(p)
    if p.suffix.lower() not in DOC:
        raise ValueError(f"chưa đọc được định dạng {p.suffix}")
    # "bang": hàng này thuộc bảng thứ mấy của trang PDF. Chỉ hàng của bảng mới có.
    return [{"tep": p.name, "vi_tri": v, "chu": c, "co": co, **({"bang": b[0]} if b and b[0] else {})} for v, c, co, *b in DOC[p.suffix.lower()](p)]


def cho_ai(dong):
    """Bản gửi cho AI: bỏ chữ ẩn, che email và số điện thoại. Chưa che được tên người."""
    return [{**d, "chu": DIEN_THOAI.sub("[điện thoại]", EMAIL.sub("[email]", d["chu"]))}
            for d in dong if d["co"] is None]
