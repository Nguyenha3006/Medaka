"""Tài khoản, vai và phiên đăng nhập của ban tổ chức. Nằm ở du-lieu/tai-khoan.db, dùng chung cho mọi vòng trên máy này.

Mật khẩu chỉ lưu dạng băm scrypt có muối riêng. Trình duyệt giữ một mã phiên ngẫu nhiên, trong sổ chỉ có mã băm của nó.
Người quản lý không đặt mật khẩu cho người khác: máy phát mã dùng một lần, người nhận mã tự đặt mật khẩu của mình.
Sai mật khẩu nhiều lần thì tên đó tạm khóa ở mọi máy lạ. Trình duyệt đã từng đăng nhập đúng bằng tài khoản đó có hạn mức riêng, nên người lạ gõ sai mãi cũng không khóa được chủ.
Quên mật khẩu của chủ vòng thì người ngồi ở máy này chạy: python server/accounts.py cap-lai <tên đăng nhập>
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import unicodedata
from contextlib import closing
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402

TEP = duong_dan.DU_LIEU / "tai-khoan.db"
CHU, SOAT, HOI_DONG, GIAM_KHAO, GIU_TIEN, XEM = "chu", "soat", "hoi_dong", "giam_khao", "giu_tien", "xem"
VAI = {CHU: "Chủ vòng", SOAT: "Người soát", HOI_DONG: "Hội đồng", GIAM_KHAO: "Giám khảo", GIU_TIEN: "Giữ tiền", XEM: "Chỉ xem"}
DAI_IT_NHAT, SAI_TOI_DA, KHOA_PHUT = 10, 5, 15
PHIEN_NGHI, PHIEN_DAI = timedelta(hours=12), timedelta(days=7)   # không dùng 12 giờ, hoặc đã đủ 7 ngày, thì đăng nhập lại
MA_SONG = timedelta(days=7)
MAY_QUEN, MAY_TOI_DA = timedelta(days=90), 10   # nhớ trình duyệt đã đăng nhập đúng trong 90 ngày, mỗi tài khoản nhiều nhất 10 trình duyệt
MAY = ContextVar("medaka_may_quen", default=None)   # {"gui": mã máy trình duyệt gửi lên, "moi": mã phải gửi về}, access_guard.py đặt cho các đường đăng nhập
N, R, P = 2**15, 8, 3
SAI = "Tên đăng nhập hoặc mật khẩu chưa đúng."
BI_CHO = f"Sai mật khẩu {SAI_TOI_DA} lần liền nên tài khoản tạm khóa {KHOA_PHUT} phút. Chờ rồi thử lại, hoặc nhờ chủ vòng cấp mã mới."


class LoiTaiKhoan(Exception):
    """Câu cho người dùng đọc. ma: mã trả lời HTTP."""

    def __init__(self, cau, ma=409):
        super().__init__(cau)
        self.ma = ma


def _bay_gio():
    return datetime.now(timezone.utc)


def _chuan(chu):
    return " ".join(unicodedata.normalize("NFC", str(chu or "")).split())


def bam_mat_khau(mk, muoi=None):
    muoi = muoi or secrets.token_bytes(16)
    b = hashlib.scrypt(unicodedata.normalize("NFKC", mk).encode(), salt=muoi, n=N, r=R, p=P, maxmem=128 * N * R * 2, dklen=32)
    return f"scrypt${N}${R}${P}${muoi.hex()}${b.hex()}"


def dung_mat_khau(mk, luu):
    _, n, r, p, muoi, b = luu.split("$")
    n, r, p = int(n), int(r), int(p)
    thu = hashlib.scrypt(unicodedata.normalize("NFKC", mk).encode(), salt=bytes.fromhex(muoi), n=n, r=r, p=p, maxmem=128 * n * r * 2, dklen=32)
    return hmac.compare_digest(thu.hex(), b)


_GIA = bam_mat_khau(secrets.token_hex(8))   # tên đăng nhập không có vẫn phải băm một lần, để thời gian trả lời không cho biết tên nào có thật


def _bam_phien(ma):
    return hashlib.sha256(ma.encode()).hexdigest()


class TaiKhoan:
    def __init__(self, tep=TEP):
        self.tep, self._khoa = Path(tep), threading.Lock()
        self.tep.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._mo()) as c, c:
            c.executescript((Path(__file__).parent / "accounts.sql").read_text(encoding="utf-8"))
        if os.name != "nt":
            os.chmod(self.tep, 0o600)

    def _mo(self):
        c = sqlite3.connect(self.tep, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def _ghi(self, lam):
        """Một lần ghi trọn vẹn: hoặc xong hết, hoặc không ghi gì."""
        with self._khoa, closing(self._mo()) as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                ra = lam(c)
                c.commit()
                return ra
            except BaseException:
                c.rollback()
                raise

    @staticmethod
    def _nk(c, ai, viec, chi_tiet=None):
        c.execute("INSERT INTO nhat_ky (luc, dang_nhap, viec, chi_tiet) VALUES (?, ?, ?, ?)", (_bay_gio().isoformat(), ai, viec, chi_tiet))

    def ghi_nhat_ky(self, ai, viec, chi_tiet=None):
        self._ghi(lambda c: self._nk(c, ai, viec, chi_tiet))

    @staticmethod
    def _ra(r):
        return {"id": r["id"], "dang_nhap": r["dang_nhap"], "ten": r["ten"], "vai": json.loads(r["vai"]), "giam_khao": r["giam_khao"], "phai_doi": bool(r["phai_doi"]), "nghi": bool(r["nghi"])}

    # --- Kiểm chỗ người dùng điền

    @staticmethod
    def _soat_mat_khau(mk, *khong_giong):
        if not isinstance(mk, str) or len(mk) < DAI_IT_NHAT:
            raise LoiTaiKhoan(f"Mật khẩu cần ít nhất {DAI_IT_NHAT} ký tự.")
        if len(mk) > 200:
            raise LoiTaiKhoan("Mật khẩu dài quá 200 ký tự.")
        try:
            mk.encode()
        except UnicodeEncodeError:
            raise LoiTaiKhoan("Mật khẩu có ký tự hỏng. Gõ lại rồi thử tiếp.") from None
        thuong = mk.casefold()
        if len(set(thuong)) < 4 or any(x and len(x) >= 3 and x.casefold() in thuong for x in khong_giong) or re.fullmatch(r"(?:0?1234567890?|matkhau|password|passw0rd|qwerty(?:uiop)?|asdfghjkl?|abc|abcdefgh?i?j?|iloveyou|letmein|welcome|admin(?:istrator)?|medaka)\W*\d*\W*", thuong):
            raise LoiTaiKhoan("Mật khẩu này quá dễ đoán. Đừng dùng tên của bạn, dãy số liền nhau hay một ký tự lặp lại.")

    @staticmethod
    def _soat_ten(dang_nhap, ten):
        dn, ten = _chuan(dang_nhap).lower(), _chuan(ten)
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,39}", dn):
            raise LoiTaiKhoan("Tên đăng nhập dài từ 3 tới 40 ký tự, chỉ gồm chữ không dấu, số, dấu chấm, gạch ngang và gạch dưới.")
        if not 2 <= len(ten) <= 120:
            raise LoiTaiKhoan("Điền họ tên, tên này được ghi vào sổ cạnh mỗi quyết định.")
        return dn, ten

    @staticmethod
    def _soat_vai(vai, giam_khao):
        vai = [v for v in VAI if v in set(vai or ())]
        if not vai:
            raise LoiTaiKhoan("Chọn ít nhất một vai cho người này.")
        if GIAM_KHAO in vai and not giam_khao:
            raise LoiTaiKhoan("Vai Giám khảo cần gắn với một người trong danh sách giám khảo, để máy biết hồ sơ nào được giao cho họ.")
        return vai, (giam_khao if GIAM_KHAO in vai else None)

    # --- Lần đầu và đăng nhập

    def chua_co_ai(self):
        with closing(self._mo()) as c:
            return not c.execute("SELECT 1 FROM tai_khoan LIMIT 1").fetchone()

    def tao_chu_dau_tien(self, dang_nhap, ten, mat_khau):
        dn, ten = self._soat_ten(dang_nhap, ten)
        self._soat_mat_khau(mat_khau, dn, ten)
        b = bam_mat_khau(mat_khau)

        def lam(c):
            if c.execute("SELECT 1 FROM tai_khoan LIMIT 1").fetchone():
                raise LoiTaiKhoan("Vòng này đã có chủ. Đăng nhập, hoặc nhờ chủ vòng tạo tài khoản cho bạn.")
            self._chen(c, dn, ten, [CHU], None, b, 0, None)
            self._nk(c, dn, "tao_chu")
            return self._mo_phien(c, c.execute("SELECT * FROM tai_khoan WHERE dang_nhap = ?", (dn,)).fetchone())
        return self._ghi(lam)

    @staticmethod
    def _chen(c, dn, ten, vai, gk, b, phai_doi, ma_het):
        try:
            c.execute("INSERT INTO tai_khoan (id, dang_nhap, ten, khoa_ten, vai, giam_khao, mat_khau, phai_doi, ma_het, luc) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (secrets.token_hex(8), dn, ten, ten.casefold(), json.dumps(vai), gk, b, phai_doi, ma_het, _bay_gio().isoformat()))
        except sqlite3.IntegrityError as e:
            raise LoiTaiKhoan("Tên đăng nhập này đã có người dùng." if "dang_nhap" in str(e) else "Đã có người mang đúng họ tên này. Thêm đơn vị vào tên để sổ ghi rõ ai là ai.") from e

    def _mo_phien(self, c, r):
        ma, luc = secrets.token_urlsafe(32), _bay_gio().isoformat()
        self._nho_may(c, r["id"], luc)
        c.execute("INSERT INTO phien (bam, tai_khoan, luc, cuoi) VALUES (?, ?, ?, ?)", (_bam_phien(ma), r["id"], luc, luc))
        return ma, self._ra(r)

    # --- Đếm lần sai. Mỗi tên gõ vào, có thật hay bịa, rơi vào một trong 65.536 ô và được đếm y như nhau:
    # không dò được tên nào có tài khoản, bảng không phình mãi, và gõ thật nhiều tên bịa chỉ thêm khóa chứ không xóa được khóa nào.

    @staticmethod
    def _o_ten(dn):
        return hashlib.sha256(dn.encode(errors="replace")).hexdigest()[:4]

    @staticmethod
    def _may_quen(c, id, nay):
        may = MAY.get()
        gui = str(may and may["gui"] or "")
        return bool(c.execute("SELECT 1 FROM may_quen WHERE bam = ? AND tai_khoan = ? AND luc > ?", (_bam_phien(gui[:200]), id or "", (nay - MAY_QUEN).isoformat())).fetchone()) and bool(gui)

    @staticmethod
    def _nho_may(c, id, luc):
        """Đăng nhập đúng thì nhớ trình duyệt này. Lần nào cũng đổi mã mới, nên mã ai đó đặt sẵn vào trình duyệt của người khác không dùng được."""
        if (may := MAY.get()) is None:
            return
        may["moi"] = secrets.token_urlsafe(32)
        cu, moi = _bam_phien(str(may["gui"] or "")[:200]), _bam_phien(may["moi"])
        c.execute("DELETE FROM may_quen WHERE luc < ?", ((datetime.fromisoformat(luc) - MAY_QUEN).isoformat(),))
        c.execute("UPDATE may_quen SET bam = ? WHERE bam = ?", (moi, cu))
        c.execute("INSERT OR REPLACE INTO may_quen (bam, tai_khoan, luc) VALUES (?, ?, ?)", (moi, id, luc))
        c.execute("DELETE FROM may_quen WHERE tai_khoan = ? AND bam NOT IN (SELECT bam FROM may_quen WHERE tai_khoan = ? ORDER BY luc DESC LIMIT ?)", (id, id, MAY_TOI_DA))

    @staticmethod
    def _dang_cho(c, o, nay):
        t = c.execute("SELECT cho_toi FROM ten_la WHERE dang_nhap = ?", (o,)).fetchone()
        return bool(t and t["cho_toi"] and datetime.fromisoformat(t["cho_toi"]) > nay)

    @staticmethod
    def _dem_sai(c, o, nay):
        """Đếm một lần sai. Đủ số lần thì khóa tạm và đếm lại từ đầu."""
        c.execute("DELETE FROM ten_la WHERE luc < ?", ((nay - timedelta(days=1)).isoformat(),))
        c.execute("INSERT OR IGNORE INTO ten_la (dang_nhap, luc) VALUES (?, ?)", (o, nay.isoformat()))
        sai = c.execute("SELECT sai FROM ten_la WHERE dang_nhap = ?", (o,)).fetchone()["sai"] + 1
        gt = (0, (nay + timedelta(minutes=KHOA_PHUT)).isoformat()) if sai >= SAI_TOI_DA else (sai, None)
        c.execute("UPDATE ten_la SET sai = ?, cho_toi = ?, luc = ? WHERE dang_nhap = ?", (*gt, nay.isoformat(), o))

    def _dem(self, c, o, dn, nay):
        """Sai ở máy quen thì tính vào cả hạn mức chung, để bỏ bánh quy đi cũng không được đoán tiếp. Hạn mức chung đang khóa thì để yên, đếm thêm sẽ thành mở khóa."""
        self._dem_sai(c, o, nay)
        if o != (chung := self._o_ten(dn)) and not self._dang_cho(c, chung, nay):
            self._dem_sai(c, chung, nay)

    @staticmethod
    def _xoa_dem(c, *o):
        c.executemany("DELETE FROM ten_la WHERE dang_nhap = ?", [(x,) for x in o])

    def dang_nhap(self, dang_nhap, mat_khau):
        """(mã phiên, tài khoản). Sai nhiều lần thì tài khoản phải chờ; câu báo lỗi không cho biết tên đăng nhập có thật hay không."""
        dn, mat_khau = _chuan(dang_nhap).lower()[:80], str(mat_khau or "")[:400]
        with closing(self._mo()) as c:
            r = c.execute("SELECT * FROM tai_khoan WHERE dang_nhap = ?", (dn,)).fetchone()
        dung = dung_mat_khau(mat_khau, r["mat_khau"] if r else _GIA) and bool(r)

        def lam(c):
            nay = _bay_gio()
            t = r and c.execute("SELECT * FROM tai_khoan WHERE id = ?", (r["id"],)).fetchone()
            o = t["id"] if self._may_quen(c, t and t["id"], nay) else self._o_ten(dn)   # tên bịa cũng tra bảng, để thời gian trả lời như nhau
            if self._dang_cho(c, o, nay):
                self._nk(c, dn, "dang_nhap_bi_cho")
                return LoiTaiKhoan(BI_CHO, 429)
            if not dung or t["mat_khau"] != r["mat_khau"] or t["nghi"] or (t["ma_het"] and datetime.fromisoformat(t["ma_het"]) < nay):
                self._dem(c, o, dn, nay)
                self._nk(c, dn, "dang_nhap_sai")
                return LoiTaiKhoan(SAI, 401)
            self._xoa_dem(c, o)   # chủ vào được từ máy quen thì khóa của người lạ vẫn giữ nguyên
            c.execute("DELETE FROM phien WHERE cuoi < ? OR luc < ?", ((nay - PHIEN_NGHI).isoformat(), (nay - PHIEN_DAI).isoformat()))
            self._nk(c, dn, "dang_nhap")
            return self._mo_phien(c, t)
        ra = self._ghi(lam)   # lỗi được trả ra chứ không ném, để số lần sai đã đếm không bị hủy
        if isinstance(ra, LoiTaiKhoan):
            raise ra
        return ra

    def cua_phien(self, ma):
        """Tài khoản đang giữ phiên này, None khi phiên hết hạn hoặc tài khoản đã nghỉ."""
        if not ma or len(ma) > 200:
            return None
        nay, b = _bay_gio(), _bam_phien(ma)
        with closing(self._mo()) as c:
            r = c.execute("SELECT t.*, p.luc AS mo_luc, p.cuoi FROM phien p JOIN tai_khoan t ON t.id = p.tai_khoan WHERE p.bam = ?", (b,)).fetchone()
        if not r or r["nghi"] or datetime.fromisoformat(r["cuoi"]) < nay - PHIEN_NGHI or datetime.fromisoformat(r["mo_luc"]) < nay - PHIEN_DAI:
            return None
        if datetime.fromisoformat(r["cuoi"]) < nay - timedelta(minutes=5):   # không ghi ở mỗi lần gọi
            self._ghi(lambda c: c.execute("UPDATE phien SET cuoi = ? WHERE bam = ?", (nay.isoformat(), b)))
        return self._ra(r)

    def dang_xuat(self, ma):
        self._ghi(lambda c: c.execute("DELETE FROM phien WHERE bam = ?", (_bam_phien(ma or ""),)))

    def doi_mat_khau(self, id, cu, moi):
        """Đổi xong thì mọi phiên cũ hết hiệu lực. Trả mã phiên mới."""
        with closing(self._mo()) as c:
            r = c.execute("SELECT * FROM tai_khoan WHERE id = ?", (id,)).fetchone()
        dung = r and dung_mat_khau(str(cu or "")[:400], r["mat_khau"])

        def soat(c):
            """Đoán mật khẩu cũ qua đường này cũng bị đếm như lúc đăng nhập."""
            t, nay = c.execute("SELECT * FROM tai_khoan WHERE id = ?", (id,)).fetchone(), _bay_gio()
            o = t and (id if self._may_quen(c, id, nay) else self._o_ten(t["dang_nhap"]))
            if t and self._dang_cho(c, o, nay):
                return LoiTaiKhoan(BI_CHO, 429)
            if not dung:
                if t:
                    self._dem(c, o, t["dang_nhap"], nay)
                self._nk(c, t and t["dang_nhap"], "doi_mat_khau_sai")
                return LoiTaiKhoan("Mật khẩu đang dùng chưa đúng.")
        if loi := self._ghi(soat):
            raise loi
        self._soat_mat_khau(moi, r["dang_nhap"], r["ten"])
        if moi == cu:
            raise LoiTaiKhoan("Mật khẩu mới phải khác mật khẩu đang dùng.")
        b = bam_mat_khau(moi)

        def lam(c):
            c.execute("UPDATE tai_khoan SET mat_khau = ?, phai_doi = 0, ma_het = NULL WHERE id = ?", (b, id))
            self._xoa_dem(c, id if self._may_quen(c, id, _bay_gio()) else self._o_ten(r["dang_nhap"]))
            c.execute("DELETE FROM phien WHERE tai_khoan = ?", (id,))
            c.execute("DELETE FROM may_quen WHERE tai_khoan = ?", (id,))   # đổi mật khẩu vì nghi có người biết thì máy của người đó cũng thành máy lạ
            self._nk(c, r["dang_nhap"], "doi_mat_khau")
            return self._mo_phien(c, c.execute("SELECT * FROM tai_khoan WHERE id = ?", (id,)).fetchone())
        return self._ghi(lam)

    # --- Chủ vòng quản lý người

    def cac(self):
        with closing(self._mo()) as c:
            cuoi = {r["dang_nhap"]: r["luc"] for r in c.execute("SELECT dang_nhap, max(luc) AS luc FROM nhat_ky WHERE viec = 'dang_nhap' GROUP BY dang_nhap")}
            return [{**self._ra(r), "lan_cuoi": cuoi.get(r["dang_nhap"])} for r in c.execute("SELECT * FROM tai_khoan ORDER BY luc, id")]

    def nhat_ky(self, so=200):
        with closing(self._mo()) as c:
            return [dict(r) for r in c.execute("SELECT * FROM nhat_ky ORDER BY id DESC LIMIT ?", (so,))]

    @staticmethod
    def _ma_tam():
        return "-".join("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(4)) for _ in range(4))

    def them(self, dang_nhap, ten, vai, giam_khao, ai):
        """Trả mã dùng một lần, chỉ hiện đúng lần này."""
        dn, ten = self._soat_ten(dang_nhap, ten)
        vai, gk = self._soat_vai(vai, giam_khao)
        ma = self._ma_tam()
        b = bam_mat_khau(ma)

        def lam(c):
            self._gk_trong(c, gk, None)
            self._chen(c, dn, ten, vai, gk, b, 1, (_bay_gio() + MA_SONG).isoformat())
            self._nk(c, ai, "them_tai_khoan", f"{dn}: {', '.join(vai)}")
            return ma
        return self._ghi(lam)

    @staticmethod
    def _gk_trong(c, gk, tru):
        if gk and (r := c.execute("SELECT ten FROM tai_khoan WHERE giam_khao = ? AND nghi = 0 AND id IS NOT ?", (gk, tru)).fetchone()):
            raise LoiTaiKhoan(f"Giám khảo này đã gắn với tài khoản của {r['ten']}.")

    @staticmethod
    def _con_chu(c):
        chu = [r["phai_doi"] for r in c.execute("SELECT vai, phai_doi FROM tai_khoan WHERE nghi = 0") if CHU in json.loads(r["vai"])]
        if not chu:
            raise LoiTaiKhoan("Phải còn ít nhất một chủ vòng đang hoạt động. Giao vai chủ cho người khác trước.")
        if all(chu):   # chỉ còn người chưa đặt mật khẩu: mã của họ hết hạn là không ai vào được nữa
            raise LoiTaiKhoan("Chủ vòng còn lại chưa đăng nhập lần nào. Đợi người đó đặt mật khẩu xong rồi hãy bỏ vai chủ này.")

    def sua(self, id, vai, giam_khao, nghi, ai):
        vai, gk = self._soat_vai(vai, giam_khao)

        def lam(c):
            r = c.execute("SELECT * FROM tai_khoan WHERE id = ?", (id,)).fetchone()
            if not r:
                raise LoiTaiKhoan("Không có tài khoản này.", 404)
            if not nghi:
                self._gk_trong(c, gk, id)
            c.execute("UPDATE tai_khoan SET vai = ?, giam_khao = ?, nghi = ? WHERE id = ?", (json.dumps(vai), gk, int(bool(nghi)), id))
            self._con_chu(c)
            if nghi:
                c.execute("DELETE FROM phien WHERE tai_khoan = ?", (id,))
            self._nk(c, ai, "sua_tai_khoan", f"{r['dang_nhap']}: {', '.join(vai)}{', nghỉ' if nghi else ''}")
        self._ghi(lam)

    def cap_lai(self, id, ai):
        """Mã mới dùng một lần; mật khẩu và mọi phiên cũ của người đó hết hiệu lực."""
        ma = self._ma_tam()
        b = bam_mat_khau(ma)

        def lam(c):
            r = c.execute("SELECT * FROM tai_khoan WHERE id = ?", (id,)).fetchone()
            if not r:
                raise LoiTaiKhoan("Không có tài khoản này.", 404)
            c.execute("UPDATE tai_khoan SET mat_khau = ?, phai_doi = 1, ma_het = ? WHERE id = ?", (b, (_bay_gio() + MA_SONG).isoformat(), id))
            self._xoa_dem(c, id, self._o_ten(r["dang_nhap"]))
            c.execute("DELETE FROM phien WHERE tai_khoan = ?", (id,))
            c.execute("DELETE FROM may_quen WHERE tai_khoan = ?", (id,))
            self._nk(c, ai, "cap_lai_ma", r["dang_nhap"])
            return ma
        return self._ghi(lam)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tk = TaiKhoan()
    if sys.argv[1:2] == ["cap-lai"] and len(sys.argv) == 3:
        x = next((x for x in tk.cac() if x["dang_nhap"] == sys.argv[2].lower()), None)
        if not x:
            sys.exit("Không có tên đăng nhập này.")
        print(f"Mã dùng một lần của {x['ten']}: {tk.cap_lai(x['id'], 'máy này')}\nĐăng nhập bằng mã này rồi đặt mật khẩu mới. Mã hết hạn sau {MA_SONG.days} ngày.")
    else:
        for x in tk.cac():
            print(f"{x['dang_nhap']}\t{x['ten']}\t{', '.join(VAI[v] for v in x['vai'])}{chr(9) + 'đã nghỉ' if x['nghi'] else ''}")
        print("Quên mật khẩu: python server/accounts.py cap-lai <tên đăng nhập>")
