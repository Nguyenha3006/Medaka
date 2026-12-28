# Báo cáo người test số 1

Phần được giao: N14 tới N19. Làm từ 13:48 tới 14:45 ngày 26/12/2026, trên bản mã `ma-1`, cổng 8101/8201. Không sửa tệp nào trong `ma-1`.

Cách làm: Bình luôn là trình duyệt thật (Chrome ẩn, bấm chuột và gõ phím qua `cdp.mjs`). An là trình duyệt thứ hai ở phần giám khảo và phần việc; ở các phần khác An ghi qua đúng API mà màn hình dùng. Hồ sơ thử của mình có câu trả lời AI giả tự viết trong `a1-tep/tho.jsonl`. Sổ gốc để tái hiện: `so-1-nen` (B01 tới B05 và C1 tới C6 ở các bước khác nhau).

## Kết luận từng lỗi

| Mã | Kết luận | Số biến thể đã thử |
| --- | --- | --- |
| N14 | Hết thật | 18 cách kết hợp đánh giá qua API, 8 hồ sơ trên màn hình |
| N15 | Hết ở hồ sơ Đạt và được chọn. Còn sót ở hồ sơ Không đạt và Quá hạn (lỗi 4, 5) | 8 hồ sơ ở mọi bước, 18 cách kết hợp, đội kia nộp tới 4 bản, thêm đội thứ ba |
| N16 | Hết lỗi 500. Tên thường gặp và tên dài vẫn làm hỏng việc của đội khác (lỗi 2, 9) | 28 lượt tên lạ, trong đó 19 hồ sơ tên lạ đi hết tới duyệt thư |
| N17 | Nhấn Enter, phím cách, bấm đôi, giữ phím: hết. Còn sót qua đường vòng (lỗi 1) | 16 kiểu bấm, 3 kiểu khi đội vừa nộp bản mới |
| N18 | Ghi thẳng thư, phân công, đánh giá, việc: hết. Còn sót qua đường vòng (lỗi 1) và ở trang Mở vòng (lỗi 7) | Thư 11, đánh giá 12, phân công 3, hội đồng 4, việc 3 |
| N19 | Hết thật | 7 kiểu phím qua 3 cảnh báo, 3 lần sửa đánh giá cũ, 5 kiểu bấm đôi |

## Lỗi tìm thấy

### 1. Thẻ cũ vẫn ghi đè thư, quyết định hội đồng và quyết định của người xem lỗi, nếu bấm một nút khác trước. Nặng (N17, N18 còn sót)

Bấm bất kỳ nút ghi nào khác thì trang tải lại phần mới của An mà không báo. Chữ Bình gõ dở còn nguyên, nút không bị khóa, nên lần bấm sau ghi đè.

- **Thư** (2/2, C6 và C5): Bình mở `/quy-trinh#C6`, gõ thêm vào thư. An duyệt một bản khác. Bình bấm “Lưu” ở một việc bất kỳ, rồi bấm “Duyệt bản đang sửa”. Thấy: bản của Bình thay bản của An, không có hộp “Đã đọc, cho ghi lại”. Dấu hiệu duy nhất là dòng gập “Bản An đã duyệt, khác bản đang sửa ở trên”. Ảnh `anh-1/40-C6-truoc-khi-de.png`.
- **Hội đồng** (2/2, C6 và C5): Bình mở “Ghi quyết định khác”, chọn Không được chọn, gõ đủ ô. An ghi lại “Được chọn”. Bình bấm “Đã xong” ở một việc (bị từ chối, có hộp đỏ ở phần việc), bấm “Lưu” ở việc khác, rồi “Lưu quyết định”. Thấy: “Được chọn” của An thành “Không được chọn” của Bình. Ảnh `anh-1/41-C6.png`.
- **Người xem lỗi** (2/2, B02): Bình chọn Không đạt và gõ lý do. An quyết Đạt. Bình bấm đánh giá một cảnh báo khác, rồi nhấn Enter một lần ở ô tên. Thấy: ghi Không đạt đè lên Đạt. Nếu cảnh báo đó cũng vừa bị An đổi thì hộp chỉ khóa cảnh báo, nút “Lưu quyết định” vẫn mở (thấy một lần). Ảnh `anh-1/21a.png`, `anh-1/21b-1.png`.
- Mong đợi: khi trang tải lại mà thư hoặc quyết định đã đổi so với lúc bắt đầu gõ thì cũng khóa và báo.
- Chỗ nghi: `chung.js` `taoNutGhi` (chỉ khóa nút vừa bị từ chối), `quy-trinh.html` dòng 116 và 141 (mã đang xem lấy lại sau mỗi lần vẽ), `man-hinh.html` hàm `ghi` và `luuQuyet`.

