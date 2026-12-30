"""Nhánh 5, giám khảo chấm ngay trên màn hình. Mỗi người chỉ thấy hồ sơ giao cho mình và phiếu của chính mình.

Phiếu cuối cùng tới thì máy tự gộp, qua đúng các phép soát của bảng Excel. Không ai phải gom tệp hay chép điểm.
"""
import hashlib
import sys
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import json  # noqa: E402
import build_pack as lap_ban  # noqa: E402
from combine_scores import khoa as khoa_ten, la_so  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from scoring_ledger import SoCham, _j  # noqa: E402
from assignment_ledger import khai_da_xem  # noqa: E402
from review_ledger import LoiDaDoi, _bat_buoc  # noqa: E402

MAY, TEP_MAN_HINH = "Medaka", "phieu-tren-man-hinh-{}.json"


class LoiCoPhieu(LoiSo):
    """Nạp bảng điểm Excel lên hồ sơ đã có phiếu nộp trên màn hình. Người nạp xác nhận rồi mới ghi."""


class SoPhieu(SoCham):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "score_sheets.sql", {"phieu_nop": "id"})

    def _phieu(self, c, ma, duyet, giao, truoc="~"):
        """Phiếu màn hình mới nhất của từng người. Điểm chỉ tính trên bộ tài liệu đang dùng.
        Người đã khai có quan hệ mà ban tổ chức xem xong vẫn giao lại thì phải nộp phiếu mới. truoc: chỉ xem các phiếu có trước mã này."""
        da_xem = {g["khoa"]: khai_da_xem(g) for g in giao}
        moi = {r["khoa"]: r for r in self._chay(c, "SELECT * FROM phieu_nop WHERE ho_so = ? AND id < ? ORDER BY id", ma, truoc)}
        return {k: r for k, r in moi.items() if (r["quan_he"] or r["duyet_bo"] == duyet) and r["id"] > da_xem.get(k, "")}

    def _da_nop(self, c, p, b):
        """Như _phieu, và người đã khai có quan hệ bằng đường khác (bảng Excel, danh sách giám khảo, tên cũ) thì coi như đã nộp phiếu khai."""
        co, khong = self._phieu(c, p["ho_so"], b["duyet"], p["giao"]["ds"]), len(lap_ban.khuon.nap(b["khuon"])["tieu_chi"])
        return {**co, **{k: {"id": l["khi_cham"], "quan_he": 1, "diem": _j([None] * khong), "nhan_xet": _j([""] * khong), "luc": l["luc"]} for k, l in self.khai_con_chan(p).items() if k not in co or not co[k]["quan_he"]}}

    def _khai_khi_cham(self, c, ma):
        return [*({**r, "chu": "Giám khảo khai có quan hệ khi mở phiếu chấm", "noi": "phiếu chấm"} for r in self._chay(c, "SELECT id, khoa, ten, luc FROM phieu_nop WHERE ho_so = ? AND quan_he = 1", ma)),
                *({**r, "khoa": khoa_ten(r["ten"]), "chu": "Bảng điểm Excel ghi giám khảo có quan hệ với đội", "noi": "bảng điểm"} for r in self._chay(
                    c, "SELECT p.id, p.giam_khao AS ten, b.luc FROM phieu_cham p JOIN bang_cham b ON b.id = p.bang_cham WHERE p.ho_so = ? AND p.quan_he = 1 AND NOT (b.nguoi = ? AND b.ten = ?)", ma, MAY, TEP_MAN_HINH.format(ma)))]

    def _da_gop(self, ma):
        d = self.diem(ma)
        return bool(d and d["trang_thai"] in ("da_gop", "can_ban"))

    def diem(self, ma):
        """Thêm thay_phieu: bảng Excel này đã thay mấy phiếu trên màn hình, ai nạp, lúc nào. Đọc lại từ sổ nên lần nạp cũ cũng có; không nêu tên giám khảo."""
        with self._mo() as c:
            d = super().diem(ma)
            thay = self._bi_thay(c, ma, d) if d else {}
            return d and {**d, "thay_phieu": {"nguoi": d["nguoi"], "luc": d["luc"], "so_phieu": len(thay), "so_khai": sum(bool(r["quan_he"]) for r in thay.values())} if thay else None}

    def _bi_thay(self, c, ma, d):
        """{khóa: phiếu} đang có hiệu lực lúc bảng Excel của kết quả d được nạp đè lên."""
        if d["nguoi"] == MAY and d["tep"] == TEP_MAN_HINH.format(ma):
            return {}
        g = self._chay(c, "SELECT bang_cham, duyet_bo FROM lan_gop WHERE id = ?", d["id"])[0]
        giao = json.loads(self._chay(c, "SELECT giao FROM phan_cong WHERE ho_so = ? AND id < ? ORDER BY id DESC LIMIT 1", ma, g["bang_cham"])[0]["giao"])
        nop = self._phieu(c, ma, g["duyet_bo"], giao, g["bang_cham"])
        return {x["khoa"]: nop[x["khoa"]] for x in giao if x["khoa"] in nop}

    def _gop_cho_giam_khao(self, c, ma, cu):
        """da_gop, và bi_thay: lúc bảng Excel thay điểm của phiếu cu, hoặc None. Giám khảo cần biết điểm mình thấy không còn là điểm được tính."""
        d = self.diem(ma)
        gop = bool(d and d["trang_thai"] in ("da_gop", "can_ban"))
        thay = gop and cu and not cu["quan_he"] and cu["id"] in {r["id"] for r in self._bi_thay(c, ma, d).values()}
        return {"da_gop": gop, "bi_thay": d["luc"] if thay else None}

    def _duoc_cham(self, ma, khoa):
        """(phân công, giám khảo này trong phân công). Không được giao thì báo như hồ sơ không có, để không lộ hồ sơ nào đang ở đâu."""
        try:
            p = self.phan_cong(ma)
        except LoiSo:
            p = None
        g = next((g for g in p["giao"]["ds"] if g["khoa"] == khoa), None) if p and p["giao"] else None
        if not g:
            raise LoiSo("Hồ sơ này không được giao cho bạn.")
        return p, g

    def viec_cua_giam_khao(self, khoa):
        """Các hồ sơ đang giao cho một giám khảo và tình trạng phiếu của chính người đó."""
        with self._mo() as c:
            ma_giao = next((x["dang_giao"] for x in self.cac_giam_khao() if x["khoa"] == khoa), [])
            ra = []
            for ma in ma_giao:
                try:
                    p, _ = self._duoc_cham(ma, khoa)
                    b = self.bo_cho_giam_khao(ma)
                except LoiSo:   # hồ sơ vừa quay lại bước trước; mở lại được thì tự hiện
                    continue
                cua_toi = self._da_nop(c, p, b).get(khoa)
                ra.append({"ho_so": ma, "ten": self.ho_so(ma)["ten"], "phien_ban": p["phien_ban"], "cho_giao_lai": p["trang_thai"] != "da_phan_cong", **self._gop_cho_giam_khao(c, ma, cua_toi),
                           "da_nop": bool(cua_toi), "quan_he": bool(cua_toi and cua_toi["quan_he"]), "luc": cua_toi and cua_toi["luc"]})
            return ra

    def phieu_cua(self, ma, khoa):
        with self._mo() as c:
            p, g = self._duoc_cham(ma, khoa)
            b = self.bo_cho_giam_khao(ma)
            y = chuong_trinh.muc("tieu-chi", b["khuon"]) or []
            cu = self._da_nop(c, p, b).get(khoa)
            return {"ho_so": ma, "ten": self.ho_so(ma)["ten"], "phien_ban": p["phien_ban"], "giam_khao": g["ten"], "cho_giao_lai": p["trang_thai"] != "da_phan_cong", **self._gop_cho_giam_khao(c, ma, cu),
                    "tieu_chi": [{"ten": t["ten"], "toi_da": t["diem"], "y": y[i]["y"] if i < len(y) else ""} for i, t in enumerate(lap_ban.khuon.nap(b["khuon"])["tieu_chi"])],
                    "phieu": cu and {"id": cu["id"], "quan_he": bool(cu["quan_he"]), "diem": json.loads(cu["diem"]), "nhan_xet": json.loads(cu["nhan_xet"]), "luc": cu["luc"]}}

    def tien_do_phieu(self, ma):
        """Cho người phân công: ai chưa nộp để nhắc. Không có điểm của ai."""
        with self._mo() as c:
            p = self.phan_cong(ma)
            if not p["giao"]:
                return {"tong": 0, "da_nop": 0, "chua": []}
            co = self._da_nop(c, p, self.bo_cho_giam_khao(ma))
            chua = [g["ten"] for g in p["giao"]["ds"] if g["khoa"] not in co]
            return {"tong": len(p["giao"]["ds"]), "da_nop": len(p["giao"]["ds"]) - len(chua), "chua": chua, "khai": [g["ten"] for g in p["giao"]["ds"] if g["khoa"] in co and co[g["khoa"]]["quan_he"]]}

    def nop_phieu(self, ho_so, phien_ban, khoa, diem, nhan_xet, quan_he, nguoi):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        self.luat_khong_doi()
        with self._mo() as c:
            p, g = self._duoc_cham(ho_so, khoa)
            if p["phien_ban"] != phien_ban:
                raise LoiDaDoi(f"Hồ sơ đã có phiên bản {p['phien_ban']}. Mở lại để đọc bản mới rồi chấm.")
            if p["trang_thai"] != "da_phan_cong":
                raise LoiSo("Phân công của hồ sơ này đang được xem lại nên chưa nhận phiếu. Ban tổ chức xong thì bạn nộp được.")
            if self._da_gop(ho_so):
                if self.diem(ho_so)["nguoi"] != MAY:
                    raise LoiSo("Ban tổ chức đã nạp bảng điểm Excel cho hồ sơ này, điểm trong bảng đó thay cho phiếu trên màn hình. Cần sửa thì báo ban tổ chức.")
                raise LoiSo("Điểm của hồ sơ này đã gộp nên không đổi được phiếu nữa. Cần sửa thì báo ban tổ chức.")
            b = self.bo_cho_giam_khao(ho_so)
            cu = self._da_nop(c, p, b).get(khoa)
            if cu and cu["quan_he"] and not quan_he:
                raise LoiSo("Bạn đã khai có quan hệ với đội này nên phiếu chấm không được nhận. Khai nhầm thì báo ban tổ chức xem lại phân công.")
            tc = lap_ban.khuon.nap(b["khuon"])["tieu_chi"]
            nx = [" ".join(str(x or "").split()) for x in nhan_xet]
            if quan_he:
                diem, nx = [None] * len(tc), [""] * len(tc)
            elif self.soat_tap([{"dong": 1, "giam_khao": g["ten"], "quan_he": False}], b["khuon"]):
                raise LoiSo("Bạn chưa làm xong bài tập chấm. Làm xong bài đó rồi nộp phiếu.")
            if len(diem) != len(tc) or len(nx) != len(tc):
                raise LoiSo(f"Cần chấm đủ {len(tc)} tiêu chí.")
            for t, d in zip(tc, diem):
                if not quan_he and (not la_so(d) or not 0 <= d <= t["diem"]):
                    raise LoiSo(f"Điểm “{t['ten']}” phải là số từ 0 đến {t['diem']}.")
            self._them(c, "phieu_nop", id=_ma_moi(), ho_so=ho_so, phien_ban=phien_ban, duyet_bo=b["duyet"], khoa=khoa, ten=g["ten"], quan_he=int(bool(quan_he)), diem=_j(diem), nhan_xet=_j(nx), nguoi=nguoi, luc=bay_gio())
            self._gop_khi_du(c, ho_so, p, b)
            return self.phieu_cua(ho_so, khoa)

    def giao(self, ho_so, *a, **k):
        """Bỏ người chưa nộp phiếu ra khỏi phân công thì những phiếu còn lại có thể đã đủ, nên thử gộp luôn."""
        with self._mo() as c:
            p = super().giao(ho_so, *a, **k)
            if p["trang_thai"] == "da_phan_cong" and not self._da_gop(ho_so):
                b = self.bo_cho_giam_khao(ho_so)
                if self._da_nop(c, p, b):
                    self._gop_khi_du(c, ho_so, p, b)
            return p

    def nap_bang(self, ten, noi_dung, nguoi, du_lieu_thu, khuon=chuong_trinh.DANG_CHAY, thay_phieu=False):
        """Bảng Excel không được lặng lẽ thay phiếu giám khảo đã tự nộp trên màn hình."""
        with self._mo() as c:
            kq = super().nap_bang(ten, noi_dung, nguoi, du_lieu_thu, khuon)
            co = {ma: d["thay_phieu"] for ma, d in kq["ho_so"].items() if d["thay_phieu"]}
            khai = [f"{r['giam_khao']} ({ma})" for ma in kq["ho_so"] for chan in [self.khai_con_chan(self.phan_cong(ma))]   # bảng ghi "không" cho người đã khai "có"
                    for r in self._chay(c, "SELECT giam_khao FROM phieu_cham WHERE bang_cham = ? AND ho_so = ? AND quan_he = 0 ORDER BY id", kq["bang"], ma) if khoa_ten(r["giam_khao"]) in chan]
            if (co or khai) and not thay_phieu:   # ném lỗi thì cả lần nạp được trả lại
                raise LoiCoPhieu("Chưa nạp." + (f" Hồ sơ {', '.join(co)} đã có phiếu giám khảo tự nộp trên màn hình. Nạp bảng này sẽ thay điểm của các phiếu đó." if co else "")
                                 + (f" Đã khai có quan hệ với đội nên điểm trong bảng vẫn không được tính: {', '.join(khai)}." if khai else ""))
            return kq

    def _gop_khi_du(self, c, ma, p, b):
        co = self._da_nop(c, p, b)
        if any(g["khoa"] not in co for g in p["giao"]["ds"]):
            return
        ds = []
        for i, g in enumerate(p["giao"]["ds"], 1):
            r = co[g["khoa"]]
            d = json.loads(r["diem"])
            ds.append({"dong": i, "giam_khao": g["ten"], "quan_he": bool(r["quan_he"]), "diem": d, "nhan_xet": json.loads(r["nhan_xet"]), "tong_ghi": None if r["quan_he"] else sum(d)})
        nd = _j({"ho_so": ma, "phieu": ds}).encode()
        bam, thu = hashlib.sha256(nd).hexdigest(), any(x["du_lieu_thu"] for x in p["giam_khao"] if x["khoa"] in co)
        self._luu_tep(bam, nd)
        self._vao_bang(c, TEP_MAN_HINH.format(ma), bam, {ma: ds}, {}, MAY, thu, b["khuon"])
