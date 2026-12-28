# Medaka: thiết kế giải pháp

Hong Kong AI Agents Challenge, đề 16. Bản 1, ngày 24/12/2026. Kiến trúc 7 nhánh: [he-thong.md](he-thong.md).

> **Một câu:** Medaka đọc mọi tệp trong một hồ sơ, chỉ ra chỗ thiếu và chỗ tự mâu thuẫn kèm bằng chứng, rồi biến kết quả thành phản hồi giúp đội thi sửa được bài.

## 1. Vấn đề

Một hồ sơ thường có đề án PDF, slide và bảng tính. Người duyệt phải tự mở từng tệp và nhớ số liệu để so sánh. Hồ sơ càng nhiều thì càng dễ sót.

| Người | Khó khăn (giả thuyết, cần phỏng vấn để xác nhận) |
|---|---|
| Ban tổ chức | Tốn thời gian kiểm tra giấy tờ, nhắc nộp bổ sung |
| Giám khảo | Đọc nhiều, khó biết con số nào đáng tin |
| Đội thi | Bị loại vì lỗi sửa được, và không biết vì sao |

## 2. Ý tưởng cốt lõi: sổ bằng chứng

Medaka không hỏi AI "hồ sơ này có ổn không?". Nó rút từng thông tin thành một dòng có nguồn, rồi mới so sánh.

| Thông tin | Giá trị | Thời điểm | Loại | Nguồn |
|---|---|---|---|---|
| Số người dùng | 500 | 12/2026 | thực tế | slide.pptx, trang 4 |
| Số người dùng | 50 | 12/2026 | thực tế | de-an.pdf, trang 7 |
| Số người dùng | 2.000 | 12/2027 | **kế hoạch** | de-an.pdf, trang 9 |

Dòng 1 và 2 mâu thuẫn. Dòng 3 thì không, vì đó là mục tiêu tương lai. Cột **thời điểm** và **loại** giúp Medaka không báo sai những khác biệt hợp lý.

Mỗi thông tin có một trong bốn trạng thái: **khớp**, **mâu thuẫn**, **thiếu**, **chưa chắc**.

## 3. Quy trình

| Bước | Medaka làm | Ai quyết định |
|---|---|---|
| 1. Hiểu thể lệ | Đọc thể lệ, đề xuất tệp quy tắc theo [khuôn chung](khuon-mau.md) | Ban tổ chức duyệt một lần |
| 2. Nhận hồ sơ | Nhận diện từng tệp, báo tệp không đọc được | |
| 3. Lập sổ bằng chứng | Rút thông tin kèm trang, slide hoặc ô | |
| 4. Kiểm tra điều kiện | So với danh sách đã duyệt | Người duyệt xử lý ca "chưa chắc" |
| 5. Đối chiếu chéo | Tìm cặp thông tin lệch nhau | |
| 6. **Đọc lại để tự kiểm** | Mở lại đúng nguồn, bỏ cảnh báo không đứng vững | |
| 7. Phản hồi | Viết nháp câu hỏi và bước sửa | Người duyệt bấm gửi |

**Vì sao đây là agent:** Medaka tự chọn bước tiếp theo theo tình trạng hồ sơ. Gặp nghi vấn, nó quay lại đọc nguồn; vẫn chưa rõ thì đặt câu hỏi cho đội thi thay vì kết luận.

**Chia việc:** mô hình ngôn ngữ lo phần đọc hiểu. Phép so số, đếm người, kiểm tra hạn nộp do mã lệnh thực hiện, để cùng một đầu vào luôn cho cùng kết quả.

## 4. Hai chế độ

**Trước khi nộp (cho đội thi).** Đội tự tải hồ sơ lên và thấy chỗ thiếu, chỗ lệch khi còn kịp sửa. Medaka không viết hộ và không cho biết điểm dự đoán.

**Sau khi nộp (cho ban tổ chức).** Danh sách hồ sơ xếp theo mức cần chú ý, mở ra là thấy cảnh báo và bằng chứng cạnh nhau.

## 5. Phần giáo dục

Phản hồi trả lời ba câu hỏi của Hattie và Timperley:

1. **Đích ở đâu?** Tiêu chí nào đang được xét.
2. **Đang ở đâu?** Bằng chứng hiện có trong hồ sơ.
3. **Bước tiếp theo?** Một việc cụ thể đội có thể làm.

Ví dụ:

> **Tiêu chí:** có số liệu người dùng được chứng minh.
> **Hiện tại:** slide 4 ghi 500 người dùng, đề án trang 7 ghi 50.
> **Câu hỏi cho đội:** con số nào là hiện tại, và minh chứng nào cho thấy điều đó?

