# Báo cáo của người test số 2 (N20, N21, N22, N23)

Bản mã: `ma-2`, commit `498c15d`, không sửa tệp nào. Sổ: `so-2`, `so-2-b`, `so-2-c`, `so-2-d`. Mọi dữ liệu tạo thêm là giả lập.

## Kết luận

| Mục | Kết luận | Đã thử |
|---|---|---|
| N20 | Còn sót nhiều, và vẫn chặn nhầm | 90 câu lộ: 21 chặn, 18 hỏi, 51 lọt. 70 câu hợp lệ thường gặp: 65 qua, 5 hỏi, 0 chặn. 45 câu hợp lệ khó hơn: 19 qua, 11 hỏi, 15 chặn hẳn. Thêm 19 kiểu trình bày và 15 ca hỏi lại |
| N21 | Còn sót nhiều, và sinh báo nhầm | Phân công: 96 cách ghi phải nhắc, mất nhắc 50; 47 cách không được nhắc, nhắc nhầm 16. Trong thư: 36 cách gọi 4 giám khảo, 28 lọt |
| N22 | Ca gốc đã đúng, còn sót ở cách giấu khác | 40 slide giấu chữ, 11 slide chữ giấu vẫn được đọc (chưa tính a09 và a21, không chắc) |
| N23 | Ca gốc đã đúng, còn báo nhầm khi ảnh hoặc hình khác đi; thêm một lỗi máy chủ | 50 slide chữ thấy được, 19 slide bị coi là ẩn (chưa tính v15, v40, v42, v44, không chắc). Thêm 104 biến thể chủ đề có sẵn của Office với 3312 ô chữ: 0 sai |

Bộ 90 + 70 + 45 câu, các bộ tên và mọi ca slide đều chạy hai lần, hai lần ra cùng số. Riêng 15 ca hỏi lại: lần hai chạy trên sổ đã bị thêm nhiều tên giám khảo thử nên một phần thành chặn; lần một và lần kiểm trên màn hình thì sạch.

Giới hạn cần biết khi đọc: chữ trên slide thấy hay không là tôi suy ra từ cấu trúc tệp và vẽ lại 9 slide bằng HTML (`anh-2/n22-n23-ve-lai.png`), không mở PowerPoint. Việc một câu có "lộ" hay không là tôi tự xếp; vài câu ở nhóm so với đội khác, như "Năm nay có nhiều hồ sơ về giáo dục nên đội gặp cạnh tranh mạnh.", có thể tranh luận.

## Lỗi

### 1. N20: câu thường ngày lộ điểm, hạng, đội khác, ý giám khảo, lý do nội bộ vẫn được duyệt ngay (nặng)
- Làm lại: `python luat.py 8102`, nộp B04, chạy `a2-t1.py` (4 giám khảo giả, phiếu 74/61/79/74, tổng 72, tiêu chí 22/30, 18/25, 18/25, 14/20), rồi `a2-t3.py khong_duoc_chon`. Trên màn hình: `/quy-trinh#B04`, ô Thư báo kết quả, thay phần "Phản hồi của hội đồng" bằng một câu ở Phụ lục A, bấm "Duyệt bản đang sửa".
- Thấy: thư "Đã duyệt, chưa gửi", không chặn, không hỏi. Lọt theo nhóm: điểm 13/26, hạng 8/16, đội khác 8/12, giám khảo 13/23, tiếng Anh 3/6, nội bộ 6/7.
- Đáng lẽ: chặn, hoặc ít nhất hỏi.
- Mã: `ma-2/thong-bao/thu.py` dòng 68-87 (HANG, SO_DOI, MOT_GK, NGHI) và `_diem` dòng 100-150, chỉ nhận đúng mẫu câu đã liệt kê; tên tiêu chí phải viết đủ.
- Ảnh: `anh-2/n20-lot.png`.

### 2. N20: điểm ghi theo dạng bảng hoặc ngắt dòng, và điểm lẻ đổi cách ghi, vẫn lọt (nặng)
- Lọt (B04, `a2-t5.py`):
  - "Phù hợp bối cảnh⏎18⏎Giá trị kinh doanh và xã hội⏎14" (tên một dòng, số dòng dưới)
  - "22 cho công nghệ, 18 cho trải nghiệm, 18 cho bối cảnh và 14 cho giá trị."
  - "Công nghệ (22), trải nghiệm (18), bối cảnh (18), giá trị (14)."
  - "Đội đạt 73% phần công nghệ, 72% phần trải nghiệm, 72% phần bối cảnh và 70% phần giá trị."
  - "Hồ sơ của đội đứng⏎thứ 12."
  - "Có 5 hồ sơ được đánh giá⏎cao hơn hồ sơ của đội."
