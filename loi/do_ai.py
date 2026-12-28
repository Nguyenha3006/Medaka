"""Chạy AI thật trên 10 hồ sơ GIẢ LẬP rồi chấm theo mau/dap_an_nhanh1.py. Chỉ gửi dữ liệu bịa.

python do_ai.py ho-so N [mô hình]     lần chạy thứ N; lưu từng hồ sơ vào ket-qua/, chạy lại thì làm tiếp phần còn thiếu
python do_ai.py cau-la [mô hình]      12 câu lạ, được dùng để chỉnh lời dặn
python do_ai.py cau-moi [mô hình]     câu mới, chỉ chạy khi đã chốt lời dặn
"""
import hashlib
import json
import sys
import time
from functools import partial
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ai_doc
from ai_doc import CAN_XEM, KHONG_THAY, KHOP, LoiAI, _chuan, _nguyen_van, cho_so, doc_env, goi_gemini, nap_truong, tach_trang, trich_truong
from do import MAU, TEN_MOI, do, nap_mau
from kiem import soat

sys.path.insert(0, str(MAU))
from dap_an_nhanh1 import CAU_MOI, DAP_AN, TEN  # noqa: E402

RA = Path(__file__).with_name("ket-qua")
KIEU = {t["ten"]: t["kieu"] for t in nap_truong()}
DAP_AN = [(h, TEN_MOI.get(t, t), *con) for h, t, *con in DAP_AN]
KHONG_CHAM = ("project_name", "danh_sach_thanh_vien")  # tên dự án chấm riêng; đáp án cũ không có danh sách tên


def _gia_tri(gt, truong):
    return ("" if str(gt).startswith("VND") else "HKD ") * (KIEU[truong] == "tien") + str(gt) if gt is not None else None


def cham(kq, hs):
    """Chấm một lần chạy. Mỗi mục đúng khi trùng cả trường, giá trị, tệp và trang."""
    dap = {(h, t, _gia_tri(g, t), p, n) for h, t, g, p, n in DAP_AN}
    tim = {(m["ho_so_id"], m["truong"], str(m["gia_tri"]), m["tep"], m["trang"]): m["trang_thai"]
           for m in kq if m["trang_thai"] != KHONG_THAY and m["truong"] not in KHONG_CHAM}
    chu = {(h["ma"], t["tep"], t["trang"]): t["chu"] for h in hs for t in tach_trang(h["dong"])}
    khop = [m for m in kq if m["trang_thai"] == KHOP]
    trong = {(h, t) for h in TEN for t in KIEU if t not in KHONG_CHAM} - {(d[0], d[1]) for d in dap}
    return {"dung": len(dap & set(tim)), "tong": len(dap), "sot": sorted(dap - set(tim)), "ngoai_dap_an": sorted((*k, tim[k]) for k in set(tim) - dap),
            "dung_nhung_can_xem": sorted(k for k in dap & set(tim) if tim[k] == CAN_XEM),
            "ten": sum(any(m["ho_so_id"] == h and m["truong"] == "project_name" and m["gia_tri"] == t for m in kq) for h, t in TEN.items()),
            "trong_dung": len(trong & {(m["ho_so_id"], m["truong"]) for m in kq if m["trang_thai"] == KHONG_THAY}), "trong_tong": len(trong),
            "khop_co_that": sum(_nguyen_van(m["trich_nguyen_van"], chu[m["ho_so_id"], m["tep"], m["trang"]]) for m in khop), "khop_tong": len(khop)}


def chay_lan(hs, n, mo_hinh):
    t = time.time()
    # Đổi mã, lời dặn hay danh sách trường thì sang thư mục mới, không trộn kết quả cũ.
    ban = hashlib.sha256(Path(ai_doc.__file__).read_bytes() + ai_doc.CAU_HINH.read_bytes()).hexdigest()[:6]
    thu_muc = RA / f"{mo_hinh}-{ban}-lan-{n}"
    thu_muc.mkdir(parents=True, exist_ok=True)

    def mot(h):
        p = thu_muc / f"{h['ma']}.json"
        if not p.exists():
            kq = trich_truong(h["ma"], h["dong"], partial(goi_gemini, mo_hinh=mo_hinh))
            p.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
            print("xong", h["ma"], f"{time.time() - t:.0f}s", flush=True)
        return json.loads(p.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as ex:
        kq = [m for ds in ex.map(mot, hs) for m in ds]
    print(thu_muc.name)
    c = cham(kq, hs)
    print(f"\nLần {n} ({time.time() - t:.0f} giây): đúng {c['dung']}/{c['tong']} | tên dự án {c['ten']}/10 | ô trống đúng {c['trong_dung']}/{c['trong_tong']}"
          f" | câu trích 'khop' có thật {c['khop_co_that']}/{c['khop_tong']}")
    for k in ("sot", "ngoai_dap_an", "dung_nhung_can_xem"):
        print("  " + k + ":", *(c[k] or ["không có"]), sep="\n     " if c[k] else " ")
    dap, luat, *_ = do()
    ra = {(ma, p["loai"], p["chi_tieu"]) for ma, h in soat([{**h, "so": cho_so([m for m in kq if m["ho_so_id"] == h["ma"]], h["dong"])} for h in hs]).items()
          for p in h["phat_hien"]}
    print(f"  Lỗi cài sẵn: chỉ luật {len(dap & luat)}/20, luật + AI {len(dap & ra)}/20 | sót {sorted(dap - ra)} | báo thêm so với chỉ luật {sorted(ra - dap - luat)}")


def cau(ds, mo_hinh):
    """Mỗi câu là một trang của cùng một tệp, để chỉ tốn một lượt gọi."""
    dong = [{"tep": "cau.pdf", "vi_tri": f"trang {i}", "chu": c, "co": None} for i, (c, _, _) in enumerate(ds, 1)]
    kq = trich_truong("cau", dong, partial(goi_gemini, mo_hinh=mo_hinh))
    hang = []
    ds = [(c, TEN_MOI.get(t, t), g) for c, t, g in ds]
    for i, (c, t, g) in enumerate(ds, 1):
        ra = [(m["truong"], str(m["gia_tri"]), m["trang_thai"]) for m in kq if m["trang"] == i]
        can = [] if g is None else [(t, str(_chuan(_gia_tri(g, t), KIEU[t])))]
        hang.append(([r[:2] for r in ra] == can, c, can or KHONG_THAY, ra or KHONG_THAY))
    print(f"\n{mo_hinh}: đúng {sum(h[0] for h in hang)}/{len(hang)}")
    for ok, *h in hang:
        print("  ", "ĐÚNG" if ok else "SAI ", "|", h[0], "| cần", h[1], "| ra", h[2])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    viec, *con = sys.argv[1:] or ["ho-so", "1"]
    n = int(con.pop(0)) if viec == "ho-so" and con else 1
    mo_hinh = con[0] if con else doc_env()["MEDAKA_MO_HINH"]
    try:
        if viec == "ho-so":
            chay_lan(nap_mau(), n, mo_hinh)
        elif viec == "cau-moi":
            cau(CAU_MOI, mo_hinh)
        else:
            cau([(c["cau"], c["chi_tieu"], c["gia_tri"]) for c in json.loads((MAU / "cau-la.json").read_text(encoding="utf-8"))], mo_hinh)
    except LoiAI as e:
        sys.exit(f"DỪNG: {e}")
