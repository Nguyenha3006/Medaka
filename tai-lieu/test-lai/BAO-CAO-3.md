# Báo cáo test độc lập số 3: soát từng con số

Bản mã `498c15d`, sổ `so-3`, cổng 8103/8203. Mọi dữ liệu là giả lập. Tôi chỉ tìm lỗi, không sửa gì trong `ma-3`.

Các đường dẫn dưới đây nằm trong thư mục thử tạm của người test, không có trong repo.

## Kết luận

| Mã | Kết luận | Đã thử |
|---|---|---|
| N24 | **Còn sót và sinh lỗi mới.** Các nhãn thường gặp đã đúng. Nhãn viết tắt, tổng ở đầu bảng, bảng một khoản vẫn cộng đôi. Mới: khoản thật tên "Tổng…" bị bỏ khỏi tổng, dòng có cột "Tạm tính" bị bỏ, báo động giả "1,01 tỷ" | 92 nhãn × 3 trang (61 đúng, 31 sai), khoảng 43 cấu trúc bảng, 43 tên khoản thật |
| N25 | **Còn sót và sinh lỗi mới.** Ca gốc đúng. Vẫn đề nghị chuyển lại khoản đã chuyển ở 4 kiểu ghi. Mới: ghi sẵn người duyệt làm mất một cảnh báo thật | khoảng 40 biến thể |
| N26 | **Ca gốc hết thật, biến thể còn sót.** Số âm dạng số ở Chi tiêu và Giải ngân trừ đúng. Số trong ngoặc dạng chữ và số âm ở Ngân sách vẫn ra số sai | khoảng 28 biến thể |

Nhánh 7, `/bao-cao` và API luôn cho cùng một số ở cả 18 lần nạp. Màn hình tổng không hiện tiền nên không có gì để lệch.

## Bảng gốc và cách làm lại

Mọi ca xuất phát từ `ma-3/theo-doi/du-lieu-gia/B04/theo-doi.xlsx`, ngày xét 15/9/2027, đơn vị triệu đồng. Kết quả đúng của bảng gốc: ngân sách 600, đã chuyển 480, đã chi 505, 4 việc cần xử lý.

- Giải ngân (A Đợt, B Số tiền, C Ngày kế hoạch, D Sau cột mốc, E Đã chuyển, F Ngày chuyển, G Người duyệt, H Chứng từ): dòng 2 Đợt 1, 240, 20/1/2027, trống, 240, 20/1/2027, Người duyệt thử, chuyen-tien-1.pdf. Dòng 3 Đợt 2, 240, 5/7/2027, M2, 240, 6/7/2027, Người duyệt thử, chuyen-tien-2.pdf. Dòng 4 Đợt 3, 120, 15/12/2027, còn lại trống.
- Ngân sách (A Khoản, B Số tiền): Thu âm 200, Phần mềm 250, Vận hành 150.
- Chi tiêu (A Ngày, B Khoản, C Số tiền, D Chứng từ): 12/2/2027 Thu âm 140 hoa-don-1.pdf; 6/5/2027 Thu âm 125 hoa-don-2.pdf; 20/6/2027 Phần mềm 180 hoa-don-3.pdf; 11/8/2027 Vận hành 60, không chứng từ.

Cách làm lại trên màn hình: đưa B04 tới phần theo dõi, mở "Nhận báo cáo mới", nạp tệp của ca, xem nhánh 7 rồi mở báo cáo quản lý. Tệp đã sửa sẵn nằm ở `a3-tep\<tên ca>.xlsx`, ảnh ở `anh-3\<tên ca>-nhanh7.png` và `anh-3\<tên ca>-bao-cao.png`.

Các ca có tên đã thấy ít nhất hai lần: một lần gọi thẳng `tinh.doc`/`tinh.soat`, một lần trên màn hình thật. Biến thể ghi thêm mà không có tên ca thì chỉ đo bằng cách gọi thẳng, các kịch bản là `a3-n24a.py`, `a3-n24b.py`, `a3-n24c.py`, `a3-n24d.py`, `a3-n25.py`, `a3-n26.py`.

Cột "So với bản trước sửa" lấy từ việc chạy cùng tệp trên `tinh.py` của `8f015ea` (`a3-socu.py`).

## N24: dòng tổng

