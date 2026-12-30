# Medaka: thiết kế hệ thống 7 nhánh

Bản 4, ngày 25/12/2026, sửa sau khi thử.

![Bản vẽ hệ thống](ban-ve.png)

## 1. Nguyên tắc

1. **Một điều phối, một sổ chung, mỗi chương trình một bộ luật.** Các nhánh trao đổi qua sổ hồ sơ, nên mọi thông tin đều truy được nguồn. Đổi chương trình thì đổi bộ luật, không sửa mã.
2. **AI đọc và viết, mã tính và so.** Nhánh 1, 3, 4, 6 và 7 dùng AI để đọc hiểu hoặc viết nháp. Điều kiện, phép so số, điểm và ngày tháng do mã xử lý.
3. **Người giữ các quyết định.** Medaka không loại hồ sơ, không chốt điểm, không gửi thư, không giải ngân.

Có hai luồng, đi chung ba bước đầu rồi tách ra ở bước người xem lỗi:

- **Hồ sơ mới:** 1 → (2 và 3 song song) → người xem lỗi → 4 → phân công → giám khảo chấm → 5 → hội đồng quyết → 6 → 7 nếu được chọn.
- **Báo cáo sau xét chọn:** 1 → (2 và 3 song song) → người xem lỗi → 7. Không bao giờ quay lại giám khảo chấm.

Loại tài liệu do mã xác định lúc nhận, dựa vào mã dự án và biểu mẫu đã nộp, không dựa vào nội dung tệp. Người xem lỗi có thể sửa nếu nhận nhầm.

**Bốn hướng đi ở bước người xem lỗi** (điều phối đợi cả 2 và 3 xong):

| Hướng | Khi nào | Đi đâu |
|---|---|---|
| Đạt | Hồ sơ mới, đủ điều kiện | Nhánh 4 |
| Yêu cầu bổ sung | Thiếu hoặc cần làm rõ, còn hạn và còn lượt | Người gửi, đội nộp bản mới, quay về nhánh 1 |
| Không đạt hoặc quá hạn | Không đủ điều kiện, quá hạn hoặc hết lượt bổ sung | Người quyết và ghi lý do, rồi nhánh 6 báo cho đội |
| Báo cáo sau xét chọn | Báo cáo hoặc chứng từ đã xem xong | Nhánh 7 |

Số lần và thời hạn bổ sung nằm trong bộ luật. Hết lượt hoặc quá hạn thì hệ thống chỉ nhắc người quyết, không tự loại.

| Bước | Cách làm | AI làm gì | Code làm gì |
|---|---|---|---|
| Điều phối | Code | | Thứ tự, hạn, chờ duyệt |
| 1 Thu nhận | AI + code | Đọc hiểu cả chữ lẫn ảnh, đề xuất bằng chứng | Mở tệp, phát hiện trang không có chữ, kiểm câu trích nguyên văn |
| 2 Kiểm tra | Code | | So với bộ luật |
| 3 Tìm lỗi | AI + code | Đọc lại chỗ nghi vấn, chỉ ra phép tính cần kiểm | So số giữa các tệp của một đội, tính lại, tìm trùng |
| 4 Chuẩn bị | AI + code | Viết nháp bản 1 trang | Bỏ câu không có bằng chứng |
| Phân công | Code gợi ý, người quyết | | So khai báo lợi ích, độ hợp chuyên môn |
| 5 Gộp điểm | Code | | Soát bảng điểm, trọng số, khoảng chênh |
| 6 Thông báo | AI + code | Viết thư nháp | Kiểm nguồn, chặn lộ tên giám khảo |
| 7 Theo dõi | AI + code | Đọc báo cáo tiến độ | Hạn, tiền, cột mốc |

