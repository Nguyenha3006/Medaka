"""So một giám khảo với một hồ sơ để tìm chỗ có thể xung đột lợi ích. Không AI. Chỉ gợi ý kèm nguồn, người quyết.

So bỏ dấu và không phân biệt hoa thường, nên có thể báo thừa hai người trùng tên. Câu trong hồ sơ được đưa ra để người giao tự xem.
Tên và đơn vị viết bằng chữ Trung thì so ở chinese_names.py.
"""
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import chinese_names as ten_han  # noqa: E402
from chinese_names import HAN, co  # noqa: E402
sys.path.insert(0, str(Path(__file__).parents[1] / "ai"))
from name_words import TEN_ANH, TEN_ANH_HAI_NGHIA  # noqa: E402

TEN_ANH_THUONG = {x.casefold() for x in TEN_ANH | TEN_ANH_HAI_NGHIA}

CHUNG = {"gmail.com", "yahoo.com", "yahoo.com.vn", "outlook.com", "hotmail.com", "icloud.com", "proton.me", "example.com", "example.org"}
KHAI = re.compile(r"khai báo (?:quan hệ|lợi ích|xung đột)|xung đột lợi ích|quan hệ lợi ích|conflicts? of interest|declaration of interest", re.I)
KHONG = {"", "khong", "khong co", "ko", "ko co", "none", "no", "nil", "n/a"}
# Bản khai chỉ được coi là "không có quan hệ" khi đọc được trọn vẹn thành các vế phủ định. Mỗi cụm từ quen đổi thành một nhãn một chữ, rồi so cả chuỗi nhãn với khuôn câu ở dưới,
# nên thứ tự được xét: từ phủ định phải đứng trước và phủ lên đúng điều được khai. Gặp từ lạ, vế khẳng định hay phủ định hai lần thì không khớp khuôn, và người đọc lại:
# "Không có xung đột, chồng tôi là trưởng nhóm một đội", "Có hướng dẫn đội không xung đột", "I have never not worked with this team".
_CUM = {
    "k": "khong|ko|ko he|khong he|khong tung|khong bao gio|khong he tung|chua tung|chua he|chua bao gio|chua tung bao gio|chang|chang he|da khong|hoan toan khong|cung khong|deu khong|deu chua tung|cung chua tung",
    "j": "chua|cung chua|hoan toan chua", "0": "no|without|neither|not any", "t": "not|never|dont|doesnt|didnt|havent|hasnt|hadnt|isnt|arent|wasnt|werent|cannot",
    "z": "none|nil|nothing|none known|not applicable|khong ap dung|not that i know of|not that i am aware of|not that im aware of|none whatsoever|nobody|no one",
    "c": "co", "h": "have|has|had|ive|weve", "b": "am|is|are|was|were|been|im|there is|there are|theres|there was|there were", "y": "do|does|did", "6": "la", "1": "a|an", "7": "tung|da tung",
    "i": "toi|minh|em|chung toi|ban than|ban than toi|ban than minh|ca nhan toi|ca nhan minh|giam khao|ban giam khao|i|we|me|myself|us|i myself",
    "m": "xin|cam ket|cam doan|xac nhan|khang dinh|khai|khai bao|rang|hereby|declare|confirm|certify|state|affirm|that|this is to confirm|this is to certify|this is to declare",
    "g": "hien tai|hien nay|hien|bay gio|tinh den hien tai|tinh den nay|tinh den thoi diem nay|tinh den thoi diem hien tai|tinh toi hien tai|tinh toi nay|cho den nay|cho toi nay|den nay|tai thoi diem nay|tai thoi diem hien tai|"
         "den thoi diem nay|den thoi diem hien tai|trong vong nay|trong vong thi nay|trong cuoc thi nay|trong dot nay|trong chuong trinh nay|trong giai nay|hoan toan|currently|presently|now|personally|at present|at the moment|"
         "at this time|at this point|as of now|as of today|so far|to date|thus far|at all|whatsoever|in this round|in this competition|in this programme|in this program|for this round|for this competition",
    "u": "that i know of|that i am aware of|that im aware of|i know of|i am aware of|im aware of|to my knowledge|to the best of my knowledge|to the best of my knowledge and belief|as far as i know|as far as i am aware|as far as im aware|theo toi biet|ma toi biet|theo toi duoc biet",
    "x": "to declare|to disclose|to report|can khai bao|can khai|phai khai bao|phai khai|de khai bao|de khai|can phai khai bao|can phai khai|can cong bo|can ke khai|phai ke khai",
    "q": "quan he|moi quan he|cac moi quan he|quan he loi ich|quan he quyen loi|lien he|moi lien he|moi lien quan|su lien quan|moi quen biet|quan he quen biet|rang buoc",
    "Q": "relationship|relationships|relation|relations|connection|connections|tie|ties|link|links|affiliation|affiliations|association|associations|contact|contacts|involvement|dealings|work relationship|work relationships|working relationship|working relationships",
    "f": "xung dot|xung dot loi ich|xung dot ve loi ich|xung dot quyen loi|su xung dot|mau thuan|mau thuan loi ich|loi ich|loi ich lien quan|quyen loi|conflict|conflicts|conflict of interest|conflicts of interest|conflict of interests|conflicts of interests|"
         "conflicting interest|conflicting interests|competing interest|competing interests|vested interest|vested interests|interest|interests|coi",
    "a": "ca nhan|rieng tu|cong viec|tai chinh|tien bac|kinh te|kinh doanh|thuong mai|nghe nghiep|chuyen mon|hop dong|lam an|truc tiep hay gian tiep|truc tiep hoac gian tiep|truc tiep va gian tiep|truc tiep lan gian tiep|"
         "personal|professional|financial|business|commercial|economic|social|academic|known|potential|actual or potential|potential or actual|actual or perceived|real or perceived|actual potential or perceived|prior|previous|past|direct or indirect|direct and indirect|direct nor indirect",
    "r": "ho hang|huyet thong|ruot thit|ho hang ruot thit|than thich|than toc|than nhan|gia dinh|ba con|nguoi than|nguoi nha|nguoi quen|con cai|con chau|ban be|dong nghiep|thay tro|su do|hoc tro|hoc tro cu|hoc sinh cu|"
         "family|familial|kinship|blood|family member|family members|relative|relatives|friend|friends|friendship|friendships|colleague|colleagues|acquaintance|acquaintances",
    "v": "quen|quen biet|lam viec|lam viec chung|cong tac|hop tac|huong dan|giang day|day|day hoc|day kem|co van|tu van|ho tro|giup do|giup|tai tro|dinh liu|dinh dang|gap|tiep xuc|trao doi|"
         "worked|working|meet|met|teach|taught|teaching|mentor|mentored|advise|advised|coach|coached|supervise|supervised|train|trained|tutor|tutored|collaborate|collaborated|funded|sponsor|sponsored|help|helped|support|supported|guided",
    "V": "biet|know|knew|recognise|recognize", "5": "work", "4": "lien quan|lien quan den|lien quan toi|dinh dang den|dinh liu den|dinh dang toi|dinh liu toi",
    "s": "related|connected|affiliated|associated|linked|involved|acquainted|familiar|in contact", "2": "phat hien|nhan thay|thay|ghi nhan|aware of", "R": "doc lap|independent",
    "w": "voi|doi voi|cung voi|giua|between", "p": "cua|trong|thuoc|with|to|in|of|from|among|amongst|for|on|within|regarding|concerning",
    "d": "cac|nhung|doi|nhom|thanh vien|hoc sinh|sinh vien|thi sinh|tac gia|nguoi|nguoi thi|ho so|du an|san pham|bai thi|bai du thi|du thi|tham gia|tham du|dang|nop|nop ho so|ung tuyen|nay|kia|doi do|nhom do|cuoc thi|vong|vong thi|chuong trinh|giai|dot|truong|"
         "duoc giao|duoc phan cong|the|these|this|those|each|either|team|teams|group|groups|applicant|applicants|application|applications|participant|participants|contestant|contestants|competitor|competitors|candidate|candidates|member|members|student|students|"
         "school|schools|project|projects|entry|entries|submission|submissions|organisation|organisations|organization|organizations|company|companies|party|parties|person|persons|people|individual|individuals|them|their|participating|competing|applying|listed|assigned|"
         "shortlisted|round|competition|contest|programme|program|fund|award",
    "L": "tat ca|tat ca cac|toan bo|moi|all|every|both", "n": "nao|nao ca|nao het|ai|ai ca|ai het|bat ky|bat ki|bat cu|any|anyone|anybody|any one", "l": "gi|gi ca|gi het|anything",
    "O": "hay|hay la", "o": "hoac|hoac la|or|nor", "E": "va|lan|cung nhu", "e": "and|as well as",
    "!": "nao do|ai do|gi do"}   # "đội nào đó" là có
