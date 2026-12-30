"""Nhánh 5, phần sổ: nạp bảng điểm, soát, gộp. Chỉ nhận điểm của hồ sơ đã duyệt bộ tài liệu và đã phân công, và chỉ của người được giao."""
import hashlib
import json
import sys
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import wording as loi_van  # noqa: E402
from combine_scores import gop, khoa as _khoa, soat_phieu  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from practice_ledger import SoTap  # noqa: E402
from review_ledger import _bat_buoc  # noqa: E402
from check_score_table import LoiBang, doc_bang  # noqa: E402

BANG = {"bang_cham": "id", "phieu_cham": "id", "lan_gop": "id"}


def _j(x):
    return json.dumps(x, ensure_ascii=False)


class SoCham(SoTap):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "scoring_ledger.sql", BANG)

    def nap_bang(self, ten, noi_dung, nguoi, du_lieu_thu, khuon=chuong_trinh.DANG_CHAY):
        """Bảng có lỗi vẫn vào sổ, nhưng hồ sơ dính lỗi thì không ra điểm gộp."""
        nguoi = _bat_buoc(nguoi, "tên người nạp bảng")
        try:
            phieu, loi = doc_bang(noi_dung, lap_ban.khuon.nap(khuon)["tieu_chi"])
        except LoiBang as e:
            raise LoiSo(f"Bảng điểm chưa dùng được: {e}. Sửa ở tệp Excel rồi nạp lại.") from e
        if not phieu:
            raise LoiSo("Bảng điểm không có phiếu nào.")
        bam = hashlib.sha256(noi_dung).hexdigest()
        self._luu_tep(bam, noi_dung)
        self.luat_khong_doi()
        with self._mo() as c:
            return self._vao_bang(c, Path(ten).name, bam, phieu, loi, nguoi, du_lieu_thu, khuon)

    def _vao_bang(self, c, ten, bam, phieu, loi, nguoi, du_lieu_thu, khuon):
        """Ghi các phiếu gốc rồi gộp. Phiếu từ bảng Excel và phiếu giám khảo tự nộp trên màn hình cùng đi qua đây."""
        cau_hinh, tieu_chi = chuong_trinh.muc("cham-diem", khuon), lap_ban.khuon.nap(khuon)["tieu_chi"]
        la = [ma for ma in phieu if not self._chay(c, "SELECT 1 FROM tep WHERE ho_so = ? LIMIT 1", ma)]
        if la:
            raise LoiSo(f"Bảng điểm có mã hồ sơ không có trong sổ: {', '.join(la)}.")
        bo = {ma: self.bo_cho_giam_khao(ma) for ma in phieu}  # chưa duyệt bộ tài liệu thì dừng ở đây
        if khac := [ma for ma, b in bo.items() if b["khuon"] != khuon]:
            raise LoiSo(f"Hồ sơ {', '.join(khac)} thuộc chương trình khác.")
        giao = {ma: {_khoa(t) for t in self.duoc_giao(ma)} for ma in phieu}  # chưa phân công thì dừng ở đây
        chan = {ma: self.khai_con_chan(self.phan_cong(ma)) for ma in phieu}
        bang = _ma_moi()
        self._them(c, "bang_cham", id=bang, ten=ten, bam=bam, du_lieu_thu=int(du_lieu_thu), nguoi=nguoi, luc=bay_gio())
        for ma, ds in phieu.items():
            for p in ds:
                self._them(c, "phieu_cham", id=_ma_moi(), bang_cham=bang, duyet_bo=bo[ma]["duyet"], ho_so=ma, dong=p["dong"], giam_khao=p["giam_khao"], quan_he=int(p["quan_he"]),
                           diem=json.dumps(p["diem"], ensure_ascii=False, default=str), nhan_xet=_j(p["nhan_xet"]), tong_ghi=json.dumps(p["tong_ghi"], default=str))
                p["quan_he"] = p["quan_he"] or _khoa(p["giam_khao"]) in chan[ma]   # lời khai trước đó thắng ô "không" của bảng này; phieu_cham giữ đúng chữ trong bảng
            da_bao = {f"dòng {p['dong']}" for p in ds for x in loi.get(ma, []) if x["loai"] in ("sai_tham_chieu", "tong_sai") and x["noi"].endswith(str(p["dong"])) and "trang Điểm, ô" in x["noi"]}
            cac_loi = loi.get("", []) + loi.get(ma, []) + self._soat_giao(ds, giao[ma]) + self.soat_tap(ds, khuon) + [x for x in soat_phieu(ds, tieu_chi, cau_hinh) if not (x["loai"] == "tong_sai" and x["noi"] in da_bao)]
            self._them(c, "lan_gop", id=_ma_moi(), bang_cham=bang, ho_so=ma, duyet_bo=bo[ma]["duyet"], ket_qua=None if cac_loi else _j(gop(ds, tieu_chi, cau_hinh)), loi=_j(cac_loi),
                       cau_hinh=_j(cau_hinh), luc=bay_gio())
        return {"bang": bang, "ho_so": {ma: self.diem(ma) for ma in phieu}}

    @staticmethod
    def _soat_giao(ds, giao):
        """Phiếu của người không được giao, và người được giao mà chưa có phiếu. Không nêu tên, chỉ nêu dòng và số người."""
        cham = {_khoa(p["giam_khao"]) for p in ds}
        ra = [{"loai": "khong_duoc_giao", "noi": f"dòng {p['dong']}", "noi_dung": "giám khảo này không có trong phân công của hồ sơ"} for p in ds if _khoa(p["giam_khao"]) not in giao]
        return ra + ([{"loai": "thieu_phieu", "noi": "cả bảng", "noi_dung": f"còn {n} giám khảo được giao nhưng chưa có phiếu"}] if (n := len(giao - cham)) else [])

    def diem(self, ma):
        """Kết quả gộp hiện hành. Tên giám khảo không có trong kết quả; ai chấm gì chỉ nằm ở phieu_cham."""
        with self._mo() as c:
            ds = self._chay(c, "SELECT g.*, b.ten, b.du_lieu_thu, b.nguoi, b.luc AS luc_nap FROM lan_gop g JOIN bang_cham b ON b.id = g.bang_cham WHERE g.ho_so = ? ORDER BY g.id DESC LIMIT 1", ma)
            if not ds:
                return None
            g = ds[0]
            b = self.bo(ma) if self.ho_so(ma)["trang_thai"] == "dat" else None
            con_dung = bool(b and b["trang_thai"] == "da_duyet" and b["duyet"]["id"] == g["duyet_bo"])
            p = self.phan_cong(ma) if con_dung else None
            cham = {_khoa(r["giam_khao"]) for r in self._chay(c, "SELECT giam_khao FROM phieu_cham WHERE bang_cham = ? AND ho_so = ?", g["bang_cham"], ma)}
            giao_doi = bool(p and g["loi"] == "[]" and (p["trang_thai"] != "da_phan_cong" or {_khoa(x["ten"]) for x in p["giao"]["ds"]} != cham))
            kq = json.loads(g["ket_qua"]) if g["ket_qua"] else None
            if kq and con_dung:
                self._kem_bang_chung(ma, b["khuon"], kq)
            return {"id": g["id"], "ho_so": ma, "tep": g["ten"], "du_lieu_thu": bool(g["du_lieu_thu"]), "nguoi": g["nguoi"], "luc": g["luc_nap"], "ket_qua": kq, "loi": json.loads(g["loi"]),
                    "cau_hinh": json.loads(g["cau_hinh"]), "trang_thai": "cham_ban_cu" if not con_dung else "giao_doi" if giao_doi else "bang_co_loi" if g["loi"] != "[]" else "can_ban" if kq["can_ban"] else "da_gop"}

    def _kem_bang_chung(self, ma, khuon, kq):
        """Tiêu chí lệch nhiều thì đưa kèm bằng chứng liên quan để hội đồng bàn, giữ cả hai số khi hồ sơ ghi khác nhau."""
        d = lap_ban.lay(self, ma)
        xep = chuong_trinh.muc("tieu-chi", khuon)
        for t, x in zip(kq["tieu_chi"], xep):
            t["bang_chung"] = [{"ten": lap_ban.TEN[k], "trich": b["trich"], "noi": loi_van.noi(b)} for k in x["truong"] for b in d["bc"].get(k, [])] if t["can_ban"] else []
