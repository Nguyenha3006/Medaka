"""Chạy: python -m unittest test_packaging. Phần đóng gói: chương trình tự thêm, máy chưa có khóa AI, sổ demo, đổi slide, nộp hồ sơ trên màn hình."""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import ai_doc  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import slides_to_pdf as doi_slide  # noqa: E402
import call_ai as goi_ai  # noqa: E402
import restore as khoi_phuc  # noqa: E402
import app as may_chu  # noqa: E402
import intake as nhan  # noqa: E402
import source_pages as trang_goc  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from build_sample_pack import quyet_dat  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.util import Pt  # noqa: E402


def tam(tc):
    t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    tc.addCleanup(t.cleanup)
    return Path(t.name)


class ChuongTrinh(unittest.TestCase):
    def thu(self, sua):
        """Chép chương trình mẫu ra thành thu-moi, sửa rồi kiểm, đúng như người dùng làm theo README."""
        d = json.loads((chuong_trinh.RIENG / "sample-fund.json").read_text(encoding="utf-8"))
        d["id"] = "thu-moi"
        sua(d)
        t = tam(self)
        (t / "thu-moi.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(chuong_trinh, "RIENG", t):
            return chuong_trinh.kiem_tep("thu-moi")

    def test_moi_chuong_trinh_trong_thu_muc_deu_dung_duoc(self):
        for ma in [*chuong_trinh.cac_rieng(), "hk-agents"]:
            self.assertEqual(chuong_trinh.kiem_tep(ma), [], ma)

    def test_chep_mau_sua_sai_thi_noi_ro_sai_cho_nao(self):
        self.assertEqual(self.thu(lambda d: d.update(ten="Quỹ khác")), [])
        for sua, chu in ((lambda d: d["tieu_chi"][0].update(diem=30), "không phải 100"), (lambda d: d["muc"].pop("cham-diem"), "cham-diem"), (lambda d: d["muc"]["van-hanh"].pop("bo_sung_ngay"), "bo_sung_ngay"),
                         (lambda d: d["muc"]["tieu-chi"].pop(), "4 dòng"), (lambda d: d["muc"]["tieu-chi"][0]["truong"].append("la"), "không biết: la"), (lambda d: d["dieu_kien"][0].pop("nguon"), "thiếu nguồn"),
                         (lambda d: d.update(cai_dat={"tu_dong_loai": {"gia_tri": True, "nguon": "x"}}), "đã khóa ở tầng nền")):
            self.assertIn(chu, " ".join(self.thu(sua)))

    def test_ba_cho_truoc_day_lot_qua(self):
        dk, moc = (lambda **x: lambda d: d["dieu_kien"][0].update(x)), (lambda x: lambda d: d["moc"][0].update(ngay=x))
        for sua, chu in ((lambda d: d.pop("ke_thua"), '"ke_thua": "nen"'), (lambda d: d.update(ke_thua=""), '"ke_thua": "nen"'), (lambda d: d.update(ke_thua="nền"), "Không có chương trình nền"),
                         (dk(so_sanh="=<"), "“=<”"), (dk(so_sanh="≤"), "“≤”"), (dk(so_sanh=""), "thiếu so_sanh"), (dk(gia_tri="4"), "ngoặc kép"), (dk(gia_tri=True), "ngoặc kép"), (dk(gia_tri=3), "hai chỗ phải khớp"),
                         (lambda d: d["dieu_kien"][1].update(gia_tri="true"), "true hoặc false"), (lambda d: d["dieu_kien"][0].update(tru_khi={"truong": "x", "so_sanh": "=>", "gia_tri": 1}), "“=>”"),
                         (moc("31/3/2027"), "“31/3/2027”"), (moc("2027-3-31"), "“2027-3-31”"), (moc("2027-02-30"), "“2027-02-30”"), (moc(""), "năm-tháng-ngày"), (lambda d: d["moc"][0].pop("nguon"), "Mốc “Hạn nộp” thiếu nguồn")):
            ra = self.thu(sua)
            self.assertEqual(len(ra), 1, (chu, ra))
            self.assertIn(chu, ra[0])

    def test_go_sai_ten_muc_thi_khong_am_tham_mat_luat(self):
        """Trước đây gõ dieukien thay cho dieu_kien thì mất cả hai điều kiện mà lệnh kiểm vẫn nói dùng được."""
        doi = lambda a, b: lambda d: d.update({b: d.pop(a)})  # noqa: E731
        for sua, chu in ((doi("dieu_kien", "dieukien"), "Có phải bạn định viết “dieu_kien”"), (doi("phan_bat_buoc", "phan_batbuoc"), "“phan_bat_buoc”"), (doi("moc", "mocs"), "“moc”"), (doi("slide_khac", "slidekhac"), "“slide_khac”"),
                         (lambda d: d["phan_bat_buoc"][0].update(cachgoi=[]), "“cachgoi”"), (lambda d: d["dieu_kien"][0].update(tru_khii={}), "“tru_khii”"), (lambda d: d.update(id="ten-khac"), "id ghi “ten-khac”"),
                         (lambda d: d["tieu_chi"][0].update(diem="25"), "“Đúng vấn đề của trường” có diem là “25”"), (lambda d: d["tieu_chi"][0].pop("nguon"), "Tiêu chí “Đúng vấn đề của trường” thiếu nguồn"),
                         (lambda d: d["muc"]["van-hanh"].update(bo_sung_ngay="7"), "bo_sung_ngay cần là một số"), (lambda d: d["muc"]["cham-diem"].update(cach_gop="trung vị"), "chỉ gộp bằng"),
                         (lambda d: d.update(moc={}), "ngoặc vuông"), (lambda d: d["phan_bat_buoc"][0].update(cach_goi="Vấn đề"), "cach_goi phải nằm")):
            ra = self.thu(sua)
            self.assertEqual(len(ra), 1, (chu, ra))
            self.assertIn(chu, ra[0])

    def test_noi_het_cac_cho_sai_trong_mot_luot(self):
        def sua(d):
            d["tieu_chi"][1].pop("nguon")
            d["tieu_chi"][0]["diem"] = 30
            d["moc"][0]["ngay"] = "31/3"
            d["mocs"] = d["nhan_vide"] = []
        self.assertEqual(len(self.thu(sua)), 3)   # chỗ làm máy dừng thì kể trước, hết chỗ đó mới tới tên gõ sai

    def test_tep_luu_kem_bom_van_doc_duoc(self):
        t = tam(self)
        (t / "bom.json").write_text((chuong_trinh.RIENG / "sample-fund.json").read_text(encoding="utf-8").replace('"sample-fund"', '"bom"'), encoding="utf-8-sig")
        with mock.patch.object(chuong_trinh, "RIENG", t):
            self.assertEqual(chuong_trinh.kiem_tep("bom"), [])

    def test_dieu_kien_may_khong_tu_kiem_duoc_thi_nhac_truoc(self):
        d = json.loads((chuong_trinh.RIENG / "sample-fund.json").read_text(encoding="utf-8"))
        d["id"], d["dieu_kien"][0]["truong"] = "nhac", "so_nguoi_thanh_vien"
        t = tam(self)
        (t / "nhac.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(chuong_trinh, "RIENG", t):
            self.assertEqual(chuong_trinh.kiem_tep("nhac"), [])
            self.assertIn("“so_thanh_vien”", chuong_trinh.luu_y("nhac")[0])

    def test_tep_dang_soan_do_khong_lam_hong_chuong_trinh_dang_chay(self):
        t = tam(self)
        shutil.copy(chuong_trinh.RIENG / "sample-fund.json", t)
        (t / "dang-soan.json").write_text('{"id": "dang-soan",', encoding="utf-8")
        with mock.patch.object(chuong_trinh, "RIENG", t):
            self.assertEqual(chuong_trinh.kiem_tep("sample-fund"), [])
            self.assertIn("sai cú pháp", chuong_trinh.kiem_tep("dang-soan")[0])

    def test_viet_dung_thi_khong_bao_nham(self):
        dk = lambda **x: lambda d: d["dieu_kien"][0].update(x)  # noqa: E731
        for sua in (dk(gia_tri=3, noi_dung="Đội tối đa 3 người"), dk(gia_tri=3, noi_dung="Đội tối đa ba người"), dk(so_sanh="<", gia_tri=5), dk(so_sanh=">=", gia_tri=2, noi_dung="Đội từ 2 đến 4 người"),
                    lambda d: d.update(moc=[]), lambda d: d.update(dieu_kien=[]), lambda d: d["dieu_kien"].append({"id": "tuoi", "truong": "tuoi", "so_sanh": "<=", "gia_tri": 18, "noi_dung": "Dưới 19 tuổi", "nguon": "x"})):
            self.assertEqual(self.thu(sua), [])

    def test_ma_la_hoac_sai_cu_phap(self):
        self.assertIn("Không có chương trình khong-co", chuong_trinh.kiem_tep("khong-co")[0])
        t = tam(self)
        (t / "hong.json").write_text('{"id": "hong",}', encoding="utf-8")
        with mock.patch.object(chuong_trinh, "RIENG", t):
            self.assertIn("sai cú pháp ở dòng 1", chuong_trinh.kiem_tep("hong")[0])

    def test_di_tron_quy_trinh_voi_chuong_trinh_tu_them(self):
        """Mã khác hk-agents, năm tiêu chí, hai giám khảo: chạy ở tiến trình riêng vì chương trình chọn lúc khởi động."""
        kich_ban = r'''
import sys; sys.path.insert(0, sys.argv[1] + "/test")
import isolate_env as moi_truong
import paths as duong_dan, call_ai as goi_ai, intake as nhan, build_sample_scores as tao_diem_thu, build_sample_judges as tao_giam_khao
from ai_doc import LoiAI
from build_sample_pack import quyet_dat
from tracking_ledger import SoTheoDoi
def khong(*a, **k): raise LoiAI("tắt")
so = SoTheoDoi(sys.argv[2])
l = so.luat(); assert l["khuon"] == "sample-fund", l["khuon"]
so.duyet_luat(l["bam"], "Chi")
tep = [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / "B04").iterdir())]
n = nhan.ho_so(so, "B04", tep); assert n["khuon"] == "sample-fund", n
nhan.ca_ba(so, "B04", 1, n["khuon"], khong, khong)
quyet_dat(so, "B04")
b = so.bo("B04"); assert "Kinh phí hợp lý" in b["ban"]["bo_tai_lieu"]
so.duyet_bo("B04", 1, b["bam"], "Chi")
tao_giam_khao.giao_thu(so, "B04", "Chi")
so.nap_bang("t.xlsx", tao_diem_thu.tao({"B04": tao_diem_thu.phieu("B04")}), "Chi", True)
d = so.diem("B04"); assert d["ket_qua"], d["loi"]
assert len(d["ket_qua"]["tieu_chi"]) == 5
so.ghi_hoi_dong("B04", 1, "duoc_chon", "Chủ tịch", "thử", "Chi")
ma6 = "B05"; nhan.ho_so(so, ma6, [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / ma6).iterdir())]); nhan.ca_ba(so, ma6, 1, n["khuon"], khong, khong)
for m in ("B04", ma6):   # quỹ này cho tối đa 4 người: cảnh báo và thư phải nói 4, không nói 5 của cuộc thi khác
    x = next(x for x in so.ho_so(m)["canh_bao"] if x["ten"] == "Số thành viên so với thể lệ")
    for c in ("tom_tat", "sua", "hoi"): assert "Thể lệ: Đội không quá 4 người." in x[c] and "5 người" not in x[c].replace("ghi 5 người", ""), x[c]
print("XONG", d["ket_qua"]["tong"])
'''
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", kich_ban, str(duong_dan.GOC), str(tam(self) / "so")], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "MEDAKA_CHUONG_TRINH": "sample-fund", "PYTHONIOENCODING": "utf-8"}, timeout=100)
        self.assertIn("XONG", r.stdout, r.stderr[-1500:])


    def test_tep_hong_giua_vong_thi_noi_ro_ho_so_con_nguyen(self):
        """Trước đây màn hình chỉ nói "Máy chủ báo lỗi (500)" và thanh bên hiện "Hồ sơ 0"."""
        t, d = tam(self), tam(self)
        p = t / "sample-fund.json"
        shutil.copy(chuong_trinh.RIENG / "sample-fund.json", p)
        kich_ban = r'''
import sys; sys.path.insert(0, sys.argv[1] + "/test")
import isolate_env as moi_truong
import paths as duong_dan, programmes as chuong_trinh, app as may_chu
from pathlib import Path
from fastapi.testclient import TestClient
chuong_trinh.RIENG = Path(sys.argv[2]); p = chuong_trinh.RIENG / "sample-fund.json"; cu = p.read_text(encoding="utf-8")
c = TestClient(may_chu.tao_app(may_chu.chuan_bi("x")), raise_server_exceptions=False)
def duyet(): return c.post("/api/duyet-luat", json={"bam": c.get("/api/luat").json()["bam"], "nguoi": "Chi"})
p.write_text(cu.replace('"dieu_kien"', '"dieukien"'), encoding="utf-8")
l = c.get("/api/luat").json(); assert "dieu_kien" in l["loi_tep"][0], l["loi_tep"]
r = duyet(); assert r.status_code == 409 and "chưa duyệt được" in r.json()["detail"], r.text
p.write_text(cu, encoding="utf-8"); assert duyet().status_code == 200
import base64
tep = [{"ten": f.name, "b64": base64.b64encode(f.read_bytes()).decode()} for f in sorted((duong_dan.HO_SO_MAU / "B02").iterdir())]
assert c.post("/api/nop-ho-so", json={"ma": "C01", "tep": tep}).status_code == 200
tat_ca = ("/api/ho-so", "/api/tong", "/api/luat", "/api/ho-so/C01")
for hong, cac in ((cu.replace(",", "", 1), tat_ca), ("[]", tat_ca), (cu.replace('"diem": 25', '"diem": "25"'), ("/api/luat",))):
    p.write_text(hong, encoding="utf-8")
    for d in cac:
        r = c.get(d); assert r.status_code == 409 and "vẫn còn nguyên" in r.json()["detail"], (d, r.status_code, r.text[:200])
    try: may_chu.chuan_bi("x"); raise AssertionError("mở được với tệp hỏng")
    except SystemExit as e: assert "vẫn còn nguyên" in str(e), e
p.write_text(cu, encoding="utf-8"); assert len(c.get("/api/ho-so").json()) == 1
print("XONG")
'''
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", kich_ban, str(duong_dan.GOC), str(t)], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "MEDAKA_CHUONG_TRINH": "sample-fund", "MEDAKA_DU_LIEU": str(d), "PYTHONIOENCODING": "utf-8"}, timeout=100)
        self.assertIn("XONG", r.stdout, r.stderr[-1500:])


class MoiTruong(unittest.TestCase):
    def test_bo_thu_khong_doc_env_va_khong_ra_mang(self):
        self.assertEqual(ai_doc.doc_env(), {})
        self.assertFalse(goi_ai.co_khoa())
        with self.assertRaisesRegex(AssertionError, "không được gọi ra mạng"):
            requests.post("https://generativelanguage.googleapis.com/")


class KhongCoKhoa(unittest.TestCase):
    def setUp(self):
        for m in (mock.patch.object(goi_ai, "doc_env", lambda: {}), mock.patch.object(requests, "post", side_effect=AssertionError("đã gọi ra mạng"))):
            m.start()
            self.addCleanup(m.stop)

    def test_dung_cau_da_luu_khi_giong_het_con_lai_thi_noi_thang(self):
        kho = {"mo_hinh": "m-luu", "tra_loi": {goi_ai.dau_van("dặn", "nội dung", {"a": 1}): {"ket_qua": ["x"]}}}
        with mock.patch.object(goi_ai, "_da_luu", lambda: kho):
            kq = goi_ai.goi_gemini("dặn", "nội dung", {"a": 1})
            self.assertEqual(kq, {"ket_qua": ["x"]})
            kq["ket_qua"].append("y")
            self.assertEqual(goi_ai.goi_gemini("dặn", "nội dung", {"a": 1}), {"ket_qua": ["x"]})
            self.assertEqual(goi_ai.nhan("viet_thu"), "m-luu, câu trả lời đã lưu")
            with self.assertRaisesRegex(LoiAI, "chưa có khóa AI"):
                goi_ai.goi_gemini("dặn", "nội dung khác", {"a": 1})

    def test_mo_hinh_tung_viec_lay_tu_cau_hinh(self):
        p = tam(self) / "ai-models.json"
        p.write_text('{"doc_ho_so": "gemini-a", "viet_thu": ""}', encoding="utf-8")
        with mock.patch.object(goi_ai, "CAU_HINH", p), mock.patch.object(goi_ai, "doc_env", lambda: {"GEMINI_API_KEY": "k", "MEDAKA_MO_HINH": "gemini-b"}):
            self.assertEqual((goi_ai.mo_hinh("doc_ho_so"), goi_ai.mo_hinh("viet_thu"), goi_ai.nhan("doc_ho_so")), ("gemini-a", "gemini-b", "gemini-a"))
            thay = []
            with mock.patch.object(ai_doc, "goi_gemini", lambda *a: thay.append(a[3])):
                goi_ai.cho_viec(goi_ai.goi_gemini, "doc_ho_so")("d", "n", {})
            self.assertEqual(thay, ["gemini-a"])
        self.assertEqual(set(json.loads(goi_ai.CAU_HINH.read_text(encoding="utf-8"))) - {"ghi_chu", *goi_ai.NOI}, set(goi_ai.VIEC))

    def test_ho_so_moi_van_duoc_may_kiem_va_noi_ro_ai_chua_doc(self):
        t = tam(self) / "so"
        c = TestClient(may_chu.tao_app(t))
        may = c.get("/api/may").json()
        self.assertEqual((may["co_khoa"], may["so"]), (False, "so"))
        tep = [{"ten": p.name, "b64": base64.b64encode(p.read_bytes()).decode()} for p in sorted((duong_dan.HO_SO_MAU / "B04").iterdir())]
        tep[1]["b64"] = tep[0]["b64"] if tep[1]["ten"].endswith(".pptx") else tep[1]["b64"]
        r = c.post("/api/nop-ho-so", json={"ma": "MOI-1", "tep": tep})
        self.assertIn("Bộ luật chưa được duyệt", r.json()["detail"])
        l = c.get("/api/luat").json()
        self.assertEqual(c.post("/api/duyet-luat", json={"bam": l["bam"], "nguoi": "Chi"}).status_code, 200)
        self.assertIn("Medaka nhận .pdf, .pptx", c.post("/api/nop-ho-so", json={"ma": "X", "tep": [{"ten": "a.exe", "b64": ""}]}).json()["detail"])
        with mock.patch.object(goi_ai, "_da_luu", lambda: {"mo_hinh": "m", "tra_loi": {}}):
            r = c.post("/api/nop-ho-so", json={"ma": "MOI-1", "tep": tep}).json()
        self.assertIn("chưa có khóa AI", r["ai"])
        nguoi = lambda h: next(x for x in h["canh_bao"] if x["ten"] == "Số thành viên so với thể lệ")  # noqa: E731
        b02 = [{"ten": p.name, "b64": base64.b64encode(p.read_bytes()).decode()} for p in sorted((duong_dan.HO_SO_MAU / "B02").iterdir())]
        with mock.patch.object(goi_ai, "_da_luu", lambda: {"mo_hinh": "m", "tra_loi": {}}):
            c.post("/api/nop-ho-so", json={"ma": "MOI-2", "tep": b02})
        x = nguoi(c.get("/api/ho-so/MOI-2").json())   # tệp ghi rõ 6 người: máy không được nói là chưa tệp nào nêu
        self.assertIn("thuyet-minh.pdf trang 2 viết “Nhóm có 6 thành viên", x["tom_tat"])
        self.assertEqual([(n["tep"], n["trang"], n["co_anh"], bool(n["to_sang"])) for n in x["nguon"]], [("thuyet-minh.pdf", 2, True, True)])
        self.assertNotIn("goi_y", x)
        h = c.get("/api/ho-so/MOI-1").json()
        self.assertEqual(h["phien_ban"], 1)
        self.assertTrue(h["tep"])


    def test_ho_so_mau_dung_cau_ai_da_luu(self):
        """Hỏng ở đây là lời dặn, mô hình đọc hay hồ sơ mẫu đã đổi: chạy lại python mau/save_ai_answers.py (cần khóa Gemini)."""
        t = tam(self) / "so"
        may_chu.dung_demo(t)
        so = SoTheoDoi(t)
        so.duyet_luat(so.luat()["bam"], "Chi")
        for ma in ("B01", "B02", "B03", "B04", "B05"):
            with self.subTest(ma):
                moi = "MOI-" + ma
                nhan.ho_so(so, moi, [(p.name, p.read_bytes()) for p in sorted((duong_dan.HO_SO_MAU / ma).iterdir())])
                self.assertIsNone(nhan.ca_ba(so, moi, 1)["loi"])
                lan, _ = so.doc_bang_chung(moi, 1)
                self.assertIsNone(lan["loi"])
                self.assertIn("câu trả lời đã lưu", lan["mo_hinh"])
                quyet_dat(so, ma)
                so.viet_tom_tat(ma, "Chi")
                n = so.bo(ma)["tom_tat"]
                self.assertIn("câu trả lời đã lưu", n["mo_hinh"])
                self.assertGreaterEqual(len(n["ket_qua"]["cau"]), 3)


class SoDemo(unittest.TestCase):
    def test_mo_lai_dung_so_cu_va_so_that_thi_trong(self):
        with mock.patch.object(duong_dan, "DU_LIEU", tam(self)):
            d = may_chu.chuan_bi("demo")
            c = TestClient(may_chu.tao_app(d))
            self.assertEqual(len(c.get("/api/ho-so").json()), 5)
            b = c.get("/api/ho-so/B04").json()["canh_bao"][0]
            self.assertEqual(c.post("/api/danh-gia", json={"ho_so": "B04", "phien_ban": 1, "canh_bao": b["id"], "ket_qua": "hoi_doi", "nguoi": "Chi"}).status_code, 200)
            lai = TestClient(may_chu.tao_app(may_chu.chuan_bi("demo")))
            self.assertTrue(next(x for x in lai.get("/api/ho-so/B04").json()["canh_bao"] if x["id"] == b["id"])["danh_gia"])
            self.assertEqual(TestClient(may_chu.tao_app(may_chu.chuan_bi("vong-1"))).get("/api/ho-so").json(), [])
            with self.assertRaises(SystemExit):
                may_chu.chuan_bi("../ngoai")
            with mock.patch.object(chuong_trinh, "DANG_CHAY", "khong-co"), self.assertRaisesRegex(SystemExit, "Không có chương trình khong-co"):
                may_chu.chuan_bi("vong-1")
            with mock.patch.object(chuong_trinh, "DANG_CHAY", "sample-fund"):
                self.assertEqual(may_chu.ten_so(), "sample-fund")
                with self.assertRaisesRegex(SystemExit, "hồ sơ mẫu của chương trình hk-agents"):
                    may_chu.chuan_bi("demo")


class KhoiPhuc(unittest.TestCase):
    def test_khoi_phuc_giu_lai_so_dang_co(self):
        t = tam(self)
        with mock.patch.object(duong_dan, "DU_LIEU", t / "du-lieu"):
            so = may_chu.chuan_bi("demo")
            shutil.copytree(t / "du-lieu", t / "sao-luu")
            c = TestClient(may_chu.tao_app(so))
            b = c.get("/api/ho-so/B04").json()["canh_bao"][0]
            c.post("/api/danh-gia", json={"ho_so": "B04", "phien_ban": 1, "canh_bao": b["id"], "ket_qua": "hoi_doi", "nguoi": "Chi"})
            xem = lambda ten: TestClient(may_chu.tao_app(may_chu.chuan_bi(ten))).get("/api/ho-so/B04").json()["da_xem"]  # noqa: E731
            self.assertEqual(khoi_phuc.khoi_phuc(t / "sao-luu", luc="0115-0930"), [("demo", "demo-truoc-0115-0930")])
            self.assertEqual((xem("demo"), xem("demo-truoc-0115-0930")), (0, 1))
            next((t / "sao-luu" / "demo" / "tep").iterdir()).unlink()
            with self.assertRaisesRegex(SystemExit, "chưa khôi phục gì. demo: thiếu 1 tệp gốc"):
                khoi_phuc.khoi_phuc(t / "sao-luu")
            for sai in (t / "khong-co", t / "sao-luu" / "demo", t / "du-lieu"):
                with self.assertRaises(SystemExit):
                    khoi_phuc.khoi_phuc(sai)


class Docker(unittest.TestCase):
    def test_moi_dong_trong_env_mau_deu_vao_duoc_docker(self):
        mau = re.findall(r"^([A-Z_]+)=", (duong_dan.GOC / ".env.example").read_text(encoding="utf-8"), re.M)
        self.assertIn("MEDAKA_THU_MAY", mau)
        self.assertEqual(len(mau), len(set(mau)))
        self.assertIn(r"RUN sed -nE 's/^([A-Z_]+)=.*/\1=${\1}/p' .env.example > .env", (duong_dan.GOC / "Dockerfile").read_text(encoding="utf-8"), "thiếu thì người dùng Docker điền .env mà không có tác dụng")
        self.assertIn("!.env.example", (duong_dan.GOC / ".dockerignore").read_text(encoding="utf-8").split())
        self.assertNotIn("!.env", (duong_dan.GOC / ".dockerignore").read_text(encoding="utf-8").split())   # khóa thật không được nằm trong ảnh


class ChuaMoDuoc(unittest.TestCase):
    def test_docker_noi_ly_do_tren_trinh_duyet(self):
        c = TestClient(may_chu.bao_chua_mo_duoc("Tên sổ <b> sai"))
        self.assertEqual(c.get("/api/may").status_code, 200)
        r = c.get("/mo-vong")
        self.assertEqual(r.status_code, 503)
        self.assertIn("Tên sổ &lt;b&gt; sai", r.text)

    def test_dia_chi_theo_cong_ngoai_may(self):
        with mock.patch.dict(os.environ, {"MEDAKA_CONG_NGOAI": "8030"}):
            self.assertEqual(may_chu.dia_chi_mo(8020), "http://127.0.0.1:8030")


class DoiSlide(unittest.TestCase):
    def setUp(self):
        self.so = tam(self) / "so"
        may_chu.dung_demo(self.so)
        shutil.rmtree(self.so / "slide-pdf")

    def test_khong_co_libreoffice_thi_noi_ro_va_van_xem_duoc_chu(self):
        with mock.patch.object(doi_slide, "libreoffice", lambda: None):
            xong, hong = doi_slide.doi(self.so)
            self.assertEqual((xong, set(hong.values())), (0, {doi_slide.CHUA_CO}))
            c = TestClient(may_chu.tao_app(self.so))
            t = next(t for t in c.get("/api/ho-so/B04").json()["tep"] if t["ten"].endswith(".pptx"))
            self.assertEqual((t["doi_slide"], t["so_trang"]), (doi_slide.CHUA_CO, None))
            self.assertEqual(t["so_trang_chu"], len(Presentation(self.so / "tep" / t["bam"]).slides))
            self.assertTrue(c.get(f"/api/chu/{t['bam']}/1").json())

    def test_pdf_khac_so_slide_hoac_hong_thi_khong_dung(self):
        mau = next((duong_dan.DEMO / "slide-pdf").iterdir())

        def gia(lenh, *_):
            d = Path(lenh[lenh.index("--outdir") + 1])
            import pypdfium2
            a, b = pypdfium2.PdfDocument(mau), pypdfium2.PdfDocument.new()
            b.import_pages(a, [0])
            b.save(d / "a.pdf")
        with mock.patch.object(doi_slide, "libreoffice", lambda: "lo"), mock.patch.object(doi_slide, "_chay_kin", gia):
            xong, hong = doi_slide.doi(self.so)
        self.assertEqual(xong, 0)
        self.assertTrue(all("nhưng PDF có 1 trang" in x for x in hong.values()))
        self.assertFalse((self.so / "slide-pdf").exists() and list((self.so / "slide-pdf").iterdir()))

    def test_qua_gio_hay_qua_bo_nho_thi_noi_ro(self):
        for loi, cau in ((doi_slide.QuaBoNho("x"), "cần hơn 2,5 GB bộ nhớ"), (doi_slide.subprocess.TimeoutExpired("lo", 180), "hơn 3 phút chưa xong"), (OSError(), "LibreOffice không mở được tệp")):
            with mock.patch.object(doi_slide, "libreoffice", lambda: "lo"), mock.patch.object(doi_slide, "_chay_kin", side_effect=loi):
                xong, hong = doi_slide.doi(self.so)
            self.assertEqual(xong, 0)
            self.assertTrue(hong and all(cau in x for x in hong.values()), hong)

    @unittest.skipUnless(doi_slide.libreoffice(), "máy này không có LibreOffice")
    def test_libreoffice_that_qua_tran_thi_bi_tat(self):
        with mock.patch.object(doi_slide, "TRAN", 30 << 20), self.assertRaises(doi_slide.QuaBoNho):
            doi_slide.doi_mot(doi_slide.libreoffice(), self.so / "tep" / doi_slide._chua_doi(self.so)[0], self.so.parent / "ra" / "a.pdf")

    @unittest.skipUnless(doi_slide.libreoffice(), "máy này không có LibreOffice")
    def test_doi_that_bang_libreoffice(self):
        self.assertEqual(doi_slide.doi(self.so), (5, {}))
        self.assertLessEqual({p.name for p in (self.so / "slide-pdf").iterdir()}, {p.name for p in (duong_dan.DEMO / "slide-pdf").iterdir()}, "bản demo có thêm slide của email mẫu HK018")

    @unittest.skipUnless(doi_slide.libreoffice(), "máy này không có LibreOffice")
    def test_may_co_du_phong_chu(self):
        """Thiếu phông thì ảnh slide mất hẳn chữ Hán hay biểu tượng, và không tô sáng được dòng đó."""
        dong = [("Cambria", "Cambria: thử nghiệm với 1.250 học sinh"), (None, "團隊共有 5 名成員，預算為 120,000 港元"), (None, "项目周期为 12 个月"), ("Segoe UI", "✅ Đạt ✓ ★ ưu tiên ▶ xem video 🚀")]
        p = Presentation()
        s = p.slides.add_slide(p.slide_layouts[6])
        for i, (phong, chu) in enumerate(dong):
            r = s.shapes.add_textbox(Pt(30), Pt(40 + 60 * i), Pt(660), Pt(40)).text_frame.paragraphs[0].add_run()
            r.text, r.font.name = chu, phong
        d = self.so.parent
        p.save(d / "a.pptx")
        doi_slide.doi_mot(doi_slide.libreoffice(), d / "a.pptx", d / "ra" / "a.pdf")
        if sys.platform == "win32":
            dong.pop()   # LibreOffice trên Windows vẽ chồng dòng có ✅ 🚀 lên nhau; bản Docker vẫn kiểm đủ bốn dòng
        for _, chu in dong:
            self.assertEqual(len(trang_goc.to_sang(str(d / "ra" / "a.pdf"), 1, chu)), 1, chu)


if __name__ == "__main__":
    unittest.main()
