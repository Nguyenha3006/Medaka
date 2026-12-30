"""Bước Phân công, nằm giữa nhánh 4 và giám khảo chấm: danh sách giám khảo, kiểm tra xung đột lợi ích, người giao.

Mã chỉ gợi ý. Giao người có thể liên quan tới đội thì phải ghi lý do. Hồ sơ hoặc thông tin giám khảo đổi thì kiểm lại và phải giao lại.
"""
import hashlib
import io
import json
import re
import sys
import unicodedata
from email.utils import parseaddr
from pathlib import Path

from openpyxl import load_workbook

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import sheet_languages as bang_tieng  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import conflict_check as lien_quan  # noqa: E402
from room_ledger import SoPhong  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from review_ledger import KHONG_SO, LoiDaDoi, _bat_buoc, con_moi  # noqa: E402

COT = {"ten": "Tên", "don_vi": "Đơn vị", "email": "Email", "chuyen_mon": "Chuyên môn", "khai_bao": "Khai báo quan hệ"}


def _tru_khi_cham(ds):
    """Khai trên phiếu chấm thì người phân công được báo, nhưng không tự làm hỏng phân công đang có: phiếu đó đã không được tính."""
    return [x for x in ds if "khi_cham" not in x]


def khai_da_xem(g):
    """Mã lời khai có quan hệ mới nhất mà người phân công đã thấy lúc giao, "" là chưa thấy lời khai nào."""
    return max((x["khi_cham"] for x in g["lien_quan"] if "khi_cham" in x), default="")


