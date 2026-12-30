"""Bảng kinh phí trong tệp Excel: mọi tên trang, nhiều cột, có mục con, dòng tổng tiếng Việt, tiếng Anh, tiếng Trung. Mọi số liệu đều bịa."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402, F401
import paths as duong_dan  # noqa: E402
import read_budget as bang_tinh  # noqa: E402
import kiem  # noqa: E402
import khuon  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from doc_tep import doc_tep  # noqa: E402
import wording as loi_van  # noqa: E402

K = khuon.nap("hk-agents")
COT = ["STT", "Hạng mục", "Số lượng", "Đơn giá", "Thành tiền (đồng)", "Ghi chú"]
MUC = [["STT", "Nội dung", "Thành tiền (VNĐ)"], ["I", "Nhân sự", 100], [1, "Lập trình", 60], [2, "Thiết kế", 40], ["II", "Thiết bị", 130], [1, "Máy chủ", 80], [2, "Màn hình", 50]]


def doc(trang, ten="a.xlsx", dinh_dang=None, an=()):
    wb = Workbook()
    wb.remove(wb.active)
    for t, hang in trang.items():
        w = wb.create_sheet(t)
        for h in hang:
            w.append(h)
        for o in (o for r in w.iter_rows() for o in r if dinh_dang and isinstance(o.value, (int, float))):
            o.number_format = dinh_dang
        w.sheet_state = "hidden" if t in an else "visible"
    f = io.BytesIO()
    wb.save(f)
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / ten).write_bytes(f.getvalue())
        return bang_tinh.gan(ten, f.getvalue(), doc_tep(Path(d) / ten))


def xet(trang, **k):
    """([(câu báo, hàng)], [tổng kinh phí ghi vào sổ])"""
    bc = kiem.tu_luat(doc(trang, **k), K)
    return [(p["noi_dung"], p["nguon"][0]["vi_tri"]) for p in kiem.nhanh_3(bc, {}) if p["loai"] in ("tong_sai", "trung_dong")], [m["gia_tri"] for m in bc if m["chi_tieu"] == "total_budget"]


class BangTinh(unittest.TestCase):
    def test_ten_trang_va_dong_tong_tieng_viet_anh_trung(self):
        for ten, hang, dung, cong, tien in (
                ("Kinh phí", [["DỰ TOÁN"], COT, [1, "Máy tính", 2, 3000000, 6000000, None], [2, "Phòng", 1, 3500000, 3500000, "3 tháng"], [None, "Tổng cộng", None, None, None]], 9500000, "9500000", "VND "),
                ("預算", [["項目", "金額（港元）"], ["人手", 150000], ["設備", 120000], ["推廣", 50000], ["總計", None]], 320000, "320000", ""),
                ("预算表", [["项目", "数量", "单价", "金额(港币)"], ["人手", 3, 50000, 150000], ["设备", 1, 120000, 120000], ["合计", None, None, None]], 270000, "270000", ""),
                ("Project costs", [["Item", "Qty", "Unit cost (HKD)", "Amount (HKD)", "Notes"], ["Cloud", 12, 1000, 12000, "monthly"], ["Staff", 2, 30000, 60000], ["Grand total", None, None, None]], 72000, "72000", ""),
                ("預算 Budget", [["項目 Item", "金額 Amount (US$)"], ["人手 Staff", 60], ["設備 Equipment", 60], ["總計 Total", None]], 120, "120", "USD ")):
            cot = next(i for i, t in enumerate(next(h for h in hang if len(h) > 1)) if any(x in t for x in ("Thành tiền", "金額", "金额", "Amount")))
            for lech in (0, 5):
                tong = [*hang[-1]]
                tong[cot] = dung + lech
                loi, tb = xet({ten: [*hang[:-1], tong]})
                self.assertEqual(loi, [(f"cộng các mục được {cong}, bảng ghi {dung + lech}", f"{ten}, hàng {len(hang)}")] if lech else [], ten)
                self.assertEqual(tb, [f"{tien}{dung + lech}" if tien else dung + lech], ten)

    def test_bang_chia_muc(self):
        tong = lambda v: [None, "Tổng cộng", v]  # noqa: E731
        self.assertEqual(xet({"Dự toán": [*MUC, tong(230)]}), ([], ["VND 230"]))
        self.assertEqual(xet({"Dự toán": [*MUC, tong(460)]})[0], [("cộng các mục được 230, bảng ghi 460", "Dự toán, hàng 8")])   # cộng cả mục lẫn khoản con là cộng hai lần
        sai = [[*h] for h in MUC]
        sai[3][2] = 30
        self.assertEqual(xet({"Dự toán": [*sai, tong(230)]})[0], [("cộng các mục được 90, bảng ghi 100", "Dự toán, hàng 2")])
        self.assertEqual(xet({"Dự toán": [[*h[:2], None] if h[0] in ("I", "II") else h for h in MUC] + [tong(230)]})[0], [])
        for hang in ([[1, "Nhân sự", 100], [1.1, "Lập trình", 60], [1.2, "Thiết kế", 40], [2, "Dự phòng", 20], tong(120)],
                     [[None, "1. Nhân sự", 100], [None, "- Lập trình", 60], [None, "- Thiết kế", 40], [None, "2. Dự phòng", 20], tong(120)],
                     [[None, "Nhân sự", 100], [None, "Lập trình", 60], [None, "Thiết kế", 40], [None, "Dự phòng", 20], tong(120)],
                     [[None, "A. Nhân sự"], [None, "Lập trình", 60], [None, "Thiết kế", 40], [None, "Cộng mục A", 100], [None, "B. Khác"], [None, "Dự phòng", 20], [None, "Cộng mục B", 20], tong(120)],
                     [["I", "Nhân sự", 100], [1, "Cộng tác viên", 60], [2, "Thiết kế", 40], ["II", "Khác", 20], [None, "Tổng đài", 20], tong(120)],
                     [[None, "Lập trình", 60], [None, "Thiết kế", 40], [None, "Cộng trước thuế", 100], [None, "VAT", 10], [None, "Tổng cộng sau thuế", 110]],
                     [tong(100), [None, "Lập trình", 60], [None, "Thiết kế", 40]]):
            self.assertEqual(xet({"Dự toán": [MUC[0], *hang]})[0], [], hang)

    def test_khong_bao_nham(self):
        bang = lambda *hang: {"Kinh phí": [["Nội dung", "Số tiền"], *hang]}  # noqa: E731
        for trang in (bang(["Cộng tác viên", 60], ["Tổng đài", 80], ["Tổng kết dự án", 10], ["Tổng", 150]), bang(["Lập trình", 60], ["Phòng", "miễn phí"], ["Tổng", 60]),
                      bang(["Lập trình", 60], ["Thiết kế", "liên hệ sau"], ["Tổng", 200]), bang(["Lập trình", 60], ["Tổng", 60], ["Xin hỗ trợ", 40], ["Vốn tự có", 20]),
                      bang(["Lập trình", 60.25], ["Máy chủ", 80.33], ["Tổng", 140.6]), bang(["A. Quý 1"], ["Máy chủ", 80], ["B. Quý 2"], ["Máy chủ", 80], ["Tổng", 160]),
                      {"Doanh thu": [["Tháng", "Số tiền"], ["Một", 60], ["Tổng", 500]]}, {"Lớp": [["Lớp", "Số học sinh"], ["1A", 30], ["1B", 32], ["Tổng", 70]]},
                      {"Plan": [["Item", "2027", "Total"], ["Revenue", 60, 60], ["Cost", 40, 40], ["Total", 1, 1]]}):
            self.assertEqual(xet(trang)[0], [], trang)
        self.assertEqual(xet({"Ghi chú": [["x"]], "Kinh phí cũ": [["Nội dung", "Số tiền"], ["Lập trình", 60], ["Tổng", 140]]}, an=("Kinh phí cũ",)), ([], []))
        self.assertEqual(xet({"Lớp": [["Lớp", "Số học sinh"], ["1A", 30], ["Tổng", 70]]}, ten="budget.xlsx")[0], [])

    def test_quen_hang_dau_so_viet_chu_va_trung_dong(self):
        bang = lambda *hang: xet({"Kinh phí": [["Nội dung", "Số tiền"], *hang]})[0]  # noqa: E731
        self.assertEqual(bang(["Lập trình", 60], ["Thiết kế", 40], ["Máy chủ", 80], ["Tổng", 120]), [("cộng các mục được 180, bảng ghi 120", "Kinh phí, hàng 5")])
        self.assertEqual(bang(["Lập trình", "45.000.000 đồng"], ["Máy chủ", "45.500.000 đồng"], ["Tổng", "95.500.000 đồng"]), [("cộng các mục được 90500000, bảng ghi 95500000", "Kinh phí, hàng 4")])
        self.assertEqual(bang(["Lập trình", 60], ["Tổng số tiền đề nghị hỗ trợ", 90]), [("cộng các mục được 60, bảng ghi 90", "Kinh phí, hàng 3")])
        self.assertEqual(bang(["Máy chủ", 80], ["Máy chủ", 80], ["Tổng", 160]), [("'Máy chủ' 80 xuất hiện hai lần", "Kinh phí, hàng 2")])

    def test_don_vi_tien(self):
        hang = [["Lập trình", 60], ["Máy chủ", 80], ["Tổng", 140]]
        for trang, k, mong in (({"Sheet1": [["Dự toán"], ["Đơn vị tính: triệu đồng"], ["Hạng mục", "Số tiền"], *hang]}, {}, ["VND 140000000"]), ({"Kinh phí": [["Hạng mục", "Số tiền"], *hang]}, {}, []),
                               ({"Kinh phí": [["Hạng mục", "Số tiền (USD)"], *hang, ["Xin hỗ trợ", 100], ["Vốn tự có", 40]]}, {}, ["USD 140"]),
                               ({"Kinh phí": [["Hạng mục", "Số tiền"], *hang]}, {"dinh_dang": '#,##0 "₫"'}, ["VND 140"]), ({"Chi phí hợp đồng": [["Hạng mục", "Số tiền"], *hang]}, {}, []),
                               ({"Tổng hợp chi phí": [["Mục", "Số tiền (HKD)"], *hang], "Chi tiết": [["Mục", "Số tiền (HKD)"], ["A", 140], ["Tổng", 140]]}, {}, [140]),
                               ({"Chi phí 2026": [["Mục", "Số tiền (HKD)"], *hang], "Chi phí 2027": [["Mục", "Số tiền (HKD)"], ["A", 90], ["Tổng", 90]]}, {}, [])):
            self.assertEqual(xet(trang, **k), ([], mong), trang)

    def test_bang_dung_dang_cu_thi_y_nhu_loi(self):
        """Trang Budget, hai cột, dòng Total: lõi đã đọc đúng nên không đổi gì."""
        for p in sorted(duong_dan.MAU.glob("ho-so/A*/budget.xlsx")):
            dong = doc_tep(p)
            self.assertEqual(kiem.tu_luat(bang_tinh.gan(p.name, p.read_bytes(), dong), K), bang_tinh._tu_luat(dong, K), p)

    def test_di_qua_so_ra_canh_bao(self):
        """Nộp thật vào sổ: bằng chứng ghi rõ cộng những hàng nào, cảnh báo chỉ đúng hàng tổng."""
        import intake as nhan
        from tracking_ledger import SoTheoDoi
        wb = Workbook()
        wb.active.title = "預算"
        for h in (["項目", "數量", "金額（港元）", "備註"], ["人手", 3, 150000, None], ["折扣", None, -5000, "一次"], ["設備", 1, 120000.5, None], ["總計", None, 285000.5, None]):
            wb.active.append(h)
        f = io.BytesIO()
        wb.save(f)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            so = SoTheoDoi(Path(d))
            so.duyet_luat(so.luat()["bam"], "Người thử")
            r = nhan.ho_so(so, "X1", [("yusuan.xlsx", f.getvalue())])
            nhan.ca_ba(so, "X1", r["phien_ban"], goi=lambda *_: self.fail("tệp Excel không gửi cho AI"))
            bc = [b for b in so.doc_bang_chung("X1", 1)[1] if b["chi_tieu"] in ("budget_row", "total_budget") and b["gia_tri"] is not None]
            loi = [c for c in so.phieu("X1")["phat_hien"] if c["loai"] == "tong_sai"]
        self.assertEqual([(b["vi_tri"], b["gia_tri_goc"], b["cach_doc"]) for b in bc[-2:]], [("預算, hàng 5", "285000.5", "ô bảng tính, bảng 1, cột C, cộng các hàng 2-4"), ("預算, hàng 5", "HKD 285000.5", "ô bảng tính")])
        self.assertEqual([(c["noi_dung"], c["nguon"][0]["vi_tri"]) for c in loi], [("cộng các mục được 265000.5, bảng ghi 285000.5", "預算, hàng 5")])
        self.assertIn("265.000,5", loi_van.dien_ta(loi[0])["tom_tat"])

    def test_tong_sai_van_duyet_duoc_bo_tai_lieu(self):
        """Trước đây hồ sơ có tổng sai từ nghìn trở lên bị kẹt ở bước 5: bản in ghi 285.000,5 còn sổ ghi 285000.5 nên phép soát tưởng số lạ."""
        import build_pack as lap_ban
        import intake as nhan
        from check_pack import kiem
        from build_sample_pack import quyet_dat
        from tracking_ledger import SoTheoDoi
        wb = Workbook()
        wb.active.title = "Budget"
        for h in (["Item", "Amount (HKD)"], ["Staff", 150000], ["Workshops", 60000.5], ["Workshops", 60000.5], ["Total", 285000.5]):
            wb.active.append(h)
        w = wb.create_sheet("Kinh phí")
        for h in (["Hạng mục", "Số tiền (HKD)"], ["Lập trình", 234567890.25], ["Thiết bị", 4000], ["Tổng cộng", 234571899.75]):
            w.append(h)
        f = io.BytesIO()
        wb.save(f)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            so = SoTheoDoi(Path(d))
            so.duyet_luat(so.luat()["bam"], "Người thử")
            r = nhan.ho_so(so, "X1", [("budget.xlsx", f.getvalue())])
            nhan.ca_ba(so, "X1", r["phien_ban"], goi=lambda *_: self.fail("tệp Excel không gửi cho AI"))
            quyet_dat(so, "X1")
            ban = lap_ban.ban_1_trang(lap_ban.lay(so, "X1"))
            soat = lambda html: kiem(html, Path(d) / "so.db", "X1")  # noqa: E731
            self.assertEqual(soat(ban), [])
            for cu, moi in (("270.001", "270.002"), ("285.000,5", "285.000,6"), ("234.571.890,25", "234.571.890,2"), ("budget.xlsx Budget, hàng 5", "budget.xlsx Budget, hàng 6"), ("60000.5 xuất hiện", "5 xuất hiện")):
                self.assertIn(cu, ban)
                self.assertTrue(soat(ban.replace(cu, moi, 1)), (cu, moi))
            so.duyet_bo("X1", 1, so.bo("X1")["bam"], "Bình")


if __name__ == "__main__":
    unittest.main()
