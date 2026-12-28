-- Nhánh 6. Quyết định của hội đồng do người ghi; nhánh 6 chỉ chạy khi đã có dòng ở đây.
CREATE TABLE hoi_dong (
  id              TEXT PRIMARY KEY,
  ho_so           TEXT NOT NULL,
  phien_ban       INTEGER NOT NULL,
  ket_qua         TEXT NOT NULL CHECK (ket_qua IN ('duoc_chon', 'khong_duoc_chon', 'khong_dat', 'qua_han')),
  can_cu          TEXT NOT NULL,                                     -- mã lan_gop, hoặc quyet_dinh nếu hồ sơ dừng trước vòng chấm
  nguoi           TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  ly_do           TEXT NOT NULL CHECK (length(trim(ly_do)) > 0),     -- nội bộ, không vào thư
  phan_hoi        TEXT,                                              -- phần viết cho đội
  nguoi_phu_trach TEXT NOT NULL CHECK (length(trim(nguoi_phu_trach)) > 0),
  du_lieu_thu     INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),    -- 1: quyết định giả lập
  luc             TEXT NOT NULL
);

-- Thư người đã duyệt. Medaka không gửi, nên không có cột "đã gửi".
CREATE TABLE thu_duyet (
  id       TEXT PRIMARY KEY,
  hoi_dong TEXT NOT NULL REFERENCES hoi_dong (id),
  thu_may  TEXT NOT NULL,
  thu      TEXT NOT NULL CHECK (length(trim(thu)) > 0),
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL
);

-- Việc cần làm. Đổi người, đổi hạn hoặc làm xong thì thêm dòng; dòng cuối của mỗi ma_viec là hiện hành.
CREATE TABLE viec (
  id              TEXT PRIMARY KEY,
  hoi_dong        TEXT NOT NULL REFERENCES hoi_dong (id),
  ma_viec         TEXT NOT NULL,
  noi_dung        TEXT NOT NULL,
  nguoi_phu_trach TEXT NOT NULL CHECK (length(trim(nguoi_phu_trach)) > 0),
  han             TEXT NOT NULL,
  xong            INTEGER NOT NULL CHECK (xong IN (0, 1)),
  nguoi           TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc             TEXT NOT NULL
);