_NHAN = {cum: nhan for nhan, ds in _CUM.items() for cum in ds.split("|")}
_TACH_CUM = re.compile(r"\b(?:" + "|".join(sorted(_NHAN, key=len, reverse=True)) + r")\b|\w+|\S")

# (?>…) là đã nhận một vế thì không thử lại cách đọc khác: câu dài bịa ra cũng không làm máy đứng.
_CAM = "(?=[^;:kj0tz]*[nl])"   # vế nối bằng dấu phẩy hay "và" không có từ phủ định riêng: chỉ còn nằm trong lời phủ định khi có "nào", "gì", "any"
_AI = "(?:,?[oO][dn]+)*"   # "trường hay đội nào"
_VOI = f"[wp4](?:i[eE])?[dnL]+{_AI}|[wp]i(?!i)"
_DUOI = f"(?:{_VOI}|[gux1])*"
_DTV = f"n?(?:(?:q(?:[ar]|v(?=[^d]|$)|{_CAM}v)?|fa?)[nl]?|r[nl]?6?d*)"   # danh từ quan hệ tiếng Việt, tính chất đứng sau: "quan hệ họ hàng", "người thân dự thi"
_NGV = f"{_DTV}(?>,?[oO]{_DTV}|,?[oO]a|,?ov|,?[oO]{_CAM}7?c?(?:{_DTV}|[v4])|[,E]a|Er|(?:,?E|,){_CAM}7?c?(?:{_DTV}|[v4])|,f(?=[,;:]|$))*(?:d*n[dn]*)?"
_DTA = "(?>[n1]?(?:[ar5](?:,?[oe]|,)?1?(?=[ar5Qf]))*[Qfr])"   # tiếng Anh, tính chất đứng trước: "personal or professional relationship"
_NGA = f"{_DTA}(?>,?o{_DTA}|(?:,?e|,){_CAM}{_DTA}|,(?:{_CAM}|(?=a,?o))a(?:(?:,?[oe]|,)a)*,?(?=[p;:]|$))*"
_KHONG_CO = "|".join((
    f"(?:k(?:c(?:n|l[mx]?|x)?)?|jc[nl]?x?|[z0]){_DUOI}",   # "không", "không có gì cần khai", "none"
    f"[kj]cr(?:,r)+,?[oO]r6?d*{_DUOI}",   # "không có người thân, học trò hay đồng nghiệp trong các đội": "hay" ở cuối cho biết cả dãy nằm trong lời phủ định
    f"[kj]c?{_NGV}{_DUOI}", f"[kj]2(?:c?{_NGV})?{_DUOI}",   # "chưa có quan hệ nào", "không phát hiện xung đột"
    f"[kj]c?[v4](?>,?o[v4]|(?:,?[OE]|,){_CAM}[v4])*(?:,?[oOE]{_CAM}7?c{_DTV})?(?:[wp]?[dn]+{_AI}{_DUOI}|i?[gux1]*)",   # "không quen hay làm việc với đội nào"
    f"[kj]c?[vV4](?:,?[oO]{_CAM}[vV4])*[wp]?[dn]+{_AI}{_DUOI}",   # "không biết" trống thì là không rõ
    f"kc?d*n[dn]*(?:pd+)?c?(?:{_DTV}|[v4])(?:i|{_VOI})?[gux1]*",   # "không đội nào có quan hệ với tôi"
    f"0{_NGA}{_DUOI}", f"th{_NGA}{_DUOI}", f"t2{_NGA}{_DUOI}", f"tg*b?s(?:,?os|,?e{_CAM}s)*(?:p[dn1]+{_DUOI}|[gux1]*)",
    f"tg*h?[v5V]p?(?:(?:,?o|(?:,?e|,){_CAM})[v5V]p?)*[dn1]+{_AI}{_DUOI}", f"[vV5]p?(?:zp[dn]+|0d+){_DUOI}", f"R{_DUOI}"))
