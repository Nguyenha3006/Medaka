"""Chạy: python -m unittest test_rulebooks. Tải bộ luật lên bằng Excel, mở vòng mới, chuyển vòng. Không gọi AI."""
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import paths as duong_dan
import restore as khoi_phuc
import rulebook_excel as luat_excel
import app as may_chu
import openpyxl
import requests
import rulebook_ledger as so_luat
import open_round as vong_mo
from fastapi.testclient import TestClient
from so_cai import LoiSo
from tracking_ledger import SoTheoDoi
from test_intake_channels import PDF


def tep(sua=lambda wb: None, ma="quy-truong-toi", goc="sample-fund"):
    wb = openpyxl.load_workbook(io.BytesIO(luat_excel.mau(goc)))
    for h in wb["Thông tin"].iter_rows(min_row=2):
        if h[0].value == "Mã chương trình":
            h[1].value = ma
    sua(wb)
    ra = io.BytesIO()
    wb.save(ra)
    return ra.getvalue()


class Nen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.tm = Path(t.name)
        for m in (mock.patch.object(duong_dan, "DU_LIEU", self.tm), mock.patch.object(chuong_trinh, "TAI_LEN", self.tm / "chuong-trinh"), mock.patch.object(vong_mo, "TEP", self.tm / "dang-mo.json")):
            m.start()
            self.addCleanup(m.stop)


class DocExcel(Nen):
    def test_mau_tai_ve_dien_lai_thanh_dung_bo_luat_cu(self):
        for goc in ("sample-fund", "hk-agents"):
            d, loi = luat_excel.doc(tep(goc=goc))
            self.assertEqual(loi, [], goc)
            k = chuong_trinh.khuon.nap(goc)
            self.assertEqual([(q["id"], q["gia_tri"], q["noi_dung"], q["nguon"]) for q in d["dieu_kien"]], [(q["truong"], q["gia_tri"], q["noi_dung"], q["nguon"]) for q in k["dieu_kien"].values()])
            self.assertEqual([(p["id"], p["ten"]) for p in d["phan_bat_buoc"]], [(i, p["ten"]) for i, p in k["phan_bat_buoc"].items()])
            self.assertEqual([(t["ten"], t["diem"], t["nguon"]) for t in d["tieu_chi"]], [(t["ten"], t["diem"], t["nguon"]) for t in k["tieu_chi"]])
            self.assertEqual([(m["ten"], m["ngay"]) for m in d["moc"]], [(m["ten"], m["ngay"]) for m in k["moc"]])
            for t in ("van-hanh", "cham-diem", "thong-bao", "tieu-chi"):
                self.assertEqual(d["muc"][t], chuong_trinh.muc(t, goc), t)

    def test_moi_chuong_trinh_co_san_deu_ra_duoc_mau(self):
        for ma in ("hk-agents", "cuhk", "hkust", "itc-tsssu", "sample-fund"):
            self.assertIn("Tiêu chí", openpyxl.load_workbook(io.BytesIO(luat_excel.mau(ma))).sheetnames, ma)

    def test_ke_het_cho_sai_mot_luot(self):
        def sua(wb):
            wb["Thông tin"]["B5"] = "nửa đêm"
            wb["Điều kiện"]["B2"] = "bốn"
            wb["Tiêu chí"]["B2"] = "nhiều"
            wb["Tiêu chí"]["E3"] = "Màu áo"
            wb["Mốc"]["B2"] = "cuối tháng"
        loi = "\n".join(luat_excel.tai_len("a.xlsx", tep(sua))["loi"])
        for x in ("nửa đêm", "bốn", "Thẻ Tiêu chí, hàng 2", "Màu áo", "Thẻ Mốc, hàng 2"):
            self.assertIn(x, loi)

    def test_nhan_nhieu_cach_viet(self):
        def sua(wb):
            for h in wb["Thông tin"].iter_rows(min_row=2):
                if h[0].value in (x := {"Giờ chốt nhận bài": "17h00", "Múi giờ": "GMT+8", "Số lần được bổ sung": 2.0, "Cho AI đọc trang chỉ có ảnh": "không"}):
                    h[1].value = x[h[0].value]
            wb["Mốc"]["B2"] = "31/3/2027"
        d, loi = luat_excel.doc(tep(sua))
        self.assertEqual(loi, [])
        self.assertEqual((d["muc"]["nhan-ho-so"], d["muc"]["van-hanh"]["bo_sung_lan"], d["muc"]["van-hanh"]["ai_doc_anh"], d["moc"][0]["ngay"]),
                         ({"gio_nop": "17:00", "mui_gio": "+08:00", "moc_nop": "Hạn nộp"}, 2, False, "2027-03-31"))

    def test_dieu_kien_may_khong_kiem_duoc_thi_nhac_nguoi(self):
        kq = luat_excel.tai_len("a.xlsx", tep(lambda wb: wb["Điều kiện"].append(["Đã đăng ký kinh doanh", "Có", "Có giấy đăng ký kinh doanh", "Điều 6"])))
        self.assertEqual(kq["loi"], [])
        self.assertTrue(any("người tự kiểm" in x for x in kq["luu_y"]))
        self.assertIn("Có giấy đăng ký kinh doanh", [x["ten"] for n in kq["nhom"] for x in n["dong"]])

    def test_bo_trong_cot_bang_chung_thi_may_tu_xep_du(self):
        def sua(wb):
            for i in range(2, 7):
                wb["Tiêu chí"][f"E{i}"] = None
        d, loi = luat_excel.doc(tep(sua))
        xep = {t["ten"]: x["truong"] for t, x in zip(d["tieu_chi"], d["muc"]["tieu-chi"])}
        self.assertEqual((loi, xep["Kinh phí hợp lý"][:2], xep["Đúng vấn đề của trường"], xep["Đội ngũ"][:1]), ([], ["total_budget", "budget"], ["pain_points"], ["so_thanh_vien"]))
        self.assertEqual(luat_excel.tai_len("a.xlsx", tep(sua))["loi"], [])

    def test_tep_khong_phai_excel(self):
        for ten, nd in (("a.xlsx", b"x"), ("a.pdf", b"%PDF"), ("a.json", b"{")):
            with self.assertRaises(LoiSo, msg=ten):
                luat_excel.tai_len(ten, nd)


