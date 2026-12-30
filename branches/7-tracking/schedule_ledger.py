"""Nhánh 7, phần sổ của lịch báo cáo và đợt tiền.

Người lập và duyệt lịch ngay khi dự án được chọn. Báo cáo đi đúng đường cũ (nhánh 1, 2, 3 rồi người xem lỗi), lịch chỉ đọc kết quả ở đó. Nhận đủ báo cáo thì đợt tiền chờ người duyệt; người bấm mới tính.
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import translate_text as dich  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import payment_schedule as tinh_lich  # noqa: E402
from notice_ledger import SoBao, _ngay, lap_ban  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from review_ledger import KHONG_SO, LoiDaDoi, _bat_buoc  # noqa: E402

gon = tinh_lich.gon


def _j(x):
    return json.dumps(x, ensure_ascii=False)


def mau():
    """Mẫu lịch của chương trình đang chạy, hoặc mẫu chung nếu bộ luật không nói gì về đợt tiền."""
    rieng = chuong_trinh.muc("lich-tien", chuong_trinh.DANG_CHAY)
    return {**(rieng or chuong_trinh.muc("lich-tien")["mac_dinh"]), "rieng": bool(rieng)}


def nhac_ngay():
    return chuong_trinh.muc("theo-doi")["sap_toi_han_ngay"]


class SoLich(SoBao):
    """Đứng giữa SoBao và SoTheoDoi: phần nhận báo cáo (cac_ma_bao_cao, _duoc_chon) nằm ở lớp con SoTheoDoi."""

    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "schedule_ledger.sql", {"lich_tien": "id", "quyet_dot": "id", "thu_nhac": "id"})

    # --- Đọc

    def _cac_lich(self, c, ma):
        return [{**r, "lich": json.loads(r["lich"])} for r in self._chay(c, "SELECT * FROM lich_tien WHERE ho_so = ? ORDER BY id", ma)]

    def _quyet_dot(self, c, ma):
        return [{**r, "thieu": json.loads(r["thieu"])} for r in self._chay(c, "SELECT * FROM quyet_dot WHERE ho_so = ? ORDER BY id", ma)]

    def _bao_cao_theo_ky(self, c, ma):
        """{tên kỳ đã gọn: báo cáo}. Ngày nộp là ngày sổ nhận bản đầu tiên, không phải ngày đội tự ghi."""
        ra = {}
        for r in self.cac_ma_bao_cao(ma):
            nop = [x["luc"] for x in self._chay(c, "SELECT luc FROM nop_bao_cao WHERE ho_so = ? ORDER BY id", r["ma"])]
            h = self.ho_so(r["ma"])
            ra[gon(r["ky"])] = {"ma": r["ma"], "ky": r["ky"], "trang_thai": h["trang_thai"], "nop": _ngay(nop[0]), "nop_cuoi": _ngay(nop[-1]), "luc": nop[0],
                                "nhan": _ngay(h["quyet_dinh"][-1]["luc"]) if h["quyet_dinh"] else None, "quyet": h["quyet_dinh"][-1] if h["quyet_dinh"] else None, "han_bo_sung": h["bo_sung"]["han"]}
        return ra

    def tien_te(self, ma):
        """Loại tiền của dự án: theo lịch đã duyệt, chưa có lịch thì theo bộ luật, không có nữa thì là tiền đồng."""
        with self._mo() as c:
            ds = self._cac_lich(c, ma)
            return ds[-1]["lich"]["tien_te"] if ds else (chuong_trinh.muc("lich-tien", chuong_trinh.DANG_CHAY) or {}).get("tien_te", "VND")

    def lich(self, ma, hom_nay=None):
        """Mọi thứ màn hình Đợt tiền cần cho một dự án đã được chọn. Chưa lập lịch thì lich là None và viec rỗng."""
        hom_nay = hom_nay or date.today()
        with self._mo() as c:
            hd, h = self._duoc_chon(ma), self.ho_so(ma)
            cac, bc = self._cac_lich(c, ma), self._bao_cao_theo_ky(c, ma)
            xin = {}   # hai tệp ghi cùng một số thì là một số có hai chỗ, không phải hai số khác nhau
            for x in self._goc(ma, hd["phien_ban"]).get("total_budget", []):
                xin.setdefault(x["gia_tri"], []).append(x["noi"])
            xin = [{"chu": lap_ban.loi_van.gia_tri("total_budget", v), "gia_tri": v, "noi": ", ".join(dict.fromkeys(noi))} for v, noi in xin.items()]
            ra = {"ho_so": ma, "ten": h["ten"], "nguoi_phu_trach": hd["nguoi_phu_trach"], "du_lieu_thu": bool(hd["du_lieu_thu"]), "can_quyet_lai": not hd["con_dung"], "xin": xin, "chon_luc": hd["luc"],
                  "lich": None, "dot": [], "ky": [], "viec": [], "tien": None, "khac_doi": [], "ngoai_lich": [x["ky"] for x in bc.values()], "lich_su": []}
            if not cac:
                return ra
            nay, qd = cac[-1], self._quyet_dot(c, ma)
            ra |= tinh_lich.xem(nay["lich"], qd, bc, hom_nay, nhac_ngay(), hd["nguoi_phu_trach"])
            ra["lich"] = {"id": nay["id"], "lan": len(cac), "nguoi": nay["nguoi"], "luc": nay["luc"], "ly_do": nay["ly_do"], **{k: nay["lich"][k] for k in ("bat_dau", "tien_te", "tong")}}
            ten = {gon(x["ten"]) for x in nay["lich"]["ky"]}
            ra["ngoai_lich"] = [x["ky"] for k, x in bc.items() if k not in ten]
            nhac = {gon(r["ky"]): r for r in self._chay(c, "SELECT * FROM thu_nhac WHERE ho_so = ? ORDER BY id", ma)}
            for k in ra["ky"]:
                r = nhac.get(gon(k["ten"]))
                k["nhac"] = r and {x: r[x] for x in ("thu", "nguoi", "luc")}
                dot = next((x["ten"] for x in ra["dot"] if x["ma"] == k["dot"]), None)
                k["thu_cac"] = {t: tinh_lich.thu_nhac(h["ten"], k, dot, t) for t in dich.TIENG} if k["trang_thai"] in ("tre", "sap_toi") else {}
                k["thu_may"] = k["thu_cac"].get(self.tieng_ho_so(ma, hd["phien_ban"]))
            nap = self._chay(c, "SELECT n.ket_qua, n.ngay_xet FROM nap_theo_doi n JOIN hoi_dong h ON h.id = n.hoi_dong WHERE h.ho_so = ? ORDER BY n.id DESC LIMIT 1", ma)
            if nap:
                ra["khac_doi"] = tinh_lich.so_voi_doi(ra["dot"], json.loads(nap[0]["ket_qua"]).get("dot_doi_ghi", []), nap[0]["ngay_xet"], nay["lich"]["tien_te"])
            ra["lich_su"] = self._lich_su(c, ma, cac, qd, bc)
            return ra

    def _lich_su(self, c, ma, cac, qd, bc):
        """Nhật ký để người kiểm toán đọc: việc gì, ai làm, lúc nào. Mới nhất lên đầu."""
        ten = {x["ma"]: x["ten"] for r in cac for x in r["lich"]["dot"]}
        ra = [{"luc": r["luc"], "nguoi": r["nguoi"], "viec": "Lập lịch" if not i else "Đổi lịch", "chu": "", "ly_do": r["ly_do"]} for i, r in enumerate(cac)]
        ra += [{"luc": r["luc"], "nguoi": r["nguoi"], "viec": tinh_lich.VIEC[r["viec"]], "chu": ten[r["dot"]] + (f", chuyển ngày {tinh_lich._ngay(r['ngay'])}" if r["ngay"] else ""), "ly_do": r["ly_do"]} for r in qd]
        ra += [{"luc": r["luc"], "nguoi": r["nguoi"], "viec": "Duyệt thư nhắc", "chu": r["ky"], "ly_do": None} for r in self._chay(c, "SELECT * FROM thu_nhac WHERE ho_so = ? ORDER BY id", ma)]
        for x in bc.values():
            nop = self._chay(c, "SELECT phien_ban, luc, nguoi FROM nop_bao_cao WHERE ho_so = ? ORDER BY id", x["ma"])
            ra += [{"luc": r["luc"], "nguoi": r["nguoi"], "viec": "Nộp báo cáo" if not i else "Nộp bản bổ sung", "chu": x["ky"], "ly_do": None} for i, r in enumerate(nop)]
            ra += [{"luc": q["luc"], "nguoi": q["nguoi"], "viec": "Nhận báo cáo" if q["huong"] == "bao_cao_sau_xet_chon" else "Yêu cầu bổ sung", "chu": x["ky"], "ly_do": None}
                   for q in self._chay(c, "SELECT luc, nguoi, huong FROM quyet_dinh WHERE ho_so = ? ORDER BY id", x["ma"])]
        return sorted(ra, key=lambda x: datetime.fromisoformat(x["luc"]), reverse=True)

    def cac_lich(self, hom_nay=None):
        """Mọi dự án đang được chọn. Dự án có việc gấp lên trước, rồi tới dự án chưa có lịch."""
        with self._mo() as c:
            ma = [r["ho_so"] for r in self._chay(c, "SELECT ho_so, ket_qua FROM hoi_dong h WHERE id = (SELECT max(id) FROM hoi_dong WHERE ho_so = h.ho_so) ORDER BY ho_so") if r["ket_qua"] == "duoc_chon"]
        ds = [d for m in ma if (d := self._neu_con_chon(m, hom_nay))]   # mỗi dự án một giao dịch riêng, để người khác không phải chờ cả danh sách mới ghi được
        ds.sort(key=lambda d: (0 if any(v["gap"] for v in d["viec"]) else 1 if d["viec"] else 2 if not d["lich"] else 3, d["ho_so"]))
        tong = {}
        for d in ds:
            if d["lich"]:
                t = tong.setdefault(d["lich"]["tien_te"], {"tong": 0, "da_chuyen": 0, "da_duyet": 0, "cho_duyet": 0, "so_du_an": 0})
                t["so_du_an"] += 1
                for k in ("tong", "da_chuyen", "da_duyet", "cho_duyet"):
                    t[k] += d["tien"][k]
        return {"hom_nay": (hom_nay or date.today()).isoformat(), "nhac_ngay": nhac_ngay(), "mau": mau(), "du_an": ds,
                "tong": [{"tien_te": te, "so_du_an": t["so_du_an"], **{k: tinh_lich.tien(t[k], te) for k in ("tong", "da_chuyen", "da_duyet", "cho_duyet")}} for te, t in sorted(tong.items())]}

    def _neu_con_chon(self, ma, hom_nay):
        """Hội đồng có thể vừa đổi quyết định trong lúc danh sách đang mở. Dự án đó rời danh sách, không làm hỏng cả màn hình."""
        with self._mo():
            return self.lich(ma, hom_nay) if self.hoi_dong(ma)["ket_qua"] == "duoc_chon" else None

    # --- Lập lịch

    def nhap_lich(self, tong, tien_te, bat_dau):
        """Bản nháp theo mẫu. Không ghi gì."""
        m, ngay = mau(), tinh_lich.la_ngay(bat_dau)
        if not tinh_lich.la_so(tong) or tong <= 0 or not ngay:
            raise LoiSo("Điền tổng tiền tài trợ và chọn ngày bắt đầu trước.")
        if tong > 1e15 or not 2000 <= ngay.year <= 2100:
            raise LoiSo("Ngày bắt đầu hoặc tổng tiền nằm ngoài khoảng máy tính được.")
        return tinh_lich.tu_mau({**m, "tien_te": str(tien_te or m["tien_te"]).strip().upper()}, tong, ngay)

    def duyet_lich(self, ho_so, lich, nguoi, ly_do="", lich_da_xem=KHONG_SO):
        nguoi = _bat_buoc(nguoi, "tên người duyệt lịch")
        with self._mo() as c:
            self.luat_khong_doi()
            hd, cac = self._duoc_chon(ho_so), self._cac_lich(c, ho_so)
            nay = cac[-1] if cac else None
            if lich_da_xem is not KHONG_SO and (nay and nay["id"]) != (lich_da_xem or None):
                raise LoiDaDoi(f"{nay['nguoi']} vừa duyệt một lịch khác sau khi bạn mở trang này. Đọc lại rồi sửa tiếp.")
            moi, loi = tinh_lich.chuan(lich, nay and nay["lich"], {x["ma"] for r in cac for x in r["lich"]["dot"]})
            if moi and nay:
                qd = self._quyet_dot(c, ho_so)
                giu = {x for x in {s["dot"] for s in qd} if any(s["viec"] == "duyet" for s in tinh_lich.con_hieu_luc([s for s in qd if s["dot"] == x]))}
                loi += tinh_lich.doi_duoc(nay["lich"], moi, giu, set(self._bao_cao_theo_ky(c, ho_so)))
            if loi:
                raise LoiSo("Chưa duyệt được lịch. " + " ".join(loi))
            if nay and moi == nay["lich"]:
                return self.lich(ho_so)
            ly_do = _bat_buoc(ly_do, "lý do đổi lịch") if nay else str(ly_do or "").strip()
            self._them(c, "lich_tien", id=_ma_moi(), ho_so=ho_so, hoi_dong=hd["id"], lich=_j(moi), ly_do=ly_do or None, nguoi=nguoi, luc=bay_gio())
            # Lập xong lịch là làm xong việc “Chốt cột mốc và lịch giải ngân với đội” trong danh sách việc ở bước 9.
            if v := next((v for v in self._viec(c, "WHERE v.hoi_dong = ?", hd["id"]) if v["ma_viec"] == "ke_hoach" and not v["xong"]), None):
                self.sua_viec(v["id"], nguoi, xong=True)
            return self.lich(ho_so)

    # --- Người quyết từng đợt tiền

    def quyet_dot(self, ho_so, dot, viec, nguoi, ly_do="", ngay=None, chung_tu="", da_xem=KHONG_SO, lich_da_xem=KHONG_SO, hom_nay=None):
        """da_xem: mã lần ghi cuối của đợt này mà trang đang hiện. Medaka chỉ ghi lại điều người đã quyết; việc chuyển tiền làm ở ngân hàng."""
        nguoi, ly_do = _bat_buoc(nguoi, "tên người quyết"), str(ly_do or "").strip()
        with self._mo() as c:
            self.luat_khong_doi()
            d = self.lich(ho_so, hom_nay)
            x = next((x for x in d["dot"] if x["ma"] == dot), None)
            if not d["lich"] or not x:
                raise LoiDaDoi("Đợt tiền này không còn trong lịch. Mở lại để xem.")
            if lich_da_xem is not KHONG_SO and lich_da_xem != d["lich"]["id"] or da_xem is not KHONG_SO and (x["ghi"] and x["ghi"]["id"]) != (da_xem or None):
                raise LoiDaDoi("Đợt tiền này vừa được người khác cập nhật. Đọc lại rồi quyết.")
            if viec == "duyet" and x["thieu"]:
                raise LoiSo(f"Chưa duyệt được {x['ten']} vì chưa nhận xong {', '.join(x['thieu'])}.")
            if viec == "duyet" and x["cho_dot"]:
                raise LoiSo(f"Chưa duyệt được {x['ten']} vì {x['cho_dot']} chưa được duyệt.")
            if viec not in x["duoc"]:
                raise LoiSo(f"{x['ten']} chưa ở bước này. Ghi được: " + " hoặc ".join(tinh_lich.VIEC[v] for v in x["duoc"]) + ".")
            if viec in ("giu", "rut"):
                _bat_buoc(ly_do, "lý do")
            ngay_chuyen = None
            if viec == "da_chuyen":
                if not (n := tinh_lich.la_ngay(ngay)) or n > (hom_nay or date.today()):
                    raise LoiSo("Chọn ngày đã chuyển tiền, không phải ngày trong tương lai.")
                ngay_chuyen, chung_tu = n.isoformat(), _bat_buoc(chung_tu, "số chứng từ chuyển tiền")
            self._them(c, "quyet_dot", id=_ma_moi(), ho_so=ho_so, lich=d["lich"]["id"], dot=dot, viec=viec, tien=x["tien"], ngay=ngay_chuyen, chung_tu=str(chung_tu).strip() or None if viec == "da_chuyen" else None,
                       ly_do=ly_do or None, thieu=_j(x["thieu"]), nguoi=nguoi, luc=bay_gio())
            return self.lich(ho_so, hom_nay)

    # --- Thư nhắc báo cáo

    def duyet_nhac(self, ho_so, ky, thu_may, noi_dung, nguoi, da_doc=(), hom_nay=None):
        """Người đọc, sửa và duyệt từng thư nhắc, rồi tự gửi bằng hộp thư của mình. Soát như mọi thư gửi cho đội."""
        nguoi, noi_dung = _bat_buoc(nguoi, "tên người duyệt thư"), _bat_buoc(str(noi_dung or "").replace("\r\n", "\n"), "nội dung thư")
        with self._mo() as c:
            self.luat_khong_doi()
            d = self.lich(ho_so, hom_nay)
            k = next((k for k in d["ky"] if gon(k["ten"]) == gon(ky)), None)
            if not k or not k["thu_may"]:
                raise LoiDaDoi("Kỳ báo cáo này không cần nhắc nữa. Mở lại để xem.")
            tieng = next((t for t, x in k["thu_cac"].items() if x == thu_may), None)
            if not tieng:
                raise LoiDaDoi("Thư nhắc vừa thay đổi theo lịch. Đọc lại rồi duyệt.")
            if not k["nhac"] or k["nhac"]["thu"] != noi_dung:
                self._soat_het(ho_so, noi_dung, thu_may, da_doc, k["nhac"]["thu"] if k["nhac"] else "", tieng, thu_may)
                self._them(c, "thu_nhac", id=_ma_moi(), ho_so=ho_so, lich=d["lich"]["id"], ky=k["ten"], thu_may=thu_may, thu=noi_dung, nguoi=nguoi, luc=bay_gio())
            return self.lich(ho_so, hom_nay)