**Khi nào được gợi ý bước sửa:** mặc định chỉ ở chế độ trước khi nộp. Sau khi nộp thì theo quy định của từng ban tổ chức, vì có nơi không cho biết lý do trượt, có nơi cấm góp ý cách sửa. Xem [khuon-mau.md](khuon-mau.md), mục 7.

Medaka hỏi chứ không buộc tội, vì hai số lệch nhau có thể chỉ là quên cập nhật. Đội phải tự nghĩ và tự sửa.

## 6. An toàn và công bằng

- **Câu lệnh giấu trong hồ sơ:** nội dung hồ sơ luôn được coi là dữ liệu, không phải lệnh. Chữ ẩn hoặc cỡ cực nhỏ sẽ bị gắn cờ.
- **Dữ liệu cá nhân:** che tên, email, số điện thoại trước khi gửi tới mô hình.
- **Quyền quyết định:** Medaka không loại hồ sơ, không chấm điểm cuối, không tự gửi thư.
- **Trích dẫn thật:** câu trích phải tìm thấy nguyên văn trong tệp gốc, nếu không cảnh báo sẽ bị bỏ.
- **Đổi được mô hình:** một số nhà cung cấp không phục vụ Hong Kong, nên phần gọi mô hình phải thay được.

## 7. Phạm vi

| Làm trong demo | Để trong lộ trình |
|---|---|
| Nhận từ màn hình, n8n, email và tệp nén; đọc PDF, slide, Word, Excel, CSV, ảnh | Xem video, nối thẳng vào hộp thư |
| Kiểm tra đủ và đúng điều kiện, tìm người có thể liên quan tới đội | |
| Tìm mâu thuẫn trong một tệp và giữa hồ sơ với slide, tính lại con số | Chỉ ra giám khảo nghiêm hay dễ bằng Rasch |
| Soát bảng điểm, gộp điểm, chỉ ra chỗ giám khảo lệch nhau | Đọc thể lệ rồi đề xuất bộ luật |
| Soạn thư và danh sách việc, theo dõi cột mốc, giải ngân, báo cáo kỳ | Tự gửi thư, tự chuyển tiền: cố ý không làm |
| So các hồ sơ cạnh nhau, báo cáo vòng; giao diện tiếng Việt, tiếng Anh và tiếng Trung phồn thể (Hong Kong) | |

## 8. Đo hiệu quả

Tạo 10 hồ sơ giả lập, cài sẵn 20 lỗi và vài "bẫy" trông giống lỗi nhưng hợp lý. Các mức dưới đây là **mục tiêu**, chưa phải kết quả.

| Chỉ số | Mục tiêu |
|---|---|
| Lỗi cài sẵn được tìm thấy | ít nhất 16/20 |
| Cảnh báo sai | không quá 1 cho mỗi hồ sơ |
| Trích dẫn đúng chỗ | 100% |
| Thời gian một hồ sơ, so với người làm thủ công | đo với 1–2 người thật |

Dữ liệu giả lập chỉ chứng minh cách làm chạy được. Muốn khẳng định hữu ích thì cần hồ sơ thật đã ẩn danh.

## 9. Đối chiếu với đề 16

| Yêu cầu của đề | Bản demo | Lộ trình |
|---|:-:|:-:|
| Gom hồ sơ và tệp từ nhiều kênh | ✓ màn hình, n8n, email, zip | nối thẳng hộp thư |
| Kiểm tra mục bắt buộc, định dạng, điều kiện | ✓ | |
| Xung đột lợi ích | ✓ | |
| Tìm dữ liệu thiếu, trùng, sai, bất thường | ✓ | nội dung chứng từ |
| Tóm tắt chuẩn hóa, bản 1 trang, bộ tài liệu chấm, so các hồ sơ | ✓ | |
| Tổng hợp nhận xét và điểm, chỉ ra lệch điểm | ✓ | hiệu chỉnh giám khảo nghiêm, dễ |
| Thông báo và danh sách theo dõi | ✓ nháp, người duyệt và gửi | |
| Theo dõi tiến độ, giải ngân, cột mốc | ✓ | |
| Báo cáo quản lý | ✓ báo cáo vòng, báo cáo dự án | |
| Đối chiếu chéo nhiều nguồn | **✓ điểm nhấn** | |

## 10. Điều chưa biết

1. Ban tổ chức thật có coi mâu thuẫn giữa các tệp là vấn đề lớn không, hay chỉ cần kiểm tra đủ giấy tờ?
2. Đội thi có chịu dùng bước kiểm tra trước khi nộp không?
3. Mô hình đọc bảng và biểu đồ trong slide chính xác đến đâu?

Câu 1 quan trọng nhất. Nếu câu trả lời là "không", hãy đổi điểm nhấn trước khi viết tiếp.
