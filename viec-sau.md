# Danh sách việc sau

Bản đo đang khóa: `d30b130`. Các mã như `d30b130` và tên nhánh git là của kho làm việc trước, không có trong lịch sử repo này. Các lỗi nằm trong bản khóa giữ nguyên cho tới khi đo xong trên hồ sơ do người khác viết; bản đang dùng sửa ở lớp ngoài.

## Lỗi thấy khi test ngày 25 và 26/12/2026

Danh sách đầy đủ, cách làm lại và ảnh ở [bao-cao-test.md](bao-cao-test.md). Các lỗi nặng N1 tới N38 đã sửa hoặc đã hết. N27 tới N38 chưa có agent độc lập test lại. Các lỗi trung bình và nhẹ chưa sửa. T10 (so nhầm hai thứ) và L28 (đuôi `.PPTX` viết hoa) nằm trong phần mã đang khóa.

Bốn lỗi nói sai về tiền (số từ 10 tỷ đồng trở lên, mục cha và mục con cộng đôi, ô tiền trống, tên khoản khác chữ hoa) đã sửa ngày 27/12/2026, có bài thử trong `test/test_theo_doi.py`, chưa có agent độc lập test lại.

Còn lại: khi chưa có AI, cảnh báo "Video demo" vẫn hiện là "Lỗi rõ" dù thật ra máy chưa tìm được link. Chỗ này nằm trong `loi/kiem.py` đang khóa.

## Lỗi còn lại, thấy khi chạy lại 5 hồ sơ tiếng Việt

| Lỗi | Ở đâu | Hướng sửa dự kiến |
|---|---|---|
| AI lấy số của đối thủ làm số của đội | B01 PDF trang 7 (3 triệu người dùng, 97%) | Cho AI ghi số đó là của ai, mã bỏ số không phải của đội |
| Hỏi "kết quả mong đợi" khi slide không có phần này | B02, B03, B04, B05 | Có thể là hỏi đúng; người trong nhóm xem lại đáp án |
| Không nhận ra slide "Chúng tôi làm gì" là giải pháp | B03 slide 3 | Thêm cách gọi, hoặc để AI đoán rồi người xác nhận |
| So nhầm hai thứ khác nhau cùng tên trường | B04 PDF trang 6 (tiếng Tày 76%, tiếng Nùng 71%) | Ghi thêm số đó đo cái gì |
| Sót tên trưởng nhóm ở trang bìa | B01, B03 PDF trang 1 | Chưa ảnh hưởng đếm thành viên |
| Lấy hạn của mục tiêu làm ngày ra mắt | B01 PDF trang 6 | Đã tự chuyển cho người xem |
| AI đọc cùng một hồ sơ mỗi lần một khác | B04 lúc 7 lúc 12 cảnh báo | Đã xử lý ở bản đang dùng (`nhanh/ai/doc_chac.py`), bản khóa giữ nguyên để so. Xem [trang-thai.md](trang-thai.md) |
| Đáp án số trường của B01 chưa nhất quán | "mâu thuẫn" hay "cần hỏi" | Người trong nhóm quyết |
| 6 hồ sơ cũ bị hỏi số thành viên dù đếm được tên | A01, A04, A05, A06, A07, A08 | Quyết định luật: đếm đủ tên và không quá 5 thì có cần hỏi không |

## Trước lần đo tới

- Tệp chạy đo nằm ngoài `loi/` đã có ở `do-nhom/`, đo cả bản khóa và bản đang dùng trên cùng bộ hồ sơ.
- Còn thiếu: 5 hồ sơ do người khác viết. Lời nhắn soạn sẵn ở `do-nhom/loi-nhan.md`.
- Người trong nhóm đọc và chốt cách chấm ở đầu `do-nhom/do_nhom.py` trước khi khóa bộ.

## Trước khi cho giám khảo xem hoặc mở công khai

- Soát lại repo trước khi mở: khóa, email, tên đội, đường dẫn trên máy, chữ trong PDF, slide và sổ.
- Chọn giấy phép mã nguồn. Repo chưa có tệp LICENSE.
- Mã nguồn giao diện nằm ở repo riêng `medaka-ui-2`. Ở đây chỉ có bản đã dựng.

## Giới hạn đã biết

