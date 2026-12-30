"""Chạy: python -m unittest test_auto_intake. Tự nhận hồ sơ: trang nộp, hộp thư, thư mục hộp nhận; xếp đúng hạn, trễ hạn, cần người. Không gọi AI, không nối hộp thư thật."""
import imaplib
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import applicant_portal as cong_nop
import paths as duong_dan
import mailbox_intake as hop_thu
import intake_channels as kenh
import app as may_chu
import rulebook_ledger as so_luat
import auto_intake as tiep_nhan
from fastapi.testclient import TestClient
from so_cai import LoiSo
from tracking_ledger import SoTheoDoi
from test_intake_channels import PDF, nen_ten, thu

HK = timezone(timedelta(hours=8))
HAN = datetime(2027, 1, 3, 23, 59, tzinfo=HK)
TRUOC, SAU = HAN - timedelta(days=2), HAN + timedelta(hours=2, minutes=14)
PDF_2 = PDF + b"\n% ban hai"


def ai_hong(*_, **__):
    from ai_doc import LoiAI
    raise LoiAI("bài thử không gọi AI")


class Nen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name) / "so"
        self.so = SoTheoDoi(self.tm)
        self.so.duyet_luat(self.so.luat()["bam"], "An")

    def nop(self, luc=TRUOC, ma=None, khoa=None, gui="doi@vi-du.example", tep=None):
        import io
        return tiep_nhan.dat_vao_hop(self.so, luc, gui, "Dự án", [(t, io.BytesIO(nd)) for t, nd in tep or [("a.pdf", PDF)]], ma, khoa)

    def bo(self, ten, nd, luu=TRUOC, **kem):
        p = kenh.thu_muc_hop(self.so) / ten
        p.write_bytes(nd)
        os.utime(p, (luu.timestamp(),) * 2)
        if kem:
            tiep_nhan.ghi_kem(self.so, ten, **kem)

    def chay(self):
        tiep_nhan.mot_luot(self.so, ai_hong, ai_hong)
        return {m["muc"]: m for m in tiep_nhan.xem(self.so)["muc"]}

    def mot(self):
        ds = self.chay()
        self.assertEqual(len(ds), 1, ds)
        return next(iter(ds.values()))


