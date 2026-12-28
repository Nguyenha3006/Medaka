-- Nhánh 5. Điểm gốc giữ nguyên như trong bảng, chỉ thêm. Nạp bảng mới thì bảng mới là bản hiện hành.
CREATE TABLE bang_cham (
  id           TEXT PRIMARY KEY,
  ten          TEXT NOT NULL,
  bam          TEXT NOT NULL,                                        -- tệp gốc nằm ở tep/<bam>
  du_lieu_thu  INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),       -- 1: điểm giả lập
  nguoi        TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc          TEXT NOT NULL
);

CREATE TABLE phieu_cham (
  id        TEXT PRIMARY KEY,
  bang_cham TEXT NOT NULL REFERENCES bang_cham (id),
  duyet_bo  TEXT NOT NULL REFERENCES duyet_bo (id),                  -- bộ tài liệu đã duyệt mà giám khảo nhận
  ho_so     TEXT NOT NULL,
  dong      INTEGER NOT NULL,
  giam_khao TEXT NOT NULL,
  quan_he   INTEGER NOT NULL CHECK (quan_he IN (0, 1)),
  diem      TEXT NOT NULL,
  nhan_xet  TEXT NOT NULL,
  tong_ghi  TEXT
);

-- Kết quả gộp do mã tính. Có lỗi thì ket_qua trống.
CREATE TABLE lan_gop (
  id        TEXT PRIMARY KEY,
  bang_cham TEXT NOT NULL REFERENCES bang_cham (id),
  ho_so     TEXT NOT NULL,
  duyet_bo  TEXT NOT NULL REFERENCES duyet_bo (id),
  ket_qua   TEXT,
  loi       TEXT NOT NULL,
  cau_hinh  TEXT NOT NULL,
  luc       TEXT NOT NULL,
  CHECK ((ket_qua IS NULL) = (loi <> '[]'))
);
