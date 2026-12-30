"""Chạy trọn một hồ sơ giả lập trên sổ mới, rồi ghi từng bước ra báo cáo: bước nào chạy thật, bước nào giả lập.

Chạy: python run_full_cycle.py [mã, mặc định B04] [--khong-ai]
Máy đọc tệp gốc, gọi AI thật (chỉ với hồ sơ giả lập trong mau/), kiểm và tìm lỗi thật. Mọi thao tác của người đều do "Người thử" làm thay.
Các bước đi đúng thứ tự của bản vẽ: duyệt bộ luật, nhánh 1, 2 và 3, 3 hỏi 1, người xem lỗi, 4, phân công, 5, hội đồng, 6, rồi báo cáo của dự án quay lại 1, 2, 3 và vào 7.
"""
import sys
import tempfile
import time
from pathlib import Path

DAY = Path(__file__).parent
GOC = DAY.parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import api  # noqa: E402
import recheck as hoi_lai  # noqa: E402
import intake as nhan  # noqa: E402
import build_sample_scores as tao_diem_thu  # noqa: E402
import build_sample_reports as tao_du_lieu  # noqa: E402
import build_sample_judges as tao_giam_khao  # noqa: E402
import letters as thu  # noqa: E402
import progress as tong  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402

NGUOI = "Người thử"


def _khong_ai(*_, **__):
    raise api.LoiAI("đã tắt AI cho lần chạy này")


def _ai_viet(viet, *a):
    """Trả (bản nháp, câu ghi vào báo cáo). AI hỏng thì bản theo mẫu vẫn dùng được, nên chạy tiếp."""
    try:
        n = viet(*a)
        n = (n.get("thu") or {}).get("ai") or n.get("tom_tat")
        return n, f"AI viết nháp ({n['mo_hinh']}), {len(n['ket_qua']['bo'])} câu không qua phần kiểm đã bị bỏ"
    except api.LoiSo as e:
        return None, str(e)


