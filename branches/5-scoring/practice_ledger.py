"""Nhánh 5, lớp tập chấm: giám khảo chấm thử một bài mẫu, xem mình lệch với chuẩn ở tiêu chí nào, rồi mới chấm thật. Không AI.

Chuẩn do người phụ trách đặt. Giám khảo nộp điểm của mình rồi mới thấy chuẩn. Độ lệch chỉ để giám khảo tự xem lại cách hiểu tiêu chí: không sửa điểm thật, không loại ai, không vào thư hay báo cáo nào.
"""
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pypdfium2

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import pdf_lock as khoa_pdf  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import source_pages as trang_goc  # noqa: E402
from combine_scores import khoa as _khoa, la_so, tron  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from assignment_ledger import SoPhanCong  # noqa: E402
from review_ledger import LoiDaDoi, _bat_buoc  # noqa: E402

MAU = DAY / "practice"
BANG = {"tap_bai": "id", "tap_cai": "id", "tap_lam": "id", "tap_xem": "id"}


def _j(x):
    return json.dumps(x, ensure_ascii=False)


def mau_san(khuon):
    """Bài mẫu có sẵn, nếu chương trình này đã có điểm chuẩn đặt tay cho nó."""
    d = json.loads((MAU / "practice.json").read_text(encoding="utf-8"))
    return d if khuon in d["chuan"] else None


def so_lech(diem, chuan, tieu_chi, cau_hinh):
    """Lệch từng tiêu chí và tổng, dương là cao hơn chuẩn. nhieu: vượt đúng ngưỡng mà bước gộp điểm dùng để báo cần bàn."""
    ra = []
    for (ten, toi_da), d, c in zip(tieu_chi, diem, chuan, strict=True):
        lech = tron(Decimal(str(d)) - Decimal(str(c["diem"])))
        ra.append({"ten": ten, "toi_da": toi_da, "diem": d, "chuan": c["diem"], "lech": lech, "nhieu": abs(lech) * 100 > cau_hinh["lech_tieu_chi_phan_tram"] * toi_da})
    tong, goc = (tron(sum(Decimal(str(x)) for x in ds)) for ds in (diem, [c["diem"] for c in chuan]))
    return {"tieu_chi": ra, "tong": tong, "tong_chuan": goc, "lech_tong": (lt := tron(Decimal(str(tong)) - Decimal(str(goc)))), "nhieu_tong": abs(lt) > cau_hinh["lech_tong"]}


