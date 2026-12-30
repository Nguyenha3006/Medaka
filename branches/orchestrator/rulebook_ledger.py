"""Bộ luật của một vòng: gom luật chương trình và các mức vận hành về một chỗ, người duyệt trước khi mở vòng, giữa vòng không đổi.

Luật nằm ở khuon/, các mức vận hành nằm ở config/. Tệp này chỉ đọc và so, không sửa luật nào.
"""
import hashlib
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import wording as loi_van  # noqa: E402
from programmes import BAO_CAO, khuon  # noqa: E402,F401
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from review_ledger import SoXem, _bat_buoc  # noqa: E402

CHUA_NOI = "Thể lệ không nói, ban tổ chức chọn"
KHUON = chuong_trinh.DANG_CHAY


def ngay(luc):
    return datetime.fromisoformat(luc).astimezone().date()


def van_hanh(ma):
    if ma == BAO_CAO:
        ma = KHUON
    if not (d := chuong_trinh.muc("van-hanh", ma)):
        raise LoiSo(f"Chưa có mức vận hành cho chương trình {ma}.")
    return d


def _tang(ma):
    ra = []
    while ma:
        ra.append(khuon.doc(ma))
        ma = ra[-1].get("ke_thua")
    return ra


def _bam(x):
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _dong_tien(m, d):
    """Đợt tiền và kỳ báo cáo của chương trình, viết thành dòng cho người duyệt bộ luật đọc."""
    if not m:
        return []
    can = {}
    for k in m["ky"]:
        can.setdefault(k.get("dot"), []).append(k["ten"])
    sau = lambda n: f"sau {n} tháng" if n else "khi bắt đầu"  # noqa: E731
    nguon = lambda x: (x["nguon"],) if x.get("nguon") else ()  # noqa: E731
    return [*([d("Tổng tiền mỗi dự án", loi_van.gia_tri("total_budget", f"{m['tien_te']} {m['tong']}"), *nguon(m))] if m.get("tong") else []),
            *(d(x["ten"], f"{loi_van.so(x['phan_tram'])}%, {sau(x['sau_thang'])}" + (f", cần {', '.join(can[x['ten']])}" if can.get(x["ten"]) else ""), *nguon(x)) for x in m["dot"]),
            *(d(f"Hạn nộp của {k['ten']}", sau(k["han_thang"]), *nguon(k)) for k in m["ky"])]