### A. Nhãn tổng viết tắt hoặc viết khác vẫn bị cộng đôi. Nặng, còn sót
- Làm lại (`n24-viet-tat`): Ngân sách A5 "T.Cộng", B5 600. Giải ngân dòng 5: A "T.Cộng", B 600, E 480. Chi tiêu dòng 6: B "Lũy kế đến 15/9/2027", C 505.
- Thấy: 1,2 tỷ, 960 triệu, 1,01 tỷ, 11 việc cần xử lý. Không có câu "máy chưa chắc đây là dòng tổng".
- Đáng lẽ: 600, 480, 505. Không chắc thì ít nhất phải nói là chưa chắc.
- 31 nhãn bị: Số dư cuối kỳ, Lũy kế đến 30/6, Lũy kế từ đầu năm, Mang sang, Overall total, TC, T/C, T.Cộng, T.C, = Tổng, - Tổng cộng, * Tổng cộng, I. Tổng, A. Tổng cộng, 1. Tổng cộng, Thành tiền, Số tổng cộng, 合計, 總計, 小計, Tổng-cộng, Toàn bộ, Tất cả, "Tổng: 4 khoản", Tồng cộng, Tông cộng, cong, Cong don, Sum total, Totals, TTL.
- Cùng loại: "Cộng trang 1" 265 rồi "Mang sang trang 2" 265 ra 770 thay vì 505.
- Mã: `ma-3\theo-doi\tinh.py` dòng 31–37 (danh sách nhãn và `GIONG_TONG`), dòng 83 (`_xet_theo_so` chỉ xét số khi tên trống hoặc bắt đầu bằng tổng/tong/cộng/total).

### B. Dòng tổng ở đầu bảng bị cộng đôi. Nặng, còn sót
- Làm lại (`n24-dau-bang`): Ngân sách, chèn dòng 2: "Tổng kinh phí được duyệt", 600.
- Thấy: ngân sách 1,2 tỷ, không có câu chưa chắc. Đáng lẽ 600.
- Cũng bị: "Tổng mức đầu tư", "Tổng giá trị", "Cộng phát sinh", nhãn trống. "Tổng cộng" ở đầu bảng thì đúng.
- Mã: `tinh.py` dòng 88–92, chỉ cộng các dòng phía trên và cần hơn một khoản ở trên.

### C. Bảng hoặc nhóm chỉ có một khoản rồi tới dòng tổng thì cộng đôi. Nặng, còn sót
- Làm lại (`n24-mot-khoan`): Chi tiêu giữ dòng 2, dòng 3: B "Tổng giá trị", C 140. Giải ngân giữ dòng 2, dòng 3: A "Tổng giá trị", B 240, E 240.
- Thấy: đã chuyển 480, đã chi 280. Đáng lẽ 240 và 140.
- Cũng bị: mỗi khoản ngân sách kèm một dòng "Cộng Thu âm", "Cộng Phần mềm"… ra 1,2 tỷ. "Tổng lũy kế tới 8/2027" sau từng dòng ra 1,86 tỷ. Dưới dòng tổng Ngân sách ghi thêm "Đã chi" 505 và "Còn lại" 95 ra 1,2 tỷ.
- Mã: `tinh.py` dòng 92, điều kiện `len(con) > 1`.

### D. Khoản chi thật tên "Tổng…" bị bỏ khỏi tổng. Nặng, lỗi mới
- Làm lại (`n24-tong-ve-sinh`): Chi tiêu chỉ còn 12/2/2027 Thu âm 50 hoa-don-1.pdf; 1/3/2027 Phần mềm 50 hoa-don-2.pdf; 1/8/2027 "Tổng vệ sinh phòng máy" 100 hoa-don-3.pdf. Ngân sách thêm dòng "Tổng vệ sinh phòng máy" 100.
- Thấy: đã chi 100 triệu, chỉ có một dòng ở mục Lưu ý. Đáng lẽ 200 triệu. Bản trước sửa ra đúng 200.
- Dòng này có ngày, có hóa đơn và có trong ngân sách, tức là đủ dấu hiệu của khoản thật, nhưng máy không xét tới.
- Cũng bị: Tổng đài hỗ trợ, Tổng kết dự án, Tổng duyệt, khoản để trống tên, khi số tiền tình cờ bằng tổng các dòng trên (hoặc các dòng từ sau dòng cộng trước). Ngân sách 150 + 150 + "Tổng đài hỗ trợ" 300 ra 300 thay vì 600.
- Mã: `tinh.py` dòng 94–97.