### 2. Một dự án có tên là chữ thường gặp chặn thư kết quả của mọi đội khác. Đề nghị nâng T31 lên nặng

- Làm lại: nộp hồ sơ mới với tên dự án “2027”, email riêng. Mở `/quy-trinh#C5`, bấm “Duyệt thư này”, không sửa gì.
- Thấy: “Chưa duyệt được, thư có thông tin của đội khác “2027””, vì chính máy soạn “hạn 2/1/2027”. Không có nút xác nhận. Đội đó nộp bản 2 với tên khác thì vẫn chặn. Thấy trên 4 sổ. Ảnh `anh-1/47-2027-thu.png`.
- Tên “Đội”, “Hội đồng”, “Ban tổ chức”, “Cột mốc”, “AI”, “Hong Kong” cũng bị như vậy (mỗi tên thử một lần). Với tên “Đội”, hội đồng còn không lưu được phản hồi “Cảm ơn đội đã nộp hồ sơ.” (một lần). Ảnh `anh-1/10-ten-thuong-chan-thu.png`, `anh-1/10-ten-thuong-chan-hoi-dong.png`.
- Đường vòng: xóa hết chữ “2027” khỏi thư thì duyệt được. Với “Đội” hay “Ban tổ chức” thì phải viết lại cả thư mẫu, ở từng thư.
- T31 đã ghi trường hợp mã hồ sơ và tên người. Đây là đường tên dự án, dễ gặp hơn. Thư yêu cầu bổ sung không bị (thử một lần với “2027”).
- Chỗ nghi: `thong-bao/so_bao.py` dòng 142 tới 152 (gom tên từ mọi phiên bản), `thong-bao/thu.py` `xet`.

### 3. Chuyển nhanh giữa hai hồ sơ: trang hiện hồ sơ này, nút ghi vào hồ sơ kia. Hậu quả nặng, hiếm gặp (L33 nặng hơn đã ghi)

- Làm lại: ở `/quy-trinh`, mở B04 rồi chuyển sang C5 sau khoảng 0,1 tới 0,3 giây. Lặp lại vài lần cho tới khi tiêu đề ghi B04 mà địa chỉ là `#C5`. Điền kỳ, chọn tệp báo cáo của B04, bấm “Nộp và cho máy kiểm”.
- Thấy: báo cáo của B04 được ghi thành C5-BC1, B04 không có gì (2/2 lần nộp). Ảnh `anh-1/32-truoc-0.png`, `anh-1/32-sau-0.png`.
- Tần suất: bấm chuột vào hai hàng trong danh sách, 26 lần thì 1 lần hiện nhầm hồ sơ, 1 lần trang chỉ còn một câu lỗi. Đổi địa chỉ bằng lệnh thì 2 trên 9.
- Bấm Lùi hai lần cách 0,5 giây: có lần địa chỉ là `#C5` mà trang là danh sách (1 trên 4).
- Còn người xem lỗi đọc báo cáo trước khi tính, nên vẫn có một lớp chặn.
- Chỗ nghi: `quy-trinh.html` `moHoSo`, `veDanhSach`, `dieuHuong`: biến chung `MA` đổi trong khi lượt vẽ cũ chưa xong, lượt về sau cùng thắng.

### 4. Hồ sơ Không đạt hoặc Quá hạn: đội khác nộp trùng email thì mất thư đã duyệt và dấu đã gửi. Trung bình (N15 còn sót)

