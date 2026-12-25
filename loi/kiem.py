"""Các phép kiểm bằng mã. Chỉ nêu phát hiện kèm nguồn; không loại hồ sơ, không chấm điểm."""
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "khuon"))
import khuon  # noqa: E402

from doc_tep import EMAIL  # noqa: E402
from so import gon, ra_so, trich, xac_minh  # noqa: E402

PHAN_BAT_BUOC = {"basic_information": "Basic information", "pain_points": "Industry pain points",
                 "technical_solution": "Technical solution", "expected_outcomes": "Expected outcomes and value"}


def _nguon(m):
    return {"tep": m["tep"], "vi_tri": m["vi_tri"], "trich": m.get("trich", m.get("chu"))}


def _ph(loai, chi_tieu, noi_dung, nguon=()):
    return {"loai": loai, "chi_tieu": chi_tieu, "noi_dung": noi_dung, "nguon": [_nguon(x) for x in nguon]}


def _cung_cau(a, b):
    """AI và luật cùng đọc một câu mà ra khác nhau là lỗi đọc của Medaka, không phải mâu thuẫn của đội."""
    x, y = gon(a["trich"]), gon(b["trich"])
    return a["cach_doc"] != b["cach_doc"] and (a["tep"], a["vi_tri"]) == (b["tep"], b["vi_tri"]) and (x in y or y in x)


def mau_thuan(so):
    nhom = defaultdict(list)
    for m in so:
        nhom[m["chi_tieu"], m["loai"]].append(m)
    kq = {}
    for (ct, _), ds in nhom.items():
        for a, b in combinations(ds, 2):
            if a["gia_tri"] == b["gia_tri"]:
                continue
            if _cung_cau(a, b):
                kq.setdefault(("doc_lech", ct), _ph("doc_lech", ct, f"AI và luật đọc cùng một câu ra {a['gia_tri']} và {b['gia_tri']}; người đọc lại, chưa hỏi đội", (a, b)))
                continue
            ta, tb = a.get("thoi_diem"), b.get("thoi_diem")
            if ta and tb and ta != tb:
                continue
            ly_do = [] if ta == tb else ["một nơi không ghi thời điểm"]
            if a.get("chua_chac") or b.get("chua_chac"):
                ly_do.append("một giá trị là do AI suy ra, cần người đọc lại câu gốc")
            loai = "can_hoi" if ly_do else "mau_thuan"
            loi = "; ".join([f"{a['gia_tri']} và {b['gia_tri']}", *ly_do])
            if ct not in kq or (kq[ct]["loai"], loai) == ("can_hoi", "mau_thuan"):
                kq[ct] = _ph(loai, ct, loi, (a, b))
    return list(kq.values())


def ngan_sach(dong):
    kq, bang = [], defaultdict(list)
    for d in dong:
        if d["tep"].endswith(".xlsx") and d["vi_tri"].startswith("Budget"):
            bang[d["tep"]].append(d)
    tong_ngoai = []
    for ds in bang.values():
        hang = [(d, *d["chu"].rsplit(" | ", 1)) for d in ds if " | " in d["chu"]]
        hang = [(d, ten, ra_so(v)) for d, ten, v in hang if ra_so(v) is not None]
        tong = [h for h in hang if h[1].lower() == "total"]
        muc = [h for h in hang if h[1].lower() != "total"]
        if tong and sum(h[2] for h in muc) != tong[0][2]:
            kq.append(_ph("tong_sai", "budget", f"cộng các mục được {sum(h[2] for h in muc):g}, bảng ghi {tong[0][2]:g}", [tong[0][0]]))
        da = {}
        for h in muc:
            if (h[1], h[2]) in da:
                kq.append(_ph("trung_dong", "budget", f"'{h[1]}' {h[2]:g} xuất hiện hai lần", (da[h[1], h[2]], h[0])))
            da.setdefault((h[1], h[2]), h[0])
        for h in tong:
            tong_ngoai.append({"chi_tieu": "total_budget", "gia_tri": h[2], "thoi_diem": None, "loai": "thực tế",
                               "tep": h[0]["tep"], "vi_tri": h[0]["vi_tri"], "trich": h[0]["chu"], "cach_doc": "ô bảng"})
    return kq, tong_ngoai


def soat(ho_so, ma_khuon="hk-agents"):
    """ho_so: [{ma, dong, so?}]. so là sổ do AI đọc; không có thì chỉ dùng bản đọc bằng luật."""
    k = khuon.nap(ma_khuon)
    kq, dien, lien_he = {}, [], defaultdict(dict)
    for h in ho_so:
        dong = h["dong"]
        giu, bo = xac_minh(trich(dong) + (h.get("so") or []), dong)
        ph, tong = ngan_sach(dong)
        # Tổng ngân sách là số xin ở vòng này, dù câu văn viết "need" hay "plan".
        ph += mau_thuan([{**m, "loai": "thực tế"} if m["chi_tieu"] == "total_budget" else m for m in giu + tong])
        ph += [_ph("chu_an", "hidden_text", "chữ ẩn trong tệp; không gửi cho AI", [d]) for d in dong if d["co"] == "chu_an"]
        ph += [_ph("khong_doc_duoc", d["tep"], "trang không có chữ, cần người xem", [d]) for d in dong if d["co"] == "khong_doc_duoc"]
        slide = [d for d in dong if d["tep"].endswith(".pptx")]
        if slide:
            for ma, tua in PHAN_BAT_BUOC.items():
                if not any(f"({tua})" in d["vi_tri"] and d["chu"] != tua for d in slide):
                    ph.append(_ph("thieu", ma, f"không thấy phần '{tua}' trong đề án"))
        for d in dong:
            for e in EMAIL.findall(d["chu"]):
                lien_he[e.lower()].setdefault(h["ma"], d)
        so_nguoi = {m["gia_tri"] for m in giu if m["chi_tieu"] == "team_size"}
        dien.append({"ten": h["ma"], "so_thanh_vien": so_nguoi.pop() if len(so_nguoi) == 1 else None,  # lệch nhau thì hỏi lại, không tự chọn
                     "co_de_an_ppt": bool(slide),
                     "co_video_demo": any(re.search(r"demo video: https?://", d["chu"], re.I) for d in dong)})
        kq[h["ma"]] = {"phat_hien": ph, "so": giu + tong, "bi_loai_khoi_so": bo}
    for ma, ds in khuon.xet(k, dien).items():
        for tt, qt in ds:
            if tt in ("người quyết", "hỏi lại"):
                kq[ma]["phat_hien"].append({**_ph("dieu_kien", qt["id"], f"[{tt}] {qt['noi_dung']}"), "quy_tac": qt["nguon"]})
    for e, noi in lien_he.items():
        if len(noi) > 1:
            for ma in noi:
                kq[ma]["phat_hien"].append(_ph("trung_ho_so", "contact", "trùng email liên hệ với " + ", ".join(x for x in noi if x != ma), [noi[ma]]))
    return kq
