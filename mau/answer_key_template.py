"""Mẫu đáp án cho người viết hồ sơ thử, và phần đổi bản đã điền thành dap-an.json. Không gọi AI.

python answer_key_template.py tao                 ghi answer-key-template.xlsx (bản trống, có hướng dẫn 1 trang)
python answer_key_template.py nhap <thư mục>      đọc <thư mục>/dap-an.xlsx và <thư mục>/ho-so/<mã>/*, kiểm từng dòng, ghi dap-an.json
"""
import json
import re
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
from ai_doc import tach_trang  # noqa: E402
from doc_tep import doc_tep  # noqa: E402
from so import gon, ra_so  # noqa: E402

# Tên hiện cho người điền: (trường, kiểu, cách ghi, ví dụ)
SO_LIEU = {
 "Số người đang dùng": ("active_users", "so", "Người thật sự dùng sản phẩm. Mục tiêu tương lai cũng ghi, mỗi con số một dòng.", "1.860"),
 "Số người đăng ký": ("registered_users", "so", "Người đã tạo tài khoản, dù có dùng hay không.", "4.300"),
 "Độ chính xác (%)": ("accuracy", "phan_tram", "Độ chính xác của mô hình hoặc hệ thống. Bỏ dấu %.", "88,5"),
 "Số thành viên": ("so_thanh_vien", "so", "Chỉ ghi khi tệp viết rõ con số. Đừng tự đếm tên.", "4"),
 "Tên một thành viên": ("danh_sach_thanh_vien", "chu", "Mỗi người một dòng. Không ghi cố vấn, người hướng dẫn, đối tác.", "Nguyễn Văn An"),
 "Doanh thu một tháng": ("monthly_revenue", "tien", "Chọn thêm đơn vị tiền ở cột bên cạnh.", "18"),
 "Doanh thu một năm": ("annual_revenue", "tien", "Chọn thêm đơn vị tiền.", "420"),
 "Tổng kinh phí": ("total_budget", "tien", "Tổng tiền dự án hoặc tổng tiền xin hỗ trợ. Không ghi từng khoản nhỏ.", "480"),
 "Số trường hợp tác": ("partner_schools", "so", "Số trường đang phối hợp với đội.", "14"),
 "Số lớp đang dùng": ("classrooms", "so", "Số lớp học đang dùng sản phẩm.", "26"),
 "Số tuần thử nghiệm": ("pilot_weeks", "so", "Đợt thử kéo dài mấy tuần.", "10"),
 "Giá mỗi tháng": ("price_per_month", "tien", "Giá khách hàng trả mỗi tháng. Chọn thêm đơn vị tiền.", "39.000"),
 "Tháng ra mắt": ("launch_date", "thang", "Tháng sản phẩm ra mắt. Ghi tháng/năm.", "4/2027"),
}
DON_VI = {"đồng": ("VND", 1), "nghìn đồng": ("VND", 10**3), "triệu đồng": ("VND", 10**6), "tỷ đồng": ("VND", 10**9),
          "HKD": ("HKD", 1), "nghìn HKD": ("HKD", 10**3), "triệu HKD": ("HKD", 10**6)}
# Loại lỗi: (loại, chỉ tiêu cố định hoặc None nếu lấy ở cột "Số liệu nào", giải thích)
LOI = {
 "Hai số mâu thuẫn": ("mau_thuan", None, "Cùng một thứ, cùng thời điểm (hoặc cả hai nơi đều không ghi thời điểm) mà hai số khác nhau."),
 "Hai số lệch, một nơi thiếu thời điểm": ("can_hoi", None, "Hai số khác nhau nhưng chỉ một nơi ghi tháng năm, nên chưa chắc là sai."),
 "Số người khác danh sách tên": ("mau_thuan", "so_thanh_vien", "Ví dụ ghi 6 người mà chỉ kể 5 tên."),
 "Đội quá 5 người": ("dieu_kien", "so_thanh_vien", "Thể lệ cho tối đa 5 người, không tính người hướng dẫn."),
 "Bảng kinh phí cộng sai": ("tong_sai", "budget", "Cộng các khoản không ra dòng tổng."),
 "Một khoản kinh phí ghi hai lần": ("trung_dong", "budget", "Cùng tên khoản, cùng số tiền."),
 "Trùng email với hồ sơ khác": ("trung_ho_so", "contact", "Ghi một dòng, điền mã hồ sơ kia vào cột cuối."),
 "Có chữ ẩn": ("chu_an", "hidden_text", "Chữ trùng màu nền hoặc nhỏ tới mức không đọc được."),
 "Lỗi khác": ("khac", None, "Lỗi bạn cài mà không thuộc loại nào ở trên. Tả rõ ở cột mô tả."),
}
PHAN = {"Slide có giới thiệu đội": "basic_information", "Slide có nêu vấn đề": "pain_points", "Slide có giải pháp": "technical_solution",
        "Slide có kết quả mong đợi": "expected_outcomes"}
