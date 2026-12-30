-- Phiếu giám khảo tự nộp trên màn hình. Chỉ thêm: nộp lại trước khi gộp thì phiếu sau thay phiếu trước.
-- quan_he = 1 là lời khai về người và đội, nên theo hồ sơ qua mọi phiên bản, kể cả khi người đó đã được giao lại và chấm; điểm thì chỉ thuộc bộ tài liệu duyet_bo.
CREATE TABLE phieu_nop (
  id          TEXT PRIMARY KEY,
  ho_so       TEXT NOT NULL,
  phien_ban   INTEGER NOT NULL,
  duyet_bo    TEXT NOT NULL REFERENCES duyet_bo (id),
  khoa        TEXT NOT NULL,
  ten         TEXT NOT NULL,
  quan_he     INTEGER NOT NULL CHECK (quan_he IN (0, 1)),
  diem        TEXT NOT NULL,
  nhan_xet    TEXT NOT NULL,
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);
