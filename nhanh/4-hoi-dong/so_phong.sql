-- Câu giám khảo hỏi trong phòng hồ sơ và câu trả lời. Mỗi lần hỏi là một dòng, kể cả lần AI hỏng.
CREATE TABLE hoi_phong (
  id        TEXT PRIMARY KEY,
  ho_so     TEXT NOT NULL,
  phien_ban INTEGER NOT NULL,
  cau_hoi   TEXT NOT NULL CHECK (length(trim(cau_hoi)) > 0),
  tra_loi   TEXT NOT NULL,          -- {loai, cau, muc, dong, bo, ...}, mỗi câu kèm tệp, trang và câu trích
  mo_hinh   TEXT,                   -- NULL là không gọi AI
  loi       TEXT,                   -- AI hỏng vì sao; lúc đó câu trả lời là phần máy tự tìm trong hồ sơ
  nguoi     TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc       TEXT NOT NULL
);