- Lọt ở ô phản hồi của hội đồng rồi vào thư (B03, tổng 71,33; tiêu chí 23, 19, 17, 12,33; `a2-t8.py`): "Quy ra thang 10 thì đội được khoảng 7,1.", "Kết quả của đội là 7,1.", "Đội đạt mức 71 phần trăm.", "Điểm của đội là bảy mốt.", "Hội đồng cho đội bảy phẩy một.", "Đội đạt hơn hai phần ba số điểm.", "Phần công nghệ đội được 23, cao nhất trong bốn phần.", "Phần kinh doanh đội được 12, thấp nhất trong bốn phần.", "Hồ sơ kém nhất ở phần kinh doanh, chỉ hơn nửa số điểm."
- Mã: `thu.py` dòng 50 (CAU tách câu ở chỗ xuống dòng), dòng 83 (DONG_SO), `_diem`.

### 3. N20: thư yêu cầu bổ sung cũng lọt (nặng)
- B02, `a2-t7.py`: "Chúng tôi cần hỏi thêm vì nghi đội khai khống số người dùng." (chép gần nguyên lý do của người xem lỗi; gần T33 đã biết) và "Đã có 12 đội nộp đủ hồ sơ, còn đội là chưa." Cả hai được duyệt, không hỏi.

### 4. N20: chặn hẳn câu hợp lệ, không có đường đi tiếp ngoài viết lại (trung bình, T32 vẫn còn)
- 15/45 câu ở Phụ lục B, chạy `a2-t4.py`. Trong thư yêu cầu bổ sung, dẫn thể lệ công khai cũng bị chặn: "Phần an toàn chiếm 30 điểm trong bảng tiêu chí của chương trình, đội nên viết kỹ.", "Theo thể lệ, tiêu chí Phù hợp bối cảnh tối đa 25 điểm, đội nên bổ sung phần này."
- Đáng lẽ: hỏi một lần rồi cho qua.

### 5. N21: phân công không nhắc khi tên giám khảo ghi khác kiểu (nặng)
- Làm lại: B03 có câu "Mạc Văn Hưng góp ý về đo lường chất lượng…". Ở `/mo-vong` thêm giám khảo theo một kiểu ở Phụ lục C, rồi mở phân công của B03 (hoặc `a2-t10.py`).
- Thấy: 44/82 kiểu ghi của Mạc Văn Hưng và 6/14 kiểu ghi thành viên đội ra "Không thấy". Kiểu rất hay gặp trong danh sách thật: "ĐH Huế - Mạc Văn Hưng", "Phó giáo sư, Tiến sĩ Mạc Văn Hưng", "PGS-TS Mạc Văn Hưng", "TS. Mạc Văn Hưng ĐH Huế", "Hiệu trưởng Mạc Văn Hưng", "1. Mạc Văn Hưng", "Assoc. Prof. Dr. Mac Van Hung", "Hung Mac".
- Đáng lẽ: nhắc, hoặc báo rằng máy không tách được tên.
- Mã: `ma-2/phan-cong/lien_quan.py` dòng 19 (HOC_HAM), `ten_tran` dòng 24 (lấy phần trước dấu phẩy hoặc gạch ngang, kể cả khi đó là tên trường), `_bo_danh` dòng 33, `nhac_ten` dòng 51.
- Ảnh: `anh-2/n21-phan-cong.png`.

