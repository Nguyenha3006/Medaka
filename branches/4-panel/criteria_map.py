"""Lập bảng đối chiếu tiêu chí với mục bằng chứng để người soát. Chạy: python criteria_map.py, ra criteria-map.md"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import build_pack as lap_ban  # noqa: E402

VI_SAO = {
    "technical_solution": "Nói cách làm, nơi thấy ý mới", "accuracy": "Số đo chất lượng của giải pháp", "demo_video": "Xem sản phẩm chạy thật", "active_users": "Có người dùng được sản phẩm",
    "registered_users": "Có người dùng được sản phẩm", "pain_points": "Vấn đề thật mà đội nhắm tới", "pilot_weeks": "Đã thử trong bối cảnh thật", "partner_schools": "Nơi dùng và khả năng làm lại",
    "classrooms": "Nơi dùng và khả năng làm lại", "expected_outcomes": "Giá trị và tác động đội hướng tới", "price_per_month": "Mô hình thu phí", "monthly_revenue": "Khả năng thương mại",
    "annual_revenue": "Khả năng thương mại", "total_budget": "Chi phí", "budget": "Chi phí", "so_thanh_vien": "Handbook tính nền tảng đội ngũ ở tiêu chí này", "launch_date": "Kế hoạch triển khai"}
CHUA_CO = {0: "quyền riêng tư, đạo đức, an toàn", 1: "giao diện, tốc độ, xử lý lỗi, mức tự chạy", 2: "người dùng mục tiêu, phụ thuộc bên ngoài", 3: "thị trường, tác động xã hội, môi trường"}


def lap(ma="hk-agents"):
    ch = lap_ban.chuong_trinh.muc("tieu-chi")
    ngay = ch.get("ngay_xac_nhan")
    ra = ["# Bảng đối chiếu tiêu chí", "", f"Trạng thái: **{ch['trang_thai']}**{', ngày ' + ngay if ngay else ''}. Sinh từ `config/criteria.json`; muốn đổi cách xếp thì sửa tệp đó rồi chạy lại `python criteria_map.py`.", "",
          "Cách xếp chỉ giúp giám khảo tìm bằng chứng nhanh, không ảnh hưởng tới điểm.", ""]
    for i, (t, x) in enumerate(zip(lap_ban.khuon.nap(ma)["tieu_chi"], ch[ma])):
        ra += [f"## {t['ten']} ({t['diem']} điểm)", "", f"Nguồn: {t['nguon']}. Tóm ý: {x['y']}.", "", "| Mục trong sổ | Vì sao xếp ở đây | Xác nhận |", "|---|---|---|"]
        ra += [f"| {lap_ban.TEN[k]} | {VI_SAO[k]} | {'Đồng ý' if ngay else ''} |" for k in x["truong"]]
        ra += ["", f"Handbook có nhắc nhưng máy chưa trích: {CHUA_CO[i]}. Giám khảo phải tự đọc tệp gốc.", ""]
    ra += ["## Chỗ dễ tranh luận", "", "- Độ chính xác đang ở tiêu chí đổi mới; cũng có thể xếp vào chức năng.", "- Số người dùng đang ở chức năng; cũng có thể xếp vào phù hợp bối cảnh hoặc giá trị kinh doanh.", ""]
    return "\n".join(ra)


if __name__ == "__main__":
    (Path(__file__).parent / "criteria-map.md").write_bytes(lap().encode())
