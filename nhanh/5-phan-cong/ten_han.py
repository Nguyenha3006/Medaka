"""So tên người và tên đơn vị viết bằng chữ Trung. Không AI. Từ ngữ nằm ở cau-hinh/ten-tieng-trung.json.

Chữ Trung viết liền ("鳴謝方海晴博士借出場地") nên không so từng từ được như lien_quan.py. Ở đây bỏ chức danh và đơn vị khỏi ô tên, rồi tìm đúng chuỗi tên trong câu.
Phồn thể và giản thể coi là một. Mọi hàm chỉ gợi ý; máy không chắc thì trả mức 1 (gần giống) để người giao tự xem.
"""
import json
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402

T = json.loads((duong_dan.CAU_HINH / "ten-tieng-trung.json").read_text(encoding="utf-8-sig"))
_H = "\u3005\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
HAN = re.compile(f"[{_H}]")
TRUOC, SAU = rf"(?<![^\W{_H}])", rf"(?![^\W{_H}])"   # hết từ ở phía chữ Latinh: chữ Trung đứng sát thì vẫn là hết từ ("HKU學生")
_GIAN = {ord(c): nhom[-1] for nhom in T["gian_the"].split() for c in nhom[:-1]}


def gian(s):
    """Phồn thể về giản thể, từng chữ một nên độ dài không đổi. Chỉ dùng để so."""
    return s.translate(_GIAN)


def _ds(khoa):
    return sorted({gian(x) for x in T[khoa]}, key=len, reverse=True)


_mau = lambda khoa: "|".join(map(re.escape, _ds(khoa)))  # noqa: E731
HO, HO_KEP, DON_VI_NGAN = set(gian(T["ho"])), set(_ds("ho_kep")), set(gian(T["don_vi_ngan"]))
DANH, DON_VI, DANH_GOI = _mau("danh_xung"), _mau("don_vi"), _ds("danh_goi")
_DAU, _CUOI, _TOI_DON_VI = re.compile(f"(?:{DANH})"), re.compile(f"(?:{DANH})$"), re.compile(f".*(?:{DON_VI})")
_NOI_TRUOC, _NOI_SAU = set(gian(T["noi_truoc"])), set(gian(T["noi_sau"]))


def _la_ten(s):
    """Họ quen thuộc và đủ độ dài: 方海晴, 王明, 歐陽文德, 陳方安生."""
    return s[:2] in HO_KEP and 3 <= len(s) <= 4 or s[:1] in HO and (2 <= len(s) <= 3 or len(s) == 4 and s[1] in HO)


def _bo_danh(s):
    danh = []
    while m := s and (_CUOI.search(s) or _DAU.match(s)):
        danh.append(m[0])
        s = s[:m.start()] + s[m.end():]
    return s, danh


def _manh(s):
    """Một đoạn chữ Trung liền nhau trong ô tên: (tên hoặc '', các chức danh, có chắc không)."""
    con, danh = _bo_danh(s)
    m = _TOI_DON_VI.match(con)
    if not con or m and m.end() == len(con):
        return "", danh, True   # chỉ có chức danh, hoặc chỉ có tên đơn vị
    if _la_ten(con):
        return con, danh, True
    cat = [m.end()] if m else []
    for i in [*cat, *(i + 1 for i in range(len(con) - 1, 0, -1) if con[i] in DON_VI_NGAN)]:   # "香港大學教育系方海晴"
        ten, them = _bo_danh(con[i:])
        if _la_ten(ten):
            return ten, danh + them, True
    if con[-1] in DON_VI_NGAN and len(con) > 2:
        return "", danh, True
    con, them = _bo_danh(con[cat[0]:] if cat else con)
    return con if 1 <= len(con) <= 4 else "", danh + them, False


@lru_cache(1024)
def tach(o_ten):
    """Ô tên giám khảo thành {ten: [(tên, có chắc)], goi: ["陳教授"], sach: không còn chữ Trung nào máy không hiểu, con_lai: phần không phải chữ Trung}. Tên đã đổi về giản thể."""
    s = gian(unicodedata.normalize("NFC", str(o_ten or "")))
    trang = r"[ \u3000]+"
    s = re.sub(rf"(?<![{_H}])[{_H}](?:{trang}[{_H}]){{1,3}}(?![{_H}])", lambda m: re.sub(trang, "", m[0]), s)   # "王　明", "方 海 晴"
    s = re.sub(rf"(?<![{_H}])([{_H}]){trang}([{_H}]{{2}})(?![{_H}])", lambda m: m[1] + m[2] if m[1] in HO and not _bo_danh(m[2])[1] else m[0], s)
    ten, goi, sach = [], [], True
    for m in re.finditer(f"[{_H}]+", s):
        t, danh, chac = _manh(m[0])
        sach = sach and chac
        ho = t[:2] if t[:2] in HO_KEP else t[:1]
        goi += [ho + g for d in danh for g in DANH_GOI if d.endswith(g)] if ho in HO | HO_KEP else []
        if len(t) > 1 and (t, chac) not in ten:
            ten.append((t, chac))
    return {"ten": ten, "goi": list(dict.fromkeys(goi)), "sach": sach, "con_lai": re.sub(f"[{_H}\u3000-\u303f\uff00-\uffef]+", " | ", s)}