### E. Cột bên trái ghi "Tạm tính" thì cả khoản chi bị coi là dòng tổng. Nặng, lỗi mới
- Làm lại (`n24-cot-loai`): Chi tiêu chèn cột A tên "Loại", bốn dòng ghi Tạm tính, Quyết toán, Quyết toán, Tạm tính.
- Thấy: đã chi 305. Mất ba cảnh báo thật: Thu âm vượt 65 triệu, chi nhiều hơn nhận, 60 triệu thiếu chứng từ. Thay vào là hai câu "Dòng tổng… ghi 140 triệu đồng, cộng các dòng được 305 triệu đồng".
- Đáng lẽ: 505 và đủ ba cảnh báo. Bản trước sửa ra đúng 505.
- Cũng bị: cột trái tên "Nhóm" ghi "Tổng 1" thì ngân sách về 0.
- Mã: `tinh.py` dòng 74–80, `_la_tong` xét mọi ô bên trái dù ô tên đã có tên khoản.

### F. Báo động giả khi có "Tổng phụ" rồi "Tổng cộng". Trung bình, lỗi mới
- Làm lại (`n24-tong-phu`): Chi tiêu: Thu âm 140, Thu âm 125, "Tổng phụ" 265, Phần mềm 180, Vận hành 60, "Tổng phụ" 240, "Tổng cộng" 505.
- Thấy: đã chi 505 (đúng), nhưng mục Cần xử lý ghi "Dòng tổng ở trang Chi tiêu, cột Số tiền, ghi 505 triệu đồng, cộng các dòng được 1,01 tỷ đồng".
- Đáng lẽ: không báo gì, vì bảng khớp.
- Mặt ngược lại: "Tổng cộng" ghi sai thành 1.010 thì máy không báo lệch gì cả.
- Cũng bị: "Tổng chi Thu âm"/"Tổng chi khác", "Cộng Thu âm"/"Cộng khác", một dòng "Tổng phụ" 505 rồi "Tổng cộng" 505. Bảng ba tầng (Cộng, Tổng nhóm I, Cộng, Tổng nhóm II, Tổng cộng) báo sai ở dòng "Tổng nhóm II".
- Không bị khi nhãn nhóm là "Cộng" hoặc "Subtotal".
- Mã: `_soat_dong_tong` (dòng 176) chạy trước `_xet_theo_so` (dòng 83), nên lúc so vẫn còn cộng cả dòng "Tổng phụ".

## N25: đợt giải ngân

### G. Gộp ô ngày, người duyệt, chứng từ của hai đợt thì vẫn đề nghị chuyển lại. Nặng, còn sót
- Làm lại (`n25-gop-o`): Giải ngân E2 480, E3 trống, gộp dọc F2:F3, G2:G3, H2:H3. Không gộp cột E.
- Thấy: "Chờ người quyết giải ngân: Đợt 2, 240 triệu đồng, tới ngày kế hoạch 5/7/2027. Mốc Ra mắt bản cho trường học đã xong", ở cả nhánh 7 và báo cáo quản lý.
- Đáng lẽ: không đề nghị chuyển, ghi chưa rõ đã chuyển hay chưa.
- Mã: `tinh.py` dòng 197, `k not in x["gop"]`.

### H. Ghi tiền thực chuyển ở một dòng khác thì vẫn đề nghị chuyển lại. Nặng, còn sót
- Làm lại (`n25-hai-dong`): dòng 3 (Đợt 2) để trống E đến H. Thêm dòng 5: "Đợt 2 (thực chuyển)", 240, 5/7/2027, M2, 240, 6/7/2027, Người duyệt thử, chuyen-tien-2.pdf.
- Thấy: tổng đã chuyển 480 mà vẫn đề nghị giải ngân Đợt 2, 240 triệu. Không câu nào nói hai dòng này có thể là một.
- Dòng thêm ghi đúng tên "Đợt 2" cũng bị.
- Mã: `tinh.py` dòng 294–295, `cho` xét từng dòng, không gộp theo tên đợt.

### I. Chuyển một phần rồi thì đề nghị chuyển lại đủ số. Nặng, còn sót
- Làm lại (`n25-mot-phan`): E3 100. Chèn dòng 4: "Đợt 2", 240, 5/7/2027, M2, còn lại trống.
- Thấy: đề nghị giải ngân 240. Đáng lẽ còn 140, hoặc nói rõ đã chuyển 100.
- Liên quan: chỉ sửa E3 thành 100 trên một dòng thì không nơi nào nhắc còn thiếu 140. Hai lần chuyển 200 + 140 cho đợt 240 thì không báo vượt.

