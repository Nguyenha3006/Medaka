"""Danh sách giám khảo GIẢ LẬP để thử bước Phân công. Mọi tên, đơn vị và email đều bịa. Có hai người cài sẵn quan hệ với B04 để xem máy có nhắc không."""
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

DS = [
    {"ten": "Giám khảo thử 1", "don_vi": "Trường Đại học Giả lập Một", "email": "gk1@giam-khao.test", "chuyen_mon": "giáo dục, học sinh, nhận dạng giọng nói", "khai_bao": "Không"},
    {"ten": "Giám khảo thử 2", "don_vi": "Viện Nghiên cứu Giả lập", "email": "gk2@giam-khao.test", "chuyen_mon": "cảm biến, phần mềm, kinh phí", "khai_bao": "Không"},
    {"ten": "Giám khảo thử 3", "don_vi": "Quỹ Đầu tư Giả lập", "email": "gk3@giam-khao.test", "chuyen_mon": "doanh thu, thử nghiệm, người dùng", "khai_bao": "Không"},
    {"ten": "Giám khảo thử 4", "don_vi": "Trường Đại học Giả lập Hai", "email": "gk4@giam-khao.test", "chuyen_mon": "tiếng Tày, tiếng Nùng", "khai_bao": "Từng hướng dẫn một thành viên của hồ sơ B04"},
    {"ten": "Giám khảo thử 5", "don_vi": "Công ty Giả lập", "email": "gk5@giam-khao.test", "chuyen_mon": "ứng dụng, giáo viên", "khai_bao": "Là cố vấn của một đội trong vòng này, chưa nhớ mã hồ sơ"},
]


def mau_trong(tieng="vi"):
    """Bảng giám khảo để điền: hàng tên cột và một dòng ví dụ, dòng đó xóa đi khi dùng."""
    import sheet_languages as bang_tieng
    from assignment_ledger import COT
    wb = Workbook()
    w = wb.active
    w.title = "Giám khảo"
    w.append(list(COT.values()))
    w.append(["Ví dụ: Nguyễn Văn A (xóa dòng này)", "Trường B", "a@truong-b.example", "giáo dục, phần mềm", "Không"])
    for o in (*w[1], *w[2]):
        o.font, o.alignment = Font(name="Arial", size=10, bold=o.row == 1, italic=o.row == 2), Alignment(wrap_text=True, vertical="top")
        w.column_dimensions[o.column_letter].width = 30
    ra = io.BytesIO()
    wb.save(ra)
    return bang_tieng.sang(ra.getvalue(), tieng)


def giao_thu(so, ma, nguoi="Người thử", ten=("Giám khảo thử 1", "Giám khảo thử 2", "Giám khảo thử 3")):
    """Dùng trong bài thử: nạp danh sách giả lập rồi giao ba người đầu cho một hồ sơ đã duyệt bộ tài liệu."""
    co = {x["khoa"] for x in so.cac_giam_khao()}
    so.ghi_giam_khao([x for x in DS if x["ten"].casefold() not in co], nguoi, True)
    p = so.phan_cong(ma)
    chon = {x["khoa"]: "chạy thử" if x["lien_quan"] else None for x in p["giam_khao"] if x["ten"] in ten}
    return so.giao(ma, p["phien_ban"], p["bam"], chon, nguoi)
