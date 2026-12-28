"""Sổ hồ sơ chung: chỉ thêm, có phiên bản, mọi phát hiện trỏ về bằng chứng gốc.

Mọi câu SQL của Medaka nằm ở đây và trong so_cai*.sql. Đổi sang PostgreSQL thì chỉ sửa tệp này: cách mở kết nối
và khóa trong _mo(), chỗ tạo bảng trong __init__ (dùng so_cai_postgres.sql), dấu ? thành %s trong _chay().
"""
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

THU_MUC = Path(__file__).parent
MAC_DINH = Path(os.environ.get("MEDAKA_SO") or THU_MUC.parent / "du-lieu")
HUONG = ("dat", "yeu_cau_bo_sung", "khong_dat_hoac_qua_han", "bao_cao_sau_xet_chon")
_khoa, _cuoi = threading.Lock(), 0


class LoiSo(ValueError):
    """Yêu cầu không hợp lệ với sổ, ví dụ hồ sơ hay phiên bản không có."""


def bay_gio():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _ma_moi():
    """Mã tăng dần theo thời gian, nên sắp theo id là đúng thứ tự ghi."""
    global _cuoi
    with _khoa:
        _cuoi = max(_cuoi + 1, time.time_ns())
        return f"{_cuoi:020d}-{uuid.uuid4().hex[:8]}"


def _ghi_gia_tri(gt):
    return None if gt is None else str(gt)


def _doc_gia_tri(s):
    """'HKD 120000' -> 120000 và '75' -> 75, để các nhánh so bằng số. Chữ và tháng giữ nguyên."""
    m = re.fullmatch(r"(?:HKD )?(-?\d+(?:\.\d+)?)", s or "")
    if not m:
        return s
    x = float(m[1])
    return int(x) if x == int(x) else x