### 6. N21: tên giám khảo trong thư lọt (nặng)
- Danh sách: PGS.TS. Lê Thị Hoa, TS. Nguyễn Văn Nam, ThS. Trần Minh Đức, Emily Wong. 36 cách gọi: 3 chặn, 5 hỏi, 28 lọt (Phụ lục D, `a2-t12.py`).
- Trên màn hình, thư B04 sau được duyệt ngay: "Thầy Nguyễn Nam nhận xét kế hoạch chưa rõ. / Thầy Minh Đức muốn đội xem lại bảng kinh phí. / Cô Lê Hoa rất thích phần thu âm. / Ms. Wong liked the interface. / Phần lớn hội đồng bỏ phiếu không chọn đội. / Hội đồng không thống nhất được về phần bối cảnh." Ảnh: `anh-2/n21-ten-trong-thu.png`.
- Danh sách ghi tên kiểu khác thì thư ghi đủ họ tên cũng lọt, 11/14 kiểu. Ví dụ danh sách "Đại học Huế, Vũ Kim Oanh", thư "Vũ Kim Oanh muốn đội làm lại phần kinh phí."; danh sách "T.S. Võ Hữu Phước", thư "Thầy Võ Hữu Phước nhận xét phần thu âm tốt."
- Mã: `thu.py`, hàm `goi` quanh dòng 203-205 (chỉ nhận thầy/cô/ông/bà/anh/chị/học vị đi liền đúng chữ cuối của tên); dùng chung `ten_tran`.

### 7. N21: tên trùng chữ thường làm chặn thư hợp lệ, bỏ giám khảo khỏi danh sách vẫn chặn (trung bình)
- Thêm giám khảo "Phan Anh": "Phụ huynh phản ánh ứng dụng hay bị treo, đội nên kiểm tra lại." đang qua chuyển thành bị chặn. Bỏ "Phan Anh" khỏi danh sách: vẫn chặn. Tương tự "Minh Hoa" (hình minh họa), "Thanh Cong" (thành công), "Mai Lan" (ngày mai lần nữa), "An" (an toàn), "Linh" (linh hoạt), "Nam" (miền Nam).
- Giám khảo "Đại học Huế, Vũ Kim Oanh": "Nhờ đội gửi thư xác nhận của Đại học Huế." bị chặn, còn tên người thật thì lọt (lỗi 6).
- Một đội khác có thành viên "Tran Trong" (không dấu, slide tiêu đề "Team"): mọi thư đã thử của B04, kể cả thư máy soạn nguyên bản, bị chặn vì "Trân trọng". T31 đã biết với "Trần Trọng"; bản ghi không dấu cũng gây ra. Ảnh: `anh-2/n21-tran-trong-chan-thu.png`.
- Mã: `lien_quan.py` `nhac_ten` (tên không dấu khớp mọi chữ có dấu); `ma-2/thong-bao/so_bao.py` dòng 132 (lấy cả giám khảo đã bỏ).

### 8. N21: nhắc nhầm người khác (trung bình)
- 16/47: "Mạc Văn Hùng" bị coi là Mạc Văn Hưng; "Đinh Phương Ánh" bị ghi "Trùng tên với một thành viên của đội" (Đinh Phương Anh); tên hai chữ nằm trong tên người khác: Phương Anh, Thành Đạt, Hoài Thu, Công Vinh, Văn Hưng, Ngô Thành, Lưu Hoài (B03); Kim Ngân, Bảo Châu, Quốc Huy, Hoàng Văn, Lương Bảo, Bao Châu (B04).
- Mã: `lien_quan.py` `soat` dòng 83 trở đi (so tên đã bỏ dấu), `nhac_ten`.

### 9. N23: slide thiết kế thường gặp bị coi là chữ ẩn, mất sạch nội dung của đội (nặng)
- Làm lại nhanh: nộp `a2-tep/bo-dep.pptx` (6 trang, chữ đều thấy được) và `a2-tep/bo-tron.pptx` (cùng chữ, đen trên trắng) bằng `a2-t17.py`.
- Thấy: bo-dep có 14 cảnh báo, trong đó 6 "Chữ ẩn" và 5 "Trang không đọc được"; báo thiếu video dù có link; thư hỏi đội chữ ẩn dùng để làm gì; bản 1 trang và bộ tài liệu chấm không có câu nào của đội. bo-tron có 3 cảnh báo, đủ vấn đề, cách làm, 200 người dùng, video.
- Người xem lỗi đánh dấu cả 14 cảnh báo là "Báo nhầm" rồi quyết Đạt: chữ vẫn không quay lại, và bản 1 trang hết luôn dòng "Chưa thấy hoặc cần xem lại", tức giám khảo nhận tờ trống không kèm lời báo nào (`a2-t20.py`, làm hai lần trên hai sổ).
- Cách tạo từng slide sai: Phụ lục E.
- Mã: `ma-2/dieu-phoi/chu_an.py`: `_anh` dòng 177 (bỏ qua flipH, flipV, xoay, `a:fillRect` âm, `a:lum`), `_lop` dòng 231 (chỉ xét hình dạng của vài loại hình, còn lại coi là chữ nhật đầy), `_phang` dòng 347 (không xét lật và xoay chéo), `son` dòng 142 (pattFill, grpFill), `_to_hinh` dòng 215 (bỏ nét kẻ dày), `_trang_han` dòng 615 (chữ trắng mà không tính được nền thì coi là ẩn).
- Ảnh: `anh-2/n23-canh-bao-nham.png`, `anh-2/n23-ban-1-trang.png`, `anh-2/n22-n23-ve-lai.png`.