### J. Ngày chuyển ghi bằng chữ thì vẫn đề nghị chuyển lại. Trung bình, còn sót
- Làm lại (`n25-ngay-chu`): xóa E3, G3, H3. F3 gõ chữ `6/7/27`.
- Thấy: có báo ô ngày không đọc được, nhưng vẫn đề nghị giải ngân Đợt 2, 240 triệu.
- Đáng lẽ: ô ngày có chữ là dấu hiệu đã chuyển, nên ghi chưa rõ.
- Mã: `tinh.py` dòng 197, chỉ xét ô đã đọc được.

### K. Ghi sẵn người duyệt cho đợt chưa tới hạn thì mất cảnh báo thật. Trung bình, lỗi mới
- Làm lại (`n25-ghi-san-nguoi-duyet`): Giải ngân G4 (Đợt 3, hạn 15/12/2027) ghi "Người duyệt thử".
- Thấy: "ít nhất 480 triệu đồng", báo "Đợt 3 có ghi người duyệt nhưng ô Đã chuyển đang trống", và **mất** câu "Tổng đã chi 505, nhiều hơn số đã nhận 480, chênh 25".
- Đáng lẽ: 480 và giữ cảnh báo chi nhiều hơn nhận. Bản trước sửa làm đúng.
- Cũng bị: điền "-" vào E4:H4, ghi "Chưa duyệt" vào G4.
- Mã: `tinh.py` dòng 193–201.

Giới hạn nên biết: cột Ghi chú ghi "Đã chuyển 240 triệu ngày 6/7" không được đọc, nên vẫn đề nghị chuyển.

## N26: số âm

### L. Số âm viết bằng chữ, trong ngoặc, thì tổng ghi "ít nhất" một số cao hơn thật. Nặng, còn sót
- Làm lại (`n26-ngoac-chu`): Chi tiêu dòng 6: 20/8/2027, Thu âm, ô C kiểu chữ `(70.000.000)`, hoa-don-1.pdf.
- Thấy: "ít nhất 505 triệu đồng", "Thu âm đã chi ít nhất 265… vượt 65", "Tổng đã chi ít nhất 505, nhiều hơn 480". Có một dòng báo ô không đọc được.
- Đáng lẽ: 435, không vượt. Chưa đọc được thì không được viết "ít nhất", vì số thật nhỏ hơn.
- Cũng bị: "-70.000.000", "(70,000,000)", "- 70 triệu". Số âm kiểu số có định dạng ngoặc thì đúng.
- Mã: `tinh.py` dòng 224 (`it_nhat`), dòng 55 (`_gia_tri`).

### M. Điều chỉnh giảm ở Ngân sách không được tính. Nặng, còn sót
- Làm lại 1 (`n26-chuyen-ngan-sach`): Ngân sách thêm "Phần mềm" −80 và "Thu âm" 80. Thấy "ít nhất 680 triệu đồng", đáng lẽ 600. Không báo Phần mềm đã chi 180 trong khi chỉ còn 170.
- Làm lại 2 (`n26-giam-ngan-sach`): Ngân sách thêm "Thu âm" −50. Thấy "ít nhất 600 triệu đồng", đáng lẽ 550. **Mất** cảnh báo Thu âm vượt, đúng ra là vượt 115.
- Có một dòng nói "máy chưa tính số này", nhưng con số tổng "ít nhất" vẫn sai.
- Mã: `tinh.py` dòng 201–209. Bài test `test_hoan_tien_ghi_so_am` đang khóa đúng cách làm này.

### N. Dòng thu hồi bị coi là một lần chuyển tiền. Trung bình, lỗi mới
- Làm lại (`n26-thu-hoi`): Cột mốc M2 xóa ngày xong và chứng từ. Giải ngân dòng 5: "Thu hồi Đợt 2", 0, 1/8/2027, M2, −240, 1/8/2027, Người duyệt thử, chuyen-tien-2.pdf.
- Thấy: đã chuyển 240 (đúng), nhưng báo "Thu hồi Đợt 2 đã chuyển khi mốc… chưa xong".
- Đáng lẽ: thu hồi vì mốc chưa xong là việc đúng, không cảnh báo.
- Để trống số kế hoạch và ngày kế hoạch thì có thêm hai cảnh báo "đang trống".
- Mã: `tinh.py` dòng 255, `if x["da_chuyen"]:` nhận cả số âm.

