"""Dựng hai tệp PDF của bài tập chấm giả lập, bản tiếng Việt và bản tiếng Anh. Chạy: python build_practice.py (cần Chrome hoặc Edge)."""
import sys
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
from build_pack import in_pdf  # noqa: E402

B = "bang"
BAI = {
    "lab-corner-vi.pdf": ("vi", "Hồ sơ giả lập để tập chấm, không phải hồ sơ thật", [
        ("Góc Thí Nghiệm", ["Học sinh làm thí nghiệm khoa học an toàn bằng đồ có sẵn ở nhà, có điện thoại chỉ từng bước."],
         "Vấn đề", ["Một phòng thí nghiệm dùng chung cho 900 học sinh.", "Khảo sát 14 giáo viên ở hai trường: mỗi học kỳ học sinh chỉ được tự làm 2 thí nghiệm.", "Giáo viên ngại cho làm ở nhà vì không ai nhắc các em khi thao tác sai."]),
        ("Cách làm", ["Học sinh đặt điện thoại trước bàn. Ứng dụng nhìn qua camera, nhận ra dụng cụ rồi đọc bước tiếp theo.", "Thiếu kính bảo hộ hoặc để lửa gần giấy thì ứng dụng dừng lại và gọi người lớn.", "Hình quay được xử lý trên điện thoại, không gửi đi đâu.", "Giáo viên nhận một trang tóm tắt: em nào đã làm, dừng ở bước nào."],
         "Kết quả mong đợi", ["Mỗi học kỳ học sinh tự làm được 6 thí nghiệm."]),
        ("Đã thử", ["Chạy 6 tuần ở một trường, hai lớp 8, từ 5/10/2026 đến 13/11/2026.", "61 em bắt đầu, 48 em làm đủ các bài.", "Ứng dụng nhận đúng dụng cụ 94%.", "Không có tai nạn nào trong thời gian thử."],
         "Lời giáo viên", ["“Các em hỏi nhiều hơn hẳn trong giờ học.” Giáo viên lớp 8"]),
        ("Kinh phí và đội ngũ", [(B, ("Khoản", "Số tiền (HKD)"), [("Bộ dụng cụ cho mượn", "60.000"), ("Viết ứng dụng", "90.000"), ("Tập huấn giáo viên", "30.000"), ("Tổng", "180.000")]), "Trường học dùng miễn phí."],
         "Đội ngũ", ["Người A, giáo viên Khoa học, soạn các thí nghiệm.", "Người B, lập trình viên, viết ứng dụng.", "Người C, sinh viên, làm việc với trường thử."]),
    ]),
    "lab-corner.pdf": ("en", "Made-up application for scoring practice, not a real one", [
        ("Lab Corner", ["Pupils do safe science experiments with things they have at home, and a phone guides each step."],
         "Industry pain points", ["One laboratory is shared by 900 pupils.", "We asked 14 teachers in two schools: pupils do only 2 experiments by themselves each term.", "Teachers avoid home experiments because nobody warns a pupil who makes a wrong move."]),
        ("Technical solution", ["The pupil puts a phone in front of the table. The app looks through the camera, names the tools and reads out the next step.", "With no safety goggles, or a flame near paper, the app stops and calls an adult.", "Video is processed on the phone and is not sent anywhere.", "The teacher gets a one-page summary: who took part, and at which step each pupil stopped."],
         "Expected outcomes and value", ["Each pupil does 6 experiments a term."]),
        ("Pilot", ["6 weeks in one school, two Secondary 2 classes, from 5 October 2026 to 13 November 2026.", "61 pupils started and 48 finished every task.", "The app names the right tool 94% of the time.", "There were no accidents during the pilot."],
         "From a teacher", ["“They ask far more questions in class.” Secondary 2 teacher"]),
        ("Budget and team", [(B, ("Item", "Amount (HKD)"), [("Tool kits to lend", "60,000"), ("App development", "90,000"), ("Teacher training", "30,000"), ("Total", "180,000")]), "Schools use it free of charge."],
         "Team", ["Person A, science teacher, writes the experiments.", "Person B, developer, builds the app.", "Person C, university student, works with the pilot school."]),
    ]),
}
KIEU = """@page{size:210mm 168mm;margin:0}body{margin:0;font:13.5pt/1.65 "Segoe UI",Arial,sans-serif;color:#241c42}section{box-sizing:border-box;height:167mm;padding:15mm 20mm 14mm;break-after:page;position:relative}
section:last-child{break-after:auto}h1{font-size:27pt;line-height:1.2;margin:0 0 5mm;color:#1f5f57}h2{font-size:16pt;margin:8mm 0 3mm;color:#1f5f57}p{margin:0 0 3.2mm}.thu{position:absolute;left:20mm;bottom:9mm;margin:0;font-size:10pt;color:#a3231a}
table{border-collapse:collapse;width:100%;margin:0 0 4mm}td,th{border-bottom:1px solid #b9d2cd;padding:1.5mm 0;text-align:left}td:last-child,th:last-child{text-align:right}tr:last-child td{font-weight:700}"""


def _doan(x):
    if isinstance(x, tuple):
        return "<table><tr>" + "".join(f"<th>{o}</th>" for o in x[1]) + "</tr>" + "".join("<tr>" + "".join(f"<td>{o}</td>" for o in h) + "</tr>" for h in x[2]) + "</table>"
    return f"<p>{x}</p>"


if __name__ == "__main__":
    for ten, (tieng, thu, trang) in BAI.items():
        than = "".join(f"<section><h1>{a}</h1>{''.join(map(_doan, b))}<h2>{c}</h2>{''.join(map(_doan, d))}<p class=thu>{thu}</p></section>" for a, b, c, d in trang)
        in_pdf(f'<html lang="{tieng}"><head><meta charset="utf-8"/><title>{trang[0][0]}</title><style>{KIEU}</style></head><body>{than}</body></html>', DAY / "practice" / ten)
