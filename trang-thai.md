# Medaka đang chạy tới đâu

Ghi ngày 27/12/2026. [he-thong.md](he-thong.md) là bản thiết kế; tệp này ghi phần đã làm. Chỗ nào hai tệp khác nhau về mức độ hoàn thành thì theo tệp này. Luồng khớp với [ban-ve.png](ban-ve.png).

**Chưa nên dùng với đội thi thật:** các lỗi nặng N27 tới N38 vừa sửa ngày 26/12/2026 chưa có agent độc lập test lại, các lỗi trung bình và nhẹ chưa sửa, và chưa có đăng nhập. Xem [bao-cao-test.md](bao-cao-test.md).

| Nhánh | Mã | Phần chạy thật | Phần giả lập khi thử | Chưa có |
|---|---|---|---|---|
| Mở vòng | `nhanh/dieu-phoi/so_luat.py` | Gom luật và mức vận hành thành một bộ, người duyệt rồi mới nhận hồ sơ; đổi giữa vòng thì tạm dừng ghi | Người duyệt | Đăng nhập |
| 1 Thu nhận | `nhanh/dieu-phoi/kenh.py`, `loi/`, `nhanh/ai/` | Nhận từ màn hình, n8n, thư mục hộp nhận; mở email `.eml` và `.zip`; đọc PDF, PPTX, XLSX, đổi Word, CSV, ảnh và tệp Office cũ sang dạng đọc được, giữ bản gốc và liệt kê tệp bỏ qua; gắn cờ chữ ẩn trong slide và PDF (`nhanh/dieu-phoi/chu_an.py`), chỗ không chắc thì hỏi người; đọc được hồ sơ tiếng Trung phồn thể và giản thể (`nhanh/dieu-phoi/tieng_trung.py`); AI Gemini đọc mỗi tệp hai lượt (`nhanh/ai/doc_chac.py`), mã kiểm câu trích; AI chép chữ trên trang chỉ có ảnh (`nhanh/ai/doc_anh.py`) | Hồ sơ là giả lập | Nối thẳng vào hộp thư; xem video (chỉ kiểm có link); chưa thử bản quét mờ; hồ sơ tiếng Trung mới thử với AI giả |
| 2 Kiểm tra | `loi/`, `khuon/` | So với bộ luật bằng mã, lấy câu khai báo lợi ích ra cho người xem | Hồ sơ là giả lập | |
| 3 Tìm lỗi | `loi/`, `nhanh/ai/hoi_lai.py` | So số, cộng lại bảng tiền trong tài liệu và trong Excel dù trang tính hay dòng tổng đặt tên tiếng Việt, Anh hay Trung (`nhanh/dieu-phoi/bang_tinh.py`), tìm trùng bằng mã; hai số lệch thì AI đọc lại trang gốc, tối đa hai lượt | Hồ sơ là giả lập | Các lỗi trong [viec-sau.md](viec-sau.md) |
| Người xem lỗi | `may-chu/`, `giao-dien/` | Màn hình, ghi sổ; vòng bổ sung có đếm số lần và hạn | Người bấm | Đăng nhập |
| 4 Chuẩn bị | `nhanh/4-hoi-dong/`, `nhanh/ai/` | Bản 1 trang và bộ chấm lấy từ sổ, đối chiếu mọi con số; AI viết nháp phần tóm tắt, mỗi câu kèm nguồn | Người duyệt | Nút in, tải cho giám khảo |
| Phân công | `nhanh/5-phan-cong/` | Danh sách giám khảo, nhắc người có thể liên quan tới đội, kể cả khi tên ghi khác kiểu hoặc viết bằng chữ Hán phồn thể, giản thể kèm chức danh (`ten_han.py`), ghi ai giao cho ai | Giám khảo, người giao | |
| 5 Gộp điểm | `nhanh/5-cham-diem/` | Soát bảng Excel, gộp theo trọng số, báo chênh lệch | Điểm giám khảo | IRT đang tắt |
| Hội đồng | `nhanh/6-thong-bao/` | Ghi kết quả, tên, lý do | Quyết định | Đăng nhập |
| 6 Thông báo | `nhanh/6-thong-bao/`, `nhanh/ai/` | Soạn thư theo mẫu, AI viết lại phần phản hồi và điểm cần làm rõ, chặn điểm và tên giám khảo, câu không có trong thư mẫu thì người duyệt phải đọc lại, giao việc có hạn | Người duyệt | Gửi thư (cố ý không có) |
| 7 Theo dõi | `nhanh/7-theo-doi/`, `nhanh/ai/doc_bao_cao.py` | Báo cáo đi lại qua nhánh 1, 2, 3; tính hạn, tiền, chứng từ, so với hồ sơ gốc; AI đọc phần chữ rồi mã so với bảng; báo cáo 1 trang | 3 dự án và ngày xét | Mã chỉ kiểm chứng từ có tệp hay không, chưa đọc nội dung |
| Màn hình tổng | `nhanh/dieu-phoi/tong.py` | Từng hồ sơ ở bước nào, ai cần làm gì | | |
| Cả vòng | `nhanh/dieu-phoi/vong.py` | So các hồ sơ theo mã, không xếp hạng; báo cáo vòng để in; bảng Excel; số trang, số cảnh báo và thời gian máy làm lấy từ sổ | Số phút đọc tay do người dùng nhập | Đo thời gian người làm thật |
| Tiếng Anh, tiếng Hong Kong | `medaka-ui-2/src/dich/`, `nhanh/ai/dich_ai.py` | Giao diện, bản 1 trang, bộ chấm, báo cáo vòng, bản dịch của thư: dịch bằng từ điển, không gọi AI. Câu AI viết: AI viết kèm hai bản dịch, mã so số rồi mới dùng | Bản tiếng Hong Kong chưa có người Hong Kong đọc lại | Tệp Excel |
| Luồng n8n | `n8n/` | Chạy trong n8n thật trên máy này, đủ 7 nhánh | Người bấm | Chạy trên máy chủ chung |