### O. Hoàn lại nhiều hơn số đã chi mà không ai được báo. Trung bình, còn sót
- Làm lại (`n26-hoan-qua-so-chi`): Chi tiêu thêm "Phần mềm" −300 trong khi mới chi 180.
- Thấy: đã chi 205 triệu, chỉ có lưu ý chung "máy trừ ra như một khoản hoàn lại".
- Đáng lẽ: báo hoàn 300 nhiều hơn đã chi 180.
- Cũng bị: Thu âm −600 ra "âm 95 triệu đồng". Ghi mọi khoản chi là số âm ra "âm 505 triệu đồng", chỉ có lưu ý.

## Soát chung

### P. Việc "Nhận câu trả lời" vẫn ghi Xong dù thư mới có câu hỏi mới. Trung bình, lỗi mới
- Làm lại: B04 tới phần thông báo, duyệt thư, đánh dấu xong việc "Nhận câu trả lời cho các điểm cần làm rõ". Quay lại phần xem lỗi, thêm lỗi "Bảng dự toán ghi 120 triệu cho thiết bị nhưng không có báo giá". Làm lại các bước tới hội đồng, quyết lại Được chọn.
- Thấy: thư mới có câu hỏi mới, nhưng việc này vẫn Xong và không có trong danh sách ở màn hình tổng. Thấy hai lần, lần hai bằng cách nộp bản hồ sơ mới.
- Đáng lẽ: danh sách điểm cần làm rõ đã đổi thì việc này phải mở lại.
- Mã: `ma-3\thong-bao\so_bao.py` dòng 77 và 85. Ảnh: `anh-3\viec-lam-ro-van-xong.png`, `anh-3\tong.png`

### Q. Nạp lại bảng điểm giống hệt thì mất hiệu lực quyết định của hội đồng. Trung bình
- Làm lại: B02 đã có hội đồng quyết và thư đã duyệt. Nạp một tệp Excel chung cho B01 và B02, điểm B02 giữ nguyên từng ô (`a3-tep\diem-chung.xlsx`).
- Thấy: B02 vẫn 77,0 điểm, nhưng trở về "Hội đồng: Quyết định dựa trên điểm gộp", thư đã duyệt thành thư cũ. Thấy ở B02 và B03.
- Đáng lẽ: điểm không đổi thì quyết định còn dùng được. Có thể đây là chủ ý, cần người làm dự án xác nhận.
- Mã: `so_bao.py` dòng 38–49, căn cứ là mã lần gộp chứ không phải nội dung điểm.

### R. Ngân sách từ 10 tỷ trở lên bị báo "khác hồ sơ gốc" dù bằng nhau. Trung bình, đi kèm T15 đã biết
- Làm lại: `python a3-lon.py`. Ngân sách 11,8 tỷ, hồ sơ gốc cũng 11,8 tỷ.
- Thấy: "Tổng ngân sách đang ghi VND 1.18e+10, hồ sơ gốc ghi 11,8 tỷ đồng". 10 tỷ và 12,345 tỷ cũng bị, 9,9 tỷ thì không.
- **Chỉ thấy khi gọi thẳng hàm** với hồ sơ gốc do tôi đặt, chưa thấy trên màn hình vì năm hồ sơ mẫu đều dưới 10 tỷ.
- Mã: `tinh.py` dòng 48, 333, 340, `:.10g`.

### Lỗi nhẹ
- "Tổng nhóm A", "Tổng chi (thuê xe)", "Cộng (cộng tác viên)" là khoản thật 9 triệu thì bị bỏ, có báo dòng tổng không khớp.
- Khoản trống tên, ghi chú "Tạm tính" bị bỏ: ra 505, đúng là 514, có báo.
- Đợt trống tên thì in "None đã chuyển 480 triệu đồng…", cùng loại với L18.

## Bộ test của dự án

Tất cả đều đạt: cham-diem 19, phan-cong 12, loi 53 + 13 + 27, khuon 8, do-nhom 4, hoi-dong 12 + 7, dieu-phoi 5 + 8 + 12, ai 21 + 8, man-hinh 30, thong-bao 26, theo-doi 29, mau đạt.

Không thấy bài nào luôn đạt dù mã sai. Để kiểm, tôi chép mã ra `a3-tep\db`, cố ý làm hỏng 13 chỗ trong `tinh.py` rồi chạy test (`a3-dotbien.py`, `a3-dotbien2.py`). Kết quả ở phần dưới.

Test bắt được 6 trên 13 chỗ hỏng. 7 chỗ sau test vẫn xanh, dù `a3-khacbiet.py` cho thấy kết quả tính có đổi:

