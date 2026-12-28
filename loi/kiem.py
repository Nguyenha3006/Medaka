"""Các phép kiểm bằng mã. Chỉ nêu phát hiện kèm nguồn; không loại hồ sơ, không chấm điểm.

Nhánh 1 biến các dòng chữ thành bằng chứng. Nhánh 2 và 3 chỉ nhìn bằng chứng, không mở lại tệp.
"""
import re
import sys
import unicodedata
from collections import defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "khuon"))
import khuon  # noqa: E402

from ai_doc import CAN_XEM, KHONG_THAY, KHOP, cho_so, nap_truong  # noqa: E402
from doc_tep import EMAIL  # noqa: E402
from so import don_vi_bang, gon, ra_so, trich, xac_minh  # noqa: E402

# Điều kiện trong bộ luật đọc từ bằng chứng nào.
DIEU_KIEN_DOC = {"so_thanh_vien": "so_thanh_vien", "co_de_an_ppt": "proposal_deck", "co_video_demo": "demo_video"}
TRUONG = {t["ten"]: t for t in nap_truong()}
SO_MUC = re.compile(r"^(?:(?:phần|mục|chương|part)\s+)?(?:\d+(?:\.\d+)*|[ivx]+|[a-z])\s*[.:)–-]\s*", re.I)  # "1. ", "Phần II: "
TONG = re.compile(r"(?:\d+ \| )?(?:tổng|cộng|(?:grand )?total)\b", re.I)
BANG_TIEN = re.compile(r"kinh phí|số tiền|thành tiền|chi phí|dự toán|\b(?:amount|cost|budget)\b", re.I)


# --- Nhánh 1: bằng chứng

def _bc(chi_tieu, d=None, gia_tri=None, **them):
    d = d or {"tep": None, "vi_tri": None, "chu": None}
    return {"chi_tieu": chi_tieu, "gia_tri": gia_tri, "thoi_diem": None, "loai": None, "tep": d["tep"], "vi_tri": d["vi_tri"], "trich": d["chu"],
            "trich_that": d["chu"] is not None, "trang_thai": KHOP if d["chu"] is not None else KHONG_THAY, "cach_doc": "luật", **them}


def tu_so(so, dong):
    """Mục dạng sổ cũ (bản đọc bằng luật, hoặc AI do nơi khác đưa vào) thành bằng chứng, sau khi kiểm câu trích."""
    giu, bo = xac_minh(so, dong)
    return ([{**m, "trich_that": True, "trang_thai": CAN_XEM if m.get("chua_chac") else KHOP} for m in giu]
            + [{**m, "trich_that": False, "trang_thai": CAN_XEM} for m in bo])


def tu_ai(ket_qua, dong):
    """Kết quả 7 trường của ai_doc thành bằng chứng: giữ nguyên câu AI trích, thêm thời điểm và thực tế/kế hoạch."""
    ra = []
    for m in ket_qua:
        if m["trang_thai"] == KHONG_THAY:
            ra.append(_bc(m["truong"], cach_doc="AI"))
            continue
        cung = [d for d in dong if d["co"] is None and d["tep"] == m["tep"] and re.search(r"\d+", d["vi_tri"])[0] == str(m["trang"])]
        so = (cho_so([m], dong) or [{}])[0]
        cau = gon(m["trich_nguyen_van"])
        ra.append(_bc(m["truong"], cach_doc="AI", gia_tri=so.get("gia_tri", m["gia_tri"]), thoi_diem=so.get("thoi_diem"), loai=so.get("loai"),
                      tep=m["tep"], vi_tri=cung[0]["vi_tri"] if cung else None, trich=m["trich_nguyen_van"],
                      trich_that=bool(cau) and cau in gon("\n".join(d["chu"] for d in cung)), trang_thai=m["trang_thai"]))
    return ra


def _slide(dong):
    """Từng slide: (tiêu đề, dòng để dẫn nguồn, các dòng ngoài tiêu đề). Không có khung tiêu đề thì lấy dòng đầu."""
    nhom = defaultdict(list)
    for d in dong:
        if d["tep"].lower().endswith(".pptx") and d["co"] is None:
            nhom[d["tep"], d["vi_tri"]].append(d)
    for (_, vt), ds in nhom.items():
        tua = gon(re.fullmatch(r"slide \d+ \((.*)\)", vt, re.S)[1]) or gon(ds[0]["chu"])
        yield tua, next((d for d in ds if gon(d["chu"]) == tua), ds[0]), [d for d in ds if gon(d["chu"]) != tua]


