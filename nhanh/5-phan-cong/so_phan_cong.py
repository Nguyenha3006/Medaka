"""Bước Phân công, nằm giữa nhánh 4 và giám khảo chấm: danh sách giám khảo, kiểm tra xung đột lợi ích, người giao.

Mã chỉ gợi ý. Giao người có thể liên quan tới đội thì phải ghi lý do. Hồ sơ hoặc thông tin giám khảo đổi thì kiểm lại và phải giao lại.
"""
import hashlib
import io
import json
import sys
import unicodedata
from email.utils import parseaddr
from pathlib import Path

from openpyxl import load_workbook

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402,F401
import chuong_trinh  # noqa: E402
import lien_quan  # noqa: E402
from so_phong import SoPhong  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from so_xem import KHONG_SO, LoiDaDoi, _bat_buoc, con_moi  # noqa: E402

COT = {"ten": "Tên", "don_vi": "Đơn vị", "email": "Email", "chuyen_mon": "Chuyên môn", "khai_bao": "Khai báo quan hệ"}


class SoPhanCong(SoPhong):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "so_phan_cong.sql", {"giam_khao": "id", "phan_cong": "id"})

    def _them_vao(self, c, h):
        super()._them_vao(c, h)
        h["khai_bao"] = lien_quan.khai_bao(self.dong(h["ho_so"], h["phien_ban"]))

    # --- Danh sách giám khảo

    def cac_giam_khao(self):
        with self._mo() as c:
            ds = {r["khoa"]: r for r in self._chay(c, "SELECT * FROM giam_khao ORDER BY id")}
            dem = {}
            for r in {r["ho_so"]: r for r in self._chay(c, "SELECT * FROM phan_cong ORDER BY id")}.values():
                for g in json.loads(r["giao"]):
                    dem.setdefault(g["khoa"], []).append(r["ho_so"])
            return [{**{k: r[k] for k in ("khoa", *COT)}, "du_lieu_thu": bool(r["du_lieu_thu"]), "dang_giao": dem.get(r["khoa"], [])} for r in sorted(ds.values(), key=lambda r: r["ten"]) if not r["nghi"]]

    def ghi_giam_khao(self, ds, nguoi, du_lieu_thu):
        """ds: [{ten, don_vi, email, chuyen_mon, khai_bao}]. Tên đã có thì cập nhật thông tin của người đó."""
        nguoi = _bat_buoc(nguoi, "tên bạn")
        moi = [{k: " ".join(unicodedata.normalize("NFC", str(x.get(k) or "")).split()) for k in COT} for x in ds]
        for x in moi:
            _bat_buoc(x["ten"], "tên giám khảo")
            if len(x["ten"]) < 2 or max(map(len, x.values())) > 1000:
                raise LoiSo("Tên giám khảo quá ngắn, hoặc có ô quá dài.")
        khoa = [x["ten"].casefold() for x in moi]
        if len(set(khoa)) != len(khoa):
            raise LoiSo("Danh sách có hai giám khảo cùng tên. Thêm đơn vị vào tên để phân biệt.")
        with self._mo() as c:
            cu = {x["khoa"]: x for x in self.cac_giam_khao()}
            for k, x in zip(khoa, moi):
                if k not in cu or any(cu[k][o] != x[o] for o in COT) or cu[k]["du_lieu_thu"] != bool(du_lieu_thu):
                    self._them(c, "giam_khao", id=_ma_moi(), khoa=k, **x, nghi=0, du_lieu_thu=int(du_lieu_thu), nguoi=nguoi, luc=bay_gio())
            return self.cac_giam_khao()

    def nap_giam_khao(self, noi_dung, nguoi, du_lieu_thu):
        """Bảng Excel một trang, hàng đầu là tên cột."""
        try:
            w = load_workbook(io.BytesIO(noi_dung), data_only=True).worksheets[0]
        except Exception as e:
            raise LoiSo("Không mở được tệp Excel. Mở tệp bằng Excel, lưu lại dạng .xlsx rồi nạp lại.") from e
        dau = {str(o.value).strip().casefold(): o.column for o in w[1] if o.value is not None}
        if thieu := [t for t in COT.values() if t.casefold() not in dau]:
            raise LoiSo(f"Bảng giám khảo thiếu cột {', '.join(thieu)}. Cần đủ các cột: {', '.join(COT.values())}.")
        ds = [{k: w.cell(r, dau[t.casefold()]).value for k, t in COT.items()} for r in range(2, w.max_row + 1)]
        ds = [x for x in ds if any(v is not None and str(v).strip() for v in x.values()) and not str(x["ten"] or "").startswith("Ví dụ:")]   # dòng ví dụ trong mẫu
        if not ds:
            raise LoiSo("Bảng giám khảo chưa có ai.")
        return self.ghi_giam_khao(ds, nguoi, du_lieu_thu)

    def bo_giam_khao(self, khoa, nguoi):
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            x = next((x for x in self.cac_giam_khao() if x["khoa"] == khoa), None)
            if not x:
                raise LoiSo("Giám khảo này không còn trong danh sách.")
            self._them(c, "giam_khao", id=_ma_moi(), khoa=khoa, **{k: x[k] for k in COT}, nghi=1, du_lieu_thu=int(x["du_lieu_thu"]), nguoi=nguoi, luc=bay_gio())
            return self.cac_giam_khao()

    # --- Giao hồ sơ

    def _ho_so_de_so(self, ma, h):
        bc = [b for b in self.doc_bang_chung(ma, h["phien_ban"])[1] if b["gia_tri_goc"] and b["trang_thai"] != "khong_thay"]
        o = lambda b: f"{b['tep']} " + (f"trang {b['trang']}" if b["trang"] else str(b["vi_tri"] or ""))  # noqa: E731
        email = [{"email": b["gia_tri_goc"], "noi": o(b)} for b in bc if b["truong"] == "contact_email"]
        gui = {parseaddr(str((n.get("thu") or {}).get("gui") or ""))[1].strip().casefold() for n in self.cac_nguon_nop() if n["ho_so"] == ma}
        email += [{"email": e, "noi": "email đã gửi hồ sơ"} for e in sorted(gui - {""} - {x["email"].strip().casefold() for x in email})]   # đội có thể không ghi email này trong tệp
        with self._mo() as c:
            khac = {x for r in self._chay(c, "SELECT DISTINCT t.ho_so, b.gia_tri FROM tep t LEFT JOIN lan_chay l ON l.ho_so = t.ho_so LEFT JOIN bang_chung b ON b.lan_chay = l.id AND b.truong = 'project_name' AND b.trang_thai = 'khop' "
                                             "WHERE t.ho_so <> ?", ma) for x in r.values() if x}
        return {"ma": ma, "ten": h["ten"], "doi_khac": sorted(khac - {ma, h["ten"]}), "dong": self.dong(ma, h["phien_ban"]), "thanh_vien": [{"ten": b["gia_tri_goc"], "noi": o(b)} for b in bc if b["truong"] == "danh_sach_thanh_vien"],
                "email": email}

    def phan_cong(self, ma):
        """Gợi ý cho người giao và lần giao gần nhất. Bộ tài liệu chưa duyệt thì chưa phân công."""
        with self._mo() as c:
            b = self.bo(ma)
            if b["trang_thai"] != "da_duyet":
                raise LoiSo(f"Bộ tài liệu của {ma} chưa được duyệt nên chưa phân công giám khảo.")
            h = self.ho_so(ma)
            hs = self._ho_so_de_so(ma, h)
            ds = self._chay(c, "SELECT * FROM phan_cong WHERE ho_so = ? ORDER BY id DESC LIMIT 1", ma)
            cu = {g["khoa"]: g for g in json.loads(ds[0]["giao"])} if ds else {}
            gk = [{**x, "lien_quan": lien_quan.soat(x, hs), "khai": lien_quan.khai_khac(x), "ten_chua_ro": lien_quan.ten_chua_ro(x["ten"]) or lien_quan.ten_khac_chu(x["ten"], hs["thanh_vien"]), "hop": lien_quan.hop(x, hs["dong"]), "chon": x["khoa"] in cu, "ly_do": cu.get(x["khoa"], {}).get("ly_do")} for x in self.cac_giam_khao()]
            gk.sort(key=lambda x: (bool(x["lien_quan"]), -len(x["hop"]), len(x["dang_giao"]), x["ten"]))
            nay = {x["khoa"]: x for x in gk}
            doi = []
            if ds:
                if ds[0]["duyet_bo"] != b["duyet"]["id"]:
                    doi.append("bộ tài liệu đã được duyệt lại sau khi giao")
                doi += [f"{g['ten']} không còn trong danh sách giám khảo" for k, g in cu.items() if k not in nay]
                doi += [f"{g['ten']} có kết quả kiểm tra liên quan khác lúc giao" for k, g in cu.items() if k in nay and nay[k]["lien_quan"] != g["lien_quan"]]
            bam = hashlib.sha256(json.dumps([[x["khoa"], x["lien_quan"]] for x in sorted(gk, key=lambda x: x["khoa"])], ensure_ascii=False).encode()).hexdigest()
            return {"ho_so": ma, "phien_ban": h["phien_ban"], "toi_thieu": self._toi_thieu(b["khuon"]), "giam_khao": gk, "bam": bam, "khai_bao_doi": lien_quan.khai_bao(hs["dong"]), "doi": doi,
                    "giao": ds and {"id": ds[0]["id"], "nguoi": ds[0]["nguoi"], "luc": ds[0]["luc"], "ds": list(cu.values())} or None, "trang_thai": "cho_phan_cong" if not ds else "can_giao_lai" if doi else "da_phan_cong"}

    @staticmethod
    def _toi_thieu(khuon):
        return chuong_trinh.muc("cham-diem", khuon)["so_giam_khao_toi_thieu"]

    def giao(self, ho_so, phien_ban, bam, chon, nguoi, giao_da_xem=KHONG_SO):
        """chon: {khoa: lý do vẫn giao, hoặc None}. bam: gợi ý mà người giao đã xem. giao_da_xem: mã lần giao mà trang đang hiện."""
        nguoi = _bat_buoc(nguoi, "tên người phân công")
        with self._mo() as c:
            self._dung_ban(ho_so, phien_ban)
            p = self.phan_cong(ho_so)
            if p["bam"] != bam:
                raise LoiDaDoi("Danh sách giám khảo vừa thay đổi. Xem lại rồi phân công.")
            gk = {x["khoa"]: x for x in p["giam_khao"]}
            if set(chon) - set(gk):
                raise LoiSo("Có giám khảo không nằm trong danh sách.")
            if len(chon) < p["toi_thieu"]:
                raise LoiSo(f"Mỗi hồ sơ cần ít nhất {p['toi_thieu']} giám khảo, đang chọn {len(chon)}.")
            ds = []
            for k in sorted(chon):
                x, ly_do = gk[k], str(chon[k] or "").strip()
                if any(l.get("khai") for l in x["lien_quan"]):
                    raise LoiSo(f"{x['ten']} đã khai có quan hệ với đội này nên không được giao. Chọn giám khảo khác.")
                if x["lien_quan"] and not ly_do:
                    raise LoiSo(f"{x['ten']} có thể liên quan tới đội. Bỏ chọn, hoặc ghi lý do vẫn giao.")
                ds.append({"khoa": k, "ten": x["ten"], "lien_quan": x["lien_quan"], "ly_do": ly_do if x["lien_quan"] else None})
            if p["trang_thai"] != "da_phan_cong" or [(g["khoa"], g["ly_do"]) for g in p["giao"]["ds"]] != [(g["khoa"], g["ly_do"]) for g in ds]:
                con_moi(p["giao"], giao_da_xem, "phân công hồ sơ này cho " + ", ".join(g["ten"] for g in p["giao"]["ds"]) if p["giao"] else "")
                self._them(c, "phan_cong", id=_ma_moi(), ho_so=ho_so, phien_ban=phien_ban, duyet_bo=self.bo(ho_so)["duyet"]["id"], giao=json.dumps(ds, ensure_ascii=False), nguoi=nguoi, luc=bay_gio())
            return self.phan_cong(ho_so)

    def duoc_giao(self, ma):
        """Tên các giám khảo đang được giao hồ sơ này. Chưa giao, hoặc phải giao lại, thì báo LoiSo."""
        p = self.phan_cong(ma)
        if p["trang_thai"] != "da_phan_cong":
            raise LoiSo(f"Hồ sơ {ma} chưa phân công giám khảo xong nên chưa nhận điểm." if not p["doi"] else f"Phân công của {ma} cần xem lại: {'; '.join(p['doi'])}.")
        return [g["ten"] for g in p["giao"]["ds"]]
