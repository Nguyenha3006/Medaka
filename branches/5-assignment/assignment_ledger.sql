-- Danh sách giám khảo của vòng. Sửa thông tin thì thêm dòng; dòng cuối của mỗi khoa là hiện hành.
CREATE TABLE giam_khao (
  id          TEXT PRIMARY KEY,
  khoa        TEXT NOT NULL,                                        -- tên viết thường, để nhận ra cùng một người
  ten         TEXT NOT NULL CHECK (length(trim(ten)) > 0),
  don_vi      TEXT NOT NULL,
  email       TEXT NOT NULL,
  chuyen_mon  TEXT NOT NULL,
  khai_bao    TEXT NOT NULL,                                        -- giám khảo tự khai có quan hệ với đội nào
  nghi        INTEGER NOT NULL CHECK (nghi IN (0, 1)),
  du_lieu_thu INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);

-- Ai chấm hồ sơ nào, do người giao. giao: [{khoa, ten, lien_quan: [...], ly_do}], kèm kết quả kiểm tra lợi ích lúc giao.
CREATE TABLE phan_cong (
  id        TEXT PRIMARY KEY,
  ho_so     TEXT NOT NULL,
  phien_ban INTEGER NOT NULL,
  duyet_bo  TEXT NOT NULL REFERENCES duyet_bo (id),                 -- bộ tài liệu đã duyệt mà các giám khảo này nhận
  giao      TEXT NOT NULL,
  nguoi     TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc       TEXT NOT NULL
);
