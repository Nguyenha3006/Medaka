"""So một giám khảo với một hồ sơ để tìm chỗ có thể xung đột lợi ích. Không AI. Chỉ gợi ý kèm nguồn, người quyết.

So bỏ dấu và không phân biệt hoa thường, nên có thể báo thừa hai người trùng tên. Câu trong hồ sơ được đưa ra để người giao tự xem.
Tên và đơn vị viết bằng chữ Trung thì so ở ten_han.py.
"""
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ten_han  # noqa: E402
from ten_han import HAN, co  # noqa: E402

CHUNG = {"gmail.com", "yahoo.com", "yahoo.com.vn", "outlook.com", "hotmail.com", "icloud.com", "proton.me", "example.com", "example.org"}
KHAI = re.compile(r"khai báo (?:quan hệ|lợi ích|xung đột)|xung đột lợi ích|quan hệ lợi ích|conflicts? of interest|declaration of interest", re.I)
KHONG = {"", "khong", "khong co", "none", "no", "nil", "n/a"}
# "Không có quan hệ nào với các đội trong vòng này", "Chưa từng làm việc với đội nào"
KHONG_CO = re.compile(r"(?:(?:toi|minh|hien|em) )*(?:khong|chua)(?: he| tung)?(?: co)?(?: bat ky| bat cu| moi)?(?: moi)? (?:quan he|xung dot|lien quan|loi ich|quen|biet|huong dan|lam viec|co van|gi|ai)\b|no (?:conflicts?|relationships?|relations?)\b|(?:khong|none|nil|no|n/a)$")
TRU = re.compile(r"\b(?:nhung|tuy nhien|tru|ngoai|rieng|but|except|however)\b|(?<!khong )(?<!chua )\btung\b")


def gon(s):
    """'Trần  Thị Đào' -> 'tran thi dao'. Chữ Trung phồn thể về giản thể."""
    s = ten_han.gian(unicodedata.normalize("NFD", str(s or "").replace("đ", "d").replace("Đ", "D")))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip().casefold()


HOC_HAM = {"gs", "pgs", "ts", "tskh", "ths", "th.s", "cn", "ks", "bs", "ck1", "ck2", "cki", "ckii", "ncs", "nsnd", "nsut", "ngnd", "ngut", "dr", "prof", "professor", "phd", "ph.d", "msc", "mr", "mrs", "ms", "mba",
           "giao su", "pho giao su", "tien si", "tien sy", "thac si", "thac sy", "cu nhan", "ky su", "bac si", "nghien cuu sinh", "giang vien", "chuyen gia", "nha giao", "thay giao", "co giao", "giam khao"}
XUNG_HO = {"thay", "co", "ong", "ba", "anh", "chi"}


def ten_tran(s):
    """'PGS.TS. Nguyễn Văn Nam (ĐH Huế)' -> 'Nguyễn Văn Nam'. Chỉ bỏ khi phần còn lại vẫn đủ họ và tên, để không cắt nhầm tên thật."""
    s = " ".join(unicodedata.normalize("NFC", str(s or "")).split())
    x = re.sub(r"\s*[(\[{][^)\]}]*[)\]}]\s*", " ", s).strip()
    x = re.split(r"\s*[,;|/]\s*(?=\D)|\s+[-–—]\s+", x)
    x = next((p for p in x if len(_bo_danh(p)) > 1), None)
    return s if not x or re.search(r"\d", x) else " ".join(_bo_danh(x))   # có chữ số thì là tên đặt tạm như "Giám khảo thử 1"


def _bo_danh(s):
    tu = [t for t in re.split(r"\s+|(?<=[^\W\d_])\.(?=[^\W\d_]{2})", s.strip()) if t.strip(".")]
    la = lambda ds, tap: gon(" ".join(ds)).strip(".") in tap  # noqa: E731
    while len(tu) > 2:
        n = next((n for n in (3, 2, 1) if len(tu) - n > 1 and la(tu[:n], HOC_HAM | XUNG_HO)), 0)
        if n:
            tu = tu[n:]
        elif la(tu[-1:], HOC_HAM):
            tu = tu[:-1]
        else:
            break
    return tu


