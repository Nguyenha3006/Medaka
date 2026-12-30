"""Đọc bảng tiền trong tệp Excel và chỉ ra dòng tổng cộng những hàng nào. Không AI.

Phần lõi trong loi/ đã khóa và chỉ cộng trang tên "Budget" có dòng "Total". Ở đây nhận mọi tên trang, tên dòng tổng tiếng Việt, tiếng Anh, tiếng Trung,
bảng nhiều cột (số lượng, đơn giá, thành tiền, ghi chú) và bảng chia mục có dòng cộng riêng.

Nhánh 1 (doc_bang) ghi vào sổ từng ô tiền, dòng tổng thì ghi kèm "cộng các hàng 3-5, 8". Nhánh 3 (ngan_sach) cộng đúng những hàng đó rồi so.
Có nhiều cách hiểu mà một cách khớp thì coi là đúng. Có ô tiền máy không đọc được, hoặc trang nói về doanh thu, thì không cộng kiểm. Bảng đúng dạng cũ thì để nguyên cho lõi.
"""
import io
import re
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402, F401
import chinese_text as tieng_trung  # noqa: E402
import kiem  # noqa: E402
import so  # noqa: E402
from total_rows import _GHI_THEM, _GIONG, _chuan, bo_dau, la_tong  # noqa: E402

DAU = "ô bảng tính"
TOI_DA = 1000   # trang dài hơn thì là bảng dữ liệu, không phải bảng kinh phí
_han = lambda *tu: tieng_trung._mau(tu)  # noqa: E731
NGAN = re.compile(r"ngân sách|kinh phí|dự toán|chi phí|dự trù|khoản chi|\b(?:budget|costs?|expenses?|expenditures?|spending)\b|" + _han("預算", "經費", "費用", "開支", "成本", "支出", "撥款"), re.I)
NGAN_TEP = re.compile(r"ngan ?sach|kinh ?phi|du ?toan|chi ?phi|du ?tru|budget|costs?\b|expens|" + _han("預算", "經費", "費用", "開支", "撥款"), re.I)   # tên tệp hay viết không dấu
TIEN = re.compile(rf"{NGAN.pattern}|số tiền|thành tiền|đơn giá|^tiền$|\b(?:amount|price)\b|HK\$|US\$|\b(?:HKD|USD|VN[DĐ])\b|₫|" + _han("金額", "單價", "港元", "港幣", "美元"), re.I)
THU = re.compile(r"doanh thu|doanh số|lợi nhuận|dòng tiền|khảo sát|\b(?:revenue|sales|income|profit|cash ?flow|survey)\b|" + _han("收入", "營業額", "銷售", "利潤", "盈利", "現金流", "問卷"), re.I)
DAU_COT = re.compile(r"hạng mục|khoản mục|nội dung|diễn giải|mô tả|tên khoản|thành tiền|số tiền|đơn giá|số lượng|kinh phí|chi phí|ghi chú|đơn vị"
                     r"|\b(?:items?|description|category|details?|amount|qty|quantity|units?|costs?|budget|total|price|notes?|remarks?)\b|" + _han("項目", "內容", "說明", "金額", "數量", "單價", "費用", "預算", "小計", "備註", "類別", "用途"), re.I)