class Han(unittest.TestCase):
    def test_han_co_gio_va_mui_gio(self):
        self.assertEqual(chuong_trinh.han_nop("hk-agents")["luc"], HAN)
        self.assertEqual(chuong_trinh.han_nop("sample-fund")["luc"].isoformat(), "2027-03-31T23:59:00+07:00")
        self.assertIsNone(chuong_trinh.han_nop("hkust"), "thể lệ không ghi hạn thì không tự bịa")

    def test_tinh_het_phut_cuoi(self):
        for them, tre in ((timedelta(0), 0), (timedelta(seconds=59), 0), (timedelta(seconds=60), 1), (timedelta(hours=1, minutes=1), 3601)):
            self.assertEqual(tiep_nhan.tre(HAN + them, HAN), tre, them)

    def test_so_theo_mui_gio_cua_ban_to_chuc(self):
        self.assertEqual(tiep_nhan.tre(datetime(2027, 1, 3, 15, 59, 30, tzinfo=timezone.utc), HAN), 0)
        self.assertEqual(tiep_nhan.tre(datetime(2027, 1, 3, 23, 0, tzinfo=timezone(timedelta(hours=7))), HAN), 1)

    def test_sua_gio_chot_thi_phai_duyet_lai(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoTheoDoi(Path(t) / "so")
            so.duyet_luat(so.luat()["bam"], "An")
            goc = chuong_trinh.nhan_ho_so
            with mock.patch.object(chuong_trinh, "nhan_ho_so", lambda ma: {**goc(ma), "gio_nop": "12:00"}):
                self.assertEqual(so.luat()["trang_thai"], "da_doi")
                self.assertFalse(tiep_nhan.mo_nhan(so))

    def test_vong_duyet_tu_truoc_van_tinh_la_da_duyet(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = SoTheoDoi(Path(t) / "so")
            with so._mo() as c:
                so._them(c, "duyet_luat", id="1", khuon=so_luat.KHUON, bam=so_luat.gom()["bam_truoc"], noi_dung="[]", nguoi="An", luc="2026-12-01T00:00:00+00:00")
            self.assertEqual(so.luat()["trang_thai"], "da_duyet")

    def test_tep_chuong_trinh_ghi_sai_gio_thi_bao(self):
        goc = chuong_trinh.nhan_ho_so
        for sai, chu in (({"gio_nop": "24:00"}, "gio_nop"), ({"mui_gio": "GMT+8"}, "mui_gio"), ({"moc_nop": "Hạn nọp"}, "không có mốc")):
            with mock.patch.object(chuong_trinh, "nhan_ho_so", lambda ma, sai=sai: {**goc(ma), **sai}):
                self.assertTrue(any(chu in x for x in chuong_trinh._loi_nhan("sample-fund", chuong_trinh.khuon.nap("sample-fund")["moc"])), sai)


class Xep(Nen):
    def test_dung_han_thi_tu_vao_so_va_chay_ba_nhanh(self):
        bn = self.nop()
        m = self.mot()
        self.assertEqual((m["xep"], m["tinh_trang"], m["ho_so"], m["phien_ban"], m["nguon"], m["tre_giay"]), ("dung_han", "da_vao_so", bn["ma"], 1, "cong_nop", 0))
        h = self.so.ho_so(bn["ma"])
        self.assertTrue(all(self.so.phieu(bn["ma"])["lan_chay"][x] for x in "123"))
        self.assertEqual(h["trang_thai"], "chua_xem", "máy không quyết thay ai")
        n = self.so.nguon_nop(bn["ma"], 1)
        self.assertEqual((n["nguon"], n["thu"]["gui"], n["tiep_nhan"]["tre_giay"]), ("cong_nop", "doi@vi-du.example", 0))

    def test_tre_han_thi_doi_nguoi_quyet(self):
        self.nop(SAU)
        m = self.mot()
        self.assertEqual((m["xep"], m["tinh_trang"], m["tre_giay"]), ("tre_han", "tre_han", 2 * 3600 + 13 * 60 + 1))
        self.assertEqual(self.so.cac_ho_so(), [], "bài trễ chưa vào sổ, chưa gửi AI")
        with self.assertRaisesRegex(LoiSo, "lý do"):
            tiep_nhan.nhan_bai(self.so, m["id"], "An", m["ho_so"], " ")
        tiep_nhan.nhan_bai(self.so, m["id"], "An", m["ho_so"], "Máy chủ thư của ban tổ chức nghẽn")
        m = self.mot()
        self.assertEqual((m["tinh_trang"], m["xep"]), ("da_vao_so", "tre_han"), "vẫn ghi là trễ hạn sau khi được nhận")
        t = self.so.nguon_nop(m["ho_so"], 1)["tiep_nhan"]
        self.assertEqual((t["nguoi"], t["ly_do"]), ("An", "Máy chủ thư của ban tổ chức nghẽn"))
        self.assertEqual(((m := self.mot())["nguoi"], m["ly_do"]), ("An", "Máy chủ thư của ban tổ chức nghẽn"), "danh sách vẫn ghi ai nhận bài trễ và vì sao")

    def test_dang_tat_thi_dung_sau_bai_dang_doc(self):
        for ma in ("HK050", "HK051", "HK052"):
            self.nop(TRUOC, ma=ma)
        self.assertEqual(tiep_nhan.mot_luot(self.so, ai_hong, ai_hong, None, lambda: bool(self.so.cac_ho_so())), 1)
        self.assertEqual(sorted(m["tinh_trang"] for m in tiep_nhan.xem(self.so)["muc"]), ["da_vao_so", "dang_doc", "dang_doc"], "hai bài kia vẫn còn trong hàng chờ")

    def test_khong_nhan_roi_van_doi_y_duoc(self):
        self.nop(SAU)
        m = self.mot()
        tiep_nhan.khong_nhan(self.so, m["id"], "An", "Trễ hạn")
        self.assertEqual((self.mot()["tinh_trang"], self.so.cac_ho_so()), ("khong_nhan", []))
        tiep_nhan.nhan_bai(self.so, m["id"], "Bình", m["ho_so"], "Hội đồng đồng ý nhận")
        self.assertEqual(self.mot()["tinh_trang"], "da_vao_so")
        with self.assertRaisesRegex(LoiSo, "đã vào sổ"):
            tiep_nhan.khong_nhan(self.so, m["id"], "An", "x")

    def test_nop_lai_truoc_han_thanh_ban_moi(self):
        a = self.nop()
        self.chay()
        self.nop(ma=a["ma"], khoa=a["khoa"].lower(), tep=[("a.pdf", PDF_2)])
        self.assertEqual({(m["tinh_trang"], m["phien_ban"]) for m in self.chay().values()}, {("da_vao_so", 1), ("da_vao_so", 2)})

    def test_ma_cua_nguoi_khac_thi_doi_nguoi_xem(self):
        a = self.nop()
        self.chay()
        self.nop(ma=a["ma"], tep=[("a.pdf", PDF_2)])   # đúng email nhưng không có mã nộp lại: trên trang nộp, email ai gõ cũng được
        self.assertEqual(sorted(m["tinh_trang"] for m in self.chay().values()), ["cho_nguoi", "da_vao_so"])
        self.assertEqual(self.so.phien_ban_moi_nhat(a["ma"]), 1, "bản của người nộp trước không bị thay")

    def test_nop_lai_tre_han_khong_thay_ban_dung_han(self):
        a = self.nop()
        self.chay()
        self.nop(SAU, a["ma"], a["khoa"], tep=[("a.pdf", PDF_2)])
        m = next(m for m in self.chay().values() if m["tinh_trang"] == "tre_han")
        self.assertIn("vẫn được giữ", m["vi_sao"])
        self.assertEqual(self.so.phien_ban_moi_nhat(a["ma"]), 1)

    def test_bo_sung_so_voi_han_bo_sung_va_giu_tep_cu(self):
        a = self.nop()
        self.chay()
        goc = self.so.ho_so(a["ma"])
        han = (datetime.now(HK) + timedelta(days=3)).date().isoformat()
        with mock.patch.object(self.so, "ho_so", lambda ma, pb=None: {**goc, "trang_thai": "yeu_cau_bo_sung", "bo_sung": {**goc["bo_sung"], "han": han}}):
            self.nop(datetime.now(timezone.utc), a["ma"], a["khoa"], tep=[("them.pdf", PDF_2)])
            tiep_nhan.mot_luot(self.so, ai_hong, ai_hong)
            m = next(m for m in tiep_nhan.xem(self.so)["muc"] if m["phien_ban"] == 2)
            self.assertEqual((m["loai_han"], m["xep"], m["han"]), ("bo_sung", "dung_han", f"{han}T23:59:00+08:00"))
        self.assertEqual({t["ten"] for t in self.so.ho_so(a["ma"])["tep"]}, {"a.pdf", "them.pdf"})
        with mock.patch.object(self.so, "ho_so", lambda ma, pb=None: {**goc, "trang_thai": "yeu_cau_bo_sung", "bo_sung": {**goc["bo_sung"], "han": "2026-12-01"}}):
            self.nop(datetime.now(timezone.utc), a["ma"], a["khoa"], tep=[("them-2.pdf", PDF)])
            tiep_nhan.mot_luot(self.so, ai_hong, ai_hong)
            self.assertIn(("bo_sung", "tre_han"), {(m["loai_han"], m["tinh_trang"]) for m in tiep_nhan.xem(self.so)["muc"]})

    def test_da_co_quyet_dinh_thi_khong_tu_thay_ban(self):
        a = self.nop()
        self.chay()
        goc = self.so.ho_so(a["ma"])
        with mock.patch.object(self.so, "ho_so", lambda ma, pb=None: {**goc, "trang_thai": "dat"}):
            self.nop(ma=a["ma"], khoa=a["khoa"], tep=[("a.pdf", PDF_2)])
            tiep_nhan.mot_luot(self.so, ai_hong, ai_hong)
            self.assertIn("đã có quyết định", next(m for m in tiep_nhan.xem(self.so)["muc"] if m["tinh_trang"] == "cho_nguoi")["vi_sao"])

    def test_chua_duyet_luat_thi_giu_lai_cho(self):
        so = SoTheoDoi(self.tm.with_name("so-2"))
        self.so, cu = so, self.so
        self.nop()
        self.assertEqual((tiep_nhan.mot_luot(so, ai_hong, ai_hong), tiep_nhan.xem(so)["cho_duyet"], tiep_nhan.xem(so)["mo"]), (0, 1, False))
        so.duyet_luat(so.luat()["bam"], "An")
        self.assertEqual(self.mot()["tinh_trang"], "da_vao_so")
        self.so = cu

    def test_mot_bai_hong_khong_chan_bai_sau(self):
        self.nop(TRUOC, tep=[("a.pdf", b"khong phai pdf")])
        b = self.nop(TRUOC + timedelta(hours=1))
        with mock.patch.object(tiep_nhan.traceback, "print_exc"):
            tt = {m["ho_so"]: m["tinh_trang"] for m in self.chay().values()}
        self.assertEqual(tt[b["ma"]], "da_vao_so")
        self.assertEqual(sorted(tt.values()), ["cho_nguoi", "da_vao_so"])

    def test_bai_lam_tat_may_nhieu_lan_thi_doi_nguoi(self):
        """Một tệp làm máy tắt giữa chừng hai lần thì lần sau không tự đọc nữa, và không chặn bài khác."""
        a, b = self.nop(TRUOC), self.nop(TRUOC + timedelta(hours=1))
        goc = tiep_nhan._doc_mot_bai

        def tat(so, d, *k):
            if d["ho_so"] == a["ma"]:
                so_dem = json.loads((so.thu_muc / "dang-doc.json").read_text(encoding="utf-8"))
                raise SystemExit(so_dem[d["id"]])
            return goc(so, d, *k)
        with mock.patch.object(tiep_nhan, "_doc_mot_bai", tat), mock.patch.object(tiep_nhan, "_dem_do_dang", lambda so, id, doi=None, cu=tiep_nhan._dem_do_dang: cu(so, id, None if doi == 0 else doi)):   # tắt máy thật thì phần dọn cuối cũng không chạy
            for lan in (1, 2):
                with self.assertRaises(SystemExit) as e:
                    self.chay()
                self.assertEqual(e.exception.code, lan)
        m = {x["ho_so"]: x for x in self.chay().values()}
        self.assertEqual((m[a["ma"]]["tinh_trang"], m[b["ma"]]["tinh_trang"]), ("cho_nguoi", "da_vao_so"))
        self.assertIn("Máy bị tắt giữa chừng", json.dumps(m[a["ma"]], ensure_ascii=False))

    def test_ma_khac_hoa_thuong_la_mot_ho_so(self):
        a = self.nop(ma="B02")
        self.chay()
        ma = self.mot()["ho_so"]
        self.assertEqual(ma, "B02")
        self.nop(TRUOC + timedelta(hours=1), ma="b02", khoa="SAI", gui="ke-la@vi-du.example")   # người khác không tạo được một "b02" đứng cạnh B02
        self.assertEqual(sorted((m["ho_so"], m["tinh_trang"]) for m in self.chay().values()), [("B02", "cho_nguoi"), ("B02", "da_vao_so")])
        self.nop(TRUOC + timedelta(hours=2), ma=" b02 ", khoa=a["khoa"], tep=[("a.pdf", PDF + b"\n%2\n")])   # đúng khóa thì là bản mới của B02
        self.chay()
        self.assertEqual((self.so.phien_ban_moi_nhat("B02"), self.so.phien_ban_moi_nhat("b02")), (2, 0))
        for xau in ("<script>", 'a"b', "../x", "a\u202eb", "", "x" * 81):
            self.assertTrue(tiep_nhan._ma_sai(xau), xau)
        for tot in ("AC-EC-1136", "Đội 3 (THPT)", "計劃01", "HK_018.v2"):
            self.assertFalse(tiep_nhan._ma_sai(tot), tot)

    def test_hai_nguoi_cung_ma_trong_mot_luot_thi_bai_sau_doi_nguoi(self):
        """Lúc xếp nhóm thì mã còn trống cho cả hai, nên phải kiểm lại lúc ghi: bài sau không được lặng lẽ thành bản mới của bài trước."""
        self.nop(ma="K2")
        self.nop(TRUOC + timedelta(minutes=1), ma="k2", gui="ke-la@vi-du.example", tep=[("a.pdf", PDF_2)])
        self.assertEqual(sorted(m["tinh_trang"] for m in self.chay().values()), ["cho_nguoi", "da_vao_so"])
        self.assertEqual((self.so.phien_ban_moi_nhat("K2"), self.so.phien_ban_moi_nhat("k2")), (1, 0))

    def test_ma_khong_ro_la_ho_so_nao_thi_doi_nguoi_ma_khong_dung_bai_sau(self):
        import intake as nhan
        for m in ("Kk", "kK", "HK&K1"):
            self.so.nop(m, nhan._tach([("cu.pdf", PDF + m.encode())]))
        self.nop(ma="KK")
        self.nop(TRUOC + timedelta(minutes=1), tep=[("a.pdf", PDF_2)])
        ds = self.chay().values()
        self.assertEqual(sorted(m["tinh_trang"] for m in ds), ["cho_nguoi", "da_vao_so"])
        self.assertIn("chỉ khác chữ hoa chữ thường", next(m["vi_sao"] for m in ds if m["tinh_trang"] == "cho_nguoi"))
        self.assertTrue(tiep_nhan._ma_sai("HK&K1"))
        self.assertFalse(tiep_nhan._ma_sai("HK&K1", self.so))   # đã nằm trong sổ thì không xét luật chữ nữa

    def test_ten_ho_so_lay_tu_phieu_nop_khi_tep_khong_ghi(self):
        n = self.nop()
        self.chay()
        self.assertEqual(self.so.ho_so(n["ma"])["ten"], "Dự án")

    def test_so_chi_them(self):
        self.nop()
        self.chay()
        for bang in ("tiep_nhan", "tiep_nhan_viec"):
            with self.assertRaisesRegex(Exception, "sổ chỉ thêm"), self.so._mo() as c:
                c.execute(f"DELETE FROM {bang}")


class GioToi(Nen):
    """Giờ nào đáng tin thì dùng giờ đó."""

    def test_gio_may_chu_thu_hon_gio_nguoi_gui(self):
        self.bo("a.eml", thu("[HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF)), SAU, nguon="hop_thu", luc=SAU.isoformat(), gio_tu="may_chu_thu")
        m = self.mot()
        self.assertEqual((m["xep"], m["gio_tu"], m["ho_so"]), ("tre_han", "may_chu_thu", "HK042"), "Date trong thư ghi 21/12 nhưng máy chủ nhận sau hạn")

    def test_gio_trong_dong_received(self):
        nd = b"Received: from x by mx.organiser.example; Mon, 4 Jan 2027 00:30:00 +0800\r\nReceived: from y; Mon, 21 Dec 2026 10:00:00 +0800\r\n" + thu("[HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF))
        self.bo("a.eml", nd, SAU)
        self.assertEqual((m := self.mot())["xep"], "tre_han")
        self.assertEqual(m["gio_tu"], "trong_thu")

    def test_chi_co_gio_nguoi_gui_thi_khong_tin(self):
        self.bo("a.eml", thu("[HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF)), SAU)
        self.assertEqual(((m := self.mot())["tinh_trang"], m["gio_tu"]), ("cho_nguoi", "nguoi_gui"))
        self.assertIn("người gửi ghi", m["vi_sao"])

    def test_tep_da_nam_tren_may_truoc_han_thi_dung_han(self):
        self.bo("HK043-doi.zip", nen_ten([("a.pdf", PDF)]), TRUOC)
        self.assertEqual(((m := self.mot())["tinh_trang"], m["ho_so"]), ("da_vao_so", "HK043"))

    def test_goi_nen_luu_sau_han_thi_hoi_nguoi(self):
        self.bo("HK043-doi.zip", nen_ten([("a.pdf", PDF)]), SAU)
        self.assertEqual(self.mot()["tinh_trang"], "cho_nguoi")

    def test_thieu_ma_va_tep_hong(self):
        self.bo("a.eml", thu("Hỏi về cuộc thi", ("a.pdf", PDF)))
        self.bo("hong.zip", b"x")
        ds = self.chay()
        self.assertIn("mã hồ sơ", ds["a.eml"]["vi_sao"])
        self.assertEqual({m["tinh_trang"] for m in ds.values()}, {"cho_nguoi"})
        tiep_nhan.nhan_bai(self.so, ds["a.eml"]["id"], "An", "HK050", "Đã hỏi đội, đây là HK050")
        self.assertEqual(self.chay()["a.eml"]["tinh_trang"], "da_vao_so")


class ChayNen(Nen):
    def test_tep_dang_chep_do_thi_doi(self):
        thay = {}
        p = kenh.thu_muc_hop(self.so) / "HK043.zip"
        p.write_bytes(b"PK nua chung")
        tiep_nhan.mot_luot(self.so, ai_hong, ai_hong, thay)
        self.assertEqual(tiep_nhan.xem(self.so)["muc"], [])
        self.bo("HK043.zip", nen_ten([("a.pdf", PDF)]))
        for _ in range(2):
            tiep_nhan.mot_luot(self.so, ai_hong, ai_hong, thay)
        self.assertEqual([m["tinh_trang"] for m in tiep_nhan.xem(self.so)["muc"]], ["da_vao_so"])

    def test_luong_chay_nen_tu_nhan(self):
        t = tiep_nhan.TuNhan(self.so, ai_hong, ai_hong, nghi=0.05)
        t.start()
        self.addCleanup(t.join, 5)
        self.addCleanup(t.dung.set)
        self.nop()
        het = time.time() + 20
        while time.time() < het and not any(m["tinh_trang"] == "da_vao_so" for m in tiep_nhan.xem(self.so)["muc"]):
            time.sleep(0.05)
        self.assertEqual([m["tinh_trang"] for m in tiep_nhan.xem(self.so)["muc"]], ["da_vao_so"])


class CongNop(Nen):
    def setUp(self):
        super().setUp()
        self.c = TestClient(cong_nop.tao_cong(self.so))

    def gui(self, tep=(("de-an.pdf", PDF),), **k):
        return self.c.post("/nop", data={"email": "doi@vi-du.example", "dong_y": "1", **k}, files=[("tep", t) for t in tep])

    def test_nop_roi_may_tu_kiem(self):
        r = self.gui(ten="Lớp học trên thuyền").json()
        self.assertEqual((r["ma"], r["tep"][0]["ten"], r["tep"][0]["doc_duoc"], len(r["khoa"])), ("WEB-001", "de-an.pdf", True, 9))
        self.assertEqual(self.gui().json()["ma"], "WEB-002", "mã kế tiếp không trùng dù bài trước chưa vào sổ")
        muc = self.chay().values()
        self.assertEqual({m["tinh_trang"] for m in muc}, {"da_vao_so"})
        self.assertEqual({m["ho_so"]: m["ten"] for m in muc}, {"WEB-001": "Lớp học trên thuyền", "WEB-002": "WEB-002"}, "máy chưa đọc được tên thì dùng tên thí sinh gõ")

    def test_khong_luu_ma_nop_lai_dang_doc_duoc(self):
        khoa = self.gui().json()["khoa"]
        self.chay()
        self.assertNotIn(khoa.encode(), b"".join(p.read_bytes() for p in self.tm.rglob("*") if p.is_file()))

    def test_thieu_gi_thi_noi_do_va_khong_ghi(self):
        for k, ma in (({"email": "khong-phai-email"}, "email"), ({"ma": "a/b"}, "ma"), ({"tep": ()}, "khong_tep"), ({"tep": (("a.exe", b"MZ"),)}, "khong_doc_duoc"), ({"dong_y": "0"}, "dong_y")):
            r = self.gui(**k)
            self.assertEqual((r.status_code, r.json()["loi"]), (400, ma), k)
        self.assertEqual(list(kenh.thu_muc_hop(self.so).iterdir()), [])

    def test_ten_tep_xau_khong_ra_khoi_hop(self):
        r = self.gui(tep=(("../../thoat.pdf", PDF), ("CON.pdf", PDF), ("a:b?.pdf", PDF), (".an.pdf", PDF), ("thoat.pdf", PDF_2)))
        ten = [t["ten"] for t in r.json()["tep"]]
        self.assertEqual(ten, ["thoat.pdf", "CON_.pdf", "a_b_.pdf", "an.pdf", "thoat (2).pdf"])
        self.assertEqual({p.name for p in self.tm.parent.iterdir()}, {"so"})
        self.assertEqual(set(self.mot()["tep"]), set(ten))

    def test_ma_khong_ro_thi_van_nhan_va_doi_nguoi(self):
        """Sổ có cả "HK&9" lẫn "hk&9" mà đội gõ "Hk&9": trang nộp không được báo lỗi máy chủ, bài nằm chờ người chọn."""
        import intake as nhan
        for m in ("HK&9", "hk&9"):
            self.so.nop(m, nhan._tach([("cu.pdf", PDF + m.encode())]))
        self.assertEqual(self.gui(ma="Hk&9").status_code, 200)
        self.assertEqual(self.gui(ma="HK&8").json()["loi"], "ma")
        self.assertEqual(self.mot()["tinh_trang"], "cho_nguoi")

    def test_chi_co_duong_nop(self):
        for x in ("/api/ho-so", "/api/tiep-nhan", "/docs", "/openapi.json", "/tep-goc/a/b", "/api/tong"):
            self.assertEqual(self.c.get(x).status_code, 404, x)
        v = self.c.get("/vong").json()
        self.assertEqual((v["han"], v["mo"], v["co_ai"]), ("2027-01-03T23:59+08:00", True, False))
        self.assertNotIn("muc", v)
        self.assertEqual(self.c.get("/", headers={"host": "ke-xau.example"}).status_code, 400)

    def test_chua_duyet_luat_thi_chua_nhan(self):
        c = TestClient(cong_nop.tao_cong(SoTheoDoi(self.tm.with_name("so-2"))))
        self.assertFalse(c.get("/vong").json()["mo"])
        self.assertEqual(c.post("/nop", data={"email": "a@b.co", "dong_y": "1"}, files=[("tep", ("a.pdf", PDF))]).json()["loi"], "chua_mo")

    def test_qua_lon_thi_chan_truoc_khi_doc(self):
        r = self.c.post("/nop", content=b"x", headers={"content-length": str(300 * 2**20)})
        self.assertEqual((r.status_code, r.json()["loi"]), (413, "qua_lon"))

    def test_sau_han_van_nhan_va_noi_that(self):
        with mock.patch.object(cong_nop, "datetime", mock.Mock(now=lambda tz: SAU)):
            self.assertGreater(self.gui().json()["tre_giay"], 7200)
        self.assertEqual(self.mot()["tinh_trang"], "tre_han")

    def test_ba_thu_tieng_du_cau(self):
        import re
        chu = (duong_dan.GIAO_DIEN / "public" / "applicant-portal.html").read_text(encoding="utf-8")
        khoi = [re.search(rf"\n{m}:\{{(.*?)loc:", chu, re.S)[1] for m in ("en", "zh", "vi")]
        khoa = [re.findall(r'(?:^|[,{\s])(\w+):(?="|\{|\[)', re.sub(r'"[^"]*"', '""', k)) for k in khoi]
        self.assertGreater(len(khoa[0]), 50)
        self.assertEqual(khoa[0], khoa[1])
        self.assertEqual(khoa[0], khoa[2])


class HopThuGia:
    """Máy chủ thư giả: nhớ mọi lệnh để kiểm là chỉ đọc."""

    def __init__(self, thu, lenh, ma_hop=b"7"):
        self.thu, self.lenh, self.ma_hop = thu, lenh, ma_hop

    def select(self, hop, readonly=False):
        self.lenh.append(("select", hop, readonly))
        return "OK", [b"1"]

    def response(self, _):
        return "UIDVALIDITY", [self.ma_hop]

    def uid(self, lenh, *a):
        self.lenh.append((lenh, *a))
        if lenh == "SEARCH":
            tu = int(a[1].split()[1].split(":")[0]) if a[1].startswith("UID") else 0
            co = [u for u in self.thu if u >= tu] or [max(self.thu)]   # máy chủ thật luôn trả ít nhất thư cuối
            return "OK", [" ".join(map(str, co)).encode()]
        u, phan = int(a[0]), a[1]
        nd, luc = self.thu[u]
        dau = nd.split(b"\n\n", 1)[0] + b"\n\n"
        if "BODYSTRUCTURE" in phan:
            kieu = b'"NAME" "a.pdf"' if b"attachment" in nd else b'"CHARSET" "utf-8"'
            return "OK", [(b'%d (INTERNALDATE "%s" RFC822.SIZE %d BODYSTRUCTURE (%s) BODY[HEADER.FIELDS (SUBJECT)] {9}' % (u, luc, len(nd), kieu), b"\n".join(d for d in dau.split(b"\n") if d.lower().startswith((b"subject", b" "))) + b"\n\n"), b")"]
        return "OK", [(b"%d (BODY[] {9}" % u, nd if "HEADER" not in phan else dau), b")"]

    def logout(self):
        self.lenh.append(("logout",))


class HopThu(Nen):
    CH = {"may": "imap.example", "tai_khoan": "nop@organiser.example", "mat_khau": "bi-mat", "hop": "INBOX"}

    def lay(self, thu_, **k):
        lenh = []
        return hop_thu.lay_thu(self.so, self.CH, lambda ch: HopThuGia(thu_, lenh, **k)), lenh

    def test_lay_thu_theo_gio_may_chu_va_chi_doc(self):
        t = {3: (thu("[HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF)), b"03-Jan-2027 23:59:30 +0800"), 5: (thu("[HK044] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF)), b"04-Jan-2027 00:00:05 +0800"),
             6: (thu("Hẹn ăn trưa"), b"02-Jan-2027 12:00:00 +0800"), 8: (thu("Gửi hồ sơ", ("a.pdf", PDF)), b"02-Jan-2027 12:00:00 +0800")}
        so_thu, lenh = self.lay(t)
        self.assertEqual(so_thu, 3, "thư riêng không có tệp và không có mã thì bỏ qua")
        self.assertIn(("select", '"INBOX"', True), lenh)
        self.assertEqual({x[0] for x in lenh}, {"select", "SEARCH", "FETCH", "logout"})
        self.assertTrue(all("PEEK" in x[2] for x in lenh if x[0] == "FETCH"), "không đánh dấu đã đọc")
        self.assertFalse(any(x[1] == "6" and "BODY.PEEK[]" in x[2] for x in lenh if x[0] == "FETCH"), "không tải nội dung thư riêng")
        ds = self.chay()
        self.assertEqual({k: (m["ho_so"], m["tinh_trang"], m["gio_tu"]) for k, m in ds.items()},
                         {"thu-7-3.eml": ("HK042", "da_vao_so", "may_chu_thu"), "thu-7-5.eml": ("HK044", "tre_han", "may_chu_thu"), "thu-7-8.eml": (None, "cho_nguoi", "may_chu_thu")})
        self.assertEqual(self.lay(t)[0], 0, "lần sau không lấy lại thư cũ")
        t[9] = (thu("Re: [HK042] - AI Agent Challenge Proposal Submission", ("a.pdf", PDF_2)), b"03-Jan-2027 23:59:40 +0800")
        self.assertEqual(self.lay(t)[0], 1)
        self.assertEqual(self.chay()["thu-7-9.eml"]["phien_ban"], 2, "cùng người gửi, còn hạn thì thành bản mới")
        self.assertNotIn("bi-mat", "".join(p.read_text("utf-8", "ignore") for p in self.tm.rglob("*.json")))

    def test_sai_mat_khau_thi_noi_ro_va_khong_dung(self):
        def noi(_):
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED bi-mat")
        d = hop_thu.DocThu(self.so, self.CH, noi)
        d.mot_lan()
        self.assertIn("mật khẩu ứng dụng", d.loi)
        self.assertNotIn("bi-mat", json.dumps(d.tinh_trang(), ensure_ascii=False))

    def test_khong_ghi_tai_khoan_thi_tat(self):
        self.assertIsNone(hop_thu.cau_hinh())


class ManHinh(unittest.TestCase):
    """Sổ demo: ba email mẫu, mỗi email một nhóm."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name) / "demo"
        may_chu.dung_demo(self.tm)
        self.so = SoTheoDoi(self.tm)
        self.c = TestClient(may_chu.tao_app(self.tm))

    def test_ba_email_mau_xep_vao_ba_nhom(self):
        d = self.c.get("/api/tiep-nhan").json()
        self.assertEqual((d["mo"], d["cho_duyet"], d["muc"], d["chay"]), (False, 3, [], False))
        self.so.duyet_luat(self.so.luat()["bam"], "An")
        tiep_nhan.mot_luot(self.so)
        d = self.c.get("/api/tiep-nhan").json()
        self.assertEqual({m["ho_so"]: m["tinh_trang"] for m in d["muc"]}, {"HK018": "da_vao_so", "HK019": "tre_han", None: "cho_nguoi"})
        self.assertEqual((d["han"]["luc"], d["han"]["ten"]), ("2027-01-03T23:59+08:00", "Hạn đăng ký và nộp"))
        self.assertFalse(self.c.get("/api/ho-so/HK018").json()["ai_loi"], "email mẫu có câu AI lưu sẵn")
        m = next(m for m in d["muc"] if m["ho_so"] == "HK019")
        self.assertEqual(m["tre_giay"] // 60, 133)
        r = self.c.get(f"/tep-nop/{m['id']}/{m['goc'][0]['bam']}")
        self.assertEqual((r.status_code, r.headers["content-type"]), (200, "application/octet-stream"))
        self.assertEqual(self.c.get(f"/tep-nop/{m['id']}/so.db").status_code, 404)
        self.assertEqual(self.c.post("/api/tiep-nhan/khong-nhan", json={"id": m["id"], "nguoi": "An", "ly_do": ""}).status_code, 409)
        self.assertEqual(self.c.post("/api/tiep-nhan/nhan", json={"id": m["id"], "nguoi": "An", "ma": "HK019", "ly_do": "Ban tổ chức cho thêm giờ"}).status_code, 200)
        tiep_nhan.mot_luot(self.so)
        self.assertGreater(self.c.get("/api/ho-so/HK019").json()["nguon_nop"]["tiep_nhan"]["tre_giay"], 0)

    def test_muc_da_nhan_tay_tu_truoc_thi_khong_nhan_lai(self):
        self.so.duyet_luat(self.so.luat()["bam"], "An")
        for p in (self.tm / "hop-nhan").glob(".*"):
            p.unlink()
        p = self.tm / "hop-nhan" / "HK018-readaloud.eml"
        import intake as nhan
        nhan.ho_so(self.so, "HK018", [(p.name, p.read_bytes())], qua="hop_nhan", muc=kenh._bam_muc([(p.name, p.read_bytes())]))
        tiep_nhan.mot_luot(self.so)
        m = next(m for m in tiep_nhan.xem(self.so)["muc"] if m["muc"] == p.name)
        self.assertEqual((m["tinh_trang"], m["phien_ban"]), ("da_vao_so", 1))


if __name__ == "__main__":
    unittest.main()
