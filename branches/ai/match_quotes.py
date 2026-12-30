"""Lớp đệm giữa AI và nhánh 1, nằm ngoài bản đo đang khóa trong loi/.

AI hiểu đúng nhưng đôi khi chép câu trích sai dấu ("th  ng 11/2026") hoặc quên loại tiền, nên lúc thì khớp, lúc thì thành cảnh báo.
Ở đây mã tìm lại đúng câu đó trong trang gốc và thay bằng chữ gốc. Chữ gốc là chuẩn, AI không được sửa chữ gốc.
Không tìm được đúng một chỗ, hoặc con số trong câu khác với trang, thì để nguyên cho người xem.
"""
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402
from ai_doc import TIEN_TE, _nguyen_van  # noqa: E402
from so import gon, ra_so  # noqa: E402

GIONG = 0.85   # mức giống tối thiểu giữa câu AI chép và chữ trong trang


def _so(s):
    return re.findall(r"\d+", s)


def tim_cau(cau, trang):
    """Đoạn chữ thật trong trang giống câu AI chép nhất. None nếu không có, hoặc có hai chỗ khác nhau giống ngang nhau."""
    if tieng_trung.HAN.search(cau or ""):
        return tieng_trung.tim_cau(cau, trang)
    cau, tu = gon(cau), gon(trang).split()
    n, so, tot, diem = len(cau.split()), _so(cau), set(), GIONG
    m = SequenceMatcher(autojunk=False)
    m.set_seq2(cau)
    for dai in range(max(1, n - 2), n + 3):
        for i in range(len(tu) - dai + 1):
            doan = " ".join(tu[i:i + dai])
            m.set_seq1(doan)
            if m.real_quick_ratio() < diem or m.quick_ratio() < diem or _so(doan) != so:
                continue
            r = m.ratio()
            if r > diem:
                tot, diem = {doan}, r
            elif r == diem:
                tot.add(doan)
    return tot.pop() if len(tot) == 1 else None


DONG = r"(?:đồng|dong|vnđ|vnd|₫)"   # AI có lúc ghi "dong 298500000" hoặc "0,365 tỷ đồng" thay cho "VND 365000000"


def _them_tien(gt, cau):
    """'39000' với câu ghi '39.000 đồng' thành 'VND 39000'. Câu không ghi đúng một loại tiền thì để nguyên."""
    if m := re.fullmatch(rf"\s*{DONG}\s+(\d.*?)\s*|\s*(\d.*?)\s*{DONG}\s*", gt, re.I):
        n = ra_so(m[1] or m[2])
        return gt if n is None else f"VND {n}"
    te = [k for k, v in TIEN_TE.items() if re.search(v, cau, re.I)]
    return f"{te[0]} {gt.strip()}" if len(te) == 1 and re.fullmatch(r"\s*\d[\d.,]*\s*", gt) else gt


def noi(tra, noi_dung, kieu):
    """Sửa câu trích và loại tiền trong kết quả AI. Trả (kết quả, số dòng đã nối)."""
    if not isinstance(tra, dict) or not isinstance(tra.get("ket_qua"), list):
        return tra, 0
    trang, ra, dem = {t["trang_id"]: t["noi_dung"] for t in json.loads(noi_dung)}, [], 0
    for m in tra["ket_qua"]:
        if isinstance(m, dict) and m.get("trang_id") in trang and m.get("truong") in kieu:
            cau, gt, chu = str(m.get("trich_nguyen_van") or ""), str(m.get("gia_tri") or ""), trang[m["trang_id"]]
            moi = {**m}
            if gon(cau) and not _nguyen_van(cau, chu) and (that := tim_cau(cau, chu)):
                moi["trich_nguyen_van"] = that
                if kieu[m["truong"]] == "chu" and gon(gt).casefold() not in that.casefold() and (g := tim_cau(gt, that)):
                    moi["gia_tri"] = g
            if kieu[m["truong"]] == "tien":
                moi["gia_tri"] = _them_tien(gt, moi["trich_nguyen_van"] or "")
            dem += moi != m
            m = moi
        ra.append(m)
    return {**tra, "ket_qua": ra}, dem