_MO = "(?>(?:i[eE][dnL]+(?:p[dnL]+)*|i(?!i)|m6?|[gubhy]|w(?:i[eE])?[dnL]+(?:p[dnL]+)*)*)"   # chủ ngữ, lời cam kết, thời gian đứng trước từ phủ định; chưa nói gì là có
_NHAN_O = f"m?[arqQf](?:,?[oOeE]?[arqQf5])*[nl]?(?:{_VOI})*:(?:kc?[nl]?|jc|z|0)g*1?"   # "Xung đột lợi ích: không"
_DEM = "(?:i?[gu]*(?:m6?)+[gu]*|[gu]+|w(?:i[eE])?[dnL]+(?:p[dnL]+)*[gu]*|p(?=[^,;:]*[nL])[dnL]+(?:p[dnL]+)*[gu]*)"
_NOI = "[eEoO](?=[imgubhywdnLpeE6]*[kj0t])(?![kj0tz]c?(?:[,;:]|$))"   # "và không có xung đột"; còn "hay không" thì không phải
_VE = f"(?>(?:{_NHAN_O}|{_MO}(?:{_KHONG_CO}))(?=[,;:]|$|{_NOI}))"
_CAU_KHONG = re.compile(ten_han.nguyen_khoi(f"(?:{_DEM}[,;:])*{_VE}(?:(?:[,;:]|,?{_NOI})(?:{_VE}|{_DEM}(?=[,;:]|$)))*"))