def _goi_la(tua, cach_goi):
    """Tiêu đề bắt đầu bằng một cách gọi. Cách gọi một từ ('Nhóm') phải trùng cả tiêu đề, kẻo nhận nhầm 'Nhóm khách hàng'."""
    tua = SO_MUC.sub("", tua).casefold()
    return any(tua == c or (" " in c and re.match(re.escape(c) + r"(?!\w)", tua)) for c in (gon(x).casefold() for x in cach_goi))


def _phan_bat_buoc(dong, k):
    """Mỗi phần một bằng chứng; tiêu đề không khớp cách gọi nào thì ghi lại để hỏi người, không đoán."""
    thay, chua_ro = {}, []
    for i, (tua, dau, than) in enumerate(_slide(dong)):
        phan = next((ma for ma, p in k["phan_bat_buoc"].items() if _goi_la(tua, p["cach_goi"])), None)
        if phan and than:
            thay.setdefault(phan, than[0])
        elif not phan and not (i == 0 and any(EMAIL.search(d["chu"]) for d in than)) and not _goi_la(tua, k["slide_khac"]):  # trang bìa có liên hệ thì bỏ qua
            chua_ro.append(_bc("slide_chua_ro", dau, tua))
    return [_bc(ma, thay.get(ma)) for ma in k["phan_bat_buoc"]] + chua_ro


def _so_tien_o(o):
    """Số trong một ô tiền: '180', '88.500.000', '45.000.000 đồng'."""
    return ra_so(re.sub(r"^(?:HK\$|HKD|US\$|USD|VN[DĐ])\s*|\s*(?:đồng|VN[DĐ]|₫|đ|HKD|USD)$", "", o.strip(), flags=re.I))


def _bang_ngan_sach(dong):
    """Hàng của các bảng tiền trong PDF có dòng tổng ở cuối. Có ô không phải số, hoặc có tổng phụ, thì không cộng kiểm."""
    nhom, ra = defaultdict(list), []
    for d in dong:
        if d.get("bang"):
            nhom[d["tep"], d["vi_tri"], d["bang"]].append((d, *d["chu"].rsplit(" | ", 1)))
    for hang in nhom.values():
        if any(len(h) != 3 for h in hang):
            continue
        tieu_de, muc = hang[0], hang if _so_tien_o(hang[0][2]) is not None else hang[1:]
        so = [_so_tien_o(h[2]) for h in muc]
        la_tien = don_vi_bang(dong, tieu_de[0]) or BANG_TIEN.search(tieu_de[0]["chu"]) or BANG_TIEN.search(muc[-1][1] if muc else "")
        if len(muc) > 2 and None not in so and la_tien and [bool(TONG.match(h[1])) for h in muc] == [False] * (len(muc) - 1) + [True]:
            ra += [_bc("budget_row", h[0], x, cach_doc="ô bảng") for h, x in zip(muc, so)]
    return ra


def tu_luat(dong, k):
    """Phần còn lại đọc bằng mã: bảng ngân sách, chữ ẩn, trang không có chữ, email, phần bắt buộc, video, tệp đề án."""
    ra = []
    for d in dong:
        if d["tep"].endswith(".xlsx") and d["vi_tri"].startswith("Budget") and " | " in d["chu"]:
            ten, gt = d["chu"].rsplit(" | ", 1)
            if ra_so(gt) is not None:
                ra.append(_bc("budget_row", d, ra_so(gt), cach_doc="ô bảng"))
                if ten.lower() == "total":
                    ra.append(_bc("total_budget", d, ra_so(gt), loai="thực tế", cach_doc="ô bảng"))
        if d["co"] == "chu_an":
            ra.append(_bc("hidden_text", d))
        if d["co"] in ("khong_doc_duoc", "anh_chua_doc"):
            ra.append(_bc("unread_page", d, d["co"], trang_thai=CAN_XEM))
    email = {}
    for d in dong:
        for e in EMAIL.findall(d["chu"]):
            email.setdefault(e.lower(), d)
    ra += [_bc("contact_email", d, e) for e, d in email.items()]
    slide = [d for d in dong if d["tep"].endswith(".pptx")]
    if slide:
        ra.append(_bc("proposal_deck", slide[0], slide[0]["tep"]))
        ra += _phan_bat_buoc(dong, k)
    nhan = "|".join(map(re.escape, k["nhan_video"]))
    video = next((d for d in dong if nhan and d["co"] is None and re.search(rf"(?<!\w)(?:{nhan})\s*[:：–-]?\s*https?://\w", d["chu"], re.I)), None)
    ra.append(_bc("demo_video", video))
    ra += _bang_ngan_sach(dong)
    return ra + [_bc(DIEU_KIEN_DOC.get(t, t)) for t in dict.fromkeys(qt["truong"] for qt in k["dieu_kien"].values())
                 if DIEU_KIEN_DOC.get(t, t) not in {*TRUONG, *(m["chi_tieu"] for m in ra)}]


