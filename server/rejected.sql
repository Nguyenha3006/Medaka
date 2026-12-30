-- Mỗi lần người bấm một việc mà Medaka từ chối vì chưa đủ điều kiện, như chọn dự án khi hồ sơ còn chưa kiểm. Chỉ thêm, không sửa, không xóa.
CREATE TABLE bi_tu_choi (
  id     TEXT PRIMARY KEY,
  ho_so  TEXT,
  duong  TEXT NOT NULL,                    -- việc nào, ghi bằng đường dẫn của máy chủ
  muon   TEXT,                             -- lựa chọn đã gửi lên, như "duoc_chon"
  nguoi  TEXT,
  ly_do  TEXT NOT NULL,                    -- câu Medaka trả lời
  luc    TEXT NOT NULL
);