class TaiLen(Nen):
    def test_xem_truoc_thi_chua_luu_gi(self):
        kq = luat_excel.tai_len("a.xlsx", tep())
        self.assertEqual((kq["loi"], kq["ma"], kq["ten"]), ([], "quy-truong-toi", "Quỹ sáng kiến trường học (chương trình mẫu)"))
        self.assertEqual(list((self.tm / "chuong-trinh").glob("*")), [])
        self.assertEqual(vong_mo.dang_mo(), {"chuong_trinh": "hk-agents", "so": "demo"})

    def test_mo_vong_moi_roi_quay_lai_vong_cu(self):
        self.assertEqual(luat_excel.tai_len("a.xlsx", tep(), mo=True)["loi"], [])
        self.assertEqual(vong_mo.dang_mo(), {"chuong_trinh": "quy-truong-toi", "so": "quy-truong-toi"})
        self.assertEqual(so_luat.gom("quy-truong-toi")["ten"], "Quỹ sáng kiến trường học (chương trình mẫu)")
        self.assertEqual([v["so"] for v in luat_excel.cac_vong()], ["demo", "quy-truong-toi"])
        luat_excel.doi_vong("demo")
        self.assertEqual((vong_mo.dang_mo()["so"], [v["so"] for v in luat_excel.cac_vong()]), ("demo", ["demo", "quy-truong-toi"]))
        with mock.patch.dict(os.environ, {"MEDAKA_TEN_SO": "vong-2"}):
            self.assertEqual(vong_mo.dang_mo()["so"], "vong-2", "đã về vòng ghi trong .env thì sửa .env vẫn có tác dụng")
        with self.assertRaises(LoiSo):
            luat_excel.doi_vong("../ngoai")

    def test_ma_da_dung_thi_khong_ghi_de(self):
        for ma in ("hk-agents", "sample-fund", "demo-2", "cuhk"):
            self.assertIn("đã dùng rồi", luat_excel.tai_len("a.xlsx", tep(ma=ma), mo=True)["loi"][0], ma)
        self.assertFalse(vong_mo.TEP.exists())
        luat_excel.tai_len("a.xlsx", tep(), mo=True)
        self.assertEqual(luat_excel.tai_len("a.xlsx", tep(), mo=True)["loi"], [], "vòng chưa có hồ sơ nào thì tải lại để sửa được")
        with mock.patch.object(luat_excel, "_so_ho_so", lambda so: 3):
            self.assertIn("quy-truong-toi-2", luat_excel.tai_len("a.xlsx", tep(), mo=True)["loi"][0])

    def test_con_loi_thi_khong_mo(self):
        kq = luat_excel.tai_len("a.xlsx", tep(lambda wb: wb["Tiêu chí"].__setitem__("B2", 40)), mo=True)
        self.assertIn("không phải 100", kq["loi"][0])
        self.assertFalse(vong_mo.TEP.exists() or list((self.tm / "chuong-trinh").glob("*")))

    def test_json_cung_tai_len_duoc(self):
        d = {**json.loads((chuong_trinh.RIENG / "sample-fund.json").read_text(encoding="utf-8")), "id": "quy-b"}
        self.assertEqual(luat_excel.tai_len("quy-b.json", json.dumps(d, ensure_ascii=False).encode(), mo=True)["loi"], [])
        self.assertEqual(vong_mo.dang_mo()["so"], "quy-b")

    def test_tep_chon_vong_hong_thi_ve_env(self):
        for x in ("", "[]", '{"dang": 1, "cac": []}', '{"dang": {"so": "a"}, "cac": []}'):
            vong_mo.TEP.write_text(x, encoding="utf-8")
            self.assertEqual(vong_mo.dang_mo(), {"chuong_trinh": "hk-agents", "so": "demo"}, x)

    def test_sao_luu_khoi_phuc_mang_theo_bo_luat(self):
        luat_excel.tai_len("a.xlsx", tep(), mo=True)
        SoTheoDoi(self.tm / "quy-truong-toi")
        shutil.copytree(self.tm, self.tm.parent / f"{self.tm.name}-luu")
        self.addCleanup(shutil.rmtree, self.tm.parent / f"{self.tm.name}-luu", True)
        may_moi = self.tm / "may-moi"
        self.assertEqual(khoi_phuc.khoi_phuc(self.tm.parent / f"{self.tm.name}-luu", may_moi, "0115"), [("quy-truong-toi", None)])
        with mock.patch.object(vong_mo, "TEP", may_moi / "dang-mo.json"), mock.patch.object(chuong_trinh, "TAI_LEN", may_moi / "chuong-trinh"):
            self.assertEqual((vong_mo.dang_mo()["so"], so_luat.gom("quy-truong-toi")["ten"]), ("quy-truong-toi", "Quỹ sáng kiến trường học (chương trình mẫu)"))

    def test_duong_api(self):
        c = TestClient(may_chu.tao_app(self.tm / "vong"))
        self.assertEqual(openpyxl.load_workbook(io.BytesIO(c.get("/mau-bo-luat.xlsx").content)).sheetnames[0], "Thông tin")
        yc = {"ten": "a.xlsx", "b64": base64.b64encode(tep()).decode()}
        self.assertEqual({k: v for k, v in c.post("/api/bo-luat", json=yc).json().items() if k in ("loi", "da_mo", "tu_mo_lai")}, {"loi": [], "da_mo": False, "tu_mo_lai": False})
        self.assertTrue(c.post("/api/bo-luat", json={**yc, "mo": True}).json()["da_mo"])
        self.assertEqual({v["so"]: v["so_ho_so"] for v in c.get("/api/cac-vong").json()["cac"]}, {"demo": 0, "quy-truong-toi": 0})
        self.assertEqual(c.post("/api/doi-vong", json={"so": "khong-co"}).status_code, 409)


