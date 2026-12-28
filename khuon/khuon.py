"""Khuôn quy trình nhiều tầng của Medaka: nền -> chương trình -> khách hàng.

Chạy: python khuon.py            (so HKUST, CUHK và soát thể lệ Hong Kong AI Agents Challenge)
Chưa đọc tệp hồ sơ và chưa gọi AI. Hồ sơ mẫu là dữ liệu giả lập đã có cấu trúc.
"""
import json
import operator
import sys
from collections import Counter
from pathlib import Path

THU_MUC = Path(__file__).parent
PHEP = {"<=": operator.le, ">=": operator.ge, "<": operator.lt, ">": operator.gt,
        "==": operator.eq, "!=": operator.ne}


class LoiKhuon(ValueError):
    pass


def doc(ma):
    return json.loads((THU_MUC / f"{ma}.json").read_text(encoding="utf-8"))


def _noi_long(cha, con):
    """True nếu tầng con làm quy tắc của tầng cha lỏng hơn hoặc đổi nghĩa."""
    if any(cha.get(k) != con.get(k) for k in ("truong", "so_sanh", "tru_khi")):
        return True
    if cha["so_sanh"] in ("<=", "<"):
        return con["gia_tri"] > cha["gia_tri"]
    if cha["so_sanh"] in (">=", ">"):
        return con["gia_tri"] < cha["gia_tri"]
    return con["gia_tri"] != cha["gia_tri"]


def gop(cac_tang):
    """Gộp từ tầng nền tới tầng khách hàng. Tầng con chỉ được siết, không được nới."""
    kq = {"cai_dat": {}, "dieu_kien": {}, "tieu_chi": [], "moc": [], "cau_hoi": {}, "khoa": set(),
          "phan_bat_buoc": {}, "slide_khac": [], "nhan_video": []}
    for tang in cac_tang:
        for khoa, muc in tang.get("cai_dat", {}).items():
            if khoa in kq["khoa"]:
                raise LoiKhuon(f"{tang['id']}: không được đổi '{khoa}', đã khóa ở tầng nền")
            if not muc.get("nguon"):
                raise LoiKhuon(f"{tang['id']}: cài đặt '{khoa}' thiếu nguồn")
            kq["cai_dat"][khoa] = {**muc, "tang": tang["id"]}
        for qt in tang.get("dieu_kien", []):
            if not qt.get("nguon"):
                raise LoiKhuon(f"{tang['id']}: điều kiện '{qt['id']}' thiếu nguồn")
            cha = kq["dieu_kien"].get(qt["id"])
            if cha and _noi_long(cha, qt):
                raise LoiKhuon(f"{tang['id']}: '{qt['id']}' nới lỏng hoặc đổi nghĩa quy tắc ở {cha['nguon']}")
            kq["dieu_kien"][qt["id"]] = {**qt, "tang": tang["id"]}
        for p in tang.get("phan_bat_buoc", []):
            if not p.get("nguon"):
                raise LoiKhuon(f"{tang['id']}: phần bắt buộc '{p['id']}' thiếu nguồn")
            cu = kq["phan_bat_buoc"].get(p["id"], {})  # tầng con thêm được phần và cách gọi, không bỏ được phần của tầng cha
            kq["phan_bat_buoc"][p["id"]] = {**cu, **p, "cach_goi": [*cu.get("cach_goi", []), *p["cach_goi"]]}
        for khoa in ("slide_khac", "nhan_video"):
            kq[khoa] = [*kq[khoa], *tang.get(khoa, [])]
        if tang.get("tieu_chi"):
            tong = sum(t["diem"] for t in tang["tieu_chi"])
            if tong != 100:
                raise LoiKhuon(f"{tang['id']}: tổng trọng số là {tong}, không phải 100")
            kq["tieu_chi"] = tang["tieu_chi"]
        kq["moc"] = tang.get("moc") or kq["moc"]
        kq["cau_hoi"].update(tang.get("cau_hoi", {}))
        kq["khoa"].update(tang.get("khoa", []))
    kq["ten"] = cac_tang[-1]["ten"]
    return kq


def nap(ma):
    chuoi, da_qua = [], set()
    while ma:
        if ma in da_qua:
            raise LoiKhuon(f"kế thừa vòng tròn ở '{ma}'")
        da_qua.add(ma)
        chuoi.insert(0, doc(ma))
        ma = chuoi[0].get("ke_thua")
    return gop(chuoi)


def cau_hoi_can_hoi(khuon):
    """Điều thể lệ không nói thì hỏi khách hàng, không tự đoán."""
    return [cau for khoa, cau in khuon["cau_hoi"].items() if khoa not in khuon["cai_dat"]]


def soat_moc(khuon):
    """Các mốc được liệt kê theo thứ tự quy trình; ngày phải tăng dần."""
    moc = khuon["moc"]
    return [(a, b) for a, b in zip(moc, moc[1:]) if a["ngay"] > b["ngay"]]


def xet(khuon, ho_so_list):
    """Trả về {tên hồ sơ: [(trạng thái, quy tắc)]}. Không bao giờ tự loại hồ sơ."""
    dem = Counter(h.get("nguoi_phu_trach") for h in ho_so_list)
    kq = {}
    for h in ho_so_list:
        kq[h["ten"]] = []
        for qt in khuon["dieu_kien"].values():
            tru = qt.get("tru_khi")
            if tru:
                gt_tru = h.get(tru["truong"])
                if gt_tru is not None and PHEP[tru["so_sanh"]](gt_tru, tru["gia_tri"]):
                    kq[h["ten"]].append(("miễn", qt))
                    continue
            gt = h.get(qt["truong"])
            if gt is None:
                tt = "hỏi lại"
            elif qt["so_sanh"] == "duy_nhat":
                tt = "đạt" if dem[gt] == 1 else "người quyết"
            else:
                tt = "đạt" if PHEP[qt["so_sanh"]](gt, qt["gia_tri"]) else "người quyết"
            kq[h["ten"]].append((tt, qt))
    return kq


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ho_so = doc("ho-so-gia-lap")
    for ma in ("hkust", "cuhk"):
        k = nap(ma)
        print(f"\n=== {k['ten']}")
        print("Trọng số:", ", ".join(f"{t['ten']} {t['diem']}" for t in k["tieu_chi"]))
        for ten, ds in xet(k, ho_so).items():
            can = [(tt, qt) for tt, qt in ds if tt in ("người quyết", "hỏi lại")]
            print(f"  {ten}: " + ("đủ điều kiện" if not can else ""))
            for tt, qt in can:
                print(f"     [{tt}] {qt['noi_dung']}  ({qt['nguon']})")
        print("  Cần hỏi khách hàng:", len(cau_hoi_can_hoi(k)))
        for c in cau_hoi_can_hoi(k):
            print("     -", c)
    k = nap("hk-agents")
    print(f"\n=== {k['ten']}: soát thể lệ")
    for a, b in soat_moc(k):
        print(f"  [cần làm rõ] '{b['ten']}' ({b['ngay']}) đứng trước '{a['ten']}' ({a['ngay']})")
        print(f"     {a['nguon']} / {b['nguon']}")
    print("  Cần hỏi khách hàng:", len(cau_hoi_can_hoi(k)))


if __name__ == "__main__":
    main()
