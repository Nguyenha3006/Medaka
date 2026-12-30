"""Nhánh 4, phòng hồ sơ: các cảnh trợ lý dẫn giám khảo, và câu giám khảo hỏi. Chỉ mở cho hồ sơ người đã quyết Đạt, cùng cửa với bộ tài liệu chấm."""
import json
import re
import sys
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import call_ai as goi_ai  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import application_room as phong  # noqa: E402
import search_application as tim_trong  # noqa: E402
import answer_questions as ai_tra_loi  # noqa: E402
from ai_doc import LoiAI, tach_trang  # noqa: E402
from doc_tep import DIEN_THOAI, EMAIL, cho_ai  # noqa: E402
from so import gon  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from approval_ledger import SoDuyet  # noqa: E402
from review_ledger import _bat_buoc  # noqa: E402

DAI_NHAT = 500


class SoPhong(SoDuyet):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "room_ledger.sql", {"hoi_phong": "id"})

    def _vao_phong(self, ma):
        """(bộ tài liệu hiện hành, dữ liệu dựng cảnh). Chưa Đạt thì báo LoiSo như bộ tài liệu chấm."""
        b, d = self.bo(ma), lap_ban.lay(self, ma)
        d["tom_tat"] = b["tom_tat"]
        return b, d

    def phong(self, ma):
        with self._mo():
            b, d = self._vao_phong(ma)
            return {"ho_so": ma, "ten": b["ten"], "phien_ban": b["phien_ban"], "trang_thai": b["trang_thai"], "duyet": b["duyet"] and {k: b["duyet"][k] for k in ("nguoi", "luc")},
                    "tieng": tim_trong.tieng(" ".join(x["chu"] for x in self.dong(ma, b["phien_ban"]) if x["co"] is None)), "canh": phong.kich_ban(d)}

    def da_hoi(self, ma, nguoi):
        """Câu chính người này đã hỏi về bản hiện hành. Không đưa câu của giám khảo khác, để mỗi người chấm độc lập."""
        nguoi = _bat_buoc(nguoi, "tên bạn")
        with self._mo() as c:
            pb = self._vao_phong(ma)[0]["phien_ban"]
            return [self._doc_hoi(r) for r in self._chay(c, "SELECT * FROM hoi_phong WHERE ho_so = ? AND phien_ban = ? ORDER BY id", ma, pb) if r["nguoi"].casefold() == nguoi.casefold()]

    @staticmethod
    def _doc_hoi(r):
        return {**{k: r[k] for k in ("id", "cau_hoi", "mo_hinh", "loi", "luc")}, **json.loads(r["tra_loi"])}

    def hoi_phong(self, ma, phien_ban, cau_hoi, nguoi, goi=goi_ai.goi_gemini):
        """AI được gọi ngoài giao dịch để sổ không bị khóa trong lúc chờ. Không có khóa hoặc AI hỏng thì máy tự tìm trong hồ sơ."""
        nguoi, cau_hoi = _bat_buoc(nguoi, "tên bạn"), " ".join(_bat_buoc(cau_hoi, "câu hỏi").split())
        if len(cau_hoi) > DAI_NHAT:
            raise LoiSo(f"Câu hỏi dài quá {DAI_NHAT} ký tự. Viết ngắn lại rồi hỏi.")
        cau_hoi = DIEN_THOAI.sub("[điện thoại]", EMAIL.sub("[email]", cau_hoi))
        with self._mo():
            b, d = self._vao_phong(ma)
            if b["phien_ban"] != phien_ban:
                raise LoiSo(f"Hồ sơ đã có phiên bản {b['phien_ban']}. Mở lại phòng để xem bản mới.")
            cau_hoi = d["che"](cau_hoi)
            sach = [{**x, "goc": g["chu"], "chu": d["che"](x["chu"])} for g, x in ((g, cho_ai([g])[0]) for g in self.dong(ma, phien_ban) if g["co"] is None)]
        tl, mo_hinh, loi = {"loai": "tu_choi"}, None, None
        if not tim_trong.xin_nhan_xet(cau_hoi):
            tl = None
            if goi is not goi_ai.goi_gemini or goi_ai.co_khoa():
                mo_hinh = goi_ai.mo_hinh("tra_loi")
                try:
                    kq = ai_tra_loi.tra_loi(cau_hoi, tach_trang(sach), goi)
                    if kq["tinh_trang"] == "tra_loi":
                        tl = {"loai": "ai", "cau": [{**{k: v for k, v in c.items() if k.startswith("chu")}, "nguon": [self._cho(d, sach, n, c["chu"]) for n in c["nguon"]]} for c in kq["cau"]], "bo": kq["bo"]}
                    else:
                        tl = {"loai": "tu_choi"} if kq["tinh_trang"] == "xin_nhan_xet" else None
                except LoiAI as e:
                    loi = str(e)
            if tl is None:
                tl = self._tu_tim(d, sach, cau_hoi)
        nguon = [n for x in (*tl.get("cau", ()), *(y for m in tl.get("muc", ()) for y in m["y"])) for n in x["nguon"]] + tl.get("dong", [])
        lech = [x for x in phong.khac_nhau(d) if any(self._cung_cho(n, m) for n in nguon for y in x["ben"] for m in y["nguon"])]
        tl["lech"] = [x["ten"] for x in lech]
        if tl["loai"] in ("ai", "tim"):   # câu trả lời có thể chỉ chạm một bên, nên kèm đủ hai bên lấy từ sổ
            tl["khac"] = [tim_trong.hai_ben(x) for x in lech]
        with self._mo() as c:
            if self.bo(ma)["phien_ban"] != phien_ban:
                raise LoiSo("Hồ sơ vừa thay đổi trong lúc tìm câu trả lời. Mở lại phòng để xem bản mới.")
            self._them(c, "hoi_phong", id=(moi := _ma_moi()), ho_so=ma, phien_ban=phien_ban, cau_hoi=cau_hoi, tra_loi=json.dumps(tl, ensure_ascii=False), mo_hinh=mo_hinh, loi=loi, nguoi=nguoi, luc=bay_gio())
            return self._doc_hoi(self._chay(c, "SELECT * FROM hoi_phong WHERE id = ?", moi)[0])

    @staticmethod
    def _cung_cho(a, b):
        x, y = gon(a["trich"]), gon(b["trich"])
        return a["tep"] == b["tep"] and a["trang"] == b["trang"] and bool(x and y) and (x in y or y in x)

    @staticmethod
    def _cho(d, sach, n, cau):
        """Câu AI trích thành một nguồn mở được. Câu nằm trong một dòng bị che tên thì tô vàng cả dòng gốc."""
        dong = next((x for x in sach if x["tep"] == n["tep"] and re.match(rf"(?:trang|slide) {n['trang']}\b", x["vi_tri"] or "") and gon(n["trich"]) in gon(x["chu"])), None)
        goc = dong["goc"] if dong and dong["goc"] != dong["chu"] else n["trich"]
        return {**phong.nguon(d, {"id": "ai", "tep": n["tep"], "trang": n["trang"], "vi_tri": dong and dong["vi_tri"], "trich": n["trich"]}), "goc": goc, "so": next((s for x in phong.SO.findall(phong.LA_NGAY.sub(" ", cau)) if (s := phong.con_so(x, goc))), None)}

    @staticmethod
    def _tu_tim(d, sach, cau_hoi):
        if muc := tim_trong.trong_so(d, cau_hoi):
            return {"loai": "so", "muc": muc}
        ra = []
        for x in tim_trong.trong_chu(sach, cau_hoi):
            m = re.match(r"(?:trang|slide) (\d+)", x["vi_tri"] or "")
            ra.append({**phong.nguon(d, {"id": "tim", "tep": x["tep"], "trang": int(m[1]) if m else None, "vi_tri": x["vi_tri"], "trich": x["chu"]}), "goc": x["goc"]})
        return {"loai": "tim", "dong": ra} if ra else {"loai": "khong_thay", "khac_tieng": tim_trong.tieng(cau_hoi) != tim_trong.tieng(" ".join(x["chu"] for x in sach))}
