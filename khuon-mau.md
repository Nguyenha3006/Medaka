# Medaka: khuôn quy trình chung và cách cá nhân hóa

Bản 1, ngày 25/12/2026. Bản chạy thử: thư mục `khuon/`.

> **Một câu:** mọi khách hàng dùng chung một xương sống 8 bước; mỗi khách hàng có một tệp quy tắc riêng, quy tắc nào cũng ghi rõ lấy từ đoạn nào trong thể lệ của họ.

## 1. Bằng chứng: khuôn này đã tồn tại ngoài đời

Quỹ TSSSU của Hong Kong hỗ trợ công ty khởi nghiệp từ 6 đại học. Chính phủ (ITC) viết khung chung, từng trường viết quy định riêng, và khi hai bên khác nhau thì khung chung thắng. ITC cho phép trường đặt thêm điều kiện (đoạn 6) và thêm tiêu chí (đoạn 15).

| | Khung chung ITC | HKUST | CUHK |
|---|---|---|---|
| Tuổi công ty (nhánh TSSSU-O) | tối đa 2 năm | giữ nguyên | giữ nguyên |
| Trần tiền mỗi năm (TSSSU-O) | 1,5 triệu HK$ | giữ nguyên | **600 nghìn HK$** |
| Cổ phần | trường tự quyết | người của trường giữ **từ 10%** | thành viên đang hoạt động giữ **trên 50%** |
| Mức sẵn sàng công nghệ | không nêu | không nêu | **TRL 4**, y tế TRL 3 |
| Trọng số công nghệ | không nêu | **30%** | **40%** |
| Trọng số tác động xã hội | không nêu | **15%** | **5%** |
| Hồ sơ thiếu | không nêu | không nêu rõ | **không xử lý** |
| Cho biết lý do trượt | không nêu | **không** | không nêu |

Vậy cùng một chương trình mà hai trường vẫn xét khác nhau. Đây là lý do cần cá nhân hóa, và cũng là lý do không nên viết phần mềm riêng cho từng trường.

## 2. Xương sống 8 bước

Rút ra từ TSSSU, Horizon Europe, SV_STARTUP và cuộc thi này. Không phải nơi nào cũng có đủ 8 bước.

| Bước | Luôn giống nhau | Khách hàng tự chỉnh |
|---|---|---|
| 1. Công bố thể lệ | Soát thể lệ xem có thiếu hoặc tự mâu thuẫn | Nội dung thể lệ |
| 2. Nhận hồ sơ | Ghi thời điểm nhận, liệt kê tệp | Kênh nộp, định dạng, xử lý nộp trễ |
| 3. Kiểm tra điều kiện | Mỗi kết luận kèm nguồn | Danh sách điều kiện, hạn bổ sung |
| 4. Phân người chấm | Chặn người có xung đột lợi ích | Số người chấm, định nghĩa xung đột |
| 5. Chấm độc lập | Điểm phải đi kèm lý do | Tiêu chí, trọng số, thang điểm, điểm sàn |
| 6. Thống nhất | Chỉ ra chỗ chấm lệch nhau | Lấy trung bình hay thảo luận, có phỏng vấn không |
| 7. Báo kết quả | Người duyệt rồi mới gửi | Đội được biết gì, có được khiếu nại không |
| 8. Theo dõi sau giải | Nhắc hạn, đối chiếu mốc với minh chứng | Loại báo cáo, đợt giải ngân |

## 3. Ba tầng

```
Nền Medaka          nguyên tắc không ai được tắt
  └─ Chương trình   ví dụ: khung TSSSU, hoặc một cuộc thi
       └─ Khách hàng   ví dụ: HKUST, CUHK
```

**Tầng nền khóa 5 điều:** người quyết định cuối, mọi kết luận có nguồn, không tự loại hồ sơ, không tự gửi thư, không đổi quy tắc giữa vòng.

**Tầng dưới chỉ được siết, không được nới.** CUHK hạ trần xuống 600 nghìn thì được. Nâng lên 2 triệu thì Medaka báo lỗi và chỉ ra đoạn bị vi phạm.

**Thể lệ không nói thì hỏi, không đoán.** Có 10 câu hỏi chuẩn. Câu nào thể lệ đã trả lời thì bỏ qua.

## 4. Nhận một khách hàng mới

1. Khách hàng đưa thể lệ, mẫu đơn và phiếu chấm.
2. Medaka soạn nháp tệp quy tắc, mỗi dòng kèm trích dẫn.
3. Khách hàng trả lời các câu thể lệ bỏ ngỏ.
4. Chạy thử trên hồ sơ cũ đã ẩn danh, so với quyết định thật.
5. Khách hàng duyệt, tệp quy tắc được khóa cho vòng đó.

## 5. Khuôn khôn lên theo thời gian

Khi người duyệt bác một cảnh báo, Medaka ghi lại lý do. Nếu cùng một lý do lặp lại, nó **đề xuất** sửa quy tắc cho vòng sau, và khách hàng quyết định.

- Không tự học rồi tự đổi, vì hai đội trong cùng vòng phải được xét như nhau.
- Hồ sơ và quy tắc của khách hàng này không được dùng cho khách hàng khác.
- Thứ tích lũy chung là **câu hỏi chuẩn và loại quy tắc**, không phải dữ liệu của ai.

