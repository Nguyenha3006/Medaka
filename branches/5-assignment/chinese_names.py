"""So tên người và tên đơn vị viết bằng chữ Trung. Không AI. Từ ngữ nằm ở config/chinese-names.json.

Chữ Trung viết liền ("鳴謝方海晴博士借出場地") nên không so từng từ được như conflict_check.py. Ở đây bỏ chức danh và đơn vị khỏi ô tên, rồi tìm đúng chuỗi tên trong câu.
Phồn thể và giản thể coi là một. Mọi hàm chỉ gợi ý; máy không chắc thì trả mức 1 (gần giống) để người giao tự xem.
"""
import json
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402

T = json.loads((duong_dan.CAU_HINH / "chinese-names.json").read_text(encoding="utf-8-sig"))
_H = "\u3005\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
HAN = re.compile(f"[{_H}]")
TRUOC, SAU = rf"(?<![^\W{_H}])", rf"(?![^\W{_H}])"   # hết từ ở phía chữ Latinh: chữ Trung đứng sát thì vẫn là hết từ ("HKU學生")
_GIAN = {ord(c): nhom[-1] for nhom in T["gian_the"].split() for c in nhom[:-1]}


def gian(s):
    """Phồn thể về giản thể, từng chữ một nên độ dài không đổi. Chỉ dùng để so."""
    return s.translate(_GIAN)


def nguyen_khoi(mau):
    """Viết lại nhóm (?>…) thành (?=(…)) và tham chiếu, vì Python 3.10 chưa có nhóm này."""
    ra, mo = [], []
    for i, x in enumerate(re.findall(r"\(\?>|\\.|\[[^\]]*\]|.", mau)):
        ra.append(f"(?:(?=(?P<g{i}>" if x == "(?>" else x)
        if x[0] == "(":
            mo.append(i if x == "(?>" else None)
        elif x == ")" and (g := mo.pop()) is not None:
            ra.append(f")(?P=g{g}))")
    return "".join(ra)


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
# Đọc như lien_quan._CAU_KHONG: mỗi cụm một nhãn, rồi so cả chuỗi nhãn với khuôn câu, nên "我不是沒有關係" và "指導該隊沒有利益衝突" không phải là nói không. Có cả chữ Quảng Đông hay viết: 冇, 唔識.
_CUM = {
    "K": "沒有 無 冇 毫無 概無 絕無 暫無 全無 皆無 沒 從沒有 從沒 從來沒 從來冇 從未有 從來未有", "z": "否 不適用 none no nil noconflict noconflicts noconflictofinterest noconflictsofinterest",
    "X": "不認識 唔認識 不熟悉 唔熟悉 不相識 互不相識 素不相識 互不認識", "x": "唔識 不識", "H": "有", "I": "獨立於 獨立", "~": "過", "e": "的 嘅 之", "t": "在 喺",
    "i": "我 本人 我們 我哋", "m": "在此 聲明 謹此 確認 茲 特此 申明 承諾 保證 謹", "w": "與 和 跟 對 同 及 於 以及", "o": "或 或者 、",
    "g": "現時 目前 現在 暫時 至今 迄今 截至目前 截至現時 據我所知 就我所知 據本人所知 就本人所知 完全 絕對 都 也 均 亦 並 皆 本次比賽 是次比賽 在本次比賽 在是次比賽 在本次比賽中 在是次比賽中 本次活動 是次活動 的情況 情況 none",
    "D": "參賽 參賽者 參加 參加者 參與者 隊伍 團隊 隊 隊員 者 申請 申請人 申請者 人 單位 成員 之間 這些 這 該 該等 此 其 項目 比賽 活動 學生 學校 機構 作品 支 個 位 名 方 們 他們 她們 佢哋 內 中 本次 是次 doi team teams",
    "N": "任何 任何一 任何一個 任何一支 任何一位 任何一名 任何一方 任何形式的 任何形式嘅", "L": "所有 全部 各 每 每個 每一 一切",
    "A": "個人 工作 業務 商業 生意 財務 財政 金錢 經濟 私人 師生 僱傭 雇傭 專業 學術 社交 血緣 姻親 上 潛在 實際或潛在 潛在或實際 已知 直接或間接 直接及間接 直接和間接 直接與間接 直接間接 直接或者間接", "B": "利益",
    "P": "親屬 親戚 親友 家人 家屬 親人 朋友 家庭 同事", "Q": "關係 衝突 利益衝突 利益關係 利益往來 聯繫 關連 關聯 瓜葛 牽涉 交情 私交 conflict conflicts conflictofinterest conflictsofinterest relationship relationships relation",
    "V": "認識 熟悉 指導 教導 輔導 任教 擔任 參與 共事 協助 資助 贊助", "W": "合作 接觸 聯絡 往來 來往", "R": "導師 顧問 老師 教練 職務 負責人", "T": "事項 事宜 事 嘢 資料",
    "S": "需要申報 須申報 需申報 可申報 須要申報 要申報 可供申報 須作申報 需作申報", "!": "其中 其他 申報"}
