"""Nhánh 6, phần sổ: quyết định hội đồng, thư nháp, người duyệt thư, việc cần làm. Không có hàm gửi thư."""
import json
import re
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import translate_text as dich  # noqa: E402
import letters as thu  # noqa: E402
from scoring_ledger import lap_ban  # noqa: E402
from score_sheets import SoPhieu  # noqa: E402
from call_ai import goi_gemini, kem_ten  # noqa: E402
from approval_ledger import viet  # noqa: E402
from ai_doc import _che  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from review_ledger import KHONG_SO, LoiCanDoc, LoiDaDoi, _bat_buoc, con_moi  # noqa: E402

BANG = {"hoi_dong": "id", "thu_duyet": "id", "viec": "id"}
MAY = "Medaka"
CHO_QUYET_LAI = "Hồ sơ hoặc điểm vừa có thay đổi sau quyết định này. Thư và việc bên dưới vẫn giữ nguyên. Muốn sửa hoặc duyệt thư thì người xem lỗi, và hội đồng nếu cần, quyết lại trước."
CHUA_DICH = "Câu này còn chữ tiếng Việt, trong khi thư viết bằng tiếng khác."
DUNG_SOM = ("khong_dat", "qua_han")


def _cau_hinh():
    return chuong_trinh.muc("thong-bao")


@lru_cache(1)
def _chu_chung():
    """Chữ dùng chung của chương trình: bộ luật, cấu hình, thư mẫu. Đội khác đặt tên trùng mấy chữ này thì không phải dấu hiệu nói về đội đó."""
    return " ".join([*(p.read_text(encoding="utf-8") for g in (duong_dan.KHUON, duong_dan.CAU_HINH) for p in sorted(g.rglob("*.json"))), *(thu.soan(k, "", "", "", "x", ["x"], date(2027, 1, 1), t) for t in dich.TIENG for k in thu.KET_QUA),
                     *(lap_ban.loi_van.thu("", ["x"], ["x"], date(2027, 1, 1), bc, t) for t in dich.TIENG for bc in (False, True))])


def _ngay(luc):
    return datetime.fromisoformat(luc).astimezone().date()


