"""Chạy: python -m unittest test_round_report. Bảng so sánh các hồ sơ, khối lượng máy làm, báo cáo vòng. Dùng sổ demo, không gọi AI."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import app as may_chu
import chinese_text as tieng_trung  # noqa: E402,F401
import kiem  # noqa: E402
import round_report as vong
from fastapi.testclient import TestClient
from tracking_ledger import SoTheoDoi


class Vong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.t.cleanup)
        cls.tm = Path(cls.t.name) / "demo"
        may_chu.dung_demo(cls.tm)
        cls.so = SoTheoDoi(cls.tm)
        cls.so.duyet_luat(cls.so.luat()["bam"], "An")
        cls.c = TestClient(may_chu.tao_app(cls.tm))
        cls.d = vong.lay(cls.so)
        cls.theo = {x["ho_so"]: x for x in cls.d["ho_so"]}

    def test_xep_theo_ma_va_du_moi_ho_so(self):
        self.assertEqual([x["ho_so"] for x in self.d["ho_so"]], ["B01", "B02", "B03", "B04", "B05"])

    def test_o_lech_hien_du_cac_so_kem_noi_ghi(self):
        o = self.theo["B04"]["o"]["pilot_weeks"]
        self.assertEqual(sorted(x["chu"] for x in o), ["10 tuần", "12 tuần"])
        self.assertTrue(all(x["noi"] for x in o))
        for x in self.d["ho_so"]:
            for t in x["lech"]:
                self.assertGreater(len(x["o"][t]), 1, "ô tô vàng phải có ít nhất hai giá trị")

    def test_moi_gia_tri_deu_co_trong_so(self):
        for ma, x in self.theo.items():
            bc = self.so.doc_bang_chung(ma, x["phien_ban"])[1]
            co = {(b["truong"], vong.loi_van.gia_tri(b["truong"], b["gia_tri_goc"])) for b in bc if b["trang_thai"] == "khop" and b["gia_tri_goc"]}
            self.assertEqual([(t, o["chu"]) for t, ds in x["o"].items() for o in ds if (t, o["chu"]) not in co and o["phu"] != "đếm từ danh sách"], [], ma)

    def test_khoi_luong_cong_dung(self):
        lam = self.d["lam"]
        self.assertEqual(lam["tep"], sum(len(self.so.ho_so(m)["tep"]) for m in self.theo))
        self.assertEqual(lam["canh_bao"], sum(lam[k] for k in vong.KET_QUA))
        self.assertGreater(lam["trang"], lam["tep"])
        self.assertEqual(lam["ho_so_do"], 5)

    def test_bao_cao_va_bang_tinh(self):
        r = self.c.get("/bao-cao-vong")
        self.assertEqual(r.status_code, 200)
        for chu in ("Báo cáo vòng xét duyệt", "không xếp hạng", "B04 Tiếng Quê", "Cảnh báo hay gặp"):
            self.assertIn(chu, r.text)
        ws = load_workbook(io.BytesIO(self.c.get("/bang-so-sanh.xlsx").content)).active
        self.assertEqual([c.value for c in ws[1]][1:], [f"{x['ho_so']} {x['ten']}" for x in self.d["ho_so"]])
        self.assertEqual(self.c.get("/api/vong").json()["lam"], self.d["lam"])


class BaSoKhacNhau(unittest.TestCase):
    def so(self, tep, gt, luc=None, truong="active_users"):
        return {"chi_tieu": truong, "loai": "thực tế", "gia_tri": gt, "tep": tep, "vi_tri": "trang 1", "trich": f"{tep} {gt}", "cach_doc": "luật", "thoi_diem": luc}

    def test_neu_du_moi_so(self):
        """Ba tệp ghi ba số thì thư hỏi đội phải kể đủ cả ba nơi, không chỉ hai nơi gặp trước."""
        p, = kiem.mau_thuan([self.so("a.pptx", 1860), self.so("b.docx", 120000), self.so("c.xlsx", 950), self.so("d.pdf", 1860)])
        self.assertEqual([n["tep"] for n in p["nguon"]], ["a.pptx", "b.docx", "c.xlsx"])
        self.assertEqual(p["noi_dung"], "1860, 120000 và 950")
        p, = kiem.mau_thuan([self.so("a.pptx", 1860, "2026-01"), self.so("b.docx", 120000, "2026-01"), self.so("c.xlsx", 950, "2026-06")])
        self.assertEqual(p["noi_dung"], "1860 và 120000")   # số của tháng khác không phải mâu thuẫn
        p, = kiem.mau_thuan([self.so("a.pptx", 89, "2026-11"), self.so("b.docx", 91), self.so("b.docx", 81, "2026-06")])
        self.assertEqual(p["noi_dung"], "89 và 91; một nơi không ghi thời điểm")   # 81 đo từ tháng 6, chỉ là lần đo trước
        self.assertEqual(kiem.mau_thuan([self.so("a.pptx", 5), self.so("b.docx", 5)]), [])


class SoKhacXa(unittest.TestCase):
    """Chỉ ghi chú để hỏi cách đếm. Không xếp hạng, không gọi là lỗi."""

    def vong(self, truong, **so):
        return vong.so_khac_xa([{"ho_so": m, "o": {truong: [{"gt": g} for g in (gt if isinstance(gt, list) else [gt])]}} for m, gt in so.items()], [truong])

    def test_mot_ho_so_khac_xa_phan_con_lai(self):
        r = self.vong("active_users", A1="800", A2="1200", A3="950", A4="1500", A5="120000", A6="1100")
        self.assertEqual(r, {"A5": {"active_users": "Gấp 104 lần mức giữa của 6 hồ sơ (1.150 người). Nên hỏi đội cách tính."}})
        self.assertIn("Chỉ bằng 1 phần 24 của mức giữa", self.vong("active_users", A1="800", A2="1200", A3="950", A4="1000", A5="40")["A5"]["active_users"])

    def test_it_ho_so_hoac_so_rai_deu_thi_khong_ket_luan(self):
        self.assertEqual(self.vong("active_users", A1="800", A2="1200", A3="950", A4="120000"), {})
        self.assertEqual(self.vong("active_users", A1="50", A2="400", A3="3000", A4="20000", A5="150000"), {})
        self.assertEqual(self.vong("pilot_weeks", A1="12", A2="12", A3="12", A4="12", A5="16"), {})

    def test_tien_chi_so_trong_cung_loai_tien(self):
        self.assertEqual(self.vong("total_budget", A1="HKD 300000", A2="HKD 250000", A3="HKD 280000", A4="HKD 310000", A5="VND 600000000"), {})
        r = self.vong("total_budget", A1="HKD 300000", A2="HKD 250000", A3="HKD 280000", A4="HKD 310000", A5="HKD 9000000", A6="VND 600000000")
        self.assertEqual(list(r), ["A5"])

    def test_do_chinh_xac_so_theo_diem_phan_tram(self):
        r = self.vong("accuracy", A1="88", A2="90", A3="87", A4="91", A5="52")
        self.assertEqual(r, {"A5": {"accuracy": "Thấp hơn 36 điểm phần trăm so với mức giữa của 5 hồ sơ (88%). Nên hỏi đội cách tính."}})

    def test_do_chinh_xac_khong_phan_tram_van_la_mot_so(self):
        self.assertEqual(list(self.vong("accuracy", A1="88", A2="90", A3="87", A4="91", A5="0")), ["A5"])

    def test_ho_so_ghi_hai_so_thi_chi_nhac_khi_ca_hai_deu_xa(self):
        nen = {"A1": "800", "A2": "1200", "A3": "950", "A4": "1000"}
        self.assertEqual(self.vong("active_users", **nen, A5=["1000", "90000"]), {})
        self.assertEqual(list(self.vong("active_users", **nen, A5=["80000", "90000"])), ["A5"])


class So(unittest.TestCase):
    def so(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        return Path(t.name) / "so"

    def test_so_trong_thi_noi_ro(self):
        c = TestClient(may_chu.tao_app(self.so()))
        self.assertEqual(c.get("/api/vong").json()["ho_so"], [])
        self.assertEqual(c.get("/bao-cao-vong").status_code, 409)

    def test_so_khong_cua_doi_thi_khong_vao_bang(self):
        may_chu.dung_demo(tm := self.so())
        so = SoTheoDoi(tm)
        so.duyet_luat(so.luat()["bam"], "An")
        x = next(x for x in so.ho_so("B04")["canh_bao"] if x["chi_tieu"] == "pilot_weeks")
        sai = next(n["id"] for n in x["nguon"] if n["gia_tri"] == "12")
        so.danh_gia("B04", 1, x["id"], "khong_cua_doi", "An", so_sai=[sai])
        b04 = next(h for h in vong.lay(so)["ho_so"] if h["ho_so"] == "B04")
        self.assertEqual([o["chu"] for o in b04["o"]["pilot_weeks"]], ["10 tuần"])
        self.assertNotIn("pilot_weeks", b04["lech"])


if __name__ == "__main__":
    unittest.main()
