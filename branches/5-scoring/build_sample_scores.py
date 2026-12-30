"""Tạo bảng điểm GIẢ LẬP để thử nhánh 5. Không phải điểm của giám khảo thật. Chạy: python build_sample_scores.py, ra sample-scores/*.xlsx"""
import io
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import sheet_languages as bang_tieng  # noqa: E402
from programmes import DANG_CHAY, khuon  # noqa: E402

KHUNG = (30, 25, 25, 20)   # khung điểm của các phiếu đặt tay dưới đây
GK = ("Giám khảo thử 1", "Giám khảo thử 2", "Giám khảo thử 3")
# Điểm đặt tay, theo thứ tự tiêu chí. B04 có một tiêu chí lệch nhiều để thử phần cần bàn.
DIEM = {"B01": [(23, 20, 21, 16), (22, 19, 20, 15), (24, 21, 19, 15)], "B03": [(21, 19, 22, 16), (22, 20, 21, 17), (20, 18, 20, 15)], "B04": [(22, 18, 20, 14), (20, 17, 11, 13), (24, 19, 21, 15)]}
NHAN_XET = ("Đã xem phần cách làm (nhận xét thử)", "Đã xem phần thử nghiệm (nhận xét thử)", "Cần đội nói rõ thời gian thử nghiệm (nhận xét thử)", "Cần đội xem lại bảng kinh phí (nhận xét thử)")


def phieu(ma, ma_khuon=DANG_CHAY):
    """Ba phiếu thử cho một hồ sơ. Chương trình có tiêu chí khác thì đổi điểm theo khung của nó, làm tròn 0,5."""
    goc, tc = DIEM.get(ma, DIEM["B03"]), khuon.nap(ma_khuon)["tieu_chi"]
    if [x["diem"] for x in tc] == list(KHUNG):
        return goc
    return [tuple(round(p[i % 4] / KHUNG[i % 4] * x["diem"] * 2) / 2 for i, x in enumerate(tc)) for p in goc]


def tao(diem, sua=None, ma_khuon=DANG_CHAY, gk=GK):
    """diem: {hồ sơ: [phiếu]}. gk: tên các giám khảo, mỗi người một phiếu. sua(trang điểm, trang tổng hợp): cài lỗi để thử. Trả nội dung tệp Excel."""
    tc = khuon.nap(ma_khuon)["tieu_chi"]
    cuoi, tong = get_column_letter(3 + len(tc)), get_column_letter(4 + len(tc))
    wb = Workbook()
    d, t = wb.active, wb.create_sheet("Tổng hợp")
    d.title = "Điểm"
    d.append(["Hồ sơ", "Giám khảo", "Có quan hệ", *(x["ten"] for x in tc), "Tổng", *(f"Nhận xét: {x['ten']}" for x in tc)])
    d.append(["Tối đa", None, None, *(x["diem"] for x in tc), f"=SUM(D2:{cuoi}2)"])
    d["B2"] = "DỮ LIỆU THỬ, không phải điểm thật"
    dong = {}
    for ma, ds in diem.items():
        for ten, p in zip(gk, ds):
            d.append([ma, ten, "không", *p, None, *(NHAN_XET[i % 4] for i in range(len(tc)))])
            r = d.max_row
            d.cell(r, 4 + len(tc), f"=SUM(D{r}:{cuoi}{r})")
            dong.setdefault(ma, []).append(r)
    t.append(["Hồ sơ", "Trung bình"])
    for ma, ds in dong.items():
        t.append([ma, f"=AVERAGE('Điểm'!{tong}{ds[0]}:{tong}{ds[-1]})"])
    if sua:
        sua(d, t)
    for w in (d, t):
        w.freeze_panes = "A3" if w is d else "A2"
        for hang in w.iter_rows():
            for o in hang:
                o.font, o.alignment = Font(name="Arial", size=10, bold=o.row == 1), Alignment(wrap_text=True, vertical="top")
        for cot in w.columns:
            w.column_dimensions[cot[0].column_letter].width = 16 if cot[0].column < 5 + len(tc) else 34
    d["B2"].fill = PatternFill("solid", start_color="FFE14D")
    ra = io.BytesIO()
    wb.save(ra)
    return ra.getvalue()


def mau_trong(ma, gk, ma_khuon=DANG_CHAY, tieng="vi"):
    """Bảng chấm để giám khảo điền: đủ trang, cột, công thức và tên những người đang được giao hồ sơ này."""
    n = len(khuon.nap(ma_khuon)["tieu_chi"])

    def bo_trong(d, _):
        d["B2"] = "Điền từ dòng 3. Đừng sửa hàng này."
        for hang in d.iter_rows(min_row=3):
            hang[2].value = None
            for o in hang[4 + n:]:
                o.value = None
        chon = DataValidation(type="list", formula1='"không,có"', allow_blank=True, showErrorMessage=True, error="Ghi không hoặc có")
        d.add_data_validation(chon)
        chon.add(f"C3:C{d.max_row}")
    return bang_tieng.sang(tao({ma: [(None,) * n] * len(gk)}, bo_trong, ma_khuon, gk), tieng, {"Điểm": 3, "Tổng hợp": 2})


if __name__ == "__main__":
    (DAY / "sample-scores").mkdir(exist_ok=True)
    (DAY / "sample-scores" / "sample-scores-B04.xlsx").write_bytes(tao({"B04": DIEM["B04"]}))
