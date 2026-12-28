"""Đo trên hồ sơ giả lập và tập câu lạ. Chạy: python do.py"""
import json
import sys
from pathlib import Path

from doc_tep import doc_tep
from kiem import soat
from so import trich

MAU = Path(__file__).parents[1] / "mau"
TEN_MOI = {"team_size": "so_thanh_vien"}  # đáp án cũ giữ nguyên tên cũ


def dap_an_loi(p=MAU / "dap-an.json"):
    return {(x["ho_so"], x["loai"], TEN_MOI.get(x["chi_tieu"], x["chi_tieu"])) for x in json.loads(p.read_text(encoding="utf-8"))["loi"]}


def nap_mau():
    return [{"ma": d.name, "dong": [x for p in sorted(d.iterdir()) for x in doc_tep(p)]}
            for d in sorted((MAU / "ho-so").iterdir())]


def do():
    dap = dap_an_loi()
    ra = {(ma, p["loai"], p["chi_tieu"]) for ma, h in soat(nap_mau()).items() for p in h["phat_hien"]}
    cau = json.loads((MAU / "cau-la.json").read_text(encoding="utf-8"))
    dung = [c for c in cau if any((m["chi_tieu"], m["gia_tri"]) == (TEN_MOI.get(c["chi_tieu"], c["chi_tieu"]), c["gia_tri"])
            for m in trich([{"tep": "x", "vi_tri": "y", "chu": c["cau"], "co": None}]))]
    return dap, ra, cau, dung


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dap, ra, cau, dung = do()
    print(f"Lỗi cài sẵn tìm được: {len(dap & ra)}/{len(dap)}")
    print("Bỏ sót:", sorted(dap - ra))
    print("Ngoài đáp án:", sorted(ra - dap))
    print(f"Câu lạ đọc đúng: {len(dung)}/{len(cau)}")
    for c in cau:
        if c not in dung:
            print("  chưa đọc được:", c["cau"])
