"""Nhánh 4, phần duyệt: người xem bộ tài liệu rồi bấm duyệt. Chưa duyệt thì không có đường nào đưa bộ này cho giám khảo.

Duyệt gắn với đúng nội dung đã xem. Hồ sơ, đánh giá hay cách xếp tiêu chí làm nội dung đổi thì phải duyệt lại. Người xem lỗi quyết Đạt lại mà
tài liệu không khác chữ nào thì bản đã duyệt vẫn dùng: đội khác nộp trùng email không được làm mất công chấm.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import write_drafts as viet  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from call_ai import goi_gemini, kem_ten, nhan  # noqa: E402
from check_pack import kiem  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from rulebook_ledger import SoLuat  # noqa: E402
from review_ledger import LoiDaDoi, _bat_buoc  # noqa: E402

BAN = ("ban_1_trang", "bo_tai_lieu")
NHAP = '<span class="nhap">Nháp, chờ người duyệt</span>'


def ngay_vn(luc):
    return "/".join(str(int(x)) for x in luc[:10].split("-")[::-1])


def _noi_dung(ban):
    """Phần giám khảo đọc được, bỏ mã trong sổ và bỏ dòng ai quyết Đạt ngày nào."""
    than = "\0".join(ban[k].split("<body", 1)[1] for k in BAN)
    return re.sub(r'(<span data-co="(?:nguoi|ngay)">)[^<]*', r"\1", re.sub(r' data-(?:bc|ph|them|cau)="[^"]*"', "", than))


class SoDuyet(SoLuat):
    def __init__(self, thu_muc):
        super().__init__(thu_muc)
        self._tao_bang(DAY / "approval_ledger.sql", {"duyet_bo": "id"})
        self._tao_bang(duong_dan.AI / "ai_drafts.sql", {"nhap_ai": "id"})

    # --- Bản AI viết nháp, dùng chung cho nhánh 4 và 6

    def _nhap(self, c, loai, ho_so, vao):
        """Bản nháp gần nhất viết từ đúng dữ liệu này, hoặc None."""
        ds = self._chay(c, "SELECT * FROM nhap_ai WHERE loai = ? AND ho_so = ? AND dua_tren = ? AND ket_qua IS NOT NULL ORDER BY id DESC LIMIT 1", loai, ho_so, viet.bam(vao))
        return {**ds[0], "ket_qua": json.loads(ds[0]["ket_qua"])} if ds else None

    def _viet_nhap(self, loai, ho_so, nguoi, lay_vao, lam):
        """Gọi AI ngoài giao dịch để sổ không bị khóa trong lúc chờ. Lần hỏng cũng được ghi.

        lay_vao gọi lại lúc ghi: trong lúc AI viết mà hồ sơ đổi, hoặc người đã duyệt bản đang có, thì không ghi đè.
        """
        nguoi, vao = _bat_buoc(nguoi, "tên bạn"), lay_vao()
        ket_qua = loi = None
        try:
            ket_qua = lam(vao)
        except LoiAI as e:
            loi = str(e)
        with self._mo() as c:
            if viet.bam(lay_vao()) != viet.bam(vao):
                raise LoiSo("Hồ sơ vừa thay đổi trong lúc AI viết. Bấm lại để viết theo nội dung mới.")
            self._them(c, "nhap_ai", id=_ma_moi(), loai=loai, ho_so=ho_so, dua_tren=viet.bam(vao), mo_hinh=nhan(f"viet_{loai}"), ban_loi_dan=viet.ban_loi_dan(loai),
                       ket_qua=None if loi else json.dumps(ket_qua, ensure_ascii=False), loi=loi, nguoi=nguoi, luc=bay_gio())
        if loi:
            raise LoiSo(f"AI chưa viết được: {loi}. Bản không có AI vẫn dùng bình thường.")

    def viet_tom_tat(self, ho_so, nguoi, goi=goi_gemini):
        def lay_vao():
            with self._mo():
                if self.bo(ho_so)["trang_thai"] == "da_duyet":
                    raise LoiSo("Bộ tài liệu này đã được duyệt nên AI không viết lại.")
                return lap_ban.cho_ai(lap_ban.lay(self, ho_so))
        self._viet_nhap("tom_tat", ho_so, nguoi, lay_vao, lambda v: viet.tom_tat(v["trich"], v["so_dang_lech"], kem_ten(goi, self, ho_so)))
        return self.bo(ho_so)

    def bo(self, ma):
        """Bộ hiện hành và tình trạng duyệt. Hồ sơ chưa Đạt thì báo LoiSo."""
        with self._mo() as c:
            d = lap_ban.lay(self, ma)
            d["tom_tat"] = nhap = self._nhap(c, "tom_tat", ma, lap_ban.cho_ai(d))
            ban = {"ban_1_trang": lap_ban.ban_1_trang(d), "bo_tai_lieu": lap_ban.bo_tai_lieu(d)}
            bam = hashlib.sha256("\0".join(ban[k].split("<body", 1)[1] for k in BAN).encode()).hexdigest()
            ds = self._chay(c, "SELECT d.*, q.phien_ban FROM duyet_bo d JOIN quyet_dinh q ON q.id = d.quyet_dinh WHERE q.ho_so = ? ORDER BY d.id DESC LIMIT 1", ma)
            cuoi = ds[0] if ds else None
            qd = d["h"]["quyet_dinh"][-1]["id"]
            con_dung = bool(cuoi and cuoi["phien_ban"] == d["h"]["phien_ban"] and _noi_dung(cuoi) == _noi_dung(ban))
            return {"ho_so": ma, "ten": d["h"]["ten"], "phien_ban": d["h"]["phien_ban"], "quyet_dinh": qd, "khuon": d["khuon"], "bam": bam, "ban": ban, "duyet": cuoi, "tom_tat": nhap,
                    "trang_thai": "da_duyet" if con_dung else "can_duyet_lai" if cuoi else "cho_duyet"}

    def duyet_bo(self, ho_so, phien_ban, bam, nguoi):
        nguoi = _bat_buoc(nguoi, "tên người duyệt")
        self.luat_khong_doi()
        with self._mo() as c:
            b = self.bo(ho_so)
            if (b["phien_ban"], b["bam"]) != (phien_ban, bam):
                raise LoiDaDoi("Bộ tài liệu vừa thay đổi. Đọc lại rồi duyệt.")
            if loi := [x for k in BAN for x in kiem(b["ban"][k], self.thu_muc / "so.db", ho_so)]:
                raise LoiSo("Bộ tài liệu không khớp sổ, chưa duyệt được: " + loi[0])
            if b["trang_thai"] != "da_duyet":
                self._them(c, "duyet_bo", id=_ma_moi(), quyet_dinh=b["quyet_dinh"], bam=bam, **b["ban"], nguoi=nguoi, luc=bay_gio())
            return self.bo(ho_so)

    def bo_cho_giam_khao(self, ma):
        """Đường duy nhất để lấy bộ tài liệu cho giám khảo: đúng bản người đã duyệt, thay nhãn nháp bằng tên người duyệt."""
        b = self.bo(ma)
        if b["trang_thai"] != "da_duyet":
            raise LoiSo(f"Bộ tài liệu của {ma} chưa được người duyệt, nên chưa chuyển cho giám khảo.")
        dau = f'<span class="duyet">{lap_ban.escape(b["duyet"]["nguoi"])} duyệt ngày {ngay_vn(b["duyet"]["luc"])}</span>'
        return {"duyet": b["duyet"]["id"], "khuon": b["khuon"], "phien_ban": b["phien_ban"], **{k: b["duyet"][k].replace(NHAP, dau, 1) for k in BAN}}