def _dau(tu):
    return sorted(c for c in unicodedata.normalize("NFD", tu.replace("đ", "d\u0335").replace("Đ", "D\u0335")) if unicodedata.combining(c))


def nhac_ten(ten, chu):
    """ten có được nhắc trong chu không. Gõ không dấu vẫn nhận ra, nhưng "Trân trọng" không phải là "Trần Trọng"."""
    return next(cho_nhac(ten, chu), None) is not None


def cho_nhac(ten, chu):
    """Từng chỗ trong chu nhắc tới ten, đúng chữ người ta đã viết."""
    chu, kin, vt = unicodedata.normalize("NFC", chu), [], []
    for i, c in enumerate(chu):
        for x in " " if c.isspace() else gon(c) or ("" if unicodedata.combining(c) else c):
            if x != " " or kin and kin[-1] != " ":
                kin.append(x)
                vt.append(i)
    cum, tu = gon(ten), " ".join(unicodedata.normalize("NFC", ten).split()).split()
    khong_dau = not any(map(_dau, tu))
    for m in re.finditer((ten_han.TRUOC if not HAN.match(cum[0]) else "") + re.escape(cum) + (ten_han.SAU if not HAN.match(cum[-1]) else ""), "".join(kin)) if cum else ():
        goc = chu[vt[m.start()]:vt[m.end() - 1] + 1].split()
        if khong_dau or len(goc) != len(tu) or all(_dau(a) in ([], _dau(b)) for a, b in zip(goc, tu)):
            yield " ".join(goc)


# --- So tên người. Ô tên giám khảo thường ghi kèm học hàm, chức vụ, đơn vị, số thứ tự, và mỗi nơi ghi một kiểu, nên không cắt lấy "phần tên"
#     mà so mọi cụm có thể là tên. Không chắc thì nói là gần giống, người giao tự xem.

NGAN = re.compile(r"[,;|/()\[\]{}<>:•\n]|\s[-–—]\s")
DANH = {tuple(re.findall(r"\w+", x)) for x in HOC_HAM | XUNG_HO} | {("t", "s"), ("g", "s"), ("p", "g", "s"), ("gk",), ("assoc",), ("associate",), ("assistant",), ("miss",)}


@lru_cache(4096)
def _cac_tu(s):
    """[(chữ bỏ dấu, dấu, viết hoa, đầu, cuối)] của từng từ; từ có chữ số thì bỏ."""
    s = HAN.sub(" ", unicodedata.normalize("NFC", s))   # "香港大學Dr. Fong的": chữ Latinh đứng sát chữ Trung vẫn là từ riêng
    return s, [(gon(m[0]), _dau(m[0]), m[0][0].isupper(), m.start(), m.end()) for m in re.finditer(r"\w+", s) if m[0].isalpha()]


def cac_ten(o_ten):
    """Như _ten_latinh, kể cả tên viết bằng chữ Trung."""
    if not HAN.search(str(o_ten or "")):
        return _ten_latinh(o_ten)
    h, (la, chac) = ten_han.tach(o_ten), _ten_latinh(o_ten)
    nguoi = [t for t, _ in h["ten"]]
    chac = h["sach"] and all(c for _, c in h["ten"]) and (len(nguoi) == 1 and (chac or not la) or not nguoi and chac)   # "方海晴博士 Dr. Fong Hoi Ching" là một người
    return [*la, *([(t, [], True, 0, len(t))] for t in nguoi)], chac


