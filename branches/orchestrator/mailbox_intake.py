"""Lấy hồ sơ từ hộp thư của ban tổ chức qua IMAP. Chỉ đọc: không xóa, không đánh dấu đã đọc, không gửi thư.

Tài khoản ghi trong .env (MEDAKA_THU_MAY, MEDAKA_THU_TAI_KHOAN, MEDAKA_THU_MAT_KHAU). Không ghi thì phần này tắt.
Chỉ tải thư có mã hồ sơ trong tiêu đề hoặc có tệp đính kèm. Giờ tới là giờ máy chủ thư nhận, không phải giờ người gửi ghi.
"""
import imaplib
import json
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from email import message_from_bytes, policy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import intake_channels as kenh  # noqa: E402
import auto_intake as tiep_nhan  # noqa: E402
from ai_doc import doc_env  # noqa: E402

NGHI, LUI_NGAY, TOI_DA = 60, 30, 100 * 2**20   # giây giữa hai lần xem; lần đầu xem lại mấy ngày; thư lớn nhất


def cau_hinh():
    e = doc_env()
    m = {k: (e.get(f"MEDAKA_THU_{t}") or "").strip() for k, t in (("may", "MAY"), ("tai_khoan", "TAI_KHOAN"), ("mat_khau", "MAT_KHAU"), ("hop", "HOP"))}
    return {**m, "hop": m["hop"] or "INBOX"} if m["may"] and m["tai_khoan"] and m["mat_khau"] else None


def _noi(ch):
    m = imaplib.IMAP4_SSL(ch["may"], timeout=30)
    m.login(ch["tai_khoan"], ch["mat_khau"])
    return m


def _co_ten_tep(bs):
    return bool(re.search(rb'"(?:file)?name\*?(?:\d\*?)?"', bs, re.I))


def lay_thu(so, ch, noi=_noi):
    """Tải các thư mới vào hộp nhận. Trả số thư đã lấy. Vị trí đã đọc tới nằm ở hop-thu.json trong thư mục sổ."""
    nho = so.thu_muc / "hop-thu.json"
    try:
        cu = json.loads(nho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cu = {}
    m, lay = noi(ch), 0
    try:
        tt, tra = m.select(f'"{ch["hop"]}"', readonly=True)
        if tt != "OK":
            raise OSError(f"Không mở được thư mục thư “{ch['hop']}”")
        ma_hop = (m.response("UIDVALIDITY")[1] or [b""])[0]
        ma_hop, dau = (ma_hop or b"0").decode(), f"{ch['tai_khoan']}|{ch['hop']}"
        tu = cu["uid"] if (cu.get("hop"), cu.get("ma_hop")) == (dau, ma_hop) else 0
        d = date.today() - timedelta(days=LUI_NGAY)
        tieu_chi = f"UID {tu + 1}:*" if tu else f"SINCE {d.day}-{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[d.month - 1]}-{d.year}"
        uid = sorted(int(x) for x in (m.uid("SEARCH", None, tieu_chi)[1][0] or b"").split())
        for u in (u for u in uid if u > tu):
            if _mot_thu(so, m, ma_hop, u):
                lay += 1
            nho.write_text(json.dumps({"hop": dau, "ma_hop": ma_hop, "uid": u}), encoding="utf-8")
        return lay
    finally:
        try:
            m.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def _phan(tra):
    """(phần mô tả, nội dung) của một lệnh FETCH."""
    return b" ".join(x[0] if isinstance(x, tuple) else x for x in tra if x), next((x[1] for x in tra if isinstance(x, tuple)), b"")


def _mot_thu(so, m, ma_hop, u):
    mo_ta, dau = _phan(m.uid("FETCH", str(u), "(INTERNALDATE RFC822.SIZE BODYSTRUCTURE BODY.PEEK[HEADER.FIELDS (SUBJECT)])")[1])
    tieu_de = str(message_from_bytes(dau, policy=policy.default)["subject"] or "")
    if not kenh.ma_goi_y(tieu_de) and not _co_ten_tep(mo_ta):
        return False
    luc = imaplib.Internaldate2tuple(mo_ta)
    kem = {"nguon": "hop_thu"} | ({"luc": datetime.fromtimestamp(time.mktime(luc), timezone.utc).isoformat(), "gio_tu": "may_chu_thu"} if luc else {})
    ten, co = f"thu-{ma_hop}-{u}.eml", re.search(rb"RFC822\.SIZE (\d+)", mo_ta)
    noi_dung = b"" if co and int(co[1]) > TOI_DA else _phan(m.uid("FETCH", str(u), "(BODY.PEEK[])")[1])[1]
    if not noi_dung:   # thư quá lớn hoặc tải hỏng: giữ phần đầu thư để người vẫn thấy có thư này
        noi_dung = _phan(m.uid("FETCH", str(u), "(BODY.PEEK[HEADER])")[1])[1]
    hop = kenh.thu_muc_hop(so)
    tam = hop / f".tam-{ten}"
    tam.write_bytes(noi_dung)
    tiep_nhan.ghi_kem(so, ten, **kem)
    tam.replace(hop / ten)
    return True


class DocThu(threading.Thread):
    """Xem hộp thư mỗi phút. Mất mạng hay sai mật khẩu thì ghi câu lỗi cho màn hình, rồi thử lại lượt sau."""

    def __init__(self, so, ch, noi=_noi, nghi=NGHI):
        super().__init__(daemon=True, name="doc-thu")
        self.so, self.ch, self.noi, self.nghi = so, ch, noi, nghi
        self.luc, self.loi, self.dung = None, None, threading.Event()

    def mot_lan(self):
        try:
            if tiep_nhan.mo_nhan(self.so):
                lay_thu(self.so, self.ch, self.noi)
                self.luc, self.loi = datetime.now(timezone.utc).isoformat(timespec="seconds"), None
        except imaplib.IMAP4.error:
            self.loi = "Máy chủ thư từ chối đăng nhập hoặc không cho đọc. Kiểm tra tài khoản và mật khẩu ứng dụng trong .env"
        except OSError:
            self.loi = "Chưa nối được máy chủ thư. Kiểm tra mạng và MEDAKA_THU_MAY trong .env"

    def run(self):
        while not self.dung.is_set():
            self.mot_lan()
            self.dung.wait(self.nghi)

    def tinh_trang(self):
        return {"tai_khoan": self.ch["tai_khoan"], "luc": self.luc, "loi": self.loi}
