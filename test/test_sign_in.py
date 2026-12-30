"""Đăng nhập, vai và khóa máy. Chạy: python -m unittest test_sign_in."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
from fastapi.testclient import TestClient  # noqa: E402

import access_guard as cua  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import accounts as tai_khoan  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from app import dung_demo, tao_app  # noqa: E402
from accounts import VAI, LoiTaiKhoan, TaiKhoan  # noqa: E402
from build_sample_judges import giao_thu  # noqa: E402

tai_khoan.N = 2**8   # băm nhẹ cho bài thử chạy nhanh; test_bam_that dùng mức thật
MK, MK2 = "ca nho mat tinh", "mot cau khac han"


class Goc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.goc = Path(tempfile.mkdtemp())
        dung_demo(cls.goc / "mau")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.goc, ignore_errors=True)

    def setUp(self):
        self.tm = Path(tempfile.mkdtemp())
        shutil.copytree(self.goc / "mau", self.tm / "so")
        self.tk = TaiKhoan(self.tm / "tk.db")
        p = mock.patch.object(cua, "TEP_KHOA", self.tm / "khoa.txt")
        p.start()
        self.addCleanup(p.stop)
        self.app = tao_app(self.tm / "so", tk=self.tk)
        self.so = self.app.state.so
        self.addCleanup(shutil.rmtree, self.tm, True)

    def khach(self):
        return TestClient(self.app)

    def chu(self):
        c = self.khach()
        r = c.post("/api/tai-khoan/dau-tien", json={"dang_nhap": "chu", "ten": "Chủ Vòng", "mat_khau": MK})
        self.assertEqual(r.status_code, 200, r.text)
        return c

    def nguoi(self, chu, dn, vai, gk=None, ten=None):
        r = chu.post("/api/tai-khoan/them", json={"dang_nhap": dn, "ten": ten or f"Người {dn}", "vai": vai, "giam_khao": gk})
        self.assertEqual(r.status_code, 200, r.text)
        c = self.khach()
        self.assertEqual(c.post("/api/tai-khoan/vao", json={"dang_nhap": dn, "mat_khau": r.json()["ma_tam"]}).status_code, 200)
        r = c.post("/api/tai-khoan/doi-mat-khau", json={"cu": r.json()["ma_tam"], "moi": MK2})
        self.assertEqual(r.status_code, 200, r.text)
        return c

    def duong(self, cach):
        return [r.path for r in self.app.routes if cach in (getattr(r, "methods", None) or ())]


class ChuaDangNhap(Goc):
    def test_moi_duong_deu_dong(self):
        self.chu()
        c, mo = self.khach(), {"/", "/api/toi", "/api/may"}
        for d in self.duong("GET"):
            r = c.get(re.sub(r"{[^}]+}", "1", d))
            self.assertEqual(r.status_code == 401, d not in mo, d)
        for d in self.duong("POST"):
            if d not in ("/api/tai-khoan/vao", "/api/tai-khoan/dau-tien"):
                self.assertEqual(c.post(d, json={}).status_code, 401, d)
        self.assertEqual(c.request("HEAD", "/api/tong").status_code, 401)
        self.assertEqual(c.put("/api/tong").status_code, 401)
        self.assertEqual(c.get("/api/may").json(), {"dang_chay": True})
        self.assertEqual(c.get("//api/tong").status_code, 401)

    def test_man_hinh_biet_can_lam_gi(self):
        c = self.khach()
        self.assertEqual({k: c.get("/api/toi").json()[k] for k in ("can_dang_nhap", "chua_co_ai", "toi")}, {"can_dang_nhap": True, "chua_co_ai": True, "toi": None})
        self.chu()
        self.assertFalse(c.get("/api/toi").json()["chua_co_ai"])

    def test_chi_tao_duoc_mot_chu_dau_tien(self):
        self.chu()
        r = self.khach().post("/api/tai-khoan/dau-tien", json={"dang_nhap": "ke-khac", "ten": "Kẻ Khác", "mat_khau": MK})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(len(self.tk.cac()), 1)


class DangNhap(Goc):
    def test_banh_quy_kin(self):
        r = self.khach().post("/api/tai-khoan/dau-tien", json={"dang_nhap": "chu", "ten": "Chủ Vòng", "mat_khau": MK})
        b = r.headers["set-cookie"].lower()
        self.assertIn("httponly", b)
        self.assertIn("samesite=strict", b)

    def test_khong_luu_mat_khau_hay_ma_phien(self):
        c = self.chu()
        ma = next(iter(c.cookies.jar)).value
        nd = b"".join(p.read_bytes() for p in self.tm.glob("tk.db*"))
        self.assertNotIn(MK.encode(), nd)
        self.assertNotIn(ma.encode(), nd)

    def test_sai_nam_lan_thi_cho(self):
        self.chu()
        c, vao = self.khach(), lambda mk: c.post("/api/tai-khoan/vao", json={"dang_nhap": "chu", "mat_khau": mk})
        self.assertEqual([vao("sai").status_code for _ in range(5)], [401] * 5)
        self.assertEqual(vao(MK).status_code, 429)
        sau = datetime.now(timezone.utc) + timedelta(minutes=tai_khoan.KHOA_PHUT + 1)
        with mock.patch.object(tai_khoan, "_bay_gio", lambda: sau):
            self.assertEqual(vao(MK).status_code, 200)

    def test_do_ten_dang_nhap_khong_ra_gi(self):
        """Gõ sai liên tiếp ở tên có thật và tên bịa thì nhận y hệt nhau, kể cả lúc bị khóa tạm."""
        self.chu()
        c = self.khach()
        thu = lambda d: [(r.status_code, r.json()["detail"]) for r in (c.post("/api/tai-khoan/vao", json={"dang_nhap": d, "mat_khau": "sai"}) for _ in range(7))]  # noqa: E731
        that, bia = thu("chu"), thu("ai-do")
        self.assertEqual(that, bia)
        self.assertEqual([x[0] for x in that], [401] * 5 + [429] * 2)

    def test_ten_khong_co_that_bao_y_nhu_sai_mat_khau(self):
        self.chu()
        c = self.khach()
        a, b = (c.post("/api/tai-khoan/vao", json={"dang_nhap": d, "mat_khau": "sai"}) for d in ("chu", "ai-do"))
        self.assertEqual((a.status_code, a.json()), (b.status_code, b.json()))

    def test_dang_xuat_thi_ma_phien_het_dung(self):
        c = self.chu()
        b = dict(c.cookies)
        self.assertEqual(c.get("/api/tong").status_code, 200)
        c.post("/api/tai-khoan/ra")
        self.assertEqual(TestClient(self.app, cookies=b).get("/api/tong").status_code, 401)

    def test_phien_het_han(self):
        c = self.chu()
        for dai in (tai_khoan.PHIEN_NGHI, tai_khoan.PHIEN_DAI):
            sau = datetime.now(timezone.utc) + dai + timedelta(minutes=1)
            with mock.patch.object(tai_khoan, "_bay_gio", lambda: sau):   # noqa: B023
                self.assertEqual(c.get("/api/tong").status_code, 401)

    def test_doi_mat_khau_dong_phien_cu(self):
        c = self.chu()
        b = dict(c.cookies)
        self.assertEqual(c.post("/api/tai-khoan/doi-mat-khau", json={"cu": "sai", "moi": MK2}).status_code, 409)
        self.assertEqual(c.post("/api/tai-khoan/doi-mat-khau", json={"cu": MK, "moi": MK2}).status_code, 200)
        self.assertEqual(c.get("/api/tong").status_code, 200)
        self.assertEqual(TestClient(self.app, cookies=b).get("/api/tong").status_code, 401)

    def test_doan_mat_khau_cu_cung_bi_dem(self):
        """Ai ngồi nhờ máy đang mở cũng không đoán mãi mật khẩu cũ được."""
        c = self.chu()
        doi = lambda cu: c.post("/api/tai-khoan/doi-mat-khau", json={"cu": cu, "moi": MK2}).status_code  # noqa: E731
        self.assertEqual([doi("sai") for _ in range(6)], [409] * 5 + [429])
        self.assertEqual(doi(MK), 429)
        with mock.patch.object(tai_khoan, "_bay_gio", lambda t=datetime.now(timezone.utc) + timedelta(minutes=tai_khoan.KHOA_PHUT + 1): t):
            self.assertEqual(doi(MK), 200)

    def test_ky_tu_hong_khong_lam_sap(self):
        c = self.khach()
        r = c.post("/api/tai-khoan/dau-tien", content=b'{"dang_nhap":"chu","ten":"Chu Vong","mat_khau":"ca nho mat \\ud800 tinh"}', headers={"content-type": "application/json"})
        self.assertIn(r.status_code, (409, 422), r.text)
        self.chu()
        for than in (b'{"dang_nhap":"chu","mat_khau":"\\ud800"}', b'{"dang_nhap":"\\ud800","mat_khau":"x"}'):
            self.assertIn(c.post("/api/tai-khoan/vao", content=than, headers={"content-type": "application/json"}).status_code, (401, 422), than)

    def test_mat_khau_yeu(self):
        for mk in ("ngan", "aaaaaaaaaaaa", "1234567890", "matkhau123", "chu-vong-2026", "Password2026"):
            with self.assertRaises(LoiTaiKhoan, msg=mk):
                TaiKhoan._soat_mat_khau(mk, "chu-vong", "Chủ Vòng")
        TaiKhoan._soat_mat_khau(MK, "chu", "Chủ Vòng")

    def test_bam_that(self):
        with mock.patch.object(tai_khoan, "N", 2**15):
            b = tai_khoan.bam_mat_khau(MK)
        self.assertTrue(b.startswith("scrypt$32768$8$3$"))
        self.assertTrue(tai_khoan.dung_mat_khau(MK, b))
        self.assertFalse(tai_khoan.dung_mat_khau(MK + " ", b))


class MayQuen(Goc):
    """Người lạ gõ sai mãi không khóa được chủ, mà cũng không có thêm đường nào để đoán nhanh hơn."""

    def vao(self, c, mk, dn="chu"):
        return c.post("/api/tai-khoan/vao", json={"dang_nhap": dn, "mat_khau": mk}).status_code

    def test_nguoi_la_khong_khoa_duoc_chu(self):
        c, la = self.chu(), self.khach()
        c.post("/api/tai-khoan/ra")
        for _ in range(3):   # khóa đi khóa lại vẫn vậy
            self.assertEqual([self.vao(la, "sai") for _ in range(6)][-1], 429)
            self.assertEqual(self.vao(c, MK), 200)
            self.assertEqual(c.post("/api/tai-khoan/doi-mat-khau", json={"cu": "sai", "moi": MK2}).status_code, 409)
            self.assertEqual(self.vao(c, MK), 200)
            self.assertEqual(self.vao(la, MK), 429)   # chủ vào được thì khóa của người lạ vẫn còn

    def test_may_quen_cung_chi_duoc_sai_nam_lan(self):
        c, la = self.chu(), self.khach()
        self.assertEqual([self.vao(c, "sai") for _ in range(6)], [401] * 5 + [429])
        self.assertEqual(self.vao(c, MK), 429)
        self.assertEqual(self.vao(la, MK), 429)   # bỏ bánh quy đi cũng không được đoán tiếp
        with mock.patch.object(tai_khoan, "_bay_gio", lambda t=datetime.now(timezone.utc) + timedelta(minutes=tai_khoan.KHOA_PHUT + 1): t):
            self.assertEqual((self.vao(la, MK), self.vao(c, MK)), (200, 200))

    def test_sai_o_may_quen_khong_mo_khoa_cho_nguoi_la(self):
        c, la = self.chu(), self.khach()
        [self.vao(la, "sai") for _ in range(5)]
        self.assertEqual(self.vao(c, "sai"), 401)
        self.assertEqual(self.vao(la, "sai"), 429)

    def test_nhieu_may_quen_dung_chung_mot_han_muc(self):
        c, hai = self.chu(), self.khach()
        self.assertEqual(self.vao(hai, MK), 200)
        self.assertEqual([self.vao(x, "sai") for x in (c, hai, c, hai, c, hai)], [401] * 5 + [429])

    def test_quen_voi_tai_khoan_nay_khong_la_quen_voi_tai_khoan_khac(self):
        chu = self.chu()
        c, la = self.nguoi(chu, "xem", ["xem"]), self.khach()
        [self.vao(la, "sai") for _ in range(5)]
        self.assertEqual(self.vao(c, MK), 429)
        self.assertEqual(self.vao(TestClient(self.app, cookies={"medaka_80_may": "x" * 43}), MK), 429)

    def test_ma_may_doi_moi_lan_va_khong_luu_nguyen_van(self):
        c = self.chu()
        may = lambda: next(x for x in c.cookies.jar if x.name.endswith("_may"))  # noqa: E731
        cu = may().value
        r = c.post("/api/tai-khoan/vao", json={"dang_nhap": "chu", "mat_khau": MK})
        b = next(x for x in r.headers.get_list("set-cookie") if "_may=" in x).lower()
        self.assertTrue("httponly" in b and "samesite=strict" in b and "path=/api/tai-khoan" in b, b)
        self.assertNotEqual(may().value, cu)
        nd = b"".join(p.read_bytes() for p in self.tm.glob("tk.db*"))
        self.assertFalse(cu.encode() in nd or may().value.encode() in nd)
        [self.vao(self.khach(), "sai") for _ in range(5)]
        self.assertEqual(self.vao(TestClient(self.app, cookies={may().name: cu}), MK), 429)   # mã cũ hết dùng
        self.assertNotIn("set-cookie", self.khach().post("/api/tai-khoan/vao", json={"dang_nhap": "chu", "mat_khau": "sai"}).headers)

    def test_doi_mat_khau_va_cap_ma_moi_thi_quen_het_may_cu(self):
        c, hai = self.chu(), self.khach()
        self.vao(hai, MK)
        self.assertEqual(c.post("/api/tai-khoan/doi-mat-khau", json={"cu": MK, "moi": MK2}).status_code, 200)
        [self.vao(self.khach(), "sai") for _ in range(5)]
        self.assertEqual((self.vao(hai, MK2), self.vao(c, MK2)), (429, 200))
        self.tk.cap_lai(self.tk.cac()[0]["id"], "máy này")
        [self.vao(self.khach(), "sai") for _ in range(5)]
        self.assertEqual(self.vao(c, MK2), 429)

    def test_ten_bia_khong_lam_phinh_bang_va_khong_xoa_duoc_khoa(self):
        self.assertLessEqual(len({TaiKhoan._o_ten(f"ten-{i}") for i in range(200_000)}), 65_536)
        self.chu()
        la = self.khach()
        for d in ("chu", "ai-do"):
            [self.vao(la, "sai", d) for _ in range(5)]
        for i in range(60):
            self.vao(la, "sai", f"bia-{i}")
        self.assertEqual([self.vao(la, "sai", d) for d in ("chu", "ai-do")], [429, 429])
        with closing(sqlite3.connect(self.tm / "tk.db")) as c:
            self.assertTrue(all(re.fullmatch("[0-9a-f]{4}", x) for x, in c.execute("SELECT dang_nhap FROM ten_la")))


class TatTrinhDuyet(unittest.TestCase):
    """Trình duyệt in PDF phải tắt cùng Medaka. Dùng một lệnh của hệ điều hành đóng vai trình duyệt: nó mở một tiến trình con ghi nhịp vào tệp, tệp thôi dài ra là con đã tắt.
    Không dùng Python làm tiến trình con, vì Python cài từ Microsoft Store luôn tự thoát ra ngoài hộp tiến trình."""

    def setUp(self):
        self.tm = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tm, True)
        self.nhip = self.tm / "nhip"
        (self.tm / "con.bat").write_text("@echo off\n:lap\necho x>>nhip\nping -n 1 127.0.0.1 >nul\ngoto lap\n")
        (self.tm / "cha.bat").write_text('@echo off\ncd /d "%~dp0"\nstart "" /b cmd /c .\\con.bat\nping -n %1 127.0.0.1 >nul\n')

    def lenh(self, giay):
        if os.name == "nt":
            return ["cmd", "/c", str(self.tm / "cha.bat"), str(giay + 1)]
        return ["sh", "-c", f"(while :; do echo x >> '{self.nhip}'; sleep .05; done) & sleep {giay}"]

    def con_song(self, tep):
        time.sleep(.5)   # đợi lần ghi cuối
        dai = len(tep.read_bytes())
        time.sleep(1)
        return len(tep.read_bytes()) > dai

    def test_het_gio_hay_xong_viec_deu_tat_ca_tien_trinh_con(self):
        ngoai = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)   # tiến trình không do việc in mở ra
        self.addCleanup(ngoai.communicate)
        with self.assertRaises(subprocess.TimeoutExpired):
            lap_ban._chay_kin(self.lenh(60), 3)
        self.assertGreater(self.nhip.stat().st_size, 0)
        self.assertFalse(self.con_song(self.nhip))
        lap_ban._chay_kin(self.lenh(2), 30)
        self.assertFalse(self.con_song(self.nhip))
        self.assertIsNone(ngoai.poll())
        with self.assertRaises(subprocess.CalledProcessError):
            lap_ban._chay_kin([sys.executable, "-c", "raise SystemExit(3)"], 30)

    def test_qua_tran_bo_nho_thi_tat(self):
        ngon = ["powershell", "-NoProfile", "-Command", "$a = New-Object byte[] 600MB; Start-Sleep 40"] if os.name == "nt" else ["sh", "-c", "head -c 600000000 /dev/zero | tail -c 600000000 | (sleep 40; cat >/dev/null)"]
        t = time.time()
        with self.assertRaises(lap_ban.QuaBoNho):
            lap_ban._chay_kin(ngon, 60, 300 << 20)
        self.assertLess(time.time() - t, 35)
        lap_ban._chay_kin(self.lenh(2), 30, 300 << 20)   # lệnh nhẹ thì trần không cản
        self.assertFalse(self.con_song(self.nhip))

    @unittest.skipUnless(os.name == "nt", "Linux bị kill -9 thì không tự dọn được, xem _DANG_IN")
    def test_medaka_bi_tat_ngang(self):
        goc = f"import sys; sys.path.insert(0, {str(Path(__file__).parent)!r}); import isolate_env as moi_truong, paths as duong_dan, chinese_text as tieng_trung, build_pack as lap_ban; lap_ban._chay_kin({self.lenh(60)!r}, 60)"
        p = subprocess.Popen([sys.executable, "-c", goc])
        het = time.time() + 40
        while not self.nhip.exists() and time.time() < het:
            time.sleep(.1)
        self.assertTrue(self.con_song(self.nhip))
        p.kill()
        p.wait()
        self.assertFalse(self.con_song(self.nhip))


class Vai(Goc):
    def test_moi_lenh_ghi_theo_dung_bang_quyen(self):
        """Đi qua mọi lệnh ghi máy chủ đang có, với từng vai. Lệnh mới thêm mà quên khai quyền thì chỉ chủ vòng bấm được."""
        chu = self.chu()
        c = {v: self.nguoi(chu, v.replace("_", "-"), [v]) for v in VAI if v not in ("chu", "giam_khao")}
        chu.post("/api/giam-khao-thu", json={"nguoi": "x"})
        gk = self.so.cac_giam_khao()[0]
        c["giam_khao"] = self.nguoi(chu, "giam-khao", ["giam_khao"], gk["khoa"])
        for d in self.duong("POST"):
            if d in ("/api/tai-khoan/vao", "/api/tai-khoan/dau-tien", "/api/tai-khoan/ra", "/api/tai-khoan/doi-mat-khau"):
                continue
            for v, k in c.items():
                r = k.post(d, json={})
                self.assertEqual(r.status_code == 403, v not in cua.QUYEN.get(d, ()), f"{v} {d} {r.status_code}")
            self.assertNotEqual(chu.post(d, json={}).status_code, 403 if d != "/api/phieu" else 0, d)
        self.assertEqual(set(cua.QUYEN) - set(self.duong("POST")), set(), "bảng quyền có đường không còn")

    def test_ten_ghi_so_lay_tu_tai_khoan(self):
        chu = self.chu()
        c = self.nguoi(chu, "soat", ["soat"], ten="Người Soát Thật")
        h = c.get("/api/ho-so/B04").json()
        r = c.post("/api/danh-gia", json={"ho_so": "B04", "phien_ban": h["phien_ban"], "nguoi": "Giả Danh Chủ Vòng", "canh_bao": h["canh_bao"][0]["id"], "ket_qua": "bao_nham"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["canh_bao"][0]["danh_gia"]["nguoi"], "Người Soát Thật")
        r = c.post("/api/quyet-dinh", json={"ho_so": "B04", "phien_ban": h["phien_ban"], "nguoi": "Giả Danh", "huong": "dat", "ly_do": "", "dau": "x"})
        self.assertEqual(r.status_code, 409)
        with closing(sqlite3.connect(self.tm / "so" / "so.db")) as k:
            self.assertEqual(k.execute("SELECT nguoi FROM bi_tu_choi ORDER BY id DESC LIMIT 1").fetchone()[0], "Người Soát Thật")

    def test_chi_chu_quan_ly_tai_khoan(self):
        chu = self.chu()
        c = self.nguoi(chu, "xem", ["xem"])
        self.assertEqual(c.get("/api/tai-khoan").status_code, 403)
        self.assertEqual(c.get("/api/tong").status_code, 200)
        self.assertEqual(chu.get("/api/tai-khoan").status_code, 200)

    def test_ma_tam_chi_cho_doi_mat_khau(self):
        chu = self.chu()
        ma = chu.post("/api/tai-khoan/them", json={"dang_nhap": "moi", "ten": "Người Mới", "vai": ["soat"]}).json()["ma_tam"]
        c = self.khach()
        self.assertTrue(c.post("/api/tai-khoan/vao", json={"dang_nhap": "moi", "mat_khau": ma}).json()["toi"]["phai_doi"])
        self.assertEqual(c.get("/api/tong").status_code, 403)
        self.assertEqual(c.post("/api/danh-gia", json={}).status_code, 403)
        sau = datetime.now(timezone.utc) + tai_khoan.MA_SONG + timedelta(hours=1)
        with mock.patch.object(tai_khoan, "_bay_gio", lambda: sau):
            self.assertEqual(self.khach().post("/api/tai-khoan/vao", json={"dang_nhap": "moi", "mat_khau": ma}).status_code, 401)

    def test_nghi_viec_thi_dong_ngay(self):
        chu = self.chu()
        c = self.nguoi(chu, "soat", ["soat"])
        id = next(x["id"] for x in self.tk.cac() if x["dang_nhap"] == "soat")
        self.assertEqual(chu.post("/api/tai-khoan/sua", json={"id": id, "vai": ["soat"], "nghi": True}).status_code, 200)
        self.assertEqual(c.get("/api/tong").status_code, 401)
        self.assertEqual(self.khach().post("/api/tai-khoan/vao", json={"dang_nhap": "soat", "mat_khau": MK2}).status_code, 401)

    def test_doi_vai_co_hieu_luc_ngay(self):
        chu = self.chu()
        c = self.nguoi(chu, "abc", ["soat"])
        id = next(x["id"] for x in self.tk.cac() if x["dang_nhap"] == "abc")
        chu.post("/api/tai-khoan/sua", json={"id": id, "vai": ["xem"]})
        self.assertEqual(c.post("/api/danh-gia", json={}).status_code, 403)

    def test_luon_con_mot_chu(self):
        chu = self.chu()
        id = self.tk.cac()[0]["id"]
        for x in ({"vai": ["soat"]}, {"vai": ["chu"], "nghi": True}):
            self.assertEqual(chu.post("/api/tai-khoan/sua", json={"id": id, **x}).status_code, 409)
        self.assertEqual(self.tk.cac()[0]["vai"], ["chu"])
        chu.post("/api/tai-khoan/them", json={"dang_nhap": "chu-hai", "ten": "Chủ Hai", "vai": ["chu"], "giam_khao": None})   # có mã tạm nhưng chưa vào lần nào
        r = chu.post("/api/tai-khoan/sua", json={"id": id, "vai": ["soat"]})
        self.assertEqual((r.status_code, "chưa đăng nhập lần nào" in r.text), (409, True), r.text)
        self.nguoi(chu, "chu-ba", ["chu"])
        self.assertEqual(chu.post("/api/tai-khoan/sua", json={"id": id, "vai": ["soat"]}).status_code, 200)

    def test_khong_trung_ten(self):
        chu = self.chu()
        for x in ({"dang_nhap": "chu", "ten": "Người Khác"}, {"dang_nhap": "khac", "ten": "chủ  VÒNG"}):
            self.assertEqual(chu.post("/api/tai-khoan/them", json={**x, "vai": ["soat"]}).status_code, 409)

    def test_nhat_ky_khong_sua_duoc(self):
        self.chu()
        with closing(sqlite3.connect(self.tm / "tk.db")) as c:
            for lenh in ("UPDATE nhat_ky SET viec = 'x'", "DELETE FROM nhat_ky", "INSERT OR REPLACE INTO nhat_ky (id, luc, viec) VALUES (1, 'x', 'x')"):
                with self.assertRaises(sqlite3.DatabaseError):
                    c.execute(lenh)


class GiamKhaoChamTrenManHinh(Goc):
    """B04 giao cho ba giám khảo, B03 giao cho hai trong ba người đó và một người khác thì không có ở đây: B03 để trống phân công."""

    def setUp(self):
        super().setUp()
        self.c_chu = self.chu()
        for ma in ("B04", "B03"):
            quyet_dat(self.so, ma)
            self.so.duyet_bo(ma, self.so.bo(ma)["phien_ban"], self.so.bo(ma)["bam"], "Người duyệt")
        giao_thu(self.so, "B04")
        self.gk = self.so.phan_cong("B04")["giao"]["ds"]
        self.c = [self.nguoi(self.c_chu, f"gk-{i}", ["giam_khao"], g["khoa"]) for i, g in enumerate(self.gk)]
        self.pb = self.so.bo("B04")["phien_ban"]

    def nop(self, c, diem=(20, 20, 18, 12), **k):
        return c.post("/api/phieu", json={"ho_so": "B04", "phien_ban": self.pb, "nguoi": "x", "diem": list(diem), "nhan_xet": ["rõ", "", "", ""], **k})

    def test_chi_thay_ho_so_cua_minh(self):
        c = self.c[0]
        self.assertEqual([x["ho_so"] for x in c.get("/api/ho-so").json()], ["B04"])
        self.assertEqual([x["ho_so"] for x in c.get("/api/phieu").json()], ["B04"])
        self.assertEqual(c.get("/api/tong").json(), [])
        self.assertEqual(c.get("/api/phong/B04").status_code, 200)
        self.assertEqual(c.get("/api/phong/B03").status_code, 404)
        self.assertEqual((c.get("/giam-khao/B03/ban_1_trang").status_code, c.get("/giam-khao/B04/ban_1_trang").status_code), (404, 200))
        self.assertEqual(c.post("/api/phong/hoi", json={"ho_so": "B03", "phien_ban": 1, "cau_hoi": "gì", "nguoi": "x"}).status_code, 404)
        self.assertEqual(c.post("/api/phong/da-hoi", json={"ho_so": "B03", "nguoi": "x"}).status_code, 404)
        self.assertEqual(c.get("/api/phieu/B03").status_code, 409)
        b3, b4 = (next(t["bam"] for t in self.so.ho_so(m)["tep"] if t["ten"].endswith(".pdf")) for m in ("B03", "B04"))
        self.assertEqual((c.get(f"/trang/{b3}/1.png").status_code, c.get(f"/trang/{b4}/1.png").status_code), (404, 200))
        self.assertEqual((c.get(f"/api/chu/{b3}/1").status_code, c.get(f"/api/chu/{b4}/1").status_code), (404, 200))

    def test_khong_mo_duoc_gi_ngoai_danh_sach(self):
        """Mọi đường đọc của máy chủ: giám khảo chỉ mở được đúng các đường đã khai, còn lại đều bị chặn ở cửa."""
        mo = {"/", "/api/toi", "/api/may", "/api/ho-so", "/api/tong", "/api/phieu", "/api/phieu/{ma}", "/api/tap", "/api/tap/bai-lam/{khoa}", "/api/phong/{ma}", "/api/chu/{bam}/{trang}", "/trang/{bam}/{trang}.png", "/giam-khao/{ma}/{ten}"}
        for d in self.duong("GET"):
            r = self.c[0].get(d.replace("{trang}", "1").replace("{ten}", "ban_1_trang").replace("{ma}", "B04").replace("{khoa}", self.gk[0]["khoa"]).replace("{", "").replace("}", ""))
            self.assertEqual(r.status_code == 403, d not in mo, f"{d} {r.status_code}")

    def test_du_phieu_thi_may_tu_gop_nhu_bang_excel(self):
        import build_sample_scores as tao_diem_thu
        diem = [(20, 20, 18, 12), (22, 19, 20, 10), (25, 15, 20, 15)]
        for i, (c, d) in enumerate(zip(self.c, diem)):
            self.assertIsNone(self.so.diem("B04"))
            self.assertEqual(self.so.tien_do_phieu("B04")["da_nop"], i)
            r = self.nop(c, d)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertNotIn("tong", r.text.replace("tong_the", ""))   # nộp xong không thấy điểm gộp hay điểm người khác
        a = self.so.diem("B04")
        self.assertIn(a["trang_thai"], ("da_gop", "can_ban"))
        so2 = self.so.nap_bang("b.xlsx", tao_diem_thu.tao({"B04": diem}, gk=[g["ten"] for g in self.gk]), "Người nạp", True, thay_phieu=True)["ho_so"]["B04"]
        self.assertEqual({k: v for k, v in a["ket_qua"].items() if k not in ("tieu_chi", "thieu_nhan_xet")}, {k: v for k, v in so2["ket_qua"].items() if k not in ("tieu_chi", "thieu_nhan_xet")})
        self.assertEqual([t["trung_binh"] for t in a["ket_qua"]["tieu_chi"]], [t["trung_binh"] for t in so2["ket_qua"]["tieu_chi"]])

    def test_sua_phieu_truoc_khi_gop_sau_do_thi_khoa(self):
        self.nop(self.c[0], (1, 1, 1, 1))
        self.nop(self.c[0], (20, 20, 18, 12))
        self.nop(self.c[1])
        self.nop(self.c[2])
        self.assertEqual(self.so.diem("B04")["ket_qua"]["tong"], 70.0)
        r = self.nop(self.c[0], (30, 20, 18, 12))
        self.assertEqual(r.status_code, 409)
        self.assertIn("đã gộp", r.json()["detail"])

    def test_diem_sai_khung(self):
        for d in ((31, 1, 1, 1), (-1, 1, 1, 1), (None, 1, 1, 1), (1, 1, 1)):
            self.assertEqual(self.nop(self.c[0], d).status_code, 409, d)
        self.assertEqual(self.so.tien_do_phieu("B04")["da_nop"], 0)

    def test_khai_quan_he_thi_khong_tinh_va_bao_thieu_nguoi(self):
        self.nop(self.c[0], quan_he=True)
        self.nop(self.c[1])
        self.nop(self.c[2])
        d = self.so.diem("B04")
        self.assertEqual(d["trang_thai"], "bang_co_loi")
        self.assertIn("thieu_giam_khao", {x["loai"] for x in d["loi"]})

    def giao(self, chon):
        p = self.so.phan_cong("B04")
        return self.so.giao("B04", self.pb, p["bam"], chon, "Người giao", p["giao"]["id"])

    def test_khai_quan_he_thi_khong_tu_rut_ban_to_chuc_xem_lai(self):
        """Khai xong rồi đổi ý chấm điểm thì phải qua người phân công, có lý do ghi vào sổ."""
        a = self.gk[0]
        self.assertEqual(self.nop(self.c[0], quan_he=True).status_code, 200)
        r = self.nop(self.c[0])
        self.assertEqual((r.status_code, "đã khai có quan hệ" in r.text), (409, True), r.text)
        self.assertEqual(self.so.tien_do_phieu("B04")["khai"], [a["ten"]])
        p = self.so.phan_cong("B04")
        self.assertEqual(p["trang_thai"], "da_phan_cong")   # người khác vẫn chấm tiếp được
        self.assertIn("khi_cham", next(g for g in p["giam_khao"] if g["khoa"] == a["khoa"])["lien_quan"][-1])
        cung = {g["khoa"]: g["ly_do"] for g in self.gk}
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao(cung)
        self.giao({**cung, a["khoa"]: "Đã hỏi lại, bấm nhầm ô"})
        self.assertEqual(self.so.tien_do_phieu("B04")["da_nop"], 0)   # phiếu khai cũ không còn được tính là đã nộp
        self.assertFalse(self.c[0].get("/api/phieu").json()[0]["quan_he"])
        self.assertEqual([self.nop(c).status_code for c in self.c], [200] * 3)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["co_quan_he"], 0)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["so_giam_khao"], 3)

    def ban_moi(self, ma="B04"):
        """Đội nộp bản mới, mang nguyên kết quả đọc và tìm lỗi của bản trước, rồi được quyết Đạt và duyệt bộ."""
        from so_cai import _ma_moi
        so, cu, doi = self.so, self.so.ho_so(ma)["phien_ban"], {}
        with so._mo() as c:
            for bang in ("tep", "lan_chay", "bang_chung", "phat_hien", "nguon_phat_hien"):
                for r in so._chay(c, f"SELECT * FROM {bang} ORDER BY rowid"):
                    if (r["ho_so"], r["phien_ban"]) == (ma, cu) if "ho_so" in r else (r.get("lan_chay") or r["phat_hien"]) in doi:
                        moi = {**{k: doi.get(v, v) for k, v in r.items()}, **({"phien_ban": cu + 1} if "phien_ban" in r else {})}
                        if "id" in r:
                            moi["id"] = doi[r["id"]] = _ma_moi()
                        so._them(c, bang, **moi)
        for x in so.ho_so(ma)["canh_bao"]:
            so.danh_gia(ma, cu + 1, x["id"], "hoi_doi", "An")
        so.quyet(ma, cu + 1, "An", "dat", "thử", ly_do_cho_qua="thử" if so.ho_so(ma)["con_loi"] else None)
        so.duyet_bo(ma, cu + 1, so.bo(ma)["bam"], "Người duyệt")
        self.pb = cu + 1

    def test_loi_khai_theo_ho_so_qua_ban_nop_moi(self):
        """Lời khai là về người và đội. Bản nộp mới không xóa được, chỉ người phân công giao lại kèm lý do viết sau lời khai mới gỡ được."""
        a, cung = self.gk[0]["khoa"], {g["khoa"]: g["ly_do"] for g in self.gk}
        self.nop(self.c[0], quan_he=True)
        self.ban_moi()
        p = self.so.phan_cong("B04")
        self.assertEqual((p["phien_ban"], p["trang_thai"]), (2, "can_giao_lai"))
        self.assertIn("khi_cham", next(g for g in p["giam_khao"] if g["khoa"] == a)["lien_quan"][-1])
        self.assertTrue(self.c[0].get("/api/phieu").json()[0]["quan_he"])
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao(cung)
        self.giao({**cung, a: "Đã gọi hỏi lại"})
        self.assertEqual([self.nop(c).status_code for c in self.c], [200] * 3)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["so_giam_khao"], 3)
        self.assertEqual(self.co_khai(a), ["Giám khảo khai có quan hệ khi mở phiếu chấm"])   # đã chấm rồi thì người giao vẫn phải thấy
        self.giao({**cung, a: "Đã gọi hỏi lại"})   # sửa phân công trong cùng một bản thì lý do vẫn dùng được
        self.ban_moi()   # bản sau nữa: cờ còn đó, và lý do phải viết mới
        g = next(g for g in self.so.phan_cong("B04")["giam_khao"] if g["khoa"] == a)
        self.assertEqual((len(self.co_khai(a)), g["ly_do"]), (1, None))
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao(cung)
        for cu in ("Đã gọi hỏi lại", " đã gọi  hỏi lại."):
            with self.assertRaisesRegex(Exception, "Hồ sơ có bản nộp mới sau lần giao trước"):
                self.giao({**cung, a: cu})
        self.giao({**cung, a: "Bản 3 vẫn chỉ là bấm nhầm, đã hỏi"})
        self.assertEqual(self.nop(self.c[0]).status_code, 200)

    def co_khai(self, khoa):
        return [x["chu"] for g in self.so.phan_cong("B04")["giam_khao"] if g["khoa"] == khoa for x in g["lien_quan"] if "khi_cham" in x]

    def test_khai_trong_bang_excel_ngang_voi_khai_tren_man_hinh(self):
        """Bảng sau ghi "không", hay bản nộp mới, đều không gỡ được lời khai "có" của bảng trước. Chỉ người phân công ghi lý do mới gỡ được."""
        a, cung = self.gk[0]["khoa"], {g["khoa"]: g["ly_do"] for g in self.gk}
        ba = [(30, 25, 25, 20), (20, 20, 18, 12), (20, 20, 18, 12)]
        self.assertEqual(self.nap_excel(ba, co="Có, em họ").status_code, 200)
        self.assertEqual(self.co_khai(a), ["Bảng điểm Excel ghi giám khảo có quan hệ với đội"])
        self.assertEqual((self.so.tien_do_phieu("B04")["khai"], self.c[0].get("/api/phieu/B04").json()["phieu"]["quan_he"]), ([self.gk[0]["ten"]], True))
        self.assertIn("đã khai có quan hệ", self.nop(self.c[0]).text)
        r = self.nap_excel(ba)
        self.assertEqual((r.status_code, r.json()["detail"]), (409, f"Chưa nạp. Đã khai có quan hệ với đội nên điểm trong bảng vẫn không được tính: {self.gk[0]['ten']} (B04)."))
        self.assertEqual(self.nap_excel(ba, thay_phieu=True).status_code, 200)
        self.assertEqual([x["loai"] for x in self.so.diem("B04")["loi"]], ["thieu_giam_khao"])
        self.ban_moi()
        self.assertEqual(len(self.co_khai(a)), 1)
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao(cung)
        self.giao({**cung, a: "Bảng ghi nhầm dòng, đã hỏi lại"})
        self.assertEqual(self.nap_excel(ba).status_code, 200)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["so_giam_khao"], 3)

    def test_doi_ten_giam_khao_khong_mat_loi_khai(self):
        a = self.gk[0]
        cung = {g["khoa"]: g["ly_do"] for g in self.gk[1:]}
        self.nop(self.c[0], quan_he=True)
        g = next(x for x in self.so.cac_giam_khao() if x["khoa"] == a["khoa"])
        self.so.ghi_giam_khao([{**g, "ten": "TS. " + a["ten"]}], "An", True)
        moi = ("TS. " + a["ten"]).casefold()
        self.assertEqual(self.co_khai(moi), [f"Trùng tên với {a['ten']}, người đã khai có quan hệ"])
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao({**cung, moi: None})
        self.assertEqual({x["khoa"] for x in self.so.cac_giam_khao()} >= {a["khoa"], moi}, True)   # chỉ hỏi, không tự gộp hai người
        self.so.bo_giam_khao(a["khoa"], "An")   # bỏ tên cũ khỏi danh sách thì lời khai theo sang tên mới
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao({**cung, moi: None})
        self.giao({**cung, moi: "Cùng một người, đã họp và cho chấm"})
        self.assertEqual(self.nap_excel([(20, 20, 18, 12)] * 3).status_code, 200)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["so_giam_khao"], 3)

    def test_ten_ngan_nam_trong_ten_dai_khong_mat_diem(self):
        """"Lê Thị Hồng" khai có quan hệ rồi bị bỏ khỏi danh sách: điểm của "Lê Thị Hồng Hạnh" vẫn được tính, người giao chỉ được nhắc."""
        them = lambda ten, khai="": self.so.ghi_giam_khao([{"ten": ten, "don_vi": "", "email": "", "chuyen_mon": "", "khai_bao": khai}], "An", True)  # noqa: E731
        them("Lê Thị Hồng Hạnh")
        hanh = "lê thị hồng hạnh"
        self.giao({**{g["khoa"]: g["ly_do"] for g in self.gk}, hanh: None})
        them("Lê Thị Hồng", "Em tôi trong đội B04")
        self.so.bo_giam_khao("lê thị hồng", "An")
        p = self.so.phan_cong("B04")
        self.assertEqual((self.co_khai(hanh), p["trang_thai"], self.so.khai_con_chan(p)), (["Tên gần giống Lê Thị Hồng, người đã khai có quan hệ"], "da_phan_cong", {}))
        # Trùng cả họ tên thì điểm chưa được tính, và phân công phải mở lại để người giao biết.
        them("TS. Lê Thị Hồng Hạnh", "Em tôi trong đội B04")
        self.so.bo_giam_khao("ts. lê thị hồng hạnh", "An")
        p = self.so.phan_cong("B04")
        self.assertEqual((p["trang_thai"], p["doi"], [*self.so.khai_con_chan(p)]), ("can_giao_lai", ["Lê Thị Hồng Hạnh trùng tên với một người đã khai có quan hệ mà nay không còn trong danh sách"], [hanh]))
        self.giao({**{g["khoa"]: g["ly_do"] for g in self.gk}, hanh: "Hai người khác nhau, khác trường"})
        p = self.so.phan_cong("B04")
        self.assertEqual((p["trang_thai"], self.so.khai_con_chan(p)), ("da_phan_cong", {}))

    def test_sua_ban_khai_trong_danh_sach_khong_go_duoc(self):
        a, cung = self.gk[0]["khoa"], {g["khoa"]: g["ly_do"] for g in self.gk}
        g = next(x for x in self.so.cac_giam_khao() if x["khoa"] == a)
        self.so.ghi_giam_khao([{**g, "khai_bao": "Em tôi trong đội B04"}], "An", True)
        self.so.ghi_giam_khao([{**g, "khai_bao": "Không"}], "An", True)
        self.assertEqual(self.co_khai(a), ["Giám khảo từng khai có quan hệ trong danh sách giám khảo"])
        self.assertIn("đã khai có quan hệ", self.nop(self.c[0]).text)
        with self.assertRaisesRegex(Exception, "có thể liên quan"):
            self.giao(cung)
        self.giao({**cung, a: "Ghi nhầm người, đã hỏi lại"})
        self.assertEqual(self.nop(self.c[0]).status_code, 200)

    def test_ly_do_viet_truoc_loi_khai_khong_go_duoc(self):
        a, cung = self.gk[0]["khoa"], {g["khoa"]: g["ly_do"] for g in self.gk}
        g = next(x for x in self.so.cac_giam_khao() if x["khoa"] == a)
        self.so.ghi_giam_khao([{**g, "khai_bao": "Có quen một đội"}], "An", True)
        self.giao({**cung, a: "là đội khác"})
        self.nop(self.c[0], quan_he=True)
        with self.assertRaisesRegex(Exception, "không dùng lại được"):
            self.giao({**cung, a: "là đội khác"})
        self.giao({**cung, a: "Đã hỏi lại, bấm nhầm ô"})
        self.assertEqual(self.nop(self.c[0]).status_code, 200)

    def nap_excel(self, diem, co="không", **k):
        """co: chữ ghi ở ô "Có quan hệ" của dòng đầu."""
        import base64
        import build_sample_scores as tao_diem_thu
        nd = tao_diem_thu.tao({"B04": diem}, lambda d, _: setattr(d["C3"], "value", co), gk=self.so.duoc_giao("B04"))
        return self.c_chu.post("/api/nap-bang", json={"nguoi": "x", "ten": "b.xlsx", "b64": base64.b64encode(nd).decode(), "du_lieu_thu": False, **k})

    def test_bang_excel_khong_xoa_duoc_loi_khai(self):
        """Điểm của người đã khai không được tính dù đến từ bảng Excel, và người nạp được báo tên người đó."""
        self.nop(self.c[0], quan_he=True)
        ba = [(30, 25, 25, 20), (20, 20, 18, 12), (20, 20, 18, 12)]
        r = self.nap_excel(ba)
        self.assertEqual((r.status_code, r.json()["co_phieu"]), (409, True))
        self.assertIn(f"không được tính: {self.gk[0]['ten']} (B04)", r.json()["detail"])
        self.assertEqual(self.nap_excel(ba, thay_phieu=True).status_code, 200)
        d = self.so.diem("B04")
        self.assertEqual((d["trang_thai"], d["ket_qua"], [x["loai"] for x in d["loi"]]), ("bang_co_loi", None, ["thieu_giam_khao"]))
        self.assertEqual(self.so.tien_do_phieu("B04")["khai"], [self.gk[0]["ten"]])
        khac = next(g for g in self.so.phan_cong("B04")["giam_khao"] if g["khoa"] not in {x["khoa"] for x in self.gk} and not any(x.get("khai") for x in g["lien_quan"]))
        self.giao({**{g["khoa"]: g["ly_do"] for g in self.gk[1:]}, khac["khoa"]: "chạy thử"})   # thay người khác vào thì đủ ba điểm, và không còn phiếu nào bị thay
        self.assertEqual(self.nap_excel(ba).status_code, 200)
        self.assertEqual((self.so.diem("B04")["ket_qua"]["so_giam_khao"], self.so.diem("B04")["thay_phieu"]), (3, None))

    def test_ket_qua_ghi_la_da_thay_phieu(self):
        self.nop(self.c[0])
        self.nop(self.c[1])
        self.assertEqual(self.nap_excel([(15, 15, 15, 15)] * 3, thay_phieu=True).status_code, 200)
        d = self.c_chu.get("/api/diem/B04").json()
        self.assertEqual(d["thay_phieu"], {"nguoi": "Chủ Vòng", "luc": d["luc"], "so_phieu": 2, "so_khai": 0})
        for i, thay in enumerate((d["luc"], d["luc"], None)):   # người thứ ba chưa nộp phiếu nào nên không có gì bị thay
            self.assertEqual([x.get("bi_thay") for x in (self.c[i].get("/api/phieu").json()[0], self.c[i].get("/api/phieu/B04").json())], [thay] * 2)
        self.assertIn("bảng điểm Excel", self.nop(self.c[0]).json()["detail"])

    def test_bo_nguoi_chua_nop_thi_gop_luon(self):
        khac = next(g for g in self.so.phan_cong("B04")["giam_khao"] if g["khoa"] not in {x["khoa"] for x in self.gk} and not any(x.get("khai") for x in g["lien_quan"]))
        ba = {g["khoa"]: g["ly_do"] for g in self.gk}
        self.giao({**ba, khac["khoa"]: "chạy thử"})
        for c in self.c:
            self.nop(c)
        self.assertIsNone(self.so.diem("B04"))
        self.giao(ba)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["tong"], 70.0)

    def test_bang_excel_khong_lang_le_de_phieu_that(self):
        import base64
        import build_sample_scores as tao_diem_thu
        for c in self.c:
            self.nop(c)
        goc = self.so.diem("B04")
        r = self.c_chu.post("/api/nap-diem-thu", json={"ho_so": "B04", "nguoi": "x"})
        self.assertEqual((r.status_code, r.json()["co_phieu"]), (409, True))
        bang = {"nguoi": "x", "ten": "b.xlsx", "b64": base64.b64encode(tao_diem_thu.tao({"B04": [(5, 5, 5, 5)] * 3}, gk=[g["ten"] for g in self.gk])).decode(), "du_lieu_thu": False}
        r = self.c_chu.post("/api/nap-bang", json=bang)
        self.assertEqual((r.status_code, r.json()["co_phieu"]), (409, True))
        self.assertEqual(self.so.diem("B04"), goc)
        self.assertEqual(self.c_chu.post("/api/nap-bang", json={**bang, "thay_phieu": True}).status_code, 200)
        self.assertEqual(self.so.diem("B04")["ket_qua"]["tong"], 20.0)

    def test_khong_cham_ho_nguoi_khac(self):
        chu = self.c_chu
        self.assertEqual(chu.post("/api/phieu", json={"ho_so": "B04", "phien_ban": self.pb, "nguoi": "x", "diem": [1, 1, 1, 1], "nhan_xet": [""] * 4}).status_code, 403)
        chu.post("/api/tap/mau-san", json={"bat_buoc": True, "nguoi": "x"})
        bai = self.c[0].get("/api/tap").json()
        self.assertEqual([g["khoa"] for g in bai["giam_khao"]], [self.gk[0]["khoa"]])
        nop = lambda c, k: c.post("/api/tap/nop", json={"bai": bai["bai"]["id"], "giam_khao": k, "diem": [15, 15, 12, 10], "ghi_chu": [""] * 4, "nguoi": "x"})  # noqa: E731
        self.assertEqual(nop(self.c[0], self.gk[1]["khoa"]).status_code, 403)
        self.assertEqual(self.nop(self.c[0]).status_code, 409)   # chưa tập xong thì chưa nộp phiếu được
        a, b = nop(self.c[0], self.gk[0]["khoa"]), nop(self.c[1], self.gk[1]["khoa"])
        self.assertEqual((a.status_code, b.status_code), (200, 200), a.text)
        self.assertEqual(self.c[0].get(f"/api/tap/bai-lam/{self.gk[1]['khoa']}").status_code, 403)
        self.assertEqual(self.c[0].post("/api/tap/xem", json={"lam": b.json()["id"], "nguoi": "x"}).status_code, 403)
        self.assertEqual(self.c[0].post("/api/tap/xem", json={"lam": a.json()["id"], "nguoi": "x"}).status_code, 200)
        self.assertEqual(self.nop(self.c[0]).status_code, 200)

    def test_doi_phan_cong_thi_nguoi_cu_mat_quyen(self):
        khac = next(g for g in self.so.phan_cong("B04")["giam_khao"] if g["khoa"] not in {x["khoa"] for x in self.gk} and not any(x.get("khai") for x in g["lien_quan"]))
        p = self.so.phan_cong("B04")
        self.so.giao("B04", self.pb, p["bam"], {khac["khoa"]: "chạy thử", **{g["khoa"]: g["ly_do"] for g in self.gk[1:]}}, "Người giao", p["giao"]["id"])
        self.assertEqual(self.c[0].get("/api/phong/B04").status_code, 404)
        self.assertEqual(self.nop(self.c[0]).status_code, 409)


class KhoaMay(Goc):
    def test_n8n_chi_mo_dung_duong_can(self):
        self.chu()
        c = TestClient(self.app, headers={"X-Medaka-May": cua.khoa_may()})
        luong = (Path(cua.duong_dan.GOC) / "n8n" / "medaka.json").read_text(encoding="utf-8")
        nut = [n["parameters"] for n in json.loads(luong)["nodes"] if n["type"].endswith("httpRequest")]
        self.assertTrue(nut and all(n["headerParameters"]["parameters"] == [{"name": "X-Medaka-May", "value": "__KHOA_MAY__"}] for n in nut))
        for n in nut:
            if ":8020" in n["url"]:
                d = re.sub(r"{{.*?}}", "B04", n["url"].split(":8020")[1])
                r = c.get(d) if n["method"] == "GET" else c.post(d, json={})
                self.assertNotIn(r.status_code, (401, 403), d)
        for d in ("/api/quyet-dinh", "/api/hoi-dong", "/api/duyet-thu", "/api/dot-tien/quyet", "/api/tai-khoan/them", "/api/phieu"):
            self.assertEqual(c.post(d, json={}).status_code, 403, d)
        self.assertEqual(c.get("/api/tai-khoan").status_code, 403)
        self.assertEqual(TestClient(self.app, headers={"X-Medaka-May": "sai"}).get("/api/tong").status_code, 401)

    def test_may_khong_muon_ten_nguoi(self):
        """n8n gửi tên ai trong thân lệnh cũng chỉ được ghi là n8n."""
        the = cua.DANG_VAO.set({"may": True, "ten": "n8n", "dang_nhap": "n8n", "vai": [], "giam_khao": None})
        try:
            self.assertEqual(cua.ten_that("Nguyễn Chủ Tịch"), "n8n")
        finally:
            cua.DANG_VAO.reset(the)
        r = self.khach().get("/api/toi", headers={cua.DAU_KHOA: cua.khoa_may(tao=True)})
        self.assertEqual((r.status_code, r.json()["toi"]), (200, False))

    def test_so_khong_viet_duoc_bang_json(self):
        chu = self.chu()
        for than in (b'{"tong":NaN,"tien_te":"VND","bat_dau":"2027-01-01"}', b'{"tong":Infinity,"tien_te":"VND","bat_dau":"2027-01-01"}', b'{"tong":1e308,"tien_te":"VND","bat_dau":"2027-01-01"}', b'{"tong":1000000,"tien_te":"VND","bat_dau":"9999-12-31"}'):
            self.assertIn(chu.post("/api/dot-tien/nhap", content=than, headers={"content-type": "application/json"}).status_code, (409, 422), than)
        self.assertEqual(chu.post("/api/danh-gia", content=b'{"ho_so":"B04","phien_ban":NaN}', headers={"content-type": "application/json"}).status_code, 422)

    def test_cong_cua_n8n_cung_doi_khoa(self):
        import os

        import workflow_api as api_chay
        self.chu()
        with mock.patch.dict(os.environ):
            del os.environ["MEDAKA_THU"]
            c = TestClient(api_chay.app)
            self.assertEqual(c.get("/suc-khoe").status_code, 200)
            self.assertEqual(c.post("/nop", json={}).status_code, 401)
            self.assertEqual(c.post("/nop", json={}, headers={"X-Medaka-May": cua.khoa_may()}).status_code, 422)

    def test_chay_that_thi_luon_co_cua(self):
        """Không có biến của bài thử thì tao_app tự bật đăng nhập, dù người gọi quên truyền sổ tài khoản."""
        import os

        import app as may_chu
        with mock.patch.dict(os.environ), mock.patch.object(may_chu, "TaiKhoan", lambda: self.tk):
            del os.environ["MEDAKA_THU"]
            self.assertEqual(TestClient(tao_app(self.tm / "so")).get("/api/tong").status_code, 401)


if __name__ == "__main__":
    unittest.main()