@lru_cache(1024)
def _ten_latinh(o_ten):
    """(các cụm từ hai chữ trở lên có thể là tên người trong ô tên, có chắc đó là đúng một tên người không). Bỏ qua chữ Trung."""
    if HAN.search(str(o_ten or "")):
        o_ten = ten_han.tach(o_ten)["con_lai"]
    ra, sach = [], re.sub(r"\S+@\S+", " ", str(o_ten or ""))
    for doan in NGAN.split(sach):
        tu = _cac_tu(doan)[1]
        while n := next((n for n in (3, 2, 1) if tuple(t[0] for t in tu[:n]) in DANH and len(tu) >= n), 0):
            if len(tu) - n < 2 and n == 1 and tu[0][0] in XUNG_HO | {"an"} and len(tu) > 1:
                break   # "Bà Triệu", "Cô Lan" có thể là cả tên
            tu = tu[n:]
        while len(tu) > 2 and tu[-1][0] not in XUNG_HO and (tu[-1][0],) in DANH:   # "Đinh Phương Anh": chữ "Anh" là tên
            tu = tu[:-1]
        if tu:
            ra.append(tu)
    nhieu = [t for t in ra if len(t) > 1]
    return (nhieu or ra), len(ra) == 1 and 2 <= len(ra[0]) <= 4 and not re.search(r"\d", sach)


def ten_chua_ro(o_ten):
    """Máy không chắc đâu là tên người trong ô này, nên có thể bỏ sót. Tên đặt tạm như "Giám khảo thử 1" thì không tính."""
    cum, chac = cac_ten(o_ten)
    if HAN.search(str(o_ten or "")):
        return not chac and not (re.search(r"\d", o_ten) and not cum)
    if max(map(len, cum), default=0) < 2:
        return bool(cum) and not re.search(r"\d", o_ten)
    return not chac or len(cum[0]) == 2 and cum[0][0][0] in XUNG_HO   # "Thầy Hưng"


def _so_tu(a, b):
    """Hai dãy từ cùng độ dài: 2 là cùng tên, 1 là gần giống (thiếu dấu ở vài chữ, viết tắt chữ đệm), 0 là khác."""
    khong_dau, gan = not any(t[1] for t in a) or not any(t[1] for t in b), False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            if min(len(x[0]), len(y[0])) > 1 or x[0][0] != y[0][0] or x is a[-1]:
                return 0   # viết tắt được họ và chữ đệm, còn tên gọi viết tắt thì không đủ để so
            gan = True
        elif x[1] != y[1] and not khong_dau:
            if x[1] and y[1]:
                return 0   # "Hùng" và "Hưng" là hai tên
            gan = True
    return 1 if gan else 2


def _cua_so(tu):
    """Các cụm đem so: cả cụm nếu ngắn, và mọi đoạn 3, 4 chữ viết hoa liền nhau trong cụm dài."""
    hoa = lambda ds: all(t[2] for t in ds) or not any(t[2] for t in tu)  # noqa: E731
    return [tu] * (2 <= len(tu) <= 4) + [d for n in (4, 3) for i in range(len(tu) - n + 1) if hoa(d := tu[i:i + n]) and len(d) < len(tu)]


def _gan(a, b):
    """Hai tên không trùng hẳn nhưng có thể là một người: đảo thứ tự, bỏ hoặc viết tắt chữ đệm, chỉ ghi tên gọi."""
    if len(a) == 1 or len(b) == 1:
        (n,), dai = sorted((a, b), key=len)
        return len(n[0]) > 1 and n[0] == dai[-1][0] and (n[1] == dai[-1][1] or not n[1] or not any(t[1] for t in dai))
    if len(a) == 2 < len(b) and _so_tu(a, b[-2:]):
        return True   # chỉ ghi "Phương Anh" cho Đinh Phương Anh
    for x in (a, [*a[1:], a[0]], [a[-1], *a[:-1]]):
        # Tên gọi phải viết đủ; chữ đệm của bên này nằm trọn trong chữ đệm của bên kia.
        if len(x[-1][0]) > 1 and len(b[-1][0]) > 1 and _so_tu([x[0], x[-1]], [b[0], b[-1]]):
            ngan, dai = sorted((x[1:-1], b[1:-1]), key=len)
            con = iter(dai)
            if all(any(_so_tu([t], [k]) for k in con) for t in ngan):
                return True
    return False


