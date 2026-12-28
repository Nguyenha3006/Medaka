-- Nhánh 7. Lịch báo cáo gắn với từng đợt tiền. Mỗi lần duyệt lại lịch là một dòng mới; dòng cuối là lịch hiện hành.
CREATE TABLE lich_tien (
  id       TEXT PRIMARY KEY,
  ho_so    TEXT NOT NULL,
  hoi_dong TEXT NOT NULL REFERENCES hoi_dong (id),                  -- quyết định "Được chọn" lúc lập lịch
  lich     TEXT NOT NULL,                                           -- {bat_dau, tien_te, tong, dot: [...], ky: [...]}
  ly_do    TEXT,                                                    -- vì sao đổi lịch; lần đầu thì trống
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL
);

-- Người ghi quyết định của mình về từng đợt tiền. Medaka không tự thêm dòng nào vào đây và không chuyển tiền.
CREATE TABLE quyet_dot (
  id       TEXT PRIMARY KEY,
  ho_so    TEXT NOT NULL,
  lich     TEXT NOT NULL REFERENCES lich_tien (id),
  dot      TEXT NOT NULL,
  viec     TEXT NOT NULL CHECK (viec IN ('duyet', 'giu', 'da_chuyen', 'rut')),
  tien     REAL NOT NULL,
  ngay     TEXT,                                                    -- ngày chuyển, chỉ có ở 'da_chuyen'
  chung_tu TEXT,
  ly_do    TEXT,
  thieu    TEXT NOT NULL,                                           -- các báo cáo chưa nhận xong vào lúc quyết
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL,
  CHECK (viec NOT IN ('giu', 'rut') OR length(trim(ly_do)) > 0),
  CHECK (viec <> 'duyet' OR thieu = '[]' OR length(trim(ly_do)) > 0),
  CHECK ((viec = 'da_chuyen') = (ngay IS NOT NULL))
);

-- Thư nhắc người đã duyệt. Medaka không gửi, nên không có cột "đã gửi".
CREATE TABLE thu_nhac (
  id      TEXT PRIMARY KEY,
  ho_so   TEXT NOT NULL,
  lich    TEXT NOT NULL REFERENCES lich_tien (id),
  ky      TEXT NOT NULL,
  thu_may TEXT NOT NULL,
  thu     TEXT NOT NULL CHECK (length(trim(thu)) > 0),
  nguoi   TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc     TEXT NOT NULL
);
