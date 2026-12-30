"""Chạy: python -m unittest test_receipts. Máy so số tiền, ngày trên chứng từ với bảng theo dõi và tìm chứng từ dùng hai lần. Mọi hóa đơn đều bịa."""
import io
import sys
import unittest
from unittest import mock
from datetime import date
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402,F401
import receipts as chung_tu
from build_sample_reports import tao
from test_tracking import Nen


def to(*dong):
    """Một chứng từ một trang, để thử cho nhanh mà không phải in PDF."""
    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[6])
    s.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(5)).text_frame.text = "\n".join(dong)
    p.save(ra := io.BytesIO())
    return ra.getvalue()


class DocSo(unittest.TestCase):
    def test_cac_cach_viet_so_tien(self):
        for chu, so in (("Số tiền: 95 triệu đồng", 95e6), ("Thành tiền 95.000.000 đ", 95e6), ("Total HK$12,500.00", 12500), ("Tổng: 1,5 tỷ đồng", 1.5e9), ("Amount: HKD 12 500", 12500), ("合計：港幣 1.2 萬元", 12000),
                        ("VND 58,5 triệu", 58.5e6), ("USD 1,234.56", 1234.56), ("Tổng cộng: 40.000.000", 40e6), ("總額 HK$3,000", 3000), ("2.5 million", 2.5e6)):
            self.assertIn(so, chung_tu.cac_so(chu), chu)
        for chu, so in (("HKD1,200.50", 1200.5), ("VND39.000", 39000), ("USD1200", 1200), ("Total:HKD8,000", 8000), ("HK$8,000/month", 8000), ("8.000/tháng", 8000), ("$1,200/-", 1200), ("12,500,000-", 12.5e6), ("1tr2", 1.2e6),
                        ("1 triệu 200 nghìn", 1.2e6), ("2 tỷ 500 triệu", 2.5e9), ("SL: 2x500.000", 5e5), ("5x39.000=195.000", 195000), ("１，２００", 1200), ("HK$1.2萬", 12000)):
            self.assertIn(so, chung_tu.cac_so(chu), chu)
        for chu in ("Ngày 10/2/2027", "SĐT 0912 345 678", "Tel: +852 9123 4567", "MST 0312345678-001", "STK: 0123 4567 8901", "No.1200000", "Số lượng: 20", "Hoàn tiền: -1.200.000"):
            self.assertEqual(chung_tu.cac_so(chu), set(), chu)
        self.assertEqual(chung_tu.cac_so("Tổng 1.200.000"), {1.2e6})   # không đọc thành 1.200

    def test_cac_cach_viet_ngay(self):
        for chu in ("Ngày: 10/2/2027", "2027-02-10", "ngày 10 tháng 2 năm 2027", "10 February 2027", "Feb 10, 2027", "2027年2月10日", "10.02.2027", "10-Feb-2027", "10/Feb/2027", "10Feb2027", "Feb-10-2027", "10/2/27", "10 / 02 / 2027", "20270210",
                    "Ngày (date) 10 tháng (month) 02 năm (year) 2027", "二零二七年二月十日"):
            self.assertEqual(chung_tu.cac_ngay(chu), {date(2027, 2, 10)}, chu)
        self.assertEqual(chung_tu.cac_ngay("32/13/2027"), set())
        self.assertEqual(chung_tu.cac_ngay("03/25/2027"), {date(2027, 3, 25)})
        self.assertEqual(chung_tu.ngay_lap(["Ngày lập: 10/1/2026", "Bảo hành tới 10/3/2027"]), {date(2026, 1, 10)})

    def test_so_hoa_don(self):
        for chu, so in (("Số hóa đơn: AA/26E-001234", "AA26E001234"), ("Invoice No. INV-2027-08", "INV202708"), ("發票號碼：HK12345", "HK12345"), ("Receipt #778", "778"), ("Invoice INV-001", "INV001"), ("Tax Invoice 5567", "5567"),
                        ("Bill No. 123", "123"), ("單號 AB12345", "AB12345"), ("Đơn hàng #SP123456", "SP123456"), ("Ký hiệu: 1C27TAA  Số: 0001234", "1C27TAA0001234")):
            self.assertEqual(chung_tu.so_hoa_don([chu]), {so}, chu)
        self.assertEqual(chung_tu.so_hoa_don(["HÓA ĐƠN GIÁ TRỊ GIA TĂNG", "Số (No.): 00001234"]), {"1234"})
        for chu in ("Hóa đơn điện nước của lớp học", "Invoice: 12/03/2027", "Invoice date: 12/03/2027", "Total invoice: 500.000", "Receipt: 1,200.00", "Invoice: HK$500", "Số 45 Nguyễn Trãi, Hà Nội"):
            self.assertEqual(chung_tu.so_hoa_don([chu]), set(), chu)