_NHAN = {gian(cum): nhan for nhan, ds in _CUM.items() for cum in ds.split()}
for _khoa, _nhan in (("phu_dinh", "K"), ("khong", "z"), ("quan_he", "Q"), ("chu_ngu", "g"), ("khai_bao", "Y")):   # chữ người dùng thêm vào tệp cấu hình
    _NHAN = {**dict.fromkeys(_ds(_khoa), _nhan), **_NHAN}
_NHAN |= dict.fromkeys(_ds("tru"), "!")
_TACH_CUM = re.compile("|".join(map(re.escape, sorted(_NHAN, key=len, reverse=True))) + "|.")
_DOI = "[DNe]+"
_DT = "(?>N?(?:[ABPW]e?[ow]?(?=[ABPWQ]))*[QBW])"
_NG = f"{_DT}(?:[ow]{_DT})*"
_KHONG_CO = "|".join((
    "[Kz]", f"K{_NG}S?", "KN?T?S", f"KN?Se?(?:T|{_NG})", f"Kw{_DOI}(?:H?{_NG}|[VW]~?)",   # "沒有任何利益衝突", "無須申報", "沒有需要申報的利益", "冇同任何隊伍有關係"
    f"K[VW]~?(?:[ow][VW]~?)*(?:w?{_DOI}[RAW]?)?", f"KN?P(?:[ow]P)*(?:t?{_DOI})?", f"X(?:w?{_DOI})?", f"x{_DOI}", "I[DNLe]+"))   # "從未指導任何參賽隊伍", "沒有親友參賽", "唔識任何一隊"
_MO = "(?>(?:i(?![iDNLe])|[mg]|w[DNLe]+|[LN][DNe]*)*)"   # "我的隊伍沒有衝突" không phải lời khai của giám khảo về các đội
_VE = f"(?>(?:(?:i?w[DNLe]+)?(?:Y|{_NG}):[Kz]g*|{_MO}(?:{_KHONG_CO})g*z?)(?=[,:]|$|[ow]g*K))"
_CAU_KHONG = re.compile(nguyen_khoi(f"(?:{_MO}[,:])*{_VE}(?:(?:[,:]|[ow](?=g*K)){_VE}|,{_MO}(?=,|$))*"))


def khong_quan_he(cau):
    """'與所有隊伍沒有任何關係', '無', '冇利益衝突'. Vế nào cũng phải là nói không: '沒有收取報酬，擔任顧問' thì không tính. cau đã qua lien_quan.gon()."""
    nhan = "".join(_NHAN.get(x, x if x in ",:" else "?") for x in _TACH_CUM.findall(re.sub("[，,]+", ",", re.sub(r"[\s\"“”「」]", "", cau).replace("：", ":")).strip(",:")))
    return bool(HAN.search(cau)) and len(nhan) <= 150 and "?" not in nhan and _CAU_KHONG.fullmatch(nhan) is not None
