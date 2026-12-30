"""Bảng Excel mẫu bằng tiếng Anh hoặc tiếng Trung, và đổi bảng người ta điền xong về nhãn tiếng Việt mà máy đọc.

Tên trang, tên cột và nhãn dịch bằng dictionaries/spreadsheets.json (câu riêng của bảng) rồi tới từ điển chung. Lúc đọc lại, chỉ đổi đúng những nhãn máy biết trước, chữ người ta điền thì giữ nguyên.
Không gọi AI, không gửi gì ra ngoài.
"""
import io
import json
import re
from functools import lru_cache

from openpyxl import load_workbook

import translate_text as dich

THU_TU = {"en": 0, "zh": 1}
NGUON = re.compile(r"(\w+), (đoạn|mục) ([\d.]+(?:\([a-z]\))?)")   # chỗ trong thể lệ, như “CUHK, mục 3.5”
CACH_GOI = "Phần bắt buộc"
DANH_SACH = {("Tiêu chí", 5), ("Kỳ báo cáo", 4)}   # ô liệt kê, máy tách bằng dấu ; nên dịch từng mục


@lru_cache(None)
def _rieng():
    return json.loads((dich.DAY / "spreadsheets.json").read_text(encoding="utf-8"))


def cau(chu, tieng, trang=""):
    if tieng == "vi" or not chu.strip():
        return chu
    r = _rieng()
    if x := r.get(f"{trang}|{chu}") or r.get(chu):
        return x[THU_TU[tieng]]
    if chu.startswith("Nhận xét: "):   # tên cột ghép với tên tiêu chí
        return ("Comment: " if tieng == "en" else "評語：") + cau(chu[10:], tieng, trang)
    if m := NGUON.fullmatch(chu):
        return f"{m[1]}, {'para.' if m[2] == 'đoạn' else 'section'} {m[3]}" if tieng == "en" else f"{m[1]}，第 {m[3]} {'段' if m[2] == 'đoạn' else '節'}"
    return dich.dich(chu, tieng)


def _gon(x):
    return " ".join(str(x or "").split()).casefold()


def _sua_cong_thuc(ct, doi):
    return re.sub(r"'((?:[^']|'')+)'!|([\w.]+)!", lambda m: f"'{doi.get(m[1] or m[2], m[1] or m[2])}'!", ct)


def sang(noi_dung, tieng, giu=None, hang_ten=False):
    """Tệp Excel tiếng Việt vừa tạo, đổi sang tieng. Công thức vẫn chỉ đúng trang.

    giu: {tên trang: dòng}: từ dòng đó xuống là tên người, mã hồ sơ, tên đợt. Những chữ này phải khớp với sổ nên không dịch.
    hang_ten: dòng đầu là tên các dự án, cũng giữ nguyên.
    """
    if tieng not in THU_TU:
        return noi_dung
    wb = load_workbook(io.BytesIO(noi_dung))
    doi, giu = {w.title: cau(w.title, tieng) for w in wb}, giu or {}
    for w in wb:
        ten = w.title
        for hang in w.iter_rows():
            for o in hang:
                if not isinstance(o.value, str):
                    continue
                if o.value.startswith("="):
                    o.value = _sua_cong_thuc(o.value, doi)
                elif o.row >= giu.get(ten, 1e9) or hang_ten and o.row == 1:
                    continue
                elif ten == CACH_GOI and o.column == 2 and o.row > 1:   # cách gọi tiếng Việt chỉ cần khi đội viết tiếng Việt
                    o.value = "; ".join(x for x in o.value.split("; ") if not dich.con_viet(x)) or o.value
                elif (ten, o.column) in DANH_SACH and o.row > 1:
                    o.value = "; ".join(cau(x, tieng, ten) for x in o.value.split("; "))
                else:
                    o.value = cau(o.value, tieng, ten)
        for v in w.data_validations.dataValidation:
            if v.formula1 and v.formula1.startswith('"'):
                v.formula1 = '"' + ",".join(cau(x[:1].upper() + x[1:], tieng, ten).lower() for x in v.formula1.strip('"').split(",")) + '"'
                v.error = cau(v.error, tieng, ten) if v.error else v.error
    for w in wb:
        w.title = doi[w.title]
    wb.save(ra := io.BytesIO())
    return ra.getvalue()


def ve_viet(wb, trang, cot_a=None):
    """Đổi tên trang, tên cột (và nhãn ở cột A) của bảng tiếng Anh hoặc tiếng Trung về tiếng Việt, ngay trên wb.

    trang: {tên trang: [tên cột]}. cot_a: {tên trang: [nhãn ở cột A]}. Bảng tiếng Việt thì không đổi gì.
    """
    nguoc = {_gon(cau(t, x)): t for t in trang for x in THU_TU} | {_gon(t): t for t in trang}
    doi = {w.title: nguoc[_gon(w.title)] for w in wb if _gon(w.title) in nguoc and w.title not in trang}
    if len(set(doi.values()) | {w.title for w in wb if w.title in trang}) < len(doi) + sum(w.title in trang for w in wb):
        return wb   # hai trang cùng ứng với một tên: để nơi đọc báo thiếu, không đoán
    for w in wb:
        w.title = doi.get(w.title, w.title)
    for w in wb:
        if doi:
            for hang in w.iter_rows():
                for o in hang:
                    if isinstance(o.value, str) and o.value.startswith("=") and "!" in o.value:
                        o.value = _sua_cong_thuc(o.value, doi)
        for nhan, o_nhan in ((trang.get(w.title), w[1]), ((cot_a or {}).get(w.title), w["A"] if w.max_row > 1 else ())):
            if nhan:
                n = {_gon(cau(c, x, w.title)): c for c in nhan for x in THU_TU} | {_gon(c): c for c in nhan}
                for o in o_nhan:
                    if isinstance(o.value, str) and _gon(o.value) in n and o.value.strip() != n[_gon(o.value)]:
                        o.value = n[_gon(o.value)]
    return wb