COT_1 = ["Mã hồ sơ", "Tên dự án", *PHAN, "Có link video demo", "Hồ sơ sạch?", "Người viết", "Người kiểm lại"]
COT_2 = ["Mã hồ sơ", "Tên tệp", "Trang", "Số liệu", "Giá trị", "Đơn vị tiền", "Chép nguyên văn câu hoặc hàng của bảng"]
COT_3 = ["Mã hồ sơ", "Loại lỗi", "Số liệu nào", "Nơi thứ nhất (tệp, trang)", "Nơi thứ hai (tệp, trang)", "Mô tả ngắn", "Hồ sơ còn lại (nếu trùng email)"]
VD_1 = ["VD", "Sách Nói Bản Em", "Có", "Có", "Có", "Có", "Có", "Không", "An", "Bình"]
VD_2 = [["VD", "thuyet-minh.pdf", 3, "Số người đang dùng", "1.250", None, "Tháng 10/2026 có 1.250 em mở ứng dụng mỗi tuần."],
        ["VD", "thuyet-minh.pdf", 9, "Tổng kinh phí", "320", "triệu đồng", "Tổng cộng 320"]]
VD_3 = ["VD", "Hai số mâu thuẫn", "Tổng kinh phí", "thuyet-minh.pdf, trang 9", "slide.pptx, trang 6", "PDF ghi 320 triệu, slide ghi 350 triệu", None]
HUONG_DAN = [
 ("t", "Hướng dẫn viết hồ sơ thử và điền đáp án"),
 ("p", "Mục đích: đo xem Medaka đọc đúng tới đâu trên hồ sơ mà người làm hệ thống chưa từng thấy. Đáp án của bạn là chuẩn để chấm."),
 ("h", "Trước khi viết"),
 ("d", "Bịa toàn bộ: tên người, tên trường, email, số liệu. Không dùng hồ sơ hay thông tin thật, vì tệp sẽ được gửi cho dịch vụ AI bên ngoài. Email dùng đuôi @example.com."),
 ("d", "Viết 5 hồ sơ, mã C01 đến C05. Mỗi hồ sơ gồm một PDF 10–15 trang và một tệp slide PPTX, có vài bảng số liệu."),
 ("d", "Viết theo cách tự nhiên của bạn. Đừng xem hồ sơ thử cũ hay kết quả chạy cũ, và đừng cho Medaka chạy thử trước."),
 ("d", "Ít nhất 1 hồ sơ sạch hoàn toàn, không cài lỗi nào. Các hồ sơ còn lại tự chọn số lỗi và loại lỗi."),
 ("d", "Chữ trong PDF phải bôi đen được, không phải ảnh chụp hay bản quét."),
 ("h", "Điền đáp án, theo 3 trang tính"),
 ("s", "1. Trang “1 Hồ sơ”: mỗi hồ sơ một dòng. Mở slide ra xem rồi chọn Có hoặc Không."),
 ("s", "2. Trang “2 Số liệu”: đi từng trang của PDF và slide. Gặp số liệu nào có trong danh sách thì ghi một dòng. Cùng một số xuất hiện ở 3 trang thì ghi 3 dòng."),
 ("s", "3. Trang “3 Lỗi cài sẵn”: mỗi lỗi bạn cố ý cài ghi một dòng. Lỗi thiếu phần trong slide và thiếu video đã có ở trang 1, không cần ghi lại."),
 ("s", "4. Nhờ một người khác mở tệp và kiểm lại từng dòng, rồi ghi tên vào cột “Người kiểm lại”."),
 ("h", "Dễ nhầm"),
 ("d", "Trang là thứ tự trang khi mở tệp (trang đầu là 1), không phải số in ở chân trang."),
 ("d", "Số của đối thủ, của thị trường hay ví dụ thì không ghi, vì không phải số của đội."),
 ("d", "Cột chép nguyên văn: sao chép thẳng từ tệp rồi dán vào, đừng gõ lại."),
 ("d", "Ô màu vàng là ô cần điền. Dòng “VD” màu xám là ví dụ, cứ để nguyên. Nghĩa của từng số liệu và loại lỗi nằm ở trang “Danh mục”."),
 ("h", "Nộp lại"),
 ("p", "Một thư mục gồm tệp đáp án này, đặt tên dap-an.xlsx, và thư mục ho-so chứa C01, C02… Đáp án được lưu lại trước khi chạy AI và không sửa sau khi thấy kết quả."),
]