class SoPhanCong(SoPhong):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "assignment_ledger.sql", {"giam_khao": "id", "phan_cong": "id"})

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
        import intake_channels as kenh   # nằm trong hàm: kenh nạp sổ, mà sổ nạp tệp này
        kenh.xet_excel(noi_dung)
        try:
            wb = load_workbook(io.BytesIO(noi_dung), data_only=True)
            w = wb.worksheets[0]
        except Exception as e:
            raise LoiSo("Không mở được tệp Excel. Mở tệp bằng Excel, lưu lại dạng .xlsx rồi nạp lại.") from e
        bang_tieng.ve_viet(wb, {w.title: list(COT.values())})   # chỉ đọc trang đầu, tên trang đặt sao cũng được
        dau = {str(o.value).strip().casefold(): o.column for o in w[1] if o.value is not None}
        if thieu := [t for t in COT.values() if t.casefold() not in dau]:
            raise LoiSo(f"Bảng giám khảo thiếu cột {', '.join(thieu)}. Cần đủ các cột: {', '.join(COT.values())}.")
        ds = [{k: w.cell(r, dau[t.casefold()]).value for k, t in COT.items()} for r in range(2, w.max_row + 1)]
        ds = [x for x in ds if any(v is not None and str(v).strip() for v in x.values()) and not str(x["ten"] or "").startswith(("Ví dụ:", "Example:", "例如："))]   # dòng ví dụ trong mẫu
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
            ds_gk = self.cac_giam_khao()
            loi_khai, con = self._cac_loi_khai(c, ma, hs), {x["khoa"] for x in ds_gk}
            gk = [{**x, "lien_quan": lien_quan.soat(x, hs) + self._khai_cua(x, loi_khai, con), "khai": lien_quan.khai_khac(x), "ten_chua_ro": lien_quan.ten_chua_ro(x["ten"]) or lien_quan.ten_khac_chu(x["ten"], hs["thanh_vien"]), "hop": lien_quan.hop(x, hs["dong"]), "chon": x["khoa"] in cu, "ly_do": cu.get(x["khoa"], {}).get("ly_do")} for x in ds_gk]
            for x in gk:
                if x["ly_do"] and khai_da_xem(x) and self._ly_do_cu(c, ma, h["phien_ban"], x, x["ly_do"]):
                    x["ly_do"] = None   # màn hình điền sẵn ly_do, mà lý do này không dùng lại được
            gk.sort(key=lambda x: (bool(x["lien_quan"]), -len(x["hop"]), len(x["dang_giao"]), x["ten"]))
            nay = {x["khoa"]: x for x in gk}
            doi = []
            if ds:
                if ds[0]["duyet_bo"] != b["duyet"]["id"]:
                    doi.append("bộ tài liệu đã được duyệt lại sau khi giao")
                doi += [f"{g['ten']} không còn trong danh sách giám khảo" for k, g in cu.items() if k not in nay]
                doi += [f"{g['ten']} có kết quả kiểm tra liên quan khác lúc giao" for k, g in cu.items() if k in nay and _tru_khi_cham(nay[k]["lien_quan"]) != _tru_khi_cham(g["lien_quan"])]
                # Điểm của người chỉ trùng tên cũng chưa được tính, mà người đó không tự khai gì, nên phải để người phân công xem.
                doi += [f"{g['ten']} trùng tên với một người đã khai có quan hệ mà nay không còn trong danh sách" for k, g in cu.items() if k in nay and any(l.get("minh") and l.get("trung_ten") and l["khi_cham"] > khai_da_xem(g) for l in nay[k]["lien_quan"])]
            bam = hashlib.sha256(json.dumps([[x["khoa"], x["lien_quan"]] for x in sorted(gk, key=lambda x: x["khoa"])], ensure_ascii=False).encode()).hexdigest()
            return {"ho_so": ma, "phien_ban": h["phien_ban"], "toi_thieu": self._toi_thieu(b["khuon"]), "giam_khao": gk, "bam": bam, "khai_bao_doi": lien_quan.khai_bao(hs["dong"]), "doi": doi,
                    "giao": ds and {"id": ds[0]["id"], "nguoi": ds[0]["nguoi"], "luc": ds[0]["luc"], "ds": list(cu.values())} or None, "trang_thai": "cho_phan_cong" if not ds else "can_giao_lai" if doi else "da_phan_cong"}

    def _khai_khi_cham(self, c, ma):
        """[{id, khoa, ten, chu, noi, luc}] các lời khai có quan hệ trên phiếu màn hình và trong bảng Excel, ở mọi phiên bản của hồ sơ. Tầng chấm điểm điền vào."""
        return []

    def _cac_loi_khai(self, c, ma, hs):
        """Mọi lời khai có quan hệ từng ghi cho hồ sơ này, cũ trước mới sau. Sổ chỉ thêm, nên bản khai trong danh sách giám khảo bị sửa đi rồi vẫn còn ở đây."""
        rows = self._chay(c, "SELECT * FROM giam_khao ORDER BY id")
        cuoi, thu = {r["khoa"]: r for r in rows}, {}
        for r in rows:
            thu.setdefault(r["khoa"], set()).add(r["email"].strip().casefold())
        ds = self._khai_khi_cham(c, ma)
        for r in rows:
            for x in lien_quan.tu_khai(r["khai_bao"], hs):
                nay = r is cuoi[r["khoa"]]
                if x.get("khai") or nay and x["chu"] == lien_quan.KHONG_RO:   # khai chung chung rồi ghi rõ lại thì theo lần sau
                    ds.append({"id": r["id"], "khoa": r["khoa"], "ten": r["ten"], "chu": "Giám khảo từng khai có quan hệ trong danh sách giám khảo", "noi": x["noi"], "trich": x["trich"], "luc": r["luc"], "dang_ghi": nay and not r["nghi"]})
        return [{**x, "thu": thu.get(x["khoa"], set()) - {""}} for x in sorted(ds, key=lambda x: x["id"])]

    @staticmethod
    def _khai_cua(x, loi_khai, con):
        """Các lời khai có thể là của giám khảo x. minh: đúng người này, hoặc trùng tên với người khai nay không còn trong danh sách. Còn lại chỉ là hỏi người giao, máy không gộp hai người."""
        ra = {}
        for k in loi_khai:
            cung = k["khoa"] == x["khoa"]
            muc = 2 if cung else lien_quan.cung_ten(k["ten"], x["ten"])
            minh = cung or muc == 2 and k["khoa"] not in con
            if cung:
                if k.get("dang_ghi"):
                    continue   # bản khai hiện hành đã được soát ở lien_quan.soat
                chu = k["chu"]
            elif muc or x["email"].strip().casefold() in k["thu"]:
                chu = f"{'Trùng tên với' if muc == 2 else 'Tên gần giống' if muc else 'Trùng email với'} {k['ten']}, người đã khai có quan hệ"
            else:
                continue
            ra[chu] = {"chu": chu, "noi": k["noi"], "trich": k.get("trich", ""), "khi_cham": k["id"], "luc": k["luc"], **({"minh": True} if minh else {}), **({} if cung else {"trung_ten": True})}
        return list(ra.values())

    @staticmethod
    def khai_con_chan(p):
        """{khóa: lời khai} của người đã khai có quan hệ mà sau đó chưa ai giao lại kèm lý do. Điểm của họ không được tính, dù tới từ màn hình hay bảng Excel."""
        da_xem = {g["khoa"]: khai_da_xem(g) for g in p["giao"]["ds"]} if p["giao"] else {}
        cua = {x["khoa"]: max((l for l in x["lien_quan"] if l.get("minh")), key=lambda l: l["khi_cham"], default=None) for x in p["giam_khao"]}
        return {k: l for k, l in cua.items() if l and l["khi_cham"] > da_xem.get(k, "")}

    def _ly_do_cu(self, c, ma, phien_ban, x, ly_do):
        """x đã có lời khai mà lý do vẫn giao lại là lý do viết trước lời khai đó, hoặc viết cho bản nộp trước: câu báo. Lý do viết cho đúng lần này thì None."""
        chu = lambda s: " ".join(re.findall(r"\w+", lien_quan.gon(s)))  # noqa: E731
        lan = [(r["phien_ban"], khai_da_xem(g)) for r in self._chay(c, "SELECT phien_ban, giao FROM phan_cong WHERE ho_so = ? ORDER BY id", ma) for g in json.loads(r["giao"]) if g["khoa"] == x["khoa"] and g["ly_do"] and chu(g["ly_do"]) == chu(ly_do)]
        nay = khai_da_xem(x)
        if not lan or (phien_ban, nay) in lan:
            return None
        if lan[-1][1] == nay:
            return f"Hồ sơ có bản nộp mới sau lần giao trước, nên lý do ghi cho {x['ten']} ở bản trước không dùng lại được. Bỏ chọn, hoặc ghi lý do mới."
        if any(l.get("minh") and l["khi_cham"] == nay for l in x["lien_quan"]):
            return f"{x['ten']} khai có quan hệ sau lần giao trước, nên lý do ghi lần đó không dùng lại được. Bỏ chọn, hoặc ghi lý do mới."
        return f"Người trùng hoặc gần trùng tên với {x['ten']} vừa khai có quan hệ, nên lý do ghi lần giao trước không dùng lại được. Bỏ chọn, hoặc ghi lý do mới."

    def goi_y_vong(self):
        """Đề nghị phân công cho mọi hồ sơ đang chờ, chia đều số hồ sơ mỗi người trước rồi mới tới chuyên môn. Chỉ đề nghị, người bấm mới giao.

        Người có dấu hiệu liên quan, hoặc tên máy không tách được để so, thì không bao giờ được đề nghị. Hồ sơ không đủ người sạch thì để người giao tự chọn."""
        with self._mo():
            ds, tu_lam, them, cho = [], [], {}, []
            for h in self.cac_ho_so():
                ma = h["ho_so"]
                if h.get("du_an") or h["trang_thai"] != "dat" or self.bo(ma)["trang_thai"] != "da_duyet":
                    continue
                p = self.phan_cong(ma)
                if p["trang_thai"] == "da_phan_cong":
                    continue
                if p["trang_thai"] == "can_giao_lai":   # đã giao một lần rồi đổi: người giao cần đọc vì sao đổi
                    tu_lam.append({"ho_so": ma, "ten": h["ten"], "vi_sao": "Đã phân công trước đó nhưng có thay đổi. " + "; ".join(p["doi"])})
                    continue
                sach = [g for g in p["giam_khao"] if not g["lien_quan"] and not g["ten_chua_ro"]]
                if len(sach) < p["toi_thieu"]:
                    tu_lam.append({"ho_so": ma, "ten": h["ten"], "vi_sao": f"Chỉ có {len(sach)} giám khảo máy không thấy liên quan, cần ít nhất {p['toi_thieu']}"})
                    continue
                cho.append((h, p, sach))
            thu_tu = {h["ho_so"]: i for i, (h, _, _) in enumerate(cho)}
            tai = lambda g: len(g["dang_giao"]) + them.get(g["khoa"], 0)  # noqa: E731
            for h, p, sach in sorted(cho, key=lambda x: len(x[2])):   # hồ sơ ít người chấm được thì chia trước, để những người đó không bị dồn việc
                ma = h["ho_so"]
                chon = sorted(sach, key=lambda g: (tai(g), -len(g["hop"]), g["ten"]))[:p["toi_thieu"]]
                for g in chon:
                    them[g["khoa"]] = them.get(g["khoa"], 0) + 1
                ds.append({"ho_so": ma, "ten": h["ten"], "phien_ban": p["phien_ban"], "bam": p["bam"], "tranh": [g["ten"] for g in p["giam_khao"] if g["lien_quan"]],
                           "giam_khao": [{"khoa": g["khoa"], "ten": g["ten"], "don_vi": g["don_vi"], "hop": g["hop"], "khai": (g["khai_bao"] or "").strip()} for g in chon]})
            ds.sort(key=lambda x: thu_tu[x["ho_so"]])
            return {"de_nghi": ds, "tu_lam": tu_lam, "tai": [{"ten": g["ten"], "dang": len(g["dang_giao"]), "them": them.get(g["khoa"], 0)} for g in self.cac_giam_khao()]}

    def giao_vong(self, ds, nguoi):
        """Giao một lần theo đề nghị người vừa xem. Một hồ sơ đã đổi thì không ghi hồ sơ nào, để người giao luôn biết chắc cái gì đã được ghi."""
        nguoi = _bat_buoc(nguoi, "tên người phân công")
        if not ds or len({x["ho_so"] for x in ds}) != len(ds):
            raise LoiSo("Chưa chọn hồ sơ nào để phân công." if not ds else "Một hồ sơ có mặt hai lần trong danh sách.")
        with self._mo():
            for x in ds:
                if self.phan_cong(x["ho_so"])["trang_thai"] == "da_phan_cong":
                    raise LoiDaDoi(f"{x['ho_so']} vừa được người khác phân công. Mở lại đề nghị rồi xem lại.")
                self.giao(x["ho_so"], x["phien_ban"], x["bam"], dict.fromkeys(x["giam_khao"]), nguoi)
            return self.goi_y_vong()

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
                if khai_da_xem(x) and (cu := self._ly_do_cu(c, ho_so, phien_ban, x, ly_do)):
                    raise LoiSo(cu)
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