AI làm việc ở nhánh 1, 3, 4, 6 và 7, chỉ để đọc và viết nháp. So luật, so số, cộng tiền và gộp điểm luôn do mã làm; nhánh 2 và 5 không dùng AI. Trong n8n, nhánh 2 và 3 không phụ thuộc nhau nhưng chạy lần lượt.

## AI viết nháp được kiểm thế nào

1. Một AI viết. Nó chỉ nhận câu trích đã che tên và email, không nhận số đang ghi khác nhau, lý do nội bộ, điểm hay tên giám khảo.
2. Mã kiểm từng câu: số phải có trong nguồn, kế hoạch phải viết là kế hoạch, không khen chê, không gợi ý điểm.
3. Một lượt AI khác đối chiếu câu viết với nguồn. Câu hỏng được viết lại một lần, vẫn hỏng thì bỏ và ghi lý do.
4. Người đọc, sửa và duyệt. Bản đã duyệt thì AI không viết đè. AI hỏng thì bản theo mẫu vẫn dùng được.

## AI đọc ổn định hơn

AI hiểu đúng nhưng có lúc chép câu trích sai dấu hoặc quên loại tiền, nên cùng một hồ sơ lúc ra 7 lúc ra 12 cảnh báo. Giờ mỗi tệp được đọc hai lượt, câu trích được nối về chữ gốc, và chỗ hai lượt khác nhau thì một lượt AI nữa đọc lại. Dòng bị bỏ vẫn hiện trên màn hình xem lỗi.

Đo lại trên kết quả thô đã lưu của 5 hồ sơ giả lập, 29 lượt đọc, ngày 25/12/2026. "Lúc có lúc không" là cảnh báo không xuất hiện ở mọi lượt:

| Hồ sơ | Cách cũ, số cảnh báo từng lượt | Lúc có lúc không | Cách mới, từng cặp lượt | Lúc có lúc không |
|---|---|---|---|---|
| B01 | 2, 3, 3, 3, 3, 5 | 3 | 2, 3, 3 | 1 |
| B02 | 4, 6, 4, 6, 6, 6 | 4 | 4, 4, 4 | 0 |
| B03 | 1, 1, 3, 1, 1, 1 | 2 | 1, 1, 1 | 0 |
| B04 | 8, 7, 7, 7, 7 | 3 | 7, 7 | 0 |
| B05 | 6, 4, 4, 4, 4, 6 | 2 | 4, 4, 4 | 0 |