def so(o_ten, ten):
    """Tên trong ô giám khảo với tên một người trong hồ sơ: 2 là trùng, 1 là gần giống, 0 là khác."""
    kq = 0
    for a, chac_a in tach(o_ten)["ten"]:
        for b, chac_b in tach(ten)["ten"]:
            if a == b:
                kq = max(kq, 2 if chac_a and chac_b else 1)
            else:
                ngan, dai = sorted((a, b), key=len)
                if dai.endswith(ngan) and (len(ngan) > 2 or ngan[0] not in HO):   # thiếu họ, hoặc 方安生 với 陳方安生
                    kq = max(kq, 1)
    return kq


def _hai_chu(c, dau, cuoi):
    """Tên hai chữ dễ là một phần của chữ khác ("國王明天"), nên xem chữ hai bên."""
    truoc, sau = c[max(0, dau - 6):dau], c[cuoi:cuoi + 6]
    trai = not truoc or not HAN.match(truoc[-1]) or truoc[-1] in _NOI_TRUOC or _CUOI.search(truoc) or re.search(f"(?:{DON_VI})$", truoc)
    phai = not sau or not HAN.match(sau) or sau[0] in _NOI_SAU or _DAU.match(sau)
    return bool(trai) + bool(phai)


def tim(o_ten, chu):
    """Người trong ô tên có được nhắc trong câu không: (2 hoặc 1 như trên, đúng chữ trong câu), hoặc None."""
    chu = unicodedata.normalize("NFC", chu)
    if not HAN.search(chu):
        return None
    c, o, gan = gian(chu), tach(o_ten), None
    for ten, chac in o["ten"]:
        for m in re.finditer(r"\s*".join(map(re.escape, ten)), c):
            muc = 2 if len(ten) > 2 else _hai_chu(c, *m.span())
            if muc == 2 and chac:
                return 2, chu[m.start():m.end()]
            gan = gan or (1, chu[m.start():m.end()]) if muc else gan
    for g in () if gan else o["goi"]:   # hồ sơ chỉ viết "陳教授"
        if m := re.search(re.escape(g), c):
            gan = gan or (1, chu[m.start():m.end()])
    return gan


# --- Đơn vị

_CUNG = [[gian(x) if HAN.search(x) else x.casefold() for x in nhom] for nhom in T["cung_don_vi"]]


def co(cum, chu):
    """cum có nằm trong chu không, cả hai đã qua lien_quan.gon(). Hết từ chỉ xét ở phía chữ Latinh, vì chữ Trung viết liền."""
    return bool(cum) and re.search((TRUOC if not HAN.match(cum[0]) else "") + re.escape(cum) + (SAU if not HAN.match(cum[-1]) else ""), chu) is not None


def don_vi(o):
    """Các cách viết của đơn vị trong một ô, đã qua lien_quan.gon(): cả cụm, tên trường hay công ty đứng đầu cụm, và tên tiếng Anh hay tiếng Trung tương ứng."""
    ra = []
    for cum in re.findall(f"[{_H}]+", o):
        dau = re.match(f".{{2,}}?(?:{DON_VI})", cum)
        ra += [x for x in (cum, dau and dau[0]) if x and len(x) > 2]
    la = " ".join(re.sub(f"[{_H}\u3000-\u303f\uff00-\uffef()]+", " ", o).split()) if ra else o
    ra += [la] if " " in la else []
    ra += [x for nhom in _CUNG if any(co(x, o) for x in nhom) for x in nhom]
    return list(dict.fromkeys(ra))


# --- Câu khai báo

KHAI = re.compile(_mau("khai_bao"))
_KHONG = re.compile(f"(?:{_mau('khong')}|(?:{_mau('chu_ngu')})+|.*(?:(?:{_mau('phu_dinh')}).*(?:{_mau('quan_he')})|(?:不认识|无(?:任何|直接|间接|可|需|须)*(?:{_mau('quan_he')}))).*)")
_TRU = re.compile(f"(?:{_mau('tru')})|(?<!未)(?<!不)曾")


def khong_quan_he(cau):
    """'與所有隊伍沒有任何關係', '無'. Vế nào cũng phải là nói không: '沒有收取報酬，擔任顧問' thì không tính. cau đã qua lien_quan.gon()."""
    ve = [v for v in re.split(r"[,，、]", cau.replace(" ", "")) if v]
    return bool(HAN.search(cau)) and not _TRU.search(cau) and all(_KHONG.fullmatch(v) for v in ve) and not re.fullmatch(f"(?:{_mau('chu_ngu')}|[,，、])+", cau)
