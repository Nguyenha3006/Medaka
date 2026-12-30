"""Sổ hồ sơ cộng phần của người xem lỗi. Dùng lại SoCai đã khóa, chỉ thêm bảng mới."""
import hashlib
import json
import re
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
import nhanh  # noqa: E402
from so_cai import HUONG, LoiSo, SoCai, _ma_moi, _tach_lenh, bay_gio  # noqa: E402

import translate_text as dich  # noqa: E402
import wording as loi_van  # noqa: E402

KET_QUA = {"dung_la_loi": "Đúng là lỗi", "hoi_doi": "Hỏi đội", "bao_nham": "Báo nhầm", "khong_cua_doi": "Không phải số của đội"}
BANG = {"danh_gia": "id", "so_khong_cua_doi": "id", "loi_nguoi_them": "id", "rut_loi_them": "loi", "quyet_dinh_them": "quyet_dinh"}


class LoiDaDoi(LoiSo):
    """Người bấm đang nhìn trang cũ: có người vừa ghi thêm sau khi trang được mở. Màn hình tải lại rồi mới cho quyết."""


class LoiCanDoc(LoiSo):
    """Có câu không phải của thư mẫu. Người duyệt đọc lại từng câu trong .cau rồi xác nhận, hoặc sửa. .vi_sao: {câu: lý do máy thấy đáng ngờ}."""

    def __init__(self, cau, vi_sao=(), thieu=()):
        """thieu: các câu quan trọng của thư mẫu, như câu báo kết quả hay hạn trả lời, mà bản sắp duyệt không còn."""
        self.cau, self.vi_sao = [*cau, *thieu], {**dict(vi_sao), **dict.fromkeys(thieu, "Câu này của thư mẫu đã bị xóa. Đội sẽ không biết điều này. Xác nhận nếu đúng là muốn bỏ.")}
        ke = lambda ds, kem: " ".join(f"“{x}”" + (f" ({self.vi_sao[x]})" if kem and x in self.vi_sao else "") for x in ds)  # noqa: E731
        super().__init__("Chưa ghi. " + " ".join(filter(None, (
            f"Có {len(cau)} câu không có trong thư mẫu. Đọc lại, chắc là không lộ điểm, thứ hạng, ý giám khảo hay chuyện đội khác thì xác nhận, không thì sửa: {ke(cau, True)}" if cau else "",
            f"Thư mẫu có {len(thieu)} câu quan trọng đã bị xóa. Thêm lại, hoặc xác nhận là muốn bỏ: {ke(thieu, False)}" if thieu else ""))))


KHONG_MO_ANH = "không mở được ảnh trên trang này"
KHONG_SO = object()   # mã gọi thẳng, không qua trang nào, nên không có gì để so


def con_moi(hien_co, da_xem, chu):
    """hien_co: bản ghi đang có hiệu lực, hoặc None. da_xem: mã bản ghi mà trang của người bấm đang hiện, None là trang chưa thấy bản nào."""
    if da_xem is not KHONG_SO and hien_co and hien_co["id"] != da_xem:
        raise LoiDaDoi(f"{hien_co['nguoi']} vừa {chu} sau khi bạn mở trang này. Đọc lại phần vừa đổi rồi ghi lại nếu vẫn muốn thay.")


def _chan(bang, khoa):
    """Chặn sửa, xóa và chèn đè, giống so_cai_sqlite.sql."""
    loi = "BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;"
    return [f"CREATE TRIGGER {bang}_update BEFORE UPDATE ON {bang} {loi}", f"CREATE TRIGGER {bang}_delete BEFORE DELETE ON {bang} {loi}",
            f"CREATE TRIGGER {bang}_de BEFORE INSERT ON {bang} WHEN EXISTS (SELECT 1 FROM {bang} WHERE {khoa} = NEW.{khoa} OR rowid = NEW.rowid) {loi}"]


def _bat_buoc(s, ten):
    s = str(s or "").strip()
    if not s:
        raise LoiSo(f"Chưa điền {ten}.")
    return s


