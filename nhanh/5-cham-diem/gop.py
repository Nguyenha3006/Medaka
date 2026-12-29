"""Nhánh 5, phần tính: gộp điểm từ phiếu gốc theo rubric. Không AI, không sửa điểm, không xếp hạng.

Có lỗi thì không ra điểm gộp, chỉ báo lỗi cho ban tổ chức. IRT không nằm ở đây: nó chỉ để hiệu chỉnh giám khảo, mặc định tắt (loi/hieu_chinh.py).
"""
import math
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from statistics import stdev


def khoa(ten):
    """Một người dù viết hoa, thừa dấu cách hay gõ dấu kiểu khác thì vẫn là một khóa."""
    return " ".join(unicodedata.normalize("NFC", str(ten)).split()).casefold()


def tron(x):
    return float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


def la_so(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _tb(ds):
    return sum(Decimal(str(x)) for x in ds) / len(ds)


def soat_phieu(phieu, tieu_chi, cau_hinh):
    """phieu: [{dong, giam_khao, quan_he, diem: [..], nhan_xet: [..], tong_ghi}]. Trả danh sách lỗi {loai, noi, noi_dung}."""
    loi, thay = [], {}
    for p in phieu:
        noi = f"dòng {p['dong']}"
        them = lambda loai, chu: loi.append({"loai": loai, "noi": noi, "noi_dung": chu})  # noqa: E731, B023
        gk = khoa(p["giam_khao"])
        if gk in thay:
            them("cham_trung", f"giám khảo này đã có phiếu ở dòng {thay[gk]}")
        thay[gk] = p["dong"]
        if p["quan_he"]:
            continue
        for t, d in zip(tieu_chi, p["diem"], strict=True):
            if d is None:
                them("bo_trong", f"chưa có điểm cho {t['ten']}")
            elif not la_so(d):
                them("khong_phai_so", f"ô {t['ten']} ghi “{d}”, không phải số")
            elif not 0 <= d <= t["diem"]:
                them("vuot_khung", f"{t['ten']} ghi {d:g}, khung là 0 đến {t['diem']}")
        if all(map(la_so, p["diem"])) and la_so(p["tong_ghi"]) and abs(sum(p["diem"]) - p["tong_ghi"]) > 0.005:
            them("tong_sai", f"tổng đang ghi {p['tong_ghi']:g}, cộng lại là {sum(p['diem']):g}")
    # Khai quan hệ ở một dòng là không chấm hồ sơ này ở mọi dòng.
    n = len({khoa(p["giam_khao"]) for p in phieu} - {khoa(p["giam_khao"]) for p in phieu if p["quan_he"]})
    if n < cau_hinh["so_giam_khao_toi_thieu"]:
        loi.append({"loai": "thieu_giam_khao", "noi": "cả bảng", "noi_dung": f"có {n} giám khảo chấm được, cần ít nhất {cau_hinh['so_giam_khao_toi_thieu']}"})
    return loi


def gop(phieu, tieu_chi, cau_hinh):
    """Gọi sau khi soat_phieu không còn lỗi. Giám khảo có quan hệ với đội không được tính."""
    dung = [p for p in phieu if not p["quan_he"]]
    ra = []
    for i, t in enumerate(tieu_chi):
        ds = [p["diem"][i] for p in dung]
        chenh = tron(Decimal(str(max(ds))) - Decimal(str(min(ds))))
        ra.append({"ten": t["ten"], "toi_da": t["diem"], "trung_binh": tron(_tb(ds)), "thap": min(ds), "cao": max(ds), "chenh": chenh,
                   "do_lech_chuan": round(stdev(ds), 2) if len(ds) >= 3 else None, "can_ban": Decimal(str(chenh)) * 100 > Decimal(str(cau_hinh["lech_tieu_chi_phan_tram"])) * Decimal(str(t["diem"])),
                   "nhan_xet": [p["nhan_xet"][i] for p in dung if p["nhan_xet"][i]]})
    tong = [sum(Decimal(str(d)) for d in p["diem"]) for p in dung]
    chenh = tron(max(tong) - min(tong))
    return {"so_giam_khao": len(dung), "co_quan_he": len(phieu) - len(dung), "tieu_chi": ra, "tong": tron(_tb(tong)), "tong_thap": tron(min(tong)), "tong_cao": tron(max(tong)),
            "chenh_tong": chenh, "can_ban_tong": chenh > cau_hinh["lech_tong"], "can_ban": chenh > cau_hinh["lech_tong"] or any(x["can_ban"] for x in ra),
            "thieu_nhan_xet": sum(not x for p in dung for x in p["nhan_xet"])}
