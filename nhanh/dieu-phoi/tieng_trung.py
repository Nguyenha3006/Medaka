"""Đọc hồ sơ tiếng Trung. Từ ngữ nằm ở cau-hinh/tieng-trung.json.

Phần lõi trong loi/ đã khóa và viết cho tiếng Việt, tiếng Anh: nó tìm số bằng khoảng trắng quanh số, mà chữ Trung viết liền ("共有4人").
Tệp này nối thêm vào các hàm đó lúc nạp, không sửa loi/. Câu không có chữ Trung thì đi đúng đường cũ, kết quả không đổi.
Tệp nào lấy hàm hay mẫu chữ từ loi/ về dùng thì nạp tệp này trước.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402
import ai_doc  # noqa: E402
import doc_tep  # noqa: E402
import kiem  # noqa: E402
import nhanh  # noqa: E402
import so  # noqa: E402

TU = json.loads((duong_dan.CAU_HINH / "tieng-trung.json").read_text(encoding="utf-8-sig"))
_H = "\u3005\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
HAN = re.compile(f"[{_H}]")
LIEN = re.compile(f"[{_H}\u3000-\u303f\uff00-\uffef]")   # chữ Trung và dấu câu của nó: hai chữ này đứng cạnh nhau thì không có khoảng trắng
_CHU = rf"[^\W{_H}]"   # chữ hoặc số không phải chữ Trung

# --- Chữ: tệp PDF in từ Chrome, Edge hay ghi "月" bằng mã của bộ thủ, nhìn giống hệt nhưng máy coi là chữ khác
_BO_THU = dict(zip("⺠⻄⻆⻑⻘⻝⻣⻤⻩⻓⻔⻉⻋⻅⻚⻛⻜⻢⻥⻦⻨⻬⻮⻰⻳", "民西角長青食骨鬼黄长门贝车见页风飞马鱼鸟麦齐齿龙龟"))
_LA = re.compile("[\u2e80-\u2fdf]")


def chuan(s):
    return _LA.sub(lambda m: _BO_THU.get(m[0]) or unicodedata.normalize("NFKC", m[0]), s)


_GIAN = {c[0]: c for c in TU["gian_the"].split()}


def _mau(ten):
    """Các từ của một mục thành mẫu tìm chữ, nhận cả phồn thể và giản thể."""
    return "|".join("".join(f"[{_GIAN[c]}]" if c in _GIAN else re.escape(c) for c in tu) for tu in sorted(ten, key=len, reverse=True))


# --- Số và ngày
_SO_HAN = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "兩": 2, "两": 2}
_HANG = {"十": 10, "百": 100, "千": 1000}
_LON = {"萬": 10**4, "万": 10**4, "億": 10**8, "亿": 10**8}
_SO_VIET = "[零〇一二兩两三四五六七八九十百千萬万億亿]+"
_NAM_HAN = "二[零〇][一二三四五六七八九零〇]{2}"


def so_han(s):
    """'三十二' -> 32, '一萬二千' -> 12000, '二零二六' -> 2026."""
    if len(s) > 1 and all(c in _SO_HAN for c in s):
        return int("".join(str(_SO_HAN[c]) for c in s))
    tong = phan = so_ = 0
    for c in s:
        if c in _SO_HAN:
            so_ = _SO_HAN[c]
        elif c in _HANG:
            phan, so_ = phan + (so_ or 1) * _HANG[c], 0
        else:
            tong, phan, so_ = (tong + phan + so_ or 1) * _LON[c], 0, 0
    return tong + phan + so_


def doi_so(s):
    """Câu tiếng Trung viết lại cho phần lõi tìm được số: '現有1.2萬名學生' -> '現有 12000 名學生', '九成' -> '90 %', '百分之八十八' -> '88 %'. Chỉ dùng để so số, không ghi vào sổ."""
    s = re.sub("[０-９．，％]", lambda m: unicodedata.normalize("NFKC", m[0]), s)
    s = re.sub(r"(\d+(?:[.,]\d+)*)\s*([千萬万億亿])", lambda m: m[0] if (n := so.ra_so(m[1])) is None else f" {round(n * ({**_HANG, **_LON}[m[2]]), 6):.15g} ", s)
    s = re.sub(rf"百分之({_SO_VIET})", lambda m: f" {so_han(m[1])} % ", s)
    s = re.sub(r"([一二三四五六七八九])成(?:(半)|([一二三四五六七八九]))?(?![果員员立本功績绩熟長长])", lambda m: f" {_SO_HAN[m[1]] * 10 + (5 if m[2] else _SO_HAN.get(m[3], 0))} % ", s)
    s = re.sub(_SO_VIET, lambda m: f" {so_han(m[0])} ", s)
    return re.sub(rf"(?<=\d)(?=[{_H}])|(?<=[{_H}])(?=\d)", " ", s)


def ngay(cau):
    """Tháng ghi kiểu '2026年11月', '二零二六年十一月', '2026/11'."""
    if not HAN.search(cau):
        return []
    ra = [(m[1], m[2]) for m in re.finditer(rf"(20\d\d|{_NAM_HAN})\s*年\s*(\d{{1,2}}|[一二三四五六七八九十]{{1,3}})\s*月", cau)]
    ra += [(m[1], m[2]) for m in re.finditer(r"(?<![\d/.-])(20\d\d)[/.-](\d{1,2})(?:[/.-]\d{1,2})?(?![\d/])", cau)]
    so_ = lambda x: int(x) if x.isdecimal() and x.isascii() else so_han(x)  # noqa: E731
    return [f"{so_(n)}-{so_(t):02d}" for n, t in ra if 1 <= so_(t) <= 12]


# --- Câu trích
def nguyen_van(cau, trang):
    """Câu có đúng từng chữ trên trang. Đầu hay cuối câu là chữ Trung thì không cần khoảng trắng; là số hay chữ Latinh thì vẫn không được cắt giữa số."""
    cau = so.gon(cau)
    return bool(cau) and bool(re.search((rf"(?<!{_CHU})(?<![.,])" if not LIEN.match(cau[0]) else "") + re.escape(cau) + (rf"(?!{_CHU})" if not LIEN.match(cau[-1]) else ""), so.gon(trang)))


def tim_cau(cau, trang):
    """Đoạn thật trên trang chỉ khác câu AI chép ở khoảng trắng và kiểu dấu câu. None nếu không có, hoặc có ở hai chỗ viết khác nhau."""
    trang, chu, vt = so.gon(trang), [], []
    for i, c in enumerate(trang):
        for x in unicodedata.normalize("NFKC", c):
            if not x.isspace():
                chu.append(x)
                vt.append(i)
    lien, can = "".join(chu), "".join(unicodedata.normalize("NFKC", so.gon(cau)).split())
    tot = {trang[vt[m.start()]:vt[m.start() + len(can) - 1] + 1] for m in re.finditer(f"(?={re.escape(can)})", lien)} if can else set()
    tot = {x for x in tot if nguyen_van(x, trang)}
    return tot.pop() if len(tot) == 1 else None


# --- Tiêu đề, bảng tiền
_DAU_SO = re.compile(r"^(?:第?[一二三四五六七八九十\d]+(?:部分|部份|章|節|节)?\s*[、.．:：)）]?|[（(][一二三四五六七八九十\d]+[）)])\s*")
_PHAN = [({so.gon(x).casefold() for x in p["ung_voi"]}, [(re.compile(_mau([t])), len(t) >= 4) for t in p["cach_goi"]]) for p in TU["phan"]]


def goi_la(tua, cach_goi):
    ten = {so.gon(x).casefold() for x in cach_goi}
    can = [m[0] for t in (tua, _DAU_SO.sub("", tua)) if (m := re.search(f"[{_H}]+", t))]   # tiêu đề hai thứ tiếng thì lấy phần chữ Trung
    return any(mau.match(t) if dai else mau.fullmatch(t) for ung_voi, ds in _PHAN if ung_voi & ten for mau, dai in ds for t in can)


_TIEN = re.compile(r"(百萬|百万|千萬|千万|萬|万|千)?\s*(?:(港元|港幣|港币)|(美元|美金)|(越南盾))")


def _don_vi(chu):
    return {(next(t for t, x in zip(("HKD", "USD", "VND"), m.groups()[1:]) if x), so_han(m[1]) if m[1] else 1) for m in _TIEN.finditer(chu)}


def _don_vi_bang(goc):
    def ham(dong, d):
        if (ra := goc(dong, d)) or not d.get("bang"):
            return ra
        tieu_de, tren = so.dau_bang(dong, d)
        thay = _don_vi(tieu_de) or _don_vi(tren if re.search("單位|单位", tren) else "")
        return thay.pop() if len(thay) == 1 else None
    return ham


def _so_tien_o(goc):
    def ham(o):
        if (ra := goc(o)) is not None or not (HAN.search(o) or re.search("[０-９]", o)):
            return ra
        return goc(re.sub(r"\s*(?:港元|港幣|港币|美元|元|圓|圆)\s*$", "", doi_so(o)).strip())
    return ham


# --- Nối vào phần lõi
def _them(goc, ham):
    """Đường cũ trước. Không thấy mà câu có chữ Trung thì mới dùng thêm phần ở đây."""
    return lambda *a: goc(*a) or (any(isinstance(x, str) and HAN.search(x) for x in a) and ham(*a))


def _noi():
    so.KE_HOACH = ai_doc.KE_HOACH = re.compile(rf"{so.KE_HOACH.pattern}|(?!{_mau(TU['khong_phai_ke_hoach'])})(?:{_mau(TU['ke_hoach'])})", re.I)
    kiem.TONG = re.compile(rf"{kiem.TONG.pattern}|(?:\d+ \| )?(?:{_mau(TU['dong_tong'])})", re.I)
    kiem.BANG_TIEN = re.compile(rf"{kiem.BANG_TIEN.pattern}|{_mau(TU['bang_tien'])}", re.I)
    ai_doc.TIEN_TE.update(HKD=ai_doc.TIEN_TE["HKD"] + "|港元|港幣|港币", USD=ai_doc.TIEN_TE["USD"] + "|美元|美金", VND=ai_doc.TIEN_TE["VND"] + "|越南盾")
    # Email và số điện thoại viết liền sau chữ Trung ("電話91234567") cũng phải che trước khi gửi AI.
    w = f"(?:{_CHU})"
    doc_tep.EMAIL = ai_doc.EMAIL = kiem.EMAIL = nhanh.EMAIL = re.compile(rf"(?:{w}|[.+-])+@(?:{w}|-)+(?:\.(?:{w}|-)+)+")
    doc_tep.DIEN_THOAI = ai_doc.DIEN_THOAI = nhanh.DIEN_THOAI = re.compile(rf"(?<!{_CHU})(?<![,.])\+?\d(?:[ -]?\d){{7,13}}(?!{_CHU}|,\d)")

    ngay_cu = so.ngay
    so.ngay = ai_doc.ngay = lambda cau: ngay_cu(cau) + ngay(cau)
    so.don_vi_bang = ai_doc.don_vi_bang = kiem.don_vi_bang = _don_vi_bang(so.don_vi_bang)
    kiem._so_tien_o = _so_tien_o(kiem._so_tien_o)
    kiem._goi_la = _them(kiem._goi_la, goi_la)
    ai_doc._nguyen_van = _them(ai_doc._nguyen_van, nguyen_van)
    co_gt, co_cau, truong, lap = so._co_gia_tri, ai_doc._co_trong_cau, ai_doc.nap_truong, nhanh.lap_bang_chung
    so._co_gia_tri = ai_doc._co_gia_tri = _them(co_gt, lambda m, chu: co_gt(m, doi_so(chu)))
    ai_doc._co_trong_cau = _them(co_cau, lambda gt, kieu, cau: co_cau(gt, kieu, doi_so(cau)))
    ai_doc.nap_truong = lambda *a: [{**t, "can_co": f"{t['can_co']}|{_mau(TU['ra_mat'])}"} if t.get("can_co") else t for t in truong(*a)]
    nhanh.lap_bang_chung = lambda dong, k, ai=(): lap(dong, {**k, "nhan_video": [*k["nhan_video"], *TU["nhan_video"]]} if k["nhan_video"] else k, ai)


_noi()