CHU, VANG = "Arial", PatternFill("solid", fgColor="FFF9DB")
KE = Border(*[Side(style="thin", color="D0D0D0")] * 4)
SO_DONG = {"1 Hồ sơ": 10, "2 Số liệu": 400, "3 Lỗi cài sẵn": 60}


def _bang(wb, ten, cot, rong, vi_du, chon):
    ws = wb.create_sheet(ten)
    for i, (c, r) in enumerate(zip(cot, rong), 1):
        o = ws.cell(1, i, c)
        o.font, o.fill, o.border = Font(name=CHU, size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="2F4B66"), KE
        o.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[o.column_letter].width = r
    ws.row_dimensions[1].height = 42
    for y, hang in enumerate(vi_du, 2):
        for x, v in enumerate(hang, 1):
            o = ws.cell(y, x, v)
            o.font, o.border, o.alignment = Font(name=CHU, size=10, italic=True, color="808080"), KE, Alignment(wrap_text=True, vertical="top")
    dau = len(vi_du) + 2
    cuoi = dau + SO_DONG[ten] - 1
    for y in range(dau, cuoi + 1):
        for x in range(1, len(cot) + 1):
            o = ws.cell(y, x)
            o.font, o.fill, o.border, o.alignment = Font(name=CHU, size=10), VANG, KE, Alignment(wrap_text=True, vertical="top")
            o.number_format = "@"  # để Excel không đổi 4/2027 thành ngày, 1.860 thành 1,86
    for x, nguon in chon.items():
        dv = DataValidation(type="list", formula1=nguon, allow_blank=True, showErrorMessage=True, errorTitle="Chọn trong danh sách", error="Bấm mũi tên bên phải ô để chọn.")
        ws.add_data_validation(dv)
        dv.add(f"{x}{dau}:{x}{cuoi}")
    ws.freeze_panes = "B2"
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToHeight = "landscape", 9, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    return ws


