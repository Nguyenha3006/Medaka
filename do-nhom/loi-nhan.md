# Lời nhắn gửi người viết hồ sơ thử

Gửi kèm tệp `mau/mau-dap-an.xlsx`. Chép phần dưới đây:

> Chào bạn, mình đang làm Medaka, một công cụ giúp ban tổ chức cuộc thi soát hồ sơ dự thi. Mình cần đo xem nó đọc đúng tới đâu trên hồ sơ mình chưa từng thấy, nên nhờ bạn viết giúp.
>
> Bạn viết 5 hồ sơ bịa (mã C01 tới C05). Mỗi hồ sơ gồm một PDF 10 tới 15 trang và một slide PowerPoint. Trong đó tự cài vài lỗi, ví dụ hai chỗ ghi hai con số khác nhau, và để ít nhất một hồ sơ không có lỗi nào. Sau đó điền đáp án vào tệp Excel đính kèm, trang đầu có hướng dẫn.
>
> Ba điều cần nhớ: bịa toàn bộ tên người, tên trường, email và số điện thoại, vì tệp sẽ gửi cho dịch vụ AI bên ngoài; viết theo cách tự nhiên của bạn, đừng hỏi mình Medaka tìm được loại lỗi nào; nhờ thêm một người khác kiểm lại đáp án.
>
> Xong thì gửi mình một thư mục gồm `dap-an.xlsx` và thư mục `ho-so` chứa C01, C02...

Nếu không ai viết đủ 5 hồ sơ thì chia ra: 2 hoặc 3 người, mỗi người 2 hồ sơ, vẫn dùng chung một tệp đáp án.

# Khi nhận về

Để thư mục nhận được vào `do-nhom/bo-1`, rồi chạy trong `do-nhom`:

1. `python do_nhom.py kiem bo-1`: chỉ ra dòng nào trong đáp án cần sửa. Gửi lại cho người viết sửa, đừng tự sửa.
2. `python do_nhom.py khoa bo-1`, rồi commit. Từ đây không sửa mã, đáp án hay hồ sơ.
3. `python do_nhom.py chay bo-1`: chạy cả bản khóa và bản đang dùng, khoảng 1 phút một hồ sơ. Bị ngắt giữa chừng thì chạy lại lệnh này.
4. Kết quả ở `bo-1/ket-qua/ket-qua.md`. Ghi đúng con số ra, kể cả khi thấp.