def so_nguoi(o_ten, ten):
    """Tên trong ô giám khảo so với tên một người: 2 là trùng, 1 là gần giống, 0 là khác."""
    kq, nguoi = ten_han.so(o_ten, ten), max(_ten_latinh(ten)[0], key=len, default=[])
    if not nguoi or kq == 2:
        return kq
    for tu in _ten_latinh(o_ten)[0]:
        n = len(nguoi)
        if len(tu) == 1 and re.search(r"\d", o_ten):
            continue   # tên đặt tạm: "Giám khảo thử 1"
        if n > 1:
            kq = max([kq, *(_so_tu(tu[i:i + n], nguoi) for i in range(len(tu) - n + 1))])
        if kq < 2 and any(_gan(x, nguoi) for x in (_cua_so(tu) or [tu] * (len(tu) == 1))):
            kq = max(kq, 1)
    return kq


def tim_nguoi(o_ten, chu):
    """Người trong ô tên có được nhắc trong câu không: (2 hoặc 1 như trên, đúng chữ trong câu), hoặc None."""
    han = ten_han.tim(o_ten, chu)
    if han and han[0] == 2:
        return han
    cau, tu = _cac_tu(chu)
    lien = lambda i, j: all(re.fullmatch(r"[\s.\-]{1,3}", cau[tu[k][4]:tu[k + 1][3]]) for k in range(i, j - 1))  # noqa: E731
    lay = lambda i, j: cau[tu[i][3]:tu[j - 1][4]]  # noqa: E731
    gan = han
    for cum in _ten_latinh(o_ten)[0]:
        for x in _cua_so(cum):
            n = len(x)
            for i in range(len(tu) - n + 1):
                doan = tu[i:i + n]
                # Tên hai chữ viết thường thì dễ là chữ thường: "thành đạt", "phản ánh".
                if doan[0][0][0] == x[0][0][0] and lien(i, i + n) and (kq := _so_tu(x, doan)) and (n > 2 or all(t[2] for t in doan)):
                    if kq == 2 and not (n == 2 and i and tu[i - 1][2] and lien(i - 1, i + 1)):   # "Văn Hưng" nằm trong "Mạc Văn Hưng" thì chỉ là gần giống
                        return 2, lay(i, i + n)
                    gan = gan or (1, lay(i, i + n))
            for i in range(len(tu)) if not gan else ():
                for m in (4, 3, 2):
                    doan = tu[i:i + m]
                    if len(doan) == m and all(t[2] for t in doan) and lien(i, i + m) and _gan(x, doan):
                        gan = gan or (1, lay(i, i + m))
                        break
    return gan


def ten_khac_chu(o_ten, thanh_vien):
    """Ô giám khảo và danh sách đội viết bằng hai thứ chữ, như "Fong Hoi Ching" với 方海晴. Máy không đổi được từ chữ này sang chữ kia nên không so được."""
    han = lambda s: bool(HAN.search(s))  # noqa: E731
    la = lambda s: bool(_ten_latinh(s)[0])  # noqa: E731
    doi = [t["ten"] for t in thanh_vien]
    return any(han(o_ten) and not la(o_ten) and not han(t) or la(o_ten) and not han(o_ten) and han(t) and not la(t) for t in doi)


def noi(d):
    m = re.match(r"(?:trang|slide) \d+", d["vi_tri"] or "")
    return f"{d['tep']} {m[0].replace('slide', 'trang') if m else d['vi_tri']}"


def khai_bao(dong):
    """Câu khai báo lợi ích trong hồ sơ: [{noi, trich}]. Rỗng nếu hồ sơ không có phần này."""
    return [{"noi": noi(d), "trich": d["chu"]} for d in dong if d["co"] is None and (KHAI.search(d["chu"]) or ten_han.KHAI.search(gon(d["chu"])))]


def khai_khong(khai):
    """Bản khai nói là không có quan hệ. Chỉ một câu không chắc cũng tính là có khai, để người đọc lại."""
    return all(c in KHONG or KHONG_CO.match(c) and not TRU.search(c) or ten_han.khong_quan_he(c) for c in (x.strip(" ,，") for x in re.split(r"[.;\n。；]", gon(khai))))


def _du_rieng(x):
    """Tên đủ dài để tìm trong bản khai. Chữ Trung thì hai chữ đã là một tên."""
    return len(x) > 2 or len(x) == 2 and bool(HAN.search(x))


