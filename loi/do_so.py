"""Đo trọn đường: nộp 10 hồ sơ GIẢ LẬP vào sổ, chạy nhánh 1, 2, 3 bằng AI thật, đếm lỗi bắt được và mục báo ngoài đáp án.

python do_so.py            sổ của lần đo nằm ở ket-qua/so-<giờ>/ (không đưa lên git)
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import nhanh
from do import MAU, dap_an_loi
from doc_tep import doc_tep
from so_cai import SoCai


def cham(so, ho_so):
    """Trả (đáp án, {phát hiện: nội dung})."""
    return dap_an_loi(), {(ma, p["loai"], p["chi_tieu"]): p for ma in ho_so for p in so.phieu(ma)["phat_hien"]}


def main():
    t = time.time()
    so = SoCai(Path(__file__).with_name("ket-qua") / f"so-{datetime.now():%Y%m%d-%H%M%S}")
    thu_muc = sorted((MAU / "ho-so").iterdir())
    for d in thu_muc:
        so.nop(d.name, [(p.name, p.read_bytes(), doc_tep(p)) for p in sorted(d.iterdir())])
    ho_so = [d.name for d in thu_muc]
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(lambda ma: nhanh.chay_1(so, ma, 1), ho_so):
            print("nhánh 1 xong", r["ho_so"], f"{time.time() - t:.0f}s", r["loi"] or "", flush=True)
    for ma in ho_so:
        nhanh.chay_2(so, ma, 1)
        nhanh.chay_3(so, ma, 1)
    dap, ra = cham(so, ho_so)
    hong = [ma for ma in ho_so if so.phieu(ma)["lan_chay"]["1"]["loi"]]
    lan = so.phieu(ho_so[0])["lan_chay"]["1"]
    print(f"\nMô hình {lan['mo_hinh']} | lời dặn {lan['ban_loi_dan']} | bộ luật {lan['ban_bo_luat']} | sổ {so.thu_muc.name}")
    print(f"AI hỏng: {hong or 'không hồ sơ nào'}")
    print(f"Lỗi cài sẵn bắt được: {len(dap & set(ra))}/{len(dap)} | sót: {sorted(dap - set(ra)) or 'không'}")
    print(f"Báo ngoài đáp án: {len(set(ra) - dap)}")
    for k in sorted(set(ra) - dap):
        print("  ", *k, "|", ra[k]["noi_dung"], "|", *(f"{n['ho_so'] or ''} {n['tep']} {n['vi_tri']}: {n['trich']!r};" if n["tep"] else "(không thấy trong tệp)" for n in ra[k]["nguon"]))
    print(f"Phát hiện không có nguồn: {sum(not p['nguon'] for p in ra.values())}/{len(ra)}")
    print("Mục AI chờ người xem:", sum(len(so.phieu(ma)["can_nguoi_xem"]) for ma in ho_so))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