- Làm lại: B05 Không đạt, đã xác nhận, đã duyệt thư, việc “Gửi thư” đã xong. Đội khác nộp cùng email. Người xem lỗi chọn Báo nhầm, quyết lại đúng Không đạt. Trang bắt “Người quyết xác nhận” lại từ ô trống. Xác nhận lại y như cũ.
- Thấy: thư về nháp, phải duyệt lại; “Gửi thư báo kết quả” về chưa xong, nên dễ gửi thư từ chối hai lần. B01 Quá hạn cũng vậy. B05 thấy hai lần (một lần trên màn hình, một lần qua API); B01 đi hết qua API một lần, trên màn hình tới bước quyết lại.
- Mong đợi: quyết lại giống hệt thì giữ như hồ sơ được chọn. Ảnh `anh-1/11-B05-sau.png`, `anh-1/12-B05-xac-nhan-lai.png`.
- Chỗ nghi: `so_bao.py` `can_cu` dùng mã quyết định cuối nên lần quyết nào cũng thành căn cứ mới.

### 5. Hồ sơ Quá hạn kẹt ở “cần quyết lại” dù cảnh báo đã trở về y như cũ. Trung bình

- Làm lại: B01 Quá hạn, chưa xem cảnh báo nào. Đội khác nộp trùng email, rồi nộp bản 2 với email đúng.
- Thấy (2/2): B05 tự trở về Không đạt và thư vẫn duyệt. B01 vẫn “Có thay đổi sau quyết định, quyết lại”, dù bốn cảnh báo giống hệt lúc đầu. Quyết lại thì gặp lỗi 4.
- Chỗ nghi: `man-hinh/so_xem.py` dòng 175, `may_kiem_lai and da_xem < len(canh_bao)`.

### 6. Đổi đánh giá sau khi thư đã duyệt: thư cũ vẫn ghi “Đã duyệt, chưa gửi”, không nhắc gì. Trung bình

- Làm lại: C6 được chọn, thư đã duyệt có câu hỏi về Số thành viên. Đổi cảnh báo đó từ Hỏi đội sang Báo nhầm, quyết Đạt lại.
- Thấy (màn hình, một lần): thư vẫn ghi đã duyệt và vẫn hỏi đội điều đã xác nhận là báo nhầm. Bản máy soạn mới không còn câu đó, nhưng trang không nói. Ảnh `anh-1/16-C6-thu-cu-van-duyet.png`.
- Chiều ngược lại (API, một lần): đổi Báo nhầm thành Đúng là lỗi thì thư đã duyệt thiếu hẳn mục này, và không có việc “Nhận câu trả lời”.
- Mong đợi: bản máy soạn đã khác thì phải nhắc duyệt lại. Chưa so với bản cũ nên không chắc là lỗi mới.
- Chỗ nghi: `so_bao.py` quanh dòng 165 tới 175.

### 7. Trang Mở vòng: hai thẻ cùng sửa một giám khảo thì người sau xóa khai báo của người trước. Trung bình (N18 còn sót)

- Làm lại: An và Bình cùng mở `/mo-vong`. An sửa Giám khảo thử 2, khai báo “Cố vấn cho Đội Chín 2”. Bình ở thẻ cũ lưu cùng tên, khai báo “Không”.
- Thấy (2/2): thông tin của Bình thay hết, không báo gì. Lời nhắc xung đột ở phân công C2 đang có thì biến mất. Ảnh `anh-1/36-gk-2.png`. Gần với T37.
- Chỗ nghi: `phan-cong/so_phan_cong.py` `ghi_giam_khao` không kiểm trang cũ.

### 8. Lời “Chưa ghi” của hồ sơ này hiện trên trang hồ sơ khác. Nhẹ

- Làm lại: Bình sửa thư B04, An duyệt bản khác. Bình bấm duyệt rồi chuyển ngay sang B03.
- Thấy (3/3): trang B03 ghi “Chưa ghi. An vừa duyệt một bản khác của thư này”, thư B03 không sao cả. Về B04 thì không có lời báo, nút không khóa. Ảnh `anh-1/41-loi-nham-B03.png`.
- Chỗ nghi: `chung.js` `taoNutGhi`, nhánh `daDoi`.

### 9. Tên dự án dài đẩy cả cột tiến độ và “Ai cần làm gì” ra khỏi màn hình của mọi hồ sơ. Nhẹ

- Làm lại: nộp hồ sơ có tên 100 ký tự, mở `/quy-trinh` ở màn rộng 1.440.
- Thấy: cột cuối bắt đầu ở 1.468 px trong khi khung hết ở 1.397 px. Tên 200 ký tự thì 2.183 px, 400 ký tự thì 3.604 px. Ảnh `anh-1/48-ten-dai-200.png`, `anh-1/07-tong-ten-la.png`.