def gom(ma=KHUON):
    """{ten, bam, nhom: [{ten, dong: [{ten, gia_tri, nguon}]}], chua_noi: [câu hỏi thể lệ chưa trả lời]}"""
    k, vh = khuon.nap(ma), van_hanh(ma)
    cham, bao, theo = (chuong_trinh.muc(x) for x in ("cham-diem", "thong-bao", "theo-doi"))
    c, b = cham.get(ma), bao.get(ma)
    if not c or not b:
        raise LoiSo(f"Chương trình {ma} chưa có đủ mức chấm điểm và thông báo.")
    tho = {"tang": _tang(ma), "van_hanh": vh, "cham": c, "thong_bao": b, "viec": bao["viec"], "theo_doi": {x: theo[x] for x in ("sap_toi_han_ngay", "cot_moc_trong_ho_so")},
           "tieu_chi": chuong_trinh.muc("tieu-chi", ma)}
    n, han = chuong_trinh.nhan_ho_so(ma), chuong_trinh.han_nop(ma)
    if tien := chuong_trinh.muc("lich-tien", ma):   # chỉ chương trình có cấp tiền mới có; chương trình khác giữ nguyên dấu cũ
        tho["lich_tien"] = tien
    truoc = _bam(tho)   # vòng đã duyệt từ trước khi có phần tự nhận thì vẫn tính là đã duyệt
    tho["nhan"] = {x: n.get(x) for x in ("moc_nop", "gio_nop", "mui_gio")}
    d = lambda ten, gt, nguon=CHUA_NOI: {"ten": ten, "gia_tri": str(gt), "nguon": nguon}  # noqa: E731
    co = lambda x: "Có" if x else "Không"  # noqa: E731
    viet = lambda s: "/".join(str(int(x)) for x in s.split("-")[::-1])  # noqa: E731
    nhom = [
        {"ten": "Hồ sơ phải có gì", "dong": [d(q["noi_dung"], "Bắt buộc", q["nguon"]) for q in k["dieu_kien"].values()] + [d(f"Phần “{p['ten']}” trong đề án", "Bắt buộc", p["nguon"]) for p in k["phan_bat_buoc"].values()]},
        {"ten": "Bổ sung hồ sơ", "dong": [d("Số lần được bổ sung", vh["bo_sung_lan"]), d("Số ngày cho mỗi lần", vh["bo_sung_ngay"])]},
        {"ten": "Chấm điểm", "dong": [*(d(t["ten"], f"{t['diem']} điểm", t["nguon"]) for t in k["tieu_chi"]), d("Số giám khảo ít nhất", c["so_giam_khao_toi_thieu"]), d("Cách gộp", c["cach_gop"]),
                                       d("Bàn lại khi một tiêu chí lệch quá", f"{c['lech_tieu_chi_phan_tram']}% khung điểm"), d("Bàn lại khi tổng lệch quá", f"{c['lech_tong']} điểm"), d("Hiệu chỉnh IRT", co(c["hieu_chinh_irt"]))]},
        {"ten": "Báo kết quả", "dong": [d("Gửi phản hồi cho đội không được chọn", co(b["gui_phan_hoi"])), d("Đội được chọn xác nhận trong", f"{b['xac_nhan_ngay']} ngày"), d("Đội khác hỏi lại trong", f"{b['hoi_lai_ngay']} ngày")]},
        {"ten": "Sau khi được chọn", "dong": [d("Nhắc trước khi tới hạn", f"{theo['sap_toi_han_ngay']} ngày"), *_dong_tien(tien, d)]},
        {"ten": "AI", "dong": [d("Cho AI đọc trang chỉ có ảnh. Ảnh không che được tên, email và số điện thoại", co(vh["ai_doc_anh"])), *(d(ten, co(k["cai_dat"][x]["gia_tri"]), k["cai_dat"][x]["nguon"] + ", không đổi được")
               for x, ten in (("nguoi_quyet_cuoi", "Người quyết cuối"), ("tu_dong_loai", "Máy tự loại hồ sơ"), ("tu_dong_gui_thu", "Máy tự gửi thư")))]},
        {"ten": "Mốc thời gian", "dong": [d(m["ten"], viet(m["ngay"]), m["nguon"]) for m in k["moc"]]},
        {"ten": "Nhận hồ sơ", "dong": [d("Hạn nhận bài nộp", f"{han['luc']:%H:%M}, {han['luc'].day}/{han['luc'].month}/{han['luc'].year}, giờ GMT{n['mui_gio']}", f"Ngày theo {han['nguon']}. Giờ và múi giờ do ban tổ chức chọn") if han else d("Hạn nhận bài nộp", "Không có hạn"),
                                        d("Bài đúng hạn và rõ ràng", "Máy tự nhận và kiểm"), d("Bài trễ hạn hoặc chưa rõ", "Để người quyết")]}]
    # Các câu đã có mức vận hành ở trên thì không hỏi lại.
    da_co = {k["cau_hoi"].get(x) for x in ("nop_thieu", "so_nguoi_cham", "cach_gop_diem", "lech_diem", "phan_hoi", "xung_dot_loi_ich", "quyen_ai")}
    return {"khuon": ma, "ten": k["ten"], "bam": _bam(tho), "bam_truoc": truoc, "nhom": [n for n in nhom if n["dong"]],
            "chua_noi": [x for x in khuon.cau_hoi_can_hoi(k) if x not in da_co]}


def loi_tep(ma=KHUON):
    """Chỗ phải sửa trong tệp của chương trình tự thêm. Chương trình có sẵn đã khóa nên không cần kiểm."""
    return chuong_trinh.kiem_tep(ma) if ma in chuong_trinh.cac_rieng() else []


