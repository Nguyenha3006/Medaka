"""Cửa nhận hồ sơ và báo cáo, và cách chạy nhánh 1, 2, 3. API cho n8n và màn hình cùng gọi tới đây.

Bộ luật chưa được người duyệt thì chưa nhận gì. Báo cáo sau xét chọn dùng bộ luật riêng, đi qua đúng ba nhánh của hồ sơ dự thi.
"""
import sys
from pathlib import Path

GOC = Path(__file__).parents[1]
sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402
import bang_tinh  # noqa: E402
import chu_an  # noqa: E402
import doc_anh  # noqa: E402
import doc_chac  # noqa: E402
import hoi_lai  # noqa: E402
import kenh  # noqa: E402
import link_video  # noqa: E402, F401  nhận link video nằm dưới tiêu đề
import nhanh  # noqa: E402
import api  # noqa: E402
from so_cai import LoiSo  # noqa: E402
from so_luat import BAO_CAO, KHUON, van_hanh  # noqa: E402
from goi_ai import goi_gemini  # noqa: E402


def _tach(tep):
    """[(tên, nội dung, các dòng)], đã gắn cờ mọi dòng có chữ mà người mở tệp không nhìn thấy, và ghi ô nào ở cột nào của bảng tính."""
    return [(ten, nd, bang_tinh.gan(ten, nd, chu_an.xet(ten, nd, dong))) for ten, nd, dong in api._tach(tep)]


def ho_so(so, ma, tep, khuon=KHUON, giu_tep_cu=False, qua="n8n", muc=None, kem=None):
    """tep: [(tên, nội dung)], nhận cả email, tệp nén, Word, ảnh và CSV. qua: màn hình, n8n hay hộp nhận; muc: mã của mục trong hộp nhận. giu_tep_cu: đội chỉ nộp các tệp bổ sung, tệp cũ khác tên được giữ lại. kem: điều máy ghi lúc tự nhận, như giờ tới và hạn."""
    ma = str(ma).strip()
    if not ma or len(ma) > 80 or any(x in ma for x in "/\\#?%"):
        raise LoiSo("Mã hồ sơ cần từ 1 đến 80 ký tự và không có các dấu / \\ # ? %.")
    so.can_luat()
    tep, chi_tiet = kenh.mo(so, tep)
    if giu_tep_cu:
        if not (pb := so.phien_ban_moi_nhat(ma)):
            raise LoiSo(f"Chưa có hồ sơ {ma} nên chưa có gì để bổ sung.")
        moi = {t for t, _ in tep}
        with so._mo() as c:
            tep = [*((t["ten"], (so.thu_muc / "tep" / t["bam"]).read_bytes()) for t in so._tep(c, ma, pb) if t["ten"] not in moi), *tep]
    pb, moi = so.nop(ma, _tach(tep))
    if moi or muc:
        so.ghi_nguon_nop(ma, pb, qua, {**chi_tiet, "muc": muc, **(kem or {})})
    return {"ho_so": ma, "phien_ban": pb, "moi": moi, "khuon": BAO_CAO if so.bao_cao(ma) else khuon, "bo_qua": chi_tiet["bo_qua"]}


def bao_cao(so, du_an, ky, tep, nguoi, ngay_xet, du_lieu_thu):
    so.can_luat()
    return so.nop_bao_cao(du_an, ky, _tach(kenh.mo(so, tep)[0]), nguoi, ngay_xet, du_lieu_thu)


def _con_dung(so, n, ma, phien_ban, khuon):
    """Lượt đã chạy trọn vẹn trên đúng bộ tệp và đúng bộ luật này. Nộp lại y hệt thì dùng luôn, để những gì người đã xem và đã quyết không thành cũ."""
    lan = so.phieu(ma, phien_ban)["lan_chay"]
    x = lan[str(n)]
    if x and not x["loi"] and (x["khuon"], x["ban_bo_luat"]) == (khuon, nhanh.ban_bo_luat(khuon)) and (n == 1 or x["doc_tu"] == lan["1"]["id"]):
        return {"ho_so": ma, "phien_ban": phien_ban, "khuon": khuon, "lan_chay": x["id"], "loi": None}


def chay(so, n, ma, phien_ban, khuon=KHUON, goi=goi_gemini, goi_anh=doc_anh.goi_anh):
    if so.bao_cao(ma):
        khuon = BAO_CAO
    co_anh_moi = n == 1 and van_hanh(khuon)["ai_doc_anh"] and doc_anh.doc(so, ma, phien_ban, goi_anh)
    if not co_anh_moi and (cu := _con_dung(so, n, ma, phien_ban, khuon)):
        return cu
    if n == 1:
        return doc_chac.chay_1(so, ma, phien_ban, khuon, goi, so.tep_ai_doc(ma, phien_ban))
    return getattr(nhanh, f"chay_{n}")(so, ma, phien_ban, khuon)


def ca_ba(so, ma, phien_ban, khuon=KHUON, goi=goi_gemini, goi_anh=doc_anh.goi_anh):
    """Khi không qua n8n: chạy lần lượt nhánh 1, 2, 3 rồi nhánh 3 hỏi lại nhánh 1."""
    for n in (1, 2, 3):
        chay(so, n, ma, phien_ban, khuon, goi, goi_anh)
    return hoi_lai.hoi(so, ma, phien_ban, goi)