class MotChungTu(unittest.TestCase):
    """So thẳng một bảng theo dõi nhỏ với vài hóa đơn bịa."""
    def soat(self, dong, tep, khac=(), te="VND"):
        kho = {t: (f"{hash(tuple(c))}", t) for t, c in tep.items()}
        chu = {**tep, **{t: c for _, t, c in khac}}
        b = {"Chi tiêu": [{"chung_tu": t, "tien": n, "ngay": date(2027, 3, 12), "khoan": "Phần mềm", "nguon": {"noi": f"dòng {i}", "trich": ""}, "chua_ro": [], "gop": (), "nghi": None} for i, (t, n) in enumerate(dong, 2)], "Giải ngân": [], "Cột mốc": []}
        chung_tu._dau_vet.cache_clear()
        with mock.patch.object(chung_tu, "doc", lambda bam, ten, duong: tuple(("trang 1", c) for c in chu[ten])), chung_tu.tinh.loai_tien(te):
            ra, tom = chung_tu.soat(b, kho, [(da, t, f"{hash(tuple(c))}", t) for da, t, c in khac])
        return [(x["muc"], x["noi_dung"]) for x in ra], tom

    def test_so_tong_va_so_nho(self):
        hd = ["Tạm tính 1.000.000", "VAT 200.000", "Tổng cộng 1.200.000", "SĐT 0912345678"]
        self.assertEqual(self.soat([("a", 1.2e6)], {"a": hd}), ([], {"dong": 1, "da_so": 1, "khop": 1, "can_xem": {}}))
        self.assertEqual(self.soat([("a", 1e6)], {"a": hd})[0], [("luu_y", "Khoản chi 1 triệu đồng cho Phần mềm chỉ bằng một dòng của chứng từ a, số tổng trên chứng từ là 1,2 triệu đồng")])
        for n in (1200, 912345678, 1.2e7):
            self.assertIn("không thấy số này", self.soat([("a", n)], {"a": hd})[0][0][1], n)
        self.assertEqual(self.soat([("a", 7e5), ("a", 5e5)], {"a": hd})[0], [])   # hai dòng cộng lại đúng bằng số tổng
        self.assertEqual(self.soat([("a", 1.2e6), ("a", 1e6)], {"a": hd})[0], [("can_xu_ly", "Chứng từ a được dùng cho 2 dòng, cộng lại 2,2 triệu đồng, lớn hơn số tổng 1,2 triệu đồng trên chứng từ")])

    def test_loai_tien(self):
        self.assertEqual(self.soat([("a", 1200.5)], {"a": ["Total HKD1,200.50"]}, te="HKD")[0], [])
        self.assertEqual(self.soat([("a", 1200)], {"a": ["Total $1,200.00"]}, te="HKD")[0], [])
        self.assertIn("bằng loại tiền khác", self.soat([("a", 1200)], {"a": ["Total HK$1,200.00"]})[0][0][1])

    def test_hai_cua_hang_cung_so_hoa_don(self):
        a, b = ["Quán An", "Invoice No. 12", "Tổng cộng 1.200.000"], ["Quán Bình", "Invoice No. 12", "Tổng cộng 3.000.000"]
        self.assertEqual(self.soat([("a", 1.2e6), ("b", 3e6)], {"a": a, "b": b})[0], [])
        self.assertEqual(self.soat([("a", 1.2e6)], {"a": a}, [("B03", "x", b)])[0], [])
        chup = ["Bản chụp", "Invoice No. 12", "Tổng cộng 1.200.000"]
        self.assertEqual([x[1] for x in self.soat([("a", 1.2e6), ("b", 1.2e6)], {"a": a, "b": chup})[0]], ["a và b cùng ghi số hóa đơn 12"])
        self.assertEqual([x[1] for x in self.soat([("a", 1.2e6)], {"a": a}, [("B03", "x", chup)])[0]], ["Chứng từ a có số hóa đơn 12, trùng với x của dự án B03"])


    def mot(self, tien, *dong, te="VND"):
        """Các cờ khi bảng khai một khoản `tien` với một chứng từ."""
        return [x[1] for x in self.soat([("a", tien)], {"a": list(dong)}, te=te)[0]]

    def hai(self, a, b, tien=(1.2e6, 3e6)):
        """(cờ khi hai chứng từ ở cùng dự án, cờ khi ở hai dự án)."""
        return [x for x in self.soat([("a", tien[0]), ("b", tien[1])], {"a": a, "b": b})[0]], [x for x in self.soat([("a", tien[0])], {"a": a}, [("B03", "x", b)])[0]]

    def test_chu_tong_khong_phai_so_tong(self):
        for d in ("Tổng công ty Bưu chính, số 5 Phạm Hùng", "TONG CONG TY DIEN LUC, 11 Cua Bac", "Tổng đài 1900 5454", "Tổng giám đốc: Nguyễn Văn A, ĐT 0912345678", "Tổng kho Bình Dương, lô 12", "Tổng cục Thuế, 123 Lò Đúc", "Kho tổng số 7 đường Láng",
                  "Total Energies 45 Le Loi", "Summary of 3 items", "Total items: 3", "總經理 陳大文 分機 12", "總公司：彌敦道 123 號", "總數量 3 件"):
            self.assertEqual(self.mot(1.2e6, d, "Thành tiền: 1.200.000đ"), [], d)
            self.assertEqual(self.mot(1.2e6, d, "Tổng cộng 1.200.000"), [], d)
            self.assertEqual(len(self.mot(5e5, d, "Giấy 500.000", "Tổng cộng 1.200.000")), 1, d)   # số tổng thật vẫn được nhận ra
        for d in ("Tổng cộng 1.200.000", "TONG CONG: 1.200.000", "Tổng tiền thanh toán: 1.200.000", "Tổng số tiền 1.200.000", "Total 1,200,000", "Total amount due: 1,200,000", "Grand total 1,200,000", "Tổng giá trị hợp đồng: 1.200.000", "Tổng: 1,2 triệu đồng", "Tổng mức thanh toán 1.200.000", "Tổng tất cả: 1.200.000", "Total of all items 1,200,000", "Tổng tiền (VND) 1.200.000"):
            self.assertIn("chỉ bằng một dòng", self.mot(5e5, "Giấy 500.000", d)[0], d)

    def test_so_phai_tra_sau_giam_gia_va_tien_coc(self):
        giam = ["Tổng cộng 1.200.000", "Giảm giá 200.000", "Còn phải trả 1.000.000"]
        self.assertEqual(self.mot(1e6, *giam), [])
        self.assertIn("số tổng trên chứng từ là 1 triệu đồng", self.mot(1.2e6, *giam)[0])   # khai số trước giảm giá thì vẫn báo
        self.assertEqual(len(self.mot(2e5, *giam)), 1)
        self.assertEqual(self.mot(1e6, "Total 1,200,000", "Less discount 200,000", "Net payable 1,000,000"), [])
        self.assertEqual(self.mot(1080, "總計 HK$1,200", "折扣 HK$120", "折後應付 HK$1,080", te="HKD"), [])
        coc = ["Tổng giá trị hợp đồng 1.200.000", "Đã nhận đặt cọc 500.000", "Còn lại 700.000"]
        for n in (5e5, 7e5, 1.2e6):
            self.assertEqual(self.mot(n, *coc), [], n)
        self.assertEqual(self.mot(5e5, "Total 1,200,000", "Deposit paid 500,000", "Balance due 700,000"), [])
        khach = ["Tổng tiền 1.200.000", "Khách đưa 1.500.000", "Tiền thừa 300.000"]   # tiền khách đưa và tiền thối không phải số đã chi
        self.assertEqual([len(self.mot(n, *khach)) for n in (1.2e6, 1.5e6, 3e5)], [0, 1, 1])
        self.assertEqual(self.mot(1.2e6, "Đơn vị: nghìn đồng", "Tổng cộng 1.200"), [])

    def test_so_tien_viet_bang_chu(self):
        for chu, so in (("Bằng chữ: Một triệu hai trăm nghìn đồng", 1.2e6), ("Số tiền: Chín mươi lăm triệu đồng chẵn", 95e6), ("Hai triệu không trăm lẻ năm nghìn đồng", 2005000), ("Bang chu: Hai muoi mot trieu ba tram nam muoi nghin dong", 21350000), ("Một tỷ hai trăm triệu đồng", 1.2e9)):
            self.assertEqual((self.mot(so, "PHIẾU THU", chu), len(self.mot(so + 1e5, "PHIẾU THU", chu))), ([], 1), chu)
        for chu, so in (("港幣壹仟貳佰元正", 1200), ("一萬二千元", 12000), ("大寫：港幣伍萬叁仟捌佰元整", 53800), ("總金額：貳萬圓正", 20000)):
            self.assertEqual((self.mot(so, "收據", chu, te="HKD"), len(self.mot(so + 100, "收據", chu, te="HKD"))), ([], 1), chu)
        for chu in ("Quán Ba Đồng, Hai Bà Trưng", "百佳超級市場 九龍灣分店", "八達通付款", "Một trăm phần trăm cotton"):
            self.assertEqual(chung_tu.cac_so(chu), set(), chu)

    def test_ky_hieu_hoa_don_khong_phai_ma_nguoi_ban(self):
        hd = lambda ban, so, tien, ky="1C27TAA": [ban, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", f"Ký hiệu: {ky}", f"Số: {so}", "Người mua: Trường THPT A", "MST: 0109999999", f"Tổng cộng {tien}"]  # noqa: E731
        a = hd("CÔNG TY TNHH AN PHÁT", "00000045", "1.200.000")
        for b in (hd("CÔNG TY CP BÌNH MINH", "00000045", "3.000.000"), hd("CÔNG TY TNHH AN PHÁT", "46", "3.000.000"), hd("CÔNG TY TNHH AN PHÁT", "45", "3.000.000", "1C28TAA")):
            self.assertEqual(self.hai(a, b), ([], []), b)
        trong, ngoai = self.hai(a, hd("Công ty TNHH An Phát", "45", "3.000.000"))   # cùng người bán, cùng số, đã sửa tiền
        self.assertEqual((trong, ngoai), ([("can_xu_ly", "a và b cùng ghi số hóa đơn 1C27TAA00000045")], [("can_xu_ly", "Chứng từ a có số hóa đơn 1C27TAA00000045, trùng với x của dự án B03")]))

    def test_cung_nguoi_ban_cung_so_thi_bao_du_da_sua_tien(self):
        for x, y, so in (("Quán An", "Quán An", "Số hóa đơn: 12"), ("Cửa hàng Văn phòng phẩm Hồng Hà", "CUA HANG VAN PHONG PHAM HONG HA", "Số hóa đơn: 7"), ("Bright Print Ltd", "BRIGHT PRINT LIMITED", "Invoice No. 31"), ("大家樂餐廳", "大家樂餐廳", "收據編號：0012")):
            self.assertEqual([len(k) for k in self.hai([x, so, "Tổng cộng 1.200.000"], [y, so, "Tổng cộng 3.000.000"])], [1, 1], x)
        for x, y, so in (("Shop An", "Shop Binh", "Invoice No. A12"), ("Nhà sách Tiền Phong 1", "Nhà sách Tiền Phong 2", "Số hóa đơn: 12"), ("大家樂餐廳", "美心餐廳", "收據編號：0012")):
            self.assertEqual(self.hai([x, so, "Tổng cộng 1.200.000"], [y, so, "Tổng cộng 3.000.000"]), ([], []), x)
        ban = ["CTY AP", "MST: 0312345678", "Số hóa đơn: 12", "Tổng cộng 1.200.000"], ["Công ty TNHH An Phát", "Mã số thuế: 0312345678", "Số hóa đơn: 12", "Tổng cộng 3.000.000"]
        self.assertEqual([len(k) for k in self.hai(*ban)], [1, 1])

    def test_ban_chup_khong_co_so_hoa_don(self):
        a = ["Quán An", "Tổng cộng 1.200.000", "12/03/2027 11:05"]
        trong, ngoai = self.hai(a, ["Quán An", "Tổng cộng 1.200.000", "12/03/2027 11:05", "in lại"], (1.2e6, 1.2e6))
        self.assertEqual(trong, [("luu_y", "a và b cùng ngày, cùng số tiền và gần như cùng nội dung, có thể là một chứng từ nộp hai lần")])
        self.assertEqual(ngoai, [("luu_y", "Chứng từ a cùng ngày, cùng số tiền và gần như cùng nội dung với x của dự án B03, có thể là một chứng từ nộp hai lần")])
        for b in (["Quán An", "Tổng cộng 1.200.000", "12/03/2027 18:40"], ["Quán An", "Tổng cộng 1.200.000", "11/03/2027 11:05"], ["Quán Bình", "Tổng cộng 1.200.000", "12/03/2027 11:05"]):   # mua hai lần thì khác giờ hoặc khác ngày
            self.assertEqual(self.hai(a, b, (1.2e6, 1.2e6)), ([], []), b)


class So(Nen):
    def ct(self, ma, **sua):
        """Cảnh báo về chứng từ, sau khi thay ruột vài tệp. Tên trong test bỏ đuôi, dấu gạch thành gạch dưới."""
        tep = tao(ma)
        for k, v in sua.items():
            tep[k.replace("_", "-") + ".pdf"] = v
        kq = self.nap(ma, tep)["ket_qua"]
        return [(x["loai"], x["noi_dung"], x["nguon"]) for x in kq["canh_bao"] if x["loai"].startswith("chung_tu")], kq["chung_tu"]

    def test_chung_tu_khop_thi_khong_bao(self):
        for ma, n in (("B02", 5), ("B04", 5)):
            ds, tom = self.ct(ma)
            self.assertEqual((ds, tom["da_so"], tom["khop"], tom["can_xem"]), ([], n, n, {}))

    def _pptx(self, ma, doi):
        """Đổi một chứng từ sang nội dung khác, giữ tên trong bảng: ghi tệp .pptx rồi sửa cột chứng từ."""
        def sua(wb):
            for w in wb:
                for h in w.iter_rows():
                    for o in h:
                        if o.value in doi:
                            o.value = o.value.replace(".pdf", ".pptx")
        tep = tao(ma, sua)
        for t, nd in doi.items():
            tep.pop(t)
            tep[t.replace(".pdf", ".pptx")] = nd
        kq = self.nap(ma, tep)["ket_qua"]
        return [(x["loai"], x["muc"], x["noi_dung"], x["nguon"]) for x in kq["canh_bao"] if x["loai"].startswith("chung_tu")], kq["chung_tu"]

    def test_so_tien_tren_hoa_don_khac_bang(self):
        ds, tom = self._pptx("B02", {"hoa-don-1.pdf": to("HÓA ĐƠN", "Khoản chi: Phần mềm", "Số tiền: 59.000.000 đồng", "Ngày: 10/2/2027")})
        self.assertEqual([x[:3] for x in ds], [("chung_tu_lech", "can_xu_ly", "Khoản chi 95 triệu đồng cho Phần mềm, nhưng không thấy số này trong chứng từ hoa-don-1.pptx")])
        self.assertEqual([n["noi"] for n in ds[0][3]], ["theo-doi.xlsx, trang Chi tiêu, dòng 2", "hoa-don-1.pptx slide 1"])
        self.assertIn("59.000.000", ds[0][3][1]["trich"])
        self.assertEqual((tom["da_so"], tom["khop"]), (5, 4))

    def test_so_an_tren_hoa_don_khong_duoc_tinh(self):
        from pptx.dml.color import RGBColor
        p = Presentation(io.BytesIO(to("Số tiền: 59 triệu đồng", "95 triệu đồng")))
        p.slides[0].shapes[0].text_frame.paragraphs[1].runs[0].font.color.rgb = RGBColor(255, 255, 255)
        p.save(ra := io.BytesIO())
        self.assertEqual([x[0] for x in self._pptx("B02", {"hoa-don-1.pdf": ra.getvalue()})[0]], ["chung_tu_lech"])

    def test_ngay_cach_xa_thi_luu_y_con_cach_vai_ngay_thi_thoi(self):
        ds, _ = self._pptx("B02", {"hoa-don-1.pdf": to("Tổng: 95 triệu đồng", "Ngày 3/8/2026")})
        self.assertEqual([x[:3] for x in ds], [("chung_tu_lech", "luu_y", "Khoản chi 95 triệu đồng cho Phần mềm ghi ngày 10/2/2027, chứng từ hoa-don-1.pptx ghi ngày 3/8/2026")])
        self.assertEqual(self._pptx("B02", {"hoa-don-1.pdf": to("Tổng: 95 triệu đồng", "Ngày 1/2/2027")})[0], [])

    def test_mot_hoa_don_nop_hai_lan(self):
        t = to("Hóa đơn số 0001", "Tổng 95 triệu đồng và 60 triệu đồng")
        ds, _ = self._pptx("B02", {"hoa-don-1.pdf": t, "hoa-don-2.pdf": t})
        self.assertIn(("chung_tu_trung", "can_xu_ly", "hoa-don-1.pptx và hoa-don-2.pptx là cùng một tệp, nộp hai lần cho hai dòng khác nhau"), [x[:3] for x in ds])
        ds, _ = self._pptx("B02", {"hoa-don-1.pdf": to("Số hóa đơn: AB-77", "95 triệu đồng"), "hoa-don-2.pdf": to("Số hóa đơn: AB-77", "60 triệu đồng")})
        self.assertEqual([x[2] for x in ds], ["hoa-don-1.pptx và hoa-don-2.pptx cùng ghi số hóa đơn AB77"])

    def test_hoa_don_da_dung_o_du_an_khac(self):
        t = to("Số hóa đơn: QQ-501", "Số tiền 130 triệu đồng", "Ngày 2/3/2027")
        self._pptx("B03", {"hoa-don-1.pdf": t})
        ds, _ = self._pptx("B04", {"hoa-don-1.pdf": t})
        self.assertIn("Chứng từ hoa-don-1.pptx cũng đã được nộp ở dự án B03, tên tệp hoa-don-1.pptx", [x[2] for x in ds])

    def test_chung_tu_khong_co_chu_thi_nho_nguoi_xem(self):
        ds, tom = self._pptx("B02", {"hoa-don-1.pdf": to("")})
        self.assertEqual([x[:3] for x in ds], [("chung_tu_can_xem", "luu_y", "Chứng từ hoa-don-1.pptx chỉ có ảnh, không có chữ. Cần người mở xem số tiền và ngày.")])
        self.assertEqual((tom["dong"], tom["da_so"], tom["can_xem"]), (5, 4, {"hoa-don-1.pptx": "chỉ có ảnh, không có chữ"}))

    def test_mot_hoa_don_cho_nhieu_dong_chi(self):
        def sua(wb):
            w = wb["Chi tiêu"]
            w["D3"] = "hoa-don-1.pptx"
            w["D2"] = "hoa-don-1.pptx"
        tep = tao("B02", sua)
        tep["hoa-don-1.pptx"] = to("Tổng cộng 155.000.000 đồng", "Ngày 10/2/2027")
        kq = self.nap("B02", tep)["ket_qua"]
        self.assertEqual([x["noi_dung"] for x in kq["canh_bao"] if x["loai"] == "chung_tu_trung" or x["loai"] == "chung_tu_lech" and x["muc"] == "can_xu_ly"], [])


if __name__ == "__main__":
    unittest.main()