Đây là lợi thế lâu dài: khách hàng thứ mười được cài đặt nhanh hơn khách hàng đầu. Đó là giả thuyết, cần đo khi có khách hàng thật.

## 6. Kết quả chạy thử

Bốn hồ sơ giả lập, cùng dữ liệu, chạy qua hai bộ quy tắc:

| Hồ sơ | HKUST | CUHK |
|---|---|---|
| Lumen | trùng người phụ trách với Reef | trùng người phụ trách; cổ phần 30%, cần trên 50% |
| Tide | đủ điều kiện | hỏi lại vì thiếu TRL |
| Kelp | đủ điều kiện | xin 900 nghìn, vượt trần 600 nghìn |
| Reef | công ty 2,6 năm; trùng người phụ trách | giống HKUST |

Kelp cũng 2,6 năm tuổi nhưng được miễn, vì đang xin tài trợ năm thứ hai.

**Soát thể lệ của chính cuộc thi này:** sổ tay ghi báo kết quả vào bán kết "early December", trong khi hạn nộp là 3/1/2027. Medaka xếp vào loại *cần làm rõ*, vì có thể chỉ là lịch cũ chưa cập nhật.

**Chưa chứng minh được:** tệp quy tắc do mình đọc thể lệ rồi nhập tay, chưa phải AI tự soạn. Bản này chưa đọc PDF, PPTX hay XLSX và chưa gọi AI.

## 7. Nghiên cứu làm thay đổi thiết kế

1. **Phản hồi phải chỉnh được.** HKUST không cho biết lý do và điểm. Horizon Europe yêu cầu nêu điểm yếu nhưng cấm góp ý cách sửa. Vì vậy, gợi ý bước sửa chỉ mặc định bật ở chế độ *trước khi nộp*.
2. **Quyền của AI phải chỉnh được.** Horizon Europe không cho giám khảo giao việc đánh giá cho AI. UKRI giữ con người ở vị trí trung tâm và mới thử AI trên hồ sơ cũ. Mặc định của Medaka nên là kiểm tra và đối chiếu; nháp điểm phải do khách hàng chủ động bật.
3. **Phải so giữa các hồ sơ.** TSSSU cấm một người phụ trách hai đội. Xem từng hồ sơ riêng lẻ thì không thể phát hiện.

## 8. Nhu cầu có thật không?

Kiểm toán Hong Kong năm 2013 về quỹ ITF ghi nhận:

- Quỹ SERAP có 4 điều kiện hợp lệ, cơ quan quản lý chỉ xác minh 1; phần còn lại dựa vào lời khai (đoạn 4.8).
- 183 trên 287 báo cáo (64%) nộp trễ, trung bình trễ 95 ngày (đoạn 5.15–5.16).
- 22 trên 40 đợt giải ngân được kiểm tra không có bằng chứng là mốc công việc đã được xem xét (đoạn 5.22).
- Đội trượt không được biết điểm yếu cụ thể (đoạn 4.19).
- Thiết bị trị giá 29.555 HK$ bị ghi thành 29,6 triệu trong danh sách tổng (bảng 14).

Số liệu đã 13 năm tuổi, quy trình có thể đã được sửa. Nó cho thấy loại vấn đề này từng có thật, chưa cho thấy hôm nay vẫn còn. Phỏng vấn vẫn là bước bắt buộc.

## 9. Nguồn

- [ITC, khung chung TSSSU, 7/2025](https://kto.cuhk.edu.hk/images/VA_team_2/TSSSU202627/0.%20TSSSU%20Guidelines%202025%2007%2017.pdf)
- [HKUST, TSSSU 2027-28, 8/2026](https://okt.hkust.edu.hk/sites/default/files/tsssu27-28/HKUST%20TSSSU_2027-28_Operation%20Plan%20(Aug%202026)_clean.pdf). Bản này dựa trên khung ITC 8/2026, mình chỉ có khung 7/2025.
- [CUHK, TSSSU 2026-27, 9/2025](https://kto.cuhk.edu.hk/images/VA_team_2/TSSSU202627/CUHK_TSSSU_Guidelines_2026-27.pdf)
- [Horizon Europe, tài liệu cho chuyên gia đánh giá](https://ec.europa.eu/info/funding-tenders/opportunities/docs/2021-2027/experts/standard-briefing-slides-for-experts_he_en.pdf)
- [UKRI, cách ra quyết định](https://ukri.org/apply-for-funding/how-we-make-decisions) và [UKRI về AI trong đánh giá, 9/2026](https://www.ukri.org/news/ukri-modernises-grant-assessment-for-the-age-of-ai/)
- [Kiểm toán Hong Kong, báo cáo 61, chương 10, 10/2013](https://www.aud.gov.hk/pdf_e/e61ch10.pdf)
- [SV_STARTUP lần VII, phụ lục Quyết định 3953/QĐ-BGDĐT](https://files01.duytan.edu.vn/svruploads/vanphong-duytan/638711844733770164-2.1.-phu-luc.pdf)
- Participant Handbook của Hong Kong AI Agents Challenge