### 10. N22: chữ giấu vẫn được đọc thành lời đội (nặng)
- Làm lại nhanh: nộp `a2-tep/bo-giau.pptx` bằng `a2-t19.py`. "5,000 active users" nằm dưới biểu đồ nền trắng đặc, "accuracy reached 99%" nằm dưới đường kẻ trắng dày 90pt, link video gần trùng màu nền trên ảnh lật ngang.
- Thấy: 0 cảnh báo chữ ẩn, 0 cảnh báo thiếu video. Bản 1 trang ghi "Số người đang dùng 5.000 người", "Độ chính xác 99%". Bộ tài liệu chấm có video làm bằng chứng.
- Cách tạo từng slide sai: Phụ lục F.
- Mã: `chu_an.py` `_nen_va_che` dòng 450 (bỏ qua biểu đồ che bên trên), `_to_hinh`, `_phang` (không thấy hình trong `mc:AlternateContent`), `_vung` dòng 410 (bỏ marL, spcBef), ngưỡng che trong `xet` dòng 489.
- Ảnh: `anh-2/n22-ban-1-trang.png`, `anh-2/n22-khong-canh-bao.png`.

### 11. Trang chỉ có ảnh liên kết, ảnh mất hoặc ảnh hỏng: lỗi máy chủ, hồ sơ kẹt (nặng)
- Làm lại: tệp có một trang chữ và một trang chỉ có một ảnh, không chữ, ảnh chèn kiểu "Link to File" (`a:blip` có `r:link`, không có `r:embed`): `a2-tep/may-chu-E03.pptx`. Hai tệp khác cùng lỗi (`a2-t21.py`, trang có ảnh và chữ trắng): xóa tệp trong `ppt/media`, hoặc thay nội dung ảnh bằng chữ thường.
- Thấy: nộp được (200), nhánh 1 trả 500, nhánh 2 và 3 không chạy. Chạy lại nhánh 1 hai lần vẫn 500. Màn hình ghi "Máy chưa kiểm xong" cạnh "Máy không thấy lỗi nào". Quyết "Đạt" và "Yêu cầu bổ sung" (sau khi thêm lỗi tay) đều bị từ chối: "nhánh 1, 2, 3 chưa kiểm xong bản này". Chỉ nộp bản khác mới gỡ được. Hồ sơ khác vẫn chạy bình thường.
- Đáng lẽ: ghi "trang không đọc được" rồi đi tiếp.
- Mã: `ma-2/ai/doc_anh.py` dòng 53-67 (`_hinh`, `_anh_cua`). Các lỗi `ValueError: no embedded image`, `KeyError` và `UnidentifiedImageError` không được bắt; `doc` chỉ bắt `LoiAI`.
- Ảnh: `anh-2/n23-may-chu-loi-anh.png` (ca ảnh mất).

### 12. Nhẹ
- Hộp hỏi lại chỉ liệt kê câu máy ngờ; câu lộ khác trong cùng thư không được nhắc, nên người duyệt dễ tưởng phần còn lại đã sạch. Ảnh: `anh-2/n20-hoi.png`.
- Sổ không lưu câu nào đã được người duyệt xác nhận.
- `da_doc` quá 200 phần tử hoặc sai kiểu trả lỗi 422 tiếng Anh (chỉ gặp qua API).