- Chữ ẩn: chưa đọc chữ trong khối `mc:AlternateContent`, nền ảnh EMF thì hỏi người, bấm “Báo nhầm” không đưa chữ lại cho AI đọc. Chưa xét hàng ẩn và chữ trắng trong Excel.
- Thư: máy không tự biết mọi câu lộ. Câu nào không có trong thư mẫu thì người duyệt phải đọc và xác nhận, bấm mà không đọc thì vẫn lọt.
- Bảng không kẻ ô trong PDF; bảng tiền trong slide (chưa lấy đơn vị ở tiêu đề, chưa cộng kiểm); video. Trang ảnh đã có AI chép chữ, chưa thử với bản quét mờ hoặc ảnh chụp nghiêng.
- Sổ không ghi số lần gọi lại AI, nên chưa tách được thời gian chờ hạn mức khỏi thời gian đọc.
- Màn hình Người xem lỗi: máy đã tính trễ bao lâu nhưng quyết định "Quá hạn nộp" vẫn do người chọn; hồ sơ được máy kiểm lại thì chỉ phải đánh giá lại cảnh báo mới hoặc đã đổi; hiện ảnh trang slide cần LibreOffice (bản Docker có sẵn).
- Chưa có đăng nhập, chưa thử PostgreSQL. n8n mới chạy trên một máy. Nhánh 7 chưa đọc nội dung chứng từ.
- Gemini gói miễn phí có lúc báo bận (503) hoặc hết lượt mỗi phút. Luồng vẫn đi tiếp, nhưng hồ sơ đó phải chạy lại nhánh 1 để có AI đọc.
- Nơi gọi AI: chỉ Gemini đã đọc hồ sơ thử thật. 11 nơi còn lại mới thử bằng câu trả lời giả, chưa biết đọc đúng tới đâu; mọi con số đo trong tài liệu đều là của Gemini.
- Phân quyền (NFR07): chưa có đăng nhập và bốn vai. Ai mở được Medaka trên máy ban tổ chức là làm được mọi việc với tên tự điền.
- Bảng điểm là một tệp Excel chung. Medaka không hiện điểm của từng người, nhưng ban tổ chức chuyền tay một tệp thì giám khảo sau thấy điểm người trước. Nên gửi mỗi người một bản rồi gộp lại.
- Việc bị từ chối đã ghi vào bảng `bi_tu_choi` trong sổ, chưa có màn hình để xem. Cũng chưa có một màn hình gom toàn bộ lịch sử của một hồ sơ (FR31).
- Sao lưu (NFR15) phải gõ lệnh, chưa tự chạy mỗi ngày. Chưa ghi số token và chi phí AI cho từng hồ sơ (NFR16).
- Hồ sơ tiếng Trung: mới thử với AI giả, chưa thử với Gemini thật.
- Tên giám khảo: tên chỉ có chữ Latin (Chan Tai Man) và tên chỉ có chữ Hán trong hồ sơ (陳大文) thì máy không so được, màn hình ghi rõ để người giao tự so. Danh sách họ, chức danh và tên trường nằm ở `cau-hinh/ten-tieng-trung.json`, thiếu thì thêm vào đó.
- Bảng tiền trong Excel: mỗi bảng chỉ cộng kiểm một cột tiền. Ô tổng là công thức mà tệp không lưu sẵn kết quả, hoặc tổng nằm ở cột khác, thì máy bỏ qua và không báo. Bảng có ô tiền không đọc được cũng không kết luận.
- Bản tiếng Hong Kong cần một người Hong Kong đọc lại, nhất là tên các bước và thư.
- Chưa dịch: lời người viết thêm, lý do do AI đối chiếu ghi khi bỏ một câu, lỗi trong tệp chương trình tự thêm, tệp Excel tải về, màn hình cũ `/quy-trinh`. Thư được duyệt vẫn là bản tiếng Việt, vì phần chặn lộ điểm và tên giám khảo mới kiểm được tiếng Việt.
- Nhận hồ sơ tự động: trang nộp mới chạy trên máy này, muốn thí sinh ở ngoài vào thì ban tổ chức phải tự đặt lên máy chủ có HTTPS. Trang nộp chưa chặn việc gửi dồn dập ngoài giới hạn dung lượng và số tệp. Hộp thư mới thử với máy chủ thư giả, chưa thử với Gmail thật. Hồ sơ vào qua n8n chưa được xếp đúng hạn hay trễ hạn.
- Chưa có nút gia hạn: đổi hạn giữa vòng là đổi luật. Muốn châm chước thì nhận từng bài trễ, có ghi lý do. Bài không nhận chưa có thư mẫu để báo đội.
- AI lỗi lúc máy tự nhận thì hồ sơ vẫn vào sổ, nhưng người phải bấm kiểm lại, máy chưa tự thử lại.
- Bộ luật Excel chỉ có các mục hay dùng. Trả lời sẵn cho ô "Cần hỏi sớm", tiêu đề slide khác và nhãn video thì phải viết trong tệp `.json`.
- LibreOffice trên Windows vẽ dòng có cả chữ lẫn biểu tượng cảm xúc (✅, 🚀) đè lên nhau, nên dòng đó không tô vàng được. Bản Docker không bị.
- Video chỉ được giữ lại và liệt kê, máy chưa xem. Tệp `.msg` của Outlook chưa đọc được.
- Phòng hồ sơ: phần hỏi AI mới thử với AI giả, chưa thử với Gemini thật. Ảnh trang gốc vẫn hiện tên thật của thí sinh, giống bộ tài liệu chấm; tên chỉ được che trong lời trợ lý và trong phần gửi cho AI.
- Phòng hồ sơ khi không có khóa AI chỉ tìm theo chữ: hỏi bằng thứ tiếng khác với hồ sơ thì chỉ ra được các mục có trong sổ, như số người dùng, kinh phí, giá.
- Lớp tập chấm: chưa có mật khẩu nên không chặn được giám khảo mở bài của người khác để xem chuẩn trước. Bài mẫu chỉ nhận PDF và mỗi lúc mở một bài. Điểm chuẩn của bài có sẵn do người làm Medaka đặt, chưa có giám khảo thật nào xem lại.
- Đợt tiền: chưa có mật khẩu và chưa phân quyền, nên một người vừa duyệt vừa ghi đã chuyển được; quỹ thật thường cần hai người. Tên đợt và tên kỳ trong lịch giữ nguyên chữ người gõ, tên theo mẫu thì màn hình dịch được. Thư nhắc chỉ có bản tiếng Việt. Mẫu quỹ khởi nghiệp là tự đặt, chưa có quỹ nào xem.