def tao(p=DAY / "answer-key-template.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.title = "Hướng dẫn"
    ws.column_dimensions["A"].width, ws.sheet_view.showGridLines = 100, False
    for y, (k, s) in enumerate(HUONG_DAN, 1):
        o = ws.cell(y, 1, ("• " if k == "d" else "") + s)
        o.font = Font(name=CHU, size=16 if k == "t" else 12 if k == "h" else 11, bold=k in "th", color="2F4B66" if k in "th" else "222222")
        o.alignment = Alignment(wrap_text=True, vertical="center", indent=1 if k in "ds" else 0)
        ws.row_dimensions[y].height = {"t": 30, "h": 26}.get(k, 17 * -(-len(s) // 98) + 3)
    ws.page_setup.paperSize, ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr.fitToPage = 9, 1, True

    n1, n2, n3 = len(SO_LIEU), len(LOI), len(DON_VI)
    co = '"Có,Không"'
    _bang(wb, "1 Hồ sơ", COT_1, [10, 26, 14, 14, 14, 14, 14, 12, 16, 16], [VD_1], dict.fromkeys("CDEFGH", co))
    _bang(wb, "2 Số liệu", COT_2, [10, 22, 8, 24, 20, 14, 70], VD_2, {"D": f"'Danh mục'!$A$2:$A${n1 + 1}", "F": f"'Danh mục'!$G$2:$G${n3 + 1}"})
    _bang(wb, "3 Lỗi cài sẵn", COT_3, [10, 34, 24, 28, 28, 48, 20], [VD_3], {"B": f"'Danh mục'!$E$2:$E${n2 + 1}", "C": f"'Danh mục'!$A$2:$A${n1 + 1}"})
    dm = wb.create_sheet("Danh mục")
    cot = [("Số liệu", 24, list(SO_LIEU)), ("Cách ghi", 62, [v[2] for v in SO_LIEU.values()]), ("Ví dụ giá trị", 16, [v[3] for v in SO_LIEU.values()]), ("", 3, []),
           ("Loại lỗi", 36, list(LOI)), ("Nghĩa là", 62, [v[2] for v in LOI.values()]), ("Đơn vị tiền", 14, list(DON_VI))]
    for x, (ten, r, ds) in enumerate(cot, 1):
        for y, v in enumerate([ten, *ds], 1):
            o = dm.cell(y, x, v)
            o.font, o.alignment = Font(name=CHU, size=10, bold=y == 1), Alignment(wrap_text=True, vertical="top")
        dm.column_dimensions[dm.cell(1, x).column_letter].width = r
    dm.freeze_panes, dm.page_setup.orientation, dm.page_setup.paperSize, dm.page_setup.fitToHeight = "A2", "landscape", 9, 0
    dm.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(p)
    print("đã ghi", p.name)


def _gia_tri(ten, gt, don_vi):
    """Giá trị dạng dap-an.json, hoặc ValueError kèm lý do người điền hiểu được."""
    _, kieu, _, vd = SO_LIEU[ten]
    if kieu == "chu":
        return gt
    if kieu == "thang":
        m = re.fullmatch(r"(?:tháng\s*)?(\d{1,2})\s*[/-]\s*(20\d\d)", gt, re.I)
        if not m or not 1 <= int(m[1]) <= 12:
            raise ValueError(f"tháng phải ghi như {vd}")
        return f"{m[2]}-{int(m[1]):02d}"
    x = ra_so(gt.rstrip("% ")) if kieu == "phan_tram" else ra_so(gt)
    if x is None:
        raise ValueError(f"'{gt}' không phải số, ghi như {vd}")
    if kieu != "tien":
        return str(x)
    if don_vi not in DON_VI:
        raise ValueError("chưa chọn đơn vị tiền")
    te, he = DON_VI[don_vi]
    x = round(x * he, 6)
    return f"{te} {int(x) if x == int(x) else x}"


def _hang(wb, ten, cot):
    """Các dòng đã điền: (số dòng trong Excel, {cột: chữ}). Bỏ dòng ví dụ và dòng trống."""
    ws = wb[ten]
    if [ws.cell(1, i).value for i in range(1, len(cot) + 1)] != cot:
        raise SystemExit(f"DỪNG: tiêu đề cột ở trang '{ten}' đã bị đổi")
    for y, h in enumerate(ws.iter_rows(min_row=2, max_col=len(cot), values_only=True), 2):
        h = [gon(int(v) if isinstance(v, float) and v == int(v) else v) if v is not None else "" for v in h]
        if any(h) and h[0].upper() != "VD":
            yield y, dict(zip(cot, h))


def nhap(thu_muc):
    """Trả (đáp án, danh sách chỗ cần sửa). Có chỗ cần sửa thì chưa ghi gì."""
    thu_muc = Path(thu_muc)
    wb, sai = load_workbook(thu_muc / "dap-an.xlsx", data_only=True), []
    bao = lambda trang, y, s: sai.append(f"Trang '{trang}', dòng {y}: {s}")  # noqa: E731
    phang = lambda s: gon(s.replace("|", " "))  # noqa: E731
    ten, sach, truong, loi, khac, chu = {}, set(), [], [], [], {}

    for y, h in _hang(wb, "1 Hồ sơ", COT_1):
        ma, tm = h["Mã hồ sơ"], thu_muc / "ho-so" / h["Mã hồ sơ"]
        if not ma or ma in ten or not tm.is_dir():
            bao("1 Hồ sơ", y, f"mã '{ma}' trống, bị lặp, hoặc không có thư mục ho-so/{ma}")
            continue
        ten[ma] = h["Tên dự án"]
        for p in sorted(tm.iterdir()):
            chu[ma, p.name] = {t["trang"]: phang(t["chu"]) for t in tach_trang(doc_tep(p))}
        for c in ("Tên dự án", "Người viết", "Người kiểm lại"):
            if not h[c]:
                bao("1 Hồ sơ", y, f"chưa điền '{c}'")
        for c in [*PHAN, "Có link video demo", "Hồ sơ sạch?"]:
            if h[c] not in ("Có", "Không"):
                bao("1 Hồ sơ", y, f"cột '{c}' phải chọn Có hoặc Không")
        co_slide = any(m == ma and t.lower().endswith(".pptx") for m, t in chu)
        loi += [[ma, "thieu", p] for c, p in PHAN.items() if co_slide and h[c] == "Không"]
        loi += [[ma, "dieu_kien", "video"]] * (h["Có link video demo"] == "Không") + [[ma, "dieu_kien", "de_an_ppt"]] * (not co_slide)
        if h["Hồ sơ sạch?"] == "Có":
            sach.add(ma)

    for y, h in _hang(wb, "2 Số liệu", COT_2):
        ma, tep, cau = h["Mã hồ sơ"], h["Tên tệp"], phang(h[COT_2[-1]])
        if ma not in ten or (ma, tep) not in chu:
            bao("2 Số liệu", y, f"không có tệp '{tep}' trong hồ sơ '{ma}'")
            continue
        trang = int(h["Trang"]) if h["Trang"].isdigit() else None
        if trang not in chu[ma, tep]:
            bao("2 Số liệu", y, f"tệp '{tep}' không có trang '{h['Trang']}', hoặc trang đó không có chữ")
        elif not cau or cau not in chu[ma, tep][trang]:
            o_dau = [n for n, s in chu[ma, tep].items() if cau and cau in s]
            bao("2 Số liệu", y, "câu chép không có ở trang này" + (f", nhưng có ở trang {', '.join(map(str, o_dau))}" if o_dau else ""))
        if h["Số liệu"] not in SO_LIEU:
            bao("2 Số liệu", y, "chưa chọn loại số liệu")
            continue
        try:
            gt = _gia_tri(h["Số liệu"], h["Giá trị"], h["Đơn vị tiền"])
            if not gt:
                raise ValueError("chưa điền giá trị")
        except ValueError as e:
            bao("2 Số liệu", y, str(e))
            continue
        muc = [ma, SO_LIEU[h["Số liệu"]][0], gt, tep, trang]
        if muc not in truong:
            truong.append(muc)

    for y, h in _hang(wb, "3 Lỗi cài sẵn", COT_3):
        ma, kieu = h["Mã hồ sơ"], LOI.get(h["Loại lỗi"])
        if ma not in ten or not kieu:
            bao("3 Lỗi cài sẵn", y, f"mã hồ sơ '{ma}' không có ở trang 1, hoặc chưa chọn loại lỗi")
            continue
        loai, chi_tieu = kieu[0], kieu[1] or SO_LIEU.get(h["Số liệu nào"], [None])[0]
        if loai == "khac":
            khac.append([ma, h["Mô tả ngắn"]])
            if not h["Mô tả ngắn"]:
                bao("3 Lỗi cài sẵn", y, "lỗi khác thì phải tả ở cột mô tả")
            continue
        if not chi_tieu:
            bao("3 Lỗi cài sẵn", y, "chưa chọn số liệu nào bị lệch")
            continue
        cap = [ma]
        if loai == "trung_ho_so":
            kia = h[COT_3[-1]]
            if kia not in ten or kia == ma:
                bao("3 Lỗi cài sẵn", y, "điền mã hồ sơ trùng email vào cột cuối")
            cap.append(kia)
        loi += [x for x in ([m, loai, chi_tieu] for m in cap) if x not in loi]
    sai += [f"Hồ sơ {ma} ghi là sạch nhưng vẫn có lỗi: {', '.join(x[2] for x in loi if x[0] == ma) or 'lỗi khác'}" for ma in sorted(sach) if ma in {x[0] for x in loi + khac}]
    if not sach:
        sai.append("Chưa có hồ sơ sạch nào")
    return {"ten": ten, "loi": loi, "loi_khac": khac, "truong": truong}, sai


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["tao"]:
        tao()
    elif sys.argv[1:2] == ["nhap"] and len(sys.argv) == 3:
        dap, sai = nhap(sys.argv[2])
        if sai:
            sys.exit(f"CHƯA GHI: có {len(sai)} chỗ cần sửa\n" + "\n".join(sai))
        (Path(sys.argv[2]) / "dap-an.json").write_bytes((json.dumps(dap, ensure_ascii=False, indent=1) + "\n").encode())
        print(f"Đã ghi dap-an.json: {len(dap['ten'])} hồ sơ, {len(dap['truong'])} mục số liệu, {len(dap['loi'])} lỗi, {len(dap['loi_khac'])} lỗi khác")
    else:
        sys.exit(__doc__)