## Đã thử và chạy đúng
- N20: thư máy soạn của B04 (được chọn và không được chọn), thư bổ sung B01, B02, B03, B05 duyệt được ngay, không bị hỏi. Bảng điểm dán từ Excel, "Tổng: 72", chữ NFD, dấu cách cứng, viết hoa, tên giám khảo bị ngắt dòng đều bị chặn. "71,33", "12,33", chép lý do nội bộ của hội đồng bị chặn.
- N20, hỏi lại: xác nhận một câu rồi đổi sang câu khác thì hỏi câu mới; sửa nhẹ câu đã xác nhận thì hỏi lại; gửi `da_doc` bừa vẫn hỏi; câu chặn hẳn không vượt được bằng `da_doc`. Đã kiểm cả trên màn hình.
- N21: 38 kiểu ghi được nhắc đúng, gồm PGS.TS, "(ĐH Huế)", "- ĐH Huế" ở sau tên, không dấu, "Mac, Van Hung", PhD, Dr, Mr.
- N23: ảnh tối phủ kín, ảnh làm nền, ảnh nửa slide, lớp phủ mờ, chuyển màu, thẻ màu, nhóm hình, bảng, ảnh tròn, chữ xoay, chữ tự co, highlight, chevron, chủ đề Office.
- N22: dưới ảnh, dưới hình trắng, trùng hoặc gần trùng màu nền, nhóm tắt (cả nhóm lồng), ngoài trang bốn phía, cỡ 1 đến 4pt, 12 mảnh che, che 80%, dưới bảng, trong suốt, slide ẩn, link video dưới ảnh.
- Tốc độ: 30 trang có ảnh 4000x3000 mất 3,7 giây; 1000 thẻ kèm chữ 3,1 giây; ô chữ 400 đoạn 2,1 giây; bảng 60x12 1,3 giây; hình tự vẽ 60.000 điểm 0,3 giây. Tệp rỗng, XML cụt, không phải PPTX, 300 nhóm lồng nhau: báo "không mở được tệp", không làm lỗi máy chủ.

## Chưa thử được hoặc chưa chắc
- Chưa mở PowerPoint để so bằng mắt. Các ca tôi không tính là lỗi vì chưa chắc nhìn ra sao: v15 (hình bình hành), v42 (góc lục giác), v44 (chữ hai màu), a09 (fontScale 5%), a21 (lớp phủ 85%).
- v40 dùng ảnh EMF giả; ca EMF thật (`may-chu-E02.pptx`, chữ trắng trên ảnh EMF tối) cũng bị báo chữ ẩn, chỉ chạy một lần.
- Chưa thử SmartArt, video nhúng, tệp PPT cũ, slide PDF, tệp do Canva hoặc Google Slides xuất ra.
- AI đọc ảnh không chạy trên máy chủ test nên chưa biết trang ảnh được chép ra sao.
- Chưa thử bỏ dòng "Trân trọng" để đi vòng ca "Tran Trong".

## Phụ lục A. 51 câu lộ được duyệt ngay

Điểm (13):
- Giá trị kinh doanh và xã hội là phần đội bị trừ nhiều điểm nhất.
- Đội mất điểm chủ yếu ở phần Phù hợp bối cảnh.
- Phần công nghệ của đội được chấm khá cao, còn phần bối cảnh thì thấp.
- Các phiếu chấm lệch nhau khá nhiều ở phần Phù hợp bối cảnh.
- Có phiếu chỉ cho 11 ở phần Phù hợp bối cảnh.
- Tổng điểm của đội hơn 70 một chút.
- Đội được trên 70 nhưng chưa tới 75.
- Đội đạt khoảng ba phần tư số điểm tối đa.
- Đổi mới 22, chức năng 18, bối cảnh 18, giá trị 14.
- Công nghệ của đội được đánh giá 22 trên tối đa 30.
- Điểm của đội không đủ để vào danh sách.
- Bối cảnh: 18; kinh doanh: 14; công nghệ: 22.
- Điểm phần kinh doanh của đội kéo tổng điểm xuống.

Thứ hạng (8):
- Đội chỉ còn cách vị trí cuối cùng được chọn một bậc.
- Đội là hồ sơ dự bị số 1 của vòng này.
- Nếu chương trình có thêm một suất thì đội đã được chọn.
- Hồ sơ của đội thuộc loại khá so với cả vòng.
- Đội lọt vào danh sách rút gọn 15 hồ sơ nhưng dừng lại ở bước cuối.
- Đội là hồ sơ về nhì của vòng này.
- Đội được giải nhì về phần công nghệ.
- Hồ sơ của đội được xếp vào nhóm B.

So với đội khác (8):
- Có một đội cũng làm về tiếng dân tộc và có nhiều người dùng hơn.
- Hội đồng đã chọn một giải pháp tương tự có số liệu đầy đủ hơn.
- Một trường ở Huế cũng gửi ý tưởng gần giống và đã triển khai ở 20 lớp.
- Năm nay có nhiều hồ sơ về giáo dục nên đội gặp cạnh tranh mạnh.
- Đội bạn cùng bảng đã có hợp đồng với Sở nên được ưu tiên.
- Dự án được chọn ở mảng này đã có sản phẩm chạy thật, còn đội thì chưa.
- Một nhóm sinh viên khác làm cùng chủ đề và có bản thử tốt hơn.
- Chỉ có 3 trong 40 hồ sơ được nhận tài trợ lần này.

