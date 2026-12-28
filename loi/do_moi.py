"""Đo trên dữ liệu mới, đúng một lần, với phiên bản đã khóa.

python do_moi.py khoa    ghi khoa-do.json: mã commit, lời dặn, bộ luật, mã băm từng tệp. Cây git phải sạch.
python do_moi.py chay    chạy AI thật. Từ chối nếu mã khác bản khóa, đáp án chưa commit, hoặc hồ sơ đã chạy xong.
python do_moi.py cham    chấm lại từ sổ, không gọi AI.

Chỉ hồ sơ mà AI chưa trả được gì vì lỗi mạng hay hạn mức mới được chạy lại, và lần hỏng vẫn còn trong sổ.
Quy ước chấm, chốt trước khi chạy:
- Trường: đúng khi trùng cả trường, giá trị, tệp và trang. Tên dự án chấm riêng, mỗi hồ sơ một lần.
- Lỗi: mau_thuan và can_hoi trên cùng một trường là cùng một chỗ sai; khác mức thì tính "bắt được, xếp nhầm mức".
- Mọi phát hiện còn lại là báo ngoài đáp án, kể cả khi biết trước nguyên nhân.
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import nhanh
from ai_doc import MO_HINH_MAC_DINH, doc_env
from doc_tep import doc_tep
from kiem import TRUONG
from so_cai import SoCai

LOI = Path(__file__).parent
GOC = LOI.parent
KHOA = LOI / "khoa-do.json"
MOI = GOC / "mau" / "moi"
RA = LOI / "ket-qua" / "so-moi"
KHUON = "hk-agents"


def _git(*a):
    return subprocess.run(["git", *a], cwd=GOC, capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def _hien_tai():
    tep = sorted([*LOI.glob("*.py"), *LOI.glob("*.sql"), LOI / "truong.json", *(GOC / "khuon").glob("*.json"), GOC / "khuon" / "khuon.py"])
    return {"mo_hinh": doc_env().get("MEDAKA_MO_HINH") or MO_HINH_MAC_DINH, "ban_loi_dan": nhanh.ban_loi_dan(), "khuon": KHUON, "ban_bo_luat": nhanh.ban_bo_luat(KHUON),
            "tep": {p.relative_to(GOC).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in tep}}


def khoa():
    if _git("status", "--porcelain"):
        sys.exit("DỪNG: còn thay đổi chưa commit")
    KHOA.write_bytes((json.dumps({"commit": _git("rev-parse", "HEAD"), **_hien_tai()}, ensure_ascii=False, indent=1) + "\n").encode())
    print(KHOA.read_text(encoding="utf-8"))


def chay():
    cu = json.loads(KHOA.read_text(encoding="utf-8"))
    commit = cu.pop("commit")
    if cu != _hien_tai():
        sys.exit("DỪNG: mã, lời dặn, bộ luật hoặc mô hình khác bản đã khóa")
    if _git("status", "--porcelain") or not _git("ls-files", "mau/moi/dap-an.json"):
        sys.exit("DỪNG: đáp án hoặc hồ sơ chưa commit")
    print("Bản khóa", commit[:7], "| đáp án", _git("log", "-1", "--format=%h %cI", "--", "mau/moi/dap-an.json"), flush=True)
    so, gio = SoCai(RA), {}
    for d in sorted((MOI / "ho-so").iterdir()):
        t = time.time()
        pb, _ = so.nop(d.name, [(p.name, p.read_bytes(), doc_tep(p)) for p in sorted(d.iterdir())])
        lan = so.phieu(d.name, pb)["lan_chay"]["1"]
        if lan and not lan["loi"]:
            print(d.name, "đã chạy, bỏ qua", flush=True)
            continue
        t1 = time.time()
        r = nhanh.chay_1(so, d.name, pb, KHUON)
        t2 = time.time()
        nhanh.chay_2(so, d.name, pb, KHUON)
        nhanh.chay_3(so, d.name, pb, KHUON)
        gio[d.name] = {"tach_chu": round(t1 - t, 1), "ai": round(t2 - t1, 1), "nhanh_2_3": round(time.time() - t2, 1), "tong": round(time.time() - t, 1)}
        print(d.name, gio[d.name], r["loi"] or "", flush=True)
    if gio:
        with open(RA / "thoi-gian.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(gio, ensure_ascii=False) + "\n")
    cham()


def cham_truong(so, dap, ho_so):
    """Trả (đúng, sót, thừa); mỗi mục là (hồ sơ, trường, giá trị, tệp, trang), thừa kèm trạng thái và câu trích."""
    dap = {(h, t, str(g), p, n) for h, t, g, p, n in dap}
    ra = {}
    for ma in ho_so:
        for m in so.doc_bang_chung(ma, so.phien_ban_moi_nhat(ma))[1]:
            if m["cach_doc"] == "AI" and m["trang_thai"] != "khong_thay" and m["truong"] != "project_name":
                ra[ma, m["truong"], m["gia_tri_goc"], m["tep"], m["trang"]] = (m["trang_thai"], m["trich"])
    return dap & set(ra), sorted(dap - set(ra), key=str), sorted(((*k, *ra[k]) for k in set(ra) - dap), key=str), sum(ra[k][0] == "khop" for k in dap & set(ra))


def cham_loi(so, dap, ho_so):
    """Trả (đúng loại, nhầm mức, sót, ngoài đáp án)."""
    gop = lambda k: (k[0], "so_lech" if k[1] in ("mau_thuan", "can_hoi") else k[1], k[2])  # noqa: E731
    dap, ra = {tuple(x) for x in dap}, {(ma, p["loai"], p["chi_tieu"]): p for ma in ho_so for p in so.phieu(ma)["phat_hien"]}
    dung = dap & set(ra)
    nham = {k for k in dap - dung if gop(k) in {gop(r) for r in ra}}
    ngoai = [(*k, ra[k]["noi_dung"]) for k in sorted(ra) if gop(k) not in {gop(d) for d in dap}]
    return dung, nham, sorted(dap - dung - nham), ngoai


def cham():
    so, dap = SoCai(RA), json.loads((MOI / "dap-an.json").read_text(encoding="utf-8"))
    ho_so = sorted(dap["ten"])
    dung, sot, thua, khop = cham_truong(so, dap["truong"], ho_so)
    print(f"\nTrường: đúng {len(dung)}/{len(dap['truong'])}, trong đó {khop} mục 'khop' | sót {len(sot)} | thừa {len(thua)}")
    for t in TRUONG:
        n = sum(x[1] == t for x in dap["truong"])
        if n:
            print(f"   {t}: {sum(x[1] == t for x in dung)}/{n}")
    print("Sót:", *(sot or ["không"]), sep="\n   ")
    print("Thừa:", *(thua or ["không"]), sep="\n   ")
    ten = {ma: {m["gia_tri"] for m in so.doc_bang_chung(ma, so.phien_ban_moi_nhat(ma))[1] if m["truong"] == "project_name"} for ma in ho_so}
    print("Tên dự án:", sum(dap["ten"][ma] in ten[ma] for ma in ho_so), "/", len(ho_so), ten)
    d, nham, sot, ngoai = cham_loi(so, dap["loi"], ho_so)
    print(f"\nLỗi cài sẵn: bắt được {len(d) + len(nham)}/{len(dap['loi'])}, đúng loại {len(d)}, nhầm mức {len(nham)}")
    print("Nhầm mức:", *(sorted(nham) or ["không"]), sep="\n   ")
    print("Sót:", *(sot or ["không"]), sep="\n   ")
    print(f"Báo ngoài đáp án: {len(ngoai)}", *ngoai, sep="\n   ")
    for ma in ho_so:
        print(f"{ma}: ngoài đáp án {sum(x[0] == ma for x in ngoai)}, AI chờ người xem {len(so.phieu(ma)['can_nguoi_xem'])}")
    p = RA / "thoi-gian.jsonl"
    print("Thời gian (giây):", p.read_text(encoding="utf-8") if p.exists() else "chưa có")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"khoa": khoa, "chay": chay, "cham": cham}[sys.argv[1]]()
