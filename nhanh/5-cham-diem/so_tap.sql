-- Lớp tập chấm. Bài mẫu là một hồ sơ KHÔNG nằm trong vòng đang xét, điểm chuẩn do người phụ trách đặt. Bảng này tách khỏi bảng tep nên bài mẫu không bao giờ lẫn vào hồ sơ dự thi.
CREATE TABLE tap_bai (
  id          TEXT PRIMARY KEY,
  ten         TEXT NOT NULL CHECK (length(trim(ten)) > 0),
  tep         TEXT NOT NULL,                                        -- [{ten, bam, tieng}], chỉ nhận PDF
  khuon       TEXT NOT NULL,
  tieu_chi    TEXT NOT NULL,                                        -- [[tên, điểm tối đa]] lúc đặt chuẩn
  chuan       TEXT NOT NULL,                                        -- [{diem, ly_do, nguon: [{tep, trang, trich}]}]
  du_lieu_thu INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);

-- Có bắt tập xong mới nhận điểm thật không. Dòng cuối của mỗi bài là hiện hành.
CREATE TABLE tap_cai (
  id       TEXT PRIMARY KEY,
  bai      TEXT NOT NULL REFERENCES tap_bai (id),
  bat_buoc INTEGER NOT NULL CHECK (bat_buoc IN (0, 1)),
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL
);

-- Mỗi giám khảo chấm một bài đúng một lần, vì chấm xong là đã thấy điểm chuẩn.
CREATE TABLE tap_lam (
  id      TEXT PRIMARY KEY,
  bai     TEXT NOT NULL REFERENCES tap_bai (id),
  khoa    TEXT NOT NULL,
  ten     TEXT NOT NULL,
  diem    TEXT NOT NULL,
  ghi_chu TEXT NOT NULL,
  nguoi   TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc     TEXT NOT NULL,
  UNIQUE (bai, khoa)
);

-- Giám khảo xác nhận đã đọc chỗ lệch. y_kien: chỗ giám khảo không đồng ý với chuẩn, để người phụ trách xem lại.
CREATE TABLE tap_xem (
  id     TEXT PRIMARY KEY,
  lam    TEXT NOT NULL UNIQUE REFERENCES tap_lam (id),
  y_kien TEXT NOT NULL,
  nguoi  TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc    TEXT NOT NULL
);
