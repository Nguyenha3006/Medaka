"""Ảnh trang gốc và chỗ cần tô sáng. Chỉ đọc tệp trên máy, không gọi mạng."""
import io
import threading
import unicodedata
from functools import lru_cache

import pypdfium2
import pypdfium2.raw as pdfium_c

import tieng_trung

# pdfium không chạy được nhiều luồng cùng lúc.
_khoa = threading.Lock()


@lru_cache(maxsize=64)
def so_trang(p):
    with _khoa:
        pdf = pypdfium2.PdfDocument(p)
        try:
            return len(pdf)
        finally:
            pdf.close()


@lru_cache(maxsize=128)
def anh(p, trang, rong=1400):
    with _khoa:
        pdf = pypdfium2.PdfDocument(p)
        try:
            t = pdf[trang - 1]
            ra = io.BytesIO()
            t.render(scale=rong / t.get_width()).to_pil().convert("RGB").save(ra, "PNG", optimize=True)
            return ra.getvalue()
        finally:
            pdf.close()


def _chu(s):
    """Bỏ khoảng trắng, dấu ngăn cột, biểu tượng cảm xúc và ký tự điều khiển; tách dấu tiếng Việt để hai cách gõ khớp nhau."""
    s = tieng_trung.chuan(s).replace("\x02", "-")   # pdfium ghi dấu gạch nối ở cuối dòng bằng ký tự này
    return [c for c in unicodedata.normalize("NFD", s) if c not in "|\ufe0f" and c <= "\uffff" and not c.isspace() and unicodedata.category(c)[0] != "C"]


@lru_cache(maxsize=128)
def _ky_tu(p, trang):
    """([ký tự], [khung của ký tự đó]) theo thứ tự trong PDF; khung tính theo phần của trang, gốc ở góc trên trái."""
    with _khoa:
        pdf = pypdfium2.PdfDocument(p)
        try:
            t = pdf[trang - 1]
            trai, duoi, phai, tren = t.get_bbox()
            w, h, tp, chu, khung = phai - trai, tren - duoi, t.get_textpage(), [], []
            for i in range(tp.count_chars()):
                cs = _chu(chr(pdfium_c.FPDFText_GetUnicode(tp, i)))
                if cs:
                    x0, y0, x1, y1 = tp.get_charbox(i, loose=True)
                    chu += cs
                    khung += [((x0 - trai) / w, (tren - y1) / h, (x1 - trai) / w, (tren - y0) / h)] * len(cs)
            return "".join(chu), khung
        finally:
            pdf.close()


def _cung_dong(a, b):
    return min(a[3], b[3]) - max(a[1], b[1]) > 0.5 * min(a[3] - a[1], b[3] - b[1])


def _gop(khung):
    """Gộp khung ký tự thành một khung cho mỗi dòng chữ liền nhau."""
    ra = []
    for k in khung:
        if ra and _cung_dong(ra[-1], k) and k[0] - ra[-1][2] < 0.05:
            r = ra[-1]
            ra[-1] = (min(r[0], k[0]), min(r[1], k[1]), max(r[2], k[2]), max(r[3], k[3]))
        else:
            ra.append(k)
    return [[round(x, 4) for x in r] for r in ra]


def _theo_dong(chu, khung):
    """Xếp chữ của từng dòng từ trái sang phải. LibreOffice ghi ký hiệu như → ★ xuống cuối dòng dù vẽ đúng chỗ."""
    dong = []
    for i, k in enumerate(khung):
        if dong and _cung_dong(khung[dong[-1][0]], k):
            dong[-1].append(i)
        else:
            dong.append([i])
    thu_tu = [i for d in dong for i in sorted(d, key=lambda i: khung[i][0])]
    return "".join(chu[i] for i in thu_tu), [khung[i] for i in thu_tu]


def _cho(chu, s):
    i = chu.find(s)
    while s and i >= 0:
        yield i, i + len(s)
        i = chu.find(s, i + 1)


def to_sang(p, trang, trich):
    """Các khung cần tô cho câu trích. Rỗng nếu không định vị được, để màn hình nói thật thay vì tô nhầm chỗ."""
    chu, khung = _ky_tu(p, trang)
    for c, k in ((chu, khung), _theo_dong(chu, khung)):
        if lien := next(_cho(c, "".join(_chu(trich or ""))), None):
            return _gop(k[lien[0]:lien[1]])
    # Hàng của bảng: từng ô có thể nằm rời nhau trong tệp, nên tìm từng ô nhưng buộc cùng một dòng.
    o = ["".join(_chu(x)) for x in (trich or "").split(" | ")]
    for dau in _cho(chu, o[0]) if len(o) > 1 else ():
        con_lai = [next((c for c in _cho(chu, x) if _cung_dong(khung[dau[0]], khung[c[0]])), None) for x in o[1:]]
        if all(con_lai):
            return [r for c in (dau, *con_lai) for r in _gop(khung[c[0]:c[1]])]
    return []


def moc(p, trang, to, so):
    """Chỗ để mắt nhìn vào: đúng con số đang nói tới, không có thì dòng tô dài nhất. so: (chữ số, lần xuất hiện thứ mấy trong câu). dong: mép trái và phải của cả dòng chữ, để không vẽ gì đè lên chữ."""
    if not to:
        return None
    chu, khung = _ky_tu(p, trang)
    trong = lambda k: any(r[0] - 0.002 <= k[0] and k[2] <= r[2] + 0.002 and r[1] - 0.002 <= k[1] and k[3] <= r[3] + 0.002 for r in to)  # noqa: E731
    # Hai ô cạnh nhau của bảng nằm liền trong chuỗi ("9/2026" rồi "76%"), nên chữ số bên cạnh chỉ tính khi đứng sát trên trang.
    sat = lambda a, b: _cung_dong(khung[a], khung[b]) and khung[b][0] - khung[a][2] < 0.3 * (khung[a][2] - khung[a][0])  # noqa: E731

    def le(i, j):
        truoc = i > 0 and chu[i - 1].isdigit() and sat(i - 1, i)
        dau = 1 if chu[j:j + 1] in tuple(".,") else 0
        return not truoc and not (chu[j + dau:j + dau + 1].isdigit() and all(sat(x - 1, x) for x in range(j, j + dau + 1)))
    so, thu = so or ("", 0)
    cho = [(i, j) for i, j in _cho(chu, "".join(_chu(so))) if le(i, j) and all(trong(k) for k in khung[i:j])]
    o = _gop(khung[slice(*cho[min(thu, len(cho) - 1)])])[0] if cho else None
    nhin = o or max(to, key=lambda r: r[2] - r[0])
    dong = [k for k in khung if _cung_dong(k, nhin)] or [nhin]
    return {"o": nhin, "la_so": bool(o), "dong": [round(min(k[0] for k in dong), 4), round(max(k[2] for k in dong), 4)]}
