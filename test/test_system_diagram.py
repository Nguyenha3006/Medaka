"""Chạy: python -m unittest test_system_diagram. Đi hết bản vẽ hệ thống (system-diagram.png) qua đúng đường của trang nộp và màn hình: từng ô, từng mũi tên.

Không gọi mạng. Phần AI dùng câu trả lời đã lưu cho hồ sơ mẫu. Người bấm trong bài thử là tên giả.
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import applicant_portal as cong_nop
import slides_to_pdf as doi_slide
import paths as duong_dan
import intake_channels as kenh
import build_sample_scores as tao_diem_thu
import build_sample_reports as tao_du_lieu
import auto_intake as tiep_nhan
from programmes import han_nop
from fastapi.testclient import TestClient
from app import tao_app
from openpyxl import load_workbook
from test_intake_channels import PDF, nen_ten, thu

HAN = han_nop("hk-agents")["luc"]
DOI = "doi@vi-du.example"
MAU = duong_dan.HO_SO_MAU / "B04"


class Nen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        doi = mock.patch.object(doi_slide, "doi", return_value=(0, {}))   # đổi slide sang ảnh cần PowerPoint hoặc LibreOffice, không thuộc bản vẽ
        doi.start()
        self.addCleanup(doi.stop)
        app = tao_app(Path(t.name) / "so")
        self.so, self.may, self.cong = app.state.so, TestClient(app), TestClient(cong_nop.tao_cong(app.state.so))

    def xem(self, duong):
        r = self.may.get(duong)
        self.assertEqual(r.status_code, 200, f"{duong}: {r.text[:300]}")
        return r.json()

    def bam(self, duong, cho=200, **than):
        r = self.may.post(duong, json=than)
        self.assertEqual(r.status_code, cho, f"{duong}: {r.text[:300]}")
        return r.json()

    def mo_vong(self):
        self.bam("/api/duyet-luat", bam=self.xem("/api/luat")["bam"], nguoi="Trưởng ban")

    def nop_trang(self, cho=200, tep=None, **o):
        """Đội nộp trên trang nộp, rồi máy nhận ở lượt kế tiếp."""
        tep = tep or [(p.name, p.read_bytes()) for p in sorted(MAU.iterdir()) if p.is_file()]
        r = self.cong.post("/nop", data={"email": DOI, "ten": "Tiếng Quê", "dong_y": "1", **o}, files=[("tep", x) for x in tep])
        self.assertEqual(r.status_code, cho, r.text)
        tiep_nhan.mot_luot(self.so)
        return r.json()

    def ho_so(self, ma):
        return self.xem(f"/api/ho-so/{ma}")

    def quyet(self, ma, huong, **kem):
        """Người xem lỗi xem từng cảnh báo rồi chọn một hướng."""
        h = self.ho_so(ma)
        for c in h["canh_bao"]:
            self.bam("/api/danh-gia", ho_so=ma, phien_ban=h["phien_ban"], nguoi="Người xem lỗi", canh_bao=c["id"], ket_qua="hoi_doi", da_xem=None)
        h = self.ho_so(ma)
        if kem.pop("kem_thu", False):
            kem |= {"thu_may": h["thu"], "thu_duyet": h["thu"]}
        self.bam("/api/quyet-dinh", ho_so=ma, phien_ban=h["phien_ban"], nguoi="Người xem lỗi", huong=huong, ly_do="Lý do thử", dau=h["dau"], **kem)
        return self.ho_so(ma)

    def buoc(self, ma):
        return next(x for x in self.xem("/api/tong") if x["ho_so"] == ma)

    def toi_giam_khao(self, ma):
        """4 Chuẩn bị, Phân công, Lớp tập chấm: tới lúc giám khảo được chấm. Trả khóa ba giám khảo."""
        self.bam("/api/ai/tom-tat", ho_so=ma, nguoi="Người chuẩn bị")
        self.bam("/api/duyet-bo", ho_so=ma, phien_ban=1, nguoi="Người chuẩn bị", bam=self.xem(f"/api/bo/{ma}")["bam"])
        self.bam("/api/giam-khao-thu", nguoi="Người giao")
        x = self.xem(f"/api/phan-cong/{ma}")
        chon = [g["khoa"] for g in x["giam_khao"] if not g["lien_quan"]][:3]
        self.bam("/api/phan-cong", ho_so=ma, phien_ban=1, nguoi="Người giao", bam=x["bam"], chon=dict.fromkeys(chon))
        return chon

    def bang_diem(self, ma, phieu):
        """Giám khảo điền bảng chấm tải từ máy, rồi ban tổ chức nạp lại."""
        import base64
        wb = load_workbook(io.BytesIO(self.may.get(f"/mau-bang-cham/{ma}.xlsx").content))
        for i, diem in enumerate(phieu):
            for j, d in enumerate(diem):
                wb["Điểm"].cell(3 + i, 4 + j, d)
            wb["Điểm"].cell(3 + i, 3, "Không")
        ra = io.BytesIO()
        wb.save(ra)
        return self.bam("/api/nap-bang", nguoi="Thư ký", ten="bang-cham.xlsx", b64=base64.b64encode(ra.getvalue()).decode(), du_lieu_thu=True)

    def hoi_dong(self, ma, ket_qua="duoc_chon", phan_hoi=""):
        t = self.xem(f"/api/thong-bao/{ma}")
        return self.bam("/api/hoi-dong", ho_so=ma, phien_ban=1, nguoi="Chủ tịch hội đồng", ket_qua=ket_qua, ly_do="Lý do thử", nguoi_phu_trach="Người phụ trách", phan_hoi=phan_hoi, du_lieu_thu=True,
                        can_cu_da_xem=t["can_cu"], quyet_da_xem=t["hoi_dong"] and t["hoi_dong"]["id"])

    def duyet_thu(self, ma):
        t = self.xem(f"/api/thong-bao/{ma}")
        self.assertIsNone(t["thu"]["duyet"], "thư chỉ được coi là duyệt khi người bấm")
        than = {"ho_so": ma, "hoi_dong": t["hoi_dong"]["id"], "thu_may": t["thu"]["may"], "noi_dung": t["thu"]["may"], "nguoi": "Người duyệt thư", "duyet_da_xem": None}
        if t["hoi_dong"]["phan_hoi"]:   # câu do người viết thêm thì phải đọc lại rồi mới duyệt được
            than["da_doc"] = self.bam("/api/duyet-thu", 409, **than)["can_doc"]
            self.assertEqual(than["da_doc"], [t["hoi_dong"]["phan_hoi"]])
        self.bam("/api/duyet-thu", **than)
        return self.xem(f"/api/thong-bao/{ma}")["thu"]


class NhanVaKiem(Nen):
    def test_bo_luat_chua_duyet_thi_chua_nhan(self):
        """Bộ luật chương trình: duyệt trước khi mở vòng, mang đi bằng Excel."""
        self.assertEqual(self.nop_trang(409)["loi"], "chua_mo")
        self.assertEqual(self.xem("/api/luat")["trang_thai"], "chua_duyet")
        self.assertGreater(len(load_workbook(io.BytesIO(self.may.get("/mau-bo-luat.xlsx").content)).sheetnames), 1)
        self.mo_vong()
        self.assertEqual(self.xem("/api/luat")["duyet"]["nguoi"], "Trưởng ban")
        self.nop_trang()
        self.assertEqual(len(self.xem("/api/ho-so")), 1)

    def test_ba_duong_vao_va_xep_theo_han(self):
        """Hồ sơ mới tới bằng trang nộp, hộp thư hoặc thư mục. Đúng hạn tự vào sổ, trễ hạn chờ người."""
        self.mo_vong()
        hop = kenh.thu_muc_hop(self.so)

        def bo(ten, nd, luc):
            (hop / ten).write_bytes(nd)
            os.utime(hop / ten, (luc.timestamp(),) * 2)
        self.nop_trang(tep=[("de-an.pdf", PDF)])
        som, muon = HAN - timedelta(days=1), HAN + timedelta(hours=3)
        bo("HK050.zip", nen_ten([("de-an.pdf", PDF + b"\n% 50")]), som)
        bo("HK051.zip", nen_ten([("de-an.pdf", PDF + b"\n% 51")]), muon)
        bo("thu.eml", thu("[HK052] - AI Agent Challenge Proposal Submission", ("de-an.pdf", PDF + b"\n% 52")), som)
        tiep_nhan.dat_vao_hop(self.so, muon, DOI, "Nộp trễ", [("de-an.pdf", io.BytesIO(PDF + b"\n% tre"))])
        tiep_nhan.mot_luot(self.so)
        muc = {"web " + m["thu"]["tieu_de"] if m["nguon"] == "cong_nop" else m["muc"]: m for m in self.xem("/api/tiep-nhan")["muc"]}
        self.assertEqual({k: (m["nguon"], m["xep"], m["tinh_trang"] == "da_vao_so") for k, m in muc.items()},
                         {"web Tiếng Quê": ("cong_nop", "dung_han", True), "web Nộp trễ": ("cong_nop", "tre_han", False),
                          "HK050.zip": ("hop_nhan", "dung_han", True), "HK051.zip": ("hop_nhan", "cho_nguoi", False), "thu.eml": ("hop_nhan", "dung_han", True)})
        self.assertNotIn("HK051", [h["ho_so"] for h in self.xem("/api/ho-so")])
        self.bam("/api/tiep-nhan/nhan", id=muc["HK051.zip"]["id"], nguoi="Trưởng ban", ly_do="Đội báo mất mạng, có ảnh chụp", ma="HK051")
        tiep_nhan.mot_luot(self.so)
        self.assertIn("HK051", [h["ho_so"] for h in self.xem("/api/ho-so")])

    def test_mot_hai_ba_roi_ba_hoi_mot(self):
        """1 đọc ra bằng chứng có trang; 2 và 3 chạy song song trên bằng chứng đó; 3 hỏi lại 1; máy không tự quyết."""
        self.mo_vong()
        self.nop_trang()
        ma = self.xem("/api/ho-so")[0]["ho_so"]
        lan, dong = self.so.doc_bang_chung(ma, 1)
        self.assertTrue(dong and all(d["tep"] and d["trich"] or d["trang_thai"] == "khong_thay" for d in dong), "mỗi điều đọc được phải chỉ ra tệp và câu trích")
        phieu = self.so.phieu(ma)
        self.assertEqual({k: bool(v["loi"]) for k, v in phieu["lan_chay"].items()}, {"1": False, "2": False, "3": False})
        self.assertEqual({p["nhanh"] for p in phieu["phat_hien"]}, {2, 3})
        h = self.ho_so(ma)
        self.assertEqual((h["trang_thai"], h["da_xem"], h["quyet_dinh"]), ("chua_xem", 0, []))
        self.assertTrue(all(c["nguon"] or c["loai"].startswith("thieu") for c in h["canh_bao"]), [c["loai"] for c in h["canh_bao"] if not c["nguon"]])
        x = self.buoc(ma)
        self.assertEqual((x["buoc"], x["ai"]), ("xem_loi", "Người xem lỗi"))

    def test_yeu_cau_bo_sung_quay_lai_1(self):
        self.mo_vong()
        nop = self.nop_trang()
        ma = self.xem("/api/ho-so")[0]["ho_so"]
        h = self.quyet(ma, "yeu_cau_bo_sung", kem_thu=True)
        self.assertEqual(h["trang_thai"], "yeu_cau_bo_sung")
        self.assertTrue(h["bo_sung"]["han"])
        self.assertEqual(self.may.get(f"/api/bo/{ma}").status_code, 409, "chưa Đạt thì chưa tới bước 4")
        moi = [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / "B02").iterdir()) if p.is_file()]
        self.nop_trang(tep=moi, ma=ma, khoa=nop["khoa"])
        h = self.ho_so(ma)
        self.assertEqual((h["phien_ban"], h["trang_thai"], h["bo_sung"]["da_dung"]), (2, "chua_xem", 1))
        self.assertEqual({k: bool(v["loi"]) for k, v in self.so.phieu(ma)["lan_chay"].items()}, {"1": False, "2": False, "3": False})
        self.assertEqual(self.so.ho_so(ma, 1)["quyet_dinh"][-1]["huong"], "yeu_cau_bo_sung", "bản cũ còn nguyên trong sổ")

    def test_khong_dat_di_thang_toi_thu(self):
        self.mo_vong()
        self.nop_trang()
        ma = self.xem("/api/ho-so")[0]["ho_so"]
        self.quyet(ma, "khong_dat_hoac_qua_han", vi_sao="khong_dat")
        self.assertEqual(self.may.get(f"/api/bo/{ma}").status_code, 409, "không đi qua bước chấm")
        self.assertEqual((self.buoc(ma)["buoc"], self.buoc(ma)["ai"]), ("khong_dat", "Người quyết"))
        self.hoi_dong(ma, "khong_dat", "Hồ sơ thiếu phần bắt buộc.")
        self.assertIn("Hồ sơ thiếu phần bắt buộc.", self.duyet_thu(ma)["duyet"]["thu"])


class TuChamToiTien(Nen):
    def setUp(self):
        super().setUp()
        self.mo_vong()
        self.nop_trang()
        self.ma = self.xem("/api/ho-so")[0]["ho_so"]
        self.quyet(self.ma, "dat")

    def test_chuan_bi_phong_ho_so_phan_cong_lop_tap(self):
        ma = self.ma
        self.assertEqual(self.may.get(f"/api/phan-cong/{ma}").status_code, 409, "bộ chấm chưa duyệt thì chưa giao ai")
        self.bam("/api/giam-khao", nguoi="Người giao", ten="Người Quen Đội", don_vi="Đơn vị Giả lập", email=DOI, chuyen_mon="", khai_bao="Không", du_lieu_thu=True)
        chon = self.toi_giam_khao(ma)
        self.assertEqual(self.xem(f"/api/bo/{ma}")["duyet"]["nguoi"], "Người chuẩn bị")
        for ban in ("ban_1_trang", "bo_tai_lieu"):   # bản giám khảo nhận được
            r = self.may.get(f"/giam-khao/{ma}/{ban}")
            self.assertEqual(r.status_code, 200, ban)
            self.assertIn("Tiếng Quê", r.text)
        x = self.xem(f"/api/phan-cong/{ma}")
        quen = next(g for g in x["giam_khao"] if g["ten"] == "Người Quen Đội")
        self.assertEqual([(l["chu"], l["noi"]) for l in quen["lien_quan"]], [("Trùng email liên hệ của đội", "email đã gửi hồ sơ")])
        self.bam("/api/phan-cong", 409, ho_so=ma, phien_ban=1, nguoi="Người giao", bam=x["bam"], chon={quen["khoa"]: None, **dict.fromkeys(chon)})   # có thể liên quan thì phải ghi lý do
        self.assertEqual(sorted(g["khoa"] for g in x["giao"]["ds"]), sorted(chon))
        d = self.bam("/api/phong/hoi", ho_so=ma, phien_ban=1, nguoi="Giám khảo thử 1", cau_hoi="Hiện có bao nhiêu người dùng?")
        self.assertTrue(d["muc"][0]["y"])
        bai = self.bam("/api/tap/mau-san", bat_buoc=True, nguoi="Người giao")["bai"]["id"]
        self.assertTrue(self.xem(f"/api/phan-cong/{ma}")["tap_bat_buoc"])
        kq = self.bam("/api/tap/nop", bai=bai, giam_khao=chon[0], diem=[30, 15, 18, 9], ghi_chu=[""] * 4, nguoi="Người giao")
        self.assertEqual((kq["tieu_chi"][0]["lech"], kq["tieu_chi"][0]["nhieu"]), (11, True))

    def test_giam_khao_cham_gop_diem_va_canh_bao_lech(self):
        ma = self.ma
        self.assertTrue(self.xem(f"/api/thong-bao/{ma}")["chua_quyet_duoc"], "chưa có điểm thì hội đồng chưa quyết được")
        self.toi_giam_khao(ma)
        self.bang_diem(ma, [(28, 20, 20, 15), (26, 21, 19, 16), (5, 20, 20, 15)])
        d = self.xem(f"/api/diem/{ma}")
        self.assertEqual((d["trang_thai"], d["ket_qua"]["so_giam_khao"]), ("can_ban", 3))
        self.assertAlmostEqual(d["ket_qua"]["tong"], round((83 + 82 + 60) / 3, 2), 1)
        self.assertEqual([t["can_ban"] for t in d["ket_qua"]["tieu_chi"]], [True, False, False, False])
        self.assertIsNone(self.xem(f"/api/thong-bao/{ma}")["hoi_dong"], "máy gộp điểm, không tự quyết")

    def test_hoi_dong_khong_chon_van_co_thu_va_khong_theo_doi(self):
        self.toi_giam_khao(self.ma)
        self.bam("/api/nap-diem-thu", ho_so=self.ma, nguoi="Thư ký")
        self.hoi_dong(self.ma, "khong_duoc_chon", "Cần thêm kết quả thử nghiệm.")
        self.assertEqual(self.duyet_thu(self.ma)["duyet"]["nguoi"], "Người duyệt thư")
        n = self.bam("/api/dot-tien/nhap", tong=100_000, tien_te="HKD", bat_dau=date.today().isoformat())
        self.bam("/api/dot-tien/lich", 409, ho_so=self.ma, lich=n, ly_do="", nguoi="Kế toán", lich_da_xem=None)

    def test_duoc_chon_theo_doi_bao_cao_dot_tien_va_bao_cao_quan_ly(self):
        ma, nay = self.ma, date.today().isoformat()
        self.toi_giam_khao(ma)
        self.bam("/api/nap-diem-thu", ho_so=ma, nguoi="Thư ký")
        self.hoi_dong(ma)
        self.bam("/api/ai/thu", ho_so=ma, nguoi="Người duyệt thư")
        self.assertEqual(self.duyet_thu(ma)["duyet"]["nguoi"], "Người duyệt thư")
        self.assertIn("gui_thu", [v["ma_viec"] for v in self.xem("/api/viec")], "thư đã duyệt chỉ thành việc cho người gửi, máy không gửi")
        n = self.bam("/api/dot-tien/nhap", tong=100_000, tien_te="HKD", bat_dau=nay)
        d = self.bam("/api/dot-tien/lich", ho_so=ma, lich=n, ly_do="", nguoi="Trưởng quỹ", lich_da_xem=None)

        def dot(i, viec, cho=200, **k):
            d = self.xem(f"/api/dot-tien/{ma}")
            x = d["dot"][i]
            return self.bam("/api/dot-tien/quyet", cho, ho_so=ma, dot=x["ma"], viec=viec, nguoi="Trưởng quỹ", da_xem=x["ghi"] and x["ghi"]["id"], lich_da_xem=d["lich"]["id"], **k)
        self.assertEqual([x["trang_thai"] for x in d["dot"]], ["cho_duyet", "cho_bao_cao", "cho_bao_cao"])
        dot(0, "duyet")
        dot(0, "da_chuyen", ngay=nay, chung_tu="CK-001")
        dot(1, "duyet", 409)   # chưa có báo cáo thì không duyệt được
        # Báo cáo từng kỳ quay lại nhánh 1, 2, 3 như một hồ sơ, người xem lỗi cho qua rồi mới vào 7.
        import base64
        tep = [{"ten": t, "b64": base64.b64encode(nd).decode()} for t, nd in tao_du_lieu.co_san("B04")]
        bc = self.bam("/api/nop-bao-cao", ho_so=ma, ky=d["ky"][0]["ten"], nguoi="Người phụ trách", tep=tep, ngay_xet=tao_du_lieu.NGAY_XET.isoformat(), du_lieu_thu=True)["ho_so"]
        self.assertEqual({k: bool(v["loi"]) for k, v in self.so.phieu(bc)["lan_chay"].items()}, {"1": False, "2": False, "3": False})
        self.assertEqual(self.xem(f"/api/dot-tien/{ma}")["dot"][1]["trang_thai"], "cho_bao_cao")
        self.quyet(bc, "bao_cao_sau_xet_chon")
        self.assertTrue(self.xem(f"/api/theo-doi/{ma}")["ket_qua"]["canh_bao"])
        self.assertEqual(self.xem(f"/api/dot-tien/{ma}")["dot"][1]["trang_thai"], "cho_duyet", "báo cáo được nhận thì đợt chờ người duyệt, máy không tự duyệt")
        dot(1, "duyet")
        self.assertEqual(self.xem(f"/api/dot-tien/{ma}")["tien"]["da_chuyen"], n["dot"][0]["tien"])
        for duong in ("/bao-cao", "/bao-cao-vong"):
            r = self.may.get(duong)
            self.assertEqual(r.status_code, 200, duong)
            self.assertIn("Tiếng Quê", r.text)
        with sqlite3.connect(self.so.thu_muc / "so.db") as c, self.assertRaises(sqlite3.DatabaseError):   # Sổ hồ sơ chung chỉ ghi thêm
            c.execute("DELETE FROM quyet_dinh")


if __name__ == "__main__":
    unittest.main()