class SoXem(SoCai):
    def __init__(self, thu_muc):
        self._dang_mo = threading.local()
        super().__init__(thu_muc)
        self._tao_bang(DAY / "review_ledger.sql", BANG)
        self._tao_bang(DAY / "rejected.sql", {"bi_tu_choi": "id"})
        self._tao_bang(duong_dan.AI / "sync.sql", {"dong_bo": "id"})
        self._tao_bang(duong_dan.AI / "recheck.sql", {"hoi_lai": "id", "chu_tu_anh": "id"})

    def _tao_bang(self, sql, bang):
        """Thêm bảng của một nhánh vào sổ nếu chưa có, kèm trigger chỉ thêm. bang: {tên bảng: cột khóa}."""
        with self._mo() as c:
            if not self._chay(c, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", next(iter(bang))):
                for lenh in [*_tach_lenh(Path(sql).read_text(encoding="utf-8")), *(x for b, k in bang.items() for x in _chan(b, k))]:
                    c.execute(lenh)

    @contextmanager
    def _mo(self):
        """Hàm này gọi hàm kia thì dùng chung một giao dịch, nên kiểm điều kiện và ghi quyết định là một khối."""
        if getattr(self._dang_mo, "c", None):
            yield self._dang_mo.c
            return
        with super()._mo() as c:
            self._dang_mo.c = c
            try:
                yield c
            finally:
                self._dang_mo.c = None

    def ghi_tu_choi(self, duong, than, ly_do):
        """Người bấm một việc chưa đủ điều kiện: ghi ai, việc gì, vì sao bị từ chối. Không chép cả nội dung gửi lên, trong đó có thể có tệp."""
        chu = lambda *k: next((str(than[x])[:200] for x in k if isinstance(than.get(x), str) and than[x].strip()), None)  # noqa: E731
        with self._mo() as c:
            self._them(c, "bi_tu_choi", id=_ma_moi(), ho_so=chu("ho_so", "ma", "du_an"), duong=duong, muon=chu("huong", "ket_qua", "viec"), nguoi=chu("nguoi"), ly_do=ly_do[:1000], luc=bay_gio())

    # --- Đọc

    def cac_ho_so(self):
        with self._mo() as c:
            return [self.ho_so(r["ho_so"]) for r in self._chay(c, "SELECT DISTINCT ho_so FROM tep ORDER BY ho_so")]

    def tep_theo_bam(self, bam):
        with self._mo() as c:
            ds = self._chay(c, "SELECT * FROM tep WHERE bam = ? ORDER BY id LIMIT 1", bam)
            return ds[0] if ds else None

    def _nguon(self, c, p):
        ds = self._bang_chung(c, "JOIN nguon_phat_hien n ON n.bang_chung = b.id WHERE n.phat_hien = ? ORDER BY n.thu_tu", p["id"]) if p["loai"] != "can_nguoi_xem" else p["nguon"]
        bam = {t["id"]: t["bam"] for x in ds if x["tep_id"] for t in self._chay(c, "SELECT id, bam FROM tep WHERE id = ?", x["tep_id"])}
        return [{**{k: x[k] for k in ("id", "ho_so", "tep", "trang", "vi_tri", "trich", "thoi_diem", "truong")}, "gia_tri": x["gia_tri_goc"], "chu": loi_van._gia_tri_nguon({**x, "gia_tri": x["gia_tri_goc"]}) if x["gia_tri_goc"] else "", "bam": bam.get(x["tep_id"])} for x in ds]

    def _nhan_video(self, lan):
        """Các cách gọi video demo trong bộ luật đã dùng cho lượt chạy này, kèm cách gọi bằng chữ Trung."""
        nhan = nhanh.khuon.nap(lan["khuon"])["nhan_video"] if lan else []
        return [*nhan, *json.loads((duong_dan.CAU_HINH / "chinese-terms.json").read_text(encoding="utf-8-sig"))["nhan_video"]] if nhan else []

    def _danh_gia_cuoi(self, c, p, x):
        """Đánh giá mới nhất của người cho cảnh báo này. Máy kiểm lại vì đội khác vừa nộp thì cảnh báo có mã mới, nhưng cùng nội dung và cùng bằng chứng thì vẫn là cảnh báo đã xem."""
        if x["loai"] == "can_nguoi_xem":
            ds = self._chay(c, "SELECT * FROM danh_gia WHERE bang_chung = ? ORDER BY id DESC LIMIT 1", x["id"])
        else:
            nguon = lambda ph: [r["bang_chung"] for r in self._chay(c, "SELECT bang_chung FROM nguon_phat_hien WHERE phat_hien = ? ORDER BY thu_tu", ph)]  # noqa: E731
            ds = self._chay(c, "SELECT d.* FROM danh_gia d JOIN phat_hien p ON p.id = d.phat_hien JOIN lan_chay l ON l.id = p.lan_chay WHERE l.ho_so = ? AND l.phien_ban = ? AND p.loai = ? AND p.chi_tieu = ? "
                               "AND p.noi_dung = ? AND COALESCE(p.quy_tac, '') = ? ORDER BY d.id DESC", p["ho_so"], p["phien_ban"], x["loai"], x["chi_tieu"], x["noi_dung"], x["quy_tac"] or "")
            cua_x = [n["id"] for n in x["nguon"]]
            ds = [d for d in ds if d["phat_hien"] == x["id"] or nguon(d["phat_hien"]) == cua_x][:1]
        if ds:
            ds[0]["so_sai"] = [r["bang_chung"] for r in self._chay(c, "SELECT bang_chung FROM so_khong_cua_doi WHERE danh_gia = ? ORDER BY id", ds[0]["id"])]
        return ds[0] if ds else None

    def ho_so(self, ma, phien_ban=None):
        """Mọi thứ màn hình cần về bản mới nhất của một hồ sơ, hoặc về đúng phien_ban nếu có ghi."""
        with self._mo() as c:
            p = self.phieu(ma, phien_ban)
            lan_1, bc = self.doc_bang_chung(ma, p["phien_ban"]) if p["lan_chay"]["1"] else (None, [])
            chua_chac = [{"id": b["id"], "loai": "can_nguoi_xem", "chi_tieu": b["truong"], "noi_dung": "", "quy_tac": None, "nguon": [b]}
                         for b in bc if b["trang_thai"] == "can_nguoi_xem" and b["cach_doc"] == "AI"]
            canh_bao = []
            for x in p["phat_hien"] + chua_chac:
                x = {**x, "nguon": self._nguon(c, x)}
                x["cung_cho"] = loi_van.cung_cho(x, bc)
                if x["loai"] == "dieu_kien" and x["chi_tieu"] in ("so_thanh_vien", "video") and not any(n["tep"] and (n["gia_tri"] or x["chi_tieu"] == "video") for n in x["nguon"]):
                    dong, truong, bam = self.dong(ma, p["phien_ban"]), {"video": "demo_video"}.get(x["chi_tieu"], x["chi_tieu"]), {t["ten"]: t["bam"] for t in p["tep"]}
                    x["ai_chua_doc"] = bool(not lan_1 or lan_1["loi"])
                    cau = loi_van.cau_video(dong, self._nhan_video(lan_1)) if truong == "demo_video" else loi_van.cau_so_nguoi(dong)
                    x["goi_y"] = [{"id": f"cau-{i}", "ho_so": ma, "thoi_diem": None, "truong": truong, "gia_tri": None, "chu": "", "bam": bam.get(n["tep"]), **n} for i, n in enumerate(cau)]
                chon_so = [n["id"] for n in x["nguon"] if n["gia_tri"] and n["ho_so"] == ma and n["truong"] in loi_van.TEN and n["truong"] != "danh_sach_thanh_vien"]
                canh_bao.append({"chon_so": chon_so if x["loai"] in ("mau_thuan", "can_hoi", "doc_lech", "dieu_kien", "can_nguoi_xem") else [], **{k: x[k] for k in ("id", "loai", "chi_tieu", "quy_tac", "nguon")}, "muc": loi_van.muc_do(x), **loi_van.dien_ta(x),
                                 # Cùng quy tắc với phần đưa cho AI viết thư: không nói chuyện đội khác, không hỏi đội về lỗi đọc của máy.
                                 "goi_y": x.get("goi_y") or [], "cung_cho": x["cung_cho"], "vao_thu": x["loai"] == "can_nguoi_xem" or bool(nhanh.cho_thu([x])), "danh_gia": self._danh_gia_cuoi(c, p, x)})
            self._gan_doc_lai(c, p, canh_bao)
            canh_bao.sort(key=lambda x: (loi_van.MUC.index(x["muc"]), not any(n["tep"] for n in x["nguon"]), x["id"]))
            them = self._chay(c, "SELECT l.*, t.ten AS tep, t.bam FROM loi_nguoi_them l JOIN tep t ON t.id = l.tep_id WHERE t.ho_so = ? AND t.phien_ban = ? "
                                 "AND NOT EXISTS (SELECT 1 FROM rut_loi_them r WHERE r.loi = l.id) ORDER BY l.id", ma, p["phien_ban"])
            them = [{**x, "vi_tri": None} for x in them]
            qd = self._chay(c, "SELECT q.*, m.vi_sao, m.so_canh_bao, m.so_chua_xem, m.so_con_loi, m.ly_do_cho_qua, m.thu_may, m.thu_duyet FROM quyet_dinh q "
                               "LEFT JOIN quyet_dinh_them m ON m.quyet_dinh = q.id WHERE q.ho_so = ? AND q.phien_ban = ? ORDER BY q.id", ma, p["phien_ban"])
            ten = [b["gia_tri_goc"] for b in bc if b["truong"] == "project_name" and b["trang_thai"] == "khop"]
            dich.nho_tep(t["ten"] for t in p["tep"])
            h = {"ho_so": ma, "ten": ten[0] if ten else self._ten_khai(c, ma) or ma, "phien_ban": p["phien_ban"], "tep": p["tep"], "canh_bao": canh_bao, "nguoi_them": them, "quyet_dinh": qd,
                 "so_muc": {m: sum(x["muc"] == m for x in canh_bao) for m in loi_van.MUC}, "da_xem": sum(bool(x["danh_gia"]) for x in canh_bao),
                 "khong_cua_doi": sorted({i for x in canh_bao if x["danh_gia"] for i in x["danh_gia"]["so_sai"]}),
                 "con_loi": [x["ten"] for x in canh_bao if x["danh_gia"] and x["danh_gia"]["ket_qua"] == "dung_la_loi"] + [x["noi_dung"] for x in them if x["xu_ly"] == "dung_la_loi"],
                 "may_chua_xong": bool(p["chua_chay"] or p["can_chay_lai"]), "ai_loi": bool(lan_1 and lan_1["loi"]),
                 "ai_bo": [{**{k: x[k] for k in ("tep", "trang", "trich", "ly_do")}, "ten": loi_van.TEN.get(x["truong"], x["truong"]), "chu": loi_van.gia_tri(x["truong"], x["gia_tri"])}
                           for x in (self._chay(c, "SELECT * FROM dong_bo WHERE lan_chay = ? ORDER BY id", lan_1["id"]) if lan_1 else [])]}
            h["thu"] = self._thu_bo_sung(c, h, self.tieng_ho_so(ma, p["phien_ban"]))
            h["trang_thai"] = self._trang_thai(c, h, p["kiem_lai_sau_quyet_dinh"])
            self._them_vao(c, h)
            # Dấu của những gì đang hiện: có thêm quyết định, đánh giá, lỗi người thêm hay lần kiểm mới thì dấu này khác đi.
            thay = [[q["id"] for q in h["quyet_dinh"]], [[x["id"], x["danh_gia"] and x["danh_gia"]["id"]] for x in canh_bao], [x["id"] for x in them]]
            h["dau"] = hashlib.sha256(json.dumps(thay).encode()).hexdigest()[:16]
            return h

    # Ba chỗ để tầng trên thêm phần của mình: luật bổ sung (branches/orchestrator/rulebook_ledger.py), báo cáo sau xét chọn (branches/7-tracking/tracking_ledger.py).

    def _them_vao(self, c, h):
        h["du_an"] = None

    def _han_bo_sung(self, c, h):
        return None

    def _ten_khai(self, c, ma):
        """Tên dự án đội tự điền khi nộp, dùng khi máy chưa đọc được tên trong tệp."""
        return None

    def huong_duoc(self, ma):
        """Các hướng người xem lỗi được chọn cho hồ sơ này."""
        return HUONG

    def tieng_ho_so(self, ma, phien_ban):
        """Đội viết hồ sơ bằng tiếng nào thì thư mặc định bằng tiếng đó. Người duyệt đổi được."""
        nho = self.__dict__.setdefault("_nho_tieng", {})
        if (ma, phien_ban) not in nho:
            chu = " ".join(d["chu"] for d in self.dong(ma, phien_ban) if d["co"] is None)
            if not chu:
                return "vi"
            nho[ma, phien_ban] = dich.doan_tieng(chu)
        return nho[ma, phien_ban]

    def _thu_bo_sung(self, c, h, tieng):
        loc = lambda kq, cau: [dich.dich(x[cau], tieng) for x in h["canh_bao"] if x["vao_thu"] and x["danh_gia"] and x["danh_gia"]["ket_qua"] == kq] + [loi_van.loi_them(x, tieng) for x in h["nguoi_them"] if x["xu_ly"] == kq]  # noqa: E731
        return self._soan_thu(c, h, loc("dung_la_loi", "sua"), loc("hoi_doi", "hoi"), tieng)

    def thu_bo_sung(self, ma, h=None):
        """Thư xin bổ sung ở cả ba thứ tiếng: {tieng: thư}, và thứ tiếng mặc định. Rỗng khi chưa có mục nào để hỏi."""
        with self._mo() as c:
            h = h or self.ho_so(ma)
            return {t: self._thu_bo_sung(c, h, t) for t in dich.TIENG} if h["thu"] else {}

    def _soan_thu(self, c, h, sua, hoi, tieng):
        return loi_van.thu(h["ten"], sua, hoi, self._han_bo_sung(c, h), tieng=tieng)

    def _trang_thai(self, c, h, may_kiem_lai):
        if h["may_chua_xong"]:
            return "may_chua_xong"
        if h["quyet_dinh"]:
            cuoi = h["quyet_dinh"][-1]
            moi = [x["danh_gia"]["id"] for x in h["canh_bao"] if x["danh_gia"]] + [x["id"] for x in h["nguoi_them"]]
            moi += [r["id"] for r in self._chay(c, "SELECT r.id FROM rut_loi_them r JOIN loi_nguoi_them l ON l.id = r.loi JOIN tep t ON t.id = l.tep_id WHERE t.ho_so = ? AND t.phien_ban = ?", h["ho_so"], h["phien_ban"])]
            # Kiểm lại mà không ra cảnh báo nào mới thì quyết định cũ vẫn còn nguyên căn cứ.
            return "can_quyet_lai" if may_kiem_lai and h["da_xem"] < len(h["canh_bao"]) or any(x > cuoi["id"] for x in moi) else cuoi["vi_sao"] or cuoi["huong"]
        return "cho_quyet" if h["da_xem"] == len(h["canh_bao"]) else "dang_xem" if h["da_xem"] or h["nguoi_them"] else "chua_xem"

    def _gan_doc_lai(self, c, p, canh_bao):
        """Đặt lời AI đọc lại (3 hỏi 1) và chữ đọc từ ảnh cạnh cảnh báo. Cảnh báo giữ nguyên."""
        tra_loi, chua_ro = {}, {}
        if p["lan_chay"]["3"]:
            for r in self._chay(c, "SELECT * FROM hoi_lai WHERE lan_chay = ? ORDER BY id", p["lan_chay"]["3"]["id"]):
                chua_ro.update(json.loads(r["chua_ro"]))
                tra_loi.update(json.loads(r["tra_loi"] or "{}"))
        anh = {(r["ten"], r["trang"]): json.loads(r["dong"]) for r in self._chay(c, "SELECT a.*, t.ten FROM chu_tu_anh a JOIN tep t ON t.id = a.tep_id WHERE t.ho_so = ? AND t.phien_ban = ? AND a.dong IS NOT NULL ORDER BY a.id", p["ho_so"], p["phien_ban"])}
        for x in canh_bao:
            x["doc_lai"] = [{"noi": loi_van.noi(n), "chu": n["chu"], **tra_loi[n["id"]]} if n["id"] in tra_loi else {"noi": loi_van.noi(n), "chu": n["chu"], "chua_ro": chua_ro[n["id"]]}
                            for n in x["nguon"] if n["id"] in tra_loi or n["id"] in chua_ro]
            x["chu_tu_anh"] = next((anh[n["tep"], n["trang"]] for n in x["nguon"] if (n["tep"], n["trang"]) in anh), None) if x["loai"] == "khong_doc_duoc" else None

    def ghi_hoi_lai(self, lan_chay, cac_luot, mo_hinh, ban_loi_dan):
        """cac_luot: [(lượt, {mã bằng chứng: trả lời}, {mã bằng chứng: lý do}, lỗi)]."""
        with self._mo() as c:
            for luot, dat, hong, loi in cac_luot:
                self._them(c, "hoi_lai", id=_ma_moi(), lan_chay=lan_chay, luot=luot, tra_loi=json.dumps(dat, ensure_ascii=False), chua_ro=json.dumps(hong, ensure_ascii=False), loi=loi, mo_hinh=mo_hinh, ban_loi_dan=ban_loi_dan, luc=bay_gio())

    # --- Trang chỉ có ảnh

    def dong(self, ho_so, phien_ban):
        """Thêm chữ AI đọc từ ảnh vào sau dòng "trang không có chữ" của đúng trang đó."""
        ra = []
        with self._mo() as c:
            anh = {(r["ten"], r["trang"]): json.loads(r["dong"]) for r in self._chay(c, "SELECT a.*, t.ten FROM chu_tu_anh a JOIN tep t ON t.id = a.tep_id WHERE t.ho_so = ? AND t.phien_ban = ? AND a.dong IS NOT NULL ORDER BY a.id", ho_so, phien_ban)}
            for d in super().dong(ho_so, phien_ban):
                ra.append(d)
                if d["co"] == "khong_doc_duoc" and (ds := anh.get((d["tep"], n := int(re.search(r"\d+", d["vi_tri"])[0])))):
                    vt = f"slide {n} ({ds[0]}, đọc từ ảnh)" if d["vi_tri"].startswith("slide") else f"trang {n}, đọc từ ảnh"
                    ra += [{"tep": d["tep"], "vi_tri": vt, "chu": x, "co": None} for x in ds]
        return ra

    def trang_can_doc_anh(self, ho_so, phien_ban):
        """[(mã tệp, tên, mã băm, trang)] của các trang không có chữ và chưa đọc được từ ảnh. Ảnh đã biết là hỏng thì không thử lại."""
        with self._mo() as c:
            tep = {t["ten"]: t for t in self._tep(c, ho_so, phien_ban)}
            da = {(r["tep_id"], r["trang"]) for r in self._chay(c, "SELECT tep_id, trang FROM chu_tu_anh WHERE dong IS NOT NULL OR loi = ?", KHONG_MO_ANH)}
            ds = [(tep[d["tep"]], int(re.search(r"\d+", d["vi_tri"])[0])) for d in super().dong(ho_so, phien_ban) if d["co"] == "khong_doc_duoc"]
            return [(t["id"], t["ten"], t["bam"], n) for t, n in ds if (t["id"], n) not in da]

    def ghi_chu_tu_anh(self, tep_id, trang, dong, loi, mo_hinh):
        with self._mo() as c:
            self._them(c, "chu_tu_anh", id=_ma_moi(), tep_id=tep_id, trang=trang, dong=None if dong is None else json.dumps(dong, ensure_ascii=False), loi=loi, mo_hinh=mo_hinh, luc=bay_gio())

    def ghi_dong_bo(self, lan_chay, ds):
        """Máy ghi: những dòng AI đọc lại không đồng ý trong lượt nhánh 1 này."""
        with self._mo() as c:
            for x in ds:
                self._them(c, "dong_bo", id=_ma_moi(), lan_chay=lan_chay, truong=x["truong"], gia_tri=str(x["gia_tri"]), trich=str(x["trich_nguyen_van"]), tep=x["tep"], trang=x["trang"], ly_do=x["ly_do"])

    # --- Ghi. Chỉ người bấm mới tới đây.

    def _dung_ban(self, ma, phien_ban):
        h = self.ho_so(ma)
        if h["phien_ban"] != phien_ban:
            raise LoiDaDoi(f"Hồ sơ đã có phiên bản {h['phien_ban']}. Mở lại để xem bản mới.")
        return h

    def danh_gia(self, ho_so, phien_ban, canh_bao, ket_qua, nguoi, so_sai=(), da_xem=KHONG_SO):
        """so_sai: với khong_cua_doi, mã bằng chứng của những số không phải của đội. da_xem: mã đánh giá mà trang đang hiện."""
        nguoi, so_sai = _bat_buoc(nguoi, "tên người xem"), sorted(set(so_sai or ())) if ket_qua == "khong_cua_doi" else []
        if ket_qua not in KET_QUA:
            raise LoiSo("Chọn Đúng là lỗi, Hỏi đội, Báo nhầm hoặc Không phải số của đội.")
        with self._mo() as c:
            x = next((x for x in self._dung_ban(ho_so, phien_ban)["canh_bao"] if x["id"] == canh_bao), None)
            if not x:
                raise LoiDaDoi("Cảnh báo này không còn trong lần kiểm mới nhất. Mở lại hồ sơ để xem.")
            if ket_qua == "khong_cua_doi" and (not so_sai or not set(so_sai) <= set(x["chon_so"])):
                raise LoiSo("Chỉ ra ít nhất một số trong cảnh báo này không phải của đội." if x["chon_so"] else "Cảnh báo này không có số nào để chọn.")
            if not x["danh_gia"] or (x["danh_gia"]["ket_qua"], x["danh_gia"]["so_sai"]) != (ket_qua, so_sai):
                con_moi(x["danh_gia"], da_xem, f"đánh giá cảnh báo này là “{KET_QUA[x['danh_gia']['ket_qua']]}”" if x["danh_gia"] else "")
                self._them(c, "danh_gia", id=(moi := _ma_moi()), **{"bang_chung" if x["loai"] == "can_nguoi_xem" else "phat_hien": canh_bao}, ket_qua=ket_qua, nguoi=nguoi, luc=bay_gio())
                for b in so_sai:
                    self._them(c, "so_khong_cua_doi", id=_ma_moi(), danh_gia=moi, bang_chung=b)
            return self.ho_so(ho_so)

    def them_loi(self, ho_so, phien_ban, tep, trang, noi_dung, xu_ly, nguoi, so_trang=None):
        nguoi, noi_dung = _bat_buoc(nguoi, "tên người xem"), re.sub(r"\s+", " ", _bat_buoc(noi_dung, "nội dung lỗi"))
        if xu_ly not in ("dung_la_loi", "hoi_doi"):
            raise LoiSo("Chọn Đúng là lỗi hoặc Hỏi đội.")
        with self._mo() as c:
            self._dung_ban(ho_so, phien_ban)
            t = next((t for t in self._tep(c, ho_so, phien_ban) if t["ten"] == tep), None)
            if not t:
                raise LoiSo("Chọn một tệp trong hồ sơ.")
            n = so_trang(t) if so_trang else None
            if trang < 1 or (n and trang > n):
                raise LoiSo(f"Tệp {tep} chỉ có {n} trang." if n else "Số trang phải từ 1.")
            self._them(c, "loi_nguoi_them", id=_ma_moi(), tep_id=t["id"], trang=trang, noi_dung=noi_dung, xu_ly=xu_ly, nguoi=nguoi, luc=bay_gio())
            return self.ho_so(ho_so)

    def rut_loi(self, ho_so, phien_ban, loi, nguoi):
        nguoi = _bat_buoc(nguoi, "tên người xem")
        with self._mo() as c:
            if loi not in {x["id"] for x in self._dung_ban(ho_so, phien_ban)["nguoi_them"]}:
                raise LoiSo("Lỗi này đã được rút hoặc không thuộc hồ sơ.")
            self._them(c, "rut_loi_them", loi=loi, id=_ma_moi(), nguoi=nguoi, luc=bay_gio())
            return self.ho_so(ho_so)

    def quyet(self, ho_so, phien_ban, nguoi, huong, ly_do, vi_sao=None, ly_do_cho_qua=None, thu_may=None, thu_duyet=None, dau=None):
        """dau: h["dau"] của trang mà người quyết đang xem; khác bản hiện hành thì từ chối. thu_may: bản máy soạn mà người duyệt đã xem; khác bản hiện hành thì từ chối. thu_duyet: bản người duyệt, có thể đã sửa tay."""
        nguoi, ly_do = _bat_buoc(nguoi, "tên người quyết"), _bat_buoc(ly_do, "lý do")
        if huong not in HUONG:
            raise LoiSo("Chọn một trong 4 hướng.")
        if huong not in self.huong_duoc(ho_so):
            raise LoiSo("Đây là hồ sơ dự thi, không phải báo cáo của dự án đã được chọn. Chọn hướng khác." if huong == "bao_cao_sau_xet_chon" else "Đây là báo cáo của dự án đã được chọn, không quay lại vòng xét. Chọn Báo cáo sau xét chọn hoặc Yêu cầu bổ sung.")
        if (huong == "khong_dat_hoac_qua_han") != (vi_sao in ("qua_han", "khong_dat")):
            raise LoiSo("Chọn Quá hạn nộp hoặc Không đạt điều kiện.")
        with self._mo() as c:
            h = self._dung_ban(ho_so, phien_ban)
            if dau is not None and dau != h["dau"]:
                q = h["quyet_dinh"][-1] if h["quyet_dinh"] else None
                raise LoiDaDoi("Hồ sơ vừa thay đổi sau khi bạn mở trang này." + (f" Quyết định mới nhất là của {q['nguoi']}." if q else "") + " Đọc lại phần vừa đổi rồi lưu lại nếu vẫn muốn quyết.")
            chua_xem, con_loi = len(h["canh_bao"]) - h["da_xem"], len(h["con_loi"])
            if chua_xem and vi_sao != "qua_han":
                raise LoiSo(f"Còn {chua_xem} cảnh báo chưa xem. Chỉ hồ sơ quá hạn mới được quyết định ngay.")
            cho_qua = _bat_buoc(ly_do_cho_qua, f"lý do cho qua {con_loi} mục đã xác nhận là lỗi") if huong == "dat" and con_loi else None
            if huong == "yeu_cau_bo_sung":
                if not h["thu"]:
                    raise LoiSo("Thư chưa có mục nào. Đánh dấu ít nhất một mục là Đúng là lỗi hoặc Hỏi đội.")
                if thu_may not in self.thu_bo_sung(ho_so, h).values():
                    raise LoiSo("Thư nháp vừa thay đổi. Đọc lại thư rồi duyệt.")
                thu_duyet = _bat_buoc(str(thu_duyet or "").replace("\r\n", "\n"), "nội dung thư")
            else:
                thu_may = thu_duyet = None
            q = self.quyet_dinh(ho_so, phien_ban, nguoi, huong, ly_do)
            self._them(c, "quyet_dinh_them", quyet_dinh=q["id"], vi_sao=vi_sao, so_canh_bao=len(h["canh_bao"]), so_chua_xem=chua_xem, so_con_loi=con_loi,
                       ly_do_cho_qua=cho_qua, thu_may=thu_may, thu_duyet=thu_duyet)
            return self.ho_so(ho_so)
