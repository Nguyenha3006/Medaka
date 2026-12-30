"""Cửa nhận hồ sơ và báo cáo, và cách chạy nhánh 1, 2, 3. API cho n8n và màn hình cùng gọi tới đây.

Bộ luật chưa được người duyệt thì chưa nhận gì. Báo cáo sau xét chọn dùng bộ luật riêng, đi qua đúng ba nhánh của hồ sơ dự thi.
"""
import re
import sys
import unicodedata
from pathlib import Path

GOC = Path(__file__).parents[1]
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import read_budget as bang_tinh  # noqa: E402
import hidden_text as chu_an  # noqa: E402
import read_images as doc_anh  # noqa: E402
import careful_read as doc_chac  # noqa: E402
import recheck as hoi_lai  # noqa: E402
import intake_channels as kenh  # noqa: E402
import video_links as link_video  # noqa: E402  nhận link video nằm dưới tiêu đề hoặc gắn sau chữ
import nhanh  # noqa: E402
import api  # noqa: E402
from so_cai import LoiSo  # noqa: E402
from rulebook_ledger import BAO_CAO, KHUON, van_hanh  # noqa: E402
from call_ai import goi_gemini  # noqa: E402


def _tach(tep):
    """[(tên, nội dung, các dòng)], đã gắn cờ mọi dòng có chữ mà người mở tệp không nhìn thấy, và ghi ô nào ở cột nào của bảng tính, chữ nào trên slide có gắn link."""
    return [(ten, nd, link_video.gan(ten, nd, bang_tinh.gan(ten, nd, chu_an.xet(ten, nd, dong)))) for ten, nd, dong in api._tach(tep)]


MA_SAI = "Mã hồ sơ cần từ 1 đến 80 ký tự, chỉ gồm chữ, số, dấu cách, dấu chấm, gạch ngang, gạch dưới và ngoặc đơn."


def _co_san(so, ma):
    """Mã đang có trong sổ ứng với mã người ta gõ, None là mã mới. Trùng khít thì luôn lấy đúng mã đó; không có mới tìm mã chỉ khác chữ hoa chữ thường."""
    nfc = lambda x: unicodedata.normalize("NFC", x)  # noqa: E731
    with so._mo() as c:
        co = [x["ho_so"] for x in so._chay(c, "SELECT DISTINCT ho_so FROM tep ORDER BY ho_so")]
    for gon in (str, nfc, lambda x: nfc(nfc(x).casefold())):
        if ds := [x for x in co if gon(x) == gon(ma)]:
            if len(ds) > 1:   # sổ cũ có cả "K9" lẫn "k9" mà người nộp gõ kiểu thứ ba: đoán thì có thể ghi đè bài của đội khác
                raise LoiSo(f"Sổ đang có {len(ds)} hồ sơ có mã chỉ khác chữ hoa chữ thường: {', '.join(ds)}. Gõ đúng một trong các mã này.")
            return ds[0]
    return None


def ma_dung(so, ma):
    """"b02" và "B02" là một hồ sơ, không phải hai: mã đã có trong sổ thì dùng đúng cách viết cũ."""
    ma = str(ma or "").strip()
    return _co_san(so, ma) or unicodedata.normalize("NFC", ma)


def ma_sai(ma, so=None):
    """Luật chữ chỉ áp cho mã mới. Có so thì mã đã nằm trong sổ, như "HK&K1" nhận từ trước khi có luật, vẫn nộp bản mới được."""
    return (not ma or len(ma) > 80 or not re.fullmatch(r"\w[\w .()-]*", ma)) and not (ma and so and _co_san(so, ma))


def ho_so(so, ma, tep, khuon=KHUON, giu_tep_cu=False, qua="n8n", muc=None, kem=None):
    """tep: [(tên, nội dung)], nhận cả email, tệp nén, Word, ảnh và CSV. qua: màn hình, n8n hay hộp nhận; muc: mã của mục trong hộp nhận. giu_tep_cu: đội chỉ nộp các tệp bổ sung, tệp cũ khác tên được giữ lại. kem: điều máy ghi lúc tự nhận, như giờ tới và hạn."""
    ma = ma_dung(so, ma)
    if ma_sai(ma, so):
        raise LoiSo(MA_SAI)
    so.can_luat()
    tep, chi_tiet = kenh.mo(so, tep)
    if giu_tep_cu:
        if not (pb := so.phien_ban_moi_nhat(ma)):
            raise LoiSo(f"Chưa có hồ sơ {ma} nên chưa có gì để bổ sung.")
        moi = {t for t, _ in tep}
        with so._mo() as c:
            tep = [*((t["ten"], (so.thu_muc / "tep" / t["bam"]).read_bytes()) for t in so._tep(c, ma, pb) if t["ten"] not in moi), *tep]
    cac_tep = _tach(tep)   # đọc tệp lâu nên làm xong rồi mới giữ khóa ghi
    with so._mo():   # tìm mã lần nữa và ghi trong cùng một giao dịch: "k2" và "K2" tới cùng lúc, kể cả từ hai tiến trình, vẫn vào một hồ sơ
        ma = ma_dung(so, ma)
        pb, moi = so.nop(ma, cac_tep)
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
