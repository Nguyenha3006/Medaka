"""Chạy: python -m unittest test_orchestrator. Màn hình tổng và cả 7 nhánh nối nhau, dữ liệu giả lập, không gọi AI."""
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import run_full_cycle as chay_tron
import letters as thu
import progress as tong
from build_sample_pack import quyet_dat
from app import dung_demo, tao_app
from build_sample_judges import giao_thu


class Tong(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"
        dung_demo(self.td)
        self.so, self.c = tong.SoTheoDoi(self.td), TestClient(tao_app(self.td))

    def o(self, ma="B04"):
        x = next(x for x in self.c.get("/api/tong").json() if x["ho_so"] == ma)
        return x["buoc"], x["ai"]

    def test_moi_buoc_noi_dung_nguoi_can_lam(self):
        so, thay = self.so, []
        thay.append(self.o())
        quyet_dat(so, "B04")
        thay.append(self.o())
        so.duyet_bo("B04", 1, so.bo("B04")["bam"], "An")
        thay.append(self.o())
        giao_thu(so, "B04")
        thay.append(self.o())
        nap = lambda sua=None: so.nap_bang("x.xlsx", chay_tron.tao_diem_thu.tao({"B04": chay_tron.tao_diem_thu.DIEM["B04"]}, sua), "Chi", True)  # noqa: E731
        nap(lambda d, t: d.__setitem__("D3", None))
        thay.append(self.o())
        nap()
        thay.append(self.o())
        t = so.ghi_hoi_dong("B04", 1, "duoc_chon", "Chủ tịch thử", "thử", "Dung")
        thay.append(self.o())
        t = so.duyet_thu("B04", t["hoi_dong"]["id"], t["thu"]["may"], t["thu"]["may"], "Dung", da_doc=thu.cac_cau(t["thu"]["may"]))
        thay.append(self.o())
        so.sua_viec(t["viec"][0]["id"], "Dung", nguoi_phu_trach="Hà", xong=True)
        thay.append(self.o())
        so.nap_theo_doi("B04", list(chay_tron.tao_du_lieu.tao("B04").items()), "Dung", "2027-09-15", True)
        self.assertEqual(thay, [("xem_loi", "Người xem lỗi"), ("chuan_bi", "Ban tổ chức"), ("phan_cong", "Ban tổ chức"), ("diem", "Giám khảo"), ("diem", "Ban tổ chức"), ("hoi_dong", "Hội đồng"), ("thu", "Dung"), ("thu", "Dung"), ("theo_doi", "Dung")])
        self.assertIn("Xử lý 4 cảnh báo", tong.mot(so, "B04")["viec"])

    def test_ho_so_dung_som(self):
        self.so.quyet("B02", 1, "An", "khong_dat_hoac_qua_han", "nộp muộn", vi_sao="qua_han")
        x = tong.mot(self.so, "B02")
        self.assertEqual((x["buoc"], x["ai"], x["tien_do"][4:8]), ("khong_dat", "Người quyết", ["bo_qua", "bo_qua", "bo_qua", "dang"]))
        t = self.so.ghi_hoi_dong("B02", 1, "qua_han", "Chủ tịch thử", "thử", "Dung", "Hồ sơ nộp sau hạn.")
        t = self.so.duyet_thu("B02", t["hoi_dong"]["id"], t["thu"]["may"], t["thu"]["may"], "Dung", da_doc=thu.cac_cau(t["thu"]["may"]))
        for v in t["viec"]:
            self.so.sua_viec(v["id"], "Dung", xong=True)
        x = tong.mot(self.so, "B02")
        self.assertEqual((x["xong"], x["ai"], x["tien_do"][-1]), (True, "", "bo_qua"))

    def test_cho_doi_bo_sung_va_quyet_lai(self):
        h = self.so.ho_so("B03")
        h = self.so.danh_gia("B03", 1, h["canh_bao"][0]["id"], "hoi_doi", "An")
        self.so.quyet("B03", 1, "An", "yeu_cau_bo_sung", "thiếu", thu_may=h["thu"], thu_duyet=h["thu"])
        self.assertEqual(self.o("B03"), ("xem_loi", "Đội dự thi"))
        self.so.danh_gia("B03", 1, h["canh_bao"][0]["id"], "bao_nham", "An")
        self.assertIn("quyết lại", tong.mot(self.so, "B03")["viec"])

    def test_n8n_hoi_qua_buoc(self):
        hoi = lambda b, pb=1: self.c.get(f"/api/qua-buoc/B04/{b}?phien_ban={pb}").json()  # noqa: E731
        self.assertEqual((hoi("xem_loi")["di"], hoi("xem_loi", 2)["di"]), ("cho", "dung"))
        quyet_dat(self.so, "B04")
        self.assertEqual((hoi("xem_loi")["di"], hoi("chuan_bi")["di"], hoi("chuan_bi")["dang_o"], hoi("phan_cong")["di"]), ("tiep", "cho", "chuan_bi", "cho"))
        self.so.quyet("B02", 1, "An", "khong_dat_hoac_qua_han", "muộn", vi_sao="qua_han")
        self.assertEqual([self.c.get(f"/api/qua-buoc/B02/{b}").json()["di"] for b in ("xem_loi", "khong_dat")], ["dung_som", "cho"])
        h = self.so.ho_so("B03")
        for x in h["canh_bao"]:
            h = self.so.danh_gia("B03", 1, x["id"], "hoi_doi", "An")
        self.so.quyet("B03", 1, "An", "yeu_cau_bo_sung", "thiếu", thu_may=h["thu"], thu_duyet=h["thu"])
        x = self.c.get("/api/qua-buoc/B03/xem_loi").json()
        self.assertEqual((x["di"], x["re"], bool(x["han"])), ("bo_sung", 4, True))
        self.assertEqual(self.c.get("/api/qua-buoc/B04/la").status_code, 404)
        self.assertEqual(self.c.get("/api/qua-buoc/X9/diem").status_code, 409)


class ChayTron(unittest.TestCase):
    def test_bay_nhanh_khong_ai(self):
        """Từ tệp gốc tới theo dõi, trên sổ mới. AI tắt nên nhánh 1 chỉ đọc bằng luật."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            buoc, so = chay_tron.chay("B04", Path(t) / "so", ai=False)
            self.assertEqual([b[0] for b in buoc], ["Mở vòng", "1 Thu nhận", "2 Kiểm tra", "3 Tìm lỗi", "3 hỏi 1", "Người xem lỗi", "4 Chuẩn bị", "Phân công", "5 Gộp điểm", "Hội đồng", "6 Thông báo", "Báo cáo quay lại nhánh 1, 2, 3", "7 Theo dõi", "Màn hình tổng"])
            self.assertIn("không có AI", buoc[1][1])
            self.assertEqual({x["ho_so"]: x["xong"] for x in tong.tat_ca(so)}, {"B04": False, "B04-BC1": True})
            self.assertEqual(tong.mot(so, "B04")["buoc"], "theo_doi")


if __name__ == "__main__":
    unittest.main()
