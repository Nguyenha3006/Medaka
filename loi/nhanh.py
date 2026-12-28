"""Chạy từng nhánh qua sổ: đọc từ sổ, làm phần của mình, ghi lại một lượt chạy."""
import hashlib
import json
from functools import partial

from ai_doc import CAU_HINH, LOI_DAN, MO_HINH_MAC_DINH, LoiAI, doc_env, goi_gemini, tach_trang, trich_truong
from doc_tep import DIEN_THOAI, EMAIL
from kiem import khuon, lap_bang_chung, nhanh_2, nhanh_3, tu_ai
from so_cai import bay_gio


def _bam(x):
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def ban_loi_dan():
    """Đổi lời dặn hoặc danh sách trường là đổi phiên bản."""
    return _bam([LOI_DAN, json.loads(CAU_HINH.read_text(encoding="utf-8"))])


def ban_bo_luat(ma):
    """Tính trên mọi tầng: nền, chương trình, khách hàng."""
    tang = []
    while ma:
        tang.append(khuon.doc(ma))
        ma = tang[-1].get("ke_thua")
    return _bam(tang)


def _tom_tat(ho_so, phien_ban, ma_khuon, lan, loi=None):
    return {"ho_so": ho_so, "phien_ban": phien_ban, "khuon": ma_khuon, "lan_chay": lan, "loi": loi}


def chay_1(so, ho_so, phien_ban, ma_khuon="hk-agents", goi=None, mo_hinh=None):
    """AI hỏng thì vẫn ghi phần đọc bằng luật, kèm lý do ở cột loi."""
    bat_dau, k, dong, loi, ai = bay_gio(), khuon.nap(ma_khuon), so.dong(ho_so, phien_ban), None, []
    mo_hinh = (mo_hinh or doc_env().get("MEDAKA_MO_HINH") or MO_HINH_MAC_DINH) if tach_trang(dong) else None
    if mo_hinh:
        try:
            ai = tu_ai(trich_truong(ho_so, dong, goi or partial(goi_gemini, mo_hinh=mo_hinh)), dong)
        except LoiAI as e:
            loi = f"AI chưa đọc: {e}"
    lan = so.ghi_lan_chay(1, ho_so, phien_ban, bat_dau, ma_khuon, ban_bo_luat(ma_khuon), mo_hinh=mo_hinh, ban_loi_dan=ban_loi_dan() if mo_hinh else None,
                          loi=loi, bang_chung=lap_bang_chung(dong, k, ai))
    return _tom_tat(ho_so, phien_ban, ma_khuon, lan, loi)


def _chay_kiem(nhanh, so, ho_so, phien_ban, ma_khuon, kiem):
    bat_dau = bay_gio()
    lan_1, bc = so.doc_bang_chung(ho_so, phien_ban)
    lan = so.ghi_lan_chay(nhanh, ho_so, phien_ban, bat_dau, ma_khuon, ban_bo_luat(ma_khuon), doc_tu=lan_1["id"], phat_hien=kiem(bc))
    return _tom_tat(ho_so, phien_ban, ma_khuon, lan)


def chay_2(so, ho_so, phien_ban, ma_khuon="hk-agents"):
    return _chay_kiem(2, so, ho_so, phien_ban, ma_khuon, lambda bc: nhanh_2(bc, khuon.nap(ma_khuon)))


def chay_3(so, ho_so, phien_ban, ma_khuon="hk-agents"):
    """Kiểm xong thì xem lại những đội đã qua nhánh 3 mà việc trùng email với hồ sơ này vừa thay đổi.

    Mỗi đội đó có thêm một lượt nhánh 3 mới; lượt cũ và phát hiện cũ còn nguyên trong sổ.
    """
    def kiem(ma, pb):
        khac = so.lien_he_ho_so_khac(ma, ma_khuon)
        return _chay_kiem(3, so, ma, pb, ma_khuon, lambda bc: nhanh_3(bc, khac)), khac

    kq, khac = kiem(ho_so, phien_ban)
    them = []
    if phien_ban == so.phien_ban_moi_nhat(ho_so):
        cua_minh = {m["gia_tri"] for m in so.doc_bang_chung(ho_so, phien_ban)[1] if m["chi_tieu"] == "contact_email"}
        trung = {ma for ma, ds in khac.items() if cua_minh & {m["gia_tri"] for m in ds}}
        da_chay = so.da_chay_nhanh_3(ho_so)
        them = sorted((trung ^ so.dang_bi_bao_trung_voi(ho_so)) & set(da_chay))
        for ma in them:
            kiem(ma, da_chay[ma])
    return {**kq, "kiem_lai_doi_khac": them}


def cho_thu(phat_hien):
    """Phần được đưa cho AI viết thư gửi đội: bỏ chuyện của đội khác và lỗi đọc của Medaka, bỏ chữ ẩn, che email và số điện thoại."""
    che = lambda s: DIEN_THOAI.sub("[điện thoại]", EMAIL.sub("[email]", s or ""))  # noqa: E731
    return [{"loai": p["loai"], "chi_tieu": p["chi_tieu"], "noi_dung": p["noi_dung"],
             "nguon": [{"tep": n["tep"], "vi_tri": n["vi_tri"], "trich": "" if p["loai"] == "chu_an" else che(n["trich"])} for n in p["nguon"] if n["tep"]]}
            for p in phat_hien if p["loai"] not in ("trung_ho_so", "doc_lech")]