def soat(gk, hs):
    """gk: {ten, don_vi, email, khai_bao}. hs: {ma, ten, thanh_vien: [{ten, noi}], email: [{email, noi}], dong, doi_khac: [mã hoặc tên đội khác]}. Trả [{chu, noi, trich}].
    Có thêm khai: True nghĩa là chính giám khảo đã khai có quan hệ với đội này, không phải máy ngờ; người đó không được giao."""
    ra, dv, khai = [], [x for x in ten_han.don_vi(gon(gk["don_vi"])) if x], gon(gk["khai_bao"])
    them = lambda chu, noi="", trich="", **k: ra.append({"chu": chu, "noi": noi, "trich": trich, **k})  # noqa: E731
    for t in hs["thanh_vien"]:
        if muc := so_nguoi(gk["ten"], t["ten"]):
            them("Trùng tên với một thành viên của đội" if muc == 2 else "Tên gần giống một thành viên của đội", t["noi"], t["ten"])
    thu = gk["email"].strip().casefold()
    for e in hs["email"]:
        e_doi = e["email"].casefold()
        if thu and thu == e_doi:
            them("Trùng email liên hệ của đội", e["noi"], e["email"])
        elif thu and "@" in thu and thu.split("@")[1] == e_doi.split("@")[-1] and thu.split("@")[1] not in CHUNG:
            them("Email cùng tên miền với email của đội", e["noi"], e["email"])
    thay, gan = {"dv": False, "ten": bool(ra)}, None
    for d in hs["dong"]:
        if d["co"] is not None:
            continue
        chu = gon(d["chu"])
        if not thay["ten"] and (nhac := tim_nguoi(gk["ten"], d["chu"])):
            if nhac[0] == 2:
                thay["ten"] = True
                them("Hồ sơ có nhắc tên giám khảo này", noi(d), d["chu"])
            gan = gan or (f"Hồ sơ có nhắc “{nhac[1]}”, gần giống tên giám khảo này", noi(d), d["chu"])
        if not thay["dv"] and any(co(x, chu) for x in dv):
            thay["dv"] = True
            them(f"Hồ sơ có nhắc đơn vị của giám khảo, {gk['don_vi'].strip()}", noi(d), d["chu"])
    if gan and not thay["ten"]:
        them(*gan)
    if khai not in KHONG:
        ten = [x for t in hs["thanh_vien"] for x in (ten_tran(t["ten"]), *(a for a, _ in ten_han.tach(t["ten"])["ten"]))]
        doi = [x for x in (hs["ma"], hs["ten"], *ten, *(e["email"] for e in hs["email"])) if _du_rieng(gon(x)) and co(gon(x), khai)]
        if doi:
            them(f"Giám khảo tự khai có quan hệ, nhắc tới {doi[0]}", "bản khai của giám khảo", gk["khai_bao"].strip(), **({} if khai_khong(gk["khai_bao"]) else {"khai": True}))
        elif not khai_khong(gk["khai_bao"]) and not any(_du_rieng(gon(x)) and co(gon(x), khai) for x in hs.get("doi_khac", ())):
            # Không biết là đội nào thì có thể chính là đội này. Hỏi lại giám khảo, hoặc ghi lý do vẫn giao.
            them("Giám khảo khai có quan hệ nhưng máy không rõ với đội nào", "bản khai của giám khảo", gk["khai_bao"].strip())
    return ra


def khai_khac(gk):
    """Bản khai có nội dung thì luôn đưa ra cho người đọc, kể cả khi máy không thấy liên quan tới đội nào."""
    return gk["khai_bao"].strip() if gon(gk["khai_bao"]) not in KHONG else ""


def hop(gk, dong):
    """Các cụm chuyên môn của giám khảo có xuất hiện trong hồ sơ."""
    chu = gon(" \n ".join(d["chu"] for d in dong if d["co"] is None))
    return [x.strip() for x in re.split(r"[,;\n、，；]", gk["chuyen_mon"]) if x.strip() and co(gon(x), chu)]