COT_CHINH = re.compile(r"thành tiền|tổng|\b(?:total|amount)\b|" + _han("金額", "總價", "總計", "合計", "小計", "總額"), re.I)
COT_KHAC = re.compile(r"^\s*(?:stt|tt|no\b|#|id\b|mã|số lượng|sl\b|số tháng|số ngày|số người|đơn giá|giá\b|qty|quantity|units?\b|price|rate|tỷ lệ|tỉ lệ|%|percent|months?\b|days?\b|năm\b|years?\b|" + _han("數量", "單價", "序號", "編號", "項次", "比例", "百分比", "月數") + ")", re.I)
TONG_DAU = re.compile(r"(?:tổng|cộng|(?:grand )?total)\s+(?:cộng\s+)?(?:các\s+|số\s+|the\s+|project\s+)?(?:kinh phí|chi phí|chi\b|ngân sách|tiền|giá trị|dự toán|nhu cầu|vốn|costs?\b|budget|amount|expen|funding|grant|request)", re.I)
TONG_HAN = re.compile(rf"\W*(?:{tieng_trung._mau(tieng_trung.TU['dong_tong'])})(?![據据])")
LA_KHOAN = re.compile(r"(?:tổng (?:đài|kết|duyệt|hợp|quan|vệ sinh|đạo diễn|biên tập|phụ trách|điều phối|thầu|quản lý)|cộng (?:tác|đồng|sự))\b")
KHONG_TON = {"miễn phí", "không tính phí", "free", "n/a", "na", "nil", "none", "không", "0đ", "免費", "免费", "無", "无"}
_SO_TT = r"[IVX]{1,5}|[A-Z]|\d{1,3}(?:\.\d{1,3}){0,3}|[a-z]|[一二三四五六七八九十]{1,3}|[（(][一二三四五六七八九十\da-z]{1,3}[）)]"
SO_TT = re.compile(rf"(?:{_SO_TT})[.)、:：]?|[-–+•*]")
SO_TT_TEN = re.compile(rf"({_SO_TT})(?:[.)、:：]\s*|(?<=[.\d]\d)\s+)(?=\D)|([-–+•*])\s*(?=[^\W\d])")
HE = {"nghìn": 1e3, "ngàn": 1e3, "thousand": 1e3, "k": 1e3, "'000": 1e3, "1.000": 1e3, "1,000": 1e3, "千": 1e3, "triệu": 1e6, "million": 1e6, "1.000.000": 1e6, "1,000,000": 1e6, "百萬": 1e6, "百万": 1e6, "萬": 1e4, "万": 1e4, "tỷ": 1e9, "tỉ": 1e9}
_HE = "|".join(re.escape(x) for x in sorted(HE, key=len, reverse=True))
DON_VI = re.compile(rf"(?:(?<!\w)(?P<he>{_HE})\s*)?(?:(?P<HKD>HK\$|HKD|港元|港幣|港币)|(?P<USD>US\$|USD|美元|美金)|(?P<VND>VN[DĐ]|₫|(?<!\w)đồng(?!\w)|(?<=\d)đ(?!\w)|越南盾))(?:\s*(?P<he2>{_HE})(?!\w))?", re.I)
KHONG_PHAI_TIEN = re.compile(r"(?:hợp|hội|cộng|bất|trống) đồng|đồng (?:phục|hành|bộ|hồ|đội|nghiệp|thời|ý)", re.I)


# --- Lúc nộp: ghi lại ô nào ở cột nào, vì các dòng chữ của lõi bỏ ô trống nên không còn biết cột

def gan(ten, noi_dung, dong):
    """Thêm vào mỗi dòng của tệp Excel khóa "o": [[cột, số hoặc None]] theo đúng thứ tự các ô trong dòng chữ. Không chép lại chữ. Trang bị ẩn thì có thêm "an"."""
    if Path(ten).suffix.lower() != ".xlsx":
        return dong
    try:
        wb, o = load_workbook(io.BytesIO(noi_dung), data_only=True, read_only=True), {}
        for ws in wb:
            for i, hang in tieng_trung.hang_that(ws):
                if i > TOI_DA:
                    break
                if co := [x for x in hang if x.value is not None]:
                    te = {t for x in co if _la_so(x.value) for t in _loai_tien_o(x.number_format)}
                    o[f"{ws.title}, hàng {i}"] = {"o": [[x.column, x.value if _la_so(x.value) else None] for x in co], **({"te": te.pop()} if len(te) == 1 else {}), **({"an": True} if ws.sheet_state != "visible" else {})}
        wb.close()
    except Exception:   # lõi đã mở được tệp này; ở đây không mở được thì để như cũ
        o = {}
    ra = []
    for d in dong:
        an = set(d.get("cot_an", ()))
        d = {k: v for k, v in d.items() if k != "cot_an"}
        if d["co"] is None and (x := o.get(d["vi_tri"])):   # dòng chữ ẩn không có số để cộng; ô ẩn thì bỏ khỏi hàng cho khớp với chữ còn lại
            d = {**d, **x, "o": [c for c in x["o"] if c[0] not in an]}
        ra.append(d)
    return ra