class SoTap(SoPhanCong):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "practice_ledger.sql", BANG)

    def tep_theo_bam(self, bam):
        """Bài mẫu nằm ngoài bảng tep, nhưng ảnh trang của nó vẫn mở như mọi tệp."""
        if t := super().tep_theo_bam(bam):
            return t
        with self._mo() as c:
            return next(({"ten": t["ten"], "bam": bam, "ho_so": None, "phien_ban": None} for r in self._chay(c, "SELECT tep FROM tap_bai ORDER BY id DESC") for t in json.loads(r["tep"]) if t["bam"] == bam), None)

    @staticmethod
    def _tieu_chi(khuon):
        return [[t["ten"], t["diem"]] for t in lap_ban.khuon.nap(khuon)["tieu_chi"]]

    def _bai(self, c, khuon):
        """Bài đang mở. Tiêu chí của chương trình đổi sau khi đặt chuẩn thì bài đó không dùng được nữa."""
        ds = self._chay(c, "SELECT * FROM tap_bai WHERE khuon = ? ORDER BY id DESC LIMIT 1", khuon)
        if not ds or json.loads(ds[0]["tieu_chi"]) != self._tieu_chi(khuon):
            return None
        b = {**ds[0], **{k: json.loads(ds[0][k]) for k in ("tep", "tieu_chi", "chuan")}, "du_lieu_thu": bool(ds[0]["du_lieu_thu"])}
        b["bat_buoc"] = bool(self._chay(c, "SELECT bat_buoc FROM tap_cai WHERE bai = ? ORDER BY id DESC LIMIT 1", b["id"])[0]["bat_buoc"])
        return b

    def _cac_bai_lam(self, c, bai):
        return {r["khoa"]: r for r in self._chay(c, "SELECT l.*, x.y_kien, x.luc AS luc_xem FROM tap_lam l LEFT JOIN tap_xem x ON x.lam = l.id WHERE l.bai = ? ORDER BY l.id", bai)}

    @staticmethod
    def _da_tap(r):
        return "chua_tap" if not r else "xong" if r["luc_xem"] else "chua_xem"

    # --- Đặt bài và chuẩn

    def dat_bai(self, ten, cac_tep, chuan, bat_buoc, nguoi, du_lieu_thu, khuon=chuong_trinh.DANG_CHAY):
        """cac_tep: [(tên, nội dung, tiếng hoặc None)]. chuan: theo thứ tự tiêu chí, [{diem, ly_do, nguon: [{tep, trang, trich}]}]."""
        nguoi, ten = _bat_buoc(nguoi, "tên bạn"), _bat_buoc(ten, "tên bài mẫu")
        tieu_chi, tep, chu = self._tieu_chi(khuon), [], {}
        if not cac_tep:
            raise LoiSo("Bài mẫu cần ít nhất một tệp PDF.")
        with self._mo() as c:
            for t, nd, tieng in cac_tep:
                t = Path(t).name
                bam = hashlib.sha256(nd).hexdigest()
                if t in chu:
                    raise LoiSo(f"Bài mẫu có hai tệp cùng tên {t}. Đổi tên một tệp.")
                if self._chay(c, "SELECT 1 FROM tep WHERE bam = ? LIMIT 1", bam):
                    raise LoiSo(f"{t} là tệp của một hồ sơ đang xét trong vòng này. Chọn hồ sơ khác để không gợi ý điểm cho hồ sơ thật.")
                chu[t] = self._doc_pdf(t, nd)
                self._luu_tep(bam, nd)
                tep.append({"ten": t, "bam": bam, "tieng": tieng})
            if len(chuan) != len(tieu_chi):
                raise LoiSo(f"Cần điểm chuẩn cho đủ {len(tieu_chi)} tiêu chí.")
            sach = [self._mot_chuan(x, tc, chu) for x, tc in zip(chuan, tieu_chi)]
            self._them(c, "tap_bai", id=(moi := _ma_moi()), ten=ten, tep=_j(tep), khuon=khuon, tieu_chi=_j(tieu_chi), chuan=_j(sach), du_lieu_thu=int(du_lieu_thu), nguoi=nguoi, luc=bay_gio())
            self._them(c, "tap_cai", id=_ma_moi(), bai=moi, bat_buoc=int(bat_buoc), nguoi=nguoi, luc=bay_gio())
        return self.lop_tap(khuon)

    @staticmethod
    def _doc_pdf(ten, nd):
        """Số trang. Slide thì người phụ trách lưu ra PDF trước, để máy không có LibreOffice vẫn mở được bài."""
        if not ten.lower().endswith(".pdf"):
            raise LoiSo(f"{ten} không phải PDF. Lưu tệp ra PDF rồi chọn lại.")
        try:
            with khoa_pdf.KHOA:
                pdf = pypdfium2.PdfDocument(nd)
                n = len(pdf)
                pdf.close()
        except pypdfium2.PdfiumError as e:
            raise LoiSo(f"Không mở được {ten}. Kiểm tra tệp có bị hỏng hay đặt mật khẩu không.") from e
        return n

    def _mot_chuan(self, x, tc, chu):
        ten, toi_da = tc
        if not la_so(x.get("diem")) or not 0 <= x["diem"] <= toi_da:
            raise LoiSo(f"Điểm chuẩn của “{ten}” phải là số từ 0 đến {toi_da}.")
        nguon = []
        for n in x.get("nguon") or []:
            if n["tep"] not in chu or not la_so(n.get("trang")) or not 1 <= n["trang"] <= chu[n["tep"]]:
                raise LoiSo(f"Trang làm căn cứ của “{ten}” không có trong bài mẫu.")
            nguon.append({"tep": n["tep"], "trang": int(n["trang"]), "trich": " ".join(str(n.get("trich") or "").split())})
        return {"diem": x["diem"], "ly_do": _bat_buoc(x.get("ly_do"), f"lý do của điểm chuẩn “{ten}”"), "nguon": nguon}

    def dat_mau_san(self, bat_buoc, nguoi, khuon=chuong_trinh.DANG_CHAY):
        if not (d := mau_san(khuon)):
            raise LoiSo("Chương trình này chưa có điểm chuẩn đặt sẵn. Chọn tệp của bạn rồi tự ghi điểm chuẩn.")
        return self.dat_bai(d["ten"], [(t["ten"], (MAU / t["ten"]).read_bytes(), t["tieng"]) for t in d["tep"]], d["chuan"][khuon], bat_buoc, nguoi, True, khuon)

    def cai_tap(self, bai, bat_buoc, nguoi, khuon=chuong_trinh.DANG_CHAY):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            b = self._dung_bai(c, bai, khuon)
            if b["bat_buoc"] != bool(bat_buoc):
                self._them(c, "tap_cai", id=_ma_moi(), bai=bai, bat_buoc=int(bat_buoc), nguoi=nguoi, luc=bay_gio())
        return self.lop_tap(khuon)

    def _dung_bai(self, c, bai, khuon):
        b = self._bai(c, khuon)
        if not b or b["id"] != bai:
            raise LoiDaDoi("Bài tập vừa được đổi. Tải lại trang để lấy bài mới.")
        return b

    # --- Giám khảo làm bài

    def lop_tap(self, khuon=chuong_trinh.DANG_CHAY):
        """Màn hình chung của lớp. Không có điểm chuẩn và không có độ lệch của ai, để người chưa chấm không thấy trước."""
        ch, y = chuong_trinh.muc("cham-diem", khuon), chuong_trinh.muc("tieu-chi", khuon) or []
        with self._mo() as c:
            b = self._bai(c, khuon)
            lam = self._cac_bai_lam(c, b["id"]) if b else {}
            return {"tieu_chi": [{"ten": t, "toi_da": d, "y": y[i]["y"] if i < len(y) else ""} for i, (t, d) in enumerate(self._tieu_chi(khuon))], "nguong": {"phan_tram": ch["lech_tieu_chi_phan_tram"], "tong": ch["lech_tong"]},
                    "co_mau_san": bool(mau_san(khuon)), "bai": b and {k: b[k] for k in ("id", "ten", "tep", "bat_buoc", "du_lieu_thu", "nguoi", "luc")},
                    "giam_khao": [{"khoa": g["khoa"], "ten": g["ten"], "trang_thai": self._da_tap(lam.get(g["khoa"]))} for g in self.cac_giam_khao()]}

    def nop_tap(self, bai, giam_khao, diem, ghi_chu, nguoi, khuon=chuong_trinh.DANG_CHAY):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            b = self._dung_bai(c, bai, khuon)
            if not (g := next((x for x in self.cac_giam_khao() if x["khoa"] == giam_khao), None)):
                raise LoiSo("Giám khảo này không còn trong danh sách.")
            if giam_khao in self._cac_bai_lam(c, bai):
                raise LoiSo(f"{g['ten']} đã chấm bài này và đã thấy điểm chuẩn, nên không chấm lại được.")
            n = len(b["tieu_chi"])
            if len(diem) != n or len(ghi_chu) != n:
                raise LoiSo(f"Cần chấm đủ {n} tiêu chí.")
            for (ten, toi_da), d in zip(b["tieu_chi"], diem):
                if not la_so(d) or not 0 <= d <= toi_da:
                    raise LoiSo(f"Điểm “{ten}” phải là số từ 0 đến {toi_da}.")
            self._them(c, "tap_lam", id=_ma_moi(), bai=bai, khoa=giam_khao, ten=g["ten"], diem=_j(diem), ghi_chu=_j([" ".join(str(x or "").split()) for x in ghi_chu]), nguoi=nguoi, luc=bay_gio())
            return self.ket_qua_tap(giam_khao, khuon)

    def ket_qua_tap(self, giam_khao, khuon=chuong_trinh.DANG_CHAY):
        """Bài của một giám khảo đặt cạnh chuẩn. Chưa nộp thì không trả gì về chuẩn."""
        with self._mo() as c:
            b = self._bai(c, khuon)
            if not b or not (r := self._cac_bai_lam(c, b["id"]).get(giam_khao)):
                raise LoiSo("Giám khảo này chưa nộp bài tập chấm. Điểm chuẩn chỉ hiện sau khi nộp.")
            kq = so_lech(json.loads(r["diem"]), b["chuan"], b["tieu_chi"], chuong_trinh.muc("cham-diem", khuon))
            for t, cu, gc in zip(kq["tieu_chi"], b["chuan"], json.loads(r["ghi_chu"])):
                t.update(ly_do=cu["ly_do"], ghi_chu=gc, nguon=self._nguon_tap(b, cu))
            return {"id": r["id"], "bai": b["id"], "khoa": giam_khao, "ten": r["ten"], "luc": r["luc"], "trang_thai": self._da_tap(r), "y_kien": r["y_kien"] or "", "nguoi_dat_chuan": b["nguoi"], **kq}

    @staticmethod
    def _nguon_tap(b, chuan):
        tep = {t["ten"]: t for t in b["tep"]}
        return [{"id": f"tap-{i}", **n, "vi_tri": f"trang {n['trang']}", "noi": f"{n['tep']} trang {n['trang']}", "bam": tep[n["tep"]]["bam"], "tieng": tep[n["tep"]]["tieng"], "goc": n["trich"]} for i, n in enumerate(chuan["nguon"])]

    def xem_xong_tap(self, lam, y_kien, nguoi, khuon=chuong_trinh.DANG_CHAY):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            b = self._bai(c, khuon)
            r = next((r for r in self._cac_bai_lam(c, b["id"]).values() if r["id"] == lam), None) if b else None
            if not r:
                raise LoiDaDoi("Bài tập vừa được đổi. Tải lại trang để lấy bài mới.")
            if not r["luc_xem"]:
                self._them(c, "tap_xem", id=_ma_moi(), lam=lam, y_kien=" ".join((y_kien or "").split()), nguoi=nguoi, luc=bay_gio())
            return self.ket_qua_tap(r["khoa"], khuon)

    # --- Người phụ trách xem cả lớp

    def ca_lop_tap(self, khuon=chuong_trinh.DANG_CHAY):
        """Ai lệch ở đâu, xếp theo tên. Nhiều người cùng lệch một phía ở một tiêu chí thì có thể mô tả tiêu chí hoặc điểm chuẩn chưa rõ."""
        ch = chuong_trinh.muc("cham-diem", khuon)
        with self._mo() as c:
            if not (b := self._bai(c, khuon)):
                raise LoiSo("Chưa mở bài tập chấm nào.")
            lam = [{"khoa": k, "ten": r["ten"], "trang_thai": self._da_tap(r), "y_kien": r["y_kien"] or "", **so_lech(json.loads(r["diem"]), b["chuan"], b["tieu_chi"], ch)} for k, r in sorted(self._cac_bai_lam(c, b["id"]).items(), key=lambda x: x[1]["ten"])]
            tieu_chi = []
            for i, (ten, toi_da) in enumerate(b["tieu_chi"]):
                nhieu = [x["tieu_chi"][i]["lech"] for x in lam if x["tieu_chi"][i]["nhieu"]]
                cao, thap = sum(x > 0 for x in nhieu), sum(x < 0 for x in nhieu)
                tieu_chi.append({"ten": ten, "toi_da": toi_da, "diem": b["chuan"][i]["diem"], "ly_do": b["chuan"][i]["ly_do"], "nguon": self._nguon_tap(b, b["chuan"][i]), "cao": cao, "thap": thap,
                                 "cung_phia": len(lam) >= 2 and max(cao, thap) * 2 > len(lam)})
            return {"bai": b["id"], "tieu_chi": tieu_chi, "lam": lam}

    # --- Nối vào bước phân công và nhận điểm thật

    def phan_cong(self, ma):
        p = super().phan_cong(ma)
        with self._mo() as c:
            b = self._bai(c, chuong_trinh.DANG_CHAY)
            lam = self._cac_bai_lam(c, b["id"]) if b else {}
        for x in p["giam_khao"]:
            x["tap"] = self._da_tap(lam.get(x["khoa"])) if b else None
        return {**p, "tap_bat_buoc": bool(b and b["bat_buoc"])}

    def soat_tap(self, ds, khuon):
        """Người phụ trách bắt tập trước thì phiếu của người chưa tập xong chưa được gộp. Nêu dòng, không nêu tên."""
        with self._mo() as c:
            b = self._bai(c, khuon)
            if not b or not b["bat_buoc"]:
                return []
            xong = {k for k, r in self._cac_bai_lam(c, b["id"]).items() if r["luc_xem"]}
            return [{"loai": "chua_tap", "noi": f"dòng {p['dong']}", "noi_dung": "giám khảo này chưa tập chấm xong. Tập xong rồi nạp lại bảng"} for p in ds if not p["quan_he"] and _khoa(p["giam_khao"]) not in xong]