def chay(ma, thu_muc, ai=True):
    """Trả [(nhánh, cách chạy, kết quả)] và sổ đã dùng."""
    goi, goi_anh = (nhan.goi_gemini, nhan.doc_anh.goi_anh) if ai is True else (ai or _khong_ai, _khong_ai)
    so, buoc = tong.SoTheoDoi(thu_muc), []
    ghi = lambda ten, cach, chu: buoc.append((ten, cach, chu))  # noqa: E731
    tep = [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / ma).iterdir()) if p.suffix in api.DOC]
    so.duyet_luat(so.luat()["bam"], NGUOI)
    ghi("Mở vòng", "thật, người duyệt giả lập", f"bộ luật {sum(len(n['dong']) for n in so.luat()['nhom'])} dòng đã duyệt, từ đây không đổi")
    pb = nhan.ho_so(so, ma, tep)["phien_ban"]
    nhan.chay(so, 1, ma, pb, goi=goi, goi_anh=goi_anh)
    lan, bc = so.doc_bang_chung(ma, pb)
    ghi("1 Thu nhận", "thật" if lan["mo_hinh"] and not lan["loi"] else "thật, không có AI", f"{len(tep)} tệp, {len(bc)} dòng bằng chứng" + (f", AI {lan['mo_hinh']}" if lan["mo_hinh"] else "") + (f". {lan['loi']}" if lan["loi"] else ""))
    for n, ten in ((2, "2 Kiểm tra"), (3, "3 Tìm lỗi")):
        nhan.chay(so, n, ma, pb)
        ghi(ten, "thật", f"{sum(p['nhanh'] == n for p in so.phieu(ma)['phat_hien'])} phát hiện")
    hoi = hoi_lai.hoi(so, ma, pb, goi)
    ghi("3 hỏi 1", "không có AI" if hoi["loi"] else "thật", hoi["loi"] or f"đọc lại trang gốc: {hoi['da_ro']} số đã rõ nói về điều gì, {hoi['chua_ro']} số để người xem")
    h = so.ho_so(ma)
    quyet_dat(so, ma)
    ghi("Người xem lỗi", "giả lập người bấm", f"{len(h['canh_bao'])} cảnh báo đều đánh dấu Hỏi đội, quyết Đạt để chạy thử")
    nhap, chu = _ai_viet(so.viet_tom_tat, ma, NGUOI, goi)
    b = so.bo(ma)
    so.duyet_bo(ma, pb, b["bam"], NGUOI)
    ghi("4 Chuẩn bị", "thật, người duyệt giả lập", f"bản 1 trang và bộ chấm đã đối chiếu với sổ. Tóm tắt {len(nhap['ket_qua']['cau']) if nhap else 0} câu. {chu}")
    p = tao_giam_khao.giao_thu(so, ma, NGUOI)
    ghi("Phân công", "kiểm tra thật trên danh sách giả lập", f"{sum(bool(x['lien_quan']) for x in p['giam_khao'])}/{len(p['giam_khao'])} giám khảo có thể liên quan tới đội, đã giao {len(p['giao']['ds'])} người khác")
    so.nap_bang(f"bang-cham-thu-{ma}.xlsx", tao_diem_thu.tao({ma: tao_diem_thu.phieu(ma)}), NGUOI, True)
    d = so.diem(ma)
    ghi("5 Gộp điểm", "tính thật trên điểm giả lập", f"{d['ket_qua']['tong']:g}/100, {'cần hội đồng bàn' if d['ket_qua']['can_ban'] else 'không lệch quá mức'}" if d["ket_qua"] else f"dừng, {len(d['loi'])} lỗi")
    t = so.ghi_hoi_dong(ma, pb, "duoc_chon", "Chủ tịch hội đồng thử", "Quyết định giả lập để chạy thử", NGUOI)
    ghi("Hội đồng", "giả lập", f"{t['hoi_dong']['nguoi']} ghi Được chọn, có lý do, đánh dấu dữ liệu thử")
    _, chu = _ai_viet(so.viet_thu, ma, NGUOI, goi)
    t = so.thong_bao(ma)
    may = t["thu"]["may"]
    t = so.duyet_thu(ma, t["hoi_dong"]["id"], may, may, NGUOI, da_doc=thu.cac_cau(may))   # giả lập người duyệt đã đọc lại từng câu
    so.sua_viec(next(v["id"] for v in t["viec"] if v["ma_viec"] == "gui_thu"), NGUOI, xong=True)
    ghi("6 Thông báo", "soạn và soát thật, người duyệt giả lập, không gửi", f"thư {len(may.split())} chữ đã duyệt, {len(t['viec'])} việc có người phụ trách và hạn. Việc gửi thư được đánh dấu xong để chạy thử, không có thư nào được gửi. {chu}")
    b = nhan.bao_cao(so, ma, tao_du_lieu.KY[ma], tao_du_lieu.co_san(ma), NGUOI, tao_du_lieu.NGAY_XET.isoformat(), True)
    nhan.ca_ba(so, b["ho_so"], b["phien_ban"], b["khuon"], goi, goi_anh)
    h = so.ho_so(b["ho_so"])
    for x in h["canh_bao"]:
        so.danh_gia(h["ho_so"], h["phien_ban"], x["id"], "hoi_doi", NGUOI)
    so.quyet(h["ho_so"], h["phien_ban"], NGUOI, "bao_cao_sau_xet_chon", "Báo cáo giả lập để chạy thử")
    ghi("Báo cáo quay lại nhánh 1, 2, 3", "đọc và kiểm thật trên dữ liệu giả", f"{h['ho_so']}: {len(h['tep'])} tệp, {len(h['canh_bao'])} cảnh báo, người xem lỗi giả lập cho qua")
    try:
        chu = f"AI đọc báo cáo ({so.ai_doc_bao_cao(ma, NGUOI, goi)['ket_qua']['ai']['mo_hinh']})"
    except api.LoiSo as e:
        chu = str(e)
    k = so.theo_doi(ma)["ket_qua"]
    ghi("7 Theo dõi", "tính thật trên dữ liệu giả", chu.rstrip(".") + f". {sum(x['muc'] == 'can_xu_ly' for x in k['canh_bao'])} cảnh báo cần xử lý, {sum(x['muc'] == 'luu_y' for x in k['canh_bao'])} lưu ý, đều có nguồn" if all(x["nguon"] for x in k["canh_bao"]) else "có cảnh báo thiếu nguồn")
    x = tong.mot(so, ma)
    ghi("Màn hình tổng", "thật", f"{x['ai']}: {x['viec']}")
    return buoc, so


def bang(buoc):
    return "\n".join(["| Bước | Cách chạy | Kết quả |", "|---|---|---|", *(f"| {a} | {b} | {c} |" for a, b, c in buoc)])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ma = next((x for x in sys.argv[1:] if not x.startswith("-")), "B04")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tam:
        t = time.time()
        buoc, _ = chay(ma, Path(tam) / "so", "--khong-ai" not in sys.argv)
    chu = f"# Chạy trọn hồ sơ {ma}\n\nHồ sơ giả lập, sổ mới, chạy lúc {time.strftime('%H:%M %d/%m/%Y')}, hết {time.time() - t:.0f} giây.\n\n{bang(buoc)}\n"
    (DAY / f"chay-tron-{ma}.md").write_bytes(chu.encode())
    print(chu)