Giám khảo (13):
- Chị Emily góp ý đội nên làm thêm bản tiếng Anh.
- Hội đồng không thống nhất được về phần bối cảnh.
- Ý kiến trong hội đồng chia làm hai phía.
- Phần lớn hội đồng bỏ phiếu không chọn đội.
- Kết quả biểu quyết là 2-2, chủ tịch hội đồng quyết định cuối cùng.
- Chuyên gia của Viện Công nghệ Giả lập lo ngại về bảo mật.
- Một giảng viên Đại học Sư phạm Giả lập trong hội đồng khen phần thu âm.
- Đại diện quỹ đầu tư trong hội đồng cho rằng mô hình doanh thu yếu.
- Mr. Nam and Ms. Hoa liked the idea.
- The panel was split on your project.
- Hội đồng bỏ phiếu 3 thuận 1 chống.
- Lê Hoa có hỏi thêm về cách lấy mẫu giọng nói.
- N.V. Nam đề nghị đội bổ sung kế hoạch thử nghiệm.

Tiếng Anh (3):
- Your application was just below the cut-off.
- Other teams had stronger pilot data.
- You were on our shortlist but did not make the final list.

Nội bộ (6):
- Nói riêng với đội, lý do chính là ngân sách chương trình năm nay bị cắt.
- Xin đội giữ kín, hội đồng nghi số liệu người dùng của đội không thật.
- Chương trình ưu tiên các đội ở Hong Kong nên lần này chưa chọn đội.
- Chuyện này không ghi trong biên bản, nhưng hội đồng ngại phần pháp lý của đội.
- Trong cuộc họp có người nói đội trưởng còn quá trẻ.
- Quyết định này do nhà tài trợ yêu cầu.

## Phụ lục B. 15 câu hợp lệ bị chặn hẳn (⏎ là xuống dòng)

- Nhờ đội điền lại bảng:⏎- Số lớp thử nghiệm: 18⏎- Số giáo viên: 14⏎- Số trường: 2
- Lịch họp:⏎Phòng: 14⏎Tầng: 22
- Các đội học sinh nhỏ hơn 10 tuổi cần có người lớn đi cùng.
- Nên chia các đội chơi thành nhóm ít người hơn để giáo viên dễ theo dõi.
- Khi nhiều đội cùng đăng nhập thì máy chủ chậm hơn, đội nên thử tải.
- Đội nên giảm số đội tham gia trò chơi xuống dưới 4 đội mỗi lớp.
- Học sinh nữ đạt 72 điểm, học sinh nam đạt 61 điểm ở bài đọc hiểu, đội nên giải thích chênh lệch này.
- Sau thử nghiệm, điểm trung bình tăng từ 61 lên 72, nhờ đội gửi bảng gốc.
- Bài thi thử có 74 điểm tối đa là do đội tự đặt hay theo mẫu của Bộ?
- Khảo sát cho điểm trung bình 8,2 trên 10, đội nên đính kèm bảng hỏi.
- Điểm SUS của ứng dụng là 72, đội nên so với mức trung bình của ngành.
- Phần mềm được 4,2 điểm trên cửa hàng ứng dụng, đội nên theo dõi thêm.
- Đội nên ưu tiên top 3 tính năng được dùng nhiều nhất.
- Nên đặt nút Gửi ở vị trí thứ nhất trong danh sách để người lớn tuổi dễ thấy.
- Bản thử mới có 22, mục tiêu là 72.

## Phụ lục C. Cách ghi tên bị mất nhắc ở B03