def gon(s):
    """'Trần  Thị Đào' -> 'tran thi dao'. Chữ Trung phồn thể về giản thể."""
    s = ten_han.gian(unicodedata.normalize("NFD", str(s or "").replace("đ", "d").replace("Đ", "D").replace("Ð", "D").replace("ð", "d")))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip().casefold()


HOC_HAM = {"gs", "pgs", "ts", "tskh", "ths", "th.s", "cn", "ks", "bs", "ck1", "ck2", "cki", "ckii", "ncs", "nsnd", "nsut", "ngnd", "ngut", "dr", "prof", "professor", "phd", "ph.d", "msc", "mr", "mrs", "ms", "miss", "mdm", "madam", "ir", "mba",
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
    return sorted(c for c in unicodedata.normalize("NFD", tu.replace("đ", "d\u0335").replace("Đ", "D\u0335").replace("Ð", "D\u0335").replace("ð", "d\u0335")) if unicodedata.combining(c))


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


def _viet_lien(tu):
    """"Lee Ka Yan", "Lee Kayan" và "Ka-yan Lee" ra cùng một chuỗi. Chỉ dùng cho tên không dấu."""
    if len(tu) < 2 or any(t[1] for t in tu):
        return set()
    c = [t[0] for t in tu]
    return {"".join(x) for x in (c, c[1:] + c[:1], c[-1:] + c[:-1])} if len("".join(c)) > 5 else set()


def _ten_anh(o_ten, ten):
    """"Peter Chan" với "Chan Tai Man, Peter": mọi chữ của tên ngắn đều có trong tên dài, và có một tên gọi tiếng Anh."""
    a, b = ({t[0] for cum in _ten_latinh(x)[0] for t in cum} | {gon(x) for x in re.findall(r"[A-Za-z]+", str(x))} - {c for d in DANH for c in d} for x in (o_ten, ten))
    ngan, dai = sorted((a, b), key=len)
    return 2 <= len(ngan) < len(dai) <= 6 and ngan <= dai and bool(ngan & TEN_ANH_THUONG)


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
        if _viet_lien(tu) & _viet_lien(nguoi):
            kq = 2
        if kq < 2 and any(_gan(x, nguoi) for x in (_cua_so(tu) or [tu] * (len(tu) == 1))):
            kq = max(kq, 1)
    return kq or int(_ten_anh(o_ten, ten))


def _tran(ten):
    """Tên đã bỏ chức danh, hoa thường, dấu câu và ký tự ẩn, còn giữ dấu và số: "TS.  Giám khảo Thử 1" -> "thử 1"."""
    s = "".join(c for c in unicodedata.normalize("NFKC", str(ten or "")).casefold() if unicodedata.category(c) != "Cf")
    tu = re.findall(r"\w+", unicodedata.normalize("NFC", s))
    while n := next((n for n in (3, 2, 1) if len(tu) > n and tuple(map(gon, tu[:n])) in DANH), 0):
        tu = tu[n:]
    while len(tu) > 2 and (gon(tu[-1]),) in DANH and gon(tu[-1]) not in XUNG_HO:
        tu = tu[:-1]
    return " ".join(tu)


def cung_ten(a, b):
    """Hai ô tên trong danh sách giám khảo, phiếu hay bảng điểm có thể là một người không: 2 là trùng sau khi bỏ chức danh, 1 là gần giống (kể cả gõ sai một chữ cái), 0 là khác."""
    x, y = _tran(a), _tran(b)
    if x == y or gon(x) == gon(y) and any(not any(map(_dau, t.split())) for t in (x, y)):
        return 2
    if re.search(r"\d", x) and re.search(r"\d", y) and re.findall(r"\d+", x) != re.findall(r"\d+", y):
        return 0   # "Giám khảo thử 1" và "Giám khảo thử 2"
    kq = max(so_nguoi(a, b), so_nguoi(b, a))
    if kq == 2 and ten_han.so(a, b) < 2:   # một bên thừa chữ thì có thể là hai người: "Lê Thị Hồng" và "Lê Thị Hồng Hạnh"
        cai = [sorted(re.findall("[a-z]", gon(t))) for t in (x, y)]
        kq = 2 if not all(cai) or cai[0] == cai[1] else 1
    return kq or int(min(len(x), len(y)) > 7 and SequenceMatcher(None, gon(x), gon(y), False).ratio() >= 0.9)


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


@lru_cache(4096)   # mỗi lần mở trang phân công đọc lại bản khai của mọi giám khảo
def khai_khong(khai, ten=()):
    """Bản khai nói là không có quan hệ. Chỉ một vế không chắc cũng tính là có khai, để người đọc lại. ten: tên các đội, để "không có quan hệ với đội Vườn Chữ" vẫn là nói không."""
    khai = gon(khai)
    for t in sorted({gon(t) for t in ten if _du_rieng(gon(t))}, key=len, reverse=True):
        khai = re.sub((r"(?<!\w)" if t[0].isalnum() else "") + re.escape(t) + r"(?!\w)", " doi ", khai) if not HAN.search(t) else khai.replace(t, " doi ")
    if khai.strip(" .-–—") in KHONG:
        return True
    ve = [x for x in re.split(r"[.;!?\n()（）。；！？/…]", re.sub(r"\bn/a\b", "none", khai)) if x.strip()]
    han = ",".join(x for x in ve if HAN.search(x))
    la = khai if not han else ";".join(x for x in ve if not HAN.search(x))
    return bool(han or la) and (not han or ten_han.khong_quan_he(han)) and (not la or _noi_khong(la))


def _noi_khong(khai):
    """khai đã qua gon(). Dấu câu cũng là nhãn: "," và "/" có thể chỉ là liệt kê, ":" có thể là tên mục, còn lại là hết câu."""
    khai = re.sub(r"\bn/a\b", "none", re.sub("[\"'’‘“”]", "", khai))
    khai = re.sub(r"[.;!\n()（）\[\]…]|\b(?:but|though|although|while|whereas|however|nhung|tuy nhien)\b", ";", re.sub(r"\s[-–—]+\s|\?", ":", khai))
    nhan = "".join(_NHAN.get(x, x if x in ",;:" else "?") for x in _TACH_CUM.findall(re.sub(r"[/，、]", ",", khai).replace("&", " and ").replace("-", " ")))
    nhan = re.sub("[,;:]{2,}", lambda m: ":" if ":" in m[0] else ";", nhan).strip(",;:")
    return len(nhan) <= 150 and "?" not in nhan and _CAU_KHONG.fullmatch(nhan) is not None


def _mien(thu):
    """Tên miền của cơ quan: gk@cs.hku.hk và doi@hku.hk cùng là hku.hk, a@stu.vnu.edu.vn là vnu.edu.vn."""
    m = thu.strip().split("@")[-1].split(".")
    return ".".join(m[-3 if len(m) > 2 and m[-2] in ("com", "edu", "org", "gov", "net", "ac", "co", "idv", "sch") else -2:])


def _du_chu(s):
    """"ĐH Bách Khoa", "Trường Đại học Bách khoa" về cùng một cách viết. s đã qua gon()."""
    s = re.sub(r"\bdh(?= )", "dai hoc", re.sub(r"\bcty\b", "cong ty", s))
    return re.sub(r"\b(cong ty)(?: tnhh| co phan| cp| trach nhiem huu han)+\b", r"\1", re.sub(r"\btruong (?=dai hoc)", "", s))


def _goi_tat(dv):
    """Các cách viết khác của tên cơ quan: đủ chữ, và viết tắt kiểu "ĐHBK Hà Nội"."""
    x = _du_chu(dv)
    ra, tu = [x] if x != dv and len(x) > 9 else [], x.split()
    if tu[:2] == ["dai", "hoc"] and len(tu) > 4:
        ra += ["dh" + "".join(t[0] for t in tu[2:n]) + " " + " ".join(tu[n:]) for n in (4, 5) if len(tu) > n]
    return ra


def _du_rieng(x):
    """Tên đủ dài để tìm trong bản khai. Chữ Trung thì hai chữ đã là một tên."""
    return len(x) > 2 or len(x) == 2 and bool(HAN.search(x))


def soat(gk, hs):
    """gk: {ten, don_vi, email, khai_bao}. hs: {ma, ten, thanh_vien: [{ten, noi}], email: [{email, noi}], dong, doi_khac: [mã hoặc tên đội khác]}. Trả [{chu, noi, trich}].
    Có thêm khai: True nghĩa là chính giám khảo đã khai có quan hệ với đội này, không phải máy ngờ; người đó không được giao."""
    ra, dv = [], [x for x in ten_han.don_vi(gon(gk["don_vi"])) if x]
    dv = list(dict.fromkeys([*dv, *(y for x in dv for y in _goi_tat(x))]))
    them = lambda chu, noi="", trich="", **k: ra.append({"chu": chu, "noi": noi, "trich": trich, **k})  # noqa: E731
    for t in hs["thanh_vien"]:
        if muc := so_nguoi(gk["ten"], t["ten"]):
            them("Trùng tên với một thành viên của đội" if muc == 2 else "Tên gần giống một thành viên của đội", t["noi"], t["ten"])
    thu = gk["email"].strip().casefold()
    for e in hs["email"]:
        e_doi = e["email"].casefold()
        if thu and thu == e_doi:
            them("Trùng email liên hệ của đội", e["noi"], e["email"])
        elif thu and "@" in thu and (noi_thu := _mien(thu)) == _mien(e_doi) and noi_thu not in CHUNG:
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
        if not thay["dv"] and any(co(x, chu) or co(x, _du_chu(chu)) for x in dv):
            thay["dv"] = True
            them(f"Hồ sơ có nhắc đơn vị của giám khảo, {gk['don_vi'].strip()}", noi(d), d["chu"])
    if gan and not thay["ten"]:
        them(*gan)
    return ra + tu_khai(gk["khai_bao"], hs)


KHONG_RO = "Giám khảo khai có quan hệ nhưng máy không rõ với đội nào"


def tu_khai(khai_bao, hs):
    """Phần soát chỉ dựa vào bản khai trong danh sách giám khảo: [] hoặc một mục như của soat."""
    khai = gon(khai_bao)
    if khai in KHONG:
        return []
    o = {"noi": "bản khai của giám khảo", "trich": khai_bao.strip()}
    ten = [x for t in hs["thanh_vien"] for x in (ten_tran(t["ten"]), *(a for a, _ in ten_han.tach(t["ten"])["ten"]))]
    nay = (hs["ma"], hs["ten"], *ten, *(e["email"] for e in hs["email"]))
    doi = [x for x in nay if _du_rieng(gon(x)) and co(gon(x), khai)]
    khong = khai_khong(khai_bao, (*nay, *hs.get("doi_khac", ())))
    if doi:
        return [{"chu": f"Giám khảo tự khai có quan hệ, nhắc tới {doi[0]}", **o, **({} if khong else {"khai": True})}]
    # Không biết là đội nào thì có thể chính là đội này. Hỏi lại giám khảo, hoặc ghi lý do vẫn giao.
    return [] if khong or any(_du_rieng(gon(x)) and co(gon(x), khai) for x in hs.get("doi_khac", ())) else [{"chu": KHONG_RO, **o}]


def khai_khac(gk):
    """Bản khai có nội dung thì luôn đưa ra cho người đọc, kể cả khi máy không thấy liên quan tới đội nào."""
    return gk["khai_bao"].strip() if gon(gk["khai_bao"]) not in KHONG else ""


def hop(gk, dong):
    """Các cụm chuyên môn của giám khảo có xuất hiện trong hồ sơ."""
    chu = gon(" \n ".join(d["chu"] for d in dong if d["co"] is None))
    return [x.strip() for x in re.split(r"[,;\n、，；]", gk["chuyen_mon"]) if x.strip() and co(gon(x), chu)]