### 10. Mọi cú bấm trong 0,7 giây sau khi ghi bị bỏ qua, không dấu hiệu gì. Nhẹ (do cách sửa N19)

- Làm lại: bấm “Lưu” một việc, trang vẽ xong thì bấm “Bộ tài liệu chấm” ở phần khác.
- Thấy: bấm sau 100, 300, 500, 650 ms đều không ăn; 750 ms thì ăn. Còn gặp ở “Dùng 5 giám khảo giả lập” ngay sau “Duyệt bộ luật”, và ô “Được chọn” ngay sau khi nạp điểm (rồi báo “Chọn kết quả.”).
- Chỗ nghi: `chung.js`, `CHAN_TOI` chặn cả trang thay vì chỉ chỗ vừa bấm.

## Lỗi đã biết, vẫn còn

- **T30 và L2:** bấm “Đã xong” ở “Nhận xác nhận tham gia” thì hàng nhảy xuống, “Nhận câu trả lời” vào đúng chỗ đó với nút “Đã xong” y hệt. Bấm lại sau 1,8 tới 2,5 giây đánh dấu nhầm việc thứ hai (4/4). Bấm lại trong khoảng 1,3 giây thì giờ đã được chặn (4/4). Ảnh `anh-1/26-sau-bam-1.png`.
- **T25:** phân công bị từ chối vì thẻ cũ thì các dấu tích của Bình mất, thay bằng của An. Ảnh `anh-1/44-phan-cong.png`.
- **L32:** lời báo “Mở lại để xem bản mới” hiện khi trang đã là bản mới.

## Đã thử và chạy đúng

- Đường bình thường trên màn hình từ đầu tới theo dõi: B04 và B03, không lỗi trang. B05 Không đạt và B01 Quá hạn tới gửi thư. B02 yêu cầu bổ sung, có đội nộp trùng xen vào.
- Đội khác nộp trùng email khi hồ sơ ở từng bước (C1 tới C6, B03, B04): quyết lại Đạt thì về đúng bước cũ, giữ thư, người phụ trách, hạn, dấu đã xong. Đội được chọn tự nộp bản mới thì phải duyệt bộ, chấm, quyết, duyệt thư lại, đúng như mong đợi.
- Hộp “Đã đọc, cho ghi lại”: bấm đôi 120 tới 1.200 ms, bấm 4 lần, Enter và phím cách nhiều lần, giữ phím đều không lọt. Đi sang hồ sơ khác rồi về thì hộp còn ở `/quy-trinh`. Bấm “Đã đọc” thì ghi được, không kẹt. Ở `/`, bấm sang cảnh báo khác rồi về thì hộp và khóa mất, nhưng trang đã hiện đánh giá mới (thấy một lần).
- Hộp “Đã đọc, không câu nào lộ gì”: không bị bấm nhầm. Thêm câu đáng ngờ khác sau khi hộp hiện thì máy hỏi lại. An duyệt xen vào thì Bình bị chặn đúng.
- Chữ trong thư, biểu mẫu hội đồng, lý do của người xem lỗi còn nguyên sau khi bị từ chối. Ô dữ liệu thử không còn bị bỏ tích (T27, một lần).
- Hai, ba yêu cầu gửi cùng lúc: thư, phân công, quyết định, hội đồng chỉ một người được ghi (4 lượt ba người, 60 lượt hai người). Việc: 4 lượt ba người. Đánh giá cảnh báo có lúc trả về hai lần thành công; theo mã thì một lần là ghi lại đúng giá trị đang có, mình chưa đối chiếu từng dòng sổ.
- Hai người đánh dấu hai việc khác nhau cùng lúc: cả hai được ghi, không báo nhầm.

## Chưa thử

- Đường vòng của lỗi 1 với phân công. Theo mã thì có thể bị giống vậy.
- “AI viết lại thư” và “AI viết tóm tắt” ở thẻ cũ, nạp bảng điểm Excel thật ở thẻ cũ.
- Màn hình nhỏ, trình duyệt khác Chrome, ba trình duyệt mở cùng lúc.
- Trùng email khi hồ sơ đang ở bước điểm có lỗi.

Sổ `so-1*`, ảnh `anh-1` và kịch bản `a1-*` được giữ lại. Máy chủ và Chrome của mình đã tắt.
