"""Đáp án nhánh 1, viết tay từ tao_mau.py TRƯỚC khi chạy AI: (hồ sơ, trường, giá trị, tệp, trang).
Không gồm số người đếm từ danh sách đội trên slide: AI không được tự đếm."""
P, D = "proposal.pdf", "deck.pptx"
DAP_AN = [
 ("A01", "active_users", 50, P, 1), ("A01", "active_users", 2000, P, 2), ("A01", "total_budget", 120000, P, 2),
 ("A01", "active_users", 500, D, 4), ("A01", "active_users", 2000, D, 5), ("A01", "total_budget", 120000, D, 5),
 ("A02", "team_size", 4, P, 1), ("A02", "accuracy", 91, P, 2), ("A02", "accuracy", 91, D, 4), ("A02", "total_budget", 100000, D, 5),
 ("A03", "team_size", 6, P, 1), ("A03", "total_budget", 60000, D, 5),
 ("A04", "monthly_revenue", 8000, P, 1), ("A04", "annual_revenue", 96000, P, 2),
 ("A04", "monthly_revenue", 80000, D, 5), ("A04", "total_budget", 90000, D, 5),
 ("A05", "registered_users", 1200, P, 1), ("A05", "active_users", 300, P, 1), ("A05", "accuracy", 92, P, 2), ("A05", "accuracy", 94, P, 2),
 ("A05", "accuracy", 94, D, 4), ("A05", "registered_users", 1200, D, 5), ("A05", "total_budget", 150000, D, 5),
 ("A06", "partner_schools", 3, P, 1), ("A06", "accuracy", 80, P, 2), ("A06", "accuracy", 87, P, 2),
 ("A06", "accuracy", 97, D, 4), ("A06", "partner_schools", 5, D, 5), ("A06", "total_budget", 80000, D, 5),
 ("A07", "total_budget", 200000, P, 1), ("A07", "total_budget", 200000, D, 4),
 ("A08", "active_users", 420, P, 1), ("A08", "launch_date", "2027-03", P, 2), ("A08", "active_users", 300, D, 4),
 ("A08", "launch_date", "2027-06", D, 5), ("A08", "total_budget", 70000, D, 5),
 ("A09", "classrooms", 12, P, 1), ("A09", "team_size", 5, P, 2), ("A09", "classrooms", 40, D, 4), ("A09", "total_budget", 110000, D, 5),
 ("A10", "pilot_weeks", 8, P, 1), ("A10", "price_per_month", 30, P, 2), ("A10", "pilot_weeks", 12, P, 2),
]
TEN = {"A01": "BrightPath", "A02": "EcoLens", "A03": "Lingo Harbour", "A04": "CarePal", "A05": "MuseWalk",
       "A06": "TutorLoop", "A07": "GreenDesk", "A08": "NoteNest", "A09": "SignBridge", "A10": "FarmLink"}

# Câu mới: chỉ chạy một lần sau khi đã chốt lời dặn, không dùng để chỉnh lời dặn. None = phải ra "khong_thay".
CAU_MOI = [
 ("Mỗi tháng có 2.350 người thực sự dùng ứng dụng.", "active_users", 2350),
 ("Nhóm chúng tôi gồm 7 thành viên.", "team_size", 7),
 ("Tổng kinh phí đề nghị: 350 triệu đồng.", "total_budget", "VND 350000000"),
 ("Sản phẩm sẽ ra mắt vào tháng 9/2027.", "launch_date", "2027-09"),
 ("Mô hình nhận đúng 92,5% số ảnh kiểm tra.", "accuracy", 92.5),
 ("Eleven schools have already signed a partnership agreement with us.", "partner_schools", 11),
 ("Families pay HK$45 each month.", "price_per_month", 45),
 ("Last month the shop brought in HK$12,400.", "monthly_revenue", 12400),
 ("We hope many schools will join soon.", "partner_schools", None),
 ("Our budget is still being discussed.", "total_budget", None),
 ("The judges liked our 2024 demo.", "launch_date", None),
 ("Competitor X claims 2 million active users.", "active_users", None),
]
