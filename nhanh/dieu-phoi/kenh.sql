-- Mỗi lần nộp tới từ đâu: ai gửi, tệp gốc nào, tệp nào đã đổi định dạng, tệp nào máy bỏ qua và vì sao.
CREATE TABLE nguon_nop (
  id        TEXT PRIMARY KEY,
  ho_so     TEXT NOT NULL CHECK (length(trim(ho_so)) > 0),
  phien_ban INTEGER NOT NULL CHECK (phien_ban >= 1),
  kenh      TEXT NOT NULL CHECK (kenh IN ('man_hinh', 'n8n', 'hop_nhan')),
  chi_tiet  TEXT NOT NULL,
  luc       TEXT NOT NULL
);