| Chỗ làm hỏng trong `tinh.py` | Kết quả đổi thế nào mà test không báo |
|---|---|
| Bỏ việc xét ô bên trái tên khoản | Ca E đổi từ 305 thành 505 |
| Bỏ nhận nhãn tổng không dấu | "Tong cong" 500 bị cộng đôi, ra 1,005 tỷ |
| Bỏ qua điều kiện ô gộp ở dấu hiệu đã chuyển | Đợt 2 chuyển từ rõ thành "chưa rõ" |
| Không trừ tiền thu hồi ở Giải ngân | 380 thành "ít nhất 480" |
| Giữ số kế hoạch âm ở Giải ngân | Mất câu báo số âm |
| Bỏ chữ "thu hồi" ở câu thiếu chứng từ | Ra "đã chuyển âm 100 triệu đồng" |
| Bỏ nhận công thức lỗi `#REF!` | Câu báo đổi thành "máy không đọc được" |

Hai chỗ đầu chạy riêng với cả tệp test. Năm chỗ sau chạy riêng với nhóm `QuyTac`, `BaDuAn`, rồi làm hỏng cùng lúc để chạy ba nhóm còn lại.

Các bài test mới hẹp ở những chỗ sau, nên không bắt được các lỗi ở trên:
- `test_dong_tong_viet_nhieu_kieu` luôn đặt dòng tổng ở cuối trang Chi tiêu có sẵn 4 khoản, và chỉ so con số. Vì vậy không thấy B, C, F.
- Khoản thật tên "Tổng…" chỉ thử với 9 triệu, không thử số bằng tổng các dòng trên. Vì vậy không thấy D.
- Dòng cộng nhóm chỉ thử nhãn "Cộng". Vì vậy không thấy F.
- `test_dot_da_chuyen_ma_trong_so_tien` chỉ thử gộp có cả cột Đã chuyển. Vì vậy không thấy G.
- `test_hoan_tien_ghi_so_am` coi việc bỏ qua số âm ở Ngân sách là đúng. Sửa M thì phải sửa bài này.

## Những gì chạy đúng
- N24: Tổng cộng, Cộng, Cộng dồn, Tổng phụ, Tổng số, Total, Grand total, Subtotal, Sum, TONG CONG. Nhãn ở cột STT, cột Ngày, cột ghi chú, ô gộp ngang, có dòng trống xen giữa. 333 bảng sinh ngẫu nhiên với 8 nhãn thường gặp, nhiều nhóm và số âm: không bảng nào sai tổng, không báo giả.
- Tổng vệ sinh, Tổng đài, Cộng tác viên, Tổng kết với số tiền thường (9 triệu) đều được tính.
- N25: ô Đã chuyển trống, 0, khoảng trắng hoặc là chữ mà còn ngày, người duyệt hay chứng từ thì không đề nghị chuyển lại.
- N26: hoàn 70 triệu ra 435 và hết báo vượt. Thu hồi 100 ra 380. Bút toán đảo ra đúng.
- 447 bảng bị phá ngẫu nhiên (ô lạ, công thức lỗi, gộp ô): không bảng nào làm hỏng phần tính.
- Bản 1 trang và bộ tài liệu chấm của B01–B05: 126 câu trích, 168 nguồn, không số nào sai so với tệp gốc và trang gốc.
- Thư của B02, B03, B04 đúng số và đúng trang. Điểm gộp B04 71,33, B02 và B03 77,0 đúng với tự tính. Báo cáo quản lý của ba dự án gốc đúng.
- B03 đổi Được chọn thành Không được chọn rồi đổi lại: thư, việc, phần theo dõi và báo cáo quản lý đổi theo đúng, số liệu theo dõi còn nguyên.
- Đội khác nộp trùng email: thư đã duyệt và việc của đội cũ còn nguyên. Bản hồ sơ mới: đánh giá, bộ tài liệu, điểm, hội đồng đều phải làm lại, dự án vẫn ở phần theo dõi.

## Chưa thử được
- AI đọc phần chữ của báo cáo với nội dung mới, và B04 bản sửa của tôi: máy chủ test chỉ phát lại câu trả lời có sẵn, và tôi không được gọi Gemini.
- R trên màn hình thật: chưa có hồ sơ gốc từ 10 tỷ.
- B01 và B05 chỉ soát tới bản cho giám khảo, chưa đi tới thông báo và theo dõi.
- Mở tệp bằng Excel hoặc LibreOffice thật. Tệp thử đều tạo bằng openpyxl.