class MoLaiThat(unittest.TestCase):
    """Chạy đúng chương trình người dùng mở: tải luật, máy chủ tự mở lại, duyệt, thí sinh nộp, hồ sơ tự vào sổ."""

    def cho(self, viec, giay=60):
        het = time.time() + giay
        while time.time() < het:
            try:
                if ra := viec():
                    return ra
            except (requests.RequestException, ValueError, KeyError):
                pass
            time.sleep(0.2)
        self.fail("đợi quá lâu")

    def test_tu_dau_toi_cuoi(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        cong, nop = may_chu.cong_trong(18020), may_chu.cong_trong(18060)
        p = subprocess.Popen([sys.executable, "-W", "ignore", "-c", "import sys; sys.path[:0] = sys.argv[1:3]; import isolate_env as moi_truong, runpy, app as may_chu; sys.argv = ['x']; runpy.run_path(may_chu.__file__, run_name='__main__')",
                              str(duong_dan.GOC / "test"), str(duong_dan.MAY_CHU)], env={**os.environ, "MEDAKA_DU_LIEU": t.name, "MEDAKA_CONG": str(cong), "MEDAKA_CONG_NOP": str(nop), "GEMINI_API_KEY": ""},
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        g = f"http://127.0.0.1:{cong}"

        def tat():
            if sys.platform == "win32":   # máy chủ mới là tiến trình con của máy chủ cũ
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.kill()
            p.wait(10)
        self.addCleanup(tat)
        self.assertEqual(self.cho(lambda: requests.get(g + "/api/may", timeout=2).json())["chuong_trinh"], "hk-agents")
        kq = requests.post(g + "/api/bo-luat", json={"ten": "a.xlsx", "b64": base64.b64encode(tep()).decode(), "mo": True}, timeout=20).json()
        self.assertEqual((kq["loi"], kq["tu_mo_lai"]), ([], True))
        self.assertFalse(self.cho(lambda: (m := requests.get(g + "/api/may", timeout=2).json())["chuong_trinh"] == "quy-truong-toi" and m)["co_khoa"], "máy chủ mở lại trong bài thử không được đọc khóa AI thật trong .env")
        cong_nop = self.cho(lambda: requests.get(g + "/api/tiep-nhan", timeout=2).json()["cong_nop"])
        self.assertEqual(cong_nop, f"http://127.0.0.1:{nop}", "đổi vòng thì link trang nộp vẫn như cũ")
        self.assertFalse(self.cho(lambda: requests.get(cong_nop + "/vong", timeout=2).json())["mo"])
        bam = requests.get(g + "/api/luat", timeout=5).json()["bam"]
        self.assertEqual(requests.post(g + "/api/duyet-luat", json={"bam": bam, "nguoi": "An"}, timeout=5).status_code, 200)
        v = requests.get(cong_nop + "/vong", timeout=5).json()
        self.assertEqual((v["mo"], v["han"]), (True, "2027-03-31T23:59+07:00"))
        r = requests.post(cong_nop + "/nop", data={"email": "doi@vi-du.example", "dong_y": "1"}, files=[("tep", ("a.pdf", PDF))], timeout=20).json()
        m = self.cho(lambda: next((m for m in requests.get(g + "/api/tiep-nhan", timeout=5).json()["muc"] if m["tinh_trang"] == "da_vao_so"), None))
        self.assertEqual((m["ho_so"], m["xep"]), (r["ma"], "dung_han" if datetime.now().year < 2027 or datetime.now() < datetime(2027, 3, 31) else "tre_han"))


if __name__ == "__main__":
    unittest.main()
