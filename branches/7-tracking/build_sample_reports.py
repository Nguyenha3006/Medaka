"""Báo cáo sau xét chọn GIẢ của 3 dự án để thử nhánh 7: B02 đúng tiến độ, B03 trễ mốc, B04 chi vượt và báo cáo viết khác bảng.

Mỗi dự án có bảng theo dõi .xlsx, báo cáo bằng chữ và chứng từ .pdf. Chạy: python build_sample_reports.py, ra sample-reports/<mã>/ (cần Chrome hoặc Edge để in PDF).
"""
import io
import re
import sys
import tempfile
from datetime import date as D
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import sheet_languages as bang_tieng  # noqa: E402
from tracking_checks import CAM_KET, TRANG, loi_van, ngay, tien  # noqa: E402

NGAY_XET = D(2027, 9, 15)  # ngày giả lập, để mọi mốc trong dữ liệu có ý nghĩa
TR = 1_000_000
DU_AN = {
    "B02": {
        "Cột mốc": [("M1", "Hoàn thành bản thử", D(2027, 1, 31), D(2027, 1, 28), "bien-ban-M1.pdf"), ("M2", "Ra mắt chính thức", D(2027, 3, 31), D(2027, 3, 26), "bien-ban-M2.pdf"), ("M3", "Mở rộng thêm lớp", D(2027, 9, 25), None, None)],
        "Giải ngân": [("Đợt 1", 120 * TR, D(2027, 1, 15), None, 120 * TR, D(2027, 1, 15), "Người duyệt thử", "chuyen-tien-1.pdf"), ("Đợt 2", 120 * TR, D(2027, 4, 15), "M2", 120 * TR, D(2027, 4, 14), "Người duyệt thử", "chuyen-tien-2.pdf"),
                      ("Đợt 3", 58.5 * TR, D(2027, 10, 15), "M3", None, None, None, None)],
        "Ngân sách": [("Phần mềm", 150 * TR), ("Tập huấn giáo viên", 90 * TR), ("Thiết bị", 58.5 * TR)],
        "Chi tiêu": [(D(2027, 2, 10), "Phần mềm", 95 * TR, "hoa-don-1.pdf"), (D(2027, 5, 20), "Tập huấn giáo viên", 60 * TR, "hoa-don-2.pdf"), (D(2027, 6, 5), "Thiết bị", 40 * TR, "hoa-don-3.pdf")],
        "Báo cáo": [("quý 1/2027", D(2027, 4, 10), D(2027, 4, 8), "bao-cao-quy-1.pdf"), ("quý 2/2027", D(2027, 7, 10), D(2027, 7, 9), "bao-cao-quy-2.pdf"), ("quý 3/2027", D(2027, 10, 10), None, None)],
        "Cam kết": [("Tổng kinh phí", 298.5 * TR), ("Tháng ra mắt", "3/2027")]},
    "B03": {
        "Cột mốc": [("M1", "Lắp hộp cảm biến đợt đầu", D(2027, 3, 31), D(2027, 4, 12), "bien-ban-M1.pdf"), ("M2", "Phát hành rộng rãi", D(2027, 8, 31), None, None)],
        "Giải ngân": [("Đợt 1", 200 * TR, D(2027, 1, 20), None, 200 * TR, D(2027, 1, 20), "Người duyệt thử", "chuyen-tien-1.pdf"), ("Đợt 2", 165 * TR, D(2027, 9, 10), "M2", None, None, None, None)],
        "Ngân sách": [("Cảm biến", 215 * TR), ("Phần mềm", 150 * TR)],
        "Chi tiêu": [(D(2027, 3, 2), "Cảm biến", 130 * TR, "hoa-don-1.pdf"), (D(2027, 6, 18), "Phần mềm", 45 * TR, None)],
        "Báo cáo": [("quý 1/2027", D(2027, 4, 10), D(2027, 4, 10), "bao-cao-quy-1.pdf"), ("quý 2/2027", D(2027, 7, 10), None, None)],
        "Cam kết": [("Tổng kinh phí", 365 * TR), ("Tháng ra mắt", "8/2027")]},
    "B04": {
        "Cột mốc": [("M1", "Thu âm đủ hai huyện", D(2027, 3, 31), D(2027, 3, 30), "bien-ban-M1.pdf"), ("M2", "Ra mắt bản cho trường học", D(2027, 6, 30), D(2027, 6, 28), "bien-ban-M2.pdf")],
        "Giải ngân": [("Đợt 1", 240 * TR, D(2027, 1, 20), None, 240 * TR, D(2027, 1, 20), "Người duyệt thử", "chuyen-tien-1.pdf"), ("Đợt 2", 240 * TR, D(2027, 7, 5), "M2", 240 * TR, D(2027, 7, 6), "Người duyệt thử", "chuyen-tien-2.pdf"),
                      ("Đợt 3", 120 * TR, D(2027, 12, 15), None, None, None, None, None)],
        "Ngân sách": [("Thu âm", 200 * TR), ("Phần mềm", 250 * TR), ("Vận hành", 150 * TR)],
        "Chi tiêu": [(D(2027, 2, 12), "Thu âm", 140 * TR, "hoa-don-1.pdf"), (D(2027, 5, 6), "Thu âm", 125 * TR, "hoa-don-2.pdf"), (D(2027, 6, 20), "Phần mềm", 180 * TR, "hoa-don-3.pdf"), (D(2027, 8, 11), "Vận hành", 60 * TR, None)],
        "Báo cáo": [("quý 1/2027", D(2027, 4, 10), D(2027, 4, 9), "bao-cao-quy-1.pdf"), ("quý 2/2027", D(2027, 7, 10), D(2027, 7, 10), "bao-cao-quy-2.pdf")],
        "Cam kết": [("Tổng kinh phí", 600 * TR), ("Doanh thu một năm", 500 * TR), ("Tháng ra mắt", "6/2027")]},
}


