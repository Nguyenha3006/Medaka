"""Lưu câu trả lời của AI cho hồ sơ mẫu, để máy chưa có khóa vẫn chạy được bản demo. Chạy: python mau/save_ai_answers.py

Cần khóa Gemini trong .env. Chỉ gửi hồ sơ giả lập B01 tới B05 và email mẫu HK018. Đổi lời dặn hay hồ sơ mẫu thì chạy lại, nếu không bản demo sẽ báo chưa có khóa.
Câu nào đã lưu rồi thì dùng lại, chỉ gọi AI cho câu còn thiếu.
Hết hạn mức giữa chừng thì những câu đã có nằm ở tra-loi-ai.tam.json, lần chạy sau không gọi lại.
"""
import json
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402,F401
import run_full_cycle as chay_tron  # noqa: E402
import read_images as doc_anh  # noqa: E402
import call_ai as goi_ai  # noqa: E402
import intake as nhan  # noqa: E402
import build_sample_scores as tao_diem_thu  # noqa: E402
import build_sample_judges as tao_giam_khao  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from app import dung_demo  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from so_cai import LoiSo  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402

NGUOI = "Người thử"
TAM = goi_ai.DA_LUU.with_suffix(".tam.json")
KHO, DUNG, KHOA = {**goi_ai._da_luu()["tra_loi"], **(json.loads(TAM.read_text(encoding="utf-8")) if TAM.exists() else {})}, set(), threading.Lock()
_that, _anh_that = goi_ai.ai_doc.goi_gemini, doc_anh.goi_anh


def _giu(dau, lam):
    """Cùng một câu hỏi thì chỉ giữ một câu trả lời, để bản demo lần nào cũng ra như nhau."""
    with KHOA:
        DUNG.add(dau)
        if dau in KHO:
            return json.loads(json.dumps(KHO[dau]))
    for lan in range(6):
        try:
            kq = lam()
            break
        except LoiAI as e:
            if "PerDay" in str(e) or lan == 5:
                raise
            time.sleep(15)   # quá số lần gọi mỗi phút, hoặc máy chủ bận
    with KHOA:
        KHO.setdefault(dau, kq)
        TAM.write_text(json.dumps(KHO, ensure_ascii=False), encoding="utf-8")
        return json.loads(json.dumps(KHO[dau]))


def goi(loi_dan, noi_dung, khuon, mo_hinh=None):
    return _giu(goi_ai.dau_van(loi_dan, noi_dung, khuon), lambda: _that(loi_dan, noi_dung, khuon, mo_hinh))


def goi_anh(anh):
    return _giu(goi_ai.dau_van(doc_anh.LOI_DAN, [[k, doc_anh.hashlib.sha256(b).hexdigest()] for k, b in anh]), lambda: _anh_that(anh))


def _nop_moi(ma, tm):
    """Hồ sơ nộp vào sổ trống: AI đọc chữ, đọc ảnh, rồi nhánh 3 hỏi lại nhánh 1. Ba dự án thì đi trọn tới nhánh 7."""
    if ma in ("B02", "B03", "B04"):
        nhan.doc_anh.goi_anh = goi_anh
        buoc, _ = chay_tron.chay(ma, tm, True)
        return [f"{a}: {c}" for a, _, c in buoc if "AI" in c or "3 hỏi 1" == a]
    so = SoTheoDoi(tm)
    so.duyet_luat(so.luat()["bam"], NGUOI)
    nguon = duong_dan.DEMO / "hop-nhan" if ma == "HK018" else duong_dan.HO_SO_MAU / ma
    tep = [(p.name, p.read_bytes()) for p in sorted(nguon.iterdir()) if p.suffix in (*chay_tron.api.DOC, ".eml")]
    if ma == "HK018":   # tệp Word phải ra đúng bản PDF mà bản demo dùng
        shutil.copytree(duong_dan.DEMO / "doi", Path(tm) / "doi")
    pb = nhan.ho_so(so, ma, tep)["phien_ban"]
    kq = nhan.ca_ba(so, ma, pb, goi_anh=goi_anh)
    return [str(kq)] + (["HỎNG, xem 'loi' ở trên"] if kq["loi"] else [])


def _tu_demo(ma, tm, cach):
    """Hồ sơ có sẵn trong sổ demo: người xem đánh dấu hết theo một cách, rồi bấm các nút AI trên trang Quy trình."""
    dung_demo(tm)
    so = SoTheoDoi(tm)
    quyet_dat(so, ma, {x["chi_tieu"]: cach for x in so.ho_so(ma)["canh_bao"]})
    so.viet_tom_tat(ma, NGUOI)
    ra = [f"tóm tắt {len(so.bo(ma)['tom_tat']['ket_qua']['cau'])} câu"]
    so.duyet_bo(ma, 1, so.bo(ma)["bam"], NGUOI)
    tao_giam_khao.giao_thu(so, ma, NGUOI)
    so.nap_bang("thu.xlsx", tao_diem_thu.tao({ma: tao_diem_thu.phieu(ma)}), NGUOI, True)
    so.ghi_hoi_dong(ma, 1, "duoc_chon", "Chủ tịch hội đồng thử", "Quyết định giả lập", NGUOI)
    try:
        so.viet_thu(ma, NGUOI)
        ra.append("thư")
    except LoiSo as e:
        ra.append(str(e))
    return ra


def main():
    if goi_ai.noi() != "gemini":
        sys.exit("Cần GEMINI_API_KEY và MEDAKA_AI=gemini trong .env mới lưu được câu trả lời mới.")
    goi_ai.ai_doc.goi_gemini = goi
    ds = [("nop", ma, None) for ma in ("B01", "B02", "B03", "B04", "B05", "HK018")] + [("demo", ma, c) for ma in ("B01", "B02", "B03", "B04", "B05") for c in ("dung_la_loi", "hoi_doi")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        def lam(x):
            kieu, ma, cach = x
            tm = Path(t) / "-".join(filter(None, x))
            try:
                return x, _nop_moi(ma, tm) if kieu == "nop" else _tu_demo(ma, tm, cach)
            except Exception as e:  # noqa: BLE001  (một hồ sơ hỏng thì vẫn lưu các hồ sơ khác, và nói rõ)
                return x, [f"HỎNG {type(e).__name__}: {e}"]
        with ThreadPoolExecutor(3) as nhom:
            hong = 0
            for x, kq in nhom.map(lam, ds):
                hong += any("HỎNG" in k or "Gemini" in k or "AI chưa" in k for k in kq)
                print(*filter(None, x), "|", " | ".join(kq), flush=True)
    if hong:
        sys.exit(f"{hong} lượt hỏng nên chưa ghi tệp. Chạy lại.")
    goi_ai.DA_LUU.write_bytes((json.dumps({"ghi_chu": "Câu trả lời thật của AI cho hồ sơ giả lập, lưu bằng mau/save_ai_answers.py. Chỉ dùng khi máy chưa có khóa.",
                                           "mo_hinh": goi_ai.mo_hinh("doc_ho_so"), "tra_loi": {d: KHO[d] for d in sorted(DUNG)}}, ensure_ascii=False, indent=1) + "\n").encode())
    TAM.unlink(missing_ok=True)
    print("đã lưu", len(DUNG), "câu trả lời")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