Cách cũ được 6 lượt để so còn cách mới chỉ 3 cặp, nên mức giảm thật có thể nhỏ hơn. Năm hồ sơ này đã thấy trước, nên bảng chỉ nói về độ ổn định, chưa nói về độ đúng trên hồ sơ lạ.

## Đã xác nhận

- Cách xếp 4 tiêu chí theo Handbook, ngày 25/12/2026: [bảng đối chiếu](nhanh/4-hoi-dong/doi-chieu-tieu-chi.md), cấu hình ở `cau-hinh/tieu-chi.json`.
- Các mức vận hành, ngày 25/12/2026: tối thiểu 3 giám khảo, bàn lại khi một tiêu chí lệch quá 30% khung điểm hoặc tổng lệch quá 15 điểm (`cau-hinh/cham-diem.json`); hạn 2, 7 và 14 ngày cho các việc sau quyết định (`cau-hinh/thong-bao.json`); nhắc trước 14 ngày (`cau-hinh/theo-doi.json`).
- Gửi phản hồi cho đội không được chọn, ngày 25/12/2026: hội đồng viết, Medaka chặn nếu lộ điểm, tên giám khảo hoặc thông tin đội khác (`cau-hinh/thong-bao.json`).

## Chờ người xác nhận

- Cách chấm của bộ đo, ghi ở đầu `do-nhom/do_nhom.py`: đang chọn cách khắt khe nhất.
- Vòng bổ sung: đang để 2 lần, mỗi lần 5 ngày (`cau-hinh/van-hanh.json`).
- Cho AI đọc trang chỉ có ảnh: đang bật. Ảnh không che được email và số điện thoại trước khi gửi cho AI (`cau-hinh/van-hanh.json`).
- Cách gộp điểm: đang lấy trung bình các giám khảo.
- Số ngày trong khuôn HKUST, chỉ cần khi dùng khuôn này.

## Tự chạy lại

- `chay.bat`: mở Medaka với sổ demo. Cách cài và chạy ở [README](README.md).
- `python nhanh/dieu-phoi/chay_tron.py B04`: chạy một hồ sơ giả lập từ tệp gốc qua 7 nhánh. Thêm `--khong-ai` để không gọi AI. Kết quả lần gần nhất: [chay-tron-B04.md](nhanh/dieu-phoi/chay-tron-B04.md).
- `bash n8n/thu.sh`: đi theo luồng n8n bằng hai máy chủ tạm, không cần n8n.
- `do-nhom/`: đo trên hồ sơ do người khác viết. [Lời nhắn gửi người viết và các bước](do-nhom/loi-nhan.md).

## n8n

Đã chạy thật ngày 25 và 26/12/2026 với n8n 2.50.20, cài riêng ở thư mục `medaka-n8n` cạnh thư mục này. Muốn gỡ thì xóa thư mục đó.

- Mở: `.\chay.bat --n8n`, hoặc `python n8n/mo.py`. Lần đầu sau khi bật máy, n8n mất khoảng một phút rưỡi mới mở xong. Màn hình, API và n8n mở cùng nhau trên một sổ. Duyệt bộ luật ở http://127.0.0.1:8020/mo-vong trước, rồi nộp hồ sơ ở http://127.0.0.1:5678/form/medaka-intake. Báo cáo của dự án được chọn nộp ở http://127.0.0.1:5678/form/medaka-report.
- Thử lại cả luồng: mở với một sổ thử (`python n8n/mo.py thu`), rồi `node n8n/thu_that.mjs B04`. Bài thử đi ba lượt: vòng bổ sung, hết các bước tới lúc được chọn, rồi báo cáo của dự án. Bài thử bấm "đã xong" ở từng bước khi chưa làm gì, và n8n phải giữ lại.
- Sửa luồng trong `n8n/tao_luong.py` thì chạy tệp đó, rồi `python n8n/mo.py --nhap-lai`.
- Muốn xem sơ đồ luồng thì mở http://127.0.0.1:5678 và tự tạo tài khoản chủ n8n (chỉ nằm trên máy này). Chạy luồng thì không cần tài khoản.
- n8n chỉ nghe trên máy này và đã tắt gửi thống kê. Trang biểu mẫu của n8n có tải phông chữ từ Google và biểu tượng từ n8n.io.

n8n chỉ nối bước, nhờ AI đọc và viết nháp, rồi chờ người. Quyết định, duyệt và điểm đều được ghi trên màn hình Medaka.