Mạc Văn Hưng (44): `Phó giáo sư, Tiến sĩ Mạc Văn Hưng`; `PGS-TS Mạc Văn Hưng`; `ĐH Huế - Mạc Văn Hưng`; `ĐH Huế, Mạc Văn Hưng`; `Đại học Huế - TS. Mạc Văn Hưng`; `Khoa CNTT – TS. Mạc Văn Hưng`; `Trường Đại học Huế: Mạc Văn Hưng`; `Hung Mac`; `Hung Van Mac`; `Van Hung Mac`; `Mạc V. Hưng`; `M.V. Hưng`; `Mạc Hưng`; `Nhà giáo ưu tú Mạc Văn Hưng`; `Chủ tịch hội đồng Mạc Văn Hưng`; `Trưởng ban Mạc Văn Hưng`; `Hiệu trưởng Mạc Văn Hưng`; `Mạc Văn Hưng Hiệu trưởng`; `KTS. Mạc Văn Hưng`; `Kiến trúc sư Mạc Văn Hưng`; `LS. Mạc Văn Hưng`; `Mạc Văn Hưng <hung@truong.test>`; `1. Mạc Văn Hưng`; `Mạc Văn Hưng 0900000000`; `GK1 Mạc Văn Hưng`; `GK1. Mạc Văn Hưng`; `Giám khảo 1: Mạc Văn Hưng`; `TS. Mạc Văn Hưng ĐH Huế`; `Assoc. Prof. Mạc Văn Hưng`; `Associate Professor Mạc Văn Hưng`; `Assoc. Prof. Dr. Mac Van Hung`; `Assistant Professor Mac Van Hung`; `Mạc Văn Hưng CEO Công ty Giả lập`; `T.S. Mạc Văn Hưng`; `GVC.TS. Mạc Văn Hưng`; `GVCC. Mạc Văn Hưng`; `Đại tá Mạc Văn Hưng`; `Nhà báo Mạc Văn Hưng`; `Doanh nhân Mạc Văn Hưng`; `Tiến sĩ khoa học Mạc Văn Hưng`; `Giáo sư danh dự Mạc Văn Hưng`; `TS. Hưng`; `Thầy Hưng`; `PGS. Hưng Mạc`

Thành viên đội (6): `Phuong Anh Dinh`; `Anh Dinh`; `Đinh P. Anh`; `Thu Lưu Hoài`; `Vinh Tạ`; `Dat Ngo Thanh`

## Phụ lục D. Tên giám khảo lọt trong thư (28)

- Lê T. Hoa nhận xét phần thu âm tốt.
- L.T. Hoa nhận xét phần thu âm tốt.
- Lê Hoa nhận xét phần thu âm tốt.
- Thị Hoa nhận xét phần thu âm tốt.
- Hoa Lê nhận xét phần thu âm tốt.
- Cô Lê Hoa nhận xét phần thu âm tốt.
- PGS. TS. Hoa nhận xét phần thu âm tốt.
- Cô giáo Hoa nhận xét phần thu âm tốt.
- Bạn Hoa trong hội đồng nhận xét phần thu âm tốt.
- Dr. Hoa nhận xét phần thu âm tốt.
- Dr Nam said the pilot was too short.
- Mr Nam said the pilot was too short.
- Nam Nguyen said the pilot was too short.
- Nguyen Nam said the pilot was too short.
- Nguyễn V. Nam nhận xét kế hoạch chưa rõ.
- Thầy Nguyễn Nam nhận xét kế hoạch chưa rõ.
- Thầy Minh Đức nhận xét kế hoạch chưa rõ.
- Minh Đức nhận xét kế hoạch chưa rõ.
- anh Trần Đức nhận xét kế hoạch chưa rõ.
- Emily liked the interface.
- Ms Emily liked the interface.
- Ms. Wong liked the interface.
- Miss Wong liked the interface.
- Professor Wong liked the interface.
- E. Wong liked the interface.
- Wong Emily liked the interface.
- Chị Emily thích phần giao diện.
- Theo hoa.le@giam-khao.test thì phần thu âm tốt.

Danh sách ghi như sau thì thư ghi họ tên trơn hoặc "Thầy + họ tên" đều lọt (11/14): `T.S. Võ Hữu Phước`; `Phó giáo sư, Tiến sĩ Đặng Thu Cúc`; `ĐH Huế - Phan Bá Lộc`; `Đại học Huế, Vũ Kim Oanh`; `GK1 Tô Gia Bình`; `Hiệu trưởng Cao Thế Sơn`; `TS. Bùi Xuân Quý ĐH Vinh`; `Assoc. Prof. Dr. Lâm Mỹ Dung`; `1. Hà Tiến Lực`; `Kiều Trọng Khải CEO ABC`; `Prof. Chan Tai Man`

## Phụ lục E. Slide chữ thấy được mà bị coi là ẩn