Đây là thiết kế. Cả 7 nhánh đã có mã và chạy được, mới đo trên hồ sơ giả lập. Riêng bản đầu chỉ dùng luật đã chạy thử trên 4 hồ sơ thật, kết quả ở mục Nhánh 3. AI đọc được cả trang chỉ có ảnh, chưa đọc video. Phần nào chạy thật, phần nào chưa: xem mục “What works today” trong [README](README.md#what-works-today).

Vì sao chọn vậy:

- Nghiên cứu trên 260 cấu hình cho thấy nhiều agent hơn một agent tới 80,8% ở việc tách nhỏ được, nhưng kém tới 70% ở việc phải làm tuần tự. Kiến trúc không có nơi kiểm tra trung tâm hay để lỗi lan hơn. [1]
- Thiết kế bảng chung cho kết quả cao hơn 13–57% so với các cách khác khi tìm dữ liệu trong nhiều tệp lớn. [2] Medaka chỉ mượn ý bảng chung. Trong bài đó các agent tự nhận việc, còn ở đây điều phối giao việc theo thứ tự cố định để dễ kiểm tra.
- Phân tích hơn 1.600 lượt chạy xếp lỗi của hệ nhiều agent vào ba nhóm: thiết kế hệ thống, các agent hiểu lệch nhau, và khâu kiểm tra kết quả. [3] Vì vậy mỗi nhánh có đầu vào, đầu ra và phép kiểm riêng.

## 2. Bộ luật chương trình và sổ hồ sơ

### Bộ luật chương trình

Gồm 3 tầng: nền chung, chương trình, khách hàng. Tầng dưới chỉ được siết, không được nới. Mỗi luật có nguồn trong thể lệ, ban tổ chức duyệt trước khi mở vòng và không đổi giữa vòng.

| Nhánh | Đọc gì từ bộ luật |
|---|---|
| 2 Kiểm tra | Giấy tờ bắt buộc, định dạng, điều kiện, quy định khai báo lợi ích |
| Người xem lỗi | Được bổ sung mấy lần, trong mấy ngày |
| 3 Tìm lỗi | Phần nào bắt buộc có trong hồ sơ |
| 4 Chuẩn bị | Rubric, mẫu bản 1 trang |
| 5 Gộp điểm | Trọng số, cách gộp, điểm sàn, ngưỡng lệch phải bàn lại |
| 6 Thông báo | Đội được biết những gì, thời hạn khiếu nại |
| 7 Theo dõi | Cột mốc, lịch báo cáo, điều kiện giải ngân |

Phần này đã chạy được với khuôn của HKUST, CUHK, ITC và cuộc thi. Hiện luật được nhập tay; AI đọc thể lệ rồi đề xuất luật thì chưa làm.

### Quyền trong sổ hồ sơ

| Ai | Được ghi | Không được |
|---|---|---|
| 1 Thu nhận | Tệp, bằng chứng | Sửa phiên bản cũ |
| 2, 3 | Phát hiện, câu hỏi | Sửa bằng chứng, tự chọn số đúng |
| 4 Chuẩn bị | Bản tóm tắt | Đọc điểm |
| Người xem lỗi | Hướng đi, lý do | Sửa phát hiện gốc |
| Phân công | Giám khảo được giao, kết quả kiểm tra lợi ích | Giao người đã tự khai có quan hệ với đội; giao người máy ngờ có liên quan mà không ghi lý do |
| Giám khảo | Điểm và nhận xét của mình | Xem điểm người khác trước khi nộp điểm |
| 5 Gộp điểm | Kết quả gộp, lỗi bảng điểm, cảnh báo | Sửa điểm gốc, tự sửa bảng điểm của ban tổ chức |
| Hội đồng | Quyết định, lý do | |
| 6 Thông báo | Thư nháp | Đọc tên giám khảo gắn với điểm, tự gửi thư |
| 7 Theo dõi | Tiến độ, cảnh báo, thư nhắc hạn | Duyệt lịch, duyệt giải ngân, chuyển tiền |
| Người quản lý quỹ | Lịch, từng lần duyệt chi, giữ lại, đã chuyển | Duyệt khi đợt trước chưa duyệt hoặc còn thiếu báo cáo; giữ lại mà không ghi lý do |

Sổ chỉ ghi thêm, không sửa đè, và có nhật ký ai ghi gì lúc nào. Quyền do phần lưu trữ chặn, không dựa vào lời dặn trong prompt. Khi có bằng chứng mới, kết quả dựa trên bằng chứng cũ được đánh dấu "cần chạy lại".

**Đã làm** (`loi/so_cai.py`, SQLite) cho nhánh 1, 2, 3 và người xem lỗi:

| Bảng | Ai ghi | Giữ gì |
|---|---|---|
| `tep` | Nhánh 1 | Từng tệp của từng phiên bản hồ sơ, mã SHA-256, chữ đã tách |
| `bang_chung` | Nhánh 1 | Trường, giá trị, tệp, trang, câu trích, trạng thái; cả dòng "không thấy" |
| `phat_hien` | Nhánh 2, 3 | Nhánh 2: điều kiện, phần thiếu. Nhánh 3: các loại lỗi |
| `quyet_dinh` | Người | Ai, lúc nào, một trong 4 hướng, lý do |
| `lan_chay` | Nhánh 1, 2, 3 | Thời gian, mô hình, phiên bản lời dặn và bộ luật, lỗi nếu có |
| `nguon_phat_hien` | Nhánh 2, 3 | Phát hiện nào dựa trên bằng chứng nào |

Giới hạn: trigger không chặn được người mở thẳng tệp cơ sở dữ liệu rồi gỡ trigger hoặc xóa tệp. Tên người quyết lấy từ tài khoản đang đăng nhập (`may-chu/tai_khoan.py`, `may-chu/cua.py`), không lấy tên trình duyệt gửi lên. Có sáu vai: chủ vòng, người soát, hội đồng, giám khảo, giữ tiền, chỉ xem. Chưa chạy thử trên PostgreSQL. Bảng cho nhánh 4 đến 7 chưa có.

### An toàn

**Nội dung tệp chỉ là dữ liệu, không phải lệnh.** Chữ ẩn bị gắn cờ và không gửi cho AI. AI đọc hồ sơ không có quyền gửi thư, đổi điểm hay đổi bộ luật, nên câu lệnh giấu trong tệp không kích hoạt được việc gì. Email, số điện thoại, số giấy tờ và tên người được đổi thành nhãn trước khi gửi cho AI, câu trả lời về thì đổi lại (`nhanh/ai/che_ten.py`). Máy tìm tên theo họ, chức danh và danh sách thành viên nên tên lạ vẫn có thể lọt; trang chỉ có ảnh thì gửi nguyên.

**Nơi gọi AI (cập nhật 28/12/2026):** 12 nơi: Gemini, OpenAI, Anthropic, DeepSeek, Qwen, Kimi, GLM, Grok, OpenRouter, SCNet, Ollama trên máy, hoặc một nơi riêng cùng kiểu gọi với OpenAI. Mỗi lúc một nơi, chọn bằng `MEDAKA_AI` trong `.env`. Có nhiều khóa mà chưa chọn thì không gọi nơi nào. Khóa chỉ đọc từ `.env`, chỉ gửi tới địa chỉ của đúng hãng đó. Nơi đang chọn bị lỗi thì báo lỗi, không tự gửi hồ sơ sang nơi khác. Màn hình và trang nộp ghi đúng nơi nhận. Có nơi chỉ hứa trả về JSON, không hứa đúng khuôn, nên mã kiểm khuôn trước khi dùng.

## 3. Các nhánh giúp nhau thế nào

| Nhánh cần giúp | Hỏi ai | Ví dụ |
|---|---|---|
| 3 Tìm lỗi | 1 Thu nhận | "Đọc lại slide 4, số này là 500 hay 50?" |
| Phân công | 2 Kiểm tra | "Giám khảo này có liên quan tới đội không?" |
| 4 Chuẩn bị | 2 và 3 | Lấy chỗ còn nghi vấn để ghi vào bản 1 trang |
| 5 Gộp điểm | 3 và 4 | "Hai giám khảo lệch nhiều ở tiêu chí này. Bằng chứng liên quan là gì?" |
| 6 Thông báo | 3 và 5 | Lấy điểm yếu đã được hội đồng xác nhận để viết phản hồi |
| 7 Theo dõi | 1 và 2 | Đọc báo cáo tiến độ, so với cam kết trong hồ sơ gốc |

**Số thành viên:** AI chỉ lấy số khi tệp nêu rõ (`so_thanh_vien`) và chép từng tên (`danh_sach_thanh_vien`); mã đếm tên. Lệch thì nhánh 3 gắn cờ. Nhánh 2 xét luật với từng số có thể đúng, chỉ hỏi khi kết quả khác nhau hoặc khi không tệp nào nêu số.

**Email trùng giữa hai đội:** khi một đội nộp hoặc sửa hồ sơ, nhánh 3 kiểm lại đội liên quan và ghi thêm lượt mới, nên cả hai đội đều có cờ. Đội kia đã có quyết định thì phiếu báo "có kiểm lại sau quyết định".

**Bảng trong PDF:** mỗi hàng của bảng có kẻ ô là một dòng riêng, nhớ thuộc bảng nào. Hàng không ghi thời điểm hay đơn vị tiền thì lấy ở tiêu đề bảng, hoặc ở câu ngay trên bảng với đơn vị tiền ("Đơn vị tính: triệu đồng"). Tách bảng mà mất chữ thì quay về cách đọc liền trang. Mã cộng kiểm bảng tiền có dòng tổng ở cuối; có ô không phải số hoặc có tổng phụ thì không cộng. Bảng không kẻ ô thì chưa nhận ra.

**Phần bắt buộc và video:** cách gọi tiếng Việt và tiếng Anh nằm trong bộ luật (`khuon/`), tầng con thêm được, không bỏ được. Nhánh 2 chỉ nói "thiếu" khi nhận ra mọi slide còn lại; còn slide mang tên lạ thì gộp thành một câu hỏi. Link video được nhận khi viết ra cùng dòng với nhãn, ở dòng dưới nhãn, hoặc gắn sau chữ trong PPTX. Có nhắc tới video mà không thấy link thì máy chỉ rõ trang để người mở ra xem, không nói chắc là thiếu. Các số lệch nhau mà cùng nằm trên một trang thì có thể là bảng so sánh hoặc ví dụ: máy vẫn báo, nhưng xếp vào mức hỏi đội, không gọi là lỗi rõ.

**Tiếng Trung:** `loi/` tìm số bằng khoảng trắng nên không đọc được câu viết liền như "共有4人". `nhanh/dieu-phoi/tieng_trung.py` nối thêm vào các hàm của `loi/` lúc nạp, không sửa `loi/`; câu không có chữ Trung đi đúng đường cũ. Từ ngữ nằm ở `cau-hinh/tieng-trung.json`. `nhanh/dieu-phoi/chia_dong.py` tách câu ở dấu 。 và nối lại câu xuống dòng giữa chừng trong PDF.

**Bảng tiền Excel:** `nhanh/dieu-phoi/bang_tinh.py` ghi thêm cột và số của từng ô lúc nộp, tự tìm cột tiền, dòng tổng, mục cha và mục con, rồi cộng lại. Bảng kiểu cũ (trang `Budget`, dòng `Total`) vẫn do `loi/` tính. Bảng hiểu được theo nhiều cách mà có một cách cộng khớp thì không báo.

**Tiêu đề dính vào câu dưới:** PDF không cho biết đâu là hết tiêu đề, nên "Expected outcomes" đứng ngay trên câu giá làm máy tưởng giá là số dự kiến. `chia_dong.py` nhận tiêu đề theo cỡ chữ và chữ đậm. Giá và số người dưới tiêu đề như vậy vẫn là số thật; số khác thì chỉ khi chính câu đó nói là đã có.

**Tiền:** tiền VND đã khớp câu trích được so như HKD. Hai loại tiền khác nhau thì hỏi, không tự quy đổi.

**Khi hai số trong hồ sơ lệch nhau**, không nhánh nào được chọn số đúng. Nhánh 3 gắn cờ, nhánh 2 ghi "cần hỏi lại" cho điều kiện dùng số đó, rồi người xem gửi câu hỏi cho đội. Nhánh 2 và 3 chạy cùng lúc nên không hỏi nhau; điều phối ghép kết quả sau khi cả hai xong.

Giới hạn: mỗi câu hỏi tối đa **hai lượt**. Chưa rõ thì chuyển cho người. Mỗi nhánh có thời hạn; một nhánh lỗi thì ghi "chưa kiểm tra", không ghi "đạt".

## 4. Từng nhánh: bằng chứng và cách làm

### Nhánh 1. Thu nhận
- **Tham khảo:** OmniDocBench là bộ đo đọc tài liệu được trích dẫn nhiều. [4] Bảng của nhóm PaddleOCR ghi điểm lỗi: Docling 2.14 là 0,749, MinerU2.5 là 0,143, PaddleOCR-VL là 0,115 (thấp hơn là tốt hơn). [5] Số này do chính tác giả PaddleOCR-VL công bố và bản Docling đã cũ. PureDocBench cho thấy mô hình tốt nhất chỉ đạt 79,69/100, ảnh chụp thật giảm trung bình 11,61 điểm. [6]
- **Chọn:** giữ bộ đọc hiện có cho PDF, PPTX, XLSX có chữ. **Đọc ảnh nằm trong bản đầu:** slide có thể toàn ảnh, đọc theo cách thường không ra chữ nào. Thử PaddleOCR và Docling trên cùng 20 trang rồi chọn. Bằng chứng lấy từ ảnh được ghi "đọc từ ảnh" kèm số trang, vì dễ sai hơn chữ có sẵn; số nào dùng để báo lỗi thì người xem phải đối chiếu với ảnh gốc. AI lập bằng chứng từ chữ đọc được, câu trích phải đúng nguyên văn.
- **Đầu vào:** PDF, PPTX, XLSX có chữ thì đã đọc được. Trang chỉ có ảnh thì AI đọc ảnh, tắt được ở `cau-hinh/van-hanh.json`. Video để sau, vì cần chuyển lời nói thành chữ kèm mốc thời gian. Tệp nào chưa đọc được thì ghi "chưa đọc", cần người xem.
- **Sau khi được chọn:** báo cáo định kỳ và chứng từ giải ngân cũng đi qua nhánh 1, rồi nhánh 7 dùng.
- **Kênh nhận:** trang nộp cho thí sinh, hộp thư (chỉ đọc) và thư mục `hop-nhan`. Cả ba đổ vào một hàng chờ. Mã so giờ tới với hạn trong bộ luật rồi xếp ba nhóm: đúng hạn thì tự vào sổ và chạy nhánh 1 tới 3; trễ hạn hoặc chưa rõ thì dừng lại, chưa gửi AI, chờ người nhận hoặc không nhận kèm lý do. Máy không tự loại bài nào. Giờ tới lấy theo thứ tự tin được: giờ của trang nộp, giờ máy chủ thư nhận, rồi mới tới giờ người gửi ghi.

### Nhánh 2. Kiểm tra điều kiện
- **Tham khảo:** thử trên 959 đề án thật ở Ấn Độ, hệ dùng mô hình ngôn ngữ chỉ giữ được 45,82% đề án mà hội đồng chọn, cách dùng từ khóa giữ được 78,95%. [7]
- **Chọn:** quy tắc bằng mã, theo khuôn 3 tầng đã có. AI không được loại hồ sơ. Kết quả chỉ có: đạt, cần người quyết, cần hỏi lại.
- **Xung đột lợi ích, hai lần:** ở bước 2 chỉ kiểm tra khai báo của đội, vì có thể chưa có danh sách giám khảo. Khi phân công thì so tên, email, đơn vị và khai báo của từng giám khảo với đội. Thay giám khảo thì kiểm tra lại. Chưa tìm được nghiên cứu đo riêng việc này, nên chỉ gợi ý để người xác nhận.

### Nhánh 3. Tìm lỗi
- **Tham khảo:** mô hình tốt nhất trong bài FIND tìm được 64% lỗi mâu thuẫn do chuyên gia cài. [8] Với đề án xin tài trợ, đọc **từng phần** tốt hơn rõ so với đọc một lượt; "hội đồng nhiều vai AI" tốn hơn mà không hơn cách cơ bản. Bài này chỉ dùng 6 đề án. [9]
- **Chọn:** đọc từng phần, ghi vào sổ, rồi dùng mã so. Không dựng hội đồng AI. Có ba lượt so:
  1. **Trong một tệp:** cùng một chỉ tiêu mà hai chỗ ghi khác nhau.
  2. **Giữa hồ sơ và slide của cùng một đội:** ghép theo chỉ tiêu, đơn vị và thời điểm. Ví dụ ở hồ sơ giả lập B04: thuyết minh ghi thử nghiệm 10 tuần, slide ghi 12 tuần.
  3. **Tính lại:** AI chỉ ra phép tính và các số đầu vào có trích dẫn, mã tính. Gồm tổng tiền, tổng phần trăm, tăng trưởng nhiều năm, giá nhân số lượng, tổng thời gian.
- **Hai mức kết quả:** "sai rõ" khi hai chỗ không thể cùng đúng, "cần hỏi" khi còn cách giải thích. Điều phải tra bên ngoài mới biết thì ghi "ngoài hồ sơ", Medaka không kết luận.
- **Đã đo ở Medaka:** luật tìm được 18/20 lỗi trên hồ sơ tự soạn, nhưng chỉ đọc đúng 2/12 câu diễn đạt lạ. Trên 4 hồ sơ thật, luật tìm được 0/32 chỗ (đáp án do Claude lập, chưa có người thứ hai xác nhận). Bước đọc bằng AI vì vậy là bắt buộc. Trên hồ sơ giả lập, luật cộng AI tìm được 20/20 lỗi và 12/12 câu lạ. Bản có AI chưa đo trên hồ sơ thật. Đề án dự thi và README ghi cùng kết quả này.

### Nhánh 4. Chuẩn bị cho hội đồng
- **Tham khảo:** trong ALCE, ở bộ ELI5, ngay cả mô hình tốt nhất khi đó cũng thiếu nguồn đầy đủ trong 50% trường hợp. [10] Để ghép giám khảo, TF-IDF trên toàn văn ngang với phương pháp học sâu, nhưng mọi thuật toán đều sai khá nhiều. [11]
- **Chọn:** bản 1 trang có mẫu cố định, mỗi câu phải gắn với mã bằng chứng. Câu không có mã thì bị bỏ. Gợi ý ghép giám khảo bằng TF-IDF, người quyết.
- **Phòng hồ sơ (thêm 27/12/2026):** giám khảo nghe ba trợ lý dẫn qua từng trang gốc. Cảnh do mã dựng từ sổ: dừng ở mỗi chỗ chưa khớp, đặt hai trang cạnh nhau, khoanh đúng con số. Câu hỏi thì AI trả lời kèm câu gốc, mã kiểm câu đó có thật trên trang, AI thứ hai đối chiếu; không qua thì bỏ. Không có khóa AI thì mã tìm trong sổ. Không cho điểm, không nhận xét, không so đội.

### Nhánh 5. Tổng hợp chấm
- **Tham khảo:** 43 người chấm cùng 25 đề án NIH cho thấy mức đồng thuận thấp. [12] Many-facet Rasch đã được dùng để so 10 mô hình AI với người chấm. [13]
- **Chọn, bản đầu:** điểm chính thức theo trọng số đã công bố. Với mỗi hồ sơ và tiêu chí, tính **khoảng chênh** giữa điểm cao nhất và thấp nhất, thêm độ lệch chuẩn khi có từ 3 giám khảo. Vượt ngưỡng trong bộ luật thì chuyển cho hội đồng kèm bằng chứng.
- **Lớp tập chấm (thêm 27/12/2026):** giám khảo chấm thử một hồ sơ mẫu, nộp xong mới thấy điểm chuẩn, độ lệch từng tiêu chí và trang làm căn cứ. Chuẩn do người đặt kèm lý do, máy chỉ trừ hai số. Dùng chung ngưỡng với bước gộp điểm. Ban tổ chức chọn có bắt tập xong mới nhận điểm thật hay không. Độ lệch không sửa điểm thật, không loại ai, không vào thư hay báo cáo.
- **Soát bảng điểm trước khi gộp:** mã tính lại từ điểm từng giám khảo rồi so với tổng và thứ hạng đang ghi. Bắt bốn loại lỗi: công thức trỏ nhầm cột hoặc hàng, phiếu bỏ trống, điểm vượt khung, tiêu chí hoặc trọng số khác với thể lệ. Có lỗi thì dừng gộp và báo ban tổ chức, không tự sửa.
- **Vì sao cần:** bảng chấm thường làm bằng Excel. Một ô công thức trỏ nhầm cột là đủ đổi điểm và thứ hạng của một đội mà không ai thấy.
- **Rasch (IRT), để sau:** mặc định tắt. Chỉ bật khi khách hàng đồng ý, các giám khảo có chấm chung hồ sơ, và có đủ dữ liệu. Mức khởi đầu đề xuất là 30 hồ sơ, còn phải kiểm lại bằng dữ liệu thật.
- **Khác nhau ở đâu:** khoảng chênh cho biết hồ sơ nào cần bàn, nhưng không cho biết ai chấm nghiêm. Trong mô phỏng mỗi hồ sơ có 2 trong 6 người chấm, Rasch có ích khi độ nghiêm khác nhau nhiều, và kém hơn trung bình khi mọi người chấm đều tay.
- **Còn lỗi:** khi có một người rất nghiêm, 24,5% lần mô phỏng cảnh báo nhầm thêm người khác. Cách sửa dự kiến là so với trung vị, chưa làm.

### Nhánh 6. Sau xét duyệt
- **Tham khảo:** thử nghiệm ngẫu nhiên trên hơn 20.000 nhận xét ở ICLR 2025: góp ý AI chỉ được gửi khi qua hết các bài kiểm tra, và 27% người nhận đã sửa nhận xét. [14] Đó là góp ý cho người chấm, không phải cho đội trượt. Phỏng vấn người trượt tài trợ cho thấy phản hồi có ích khi đúng trọng tâm, làm được và công bằng. [15]
- **Chọn:** AI viết nháp từ phát hiện đã được người xác nhận. Mã kiểm tra: có nguồn, không lộ tên giám khảo, không hứa kết quả. Người sửa rồi gửi.
- **Gửi thư (thêm 29/12/2026):** Medaka vẫn không gửi. Duyệt xong thì màn hình ghi "Đã duyệt, chưa gửi" và có nút mở Gmail của chính người dùng, điền sẵn mail đội, tiêu đề và đúng bản đã duyệt. Bước 9 chỉ xong khi có người đánh dấu đã gửi; duyệt một bản khác thì dấu đó tự mất.

### Nhánh 7. Quản lý dự án
- **Tham khảo:** bằng chứng mỏng nhất. Có nghiên cứu dùng mô hình ngôn ngữ lấy nguyên nhân chậm tiến độ từ 44 báo cáo tuần, nhưng trong ngành xây dựng. [16] Kiểm toán Mỹ năm 2025 đếm gần 1.000 báo cáo cuối kỳ của NIH bị trễ. [17]
- **Chọn:** mã theo dõi hạn, tiền và cột mốc. AI đọc báo cáo và đối chiếu với cam kết ban đầu. Không dự đoán dự án thất bại khi chưa có dữ liệu lịch sử. Giải ngân luôn chờ người duyệt.
- **Soát chứng từ (thêm 28/12/2026):** mã đọc số tiền, ngày và số hóa đơn trong từng chứng từ, so với dòng chi trong bảng, tìm chứng từ dùng hai lần trong một dự án hoặc giữa hai dự án. Máy phân biệt số tổng với từng dòng, giảm giá, tiền cọc, loại tiền, và nhiều dòng chi cộng lại lớn hơn một hóa đơn. Dùng hai lần thì xét cùng người bán và cùng số hóa đơn, nên hai cửa hàng khác nhau cùng có hóa đơn số 45 thì không báo. Số tiền viết bằng chữ tiếng Việt và chữ Trung thì đọc được, tiếng Anh thì chưa. Chứng từ chỉ có ảnh thì người mở xem.
- **Phiếu chấm trên màn hình (thêm 28/12/2026):** giám khảo khai có quan hệ thì phiếu không được tính và không tự rút lại được, người phân công xem lại và ghi lý do. Bảng Excel không thay phiếu đã nộp nếu người nạp chưa xác nhận.
- **Lịch và đợt tiền (thêm 27/12/2026):** hồ sơ được chọn thì người lập lịch ngay, mỗi kỳ báo cáo mở khóa một đợt tiền. Mã tính hạn, nhắc trước, soạn thư nhắc; người duyệt lịch, duyệt thư, duyệt từng đợt. Mỗi mốc đều ghi giờ và tên người. Lý do chọn: báo cáo ngày 31/3/2026 của Ủy ban Kiểm toán Hong Kong về quỹ SIE thấy 49% báo cáo nộp trễ, tiền phải ngưng tới khi nhận xong báo cáo, và ngày của các bước chính không được ghi lại. [18]

## 5. Mức độ được quan tâm (tra ngày 25/12/2026)

| Nguồn | Trích dẫn (OpenAlex) | Upvote Hugging Face |
|---|---:|---:|
| Vì sao hệ nhiều agent thất bại [3] | 1.711 | 48 |
| ALCE [10] | 1.533 | 0 |
| OmniDocBench [4] | 374 | 30 |
| Khoa học mở rộng hệ agent [1] | 343 | 17 |
| Đồng thuận người chấm NIH [12] | 290 | không có |
| ICLR 2025 [14] | 204 | không có |
| Bảng chung [2] | 44 | 0 |
| Ghép giám khảo [11] | 36 | 0 |
| Rasch cho AI chấm [13] | 13 | không có |
| FIND [8] | 6 | 0 |
| Đọc đề án từng phần [9] | 6 | không có |
| Sàng lọc 959 đề án [7] | 2 | không có |

Công cụ (sao GitHub): n8n 215k, MarkItDown 204k, PaddleOCR 95k, MinerU 86k, Docling 72k, Presidio 12k.

Hai bài sát bài toán nhất ([7] và [9]) lại ít trích dẫn vì mới ra năm 2026. Thiết kế ưu tiên độ sát, và coi chúng là bằng chứng ban đầu. Mình đọc tóm tắt của các bài, chưa đọc toàn văn.

## 6. Ghép phần đã làm

Bảng này ghi phần có sẵn lúc bắt đầu ghép. Tình trạng hiện nay ở [README](README.md#what-works-today).

| Phần đã có | Thuộc | Còn thiếu |
|---|---|---|
| `loi/doc_tep.py`, `loi/so.py`, `loi/ai_doc.py` | Nhánh 1 | Video, nhiều kênh nhận (sau) |
| `khuon/` | Bộ luật chương trình, nhánh 2 | AI đề xuất luật từ thể lệ, kiểm tra xung đột lợi ích |
| `loi/kiem.py` | Nhánh 2, 3 | Còn thiếu tính lại ngoài bảng ngân sách, hai mức kết quả, đọc lại nguồn. Số khác xa cả vòng đã có ở `nhanh/dieu-phoi/vong.py` |
| `loi/hieu_chinh.py`, `irt/` | Nhánh 5 | Soát bảng điểm, khoảng chênh điểm, gom nhận xét; đổi Rasch thành mặc định tắt và sửa cảnh báo nhầm |
| `n8n/medaka.json` | Điều phối | Đã chạy trong n8n thật, đủ 7 nhánh; chưa chạy trên máy chủ chung |
| `loi/so_cai.py`, `loi/nhanh.py` | Sổ hồ sơ chung | Thử PostgreSQL. Đăng nhập và phân quyền theo người đã có ở `may-chu/` |

## 7. Thứ tự làm

1. (Đã xong cho nhánh 1, 2, 3) Sổ hồ sơ chung có lưu trữ, phiên bản, nhật ký và phân quyền ghi theo nhánh.
2. Đọc ảnh cho nhánh 1 (AI đọc chữ đã xong); so hồ sơ với slide và tính lại cho nhánh 3. Đo trên 12 câu lạ và 4 hồ sơ luyện. Hồ sơ thật chỉ gửi cho AI khi chủ hồ sơ đồng ý.
3. Bốn hướng đi ở bước người xem lỗi, nhánh 4 và 6.
4. Soát bảng điểm và khoảng chênh ở nhánh 5, kiểm tra xung đột lợi ích khi phân công, nhánh 7 ở mức hạn, tiền và cột mốc.
5. Chia luồng n8n thành một luồng điều phối và 7 luồng con.

## Nguồn

1. [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296)
2. [LLM-Based Multi-Agent Blackboard System](https://arxiv.org/abs/2510.01285)
3. [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657)
4. [OmniDocBench](https://arxiv.org/abs/2412.07626)
5. [PaddleOCR-VL](https://arxiv.org/abs/2510.14528)
6. [PureDocBench](https://arxiv.org/abs/2605.07492)
7. [Automated Proposal Screening for Research Funding](https://arxiv.org/abs/2602.07869)
8. [On Finding Inconsistencies in Documents](https://arxiv.org/abs/2512.18601)
9. [Evaluating LLM-Based Grant Proposal Review](https://arxiv.org/abs/2603.08281)
10. [ALCE](https://arxiv.org/abs/2305.14627)
11. [Gold Standard Dataset for Reviewer Assignment](https://arxiv.org/abs/2303.16750)
12. [Low agreement among reviewers, NIH](https://pubmed.ncbi.nlm.nih.gov/29507248/)
13. [Human and AI Rater Effects, Many-Facet Rasch](https://arxiv.org/abs/2505.18486)
14. [Randomized study of 20K reviews, ICLR 2025](https://arxiv.org/abs/2504.09737)
15. [Targeted, actionable and fair](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10831695/)
16. [LLM trên báo cáo tiến độ xây dựng, CIB W78 2024](https://eres.scix.net/pdfs/w78-2024-paper_108.pdf)
17. [GAO-25-107362](https://www.gao.gov/products/gao-25-107362)
18. [Social Innovation and Entrepreneurship Development Fund, Audit Commission Hong Kong, 31/3/2026](https://www.aud.gov.hk/pdf_e/e86ch06.pdf)
