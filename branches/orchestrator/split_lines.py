"""Chia lại chữ của một trang PDF ở hai chỗ mà phần lõi đã khóa đọc chưa đúng.

1. Tiêu đề dính vào câu ngay dưới: "Expected outcomes Schools pay HK$49 per month". Chữ "Expected" làm máy tưởng giá là số dự kiến nên không đem so.
   Ở đây chỉ ghi lại phần nào của dòng là tiêu đề (dau_muc); chữ của dòng giữ nguyên. xet_lai() dùng nó khi xếp số thật hay kế hoạch.
2. Tiếng Trung: phần lõi chỉ tách câu ở dấu . ! ? nên cả trang thành một câu. Ở đây tách theo 。 và theo đoạn, và bỏ khoảng trắng sinh ra khi xuống dòng.
"""
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402
import kiem  # noqa: E402
import nhanh  # noqa: E402
import so  # noqa: E402

LUON_THAT = ("price_per_month", "so_thanh_vien")   # đội công bố giá và số người, không dự báo; tiêu đề "Kế hoạch kinh doanh" không đổi điều đó
DA_CO = re.compile(rf"\b(?:hiện|đang|đã|had|have|has|was|were|currently|now|reached)\b|{tieng_trung._mau(tieng_trung.TU['da_co'])}", re.I)
DAM = re.compile(r"bold|black|heavy|demi", re.I)
CAU_HAN = re.compile(r"(?<=[。！？；])(?![」』）”])\s*|(?<=[.!?])\s+")


def _dong_in(trang):
    """[(chữ, mép phải, cỡ chữ, là tiêu đề)] của từng dòng nhìn thấy trên trang. Tiêu đề: cả dòng to hơn hoặc đậm hơn chữ thường của trang."""
    ds = []
    for d in trang.extract_text_lines(return_chars=True):
        ky = [c for c in d["chars"] if c["text"].strip()]
        if ky:
            ds.append((tieng_trung.chuan(so.gon(d["text"])), d["x1"], statistics.median(c["size"] for c in ky), all(DAM.search(c["fontname"]) for c in ky), len(ky)))
    if not ds:
        return []
    kieu = Counter()
    for _, _, co, dam, n in ds:
        kieu[round(co, 1), dam] += n
    (co_thuong, dam_thuong), _ = kieu.most_common(1)[0]
    return [(c, x1, co, len(c) <= 90 and c[-1] not in ".,;。，；" and (co > co_thuong * 1.08 or dam and not dam_thuong)) for c, x1, co, dam, _ in ds]


def _dau_muc(chu, dong):
    """Các tiêu đề nằm trong một dòng chữ. Chỉ quan tâm tiêu đề có chữ như 'dự kiến', 'plan'; tiêu đề có số thì thôi, vì có thể chính nó nêu số đó."""
    ra = []
    for c, _, _, tieu_de in dong:
        c = kiem.SO_MUC.sub("", c)
        if tieu_de and so.KE_HOACH.search(c) and not re.search(r"\d", c) and (m := re.search(rf"(?:^|(?<=\s)){re.escape(c)}\s+(?=(\S))", chu)) and not m[1].islower():
            ra.append(c)
    return ra


def _doan_han(chu, dong, tu, rong):
    """Tách một đoạn có chữ Trung thành từng câu. Trả (các câu, dòng in kế tiếp). Không khớp được với các dòng in thì chỉ tách ở dấu câu."""
    mep = max((x1 for _, x1, _, tieu_de in dong if not tieu_de), default=0)
    ra, i, truoc = "", 0, None
    for k in range(tu, len(dong)):
        c, x1, co, tieu_de = dong[k]
        if not chu.startswith(c, i):
            continue
        if truoc:
            han = tieng_trung.LIEN.match(ra[-1]) or tieng_trung.LIEN.match(c[0])
            het_dong = truoc[1] >= mep - 1.6 * truoc[2] and truoc[1] > 0.7 * rong   # dòng chạy hết bề ngang thì câu còn tiếp ở dòng sau
            ra += "\n" if truoc[3] or tieu_de or han and not het_dong else "" if han else " "
        ra, i, truoc = ra + c, i + len(c), dong[k]
        while i < len(chu) and chu[i] == " ":
            i += 1
        if i == len(chu):
            return [x for d in ra.split("\n") for x in CAU_HAN.split(d) if x.strip()], k + 1
    return [x for x in CAU_HAN.split(chu) if x.strip()], tu


def xep(trang, ds):
    """ds: [(vị trí, chữ, cờ, bảng)] của một trang PDF. Trả cùng dạng, thêm cột các tiêu đề nằm trong dòng. Trang không vướng hai chỗ trên thì giữ nguyên từng chữ."""
    ds = [(v, tieng_trung.chuan(c), co, b) for v, c, co, b in ds]
    thuong = [co is None and b is None for _, _, co, b in ds]
    if not any(t and (tieng_trung.HAN.search(c) or so.KE_HOACH.search(c)) for t, (_, c, _, _) in zip(thuong, ds)):
        return [(*d, None) for d in ds]
    dong, ra, i, tu = _dong_in(trang), [], 0, 0
    while i < len(ds):
        j = i
        while j < len(ds) and thuong[j]:
            j += 1
        lien = " ".join(c for _, c, _, _ in ds[i:j])
        if tieng_trung.HAN.search(lien):
            cau, tu = _doan_han(so.gon(lien), dong, tu, trang.width)
            ra += [(ds[i][0], c, None, None, None) for c in cau]
        else:
            ra += [(*d, _dau_muc(d[1], dong) or None) for d in ds[i:j]]
        ra += [(*d, None) for d in ds[j:j + 1]]
        i = j + 1
    return ra


def _bo_dau_muc(d):
    chu = d["chu"]
    for c in d.get("dau_muc") or ():
        chu = chu.replace(c, " ", 1)
    return chu


def xet_lai(bc, dong):
    """Số bị xếp là kế hoạch chỉ vì tiêu đề phía trên: giá và số người thì là số thật; số khác thì chỉ khi chính câu đó nói là đã có."""
    co = [d for d in dong if d.get("dau_muc")]
    ra = []
    for m in bc:
        if co and m["loai"] == "kế hoạch" and m["trich"] and not kiem.TRUONG.get(m["chi_tieu"], {}).get("loai"):
            d = next((d for d in co if (d["tep"], d["vi_tri"]) == (m["tep"], m["vi_tri"]) and so.gon(m["trich"]) in so.gon(d["chu"])), None)
            than = _bo_dau_muc(d) if d else ""
            if d and not so.KE_HOACH.search(than) and (m["chi_tieu"] in LUON_THAT or DA_CO.search(than)):
                m = {**m, "loai": "thực tế"}
        ra.append(m)
    return ra


_lap = nhanh.lap_bang_chung
nhanh.lap_bang_chung = lambda dong, k, ai=(): xet_lai(_lap(dong, k, ai), dong)