class SoLuat(SoXem):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "rulebook_ledger.sql", {"duyet_luat": "id"})
        self._tao_bang(DAY / "intake_channels.sql", {"nguon_nop": "id"})
        self._tao_bang(DAY / "auto_intake.sql", {"tiep_nhan": "id", "tiep_nhan_viec": "id"})

    def _ten_khai(self, c, ma):
        ds = self._chay(c, "SELECT chi_tiet FROM tiep_nhan t LEFT JOIN tiep_nhan_viec v ON v.id = (SELECT id FROM tiep_nhan_viec WHERE tiep_nhan = t.id ORDER BY id DESC LIMIT 1) "
                           "WHERE t.nguon = 'cong_nop' AND v.viec = 'vao_so' AND v.ho_so = ? ORDER BY t.id DESC LIMIT 1", ma)
        return " ".join(str((json.loads(ds[0]["chi_tiet"]).get("thu") or {}).get("tieu_de") or "").split())[:120] or None if ds else None

    # --- Duyệt bộ luật

    def luat(self, ma=KHUON):
        """Bộ luật đang nằm trong tệp, và so với bản đã duyệt của vòng này."""
        with self._mo() as c:
            g = gom(ma)
            ds = self._chay(c, "SELECT * FROM duyet_luat WHERE khuon = ? ORDER BY id DESC LIMIT 1", ma)
            so_hs = self._chay(c, "SELECT COUNT(DISTINCT ho_so) AS n FROM tep")[0]["n"]
            d = ds[0] if ds else None
            return {**g, "so_ho_so": so_hs, "duyet": d and {k: d[k] for k in ("nguoi", "luc")}, "trang_thai": "chua_duyet" if not d else "da_duyet" if d["bam"] in (g["bam"], g["bam_truoc"]) else "da_doi"}

    def duyet_luat(self, bam, nguoi, ma=KHUON):
        nguoi = _bat_buoc(nguoi, "tên người duyệt bộ luật")
        with self._mo() as c:
            g = self.luat(ma)
            if g["bam"] != bam:
                raise LoiSo("Bộ luật vừa thay đổi. Đọc lại rồi duyệt.")
            if g["trang_thai"] != "da_duyet" and (sai := loi_tep(ma)):
                raise LoiSo(f"Tệp chương trình {ma} còn chỗ phải sửa nên chưa duyệt được. " + " ".join(sai))
            if g["trang_thai"] == "da_doi" and g["so_ho_so"]:
                raise LoiSo(f"Vòng này đang có {g['so_ho_so']} hồ sơ nên không đổi bộ luật. Trả cấu hình về bản {g['duyet']['nguoi']} đã duyệt, hoặc mở sổ mới cho vòng sau.")
            if g["trang_thai"] != "da_duyet":
                self._them(c, "duyet_luat", id=_ma_moi(), khuon=ma, bam=bam, noi_dung=json.dumps(g["nhom"], ensure_ascii=False), nguoi=nguoi, luc=bay_gio())
            return self.luat(ma)

    def can_luat(self, ma=KHUON):
        """Chặn việc nhận hồ sơ khi bộ luật chưa ai duyệt, hoặc đã khác bản được duyệt."""
        tt = self.luat(ma)["trang_thai"]
        if tt == "chua_duyet":
            raise LoiSo("Bộ luật chưa được duyệt nên chưa nhận hồ sơ. Mở màn hình Mở vòng để đọc và duyệt.")
        self.luat_khong_doi(ma, tt)

    def _dung_ban(self, ma, phien_ban):
        """Mọi thao tác ghi của người đều qua đây, nên cũng là chỗ dừng khi bộ luật bị đổi giữa vòng."""
        self.luat_khong_doi()
        return super()._dung_ban(ma, phien_ban)

    def luat_khong_doi(self, ma=KHUON, tt=None):
        """Chưa duyệt lần nào thì không chặn ở đây: đó là việc của can_luat, lúc nhận hồ sơ."""
        if (tt or self.luat(ma)["trang_thai"]) == "da_doi":
            raise LoiSo("Bộ luật đã khác bản được duyệt cho vòng này nên Medaka tạm dừng ghi. Xem ở màn hình Mở vòng.")

    # --- Mỗi lần nộp tới từ đâu

    def ghi_nguon_nop(self, ma, phien_ban, kenh, chi_tiet):
        with self._mo() as c:
            self._them(c, "nguon_nop", id=_ma_moi(), ho_so=ma, phien_ban=phien_ban, kenh=kenh, chi_tiet=json.dumps(chi_tiet, ensure_ascii=False), luc=bay_gio())

    def nguon_nop(self, ma, phien_ban):
        """Hồ sơ nhận từ trước khi có phần này thì không có, trả None."""
        with self._mo() as c:
            ds = self._chay(c, "SELECT * FROM nguon_nop WHERE ho_so = ? AND phien_ban = ? ORDER BY id DESC LIMIT 1", ma, phien_ban)
        return {"kenh": ds[0]["kenh"], "luc": ds[0]["luc"], **json.loads(ds[0]["chi_tiet"])} if ds else None

    def cac_nguon_nop(self):
        with self._mo() as c:
            return [{"ho_so": r["ho_so"], "phien_ban": r["phien_ban"], "kenh": r["kenh"], **{"muc": None, "tep": [], "bo_qua": []}, **json.loads(r["chi_tiet"])} for r in self._chay(c, "SELECT * FROM nguon_nop ORDER BY id")]

    # --- Số lần và hạn bổ sung. Chỉ đếm và nhắc, không tự loại ai.

    def _khuon_cua(self, c, ma, phien_ban):
        lan = self._lan_cuoi(c, ma, phien_ban, 1)
        return lan["khuon"] if lan else KHUON

    def _han_bo_sung(self, c, h):
        vh = van_hanh(self._khuon_cua(c, h["ho_so"], h["phien_ban"]))
        return date.today() + timedelta(days=vh["bo_sung_ngay"])

    def _them_vao(self, c, h):
        super()._them_vao(c, h)
        vh = van_hanh(self._khuon_cua(c, h["ho_so"], h["phien_ban"]))
        # Mỗi phiên bản cũ kết thúc bằng "Yêu cầu bổ sung" là một lần đã dùng.
        cuoi = {r["phien_ban"]: r for r in self._chay(c, "SELECT phien_ban, huong, luc FROM quyet_dinh WHERE ho_so = ? ORDER BY id", h["ho_so"])}
        da_dung = sum(r["huong"] == "yeu_cau_bo_sung" for pb, r in cuoi.items() if pb < h["phien_ban"])
        nay = cuoi.get(h["phien_ban"])
        han = ngay(nay["luc"]) + timedelta(days=vh["bo_sung_ngay"]) if nay and h["trang_thai"] == "yeu_cau_bo_sung" else None
        h["bo_sung"] = {"da_dung": da_dung, "toi_da": vh["bo_sung_lan"], "het": da_dung >= vh["bo_sung_lan"], "so_ngay": vh["bo_sung_ngay"], "han": han and han.isoformat(), "tre": bool(han and han < date.today())}