class SoBao(SoPhieu):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "notice_ledger.sql", BANG)

    # --- Quyết định của hội đồng, chỉ người ghi

    def can_cu(self, ma):
        """Hội đồng đang quyết dựa trên gì: (mã căn cứ, các kết quả được chọn), hoặc (None, lý do chưa quyết được).

        Một màn hình hỏi câu này nhiều lần cho cùng một hồ sơ, nên nhớ lại trong đúng giao dịch đang mở. Sổ vừa ghi thêm gì thì tính lại.
        """
        with self._mo() as c:
            nho = getattr(self._dang_mo, "can_cu", None)
            if not nho or nho[0] is not c or nho[1] != c.total_changes:
                nho = self._dang_mo.can_cu = (c, c.total_changes, {})
            if ma not in nho[2]:
                nho[2][ma] = self._tinh_can_cu(ma)
            return nho[2][ma]

    def _tinh_can_cu(self, ma):
        h = self.ho_so(ma)
        tt = h["trang_thai"]
        if tt in (*DUNG_SOM, "khong_dat_hoac_qua_han"):
            return h["quyet_dinh"][-1]["id"], [tt] if tt in DUNG_SOM else list(DUNG_SOM)
        if tt != "dat":
            return None, "Người xem lỗi chưa quyết xong hồ sơ này."
        d = self.diem(ma)
        if not d or d["trang_thai"] not in ("da_gop", "can_ban"):
            return None, "Chưa có điểm gộp dùng được."
        return d["id"], ["duoc_chon", "khong_duoc_chon"]

    def ghi_hoi_dong(self, ho_so, phien_ban, ket_qua, nguoi, ly_do, nguoi_phu_trach, phan_hoi="", du_lieu_thu=True, can_cu_da_xem=None, quyet_da_xem=None):
        """can_cu_da_xem, quyet_da_xem: mã điểm gộp và mã quyết định hội đồng cuối trên trang người quyết đang xem; đã khác thì từ chối."""
        nguoi, ly_do, phu_trach = _bat_buoc(nguoi, "tên người quyết"), _bat_buoc(ly_do, "lý do"), _bat_buoc(nguoi_phu_trach, "người phụ trách việc tiếp theo")
        phan_hoi = str(phan_hoi or "").strip()
        with self._mo() as c:
            self._dung_ban(ho_so, phien_ban)
            can_cu, duoc = self.can_cu(ho_so)
            if can_cu_da_xem is not None:
                truoc = self.hoi_dong(ho_so)
                if (can_cu_da_xem or None) != can_cu:
                    raise LoiDaDoi("Điểm hoặc kết quả xem lỗi của hồ sơ này vừa thay đổi sau khi bạn mở trang. Xem lại số mới rồi quyết.")
                if quyet_da_xem != (truoc and truoc["id"]):
                    raise LoiDaDoi(f"{truoc['nguoi']} vừa ghi quyết định “{thu.KET_QUA[truoc['ket_qua']]}” sau khi bạn mở trang. Xem lại rồi quyết.")
            if not can_cu:
                raise LoiSo(duoc)
            if ket_qua not in duoc:
                raise LoiSo("Kết quả này không hợp với bước hồ sơ đang ở. Chọn: " + " hoặc ".join(thu.KET_QUA[x] for x in duoc) + ".")
            ch = self._luat(ho_so)
            if not ch["gui_phan_hoi"] and phan_hoi:
                raise LoiSo("Thể lệ chương trình này không cho gửi lý do cho đội. Bỏ trống phần phản hồi.")
            if ch["gui_phan_hoi"] and ket_qua != "duoc_chon":
                _bat_buoc(phan_hoi, "phản hồi gửi đội")
            if loi := self._soat(ho_so, phan_hoi, ly_do):
                raise LoiSo("Phản hồi gửi đội " + "; ".join(loi) + ". Sửa lại rồi lưu.")
            truoc = self.hoi_dong(ho_so)
            # Quyết lại mà kết quả như cũ thì việc người đã sửa hoặc đã làm xong được giữ. Riêng thư là thư mới, phải duyệt và gửi lại.
            cu = {v["ma_viec"]: v for v in self._viec(c, "WHERE v.hoi_dong = ?", truoc["id"]) if v["nguoi"] != MAY} if truoc and truoc["ket_qua"] == ket_qua else {}
            hd, luc = _ma_moi(), bay_gio()
            self._them(c, "hoi_dong", id=hd, ho_so=ho_so, phien_ban=phien_ban, ket_qua=ket_qua, can_cu=can_cu, nguoi=nguoi, ly_do=ly_do, phan_hoi=phan_hoi or None, nguoi_phu_trach=phu_trach,
                       du_lieu_thu=int(du_lieu_thu), luc=luc)
            for v in _cau_hinh()["viec"]["duoc_chon" if ket_qua == "duoc_chon" else "khac"]:
                if v["ma"] != "lam_ro" or self._lam_ro(ho_so):
                    x = {"nguoi_phu_trach": phu_trach, "han": (_ngay(luc) + timedelta(days=v["ngay"])).isoformat(), "xong": 0, "nguoi": MAY}
                    if g := cu.get(v["ma"]):
                        x |= {"nguoi_phu_trach": g["nguoi_phu_trach"], "nguoi": g["nguoi"]} | ({} if v["ma"] == "gui_thu" else {"han": g["han"], "xong": int(g["xong"])})
                    self._them(c, "viec", id=_ma_moi(), hoi_dong=hd, ma_viec=v["ma"], noi_dung=v["noi_dung"], luc=luc, **x)
            return self.thong_bao(ho_so)

    def hoi_dong(self, ma):
        """Quyết định hội đồng cuối, kèm con_dung: căn cứ của nó có còn hiện hành không."""
        with self._mo() as c:
            ds = self._chay(c, "SELECT * FROM hoi_dong WHERE ho_so = ? ORDER BY id DESC LIMIT 1", ma)
            return {**ds[0], "con_dung": self.can_cu(ma)[0] == ds[0]["can_cu"]} if ds else None

    # --- Thư

    def _luat(self, ma):
        with self._mo():
            lan, _ = self.doc_bang_chung(ma, self.phien_ban_moi_nhat(ma))
            ch = _cau_hinh()
            if lan["khuon"] not in ch:
                raise LoiSo(f"Chưa có cấu hình thông báo cho chương trình {lan['khuon']}.")
            return {**ch[lan["khuon"]], "ten": lap_ban.khuon.nap(lan["khuon"])["ten"]}

    def _lam_ro(self, ma, ca_nguoi_them=True, tieng="vi"):
        h = self.ho_so(ma)
        # Thứ tự câu trong thư theo loại cảnh báo. Số cùng nằm một trang vẫn là hai số lệch nhau, nên đứng cùng nhóm với các mâu thuẫn khác dù mức chỉ là hỏi đội.
        muc = lap_ban.loi_van.MUC
        ds = sorted(h["canh_bao"], key=lambda x: (0 if x["cung_cho"] else muc.index(x["muc"]), not any(n["tep"] for n in x["nguon"]), x["id"]))
        return [dich.dich(x["hoi"], tieng) for x in ds if x["vao_thu"] and x["danh_gia"] and x["danh_gia"]["ket_qua"] in ("dung_la_loi", "hoi_doi")] + \
               [lap_ban.loi_van.loi_them(x, tieng) for x in h["nguoi_them"] if ca_nguoi_them]

    def _cung_doi(self, ma):
        """Các mã hồ sơ của cùng một đội với hồ sơ này."""
        return {ma}

    def _soat(self, ma, chu, *ly_do, tieng="vi"):
        return self._xet(ma, chu, *ly_do, tieng=tieng)[0]

    def _soat_het(self, ma, chu, mau, da_doc, da_duyet="", tieng="vi", goc=""):
        """Cho lần duyệt thư. Không mẫu nào bắt hết lời viết tự do, nên mọi câu không phải do máy soạn theo mẫu đều cần người duyệt đọc lại một lần.

        mau: các câu máy soạn theo mẫu từ hồ sơ của chính đội, đội đã biết nên không soát: "20/25 lớp" trong hồ sơ không phải là điểm.
        goc: thư máy soạn. Câu báo kết quả, hạn trả lời, dòng số lệch hay lời hội đồng mà bị xóa hẳn thì cũng phải hỏi.
        da_doc: các câu người duyệt đã xác nhận là không lộ gì. da_duyet: bản đã duyệt trước của chính thư này; câu cũ thì không hỏi lại, trừ câu đáng ngờ.
        """
        con = thu.ngoai_mau(chu, mau)
        loi, nghi = self._xet(ma, "\n".join(con), tieng=tieng)
        if loi:
            raise LoiSo("Chưa duyệt được, thư " + "; ".join(loi) + ".")
        for x in self._chua_dich(ma, chu, tieng):
            nghi[x] = f"{nghi[x]} {CHUA_DICH}" if x in nghi else CHUA_DICH
        cu, doc = set(thu.cac_cau(da_duyet)), set(da_doc or ())
        can = [x for x in [*nghi, *(x for x in con if x not in nghi and x not in cu)] if x not in doc]
        thieu = [x for x in thu.bi_xoa(goc, chu, mau, tieng) if x not in doc]
        if can or thieu:
            raise LoiCanDoc(can, {x: nghi[x] for x in can if x in nghi}, thieu)

    def _chua_dich(self, ma, chu, tieng):
        """Câu còn chữ tiếng Việt trong thư tiếng khác. Tên đội và lời trích trong ngoặc kép thì để nguyên là đúng."""
        ten = self.ho_so(ma)["ten"]
        return [x for x in thu.cac_cau(chu) if dich.con_viet(x.replace(ten, " "))] if tieng != "vi" else []

    def _xet(self, ma, chu, *ly_do, tieng="vi"):
        """(phải chặn, còn ngờ). Lấy từ sổ danh sách cấm để so. ly_do: lý do nội bộ đang được ghi cùng lúc. Kết quả soát không cho biết giám khảo nào chấm bao nhiêu."""
        with self._mo() as c:
            for x in self.ho_so(ma)["canh_bao"]:
                for cau in filter(None, (x["sua"], x["hoi"])) if x["vao_thu"] else ():
                    chu = chu.replace(dich.dich(cau, tieng), " ")
            gk = {r["t"] for r in self._chay(c, "SELECT giam_khao AS t FROM phieu_cham UNION SELECT ten FROM giam_khao")}
            kq = [json.loads(r["ket_qua"]) for r in self._chay(c, "SELECT ket_qua FROM lan_gop WHERE ho_so = ? AND ket_qua IS NOT NULL", ma)]
            tong = {float(k[x]) for k in kq for x in ("tong", "tong_thap", "tong_cao")}
            tung = {float(t[x]) for k in kq for t in k["tieu_chi"] for x in ("trung_binh", "thap", "cao")}
            for r in self._chay(c, "SELECT diem FROM phieu_cham WHERE ho_so = ?", ma):
                ds = [float(d) for d in json.loads(r["diem"]) if isinstance(d, (int, float)) and not isinstance(d, bool)]
                tung |= set(ds)
                tong.add(sum(ds))
            noi_bo = [*ly_do, *(r["ly_do"] for r in self._chay(c, "SELECT ly_do FROM hoi_dong WHERE ho_so = ?", ma)),
                      *(g["ly_do"] for r in self._chay(c, "SELECT giao FROM phan_cong WHERE ho_so = ?", ma) for g in json.loads(r["giao"]) if g["ly_do"])]
            rieng, khac, moi, ban = {}, set(), set(), {r["ho_so"]: r["p"] for r in self._chay(c, "SELECT ho_so, max(phien_ban) AS p FROM tep GROUP BY ho_so")}
            for r in self._chay(c, "SELECT DISTINCT t.ho_so, t.phien_ban, b.truong, b.gia_tri FROM bang_chung b JOIN tep t ON t.id = b.tep_id WHERE b.truong IN ('project_name', 'contact_email', 'danh_sach_thanh_vien') AND b.gia_tri IS NOT NULL"):
                # Tên người chỉ có một chữ thì dễ trùng chữ thường, không dùng để chặn.
                if r["truong"] != "danh_sach_thanh_vien" or " " in r["gia_tri"].strip():
                    rieng.setdefault(r["ho_so"], set()).add(r["gia_tri"])
                    if r["ho_so"] not in self._cung_doi(ma) and r.get("phien_ban") in (None, ban.get(r["ho_so"])):
                        moi.add(r["gia_tri"])
            cung = self._cung_doi(ma)
            for m in ban:
                if m not in cung:
                    # Mã không có số hay gạch nối, như "đội", thì trùng chữ thường nên không dùng để chặn.
                    khac |= {*rieng.get(m, ()), *([m] if re.search(r"[\d_-]", m) else [])}
                    moi.add(m)
            return thu.xet(chu, sorted(gk), sorted(khac), sorted(tong), sorted(tung), sorted(set(noi_bo)), {*cung, *(x for m in cung for x in rieng.get(m, ()))}, sorted({t["ten"] for k in kq for t in k["tieu_chi"]}),
                           chung=_chu_chung(), cua_minh=" ".join(str(d["chu"]) for d in self.dong(ma, ban[ma])), cu=khac - moi)

    def quyet(self, ho_so, phien_ban, nguoi, huong, ly_do, da_doc=(), **them):
        """Thư yêu cầu bổ sung cũng gửi cho đội, nên soát y như thư kết quả."""
        with self._mo():
            h = super().quyet(ho_so, phien_ban, nguoi, huong, ly_do, **them)
            if huong == "yeu_cau_bo_sung":
                q = h["quyet_dinh"][-1]
                t = lap_ban.loi_van.tieng_thu(q["thu_may"]) or "vi"
                self._soat_het(ho_so, q["thu_duyet"], "\n".join(thu.ngoai_mau(q["thu_may"], "\n".join(lap_ban.loi_van.loi_them(x, t) for x in h["nguoi_them"]))), da_doc, tieng=t, goc=q["thu_may"])
            return h

    def thong_bao(self, ma, tieng=None):
        """Mọi thứ phần thông báo cần. tieng: thứ tiếng của thư, bỏ trống thì theo thư đã duyệt, chưa duyệt thì theo tiếng đội viết hồ sơ. Căn cứ của quyết định vừa đổi thì chỉ còn thư đã duyệt để đọc, việc thì vẫn làm tiếp; hết khi hội đồng ghi quyết định khác."""
        with self._mo() as c:
            hd, (can_cu, duoc) = self.hoi_dong(ma), self.can_cu(ma)
            ra = {"ho_so": ma, "phien_ban": self.phien_ban_moi_nhat(ma), "can_cu": can_cu, "hoi_dong": hd, "chon_duoc": duoc if can_cu else [], "chua_quyet_duoc": None if can_cu else duoc, "thu": None, "thu_cu": None, "tam_dung": None, "viec": []}
            if not hd:
                return ra
            duyet = self._chay(c, "SELECT * FROM thu_duyet WHERE hoi_dong = ? ORDER BY id DESC LIMIT 1", hd["id"])
            ra["viec"] = self._viec(c, "WHERE v.hoi_dong = ?", hd["id"])
            if not hd["con_dung"]:
                return ra | {"thu_cu": duyet[0] if duyet else None, "tam_dung": CHO_QUYET_LAI}
            luat, h = self._luat(ma), self.ho_so(ma)
            han = _ngay(hd["luc"]) + timedelta(days=luat["xac_nhan_ngay" if hd["ket_qua"] == "duoc_chon" else "hoi_lai_ngay"])
            vao = self._vao_thu(ma, hd)
            nhap = self._nhap(c, "thu", ma, vao)
            t = tieng or (duyet and lap_ban.loi_van.tieng_thu(duyet[0]["thu_may"])) or self.tieng_ho_so(ma, ra["phien_ban"])
            may, mau, khung = self._ba_ban(ma, hd, h, luat, vao, nhap, han, t)
            ra["thu"] = {"tieng": t, "tieu_de": thu.TIEU_DE[t].format(ma=ma, ct=luat["ten"]), "may": may, "mau": mau, "khung": khung, "ai": nhap, "ai_viet_duoc": bool(vao["phan_hoi"] or vao["lam_ro"]), "dich": nhap["ket_qua"].get("dich", []) if nhap else [],
                         "chua_dich": self._chua_dich(ma, may, t), "loi": self._soat(ma, "\n".join(thu.ngoai_mau(may, khung)), tieng=t), "duyet": duyet[0] if duyet else None}
            return ra

    def _ba_ban(self, ma, hd, h, luat, vao, nhap, han, t):
        """Thư ở thứ tiếng t: (bản đang dùng, bản theo mẫu, phần do máy tự soạn). Lời AI viết lại thì lấy đúng bản dịch AI đã viết và máy đã kiểm; đoạn nào không có bản dịch thì dùng câu theo mẫu."""
        soan = lambda phan_hoi, lam_ro: thu.soan(hd["ket_qua"], ma, h["ten"], luat["ten"], phan_hoi, lam_ro, han, t)  # noqa: E731
        mau_ro = self._lam_ro(ma, tieng=t) if vao["lam_ro"] else []
        mau = may = soan(vao["phan_hoi"], mau_ro)
        if nhap:
            kq = nhap["ket_qua"]
            ban = lambda chu, goc: chu if t == "vi" else next((x[t] for x in kq.get("dich", []) if x.get("vi") == chu and x.get(t)), goc)  # noqa: E731
            may = soan(kq["phan_hoi"] and ban(kq["phan_hoi"], vao["phan_hoi"]), [ban(x, goc) for x, goc in zip(kq["lam_ro"], mau_ro)])
        # Phần máy tự soạn: thư không có lời hội đồng, lỗi người thêm hay câu AI viết lại.
        return may, mau, "\n".join([soan(None, self._lam_ro(ma, False, t) if vao["lam_ro"] else []), thu.LOI_THU[t]["phan_hoi"], thu.LOI_THU[t]["lam_ro"]])

    def thu_cac_tieng(self, ma, t=None):
        """Thư nháp ở cả ba thứ tiếng để người duyệt chọn: {tieng: {may, mau, chua_dich}}. Rỗng khi chưa có thư."""
        with self._mo():
            return {k: {x: b["thu"][x] for x in ("may", "mau", "chua_dich")} for k in dich.TIENG if (b := self.thong_bao(ma, k))["thu"]} if (t or self.thong_bao(ma))["thu"] else {}

    def _vao_thu(self, ma, hd):
        return {"hoi_dong": hd["id"], "phan_hoi": hd["phan_hoi"], "lam_ro": self._lam_ro(ma) if hd["ket_qua"] == "duoc_chon" else []}

    def viet_thu(self, ho_so, nguoi, goi=goi_gemini):
        """AI viết lại phần phản hồi và các điểm cần làm rõ. Không đưa cho AI lý do nội bộ, điểm hay tên giám khảo."""
        def lay_vao():
            with self._mo() as c:
                hd = self.hoi_dong(ho_so)
                if not hd or not hd["con_dung"]:
                    raise LoiSo("Chưa có quyết định của hội đồng nên chưa có thư.")
                if self._chay(c, "SELECT 1 FROM thu_duyet WHERE hoi_dong = ?", hd["id"]):
                    raise LoiSo("Thư này đã được duyệt nên AI không viết lại.")
                return self._vao_thu(ho_so, hd)

        def lam(v):
            kho = {}   # email và điện thoại được che trước khi gửi, viết xong thì trả lại
            kq = viet.thu(_che(v["phan_hoi"] or "", kho), [_che(x, kho) for x in v["lam_ro"]], lambda chu: self._soat(ho_so, chu), kem_ten(goi, self, ho_so))

            def tra_lai(s):
                for nhan, goc in kho.items():
                    s = s and s.replace(nhan, goc)
                return s
            return {**kq, "phan_hoi": tra_lai(kq["phan_hoi"]), "lam_ro": [tra_lai(x) for x in kq["lam_ro"]], "dich": [{t: tra_lai(s) for t, s in x.items()} for x in kq["dich"]]}
        self._viet_nhap("thu", ho_so, nguoi, lay_vao, lam)
        return self.thong_bao(ho_so)

    def duyet_thu(self, ho_so, hoi_dong, thu_may, noi_dung, nguoi, duyet_da_xem=KHONG_SO, da_doc=()):
        """Duyệt từng thư một. duyet_da_xem: mã bản đã duyệt mà trang đang hiện. Duyệt xong thư vẫn nằm trong sổ, người tự gửi bằng hộp thư của mình."""
        nguoi, noi_dung = _bat_buoc(nguoi, "tên người duyệt thư"), _bat_buoc(str(noi_dung or "").replace("\r\n", "\n"), "nội dung thư")
        with self._mo() as c:
            tieng = lap_ban.loi_van.tieng_thu(thu_may)
            t = self.thong_bao(ho_so, tieng)
            if not t["thu"]:
                raise LoiDaDoi(t["tam_dung"]) if t["hoi_dong"] else LoiSo("Chưa có quyết định của hội đồng nên chưa có thư để duyệt.")
            if t["hoi_dong"]["id"] != hoi_dong:
                raise LoiDaDoi(f"{t['hoi_dong']['nguoi']} vừa ghi quyết định mới của hội đồng, nên đây là thư khác. Đọc lại rồi duyệt.")
            if t["thu"]["may"] != thu_may:
                raise LoiDaDoi("Thư nháp vừa thay đổi. Đọc lại rồi duyệt.")
            truoc = t["thu"]["duyet"]
            if not truoc or truoc["thu"] != noi_dung:
                con_moi(truoc, duyet_da_xem, "duyệt một bản khác của thư này")
                self._soat_het(ho_so, noi_dung, t["thu"]["khung"], da_doc, truoc["thu"] if truoc else "", tieng or "vi", thu_may)
                self._them(c, "thu_duyet", id=_ma_moi(), hoi_dong=hoi_dong, thu_may=thu_may, thu=noi_dung, nguoi=nguoi, luc=bay_gio())
                for v in self._viec(c, "WHERE v.hoi_dong = ? AND v.ma_viec = 'gui_thu' AND v.xong = 1", hoi_dong):   # bản mới duyệt thì chưa ai gửi
                    self._them(c, "viec", id=_ma_moi(), hoi_dong=hoi_dong, ma_viec=v["ma_viec"], noi_dung=v["noi_dung"], nguoi_phu_trach=v["nguoi_phu_trach"], han=v["han"], xong=0, nguoi=nguoi, luc=bay_gio())
            return self.thong_bao(ho_so)

    # --- Việc cần làm

    def _viec(self, c, dieu_kien, *tham_so):
        ds = self._chay(c, "SELECT v.*, h.ho_so FROM viec v JOIN hoi_dong h ON h.id = v.hoi_dong " + dieu_kien + " AND NOT EXISTS "
                           "(SELECT 1 FROM viec s WHERE s.hoi_dong = v.hoi_dong AND s.ma_viec = v.ma_viec AND s.id > v.id) ORDER BY v.han, v.id", *tham_so)
        return [{**v, "xong": bool(v["xong"]), "tre": not v["xong"] and v["han"] < date.today().isoformat()} for v in ds]

    def viec_theo_doi(self):
        """Việc chưa xong của mọi hồ sơ, hạn gần nhất lên đầu. Hội đồng ghi quyết định khác thì việc của quyết định cũ không hiện."""
        with self._mo() as c:
            con = {r["id"] for r in self._chay(c, "SELECT max(id) AS id FROM hoi_dong GROUP BY ho_so")}
            return [v for v in self._viec(c, "WHERE v.xong = 0") if v["hoi_dong"] in con]

    def sua_viec(self, viec, nguoi, nguoi_phu_trach=None, han=None, xong=None):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            ds = self._viec(c, "WHERE v.id = ?", viec)
            if not ds:
                raise LoiDaDoi("Việc này vừa được người khác cập nhật. Mở lại để xem.")
            v = ds[0]
            if self.hoi_dong(v["ho_so"])["id"] != v["hoi_dong"]:
                raise LoiDaDoi("Hội đồng vừa ghi quyết định mới nên danh sách việc đã đổi. Mở lại để xem.")
            if han:
                try:
                    han = date.fromisoformat(han).isoformat()
                except ValueError as e:
                    raise LoiSo("Hạn phải là một ngày.") from e
            if v["ma_viec"] == "gui_thu" and xong and not self._chay(c, "SELECT 1 FROM thu_duyet WHERE hoi_dong = ? LIMIT 1", v["hoi_dong"]):
                raise LoiSo("Thư chưa được duyệt nên chưa thể ghi là đã gửi.")
            self._them(c, "viec", id=_ma_moi(), hoi_dong=v["hoi_dong"], ma_viec=v["ma_viec"], noi_dung=v["noi_dung"], nguoi_phu_trach=_bat_buoc(nguoi_phu_trach or v["nguoi_phu_trach"], "người phụ trách"),
                       han=han or v["han"], xong=int(v["xong"] if xong is None else xong), nguoi=nguoi, luc=bay_gio())
            return self.thong_bao(v["ho_so"])