def _la_so(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _loai_tien_o(dinh_dang):
    return {t for t, m in (("HKD", r"HK\$|HKD"), ("USD", r"US\$|USD"), ("VND", r"₫|VN[DĐ]|\"\s?đ")) if re.search(m, str(dinh_dang or ""), re.I)}


# --- Nhánh 1: tìm bảng, cột tiền, dòng tổng

def _gia_tri(chu, n):
    """Số trong ô. None: ô trống hoặc là chữ thường. '?' do nơi gọi quyết, vì chỉ ở cột tiền thì chữ lạ mới đáng ngờ."""
    if n is not None:
        return n
    s = chu.strip()
    if s.casefold() in KHONG_TON or re.fullmatch(r"[-–—]+", s):
        return 0
    am = re.fullmatch(r"\((.+)\)|[-−–]\s*(\S.*)", s)
    v = kiem._so_tien_o((am[1] or am[2]) if am else s) if re.search(r"\d", s) else None
    return -v if am and v is not None else v


def _tong(chu):
    """Cả ô là tên của dòng tổng: 'Tổng cộng', 'TOTAL (HKD)', '總計 Total', 'Tổng số tiền đề nghị hỗ trợ'."""
    s = _chuan(chu)
    return len(chu) <= 80 and (any(la_tong(x) for x in [chu, *re.split(r"\s*[/\n]\s*", chu)] if x.strip()) or bool(TONG_DAU.match(s) or TONG_HAN.match(s)))


def _hang(d):
    """Một hàng: {d, so (số hàng), o: {cột: (chữ, số)}, stt, ten}."""
    manh = d["chu"].split(" | ")
    if len(manh) != len(d["o"]):
        return None
    o = {c: (t.strip(), n) for (c, n), t in zip(d["o"], manh)}
    cot, stt = sorted(o), None
    if len(cot) > 1 and SO_TT.fullmatch(o[cot[0]][0]) and any(o[c][1] is None for c in cot[1:]):
        stt = o[cot[0]][0]
        cot = cot[1:]
    ten = next((o[c][0] for c in cot if _gia_tri(*o[c]) is None), "")
    if not stt and (m := SO_TT_TEN.match(ten)):
        stt, ten = m[1] or m[2], ten[m.end():]
    return {"d": d, "so": int(re.search(r"\d+$", d["vi_tri"])[0]), "o": o, "stt": stt, "ten": ten.strip(), "cot_stt": min(o) if stt and len(cot) < len(o) else None}


def _la_dau(h, can):
    """Hàng tên cột: toàn chữ (năm thì được), có ít nhất `can` ô là tên cột quen thuộc."""
    chu = [t for t, n in h["o"].values() if n is None]
    return (not h["stt"] and len(chu) > 1 and all(2000 <= n <= 2100 for _, n in h["o"].values() if n is not None) and all(_gia_tri(t, None) is None for t in chu)
            and sum(len(t) <= 40 and bool(DAU_COT.search(t)) for t in chu) >= can)


def _chia_bang(hang):
    """Một trang có thể có nhiều bảng: mỗi hàng tên cột mở một bảng mới. Trả [{tua: các câu phía trên, dau: hàng tên cột hoặc None, hang}]."""
    ra, nay, co_so = [], {"tua": [], "dau": None, "hang": []}, lambda h: any(_gia_tri(*x) is not None for x in h["o"].values())
    for h in hang:
        da_co = any(map(co_so, nay["hang"]))
        if _la_dau(h, 2 if da_co or nay["dau"] else 1):
            cuoi = max((i for i, x in enumerate(nay["hang"]) if co_so(x)), default=-1)
            tua = [t for x in nay["hang"][cuoi + 1:] for t, _ in x["o"].values()]
            if da_co:
                ra.append({**nay, "hang": nay["hang"][:cuoi + 1]})
            nay = {"tua": tua if da_co else nay["tua"] + tua, "dau": h, "hang": []}
        else:
            nay["hang"].append(h)
    if not nay["dau"]:   # tên cột lạ: hàng chữ nằm ngay trên hàng số đầu tiên
        i = next((i for i, h in enumerate(nay["hang"]) if co_so(h)), 0)
        if i and _la_dau(nay["hang"][i - 1], 0):
            nay = {"tua": [t for h in nay["hang"][:i - 1] for t, _ in h["o"].values()], "dau": nay["hang"][i - 1], "hang": nay["hang"][i:]}
    return [b for b in [*ra, nay] if any(map(co_so, b["hang"]))]


def _la_tong(h):
    return any(_tong(t) for t, n in h["o"].values() if n is None and t)


def _cot_tien(b):
    """Cột đem cộng. Ưu tiên cột 'Thành tiền', rồi cột có chữ về tiền, rồi cột ngoài cùng bên phải."""
    ten = {c: t for c, (t, _) in b["dau"]["o"].items()} if b["dau"] else {}
    tong, khoan = [h for h in b["hang"] if _la_tong(h)], [h for h in b["hang"] if not _la_tong(h)]
    co = lambda ds: {c for h in ds for c, x in h["o"].items() if _gia_tri(*x) is not None and c != h["cot_stt"]}  # noqa: E731
    duoc = {c for c in (co(tong) & co(khoan) if tong else co(khoan)) if not COT_KHAC.match(ten.get(c, ""))}
    if not tong:
        duoc = {c for c in duoc if TIEN.search(ten.get(c, "")) or COT_CHINH.search(ten.get(c, ""))} or (duoc if len(duoc) == 1 and not ten else set())
    return max(duoc, key=lambda c: (2 if COT_CHINH.search(ten.get(c, "")) else 1 if TIEN.search(ten.get(c, "")) else 0, c), default=None)


# --- Dòng nào cộng những hàng nào

def bang_nhau(ghi, cong):
    """Dòng tổng làm tròn thì vẫn là đúng: 88,6 ghi 89 hoặc 88,60."""
    if abs(ghi - cong) <= max(1e-6, 1e-12 * abs(ghi)):
        return True
    return abs(round(cong, len(f"{abs(ghi):.6f}".rstrip("0").split(".")[1])) - ghi) < 1e-9


def _lop(stt):
    if not stt:
        return None
    s = stt.strip(".)、:： ")
    return ("gach" if re.fullmatch(r"[-–+•*]", s) else "la_ma" if re.fullmatch(r"[IVX]+", s) else "hoa" if re.fullmatch(r"[A-Z]", s) else "thuong" if re.fullmatch(r"[(（]?[a-z]", s)
            else f"so{s.count('.') + 1}" if re.fullmatch(r"[\d.]+", s) else "ngoac" if s[0] in "(（" else "han")


def _cap(ds, theo_so, mot_con=False):
    """Hàng nào nằm dưới hàng nào, theo kiểu đánh số: I > 1 > 1.1 > gạch đầu dòng. Hàng không đánh số chỉ là con khi cộng lại đúng bằng hàng phía trên; mot_con: chỉ một hàng bằng đúng hàng phía trên cũng tính."""
    thu_tu = []
    for x in ds:
        if (k := _lop(x["stt"])) and k not in thu_tu:
            thu_tu.append(k)
    so_dau = min((i for i, k in enumerate(thu_tu) if k[:2] == "so"), default=0)
    hang = {k: (k == "gach", so_dau + int(k[2:]) / 10 if k[:2] == "so" else i) for i, k in enumerate(thu_tu)}
    thu_tu = sorted(thu_tu, key=hang.get)
    cap, nay = [], 0
    for x in ds:
        k = _lop(x["stt"])
        nay = 2 * thu_tu.index(k) if k and theo_so else nay if theo_so else 0
        cap.append(nay)
    i = 0
    while i < len(ds):
        if ds[i]["kieu"] == "khoan" and ds[i]["v"]:
            tong, j = 0, i + 1
            while j < len(ds) and ds[j]["kieu"] == "khoan" and (not ds[j]["stt"] or not theo_so) and cap[j] == cap[i]:
                tong, j = tong + ds[j]["v"], j + 1
                if j - i > (1 if mot_con and ds[i]["stt"] else 2) and bang_nhau(ds[i]["v"], tong):
                    cap[i + 1:j] = [cap[i] + 1] * (j - i - 1)
                    i = j - 1
                    break
        i += 1
    return cap


def _xep(ds, cap):
    """Trả ({vị trí: (các vị trí được cộng, tổng cộng được)}, số chỗ không khớp ở hàng mục, số chỗ không khớp ở dòng tổng, các nút còn lại sau cùng)."""
    cay, chong = [], []   # nút: {i, v, la: tổng các khoản nhỏ nhất, con, hang: các hàng đại diện, hang_la}
    for i, x in enumerate(ds):
        n = {"i": i, "v": x["v"], "con": [], "kieu": x["kieu"], "ten": x["ten"]}
        if x["kieu"] in ("khoan", "phan"):
            while chong and cap[chong[-1]["i"]] >= cap[i]:
                chong.pop()
            (chong[-1]["con"] if chong else cay).append(n)
            chong.append(n)
        else:
            chong = []
            cay.append(n)
    gop, sai_muc, sai_tong = {}, 0, 0

    def tinh(n):
        nonlocal sai_muc
        for c in n["con"]:
            tinh(c)
        con = [c for c in n["con"] if c["hang"]]
        if not con:
            n["hang"] = n["hang_la"] = [n["i"]] if n["v"] is not None else []
            n["la"] = n["v"] or 0
        else:
            hang, cong = [h for c in con for h in c["hang"]], sum(c["v"] or 0 for c in con)
            n["hang_la"], n["la"] = [h for c in con for h in c["hang_la"]], sum(c["la"] for c in con)
            if n["v"] is None:
                n["hang"], n["v"] = hang, cong
            else:
                if not bang_nhau(n["v"], cong) and bang_nhau(n["v"], n["la"]):
                    hang, cong = n["hang_la"], n["la"]
                sai_muc += not bang_nhau(n["v"], cong)
                gop[n["i"]], n["hang"] = (hang, cong), [n["i"]]
    for n in cay:
        tinh(n)

    nut, moc, bo_den, cho = [], [0], -1, None   # moc: chỗ một dòng tổng có thể bắt đầu cộng; cho: dòng tổng ghi ở đầu bảng
    for k, n in enumerate(cay):
        if n["i"] <= bo_den:
            continue
        if n["kieu"] == "phan":
            moc.append(len(nut))
        if n["kieu"] in ("khoan", "phan"):
            nut += [n] if n["hang"] else []
            continue
        cach = []
        for m in sorted(set(moc), reverse=True):
            if nut[m:]:
                cach.append((m, [h for x in nut[m:] for h in x["hang"]], sum(x["v"] for x in nut[m:])))
                cach.append((m, [h for x in nut[m:] for h in x["hang_la"]], sum(x["la"] for x in nut[m:])))
        dung = next((c for c in cach if bang_nhau(n["v"], c[2])), None)
        if n["kieu"] == "giong" and not dung:
            nut.append(n)
            continue
        if not dung:   # "Tổng chi nhân sự" ghi trước, các khoản của nó ở ngay dưới
            duoi = []
            for x in cay[k + 1:]:
                if x["kieu"] not in ("khoan", "phan"):
                    break
                duoi.append(x)
                if len([y for y in duoi if y["hang"]]) > 1 and bang_nhau(n["v"], sum(y["v"] or 0 for y in duoi)):
                    gop[n["i"]] = ([h for y in duoi for h in y["hang"]], sum(y["v"] or 0 for y in duoi))
                    n.update(hang=[n["i"]], hang_la=[h for y in duoi for h in y["hang_la"]], la=sum(y["la"] for y in duoi))
                    bo_den = max(duoi[-1]["i"], *(h for y in duoi for h in y["hang_la"]))
                    break
            if n["i"] in gop:
                nut.append(n)
                moc.append(len(nut))
                continue
        if not cach:
            cho = cho or n
            continue
        m, hang, cong = dung or min(cach, key=lambda c: abs(c[2] - n["v"]))
        sai_tong += not dung
        gop[n["i"]] = (hang, cong)
        n.update(hang=[n["i"]], hang_la=[h for x in nut[m:] for h in x["hang_la"]], la=sum(x["la"] for x in nut[m:]), tong=True)
        nut[m:] = [n]
        moc = [x for x in moc if x < m] + [m, m + 1]
    if cho and nut:
        cong = sum(x["v"] for x in nut)
        gop[cho["i"]] = ([h for x in nut for h in x["hang"]], cong)
        sai_tong += not bang_nhau(cho["v"], cong)
        nut = [{**cho, "tong": True}]
    return gop, sai_muc, sai_tong, nut


def _hieu(ds):
    """Chọn cách hiểu bảng: theo số thứ tự; nếu hàng mục không khớp các khoản dưới nó thì thử coi mọi hàng là khoản riêng."""
    cach = [_xep(ds, _cap(ds, True))]
    if cach[0][1] or cach[0][2]:
        thu = _xep(ds, _cap(ds, True, True))
        if not thu[1] and not thu[2]:
            return thu
        cach.append(_xep(ds, _cap(ds, False)))
        cach.append(_xep(ds, [0] * len(ds)))
        # Các mục đã khớp mà dòng tổng lệch thì đúng là lệch, dù cộng gộp cả mục lẫn khoản con lại ra khớp: đó là cộng hai lần.
        khop = [c for c in cach[1:] if not c[1] and not c[2]]
        if khop and (cach[0][1] or not any(ds[i]["kieu"] == "khoan" for i in cach[0][0])):
            return khop[0]
    return cach[0]


def _tep_ngan(ten):
    return bool(NGAN_TEP.search(bo_dau(re.sub(r"[_.-]", " ", ten).casefold())))


def _doc_bang(b, ten_trang, mot_trang, ten_tep):
    """Một bảng thành {hang: [(hàng, số, các hàng được cộng hoặc None, phần)], cot, tong: hàng tổng cuối, du: đã đọc hết ô tiền, don_vi, ngan}, hoặc None nếu không phải bảng kinh phí."""
    dau = [t for t, _ in b["dau"]["o"].values()] if b["dau"] else []
    nhan_tong = [t for h in b["hang"] if _la_tong(h) for t, n in h["o"].values() if n is None]
    quanh = " \n ".join([ten_trang, *b["tua"], *dau, *nhan_tong])
    if not NGAN.search(ten_trang) and THU.search(quanh) or any(THU.search(h["ten"]) and not NGAN.search(h["ten"]) for h in b["hang"]):
        return None
    cot = _cot_tien(b)
    if cot is None:
        return None
    if not any(TIEN.search(x) for x in (ten_trang, *b["tua"], *dau, *nhan_tong)) and not (mot_trang and _tep_ngan(ten_tep) and not (b["dau"] and cot in b["dau"]["o"])):
        return None
    ds, du = [], True
    for h in b["hang"]:
        o = h["o"].get(cot)
        v = _gia_tri(*o) if o else None
        tong = _la_tong(h)
        if o and v is None and o[0] != h["ten"] and not tong:
            du = False
        if v is None and (tong or o or not h["ten"]):
            continue
        s = _chuan(h["ten"])
        ds.append({"h": h, "v": v, "stt": h["stt"], "ten": h["ten"],
                   "kieu": "phan" if v is None else "tong" if tong else "ghi_them" if _GHI_THEM.fullmatch(s) else "giong" if not h["stt"] and (not h["ten"] or _GIONG.match(s) and not LA_KHOAN.match(s)) else "khoan"})
    ds = [x for x in ds if x["kieu"] != "ghi_them"]
    cuoi = max((i for i, x in enumerate(ds) if x["kieu"] == "tong" and any(y["v"] is not None for y in ds[:i])), default=None)
    if cuoi is not None:   # dưới dòng tổng cuối là nguồn vốn, chữ ký, ghi chú
        ds = ds[:cuoi + 1]
    if not any(x["kieu"] in ("khoan", "giong") for x in ds):
        return None
    gop, _, _, nut = _hieu(ds)
    ra, phan = [], 1
    for i, x in enumerate(ds):
        phan += x["kieu"] == "phan" or i in gop
        if x["v"] is not None:
            ra.append((x["h"], x["v"], [ds[j]["h"]["so"] for j in gop[i][0]] if i in gop else None, phan))
    tong = [n for n in nut if n.get("tong")]
    chung = next((ds[n["i"]] for n in tong[:1] if len({x["v"] for x in tong}) == 1 and len(tong) == len(nut)), None)
    return {"hang": ra, "cot": cot, "tong": chung and (chung["h"], chung["v"]), "du": du, "don_vi": _don_vi(b, cot, ten_trang), "ngan": bool(NGAN.search(quanh)) or _tep_ngan(ten_tep)}


def _don_vi(b, cot, ten_trang):
    """('VND', 1000000) khi bảng ghi rõ, None khi không ghi hoặc ghi hai loại tiền."""
    tim = lambda ds: {(next(t for t in ("HKD", "USD", "VND") if m[t]), int(HE.get((m["he"] or m["he2"] or "").lower(), 1))) for s in ds for m in DON_VI.finditer(KHONG_PHAI_TIEN.sub(" ", s))}  # noqa: E731
    dau = b["dau"]["o"] if b["dau"] else {}
    for nguon in ([dau[cot][0]] if cot in dau else [], [ten_trang, *b["tua"], *(t for t, _ in dau.values())]):
        if thay := tim(nguon):
            return thay.pop() if len(thay) == 1 else None
    o = {t for h in b["hang"] if cot in h["o"] and h["o"][cot][1] is None for t, _ in tim([h["o"][cot][0]])}   # ô ghi "HK$12,000": số đã đủ
    o = o or {h["d"]["te"] for h in b["hang"] if h["d"].get("te") and cot in h["o"]}
    return (o.pop(), 1) if len(o) == 1 else None


def _gon_so(ds):
    """[3, 4, 5, 8] -> '3-5, 8'"""
    ra = []
    for n in sorted(ds):
        if ra and n == ra[-1][1] + 1:
            ra[-1][1] = n
        else:
            ra.append([n, n])
    return ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in ra)


