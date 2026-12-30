"""Mỗi hồ sơ đang ở bước nào, ai cần làm gì. Chỉ đọc sổ, không ghi và không quyết thay ai."""
import sys
from datetime import date
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402,F401

BUOC = ("nhan", "kiem", "tim_loi", "xem_loi", "chuan_bi", "phan_cong", "diem", "hoi_dong", "khong_dat", "thu", "theo_doi")
COT = tuple(b for b in BUOC if b != "khong_dat")   # trên màn hình tổng, hai bước quyết định đứng chung một cột
VONG_CHAM = ["chuan_bi", "phan_cong", "diem", "hoi_dong"]
DUNG_SOM = ("khong_dat", "qua_han", "khong_dat_hoac_qua_han")


def _o(buoc, ai, viec, trang, **k):
    return {"buoc": buoc, "ai": ai, "viec": viec, "trang": trang, "bo_qua": ["khong_dat"], "han": None, "xong": False, **k}


def _may(so, ma, bo_qua):
    p = so.phieu(ma)
    n = min(p["chua_chay"] + p["can_chay_lai"])
    return _o(BUOC[n - 1], "Medaka", f"Chạy nhánh {n}. Nếu đứng lâu ở đây thì chạy lại nhánh này", "/", bo_qua=bo_qua)


def _xem_loi(so, ma, h, bo_qua):
    """Từ lúc máy kiểm tới lúc người xem lỗi chọn hướng. Hồ sơ dự thi và báo cáo sau xét chọn đi chung đoạn này."""
    tt, o = h["trang_thai"], lambda ai, viec, **k: _o("xem_loi", ai, viec, "/", bo_qua=bo_qua, **k)
    if tt == "may_chua_xong":
        return _may(so, ma, bo_qua)
    if tt in ("chua_xem", "dang_xem"):
        return o("Người xem lỗi", f"Xem {len(h['canh_bao']) - h['da_xem']} cảnh báo còn lại rồi quyết" if h["canh_bao"] else "Xem hồ sơ rồi quyết")
    if tt in ("cho_quyet", "can_quyet_lai"):
        return o("Người xem lỗi", "Có thay đổi sau quyết định, quyết lại" if tt == "can_quyet_lai" else "Đã xem hết cảnh báo, chọn hướng xử lý")
    if tt == "yeu_cau_bo_sung":
        b = h["bo_sung"]
        if b["tre"]:
            return o("Người xem lỗi", "Đội chưa nộp bổ sung và đã quá hạn. Chọn lại hướng xử lý", han=b["han"])
        return o("Đội dự án" if h["du_an"] else "Đội dự thi", f"Nộp bổ sung lần {b['da_dung'] + 1}/{b['toi_da']}. Người xem lỗi gửi thư đã duyệt nếu chưa gửi", han=b["han"])
    return None


def _bao_cao(so, ma, h):
    bo_qua = [*VONG_CHAM, "khong_dat", "thu"]
    return _xem_loi(so, ma, h, bo_qua) or _o("theo_doi", "", f"Đã đưa vào phần theo dõi của {h['du_an']['ma']}", "/quy-trinh", bo_qua=bo_qua, xong=True)