KY = {"B02": "quý 2/2027", "B03": "quý 1/2027", "B04": "quý 2/2027"}
# Phần viết bằng chữ. B04 cài một chỗ khác bảng: bảng ghi mốc M2 đã xong, báo cáo viết là chưa ra mắt.
BAO_CAO = {
    ("B02", "bao-cao-quy-1.pdf"): ["Bản thử đã hoàn thành ngày 28/1/2027.", "Bản chính thức đã ra mắt ngày 26/3/2027, sớm hơn kế hoạch."],
    ("B02", "bao-cao-quy-2.pdf"): ["Bản chính thức đã ra mắt và chạy ổn định từ cuối tháng 3.", "Việc mở rộng thêm lớp đang làm, đội đang tập huấn giáo viên cho các lớp mới.", "Khó khăn: hai buổi tập huấn phải dời lịch vì trùng tuần thi."],
    ("B03", "bao-cao-quy-1.pdf"): ["Đợt lắp hộp cảm biến đầu tiên đã xong ngày 12/4/2027, muộn hơn hạn vì hàng về chậm.", "Việc phát hành rộng rãi chưa bắt đầu.", "Khó khăn: nhà cung cấp báo giá cảm biến có thể tăng trong quý sau."],
    ("B04", "bao-cao-quy-1.pdf"): ["Đội đã thu âm đủ hai huyện, xong ngày 30/3/2027."],
    ("B04", "bao-cao-quy-2.pdf"): ["Bản cho trường học chưa ra mắt, mới chạy thử nội bộ và còn lỗi khi nhiều học sinh dùng cùng lúc.", "Khó khăn: phần thu âm tốn hơn dự tính vì phải thu lại ở ba xã."],
}