def _cot_chu(c):
    s = ""
    while c:
        c, d = divmod(c - 1, 26)
        s = chr(65 + d) + s
    return s


def _tron(v):
    return int(v) if v == int(v) else round(v, 6)


def doc_bang(dong):
    """[(tệp, các bằng chứng budget_row, bằng chứng total_budget hoặc None, bảng có đúng dạng cũ không)] cho từng tệp Excel."""
    theo_tep = {}
    for d in dong:
        if d["tep"].lower().endswith(".xlsx") and d["co"] is None and " hàng " in d["vi_tri"]:
            theo_tep.setdefault(d["tep"], {}).setdefault(d["vi_tri"].rsplit(", hàng ", 1)[0], []).append(d)
    for tep, trang in theo_tep.items():
        hien = {t: ds for t, ds in trang.items() if not any(d.get("an") for d in ds)}
        bang = []
        for ten, ds in hien.items():
            if all("o" in d for d in ds) and all(hang := [_hang(d) for d in ds]):
                bang += [(ten, x) for b in _chia_bang(hang) if (x := _doc_bang(b, ten, len(hien) == 1, Path(tep).stem))]
        if not bang:
            continue
        bc = []
        for i, (_, x) in enumerate(bang, 1):
            for h, v, cong, phan in x["hang"]:
                cach = f"{DAU}, bảng {i}, cột {_cot_chu(x['cot'])}, " + (f"cộng các hàng {_gon_so(cong)}" + ("" if x["du"] else ", có ô chưa đọc được") if cong else f"phần {phan}")
                bc.append(kiem._bc("budget_row", h["d"], _tron(v), cach_doc=cach))
        tong = [(x["tong"], x["don_vi"]) for _, x in bang if x["ngan"] and x["tong"]]
        chung = None
        if tong and all(dv for _, dv in tong) and len({(dv[0], _tron(v * dv[1])) for (_, v), dv in tong}) == 1:
            (h, v), (te, he) = tong[0]
            v = _tron(v * he)
            chung = kiem._bc("total_budget", h["d"], v if te == "HKD" else f"{te} {v}", loai="thực tế", cach_doc=DAU)
        cu = len(bang) == 1 and bang[0][0].startswith("Budget") and all(len(h["o"]) == 2 for h, *_ in bang[0][1]["hang"]) and sum(c is not None for _, _, c, _ in bang[0][1]["hang"]) == 1
        yield tep, bc, chung, cu