class SoCai:
    def __init__(self, thu_muc=None):
        self.thu_muc = Path(thu_muc or MAC_DINH)
        (self.thu_muc / "tep").mkdir(parents=True, exist_ok=True)
        with self._mo() as c:
            if not self._chay(c, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'quyet_dinh'"):
                for lenh in _tach_lenh((THU_MUC / "so_cai.sql").read_text(encoding="utf-8") + (THU_MUC / "so_cai_sqlite.sql").read_text(encoding="utf-8")):
                    c.execute(lenh)

    @contextmanager
    def _mo(self):
        """Một giao dịch: xong hết hoặc không ghi gì. BEGIN IMMEDIATE để hai lần nộp cùng lúc không lấy trùng số phiên bản."""
        c = sqlite3.connect(self.thu_muc / "so.db", timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA foreign_keys = ON")
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    @staticmethod
    def _chay(c, sql, *tham_so):
        return [dict(r) for r in c.execute(sql, tham_so).fetchall()]

    def _them(self, c, bang, **cot):
        self._chay(c, f"INSERT INTO {bang} ({', '.join(cot)}) VALUES ({', '.join('?' * len(cot))})", *cot.values())

    # --- Nhánh 1: tệp và phiên bản

    def nop(self, ho_so, cac_tep):
        """cac_tep: [(tên, nội dung bytes, các dòng đã tách)], là đủ bộ tệp của lần nộp. Trả (phiên bản, có tạo mới không)."""
        ho_so, ten = str(ho_so).strip(), [t[0] for t in cac_tep]
        if not ho_so or not ten or len(set(ten)) != len(ten):
            raise LoiSo("thiếu mã hồ sơ, thiếu tệp, hoặc hai tệp trùng tên")
        bam = [hashlib.sha256(nd).hexdigest() for _, nd, _ in cac_tep]
        for b, (_, nd, _) in zip(bam, cac_tep):
            self._luu_tep(b, nd)
        with self._mo() as c:
            cu = self._phien_ban_cuoi(c, ho_so)
            if cu and {(t["ten"], t["bam"]) for t in self._tep(c, ho_so, cu)} == set(zip(ten, bam)):
                return cu, False
            for b, (t, _, dong) in zip(bam, cac_tep):
                self._them(c, "tep", id=_ma_moi(), ho_so=ho_so, phien_ban=cu + 1, ten=t, bam=b, dong=json.dumps(dong, ensure_ascii=False), luc=bay_gio())
            return cu + 1, True

    def _luu_tep(self, bam, nd):
        dich = self.thu_muc / "tep" / bam
        if not dich.exists():
            tam = dich.with_name(f"{bam}.{uuid.uuid4().hex}.tam")
            tam.write_bytes(nd)
            os.replace(tam, dich)

    def _phien_ban_cuoi(self, c, ho_so):
        return self._chay(c, "SELECT COALESCE(MAX(phien_ban), 0) AS n FROM tep WHERE ho_so = ?", ho_so)[0]["n"]

    def _tep(self, c, ho_so, phien_ban):
        ds = self._chay(c, "SELECT * FROM tep WHERE ho_so = ? AND phien_ban = ? ORDER BY id", ho_so, phien_ban)
        if not ds:
            raise LoiSo(f"không có hồ sơ '{ho_so}' phiên bản {phien_ban}")
        return ds

    def dong(self, ho_so, phien_ban):
        with self._mo() as c:
            return [d for t in self._tep(c, ho_so, phien_ban) for d in json.loads(t["dong"])]

    # --- Ghi một lượt chạy

    def ghi_lan_chay(self, nhanh, ho_so, phien_ban, bat_dau, khuon, ban_bo_luat, *, doc_tu=None, mo_hinh=None, ban_loi_dan=None, loi=None,
                     bang_chung=(), phat_hien=()):
        """Ghi lượt chạy cùng kết quả trong một giao dịch. Bảng chặn nhánh ghi sai phần của mình."""
        with self._mo() as c:
            tep = {t["ten"]: t["id"] for t in self._tep(c, ho_so, phien_ban)}
            if doc_tu and not self._chay(c, "SELECT 1 FROM lan_chay WHERE id = ? AND nhanh = 1 AND ho_so = ? AND phien_ban = ?", doc_tu, ho_so, phien_ban):
                raise LoiSo("lượt nhánh 1 được đọc không thuộc phiên bản này")
            lan = _ma_moi()
            self._them(c, "lan_chay", id=lan, ho_so=ho_so, phien_ban=phien_ban, nhanh=nhanh, doc_tu=doc_tu, bat_dau=bat_dau, ket_thuc=bay_gio(),
                       mo_hinh=mo_hinh, ban_loi_dan=ban_loi_dan, khuon=khuon, ban_bo_luat=ban_bo_luat, loi=loi)
            for b in bang_chung:
                so = re.match(r"(?:trang|slide) (\d+)", b["vi_tri"] or "")
                self._them(c, "bang_chung", id=_ma_moi(), lan_chay=lan, nhanh=nhanh, tep_id=tep[b["tep"]] if b["tep"] else None, truong=b["chi_tieu"],
                           gia_tri=_ghi_gia_tri(b.get("gia_tri_ghi", b["gia_tri"])), trang=int(so[1]) if so else None, vi_tri=b["vi_tri"], trich=b["trich"], trich_that=int(b["trich_that"]),
                           trang_thai=b["trang_thai"], thoi_diem=b["thoi_diem"], loai=b["loai"], cach_doc=b["cach_doc"])
            for p in phat_hien:
                nguon = list(dict.fromkeys(n["id"] for n in p["nguon"]))
                if not nguon:
                    raise LoiSo(f"phát hiện {p['loai']}:{p['chi_tieu']} không có bằng chứng gốc")
                pid = _ma_moi()
                self._them(c, "phat_hien", id=pid, lan_chay=lan, nhanh=nhanh, loai=p["loai"], chi_tieu=p["chi_tieu"], noi_dung=p["noi_dung"], quy_tac=p.get("quy_tac"))
                for i, n in enumerate(nguon):
                    self._them(c, "nguon_phat_hien", phat_hien=pid, bang_chung=n, thu_tu=i)
            return lan

    # --- Đọc

    def _lan_cuoi(self, c, ho_so, phien_ban, nhanh):
        """Lượt mới nhất chạy trọn vẹn; chưa có thì lấy lượt mới nhất. AI hỏng ở lần chạy lại không che mất lần đọc tốt."""
        ds = self._chay(c, "SELECT * FROM lan_chay WHERE ho_so = ? AND phien_ban = ? AND nhanh = ? ORDER BY CASE WHEN loi IS NULL THEN 0 ELSE 1 END, id DESC LIMIT 1",
                        ho_so, phien_ban, nhanh)
        return ds[0] if ds else None

    def _bang_chung(self, c, dieu_kien, *tham_so):
        ds = self._chay(c, "SELECT b.*, t.ten AS tep, t.ho_so AS ho_so FROM bang_chung b LEFT JOIN tep t ON t.id = b.tep_id " + dieu_kien, *tham_so)
        return [{**b, "chi_tieu": b["truong"], "gia_tri": _doc_gia_tri(b["gia_tri"]), "gia_tri_goc": b["gia_tri"], "trich_that": bool(b["trich_that"])} for b in ds]

    def doc_bang_chung(self, ho_so, phien_ban):
        """Trả (lượt nhánh 1, bằng chứng của lượt đó)."""
        with self._mo() as c:
            self._tep(c, ho_so, phien_ban)
            lan = self._lan_cuoi(c, ho_so, phien_ban, 1)
            if not lan:
                raise LoiSo("nhánh 1 chưa chạy cho phiên bản này")
            return lan, self._bang_chung(c, "WHERE b.lan_chay = ? ORDER BY b.id", lan["id"])

    def lien_he_ho_so_khac(self, ho_so, khuon):
        """Email trong phiên bản mới nhất của các hồ sơ khác cùng chương trình: {hồ sơ: [bằng chứng]}."""
        ra = {}
        with self._mo() as c:
            for r in self._chay(c, "SELECT ho_so, MAX(phien_ban) AS n FROM tep WHERE ho_so <> ? GROUP BY ho_so ORDER BY ho_so", ho_so):
                lan = self._lan_cuoi(c, r["ho_so"], r["n"], 1)
                if lan and lan["khuon"] == khuon:
                    ra[r["ho_so"]] = self._bang_chung(c, "WHERE b.lan_chay = ? AND b.truong = 'contact_email' AND b.trang_thai = 'khop' ORDER BY b.id", lan["id"])
        return ra

    def dang_bi_bao_trung_voi(self, ho_so):
        """Các hồ sơ khác mà lượt nhánh 3 hiện hành của bản mới nhất đang báo trùng email với ho_so."""
        with self._mo() as c:
            return {ma for ma, lan in self._lan_3_hien_hanh(c, ho_so).items() if self._chay(
                c, "SELECT 1 FROM phat_hien p JOIN nguon_phat_hien n ON n.phat_hien = p.id JOIN bang_chung b ON b.id = n.bang_chung "
                   "JOIN lan_chay l ON l.id = b.lan_chay WHERE p.lan_chay = ? AND p.loai = 'trung_ho_so' AND l.ho_so = ? LIMIT 1", lan["id"], ho_so)}

    def da_chay_nhanh_3(self, tru):
        """{hồ sơ khác: phiên bản mới nhất}, chỉ gồm hồ sơ mà bản mới nhất đã qua nhánh 3."""
        with self._mo() as c:
            return {ma: lan["phien_ban"] for ma, lan in self._lan_3_hien_hanh(c, tru).items()}

    def phien_ban_moi_nhat(self, ho_so):
        with self._mo() as c:
            return self._phien_ban_cuoi(c, ho_so)

    def _lan_3_hien_hanh(self, c, tru):
        ds = self._chay(c, "SELECT ho_so, MAX(phien_ban) AS n FROM tep WHERE ho_so <> ? GROUP BY ho_so ORDER BY ho_so", tru)
        lan = {r["ho_so"]: self._lan_cuoi(c, r["ho_so"], r["n"], 3) for r in ds}
        return {ma: x for ma, x in lan.items() if x}

    def phieu(self, ho_so, phien_ban=None):
        """Mọi thứ người xem lỗi cần về một phiên bản. Nhánh 2, 3 dựa trên bằng chứng cũ thì nằm trong can_chay_lai."""
        with self._mo() as c:
            moi_nhat = self._phien_ban_cuoi(c, ho_so)
            phien_ban = phien_ban or moi_nhat
            tep = self._tep(c, ho_so, phien_ban)
            lan = {n: self._lan_cuoi(c, ho_so, phien_ban, n) for n in (1, 2, 3)}
            ph = []
            for n in (2, 3):
                for p in self._chay(c, "SELECT * FROM phat_hien WHERE lan_chay = ? ORDER BY id", lan[n]["id"]) if lan[n] else []:
                    nguon = self._bang_chung(c, "JOIN nguon_phat_hien n ON n.bang_chung = b.id WHERE n.phat_hien = ? ORDER BY n.thu_tu", p["id"])
                    ph.append({**p, "nguon": [{k: x[k] for k in ("id", "ho_so", "tep", "trang", "vi_tri", "trich", "trang_thai")} for x in nguon]})
            bc = self._bang_chung(c, "WHERE b.lan_chay = ? ORDER BY b.id", lan[1]["id"]) if lan[1] else []
            qd = self._chay(c, "SELECT * FROM quyet_dinh WHERE ho_so = ? AND phien_ban = ? ORDER BY id", ho_so, phien_ban)
            return {"ho_so": ho_so, "phien_ban": phien_ban, "phien_ban_moi_nhat": moi_nhat,
                    "tep": [{k: t[k] for k in ("ten", "bam", "luc")} for t in tep],
                    "lan_chay": {str(n): x for n, x in lan.items()},
                    "chua_chay": [n for n, x in lan.items() if not x],
                    "can_chay_lai": [n for n in (2, 3) if lan[n] and lan[n]["doc_tu"] != lan[1]["id"]],
                    "phat_hien": ph,
                    # Mã id tăng theo thời gian. True: có lượt kiểm mới sau quyết định cuối, ví dụ đội khác vừa nộp trùng email.
                    "kiem_lai_sau_quyet_dinh": bool(qd and any(x and x["id"] > qd[-1]["id"] for x in (lan[2], lan[3]))),
                    "can_nguoi_xem": [{"truong": b["truong"], "gia_tri": b["gia_tri_goc"], **{k: b[k] for k in ("tep", "trang", "trich")}}
                                      for b in bc if b["trang_thai"] == "can_nguoi_xem" and b["cach_doc"] == "AI"],
                    "quyet_dinh": qd}

    # --- Người xem lỗi

    def quyet_dinh(self, ho_so, phien_ban, nguoi, huong, ly_do):
        """Chỉ người ghi, không nhánh nào gọi hàm này. Đổi ý thì ghi thêm dòng mới; dòng cuối là quyết định hiện hành."""
        nguoi, ly_do = str(nguoi or "").strip(), str(ly_do or "").strip()
        if huong not in HUONG or not nguoi or not ly_do:
            raise LoiSo("cần tên người quyết, một trong 4 hướng và lý do")
        p = self.phieu(ho_so, phien_ban)
        if p["phien_ban_moi_nhat"] != phien_ban:
            raise LoiSo(f"hồ sơ đã có phiên bản {p['phien_ban_moi_nhat']}, hãy xem bản mới")
        if p["chua_chay"] or p["can_chay_lai"]:
            raise LoiSo(f"nhánh {', '.join(map(str, p['chua_chay'] + p['can_chay_lai']))} chưa kiểm xong bản này")
        q = {"id": _ma_moi(), "ho_so": ho_so, "phien_ban": phien_ban, "nguoi": nguoi, "luc": bay_gio(), "huong": huong, "ly_do": ly_do}
        with self._mo() as c:
            self._them(c, "quyet_dinh", **q)
        return q


def _tach_lenh(sql):
    """Tách từng câu lệnh, để tạo bảng nằm trọn trong một giao dịch (executescript tự COMMIT giữa chừng)."""
    lenh = ""
    for d in sql.splitlines(keepends=True):
        lenh += d
        if sqlite3.complete_statement(lenh):
            yield lenh
            lenh = ""
