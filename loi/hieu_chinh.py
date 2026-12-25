"""Hiệu chỉnh giám khảo: ai nghiêm hoặc dễ hơn hội đồng. Không thay điểm chính thức."""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "irt"))
from rasch import uoc_luong  # noqa: E402

TOI_THIEU_HO_SO = 10


def _so_nhom(cham):
    """Số nhóm giám khảo không có hồ sơ chung với nhau; phải bằng 1 mới so được."""
    cha = {}

    def goc(x):
        cha.setdefault(x, x)
        while cha[x] != x:
            x = cha[x]
        return x
    for r in cham:
        cha[goc(("gk", r["giam_khao"]))] = goc(("hs", r["ho_so"]))
    return len({goc(x) for x in list(cha)})


def hieu_chinh(cham, trong_so, muc_cao=5):
    """cham: [{ho_so, giam_khao, tieu_chi, diem 1..muc_cao}]. trong_so: {tiêu chí: điểm tối đa}."""
    if not cham:
        raise ValueError("chưa có điểm nào")
    thay = set()
    for r in cham:
        khoa = (r["ho_so"], r["giam_khao"], r["tieu_chi"])
        if r["tieu_chi"] not in trong_so:
            raise ValueError(f"tiêu chí lạ: {r['tieu_chi']}")
        if r["diem"] not in range(1, muc_cao + 1):
            raise ValueError(f"điểm {r['diem']} nằm ngoài thang 1-{muc_cao}")
        if khoa in thay:
            raise ValueError(f"chấm trùng: {khoa}")
        thay.add(khoa)
    hs, gk, tc = (sorted({r[k] for r in cham}) for k in ("ho_so", "giam_khao", "tieu_chi"))

    diem = defaultdict(lambda: defaultdict(dict))
    for r in cham:
        diem[r["ho_so"]][r["giam_khao"]][r["tieu_chi"]] = r["diem"]
    chinh_thuc = {}
    for h, theo_gk in diem.items():
        du = [sum(trong_so[t] * d / muc_cao for t, d in ds.items()) for ds in theo_gk.values() if set(ds) == set(trong_so)]
        chinh_thuc[h] = round(float(np.mean(du)), 2) if len(du) == len(theo_gk) else None
    kq = {"diem_chinh_thuc": chinh_thuc, "cach_tinh": "trung bình theo trọng số rubric đã công bố", "canh_bao": []}

    if len(gk) < 2 or len(hs) < TOI_THIEU_HO_SO:
        return {**kq, "hieu_chinh": None, "ly_do": f"cần ít nhất 2 giám khảo và {TOI_THIEU_HO_SO} hồ sơ"}
    if _so_nhom(cham) > 1:
        return {**kq, "hieu_chinh": None, "ly_do": "các nhóm giám khảo không chấm chung hồ sơ nào nên không so được"}
    cot = [np.array([ds.index(r[k]) for r in cham]) for ds, k in ((hs, "ho_so"), (gk, "giam_khao"), (tc, "tieu_chi"))]
    u = uoc_luong(len(hs), len(gk), len(tc), muc_cao, *cot, np.array([r["diem"] - 1 for r in cham]), sai_so=True)
    nghiem = u["nghiem"] - u["nghiem"].mean()
    kq["hieu_chinh"] = {
        "do_nghiem": {g: {"lech": round(float(v), 2), "sai_so": round(float(s), 2)} for g, v, s in zip(gk, nghiem, u["sai_so_nghiem"])},
        "chat_luong_tham_khao": {h: round(float(v), 2) for h, v in zip(hs, u["ho_so"] - u["ho_so"].mean())}}
    for g, v, s in zip(gk, nghiem, u["sai_so_nghiem"]):
        if abs(v) > 0.5 and abs(v) > 2 * s:
            kq["canh_bao"].append(f"{g} chấm {'nghiêm' if v > 0 else 'dễ'} hơn hội đồng; nên xem lại các hồ sơ người này chấm")
    return kq