_tu_luat, _ngan_sach = kiem.tu_luat, kiem.ngan_sach


def tu_luat(dong, k):
    """Phần đọc bằng luật của lõi, thay các dòng kinh phí của tệp Excel mà lõi đọc thiếu."""
    ra = _tu_luat(dong, k)
    for tep, bc, chung, cu in doc_bang(dong):
        cua_loi = [m for m in ra if m["tep"] == tep and m["chi_tieu"] == "total_budget"]
        if cu and cua_loi and (not chung or [m["gia_tri"] for m in cua_loi] == [chung["gia_tri"]]):
            continue
        ra = [m for m in ra if m["tep"] != tep or m["chi_tieu"] not in (("budget_row", "total_budget") if chung else ("budget_row",))]
        ra += [*bc, *([chung] if chung else [])]
    return ra


# --- Nhánh 3: cộng lại

def ngan_sach(bc):
    cua_nay = [m for m in bc if m["chi_tieu"] == "budget_row" and m["cach_doc"].startswith(DAU)]
    kq, noi = _ngan_sach([m for m in bc if m not in cua_nay]), lambda m: m["vi_tri"].rsplit(", hàng ", 1)  # noqa: E731
    gia_tri, da = {(m["tep"], *noi(m)): m["gia_tri"] for m in cua_nay}, {}
    for m in cua_nay:
        trang, _ = noi(m)
        if c := re.search(r"cộng các hàng ([\d, -]*\d)", m["cach_doc"]):
            hang = [n for x in c[1].split(", ") for a, _, b in [x.partition("-")] for n in range(int(a), int(b or a) + 1)]
            cong = round(sum(gia_tri.get((m["tep"], trang, str(n)), 0) for n in hang), 6)
            if not bang_nhau(m["gia_tri"], cong) and "chưa đọc được" not in m["cach_doc"]:
                kq.append(kiem._ph("tong_sai", "budget", f"cộng các mục được {cong:.15g}, bảng ghi {m['gia_tri']:.15g}", [m]))
            continue
        o = m["trich"].split(" | ")
        o = o[1:] if len(o) > 2 and SO_TT.fullmatch(o[0].strip()) else o
        khoa = (m["tep"], trang, m["cach_doc"], *(so.gon(x).casefold() for x in o))
        if khoa in da and m["gia_tri"]:
            kq.append(kiem._ph("trung_dong", "budget", f"'{o[0]}' {m['gia_tri']:.15g} xuất hiện hai lần", (da[khoa], m)))
        da.setdefault(khoa, m)
    return kq


kiem.tu_luat, kiem.ngan_sach = tu_luat, ngan_sach