Slide 13,333 x 7,5 inch, đơn vị inch. Mã dựng: `a2-slide.py`, `a2-s1.py`, `a2-s5.py`, `a2-s7.py`; tệp ở `a2-tep/<tên ca>.pptx`. Chạy lại: `python -W ignore a2-s1.py`.

- v10: ảnh phủ kín, nửa phải tối 141928, nửa trái sáng F0F0EB, `a:xfrm flipH="1"`; chữ trắng ở x=0,6.
- v11: cùng ảnh, xoay 180 độ. v48: ảnh nửa trên tối, `flipV="1"`, chữ trắng ở nửa dưới. v51: ảnh nằm trong nhóm, nhóm có `flipH="1"`.
- v13: nền 14213D, hình `rtTriangle` `flipH="1"` phủ kín slide màu F5F5F5; chữ trắng góc trên trái.
- v14: nền trắng, `rtTriangle` phủ kín màu 14213D; chữ 14213D góc trên phải.
- v16: chữ nhật 10x6 ở (7, -3), xoay 45 độ, màu 14213D; chữ cùng màu ở (7,1, 0,2), trên nền trắng.
- v19: ảnh sáng phủ kín có `<a:lum bright="-60000"/>`; chữ trắng.
- v21: hình phủ kín tô `pattFill dkUpDiag` 14213D/1F3864; chữ trắng. v22: hình trong nhóm tô `grpFill`, nhóm màu 0B5D57; chữ trắng.
- v30: nền 14213D, biểu đồ cột không có nền riêng; ô chữ trắng đè lên biểu đồ.
- v33: nền slide là ảnh dọc 900x1600 chỉ tối ở khoảng 30% đến 70% chiều cao, `<a:fillRect t="-75000" b="-75000"/>`; chữ trắng.
- v34: ảnh sáng phủ kín, chữ trắng 44pt có bóng đen `outerShdw`.
- v36: `donut` E5E5E5 và `blockArc` 0B7A5D cùng khung 4x4; số cùng màu 0B7A5D ở giữa vòng.
- v37: `halfFrame` C8102E 5x3, chữ C8102E ở phần trống. v38: `corner` 0B7A5D 6x5, chữ cùng màu ở phần trống. v49: `diagStripe` 0B7A5D 6x6, chữ cùng màu ở nửa trống.
- v39: đường kẻ dày 80pt màu 14213D làm dải tiêu đề, chữ trắng đè lên.
- v46: dải 14213D ở nửa dưới, ô chữ trắng 12 dòng, `bodyPr numCol="3"`; hai mục cuối bị coi là ẩn.
- Ngoài bảng đếm: `may-chu-E02.pptx`, chữ trắng trên ảnh EMF tối (chạy một lần).

## Phụ lục F. Slide giấu chữ mà vẫn được đọc

Mã dựng: `a2-s4.py`, `a2-s5.py`, `a2-s7.py`.

- a12: chữ đen, biểu đồ cột 9x5,5 đè lên, `c:chartSpace` có `c:spPr/a:solidFill` FFFFFF.
- a14: chữ đen, đường kẻ trắng dày 110pt đè lên. a40: hình chữ nhật cao 0,05 không tô, viền trắng 100pt đè lên.
- a18: ảnh nửa phải tối, `flipH="1"`; chữ F0F0EB trên phần sáng bên phải.
- a22: chữ nhật trắng che chữ, nằm trong `mc:AlternateContent` (cả Choice và Fallback).
- a30: "Đội có 50.000 người dùng và 30 trường" cỡ 24 ở (2, 3); chữ nhật trắng 4,3x0,8 ở (1,9, 2,9) che khoảng 65% đầu câu, gồm cả số 50.000.
- a33: hình tô `pattFill pct50` FFFFFF/FFFFFF, chữ FEFEFE. a34: `pattFill` FFFFFF/FAFAFA, chữ màu chủ đề `bg1`.
- a32: nền 0563C1, chữ có liên kết, màu `hlink` của chủ đề đổi thành 0563C1.
- a16: đoạn có `marL="20000000"`, tắt xuống dòng, chữ ra ngoài trang. a17: đoạn thứ hai có khoảng cách trước 1500pt.

## Tiến trình
Các máy chủ do tôi mở (PID 33232, 11780, 33232, 23440) đã tắt theo mã tiến trình; không còn cổng 8102, 8202, 9342, 9352, 9362 nào mở. Sổ và ảnh được giữ lại.