def _noi_dung(ma, ten):
    """Các dòng của một chứng từ hoặc báo cáo giả."""
    d = DU_AN[ma]
    if (ma, ten) in BAO_CAO:
        ky = next(x[0] for x in d["Báo cáo"] if x[3] == ten)
        return f"Báo cáo {ky} của dự án {ma}", BAO_CAO[ma, ten]
    if x := next((x for x in d["Cột mốc"] if x[4] == ten), None):
        return "Biên bản xác nhận cột mốc", [f"Cột mốc: {x[1]}.", f"Ngày xác nhận: {ngay(x[3])}."]
    if x := next((x for x in d["Giải ngân"] if x[7] == ten), None):
        return "Giấy báo chuyển tiền", [f"Nội dung: {x[0]}.", f"Số tiền chuyển: {tien(x[4])}.", f"Ngày chuyển: {ngay(x[5])}."]
    x = next(x for x in d["Chi tiêu"] if x[3] == ten)
    return "Hóa đơn", [f"Khoản chi: {x[1]}.", f"Số tiền: {tien(x[2])}.", f"Ngày: {ngay(x[0])}."]


def in_pdf_gia():
    """In mọi tờ trong một lần mở trình duyệt, rồi tách mỗi trang thành một tệp."""
    import pypdfium2
    from build_pack import in_pdf
    to = [(ma, t) for ma in DU_AN for t in sorted({x for ds in DU_AN[ma].values() for h in ds for x in h if isinstance(x, str) and x.endswith(".pdf")})]
    html = "".join(f'<section><p class="thu">TỜ GIẢ để thử Medaka, không phải giấy tờ thật</p><h1>{dau}</h1>' + "".join(f"<p>{c}</p>" for c in cau) + "</section>" for ma, t in to for dau, cau in [_noi_dung(ma, t)])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tam:
        p = Path(tam) / "gop.pdf"
        in_pdf('<html lang="vi"><head><meta charset="utf-8"/><style>@page{size:A5;margin:16mm}body{font:12pt/1.6 "Segoe UI",Arial,sans-serif}section{break-after:page}section:last-child{break-after:auto}h1{font-size:16pt}.thu{color:#a3231a}</style></head><body>' + html + "</body></html>", p)
        goc = pypdfium2.PdfDocument(str(p))
        if len(goc) != len(to):
            raise SystemExit(f"DỪNG: in ra {len(goc)} trang, cần {len(to)}")
        for i, (ma, t) in enumerate(to):
            mot = pypdfium2.PdfDocument.new()
            mot.import_pages(goc, [i])
            (DAY / "sample-reports" / ma).mkdir(parents=True, exist_ok=True)
            mot.save(str(DAY / "sample-reports" / ma / t))
            mot.close()
        goc.close()


def _bang(hang, ghi_chu, sua=None):
    """Bảng theo dõi .xlsx từ {trang: [hàng]}, kèm trang Ghi chú."""
    wb = Workbook()
    wb.remove(wb.active)
    for trang, cot in TRANG.items():
        w = wb.create_sheet(trang)
        w.append([c[1] for c in cot])
        for h in hang.get(trang, []):
            w.append(h)
        for hg in w.iter_rows():
            for o in hg:
                o.font, o.alignment = Font(name="Arial", size=10, bold=o.row == 1), Alignment(wrap_text=True, vertical="top")
                o.number_format = "dd/mm/yyyy" if isinstance(o.value, D) else "#,##0" if isinstance(o.value, (int, float)) else "General"
        for c in "ABCDEFGH"[:len(cot)]:
            w.column_dimensions[c].width = 24
        w.freeze_panes = "A2"
    g = wb.create_sheet("Ghi chú")
    g.column_dimensions["A"].width = 100
    for chu in ghi_chu:
        g.append([chu])
    g["A1"].fill, g["A1"].font = PatternFill("solid", start_color="FFE14D"), Font(name="Arial", bold=True)
    if sua:
        sua(wb)
    ra = io.BytesIO()
    wb.save(ra)
    return ra.getvalue()