def _dang_o(so, ma, h):
    if h["du_an"]:
        return _bao_cao(so, ma, h)
    if x := _xem_loi(so, ma, h, ["khong_dat"]):
        return x
    dung_som = h["trang_thai"] in DUNG_SOM
    bo_qua = list(VONG_CHAM) if dung_som else ["khong_dat"]
    o = lambda buoc, ai, viec, **k: _o(buoc, ai, viec, "/quy-trinh", **{"bo_qua": bo_qua, **k})  # noqa: E731
    if not dung_som:
        b = so.bo(ma)
        if b["trang_thai"] != "da_duyet":
            return o("chuan_bi", "Ban tổ chức", "Đọc và duyệt bộ tài liệu cho giám khảo" if b["trang_thai"] == "cho_duyet" else "Nội dung đã đổi, duyệt lại bộ tài liệu")
        p = so.phan_cong(ma)
        if p["trang_thai"] != "da_phan_cong":
            return o("phan_cong", "Ban tổ chức", f"Phân công ít nhất {p['toi_thieu']} giám khảo" if p["trang_thai"] == "cho_phan_cong" else "Phân công lại: " + "; ".join(p["doi"]))
        d = so.diem(ma)
        if (not d or d["trang_thai"] in ("cham_ban_cu", "giao_doi")) and (n := so.tien_do_phieu(ma))["da_nop"]:
            return o("diem", "Giám khảo", f"Chấm trên màn hình, đã có {n['da_nop']}/{n['tong']} phiếu. Đủ phiếu thì máy tự gộp")
        if not d or d["trang_thai"] in ("cham_ban_cu", "giao_doi"):
            return o("diem", "Giám khảo", "Chấm theo bộ tài liệu đã duyệt, ngay trên màn hình hoặc bằng bảng Excel" if not d else "Bộ tài liệu đã đổi sau khi chấm, cần chấm lại" if d["trang_thai"] == "cham_ban_cu" else "Phân công đã đổi sau khi chấm, cần nạp bảng điểm của những người đang được giao")
        if d["trang_thai"] == "bang_co_loi":
            return o("diem", "Ban tổ chức", f"Sửa {len(d['loi'])} lỗi trong bảng điểm rồi nạp lại")
    t = so.thong_bao(ma)
    if not t["thu"]:   # chưa có quyết định, hoặc quyết định cũ dựa trên điểm đã đổi
        if dung_som:
            return o("khong_dat", "Người quyết", "Xác nhận hồ sơ dừng ở đây, ghi lý do và phản hồi gửi đội")
        return o("hoi_dong", "Hội đồng", "Bàn các tiêu chí lệch nhiều rồi quyết định" if so.diem(ma)["trang_thai"] == "can_ban" else "Quyết định dựa trên điểm gộp")
    phu_trach = t["hoi_dong"]["nguoi_phu_trach"]
    if not t["thu"]["duyet"]:
        return o("thu", phu_trach, "Đọc, sửa và duyệt thư báo kết quả")
    gui = next(v for v in t["viec"] if v["ma_viec"] == "gui_thu")
    if not gui["xong"]:
        return o("thu", gui["nguoi_phu_trach"], "Gửi thư đã duyệt từ hộp thư của mình rồi đánh dấu đã xong", han=gui["han"])
    if t["hoi_dong"]["ket_qua"] == "duoc_chon":
        d, lich = so.theo_doi(ma), so.lich(ma)
        if cho := next((b for b in d["cac_bao_cao"] if b["trang_thai"] != "bao_cao_sau_xet_chon"), None):
            return o("theo_doi", "Người xem lỗi", f"Xem báo cáo {cho['ma']} ({cho['ky']})")
        if lich["viec"]:   # lịch đã duyệt nói rõ việc gì tới hạn trước
            v = lich["viec"][0]
            return o("theo_doi", v["ai"], v["noi_dung"], han=v["han"])
        if not d["ket_qua"] and (k := next((k for k in lich["ky"] if k["trang_thai"] == "chua_toi"), None)):
            return o("theo_doi", "Đội dự án", f"Chuẩn bị {k['ten']}", han=k["han"])
        if not d["ket_qua"]:
            v = next((v for v in t["viec"] if v["ma_viec"] == "mo_theo_doi"), None)
            return o("theo_doi", v["nguoi_phu_trach"] if v else phu_trach, "Nhận báo cáo và chứng từ đầu tiên của dự án", han=v and v["han"])
        n, cho = sum(x["muc"] == "can_xu_ly" for x in d["ket_qua"]["canh_bao"]), 0 if lich["lich"] else len(d["ket_qua"]["cho_quyet"])   # có lịch thì đợt tiền theo sổ của quỹ, không theo bảng đội gửi
        viec = " và ".join(filter(None, [f"xử lý {n} cảnh báo" if n else "", f"quyết {cho} đợt giải ngân" if cho else ""]))
        return o("theo_doi", phu_trach, viec[:1].upper() + viec[1:] if viec else "Theo dõi tới báo cáo kỳ sau")
    if con := [v for v in t["viec"] if not v["xong"]]:
        return o("thu", con[0]["nguoi_phu_trach"], con[0]["noi_dung"], bo_qua=[*bo_qua, "theo_doi"], han=con[0]["han"])
    return o("thu", "", "Không còn việc", bo_qua=[*bo_qua, "theo_doi"], xong=True)


def mot(so, ma):
    with so._mo():
        h = so.ho_so(ma)
        x = _dang_o(so, ma, h)
        cot = "hoi_dong" if x["buoc"] == "khong_dat" else x["buoc"]
        i, bo_qua = COT.index(cot), set(x["bo_qua"]) - ({"hoi_dong"} if "khong_dat" not in x["bo_qua"] else set())
        x["tien_do"] = ["bo_qua" if b in bo_qua else "xong" if j < i or x["xong"] else "dang" if j == i else "chua" for j, b in enumerate(COT)]
        x["tre"] = bool(x["han"] and x["han"] < date.today().isoformat())
        return {"ho_so": ma, "ten": h["ten"], "phien_ban": h["phien_ban"], "trang_thai": h["trang_thai"], "du_an": h["du_an"] and h["du_an"]["ma"], **x}


def tat_ca(so):
    with so._mo() as c:
        return [mot(so, r["ho_so"]) for r in so._chay(c, "SELECT DISTINCT ho_so FROM tep ORDER BY ho_so")]


DI = ("tiep", "cho", "dung_som", "dung", "bo_sung", "bao_cao")  # n8n rẽ theo số thứ tự này


def qua_buoc(so, ma, buoc, phien_ban=None):
    """Cho n8n hỏi: bước này đã xong chưa, đi đâu tiếp. n8n không tự ghi quyết định nào.
    tiep: sang bước sau. cho: người chưa làm xong. dung: luồng này kết thúc.
    Bốn hướng của người xem lỗi: tiep (Đạt), bo_sung (chờ đội nộp lại), dung_som (Không đạt hoặc quá hạn), bao_cao (sang nhánh 7)."""
    with so._mo():
        x = mot(so, ma)
        kq, tt, viec = (so.hoi_dong(ma) or {}).get("ket_qua"), x["trang_thai"], x["viec"]
        qua = buoc in x["bo_qua"] or x["xong"] or BUOC.index(x["buoc"]) > BUOC.index(buoc)
        if phien_ban and phien_ban != x["phien_ban"]:
            di, viec = "dung", f"Đội đã nộp phiên bản {x['phien_ban']}, luồng của phiên bản {phien_ban} dừng ở đây"
        elif buoc == "xem_loi" and tt == "yeu_cau_bo_sung":
            di = "bo_sung"
        elif buoc == "xem_loi" and tt == "bao_cao_sau_xet_chon":
            di = "bao_cao"
        elif x["xong"]:
            di = "dung"
        elif not qua:
            di = "cho"
        else:
            di = "dung_som" if buoc == "xem_loi" and tt in DUNG_SOM else "tiep"
        return {"ho_so": ma, "phien_ban": x["phien_ban"], "di": di, "re": DI.index(di), "dang_o": x["buoc"], "trang_thai": tt, "ket_qua": kq, "ai": x["ai"], "viec": viec, "han": x["han"], "trang": x["trang"]}
