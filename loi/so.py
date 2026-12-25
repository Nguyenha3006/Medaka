"""Sổ bằng chứng: mỗi mục có chỉ tiêu, giá trị, thời điểm, thực tế/kế hoạch, và nguồn.

trich() là bản đọc bằng luật. xac_minh() kiểm mọi mục, kể cả mục do AI trả về.
"""
import re
import unicodedata

SO_CHU = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
DON_VI_CHU = {**SO_CHU, **{w: i for i, w in enumerate("thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 13)},
              **{w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}}
THANG = {t: i for i, t in enumerate("january february march april may june july august september october november december".split(), 1)}
HANG = {"k": 1e3, "thousand": 1e3, "nghìn": 1e3, "ngàn": 1e3, "m": 1e6, "million": 1e6, "triệu": 1e6,
        "billion": 1e9, "tỷ": 1e9, "tỉ": 1e9}
_HANG = "|".join(sorted(HANG, key=len, reverse=True))
SO = r"(?P<so>\d+(?:[.,]\d+)*(?:\s?(?:" + _HANG + r"))?|" + "|".join(SO_CHU) + r")\b"
TIEN = r"(?:HK\$|HKD)\s?" + SO
NGAY = re.compile(r"\b(" + "|".join(THANG) + r")\s+(20\d\d)\b", re.I)
NGAY_SO = re.compile(r"(?<![\d/])(?:\d{1,2}/)?(\d{1,2})(?:/|-|\s+năm\s+)(20\d\d)\b")
KE_HOACH = re.compile(r"\b(plan|target|goal|aim|will|expect|would|dự kiến|mục tiêu|kế hoạch|sẽ)", re.I)

MAU = [(k, re.compile(m, re.I)) for k, m in [
    ("active_users", SO + r"\s+active\s+users"),
    ("registered_users", SO + r"\s+registered\s+users"),
    ("accuracy", r"(?P<so>\d+(?:\.\d+)?)%\s+accuracy|accuracy\s+(?:rose to|is|was|of|reached|:)\s*(?P<so2>\d+(?:\.\d+)?)%|(?:reached|had)\s+(?P<so3>\d+(?:\.\d+)?)%\s+accuracy"),
    ("team_size", r"team of\s+" + SO),
    ("monthly_revenue", r"monthly revenue (?:was|is|of|:)\s*" + TIEN),
    ("monthly_revenue", TIEN + r"\s+monthly revenue"),
    ("annual_revenue", r"annual revenue (?:was|is|of|would be|:)\s*" + TIEN),
    ("total_budget", r"total (?:budget|funding)(?: of|:)?\s*" + TIEN),
    ("total_budget", TIEN + r"\s+in total funding"),
    ("partner_schools", SO + r"\s+partner schools"),
    ("classrooms", SO + r"\s+classrooms"),
    ("pilot_weeks", SO + r"[- ]weeks?\b(?=.*pilot)|pilot\b.*?\b(?P<so2>\d+)\s+weeks"),
    ("price_per_month", TIEN + r"\s+per month"),
    ("price_per_month", r"price per \w+ per month \(HK\$\) \| (?P<so>\d+)"),
]]


def ra_so(s):
    """Đọc cả 1,200.5 và 1.200,5. Một dấu kèm đúng 3 chữ số (10.000; 1,200) là dấu ngăn hàng nghìn."""
    s = str(s).strip().lower()
    if s in SO_CHU:
        return SO_CHU[s]
    m = re.fullmatch(r"(\d+(?:[.,]\d+)*)\s?(" + _HANG + ")?", s)
    if not m:
        return None
    n = m[1]
    if re.fullmatch(r"[1-9]\d{0,2}(,\d{3})+(\.\d+)?", n):
        n = n.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+(,\d+)?", n):
        n = n.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d+,\d+", n):
        n = n.replace(",", ".")
    if n.count(".") > 1 or "," in n:
        return None
    x = round(float(n) * HANG.get(m[2], 1), 6)
    return int(x) if x == int(x) else x


def ngay(cau):
    return ([f"{m[2]}-{THANG[m[1].lower()]:02d}" for m in NGAY.finditer(cau)]
            + [f"{m[2]}-{int(m[1]):02d}" for m in NGAY_SO.finditer(cau) if 1 <= int(m[1]) <= 12])


def gon(s):
    """Chỉ gộp khoảng trắng và chuẩn hóa dấu, để câu xuống dòng giữa chừng vẫn so được nguyên văn."""
    return " ".join(unicodedata.normalize("NFC", str(s or "")).split())


def so_viet_chu(cau):
    """Số viết bằng chữ tiếng Anh: 'one hundred and fifty thousand' -> 150000, 'two dozen' -> 24."""
    ra, tong, phan, dang = [], 0, 0, False
    for w in [*re.findall(r"[a-z]+", cau.lower().replace("-", " ")), ""]:
        if w in DON_VI_CHU:
            phan, dang = phan + DON_VI_CHU[w], True
        elif w in ("hundred", "dozen"):
            phan, dang = max(phan, 1) * (100 if w == "hundred" else 12), True
        elif w in ("thousand", "million") and dang:
            tong, phan = tong + phan * int(HANG[w]), 0
        elif w != "and" or not dang:
            if dang:
                ra.append(tong + phan)
            tong, phan, dang = 0, 0, False
    return ra


def _muc(d, chi_tieu, gia_tri, thoi_diem=None):
    return {"chi_tieu": chi_tieu, "gia_tri": gia_tri, "thoi_diem": thoi_diem,
            "loai": "kế hoạch" if KE_HOACH.search(d["chu"]) else "thực tế",
            "tep": d["tep"], "vi_tri": d["vi_tri"], "trich": d["chu"], "cach_doc": "luật"}


def trich(dong):
    so = []
    for d in (d for d in dong if d["co"] is None):
        moc = ngay(d["chu"])
        for ten, mau in MAU:
            for m in mau.finditer(d["chu"]):
                gt = next(ra_so(v) for v in m.groupdict().values() if v)
                so.append(_muc(d, ten, gt, moc[0] if len(moc) == 1 else None))
        if moc and re.search(r"\blaunch", d["chu"], re.I):
            so.append({**_muc(d, "launch_date", moc[0]), "loai": "kế hoạch"})
    nhom = {}
    for d in dong:
        if "(Team)" in d["vi_tri"] and d["chu"] != "Team" and d["co"] is None:
            nhom.setdefault((d["tep"], d["vi_tri"]), []).append(d["chu"])
    for (tep, vt), ds in nhom.items():
        so.append({"chi_tieu": "team_size", "gia_tri": len(ds), "thoi_diem": None, "loai": "thực tế",
                   "tep": tep, "vi_tri": vt, "trich": "\n".join(ds), "cach_doc": "đếm dòng"})
    return so


def xac_minh(so, dong):
    """Bỏ mục có câu trích không nguyên văn. Giá trị không thấy trong câu thì giữ nhưng đánh dấu chưa chắc."""
    that = {}
    for d in dong:
        if d["co"] is None:
            that.setdefault((d["tep"], d["vi_tri"]), []).append(d["chu"])
    giu, bo = [], []
    for m in so:
        nguon = gon("\n".join(that.get((m.get("tep"), m.get("vi_tri")), [])))
        chu = gon(m.get("trich"))
        if not chu or chu not in nguon:
            bo.append({**m, "ly_do": "câu trích không có trong tệp"})
        elif not _co_gia_tri(m, str(m["trich"])):
            giu.append({**m, "chua_chac": True})
        else:
            giu.append(m)
    return giu, bo


def _co_gia_tri(m, chu):
    gt = m.get("gia_tri")
    if m.get("cach_doc") == "đếm dòng":
        return gt == len(chu.split("\n"))
    if isinstance(gt, str) and re.fullmatch(r"20\d\d-\d\d", gt):
        return gt in ngay(chu)
    so_co = [ra_so(x[0]) for x in re.finditer(SO, chu, re.I)] + so_viet_chu(chu)
    gt = ra_so(gt) if isinstance(gt, str) else gt
    return gt is not None and gt in so_co
