"""Dựng mẫu để người duyệt xem: chép sổ demo ra thư mục tạm, giả làm người xem quyết "Đạt", rồi in vào branches/4-panel/samples/.

Chạy: python build_sample_pack.py [mã hồ sơ, mặc định B04]
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import build_pack as lap_ban  # noqa: E402
from check_pack import kiem, kiem_pdf
from app import dung_demo
from review_ledger import SoXem

NGUOI = "Người thử"


def quyet_dat(so, ma, ket_qua=None, giu=False):
    """Đánh giá mọi cảnh báo rồi quyết Đạt. ket_qua: {trường: kết quả}, còn lại là Hỏi đội. giu: không đổi mục đã đánh giá."""
    for x in so.ho_so(ma)["canh_bao"]:
        if giu and x["danh_gia"]:
            continue
        so.danh_gia(ma, 1, x["id"], (ket_qua or {}).get(x["chi_tieu"], "hoi_doi"), NGUOI)
    h = so.ho_so(ma)
    return so.quyet(ma, 1, NGUOI, "dat", "Chạy thử mẫu nhánh 4", ly_do_cho_qua="Chạy thử mẫu nhánh 4" if h["con_loi"] else None)


def doi_khac_nop(td, ma="K9", cua="B04"):
    """Một đội khác nộp slide có cùng email với hồ sơ đã có, đi qua nhánh 1, 2, 3 thật, không gọi AI."""
    import intake as nhan
    from ai_doc import LoiAI
    from tracking_ledger import SoTheoDoi

    def khong_goi(*_, **__):
        raise LoiAI("bài thử không gọi AI")
    so = SoTheoDoi(td)
    if not so.luat()["duyet"]:
        so.duyet_luat(so.luat()["bam"], NGUOI)
    b = nhan.ho_so(so, ma, [("slide.pptx", (duong_dan.HO_SO_MAU / cua / "slide.pptx").read_bytes())])
    nhan.ca_ba(so, ma, b["phien_ban"], goi=khong_goi, goi_anh=khong_goi)


def lam(ma, dich):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tam:
        td = Path(tam) / "so"
        dung_demo(td)
        so = SoXem(td)
        quyet_dat(so, ma, {"accuracy": "bao_nham", "budget": "dung_la_loi", "monthly_revenue": "dung_la_loi"} if ma == "B04" else None)
        d = lap_ban.lay(so, ma)
        for ten, html, mot in (("gioi-thieu", lap_ban.ban_1_trang(d), True), ("bo-tai-lieu-cham", lap_ban.bo_tai_lieu(d), False)):
            pdf = Path(dich) / f"{ma}-{ten}.pdf"
            loi = kiem(html, td / "so.db", ma)
            if not loi:
                lap_ban.in_pdf(html, pdf)
                loi = kiem_pdf(pdf, html, mot)
            if loi:
                pdf.unlink(missing_ok=True)
                raise SystemExit("KHÔNG XUẤT " + pdf.name + "\n- " + "\n- ".join(loi))
            print("đã xuất, mọi con số đều có trong sổ:", pdf.name)


if __name__ == "__main__":
    dich = Path(__file__).parent / "samples"
    dich.mkdir(exist_ok=True)
    lam(sys.argv[1] if len(sys.argv) > 1 else "B04", dich)
