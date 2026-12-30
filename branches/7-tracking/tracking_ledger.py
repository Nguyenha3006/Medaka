"""Nhánh 7, phần sổ: nhận báo cáo của dự án đã được chọn, tính bảng theo dõi, lưu cảnh báo kèm nguồn.

Báo cáo đi đúng đường của một hồ sơ: nhánh 1 đọc, nhánh 2 và 3 kiểm, người xem lỗi quyết. Người chọn "Báo cáo sau xét chọn" thì nhánh 7 mới tính.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import tracking_checks as tinh  # noqa: E402
import receipts as chung_tu  # noqa: E402
from notice_ledger import SoBao, lap_ban, viet  # noqa: E402
from schedule_ledger import SoLich  # noqa: E402
from call_ai import goi_gemini, kem_ten, nhan  # noqa: E402
from rulebook_ledger import BAO_CAO  # noqa: E402
import read_reports as doc_bao_cao  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from review_ledger import _bat_buoc  # noqa: E402

CAN_QUYET_LAI = "Hồ sơ gốc hoặc điểm của dự án này đã thay đổi sau khi được chọn. Dự án vẫn được theo dõi, nhưng cần người xem và quyết lại."
HUONG_BAO_CAO = ("bao_cao_sau_xet_chon", "yeu_cau_bo_sung")


def _ngay_xet(x):
    try:
        return date.fromisoformat(str(x))
    except ValueError as e:
        raise LoiSo("Chọn ngày xét.") from e


def _doc_bang(nd, ten):
    try:
        return tinh.doc(nd, ten)
    except tinh.LoiBang as e:
        raise LoiSo(f"Bảng theo dõi chưa dùng được: {e}.") from e


class SoTheoDoi(SoLich):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "tracking_ledger.sql", {"nap_theo_doi": "id", "chung_tu": "id"})
        self._tao_bang(DAY / "project_reports.sql", {"bao_cao_du_an": "ma", "nop_bao_cao": "id", "nap_tu_bao_cao": "nap", "doc_bao_cao": "id"})

    def _duoc_chon(self, ma):
        """Đã được chọn thì ở lại phần theo dõi tới khi hội đồng ghi quyết định khác. Hồ sơ gốc hay bảng điểm đổi về sau chỉ làm hiện lời nhắc, dự án không tự biến mất."""
        hd = self.hoi_dong(ma)
        if not hd or hd["ket_qua"] != "duoc_chon":
            raise LoiSo(f"Hồ sơ {ma} chưa có quyết định được chọn của hội đồng, nên chưa mở phần theo dõi.")
        return hd

    def _goc(self, ma, pb=None):
        """Cam kết trong đúng phiên bản hồ sơ đã được chọn, đã bỏ số không phải của đội."""
        pb = pb or self.hoi_dong(ma)["phien_ban"]
        return {k: [{"gia_tri": b["gia_tri_goc"], "noi": lap_ban.loi_van.noi(b), "trich": b["trich"]} for b in ds] for k, ds in lap_ban.lay(self, ma, pb)["bc"].items() if k in tinh.CAM_KET.values()}

    # --- Nhận báo cáo

    def bao_cao(self, ma):
        """{du_an, ky} nếu mã này là một báo cáo, không thì None."""
        with self._mo() as c:
            ds = self._chay(c, "SELECT ma, du_an, ky FROM bao_cao_du_an WHERE ma = ?", str(ma).strip())
            return ds[0] if ds else None

    def cac_bao_cao(self, du_an):
        with self._mo() as c:
            return [{**r, "trang_thai": self.ho_so(r["ma"])["trang_thai"]} for r in self._chay(c, "SELECT ma, ky FROM bao_cao_du_an WHERE du_an = ? ORDER BY id", du_an)]

    def nop(self, ho_so, cac_tep):
        """Nộp vào mã của một báo cáo là nộp bản bổ sung của báo cáo đó."""
        ma = str(ho_so).strip()
        with self._mo() as c:
            if not self.bao_cao(ma):
                return super().nop(ma, cac_tep)
            cu = self._chay(c, "SELECT ngay_xet, du_lieu_thu, nguoi FROM nop_bao_cao WHERE ho_so = ? ORDER BY id DESC LIMIT 1", ma)[0]
            return self._ghi_bao_cao(c, ma, cac_tep, cu["ngay_xet"], cu["du_lieu_thu"], cu["nguoi"])

    def nop_bao_cao(self, du_an, ky, cac_tep, nguoi, ngay_xet, du_lieu_thu):
        """cac_tep: [(tên, nội dung, các dòng đã tách)], đúng một bảng theo dõi .xlsx, còn lại là báo cáo và chứng từ. Nộp lại cùng kỳ thì thành phiên bản mới."""
        nguoi, ky, ngay = _bat_buoc(nguoi, "tên người nộp"), " ".join(_bat_buoc(ky, "kỳ báo cáo").split()), _ngay_xet(ngay_xet)
        du_an = str(du_an).strip()
        with self._mo() as c:
            self._duoc_chon(du_an)
            ma = next((r["ma"] for r in self._chay(c, "SELECT ma, ky FROM bao_cao_du_an WHERE du_an = ?", du_an) if r["ky"].casefold() == ky.casefold()), None)
            if not ma:
                co = {r["ho_so"] for r in self._chay(c, "SELECT DISTINCT ho_so FROM tep")}
                ma = next(m for i in range(1, len(co) + 2) if (m := f"{du_an}-BC{i}") not in co)
                self._them(c, "bao_cao_du_an", ma=ma, id=_ma_moi(), du_an=du_an, ky=ky, luc=bay_gio())
            pb, moi = self._ghi_bao_cao(c, ma, cac_tep, ngay.isoformat(), du_lieu_thu, nguoi)
            return {"ho_so": ma, "phien_ban": pb, "moi": moi, "khuon": BAO_CAO, "du_an": du_an}

    def _ghi_bao_cao(self, c, ma, cac_tep, ngay_xet, du_lieu_thu, nguoi):
        bang = [t for t in cac_tep if t[0].lower().endswith(".xlsx")]
        if len(bang) != 1:
            raise LoiSo("Cần đúng một bảng theo dõi .xlsx, cùng báo cáo và chứng từ dạng PDF.")
        b, ten = _doc_bang(bang[0][1], bang[0][0]), {t[0] for t in cac_tep}
        chung_tu = {x["chung_tu"] for t in ("Cột mốc", "Giải ngân", "Chi tiêu") for x in b[t] if x["chung_tu"]}
        vai = {t: "bang" if t == bang[0][0] else "chung_tu" if t in chung_tu else "bao_cao" for t in sorted(ten)}
        pb, moi = SoBao.nop(self, ma, cac_tep)
        cu = self._chay(c, "SELECT ngay_xet, du_lieu_thu FROM nop_bao_cao WHERE ho_so = ? AND phien_ban = ? ORDER BY id DESC LIMIT 1", ma, pb)
        if moi or cu != [{"ngay_xet": ngay_xet, "du_lieu_thu": int(du_lieu_thu)}]:
            self._them(c, "nop_bao_cao", id=_ma_moi(), ho_so=ma, phien_ban=pb, vai=json.dumps(vai, ensure_ascii=False), ngay_xet=ngay_xet, du_lieu_thu=int(du_lieu_thu), nguoi=nguoi, luc=bay_gio())
        return pb, moi

    def _lan_nop(self, c, ma, phien_ban):
        x = self._chay(c, "SELECT * FROM nop_bao_cao WHERE ho_so = ? AND phien_ban = ? ORDER BY id DESC LIMIT 1", ma, phien_ban)[0]
        return {**x, "vai": json.loads(x["vai"])}

    def tep_ai_doc(self, ma, phien_ban):
        """Với báo cáo, AI chỉ đọc phần báo cáo bằng chữ. Bảng theo dõi do mã tính, chứng từ do mã so số tiền và ngày (receipts.py). None: đọc mọi tệp."""
        with self._mo() as c:
            return {t for t, v in self._lan_nop(c, ma, phien_ban)["vai"].items() if v == "bao_cao"} if self.bao_cao(ma) else None

    # --- Báo cáo đi qua các nhánh trước

    def _them_vao(self, c, h):
        super()._them_vao(c, h)
        if bc := self.bao_cao(h["ho_so"]):
            x = self._lan_nop(c, h["ho_so"], h["phien_ban"])
            h["du_an"] = {"ma": bc["du_an"], "ky": bc["ky"], "ngay_xet": x["ngay_xet"], "du_lieu_thu": bool(x["du_lieu_thu"]), "vai": x["vai"]}
            h["ten"] = f"{tinh.ten_bao_cao(bc['ky'])} của {bc['du_an']}"

    def _soan_thu(self, c, h, sua, hoi, tieng):
        if bc := self.bao_cao(h["ho_so"]):
            return lap_ban.loi_van.thu(self.ho_so(bc["du_an"])["ten"], sua, hoi, self._han_bo_sung(c, h), bao_cao=True, tieng=tieng)
        return super()._soan_thu(c, h, sua, hoi, tieng)

    def huong_duoc(self, ma):
        return HUONG_BAO_CAO if self.bao_cao(ma) else tuple(x for x in super().huong_duoc(ma) if x != "bao_cao_sau_xet_chon")

    def lien_he_ho_so_khac(self, ho_so, khuon):
        """Hai báo cáo của cùng một dự án thì trùng email là chuyện bình thường."""
        with self._mo():
            bc = self.bao_cao(ho_so)
            cung = {r["ma"] for r in self.cac_ma_bao_cao(bc["du_an"])} if bc else set()
            return {ma: ds for ma, ds in super().lien_he_ho_so_khac(ho_so, khuon).items() if ma not in cung}

    def _cung_doi(self, ma):
        with self._mo():
            goc = bc["du_an"] if (bc := self.bao_cao(ma)) else ma
            return {goc, *(r["ma"] for r in self.cac_ma_bao_cao(goc))}

    def cac_ma_bao_cao(self, du_an):
        with self._mo() as c:
            return self._chay(c, "SELECT ma, ky FROM bao_cao_du_an WHERE du_an = ? ORDER BY id", du_an)

    def quyet(self, ho_so, phien_ban, nguoi, huong, ly_do, **them):
        """Người cho báo cáo qua thì nhánh 7 tính luôn trong cùng một lần ghi."""
        with self._mo() as c:
            h = super().quyet(ho_so, phien_ban, nguoi, huong, ly_do, **them)
            if huong == "bao_cao_sau_xet_chon":
                bc, x = self.bao_cao(ho_so), self._lan_nop(c, ho_so, phien_ban)
                tep = [(t["ten"], (self.thu_muc / "tep" / t["bam"]).read_bytes()) for t in self._tep(c, ho_so, phien_ban)]
                nap = self.nap_theo_doi(bc["du_an"], tep, x["nguoi"], x["ngay_xet"], x["du_lieu_thu"])["nap"]["id"]
                self._them(c, "nap_tu_bao_cao", nap=nap, id=_ma_moi(), quyet_dinh=h["quyet_dinh"][-1]["id"], ho_so=ho_so, phien_ban=phien_ban)
            return h

    # --- Tính và đọc

    def nap_theo_doi(self, ho_so, cac_tep, nguoi, ngay_xet, du_lieu_thu):
        """Phần tính của nhánh 7, chỉ chạy sau khi người xem lỗi cho báo cáo qua. cac_tep: [(tên, nội dung)]. Chứng từ của lần nạp trước vẫn được tính."""
        nguoi, bang, ngay = _bat_buoc(nguoi, "tên người nạp"), [t for t in cac_tep if t[0].lower().endswith(".xlsx")], _ngay_xet(ngay_xet)
        if len(bang) != 1:
            raise LoiSo("Cần đúng một bảng theo dõi .xlsx, cùng các tệp chứng từ.")
        ten, nd = Path(bang[0][0]).name, bang[0][1]
        b = _doc_bang(nd, ten)
        cau_hinh = chuong_trinh.muc("theo-doi")
        bam = {t: hashlib.sha256(x).hexdigest() for t, x in cac_tep}
        for t, x in cac_tep:
            self._luu_tep(bam[t], x)
        with self._mo() as c:
            hd = self._duoc_chon(ho_so)["id"]
            for t, _ in cac_tep:
                if t != bang[0][0]:
                    self._them(c, "chung_tu", id=_ma_moi(), hoi_dong=hd, ten=Path(t).name, bam=bam[t], nguoi=nguoi, luc=bay_gio())
            co = {r["ten"] for r in self._chay(c, "SELECT DISTINCT t.ten FROM chung_tu t JOIN hoi_dong h ON h.id = t.hoi_dong WHERE h.ho_so = ?", ho_so)}
            with tinh.loai_tien(self.tien_te(ho_so)):
                kq = tinh.soat(b, ngay, self._goc(ho_so), co, cau_hinh)
                bao, kq["chung_tu"] = chung_tu.soat(b, *self._kho_chung_tu(c, ho_so))
            kq["canh_bao"] = sorted([*kq["canh_bao"], *bao], key=lambda x: x["muc"] != "can_xu_ly")
            kq["dot_doi_ghi"] = tinh.dot_doi_ghi(b)   # để màn hình Đợt tiền so với sổ của quỹ
            self._them(c, "nap_theo_doi", id=_ma_moi(), hoi_dong=hd, ten=ten, bam=bam[bang[0][0]], ngay_xet=ngay.isoformat(), du_lieu_thu=int(du_lieu_thu),
                       ket_qua=json.dumps(kq, ensure_ascii=False), cau_hinh=json.dumps(cau_hinh, ensure_ascii=False), nguoi=nguoi, luc=bay_gio())
            return self.theo_doi(ho_so)

    def _kho_chung_tu(self, c, ho_so):
        """({tên: (bam, đường dẫn)} của dự án, lấy bản nộp mới nhất của mỗi tên; [(dự án khác, tên, bam, đường dẫn)])."""
        ds = [(r["ho_so"], r["ten"], r["bam"], self.thu_muc / "tep" / r["bam"]) for r in self._chay(c, "SELECT h.ho_so, t.ten, t.bam FROM chung_tu t JOIN hoi_dong h ON h.id = t.hoi_dong ORDER BY t.id")]
        return {t: (b, p) for ma, t, b, p in ds if ma == ho_so}, list(dict.fromkeys(x for x in ds if x[0] != ho_so))

    def ai_doc_bao_cao(self, du_an, nguoi, goi=goi_gemini):
        """AI đọc phần chữ của báo cáo vừa được cho qua, mã so với bảng theo dõi. Hỏng thì ghi lại lý do, phần tính bằng mã không đổi."""
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            d = self.theo_doi(du_an)
            if not d["nap"] or not d["nap"]["bao_cao"]:
                raise LoiSo("Dự án này chưa có báo cáo nào được người xem lỗi cho qua.")
            ma, pb, nap = d["nap"]["bao_cao"]["ma"], d["nap"]["bao_cao"]["phien_ban"], d["nap"]["id"]
            doc = self.tep_ai_doc(ma, pb)
            dong = [x for x in self.dong(ma, pb) if x["tep"] in doc]
            bang = _doc_bang((self.thu_muc / "tep" / d["nap"]["bam"]).read_bytes(), d["nap"]["ten"])
        kq = loi = None
        try:
            if not dong:
                raise LoiAI("báo cáo này không có phần viết bằng chữ")
            kq = doc_bao_cao.doc(dong, [{"ma": x["ma"], "ten": x["ten"]} for x in bang["Cột mốc"] if x["ma"] and x["ten"]], kem_ten(goi, self, du_an))
            kq["canh_bao"] = tinh.so_bao_cao(bang, kq)
        except LoiAI as e:
            loi = str(e)
        with self._mo() as c:
            self._them(c, "doc_bao_cao", id=_ma_moi(), nap=nap, mo_hinh=nhan("doc_bao_cao"), ban_loi_dan=viet.bam(doc_bao_cao.LOI_DAN)[:12], ket_qua=None if loi else json.dumps(kq, ensure_ascii=False), loi=loi, nguoi=nguoi, luc=bay_gio())
        if loi:
            raise LoiSo(f"AI chưa đọc được báo cáo: {loi}. Phần mã tính vẫn dùng bình thường.")
        return self.theo_doi(du_an)

    def theo_doi(self, ma):
        """Lần nạp gần nhất, kể cả nạp từ trước khi hội đồng quyết lại. Hồ sơ chưa được chọn thì báo LoiSo."""
        with self._mo() as c:
            hd = self._duoc_chon(ma)
            ds = self._chay(c, "SELECT n.* FROM nap_theo_doi n JOIN hoi_dong h ON h.id = n.hoi_dong WHERE h.ho_so = ? ORDER BY n.id DESC LIMIT 1", ma)
            ra = {"ho_so": ma, "ten": self.ho_so(ma)["ten"], "nap": None, "ket_qua": None, "cam_ket": self._goc(ma), "cac_bao_cao": self.cac_bao_cao(ma),
                  "can_quyet_lai": None if hd["con_dung"] else CAN_QUYET_LAI}
            if ds:
                kq = json.loads(ds[0]["ket_qua"])
                tu = self._chay(c, "SELECT ho_so AS ma, phien_ban FROM nap_tu_bao_cao WHERE nap = ?", ds[0]["id"])
                ai = self._chay(c, "SELECT * FROM doc_bao_cao WHERE nap = ? ORDER BY loi IS NOT NULL, id DESC LIMIT 1", ds[0]["id"])
                kq["ai"] = None
                if ai:
                    x = json.loads(ai[0]["ket_qua"]) if ai[0]["ket_qua"] else {"canh_bao": [], "bo": []}
                    kq["canh_bao"] = sorted([*kq["canh_bao"], *x["canh_bao"]], key=lambda y: y["muc"] != "can_xu_ly")
                    kq["ai"] = {**{k: ai[0][k] for k in ("mo_hinh", "luc", "loi")}, "bo": x["bo"]}
                for x in kq["canh_bao"]:
                    x["ten"] = tinh.TEN_LOAI[x["loai"]]
                with tinh.loai_tien(self.tien_te(ma)):
                    kq["chu"] = tinh.chu_so(kq["so"])
                ra |= {"nap": {**{k: ds[0][k] for k in ("id", "ten", "bam", "ngay_xet", "nguoi", "luc")}, "du_lieu_thu": bool(ds[0]["du_lieu_thu"]), "bao_cao": tu[0] if tu else None}, "ket_qua": kq}
            return ra

    def cac_du_an(self):
        with self._mo() as c:
            ma = [r["ho_so"] for r in self._chay(c, "SELECT DISTINCT ho_so FROM hoi_dong WHERE ket_qua = 'duoc_chon' ORDER BY ho_so")]
            return [self.theo_doi(m) for m in ma if self.hoi_dong(m)["ket_qua"] == "duoc_chon"]