def lap_bang_chung(dong, k, ai=()):
    """Toàn bộ phần ghi của nhánh 1. Trường nào không cách đọc nào thấy thì có một dòng 'khong_thay'."""
    ra = tu_so(trich(dong), dong) + list(ai) + tu_luat(dong, k)
    co = {m["chi_tieu"] for m in ra}
    for m in ra:  # trong bộ nhớ tiền HKD là số để so; ghi vào sổ thì phải kèm đơn vị
        if TRUONG.get(m["chi_tieu"], {}).get("kieu") == "tien" and isinstance(m["gia_tri"], (int, float)):
            m["gia_tri_ghi"] = f"HKD {m['gia_tri']}"
    return ra + [_bc(t) for t in TRUONG if t not in co]


# --- Dùng chung cho nhánh 2 và 3

def _ph(loai, chi_tieu, noi_dung, nguon):
    return {"loai": loai, "chi_tieu": chi_tieu, "noi_dung": noi_dung, "nguon": list(nguon)}


def _so_duoc(bc):
    """Bằng chứng dùng để so số: câu trích có thật, trường được phép so."""
    ra = []
    for m in bc:
        t = TRUONG.get(m["chi_tieu"], {"so_sanh": False})
        if m["trich_that"] and m["trang_thai"] != KHONG_THAY and t.get("so_sanh") is not False:
            ra.append({**m, "chua_chac": m["trang_thai"] == CAN_XEM})
    return ra


def _tu_ten(ten):
    """'Nguyễn Văn An' -> {nguyen, van, an}: so tên không phân biệt dấu, hoa thường và thứ tự họ tên."""
    s = unicodedata.normalize("NFD", ten.casefold().replace("đ", "d"))
    return frozenset(re.findall(r"\w+", "".join(c for c in s if not unicodedata.combining(c))))


def danh_sach(bc):
    """Đếm tên bằng mã. Trả (mỗi người một bằng chứng, danh sách có chỗ chưa xác minh không), lấy ở tệp liệt kê đủ nhất.

    Tên viết tắt ở trang khác hoặc do cách đọc khác ghi lại thì tính là một người. Chỉ có một tên thì chưa coi là danh sách.
    """
    tep = defaultdict(list)
    for m in bc:
        if m["chi_tieu"] == "danh_sach_thanh_vien" and m["trang_thai"] != KHONG_THAY and m["tep"]:
            tep[m["tep"]].append(m)
    tot, chua_chac = [], False
    for ds in tep.values():
        nguoi = []
        for m in sorted((m for m in ds if m["trang_thai"] == KHOP), key=lambda m: -len(_tu_ten(m["gia_tri"]))):
            ten = _tu_ten(m["gia_tri"])
            trung = any(ten == _tu_ten(n["gia_tri"]) or (ten < _tu_ten(n["gia_tri"]) and (m["vi_tri"], m["cach_doc"]) != (n["vi_tri"], n["cach_doc"])) for n in nguoi)
            if ten and not trung:
                nguoi.append(m)
        if len(nguoi) > max(len(tot), 1):
            tot, chua_chac = nguoi, any(m["trang_thai"] == CAN_XEM for m in ds)
    return tot, chua_chac


def _so_neu_ro(bc):
    """Số thành viên hiện tại mà tệp nêu rõ; câu nói về dự định tuyển thêm thì không tính."""
    return [m for m in _so_duoc(bc) if m["chi_tieu"] == "so_thanh_vien" and m["loai"] != "kế hoạch"]


# --- Nhánh 2: điều kiện và phần thiếu