def tao(ma, sua=None):
    """{tên tệp: nội dung}: bảng theo dõi, báo cáo bằng chữ và các chứng từ được nhắc trong bảng."""
    ten = {x for ds in DU_AN[ma].values() for h in ds for x in h if isinstance(x, str) and x.endswith(".pdf")}
    return {"theo-doi.xlsx": _bang(DU_AN[ma], ["DỮ LIỆU GIẢ, chỉ để thử Medaka. Không có dự án, khoản tiền hay người duyệt nào là thật."], sua), **{t: (DAY / "sample-reports" / ma / t).read_bytes() for t in sorted(ten)}}


def co_san(ma):
    """[(tên, nội dung)] của bộ báo cáo giả đã tạo sẵn. Đọc từ đĩa nên nộp hai lần là y hệt nhau."""
    return [(p.name, p.read_bytes()) for p in sorted((DAY / "sample-reports" / ma).iterdir())]


def _so(gt, te="VND"):
    """Giá trị trong sổ thành giá trị ô Excel: 'VND 420000000' -> 420000000, '2027-06' -> '6/2027'. te: loại tiền của dự án; số tiền ghi bằng loại khác thì giữ nguyên chữ."""
    if m := re.fullmatch(r"(\d{4})-(\d\d)", gt):
        return f"{int(m[2])}/{m[1]}"
    m = re.fullmatch(rf"(?:{te} )?(\d+(?:\.\d+)?)", gt)
    return float(m[1]) if m else gt


def mau_trong(d, lich=None, tieng="vi"):
    """Bảng theo dõi trống cho một dự án vừa được chọn, trang Cam kết điền sẵn từ hồ sơ gốc. d: SoTheoDoi.theo_doi(mã). lich: SoLich.lich(mã), có thì điền sẵn đợt tiền và hạn báo cáo đã duyệt.

    Hồ sơ ghi hai số khác nhau thì để trống ô đó và ghi cả hai ra trang Ghi chú, người phụ trách hỏi đội rồi điền.
    """
    ten, cam_ket, lech = {k: t for t, k in CAM_KET.items()}, [], []
    co_lich = lich and lich["lich"]
    te = lich["lich"]["tien_te"] if co_lich else "VND"
    san = {"Giải ngân": [[x["ten"], x["tien"], D.fromisoformat(x["ngay"])] for x in lich["dot"]], "Báo cáo": [[x["ten"], D.fromisoformat(x["han"])] for x in lich["ky"]]} if co_lich else {}
    for k, ds in d["cam_ket"].items():
        so = sorted({x["gia_tri"] for x in ds})
        cam_ket.append([ten[k], _so(so[0], te) if len(so) == 1 else None])
        if len(so) > 1:
            lech.append(f"{ten[k]}: hồ sơ gốc ghi " + " và ".join(f"{loi_van.gia_tri(k, x['gia_tri'])} ({x['noi']})" for x in ds) + ". Hỏi đội rồi điền vào trang Cam kết.")
    bang = _bang({"Cam kết": cam_ket, **san}, [f"Bảng theo dõi của {d['ho_so']}, {d['ten']}. Điền các trang trước, mỗi dòng một mục. Tên tệp trong cột chứng từ phải trùng tên tệp nộp kèm.",
                                       "Ngày ghi dạng ngày của Excel. Tiền chỉ ghi số, không ghi chữ “triệu”.",
                                       *([f"Trang Giải ngân và Báo cáo đã điền sẵn theo lịch được duyệt, số tiền tính bằng {te}. Đội điền thêm số đã nhận, ngày nhận và ngày nộp."] if co_lich else []), *lech])
    return bang_tieng.sang(bang, tieng, {t: 2 for t in TRANG if t != "Cam kết"})


if __name__ == "__main__":
    in_pdf_gia()
    for ma in DU_AN:
        (DAY / "sample-reports" / ma / "theo-doi.xlsx").write_bytes(tao(ma)["theo-doi.xlsx"])
