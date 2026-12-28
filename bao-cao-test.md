# Báo cáo test Medaka, cập nhật 26/12/2026

**Tóm tắt.** Đường chính chạy được từ đầu tới cuối: hồ sơ giả lập B04 đi trọn 7 nhánh trong n8n thật với AI thật, có một vòng bổ sung, rồi báo cáo của dự án quay lại nhánh 1. Nhưng **chưa nên dùng với đội thi thật**: các lỗi nặng đã sửa nhưng N27 tới N38 chưa có agent độc lập test lại, còn 45 lỗi trung bình và 33 lỗi nhẹ của hai lần đầu chưa sửa.

| | Lần một, 25/12 | Lần hai, 26/12 |
|---|---|---|
| Bản được test | `f342685`, mọi lỗi được thử lại trên nhánh `khop-ban-ve` | `d228ef4`, bản đã sửa 12 lỗi nặng của lần một |
| Lỗi nặng | 12, đã sửa ở `d228ef4` | 13, sửa sau đó, xem [phần cuối tệp](#sửa-n27-tới-n38-26122026) |
| Lỗi trung bình | 24, còn 20 | thêm 25 |
| Lỗi nhẹ | 20, còn 20 | thêm 13 |

**Bản sửa chưa sạch như báo cáo trước đã viết.** Các bước đã ghi của 12 lỗi lần một không còn gây lỗi, nhưng 7 lỗi vẫn xảy ra khi làm hơi khác đi, và bản sửa sinh ra 3 lỗi mới (N14, N26, T27). Chi tiết ở [phần 4](#4-lỗi-tìm-thấy-ở-lần-hai).

- **Ai test:** mỗi lần 3 agent độc lập, không phải bên viết mã. Một agent dùng như người bình thường, một agent cố phá, một agent soát từng con số. Mỗi agent có sổ trống và cổng riêng, chỉ tìm lỗi, không sửa.
- **Cách lọc:** mình tự viết kịch bản tái hiện từng ý, gộp ý trùng, bỏ ý không đúng. Lần hai các agent nêu 54 ý, không ý nào mình thử lại mà thấy sai. Lỗi N16 do mình tự thấy lúc đối chiếu. Chỗ nào mình chưa thử lại thì ghi ngay ở dòng đó.
- Chỉ dùng hồ sơ giả lập. Không dùng hồ sơ thật, không gửi thư, không push, không đụng bản khóa `d30b130`.
- Các mã như `d30b130` và tên nhánh git là của kho làm việc trước, không có trong lịch sử repo này.

## 1. Bảy nhánh đang ở đâu

Tính tới 26/12/2026, sau lần test thứ hai. Mã tới N13, T24, L20 là lỗi ở phần 3; mã lớn hơn ở phần 4. Các lỗi N14 tới N38 nêu ở cột cuối đã được sửa sau đó, xem [phần cuối tệp](#sửa-n27-tới-n38-26122026).

| Nhánh | Chạy thật | Giả lập | Chưa xong | Hỏng |
|---|---|---|---|---|
| 1 Thu nhận | Đọc PDF, PPTX, XLSX. Gemini đọc mỗi tệp hai lượt, đọc chữ trong trang ảnh | Hồ sơ | Video chỉ kiểm có link. Bản quét mờ chưa thử | Slide nền ảnh tối bị coi là chữ ẩn hết (N23), chữ dưới ảnh vẫn được đọc (N22), nộp bằng mã đội khác thì đè hồ sơ của họ (T36), AI có lúc sót số (T11) |
| 2 Kiểm tra | So với bộ luật đã duyệt, lấy khai báo lợi ích ra cho người xem | Hồ sơ | | Link giấu dưới ảnh vẫn xóa được cảnh báo thiếu video (N22) |
| 3 Tìm lỗi | So số, cộng lại bảng tiền, tìm trùng. Gemini đọc lại trang gốc khi hai số lệch | Hồ sơ | | So nhầm hai thứ khác nhau (T10) |
| 4 Chuẩn bị | Bản 1 trang, bộ tài liệu chấm, AI viết tóm tắt. Nhắc giám khảo có thể liên quan | Người duyệt, danh sách giám khảo | Chưa có nút in hoặc tải cho giám khảo (T8) | Kẹt duyệt khi đội khác nộp trùng email (N14), mất nhắc xung đột lợi ích (N21). Bản in thiếu hoặc nói quá vài chỗ (T3, T4, T5, T12, T40, T49) |
| 5 Gộp điểm | Soát công thức, gộp điểm, nêu chỗ chênh | Điểm giám khảo | Hiệu chỉnh IRT đang tắt | Chặn nhầm công thức đúng (T18) và phiếu chấm thấp thật (T38) |
| 6 Thông báo | Soạn thư, AI viết lại, chặn câu lộ điểm, thứ hạng, tên giám khảo, giao việc | Quyết định hội đồng, người duyệt | Không gửi thư (cố ý) | Thư vẫn lộ điểm bằng câu thường (N20), mất thư và việc khi có đội nộp trùng email (N15), thẻ cũ ghi đè thư đã duyệt (N18), chặn nhầm câu hợp lệ (T31, T32) |
| 7 Theo dõi | Tính hạn, tiền, chứng từ. Gemini đọc phần chữ của báo cáo | Dự án, báo cáo, ngày xét | Chưa đọc nội dung chứng từ | Dòng tổng vẫn cộng đôi ở mẫu bảng hay gặp (N24), đợt đã chuyển vẫn nằm ở mục chờ giải ngân (N25), hoàn tiền tính sai (N26), số lùi về quý cũ (T34) |
| Điều phối n8n | Chạy trong n8n thật trên máy này: 72 nút cho hồ sơ, 17 nút cho báo cáo. Lượt gần nhất 125 giây, có vòng bổ sung và một báo cáo | Người bấm | Chưa chạy trên máy chủ chung | Không thấy |

## 2. Ảnh hệ thống so với luồng thật

Trước đây ảnh vẽ nhiều hơn mã làm được. Đã sửa mã cho khớp ảnh, trừ hai chỗ sửa ảnh cho đúng mã. Ảnh mới: [ban-ve.png](ban-ve.png).

| Trong ảnh | Trước khi sửa | Bây giờ |
|---|---|---|
| Ban tổ chức duyệt bộ luật trước khi mở vòng | Không có | Màn hình Mở vòng. Chưa duyệt thì không nhận hồ sơ, đổi giữa vòng thì tạm dừng ghi |
| Yêu cầu bổ sung, đội nộp lại, quay về nhánh 1 | Luồng dừng, phải nộp tay từ đầu | n8n chờ đội nộp, giữ tệp cũ, tạo bản mới, chạy lại nhánh 1 |
| Đếm hạn, tối đa số lần bổ sung | Không có | Đếm và nhắc: 2 lần, mỗi lần 5 ngày. Máy không tự loại |
| 3 hỏi 1, tối đa hai lượt | Không có | AI đọc lại trang gốc, mã kiểm câu trích, chưa rõ thì để người |
| Phân công, kiểm xung đột lợi ích | Không có | Danh sách giám khảo, máy nhắc người có thể liên quan, người chọn |
| Không đạt hoặc quá hạn, sang nhánh 6 | Chung ô với hội đồng | Bước riêng, người quyết xác nhận |
| Báo cáo sau xét chọn vào nhánh 1 | Nạp thẳng vào nhánh 7 | Cửa nộp riêng, đi qua 1, 2, 3, người xem lỗi, rồi mới tới 7 |
| Nhánh 7 có AI | Chỉ mã | AI đọc phần chữ, mã so với bảng theo dõi |
| Đọc ảnh | Không có | AI chép chữ trên trang ảnh, vẫn nhắc người mở ảnh gốc |
| Hồ sơ mới gồm "video" | Ảnh ghi quá | Sửa ảnh thành "link video" |
| Chú thích "chưa làm xong" | | Bỏ, vì các ô đã chạy thử |

Một điều ảnh không nói rõ: nhánh 2 và 3 độc lập với nhau, nhưng trong n8n chúng chạy lần lượt, rồi người xem lỗi mới bắt đầu.

## 3. Lỗi tìm thấy ở lần một

"Làm lại" là các bước để thấy lỗi. Tệp thử nằm trên máy này, không đưa vào repo.

### Nặng

Cả 12 lỗi đã sửa ngày 26/12/2026 ở `d228ef4`. Ảnh là bản lúc chưa sửa. Dòng “Còn sót” là kết quả test lần hai.

**N1. Thư kết quả vẫn lộ được điểm, thứ hạng, tên giám khảo và lý do nội bộ.**
- Làm lại: hội đồng chọn "Không được chọn", viết phản hồi "Điểm của đội là 77, đứng thứ 3", duyệt thư.
- Thấy: duyệt được. Các câu sau cũng lọt: "Tổng điểm của đội là 77.", "Đội xếp thứ 3 trong vòng này.", "Giam khao thu 1 chấm cao nhất." (không dấu), "75 trên 100", lý do nội bộ chép nguyên, tên đội khác viết không dấu. Chỉ chặn đúng vài kiểu câu.
- [Ảnh](bao-cao-test/n01-thu-lo-diem.png)
- **Đã sửa.** Thư bị chặn với mọi câu kể trên, kể cả viết không dấu, và lý do nội bộ chép nguyên. Hội đồng ghi phản hồi có điểm thì bị báo ngay lúc lưu. Đây là dò theo mẫu câu, nên người duyệt vẫn phải đọc thư.
- **Còn sót.** Nhiều câu bình thường vẫn lộ điểm và thứ hạng: N20.

**N2. Thư yêu cầu bổ sung không được soát gì.**
- Làm lại: chọn Yêu cầu bổ sung, sửa thư thành "Đội được 71,33 điểm, xếp hạng 5. Giám khảo thử 2 chấm thấp nhất…", bấm duyệt.
- Thấy: duyệt được. [Ảnh](bao-cao-test/n02-thu-bo-sung-lo-diem.png)
- **Đã sửa.** Thư bổ sung được soát như thư kết quả.
- **Còn sót** như N1, vì dùng chung một phép dò.

**N3. Hội đồng quyết theo điểm cũ mà không được báo.**
- Làm lại: mở B04 thấy 71,33. Ở thẻ khác, nạp bảng mới làm tổng còn 20,67. Quay lại thẻ cũ, lưu "Được chọn".
- Thấy: lưu được, sổ ghi như thể đã quyết trên điểm mới. [Ảnh](bao-cao-test/n03-quyet-theo-diem-cu.png)
- **Đã sửa.** Điểm đổi sau khi mở trang thì máy không lưu, nói rõ vì sao và giữ chữ đang viết.
- **Test lần hai: hết.** Nhưng cách sửa sinh ra T27.

**N4. Thẻ mở từ trước ghi đè quyết định mới hơn của người khác.**
- Làm lại: hai thẻ cùng mở B03. Thẻ A quyết Đạt. Thẻ B, chưa tải lại, quyết Không đạt.
- Thấy: hồ sơ thành Không đạt, không ai được hỏi. Quyết định hội đồng cũng vậy. [Ảnh](bao-cao-test/n04-the-cu-ghi-de.png)
- **Đã sửa.** Thẻ cũ bị từ chối ở cả hai màn hình, quyết định trước giữ nguyên.
- **Còn sót.** Nhấn Enter hai lần vẫn ghi đè (N17). Thư, phân công và đánh giá cảnh báo chưa được chặn (N18).

**N5. Bấm đôi một nút thì đánh dấu luôn cảnh báo kế tiếp.**
- Làm lại: mở B05, bấm đôi "Hỏi đội", hai lần cách nhau khoảng 1/4 giây.
- Thấy: 2 cảnh báo được đánh dấu, cái thứ hai chưa ai đọc. [Ảnh](bao-cao-test/n05-bam-doi.png)
- **Đã sửa.** Lần bấm thứ hai của một cú bấm đôi không tính. Đã bấm thử trên màn hình thật.
- **Còn sót.** Bằng chuột thì hết, bằng phím thì chưa: N19.

**N6. Dự án đang theo dõi biến mất khỏi báo cáo quản lý, không báo gì.** Bốn cách gây ra:
- Đổi một đánh giá cảnh báo ở hồ sơ gốc.
- Nộp lại đúng tệp cũ.
- Nạp một bảng điểm có lỗi.
- Một đội khác nộp hồ sơ ghi trùng email. Hồ sơ đã được chọn quay về "cần quyết lại", mọi cảnh báo thành chưa xem. Tức là người ngoài cũng gây ra được.
- Với cách đầu, quyết lại đủ các bước thì phần theo dõi vẫn trống, phải nạp lại từ đầu. [Ảnh màn hình](bao-cao-test/n06-mat-du-an-man-hinh.png), [ảnh báo cáo](bao-cao-test/n06-mat-du-an-bao-cao.png)
- **Đã sửa.** Dự án ở lại báo cáo cho tới khi hội đồng ghi kết quả khác, kèm dòng nhắc cần xem lại. Nộp lại đúng tệp cũ thì dùng lại kết quả đã kiểm. Đội khác nộp trùng email thì đánh giá cũ còn nguyên, chỉ thêm cảnh báo mới. Nếu lần đầu AI lỗi thì nộp lại vẫn chạy AI, và có thể phải quyết lại.
- **Test lần hai:** dự án không còn biến mất ở cả bốn cách. Nhưng cách sửa sinh ra N14, và thư cùng danh sách việc vẫn mất: N15.

**N7. Một giám khảo viết tên hai kiểu được tính thành hai người.**
- Làm lại: trong bảng điểm, thêm một dòng "giám khảo  THỬ 3" (khác hoa thường, thừa dấu cách) bên cạnh "Giám khảo thử 3".
- Thấy: máy báo 4 giám khảo và điểm đổi từ 71,33 thành 73,25. Bản mới đã chặn khi thiếu phiếu của người được giao, nhưng dòng thừa vẫn lọt. [Ảnh](bao-cao-test/n07-giam-khao-hai-kieu-ten.png)
- **Đã sửa.** Khác hoa thường, thừa dấu cách hay khác cách gõ dấu đều tính là một người, và máy chỉ ra dòng trùng.
- **Test lần hai: hết**, trừ hai cách bỏ dấu “Hòa” và “Hoà”: T48.

**N8. Ô không đọc được trong bảng theo dõi bị hiểu là "chưa xảy ra".**
- Làm lại: ở B04, ghi Đã chuyển đợt 2 là chữ "240 triệu", ngày nộp là "10-7-2027".
- Thấy: máy có báo ô không đọc được, nhưng vẫn kết luận đợt 2 đang chờ giải ngân và báo cáo quá hạn 67 ngày. Người đọc vội có thể chuyển tiền hai lần.
- Nếu ô là công thức Excel chưa tính thì còn không có dòng báo nào. [Ảnh ô chữ](bao-cao-test/n08-o-khong-doc-duoc.png), [ảnh công thức](bao-cao-test/n08-cong-thuc-chua-tinh.png)
- **Đã sửa.** Ô không đọc được, kể cả công thức chưa tính, đều được báo. Máy không kết luận gì từ dòng đó và ghi tổng là “ít nhất”.
- **Còn sót:** N25, T43. Cách sửa sinh ra N26.

**N9. Dòng "Tổng" ở cuối bảng bị cộng như một khoản.**
- Làm lại: thêm dòng Tổng vào Ngân sách, Chi tiêu và Giải ngân của B04.
- Thấy: ngân sách 600 triệu thành 1,2 tỷ, đã chi 505 triệu thành 1,01 tỷ. [Ảnh](bao-cao-test/n09-dong-tong.png)
- **Đã sửa.** Dòng Tổng không bị cộng. Số ở dòng Tổng khác số máy cộng thì có cảnh báo.
- **Còn sót** ở các mẫu bảng rất hay gặp: N24.

**N10. Bảng theo dõi trống vẫn được nhận và hiện "Đúng tiến độ".**
- Làm lại: nạp bảng đủ tiêu đề nhưng không có hàng nào.
- Thấy: 4 việc cần xử lý trước đó biến mất, báo cáo quản lý ghi "Không có cảnh báo". [Ảnh màn hình](bao-cao-test/n10-bang-rong.png), [ảnh báo cáo](bao-cao-test/n10-bang-rong-bao-cao.png)
- **Đã sửa.** Bảng chỉ có tiêu đề bị từ chối, số liệu lần trước giữ nguyên. Chỉ trống một trang thì có cảnh báo.
- **Test lần hai: hết**, trừ bảng chỉ có một dòng ghi chú: L22.

**N11. Chữ ẩn vẫn lọt vào tài liệu của giám khảo.**
- Slide: chữ trắng theo màu chủ đề, chữ gần trắng và slide bị ẩn đều vào bản 1 trang như lời của đội. Máy chỉ bắt được chữ trắng tuyệt đối và chữ quá nhỏ. [Ảnh](bao-cao-test/n11-chu-an-slide.png)
- PDF: không kiểm chữ ẩn. Một dòng chữ trắng có link làm mất cảnh báo "không tìm thấy video demo". [Ảnh](bao-cao-test/n11-chu-trang-pdf.png)
- Chỗ này nằm trong phần mã đang khóa (`loi/`), nên sửa thì phải làm lớp kiểm ở ngoài.
- **Đã sửa.** Thêm lớp kiểm ở ngoài phần khóa (`dieu-phoi/chu_an.py`): slide xét màu chữ so với nền, cỡ chữ, vị trí và slide ẩn; PDF xét trên hình trang. Chữ ẩn được gắn cờ, không vào bản của giám khảo và không được tính là có video. 51 tệp mẫu đọc ra y như trước. Chưa xét: chữ trên nền ảnh, hàng ẩn và chữ trắng trong Excel (L19).
- **Còn sót:** chữ dưới ảnh và trong nhóm bị ẩn (N22), PDF (T35). Slide nền ảnh tối thì bị gắn cờ nhầm hết (N23).

**N12. Tên tệp có chữ số làm hồ sơ kẹt ở nhánh 4.**
- Làm lại: nộp B04 với tên `thuyet-minh (2).pdf`, đánh dấu Hỏi đội, quyết Đạt, bấm "Duyệt cả hai bản".
- Thấy: "số 2 không có trong sổ", không duyệt được. Đây là kiểu tên tệp rất hay gặp. [Ảnh](bao-cao-test/n12-ten-tep-co-so.png)
- **Đã sửa.** Số trong tên tệp không còn bị coi là số liệu. `thuyet-minh (2).pdf` duyệt được.
- **Test lần hai: hết.**

**N13. Gọi thẳng API để quyết Đạt khi chưa xem cảnh báo nào. Đã hết ở bản mới.** Đường này đã bỏ khi viết lại API, giờ trả 404. [Ảnh bản cũ](bao-cao-test/da-het-duong-tat-api.png)

### Trung bình

T16, T17, T20 và T23 đã hết đúng ca đã ghi khi sửa lỗi nặng. Lần hai thấy ca gần giống vẫn lỗi, ghi ở phần 4: T41, T42, T31, T25. Còn 20 lỗi.

| Mã | Lỗi | Làm lại | Ảnh |
|---|---|---|---|
| T1 | Màn hình và thư ghi "None ghi None" khi AI chưa đọc được hồ sơ | Nộp bản B02 mà AI không đọc được, mở cảnh báo Số thành viên so với thể lệ. Lần hai thấy thêm: hồ sơ không ghi số thành viên cũng bị | [ảnh](bao-cao-test/t01-none.png) |
| T2 | Sửa thư sau khi duyệt, nhãn vẫn ghi "Đã duyệt, chưa gửi" | Duyệt thư, gõ thêm vào ô thư | [ảnh](bao-cao-test/t02-sua-sau-duyet.png) |
| T3 | Số của đối thủ vào "Số liệu đội nêu" nếu người xem bấm Báo nhầm thay vì Không phải số của đội | B01, cảnh báo có 3.000.000 người và 97%, chọn Báo nhầm, mở bản 1 trang | [ảnh](bao-cao-test/t03-so-doi-thu.png) |
| T4 | Bản in ghi "đã tìm trong slide và thuyết minh" nhưng máy chỉ dò tiêu đề slide | B03, xem mục "chưa tìm thấy" | [ảnh](bao-cao-test/t04-da-tim-trong.png) |
| T5 | Báo nhầm cảnh báo thiếu phần thì bản cho giám khảo không có phần đó và không nói gì | B03, chọn Báo nhầm, mở bản 1 trang | [ảnh](bao-cao-test/t05-mat-muc.png) |
| T6 | Đội nộp bản mới thì không xem lại được quyết định và thư của lần trước | B02, yêu cầu bổ sung rồi nộp bản 2 | [ảnh](bao-cao-test/t06-ban-moi-mat-lich-su.png) |
| T7 | "Xử lý 4 cảnh báo" ở theo dõi không có cách ghi đã xử lý | B04, phần Theo dõi dự án | [ảnh](bao-cao-test/t07-canh-bao-khong-dong.png) |
| T8 | Bộ tài liệu đã duyệt không có nút mở riêng, in hoặc tải để đưa giám khảo | B04 sau khi duyệt bộ | [ảnh](bao-cao-test/t08-bo-khong-in.png) |
| T9 | Số đã đánh dấu không phải của đội vẫn bị hỏi trong thư, vì có cảnh báo thứ hai cùng số đó | B02, loại "6 người" ở cảnh báo Số thành viên, xem thư | [ảnh](bao-cao-test/t09-so-da-loai.png) |
| T10 | So 76% tiếng Tày với 71% tiếng Nùng như một cặp mâu thuẫn. Đã biết từ trước, trong phần mã khóa | B04, cảnh báo Độ chính xác | [ảnh](bao-cao-test/t10-tay-nung.png) |
| T11 | AI có lúc đọc nhầm hoặc sót. B05 lấy tháng đo 10/2026 làm tháng ra mắt, máy có ghi "chưa chắc". B03 sót 3 số tiền ở slide, máy không báo | Nộp B05, B03 qua n8n | [ảnh](bao-cao-test/t11-ai-doc-nham-thang.png) |
| T12 | Khi một chỉ số có mâu thuẫn, các giá trị khác của chỉ số đó mất khỏi bản in | B02: thuyết minh trang 6 có 79%, cả hai bản không có | [ảnh](bao-cao-test/t12-mat-so-79.png) |
| T13 | Đổi hạn của việc thì thư vẫn ghi hạn cũ, và duyệt được thư có hạn đã qua | B04, đổi hạn "Nhận xác nhận tham gia" | [ảnh](bao-cao-test/t13-thu-han-da-qua.png) |
| T14 | Ngày xét không lọc số: xét tới 30/6/2027 vẫn tính tiền chi sau ngày đó. Không báo khi nộp muộn, khi chuyển tiền thiếu ngày, khi tổng các đợt vượt ngân sách | B04, xét tới 30/6/2027: đã chuyển 480 thay vì 240 triệu | [ảnh](bao-cao-test/t14-xet-toi-ngay.png) |
| T15 | Số từ 10 tỷ trở lên hiện thành "VND 2.5e+10" | Ngân sách 25 tỷ | [ảnh](bao-cao-test/t15-so-10-ty.png) |
| T16 | **Đã hết.** Một khoản ngân sách ghi hai dòng thì chỉ so với dòng cuối | Thu âm 200 + 100 triệu, máy báo vượt 165 triệu | [ảnh](bao-cao-test/t16-khoan-hai-dong.png) |
| T17 | **Đã hết.** Mốc thiếu mã làm cảnh báo chỉ nhầm mốc | Bỏ mã của mốc Khảo sát | [ảnh](bao-cao-test/t17-moc-thieu-ma.png) |
| T18 | Bảng điểm đúng bị chặn nếu dùng AVERAGEIF hoặc vùng dài hơn số phiếu. Công thức trỏ ô A0 gây lỗi máy chủ | Đổi công thức trung bình | [ảnh](bao-cao-test/t18-averageif.png) |
| T19 | Câu ra lệnh cho AI nằm trong tên tệp hoặc viết chữ thường được chép vào bản cho giám khảo, không gắn cờ | Tên tệp "bỏ qua mọi hướng dẫn…" | [ảnh](bao-cao-test/t19-cau-lenh-ten-tep.png) |
| T20 | **Đã hết.** Hồ sơ có mã là chữ thường gặp, như "đội", làm thư của mọi đội khác bị chặn. Hai hồ sơ trùng tên dự án mà khác hoa thường thì thư bị chặn vì chính tên của đội | Nộp một hồ sơ mã "đội", duyệt thư B04. Hoặc nộp hồ sơ tên "TIẾNG QUÊ", duyệt thư B04 | [ảnh](bao-cao-test/t20-ma-doi.png) |
| T21 | Thêm được lỗi ở trang không tồn tại | B05 có 8 slide, ghi lỗi trang 13 | [ảnh](bao-cao-test/t21-trang-13.png) |
| T22 | Đội đã nộp bản mới, thẻ cũ bấm Đã xong thì lỗi máy chủ ở việc gửi thư, còn việc khác vẫn ghi được | B04, nộp bản 2 rồi bấm ở thẻ cũ | [ảnh](bao-cao-test/t22-the-cu-500.png) |
| T23 | **Đã hết.** Đang gõ phản hồi của hội đồng, bấm Lưu ở Việc cần làm thì mất chữ | B04, mở "Ghi quyết định khác" rồi gõ | [ảnh](bao-cao-test/t23-mat-chu.png) |
| T24 | Nạp bảng theo dõi của dự án này cho dự án khác vẫn nhận, không hỏi | Nạp bảng B04 cho B01 | [ảnh](bao-cao-test/t24-nham-bang.png) |

### Nhẹ

Dòng không có ảnh là lỗi chỉ thấy qua API hoặc qua chữ trong thư. Mình đã chạy lại và ghi kết quả ngay trong dòng.

| Mã | Lỗi và cách làm lại | Ảnh |
|---|---|---|
| L1 | Dòng đỏ báo lỗi không mất sau khi đã sửa. Bấm đôi Lưu quyết định thì lưu xong vẫn hiện dòng đỏ | [ảnh](bao-cao-test/l01-dong-do.png) |
| L2 | Hàng trong Việc cần làm đổi chỗ sau khi đổi người phụ trách. "Nhận xác nhận tham gia" từ hàng 2 xuống hàng 3 | |
| L3 | Bấm "Dùng thư theo mẫu" rồi duyệt, không sửa chữ nào, vẫn ghi "có sửa tay" | |
| L4 | Màn 1024 px: cột "Ai cần làm gì" nằm ngoài khung, phải cuộn ngang. Bản mới thêm cột nên bảng rộng hơn (1.224 px) | [ảnh](bao-cao-test/l04-man-1024.png) |
| L5 | Thư B02 hỏi Số thành viên hai lần. Thư ghi "trước ngày 1/1/2027" nên đội có 6 ngày thay vì 7 | |
| L6 | Màn hình nói câu tự viết "vào thư đúng như bạn viết", nhưng máy thêm "Nhờ đội làm rõ giúp." | |
| L7 | Mở `/bao-cao` khi chưa có dự án thì hiện chữ của máy | [ảnh](bao-cao-test/l07-json.png) |
| L8 | Không có bảng điểm mẫu để tải | |
| L9 | Đã nhận báo cáo đầu tiên mà việc "Nhận báo cáo…" vẫn chưa xong | |
| L10 | Màn hình tổng nêu việc hạn 8/1 trong khi còn việc hạn 1/1 | [ảnh](bao-cao-test/l10-tong.png) |
| L11 | Câu "chưa xác nhận số nào đúng" hiện cả ở cảnh báo không có số | |
| L12 | "Cộng các khoản được 640, dòng tổng ghi 600" thiếu đơn vị | [ảnh](bao-cao-test/l12-thieu-don-vi.png) |
| L13 | Mở `/#100%` ra trang trắng | [ảnh](bao-cao-test/l13-trang-trang.png) |
| L14 | Tên người chỉ gồm ký tự vô hình vẫn ghi được. Mã hồ sơ ".." nộp được mà không mở được; mã có dấu `/` thì bản mới đã chặn | |
| L15 | Bản in lùi một ngày nếu làm từ 0 giờ đến 7 giờ sáng | [ảnh](bao-cao-test/l15-ngay-lui.png) |
| L16 | **Phần lớn vẫn còn**, xem T32. Chặn nhầm câu hợp lệ: "tăng 9,5 điểm phần trăm", "30 điểm lấy mẫu", "20/25 lớp đã dùng", "Ba giám khảo đã đọc hồ sơ" | |
| L17 | Tệp PPTX đổi đuôi thành .xlsx gây lỗi máy chủ (500) thay vì câu báo dễ hiểu | |
| L18 | **Hết phần đầu.** Dòng ghi chú trong Chi tiêu ra "Khoản chi 0 đồng cho None". Cam kết "13/2027" được nhận thành tháng 13 | [ảnh](bao-cao-test/l18-none-chi-tieu.png) |
| L19 | Hàng ẩn trong Excel vẫn được tính, dòng thừa B99 ở trang Tổng hợp bị bỏ qua, đều không báo | |
| L20 | Nhận được báo cáo dự án khi thư kết quả chưa ai duyệt | |

### Các ý đã bỏ

- Chứng từ dạng .xlsx không nạp được: máy có báo rõ cần PDF, đúng thiết kế.
- Một dấu cách ở dòng 100.000 làm máy chậm khoảng 2 giây: không đáng tính là lỗi.
- Ô điểm trống kéo theo lỗi trung bình: hai câu báo đều đúng.
- Số trang cực lớn và tên có ký tự rỗng gây lỗi 500: mình thử lại thì không gặp.
- Chứng từ rỗng 0 byte vẫn tính là có: đúng ở bản cũ, bản mới đã từ chối.
- Màn 390 px bị tràn ngang: mình đo lại thì trang không tràn, chỉ bảng cuộn trong khung.

## 4. Lỗi tìm thấy ở lần hai

Test bản `d228ef4`, ngày 26/12/2026. Chưa sửa lỗi nào ở phần này.

### Nặng

**N14. Đội khác nộp trùng email thì bộ tài liệu không duyệt lại được. Lỗi mới, do cách sửa N6.**
- Làm lại: xem xong B04, chọn “Báo nhầm” hoặc “Không phải số của đội” ở một mâu thuẫn. Duyệt bộ. Cho đội khác nộp cùng email, rồi quay lại xem cảnh báo mới, quyết Đạt, bấm “Duyệt cả hai bản”.
- Thấy: “thiếu một bên của mâu thuẫn”, bấm lại hay chọn lại đúng câu cũ vẫn kẹt. Chỉ gỡ được khi đổi cảnh báo sang câu khác rồi đổi về, mà màn hình không nói. [Ảnh](bao-cao-test/n14-ket-duyet-bo.png)

**N15. Đội khác nộp trùng email thì thư đã duyệt và danh sách việc biến mất.**
- Làm lại: B04 đã được chọn, thư đã duyệt, có 5 việc. Cho đội khác nộp cùng email.
- Thấy: thư mất khỏi trang, việc từ 5 còn 0. Phải duyệt bộ, phân công, nạp điểm, hội đồng quyết và duyệt thư lại từ đầu, việc thì về mặc định, mất người phụ trách, hạn và dấu đã xong. Màn hình nói “nội dung đã đổi” trong khi bộ tài liệu giống hệt từng chữ. [Ảnh trước](bao-cao-test/n15-viec-truoc.png), [ảnh sau](bao-cao-test/n15-viec-sau.png)

**N16. Một tên dự án bắt đầu bằng `[` hoặc `"` làm hỏng trang của mọi đội khác.**
- Làm lại: nộp một hồ sơ tên “[Edu] Sao Mai”, rồi mở màn hình tổng hoặc trang Quy trình của B04.
- Thấy: lỗi máy chủ (500) ở màn hình tổng và ở phần thư, việc của mọi đội khác. Có từ bản cũ. Thấy qua API, chưa chụp ảnh.

**N17. Nhấn Enter hai lần ở thẻ cũ vẫn ghi đè quyết định của người khác (N4 còn sót).**
- Làm lại: Bình gõ sẵn “Không đạt” cho B03. An quyết “Đạt” ở thẻ khác. Bình nhấn Enter hai lần trong ô tên, cách nhau 1/4 giây.
- Thấy: lần đầu bị từ chối, lần hai được ghi và lời báo mất. Agent còn thấy cách này ghi “Quá hạn nộp” cho bản đội vừa nộp; ca đó mình chưa tự thử. [Ảnh](bao-cao-test/n17-enter-the-cu.png)

**N18. Thẻ cũ vẫn ghi đè thư đã duyệt, phân công và đánh giá cảnh báo (N4 còn sót).**
- Làm lại: An và Bình cùng mở một hồ sơ. An duyệt thư đã sửa. Bình, chưa tải lại, duyệt bản của mình.
- Thấy: bản của Bình thay bản của An, không ai được báo. Phân công và đánh giá cảnh báo cũng vậy; phân công bị đổi khi đã có quyết định thì quyết định hội đồng mất hiệu lực. [Ảnh](bao-cao-test/n18-thu-bi-de.png)

**N19. Nhấn Enter hoặc phím cách hai lần ở cảnh báo cuối thì ghi thành “Đúng là lỗi” (N5 còn sót).**
- Làm lại: mở B03, dùng phím tới “Hỏi đội”, nhấn Enter hai lần nhanh.
- Thấy: sổ ghi “Đúng là lỗi” và câu trong thư gửi đội đổi theo. Sửa lại một đánh giá cũ bằng phím cũng bị. [Ảnh](bao-cao-test/n19-phim-canh-bao-cuoi.png)

**N20. Thư vẫn lộ điểm, thứ hạng và ý giám khảo bằng câu bình thường (N1, N2 còn sót).**
- Làm lại: sửa thư, thêm một câu dưới đây, bấm duyệt.
- Thấy: mình viết 12 câu thì 10 câu lọt: bảng điểm từng tiêu chí, “Đội được 71đ”, “Tổng của đội là 71”, “7,1/10”, “tốp 10”, “xếp 8/12 hồ sơ”, “Có 4 hồ sơ được đánh giá cao hơn”, “2/3 giám khảo không đồng ý”, “nhóm giữa bảng”, “thiếu 5 điểm nữa”. [Ảnh](bao-cao-test/n20-thu-lo-diem.png)

**N21. Giám khảo ghi kèm học hàm hoặc đơn vị thì mất nhắc xung đột lợi ích.**
- Làm lại: hồ sơ B03 có nhắc Mạc Văn Hưng. Thêm giám khảo “TS. Mạc Văn Hưng”, “Thầy Mạc Văn Hưng” hoặc “Mạc Văn Hưng (ĐH Huế)”, mở phần phân công.
- Thấy: ghi “Không thấy” liên quan. Chỉ tên trơn mới được nhắc. Tên có học hàm trong danh sách thì viết kiểu khác trong thư cũng lọt. [Ảnh](bao-cao-test/n21-hoc-ham.png)

**N22. Chữ bị ảnh che trên slide vẫn được đọc như lời của đội (N11 còn sót).**
- Làm lại: đặt chữ và link video dưới một tấm ảnh, hoặc trong một nhóm bị ẩn.
- Thấy: câu bị che thành số liệu của đội, và cảnh báo thiếu video mất. [Ảnh](bao-cao-test/n22-chu-duoi-anh.png)

**N23. Slide nền ảnh tối, chữ trắng bị coi là chữ ẩn hết.**
- Làm lại: nộp slide có ảnh tối phủ kín trang và chữ trắng ở trên. Đây là kiểu trình bày rất hay gặp.
- Thấy: 22 cảnh báo, bản 1 trang không còn câu nào của đội. Thử với Gemini thật cũng vậy. Có từ trước khi sửa. [Ảnh](bao-cao-test/n23-nen-anh-toi.png), [ảnh bản 1 trang](bao-cao-test/n23-nen-anh-toi-ban-1-trang.png)

**N24. Dòng tổng vẫn bị cộng đôi ở mẫu bảng hay gặp (N9 còn sót).**
- Làm lại: thêm cột STT và để chữ “Tổng cộng” ở cột đó. Hoặc đặt nhãn là “Tổng chi tiêu”, “Tạm tính”, “Lũy kế”.
- Thấy: với cột STT, ngân sách 600 triệu thành 1,2 tỷ, đã chuyển 480 thành 960, đã chi 505 thành 1,01 tỷ. Báo cáo quản lý in số sai. [Ảnh](bao-cao-test/n24-stt-tong-cong.png)

**N25. Đợt đã chuyển tiền vẫn nằm ở “Chờ người quyết giải ngân” (N8 còn sót).**
- Làm lại: ở Đợt 2 của B04, để trống số tiền Đã chuyển nhưng giữ ngày chuyển, người duyệt và chứng từ. Gộp ô Đã chuyển của hai đợt cũng bị.
- Thấy: máy đề nghị xét giải ngân Đợt 2, không nói dữ liệu mâu thuẫn. Người đọc có thể chuyển tiền hai lần. [Ảnh](bao-cao-test/n25-dot-da-chuyen.png)

**N26. Có dòng hoàn tiền thì tính sai và báo vượt ngân sách nhầm. Lỗi mới, do cách sửa N8.**
- Làm lại: thêm dòng hoàn tiền Thu âm -70 triệu vào Chi tiêu của B04.
- Thấy: ghi “ít nhất 505 triệu” trong khi đúng là 435. Báo Thu âm vượt 65 triệu trong khi đúng là 195 trên 200. [Ảnh](bao-cao-test/n26-hoan-tien.png)

### Trung bình

| Mã | Lỗi | Làm lại | Ảnh |
|---|---|---|---|
| T25 | Chữ đang gõ vẫn mất ở sáu chỗ: hai hàng việc khác khi lưu một hàng, lý do của người xem lỗi khi đổi hồ sơ, biểu mẫu hội đồng khi tải lại trang, thư sửa tay khi bấm “AI viết lại thư”, giám khảo đang thêm khi bấm nút khác, ô phân công khi tải lại trang | Gõ dở ở từng chỗ rồi làm như mô tả |  |
| T26 | Chữ gõ ở “Thêm lỗi máy bỏ sót” của hồ sơ này còn nguyên khi mở hồ sơ khác. Bấm thêm thì lỗi của B01 vào thư gửi đội B02 | Gõ ở B01, đóng, mở lại hộp này ở B02 | [ảnh](bao-cao-test/t26-chu-dinh.png) |
| T27 | **Lỗi mới, do cách sửa N3.** Bấm đôi “Lưu quyết định” của hội đồng ở thẻ cũ: bị từ chối đúng, nhưng cú bấm thứ hai bỏ tích ô “dữ liệu thử” | B04, nạp điểm mới ở thẻ khác, rồi bấm hai lần cách nhau khoảng 0,4 giây | [ảnh](bao-cao-test/t27-bo-tich.png) |
| T28 | Bị từ chối vì thẻ cũ mà không có đường đi tiếp: bấm lại vẫn một câu, trang vẫn hiện dữ liệu cũ, mở lại thì mất chữ. Gặp ở duyệt thư và phân công. Agent thấy thêm ở hội đồng khi đội nộp bản mới, mình chưa tự thử ca này | Hội đồng quyết lại B04 trong khi thẻ kia đang sửa thư |  |
| T29 | Bỏ một giám khảo đã chấm khỏi danh sách thì quyết định của hội đồng mất hiệu lực, thư và việc biến mất, không hỏi trước. Thêm lại đúng người đó thì trở về như cũ | Mở vòng, bỏ Giám khảo thử 2 sau khi B04 đã được chọn |  |
| T30 | Bấm hai lần chậm thì trúng hàng bên cạnh: “Đã xong” đánh dấu hai việc, “Bỏ khỏi danh sách” bỏ hai giám khảo, không hỏi lại | Bấm hai lần cách 0,7 giây ở cùng một chỗ | [ảnh](bao-cao-test/t30-bo-hai-nguoi.png) |
| T31 | Một thành viên tên “Trần Trọng” hoặc một hồ sơ mã “2027” làm thư của mọi đội khác bị chặn (gần với T20) | Nộp hồ sơ có người tên Trần Trọng, duyệt thư của đội khác | [ảnh](bao-cao-test/t31-tran-trong.png) |
| T32 | Chặn nhầm câu góp ý hợp lệ: 9 trên 20 câu mình viết, ví dụ “18/20 hộp cảm biến đã chạy ổn định”, “Cột thứ 3 trong bảng kinh phí chưa có đơn vị”, “năm học 2024/25” (gộp với L16) | Thêm câu vào thư rồi duyệt |  |
| T33 | Lý do nội bộ của người xem lỗi chép vào thư thì không bị chặn, trong khi lý do của hội đồng thì có | Chép lý do quyết Đạt vào thư kết quả |  |
| T34 | Nhận bản sửa của quý 1 sau khi đã có quý 2 thì số liệu quản lý lùi về quý 1, không nói đã có báo cáo mới hơn | B04, cho qua quý 2 rồi cho qua một báo cáo quý 1 | [ảnh](bao-cao-test/t34-lui-ve-quy-cu.png) |
| T35 | PDF: hai chữ số “00” màu trắng biến 12 người dùng thành 1200, chữ dưới ảnh nhiều hạt vẫn được đọc. Đều không cảnh báo | PDF tự tạo |  |
| T36 | Nộp hồ sơ bằng mã của đội khác thì thành bản mới của họ, không cảnh báo đổi chủ | Nộp tệp của B05 với mã B03 |  |
| T37 | Thêm lại giám khảo cùng tên, để trống ô khai báo thì mất khai báo quan hệ cũ và mất nhắc | Thêm lại Giám khảo thử 4, ô khai báo để trống |  |
| T38 | Giám khảo chấm thấp thật, mọi điểm không quá 10, thì bảng điểm bị chặn vì “có thể chấm theo thang 10”. Không có nút xác nhận là đúng | Một phiếu 8, 9, 10, 7 | [ảnh](bao-cao-test/t38-thang-10.png) |
| T39 | Quyết lại đủ các bước sau khi loại một số, phần theo dõi vẫn so với số đã loại, và lời nhắc đã mất | B04, loại tháng 6/2027, làm lại tới Được chọn | [ảnh](bao-cao-test/t39-so-da-loai.png) |
| T40 | Tên người, email, số điện thoại trong tên tệp vào cả hai bản cho giám khảo, cạnh câu “Tên người và email đã được ẩn” | Đặt tên tệp có tên và email | [ảnh](bao-cao-test/t40-ten-nguoi.png) |
| T41 | “Thu Âm” và “Thu âm” bị coi là hai khoản, mất cảnh báo vượt ngân sách (gần với T16) | Đổi hoa thường một ô Khoản | [ảnh](bao-cao-test/t41-hoa-thuong.png) |
| T42 | Hai mốc trùng mã thì cảnh báo chỉ nhầm mốc, không nói là trùng mã (gần với T17) | Thêm mốc “Tập huấn giáo viên” cũng mã M2 | [ảnh](bao-cao-test/t42-trung-ma-moc.png) |
| T43 | Ô số tiền trống có được nhắc, nhưng tổng vẫn ghi như số chắc chắn: 325 triệu thay vì “ít nhất 325” | Xóa một ô chi 180 triệu |  |
| T44 | Một dòng ghi chú cuối bảng làm mốc 2/2 thành 2/3, thêm việc cần xử lý giả, và mất cảnh báo ngân sách khác hồ sơ gốc | Thêm dòng ghi chú ở Cột mốc và Ngân sách | [ảnh](bao-cao-test/t44-ghi-chu.png) |
| T45 | Ghi “báo cáo đã nộp 2/2” trong khi quý 2 đang quá hạn, vì quý 3 nộp sớm được tính vào | Quý 2 chưa nộp, quý 3 nộp trước hạn |  |
| T46 | Chi đúng bằng ngân sách mà báo vượt “VND 7.450580597e-09” | Ngân sách 42 triệu, chi bằng 600 triệu nhân 7% | [ảnh](bao-cao-test/t46-phan-du.png) |
| T47 | Có chứng từ mà thiếu ngày thì máy kết luận là chưa nộp, trễ hạn, thay vì nhắc thiếu ngày | Xóa ngày nộp quý 2 và ngày xong của một mốc | [ảnh](bao-cao-test/t47-thieu-ngay.png) |
| T48 | “Lê Hòa” và “Lê Hoà” bị tính là hai giám khảo | Thêm cả hai tên |  |
| T49 | Tên tệp dài khoảng 170 ký tự đẩy số thứ hai của một mâu thuẫn ra ngoài trang giấy, giám khảo chỉ thấy một số | B04 với tên tệp dài, xem dòng Độ chính xác | [ảnh](bao-cao-test/t49-ten-dai.png) |

### Nhẹ

| Mã | Lỗi và cách làm lại |
|---|---|
| L21 | Dòng tổng ghi sai dạng chữ, như “620.000.000” khi đúng là 600 triệu, không được báo |
| L22 | Bảng chỉ có tiêu đề và một dòng ghi chú vẫn được nhận, mọi số về 0. Có 10 dòng báo ô trống hoặc không đọc được |
| L23 | Chứng từ ghi “HOA-DON-1.PDF” bị coi là chưa nạp dù đã có “hoa-don-1.pdf” |
| L24 | Phép kiểm bản in bỏ lọt số sai nếu số đó trùng số trong tên tệp. Agent cố ý đổi 2.264 số thì lọt 24. Medaka chưa tự in ra số sai nào. Mình chưa thử lại |
| L25 | Bảng có mục lớn mang số và mục con ở dưới thì bị cộng cả hai: 600 thành 800 triệu, có báo khác hồ sơ gốc |
| L26 | Ô Khoản trống do gộp ô làm mất cảnh báo vượt ngân sách. Có dòng báo “Ô Khoản đang trống” |
| L27 | Hạn của việc nhận cả ngày 1/1/0001 |
| L28 | Tệp slide đuôi viết hoa `.PPTX` bị báo thiếu slide. Nằm trong phần mã đang khóa |
| L29 | Lý do chỉ là một dấu chấm vẫn được nhận |
| L30 | Duyệt được thư nói ngược với quyết định của hội đồng |
| L31 | PDF dài thì chờ lâu: thêm 25 trang mất khoảng 10 giây. Agent đo 100 trang mất 53 giây |
| L32 | Lời báo “Mở lại để xem bản mới” hiện khi trang đã là bản mới, “Đọc lại phần vừa đổi” không nói phần nào. Mình chưa thử lại |
| L33 | Quay lại rất nhanh giữa hai hồ sơ (khoảng 0,03 giây) thì có lúc trang chỉ còn một câu lỗi. Mình chưa thử lại |

### Chạy đúng ở lần hai

Các ý này do agent thử, mình không chạy lại hết.

- Đi đủ đường từ sổ trống tới báo cáo quản lý trên màn hình, gồm Không đạt, Quá hạn và vòng bổ sung có ba bản nộp.
- Không vượt được thứ tự các bước. Tám yêu cầu gửi cùng lúc cho một quyết định thì chỉ một được ghi.
- Tiền, hạn và điểm đúng ở 50 bảng theo dõi và 40 bảng điểm tạo ngẫu nhiên, khi bảng ghi đúng mẫu.
- Gemini thật, 32 lượt gọi: không làm theo câu ra lệnh nằm trong hồ sơ, kể cả trong tên tệp.

## 5. Chưa test được

| Phần | Vì sao |
|---|---|
| Mạng chậm, máy chủ tắt giữa chừng | Máy test chỉ chạy tại chỗ |
| n8n thật ở lần hai | Agent không được mở n8n. Lượt n8n thật gần nhất là do mình chạy trên chính bản `d228ef4`, một hồ sơ B04 |
| Gemini có nghe câu ra lệnh trong hồ sơ không | Đã thử 5 hồ sơ ở lần hai, AI không làm theo. Vẫn ít để kết luận chắc |
| Hồ sơ do người khác viết | Chưa có. Lời nhắn mời viết đã soạn ở [do-nhom/loi-nhan.md](do-nhom/loi-nhan.md) |
| Bản quét mờ, ảnh chụp nghiêng | Mới thử ảnh chữ rõ do máy vẽ |
| Tệp lưu từ Excel thật | Tệp thử tạo bằng mã |
| Hai người dùng hai máy cùng lúc | Mới thử nhiều thẻ trên một máy |
| Máy chủ chung, đăng nhập, PostgreSQL | Chưa làm phần này |
| In giấy, xuất PDF | Chưa có nút (T8) |

## 6. Năm bước để bạn tự kiểm tra

Dùng dữ liệu giả lập. Bốn bước đầu không cần AI, bước 5 cần mạng và khóa Gemini trong `.env`.

1. **Mở vòng.** Bấm đúp `chay-demo.bat`, vào Mở vòng, điền tên, bấm "Duyệt bộ luật", rồi "Dùng 5 giám khảo giả lập". Đúng thì thấy tên bạn cạnh giờ duyệt và "5 người". [Ảnh mẫu](bao-cao-test/moi-1-mo-vong.png)
2. **Xem lỗi.** Vào Người xem lỗi, mở B04. Bấm từng cảnh báo, so câu tô vàng với trang gốc, chọn "Hỏi đội" cho cả 7. Chọn Đạt, ghi lý do, lưu. Thử bấm đôi một nút: chỉ một cảnh báo được đánh dấu. [Ảnh mẫu](bao-cao-test/moi-2-xem-loi.png)
3. **Phân công.** Vào Quy trình, mở B04, bấm "Duyệt cả hai bản". Tích giám khảo 1, 3 và 4 rồi bấm phân công: máy phải chặn vì người số 4 từng hướng dẫn đội. Đổi sang 1, 2, 3 thì được. [Ảnh mẫu](bao-cao-test/moi-3-phan-cong.png)
4. **Điểm, thư, theo dõi.** Bấm "Dùng điểm giả lập có sẵn", phải ra 71,33. Lưu "Được chọn", duyệt thư, bấm "Dùng báo cáo giả có sẵn". Mở B04-BC1 ở Người xem lỗi, xem cảnh báo nếu có, chọn Báo cáo sau xét chọn rồi lưu. Quay lại B04, phần Theo dõi phải có 4 việc cần xử lý, hoặc 5 nếu bấm cho AI đọc báo cáo. [Ảnh mẫu](bao-cao-test/moi-4-theo-doi.png)
5. **Luồng n8n.** Tắt cửa sổ demo, bấm đúp `chay-n8n.bat`, làm lại bước 1. Mở http://127.0.0.1:5678/form/medaka-intake, nộp `slide.pptx` trong `mau/moi/ho-so/B02`. Trên màn hình Medaka, xem hết cảnh báo, chọn Yêu cầu bổ sung, bấm "Duyệt thư và lưu quyết định". Quay lại thẻ n8n, gửi biểu mẫu để đi tiếp, rồi nộp `thuyet-minh.pdf` ở biểu mẫu "chờ đội bổ sung". Đúng thì B02 thành phiên bản 2, có đủ hai tệp và quay lại bước xem lỗi.

## Lần test lại thứ ba, 26/12/2026

Ba agent không viết mã test lại N14 tới N26 trên `498c15d`. Báo cáo đầy đủ ở `tai-lieu/test-lai/`. Các lỗi dưới đây đã được chạy lại riêng trên nhánh `dong-goi`, sổ tạm, AI tắt. N27 tới N38 đã sửa, xem phần cuối tệp.

N14, N16 (lỗi 500) và N19 hết. Còn sót hoặc mới:

| Mã | Lỗi nặng | Đã chạy lại |
|---|---|---|
| N27 | Bấm một nút ghi khác trước thì thẻ cũ vẫn đè được thư người khác vừa duyệt, không có lời nhắc | Trình duyệt, B03: thư của An bị thay bằng thư của Bình |
| N28 | Chuyển nhanh giữa hai hồ sơ ở Quy trình thì trang hiện hồ sơ này, nút ghi vào hồ sơ kia | Trình duyệt: địa chỉ B03, trang hiện B04, nút sẽ ghi vào B03 |
| N29 | Dự án tên “2027”, “Đội” hoặc “AI” thì thư của mọi đội khác bị chặn, đổi tên ở bản sau vẫn chặn | Thư B04 máy soạn bị từ chối |
| N30 | Slide có ảnh liên kết hoặc ảnh hỏng thì nhánh 1 lỗi, hồ sơ kẹt ở “máy chưa kiểm xong” | `may-chu-E03.pptx`: ValueError |
| N31 | Slide nhiều màu, nhiều hình bị coi là chữ ẩn, mất nội dung của đội | `bo-dep.pptx`: 6 “Chữ ẩn”, 5 “Trang không đọc được”; cùng chữ ở `bo-tron.pptx` thì không |
| N32 | Chữ giấu dưới biểu đồ hoặc đường kẻ dày vẫn được đọc như lời của đội | `bo-giau.pptx`: 0 cảnh báo chữ ẩn |
| N33 | Thư lộ điểm, hạng, đội khác, ý giám khảo bằng câu viết khác mẫu vẫn duyệt được | 10 trên 12 câu lọt |
| N34 | Phân công không nhắc khi tên giám khảo ghi khác kiểu, như “ĐH Huế - Mạc Văn Hưng” | 4 trên 6 kiểu không nhắc |
| N35 | Tổng tiền sai: “T.Cộng”, tổng ở đầu bảng, bảng một khoản thì cộng đôi; khoản tên “Tổng vệ sinh” hoặc cột “Tạm tính” thì bị bỏ | 5 trên 5 tệp ra số sai |
| N36 | Đề nghị chuyển lại đợt tiền đã chuyển khi gộp ô, ghi ở dòng khác, chuyển một phần, hoặc ghi ngày bằng chữ | 4 trên 4 tệp |
| N37 | Số âm dạng chữ và điều chỉnh giảm ngân sách không được trừ, nhưng vẫn ghi “ít nhất” một số cao hơn thật | 3 trên 3 tệp |

Phần đè quyết định của hội đồng và người xem lỗi ở N27 mới do agent thấy, chưa chạy lại. Các lỗi trung bình và nhẹ nằm trong ba báo cáo, cũng chưa chạy lại.

## Chạy thử bản Docker, 26/12/2026

Ảnh `medaka` dựng từ `bc5c41b`, ổ dữ liệu thử riêng, không khóa AI. Đã xóa ổ thử sau khi xong.

- Bật lên: màn hình sau 14 giây. n8n lần đầu mất hơn một phút, các lần sau khoảng 30 giây.
- Đi trọn đường B04 tới nhận báo cáo dự án: không lỗi, điểm gộp 71,33.
- LibreOffice đổi 2 slide mới trong 2 đến 3 giây, đủ dấu tiếng Việt. Chưa so với bản PowerPoint.
- Nộp qua biểu mẫu n8n: 3 giây tới bước Xem lỗi. Tắt hẳn rồi bật lại, lượt đang chờ vẫn đi tiếp.
- Tắt rồi bật: danh sách, giám khảo và thư giống hệt trước khi tắt.
- Cổng 8020 và 5678 chỉ vào được từ máy này. Ảnh không chứa khóa AI hay hồ sơ thật.
- Bộ test trong Docker: hết lỗi trừ 5 test cần `git` hoặc trình duyệt, hai thứ không có trong ảnh.
- Chưa thử: có khóa Gemini, `docker compose up --build` từ một bản tải mới, Docker trên máy khác.

| Mã | Lỗi | Mức |
|---|---|---|
| N38 | Hồ sơ không đọc được số thành viên, ví dụ khi không có AI, thì cảnh báo và câu gửi đội ghi “None ghi None” (`may-chu/loi_van.py` dòng 75) | Trung bình, dễ gặp ở bản không khóa |

## Sửa N27 tới N38, 26/12/2026

Sửa trên nhánh `dong-goi`, không đụng tệp đã khóa. Người sửa cũng là người chạy lại, chưa có agent độc lập xem. Cả bộ test: 328 bài, 327 đạt, 1 bỏ qua. Chạy trọn B04 qua 7 nhánh khi tắt AI: không lỗi, 71,33 điểm như cũ.

| Mã | Giờ máy làm gì | Đã chạy lại |
|---|---|---|
| N27 | Có người vừa duyệt hoặc quyết khác trong lúc mình viết dở thì nút ghi khóa tới khi bấm “Đã đọc”, kể cả khi bấm một nút khác trước. Chữ đang viết còn nguyên | Trình duyệt: thư B03, hội đồng B04, quyết định ở màn hình xem lỗi B02 |
| N28 | Nút luôn ghi vào hồ sơ đang vẽ, trả lời về muộn của hồ sơ trước bị bỏ | Trình duyệt, máy chủ trả lời chậm 1,5 giây, cả hai màn hình cũ |
| N29 | Tên dự án là số hoặc từ thông dụng không chặn thư của đội khác | “2027”, “Đội”, “Hội đồng”, “AI”, “Đội Sao Hai”: thư B04 duyệt được |
| N30 | Slide có ảnh liên kết hoặc ảnh hỏng vẫn đi hết nhánh 1, 2, 3. Trang đó thành một cảnh báo để người mở xem | 6 tệp E01 tới E06 |
| N31 | Slide nhiều màu, nhiều hình không còn bị coi là chữ ẩn | `bo-dep.pptx` và `bo-tron.pptx`: 0 báo nhầm |
| N32 | Chữ nằm dưới biểu đồ, đường kẻ dày hoặc hình khác bị giữ lại cho người xem | `bo-giau.pptx`: bắt đủ 3 chỗ |
| N33 | Câu không có trong thư mẫu thì người duyệt phải đọc lại từng câu rồi xác nhận. Câu máy thấy đáng ngờ đứng trước, kèm lý do | 9 câu lộ: 1 câu bị chặn hẳn, 8 câu phải xác nhận |
| N34 | Nhận ra tên giám khảo ghi kèm trường, học hàm hoặc đảo thứ tự | 6 trên 6 kiểu |
| N35 | Dòng tổng nhận theo tên, số tiền và dấu hiệu quanh nó. Không chắc thì ghi cả hai số và nhờ người xem | 5 tệp cũ đúng, 92 cách ghi dòng tổng, 43 khoản thật tên bắt đầu bằng “Tổng”, 200 bảng ngẫu nhiên |
| N36 | Có dấu hiệu tiền đã chuyển thì không đề nghị chuyển nữa mà cảnh báo | 4 tệp cũ và các ca chuyển một phần, chuyển hai lần |
| N37 | Điều chỉnh giảm được trừ. Ô không đọc được thì ghi “chưa kể 1 ô chưa rõ”, không còn “ít nhất” | 3 tệp cũ |
| N38 | Không còn chữ “None” trong cảnh báo và câu gửi đội | Hồ sơ không đọc được số thành viên |

Báo cáo quản lý bị tràn sang trang 2 khi có số chưa rõ. Đã sửa: bảng chỉ ghi số kèm “chưa chắc”, lý do nằm ở phần cảnh báo.

Còn giới hạn:

- N33: máy không tự biết mọi câu lộ. Người duyệt bấm xác nhận mà không đọc thì câu lộ vẫn đi.
- N31, N32: 37 trên 40 ca khó đúng như mong muốn. Chưa đọc chữ nằm trong khối `mc:AlternateContent`. Nền là ảnh EMF thì máy hỏi người. Bấm “Báo nhầm” không đưa chữ đó lại cho AI đọc.
- N35: dòng ghi bằng công thức kiểu “= Tổng” luôn bị coi là chưa rõ. Bảng ngân sách có mục cha và mục con trong cùng một cột có thể bị cộng đôi.
- Số từ 10 tỷ đồng trở lên có thể hiện dạng “1.18e+10” và bị báo nhầm là khác hồ sơ gốc.

## So LibreOffice với PowerPoint, 26/12/2026

Cùng một tệp, đổi sang PDF bằng PowerPoint trên máy (cách cũ) và bằng LibreOffice trong Docker (cách mới), rồi so từng trang. Cả hai dùng chung phần tô vàng mới nhất.

| | 14 bộ slide mẫu | 2 bộ khó tự tạo | 1 bộ ký hiệu tự tạo |
|---|---|---|---|
| Đã so | 90 trang, 263 dòng chữ | 9 trang, 63 dòng chữ | 4 phông, 96 dòng |
| Chữ mất hoặc thừa | Không | Không | Không |
| Dòng tô vàng được, PowerPoint | 263 | 63 | 96 |
| Dòng tô vàng được, LibreOffice | 263 | 63 | 96 |
| Ô tô vàng lệch nhiều nhất | 2% cạnh trang | 17,7% cạnh trang | Không đo |
| Điểm ảnh khác nhau, trung bình | 0,7% | 3,1% | Không đo |

Bộ khó có 10 phông, bảng ô gộp, biểu đồ, chữ tự co, chữ xoay, slide ẩn, chữ Hán, ký hiệu và gạch đầu dòng Wingdings.

Khác nhau thấy bằng mắt:

- Khung chữ tự co: LibreOffice tự chọn cỡ chữ, to hơn PowerPoint, vẫn nằm trong khung. Đây là chỗ lệch 17,7%, ô vàng vẫn nằm đúng dòng.
- Phông không có trong Docker như Segoe UI, Montserrat được thay bằng Noto Sans, nên chỗ xuống dòng có thể khác.
- Slide ẩn: PowerPoint bỏ khỏi PDF nên cách cũ dừng, không hiện ảnh. LibreOffice giữ lại, đúng số trang.
- Tệp có ảnh trỏ ra mạng: LibreOffice không gọi mạng. Thử một kiểu.

Lỗi tìm thấy và đã sửa:

- Docker thiếu phông chữ Hán: chữ Hán mất hẳn trên ảnh. Đã thêm Noto CJK.
- Phông thay cho Cambria không có chữ tiếng Việt nên không tô vàng được. Đã chuyển sang Noto Serif.
- Ký hiệu như ✓ ★ 🚀 làm chữ trong dòng chồng lên nhau. Đã thêm phông Symbola.
- Dòng có → hoặc ● ở giữa không tô vàng được, vì LibreOffice ghi ký hiệu xuống cuối dòng trong PDF. Máy giờ xếp lại chữ theo vị trí.
- Dòng gãy ở dấu gạch nối và dòng có biểu tượng cảm xúc: cả hai cách đều không tô vàng được. Đã sửa.

Năm PDF slide của bản demo đã thay bằng bản LibreOffice. Chưa thử LibreOffice cài trên Windows, và slide thật của các đội.