def nhanh_2(bc, k):
    nhom = defaultdict(list)
    for m in bc:
        nhom[m["chi_tieu"]].append(m)
    thieu = [ma for ma in k["phan_bat_buoc"] if nhom[ma] and all(m["trang_thai"] == KHONG_THAY for m in nhom[ma])]
    ten_phan, la = {ma: k["phan_bat_buoc"][ma]["ten"] for ma in thieu}, nhom["slide_chua_ro"]
    if thieu and la:  # phần đó có thể nằm ở slide mang tên lạ: hỏi một lần, không khẳng định là thiếu
        ph = [_ph("thieu", "phan_bat_buoc", "[hỏi lại] chưa nhận ra phần " + ", ".join(f"'{t}'" for t in ten_phan.values()) + " trong đề án; slide chưa rõ thuộc phần nào: "
                  + ", ".join(f"'{m['gia_tri']}'" for m in la), la)]
    else:
        ph = [_ph("thieu", ma, f"không thấy phần '{ten_phan[ma]}' trong đề án", nhom[ma]) for ma in thieu]
    neu_ro, (ten, _) = _so_neu_ro(bc), danh_sach(bc)
    # Xét luật với từng số có thể đúng, không tự chọn số nào: cùng kết quả thì dùng, khác kết quả thì hỏi lại.
    co_the = sorted({m["gia_tri"] for m in neu_ro} | ({len(ten)} if neu_ro and ten else set()), key=str) or [None]
    khac = {dk: any(m["trang_thai"] == KHOP for m in nhom[t]) for dk, t in DIEU_KIEN_DOC.items() if dk != "so_thanh_vien"}
    xet = defaultdict(set)
    for n in co_the:
        for tt, qt in khuon.xet(k, [{"ten": "", "so_thanh_vien": n if isinstance(n, (int, float)) else None, **khac}])[""]:
            xet[qt["id"]].add(tt)
    for ma, tts in xet.items():
        qt, tt = k["dieu_kien"][ma], tts.pop() if len(tts) == 1 else "hỏi lại"
        if tt in ("người quyết", "hỏi lại"):
            t, them = DIEU_KIEN_DOC.get(qt["truong"], qt["truong"]), ""
            nguon = nhom[t]
            if t == "so_thanh_vien":
                nguon = neu_ro + ten or nhom[t]
                if not neu_ro:
                    them = "; chưa tệp nào nêu số thành viên" + (f", danh sách có {len(ten)} tên" if ten else "")
            ph.append({**_ph("dieu_kien", ma, f"[{tt}] {qt['noi_dung']}{them}", nguon), "quy_tac": qt["nguon"]})
    return ph


# --- Nhánh 3: tìm lỗi

def _cung_cau(a, b):
    """AI và luật cùng đọc một câu mà ra khác nhau là lỗi đọc của Medaka, không phải mâu thuẫn của đội."""
    x, y = gon(a["trich"]), gon(b["trich"])
    return a["cach_doc"] != b["cach_doc"] and (a["tep"], a["vi_tri"]) == (b["tep"], b["vi_tri"]) and (x in y or y in x)


def _loai_tien(m):
    """Tiền HKD đã là số; tiền khác còn dạng 'VND 480000000'."""
    return m["gia_tri"].split(" ")[0] if TRUONG.get(m["chi_tieu"], {}).get("kieu") == "tien" and isinstance(m["gia_tri"], str) else "HKD"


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
            khac_tien = _loai_tien(a) != _loai_tien(b)
            if khac_tien:
                ly_do.append("hai loại tiền khác nhau")
            loai = "can_hoi" if ly_do else "mau_thuan"
            loi = "; ".join([" và ".join(f"HKD {m['gia_tri']}" if khac_tien and _loai_tien(m) == "HKD" else str(m["gia_tri"]) for m in (a, b)), *ly_do])
            if ct not in kq or (kq[ct]["loai"], loai) == ("can_hoi", "mau_thuan"):
                kq[ct] = _ph(loai, ct, loi, (a, b))
    return list(kq.values())


def lech_danh_sach(bc):
    """So số thành viên đã nêu với số tên mã đếm được."""
    neu_ro, (ten, ten_chua_chac) = _so_neu_ro(bc), danh_sach(bc)
    lech = [m for m in neu_ro if m["gia_tri"] != len(ten)]
    if not ten or not lech:
        return []
    ghi = " và ".join(dict.fromkeys(str(m["gia_tri"]) for m in neu_ro))
    chua_chac = ten_chua_chac or all(m["chua_chac"] for m in lech)
    return [_ph("can_hoi" if chua_chac else "mau_thuan", "so_thanh_vien", f"ghi {ghi} người, danh sách có {len(ten)} tên"
                + ("; có chỗ AI đọc chưa chắc" if chua_chac else ""), neu_ro + ten)]


