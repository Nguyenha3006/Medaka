-- "3 hỏi 1": nhánh 3 thấy hai số lệch thì nhờ AI đọc lại đúng trang gốc, tối đa hai lượt. Chỉ thêm lời giải thích cạnh cảnh báo, không xóa cảnh báo.
CREATE TABLE hoi_lai (
  id          TEXT PRIMARY KEY,
  lan_chay    TEXT NOT NULL REFERENCES lan_chay (id),   -- lượt nhánh 3 đặt câu hỏi
  luot        INTEGER NOT NULL CHECK (luot IN (1, 2)),
  tra_loi     TEXT,                                     -- {mã bằng chứng: {noi_ve, cua_ai, luc, trich}}, chỉ gồm câu đã qua phần kiểm
  chua_ro     TEXT NOT NULL,                            -- {mã bằng chứng: lý do}, hỏi tiếp ở lượt 2 hoặc để người xem
  loi         TEXT,
  mo_hinh     TEXT NOT NULL,
  ban_loi_dan TEXT NOT NULL,
  luc         TEXT NOT NULL
);
-- Chữ AI đọc từ trang chỉ có ảnh. Tệp gốc và dòng "trang không có chữ" vẫn giữ nguyên, người phải so lại với ảnh.
CREATE TABLE chu_tu_anh (
  id      TEXT PRIMARY KEY,
  tep_id  TEXT NOT NULL REFERENCES tep (id),
  trang   INTEGER NOT NULL,
  dong    TEXT,
  loi     TEXT,
  mo_hinh TEXT NOT NULL,
  luc     TEXT NOT NULL,
  CHECK ((dong IS NULL) <> (loi IS NULL))
);