def ngan_sach(bc):
    kq, bang, dem = [], defaultdict(list), 0
    for m in bc:
        if m["chi_tieu"] == "budget_row":
            ten, excel = m["trich"].rsplit(" | ", 1)[0], m["tep"].lower().endswith(".xlsx")
            la_tong = ten.lower() == "total" if excel else bool(TONG.match(ten))
            # Trong PDF, dòng tổng luôn ở cuối bảng nên cũng là chỗ hết một bảng.
            bang[m["tep"], None if excel else dem].append((m, ten if excel else re.sub(r"^\d+ \| ", "", ten), m["gia_tri"], la_tong))
            dem += la_tong and not excel
    for hang in bang.values():
        tong, muc = [h for h in hang if h[3]], [h for h in hang if not h[3]]
        cong = round(sum(h[2] for h in muc), 6)
        if tong and cong != tong[0][2]:
            kq.append(_ph("tong_sai", "budget", f"cộng các mục được {cong:.15g}, bảng ghi {tong[0][2]:.15g}", [tong[0][0]]))
        da = {}
        for h in muc:
            if (h[1], h[2]) in da:
                kq.append(_ph("trung_dong", "budget", f"'{h[1]}' {h[2]:.15g} xuất hiện hai lần", (da[h[1], h[2]], h[0])))
            da.setdefault((h[1], h[2]), h[0])
    return kq


def nhanh_3(bc, lien_he_khac):
    """lien_he_khac: {hồ sơ khác: [bằng chứng contact_email]}."""
    # Tổng ngân sách là số xin ở vòng này, dù câu văn viết "need" hay "plan".
    ph = ngan_sach(bc) + mau_thuan([{**m, "loai": "thực tế"} if m["chi_tieu"] == "total_budget" else m for m in _so_duoc(bc)])
    if not any(p["chi_tieu"] == "so_thanh_vien" and p["loai"] == "mau_thuan" for p in ph):
        lech = lech_danh_sach(bc)
        ph = [p for p in ph if not lech or (p["chi_tieu"], p["loai"]) != ("so_thanh_vien", "can_hoi")] + lech
    ph += [_ph("chu_an", "hidden_text", "chữ ẩn trong tệp; không gửi cho AI", [m]) for m in bc if m["chi_tieu"] == "hidden_text"]
    ph += [_ph("khong_doc_duoc", m["tep"], "trang không có chữ, cần người xem", [m]) for m in bc if (m["chi_tieu"], m["gia_tri"]) == ("unread_page", "khong_doc_duoc")]
    for m in bc:
        if m["chi_tieu"] == "contact_email" and m["trang_thai"] == KHOP:
            trung = {ma: x for ma, ds in lien_he_khac.items() for x in ds if x["gia_tri"] == m["gia_tri"]}
            if trung:
                ph.append(_ph("trung_ho_so", "contact", "trùng email liên hệ với " + ", ".join(trung), [m, *trung.values()]))
    return ph


def soat(ho_so, ma_khuon="hk-agents"):
    """Soát nhanh trong bộ nhớ, không ghi sổ. ho_so: [{ma, dong, so?}]; so là mục do AI đọc, không có thì chỉ dùng luật."""
    k = khuon.nap(ma_khuon)
    bc = {h["ma"]: lap_bang_chung(h["dong"], k, tu_so(h.get("so") or [], h["dong"])) for h in ho_so}
    email = {ma: [m for m in ds if m["chi_tieu"] == "contact_email"] for ma, ds in bc.items()}
    kq = {}
    for ma, ds in bc.items():
        ph = nhanh_2(ds, k) + nhanh_3(ds, {x: e for x, e in email.items() if x != ma})
        kq[ma] = {"phat_hien": [{**p, "nguon": [{x: n[x] for x in ("tep", "vi_tri", "trich")} for n in p["nguon"] if n["tep"]]} for p in ph],
                  "so": _so_duoc(ds), "bi_loai_khoi_so": [m for m in ds if m["trang_thai"] == CAN_XEM and not m["trich_that"]]}
    return kq
