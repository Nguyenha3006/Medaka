-- Sổ hồ sơ chung. Chỉ dùng cú pháp chạy được trên cả SQLite và PostgreSQL.
-- Phần chặn sửa, xóa viết riêng: so_cai_sqlite.sql và so_cai_postgres.sql.
-- Mã id do so_cai.py sinh, tăng dần theo thời gian. Thời gian là UTC, dạng ISO 8601.

-- Một phiên bản hồ sơ là toàn bộ các dòng có cùng (ho_so, phien_ban).
CREATE TABLE tep (
  id         TEXT PRIMARY KEY,
  ho_so      TEXT NOT NULL CHECK (length(trim(ho_so)) > 0),
  phien_ban  INTEGER NOT NULL CHECK (phien_ban >= 1),
  ten        TEXT NOT NULL,
  bam        TEXT NOT NULL,              -- SHA-256, cũng là tên tệp gốc trong kho tệp
  dong       TEXT NOT NULL,              -- JSON: các dòng chữ đã tách
  luc        TEXT NOT NULL,
  UNIQUE (ho_so, phien_ban, ten)
);

CREATE TABLE lan_chay (
  id          TEXT PRIMARY KEY,
  ho_so       TEXT NOT NULL,
  phien_ban   INTEGER NOT NULL,
  nhanh       INTEGER NOT NULL CHECK (nhanh IN (1, 2, 3)),
  doc_tu      TEXT REFERENCES lan_chay (id),   -- lượt nhánh 1 mà nhánh 2, 3 đã đọc
  bat_dau     TEXT NOT NULL,
  ket_thuc    TEXT NOT NULL,
  mo_hinh     TEXT,                            -- NULL: lượt này không dùng AI
  ban_loi_dan TEXT,
  khuon       TEXT NOT NULL,
  ban_bo_luat TEXT NOT NULL,
  loi         TEXT,                            -- NULL: chạy trọn vẹn
  UNIQUE (id, nhanh),
  CHECK ((nhanh = 1) = (doc_tu IS NULL)),
  CHECK ((mo_hinh IS NULL) = (ban_loi_dan IS NULL))
);

-- Chỉ nhánh 1 ghi được: khóa ngoại (lan_chay, nhanh) buộc lượt chạy phải là của nhánh 1.
CREATE TABLE bang_chung (
  id         TEXT PRIMARY KEY,
  lan_chay   TEXT NOT NULL,
  nhanh      INTEGER NOT NULL CHECK (nhanh = 1),
  tep_id     TEXT REFERENCES tep (id),
  truong     TEXT NOT NULL,
  gia_tri    TEXT,
  trang      INTEGER,                    -- NULL với bảng tính; khi đó xem vi_tri
  vi_tri     TEXT,
  trich      TEXT,
  trich_that INTEGER NOT NULL CHECK (trich_that IN (0, 1)),
  trang_thai TEXT NOT NULL CHECK (trang_thai IN ('khop', 'can_nguoi_xem', 'khong_thay')),
  thoi_diem  TEXT,
  loai       TEXT,                       -- thực tế hoặc kế hoạch
  cach_doc   TEXT NOT NULL,
  FOREIGN KEY (lan_chay, nhanh) REFERENCES lan_chay (id, nhanh),
  CHECK (trang_thai <> 'khop' OR (tep_id IS NOT NULL AND trich IS NOT NULL AND trich_that = 1)),
  CHECK (trang_thai <> 'khong_thay' OR (gia_tri IS NULL AND trich IS NULL AND trich_that = 0))
);

-- Nhánh 2 ghi điều kiện và phần thiếu, nhánh 3 ghi lỗi. Không nhánh nào ghi thay nhánh khác.
CREATE TABLE phat_hien (
  id       TEXT PRIMARY KEY,
  lan_chay TEXT NOT NULL,
  nhanh    INTEGER NOT NULL,
  loai     TEXT NOT NULL,
  chi_tieu TEXT NOT NULL,
  noi_dung TEXT NOT NULL,
  quy_tac  TEXT,
  FOREIGN KEY (lan_chay, nhanh) REFERENCES lan_chay (id, nhanh),
  CHECK ((nhanh = 2 AND loai IN ('dieu_kien', 'thieu'))
      OR (nhanh = 3 AND loai IN ('mau_thuan', 'can_hoi', 'doc_lech', 'tong_sai', 'trung_dong', 'trung_ho_so', 'chu_an', 'khong_doc_duoc')))
);

CREATE TABLE nguon_phat_hien (
  phat_hien  TEXT NOT NULL REFERENCES phat_hien (id),
  bang_chung TEXT NOT NULL REFERENCES bang_chung (id),
  thu_tu     INTEGER NOT NULL,
  PRIMARY KEY (phat_hien, bang_chung)
);

CREATE TABLE quyet_dinh (
  id        TEXT PRIMARY KEY,
  ho_so     TEXT NOT NULL,
  phien_ban INTEGER NOT NULL,
  nguoi     TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc       TEXT NOT NULL,
  huong     TEXT NOT NULL CHECK (huong IN ('dat', 'yeu_cau_bo_sung', 'khong_dat_hoac_qua_han', 'bao_cao_sau_xet_chon')),
  ly_do     TEXT NOT NULL CHECK (length(trim(ly_do)) > 0)
);

CREATE INDEX lan_chay_ho_so ON lan_chay (ho_so, phien_ban, nhanh);
CREATE INDEX bang_chung_lan_chay ON bang_chung (lan_chay);
CREATE INDEX phat_hien_lan_chay ON phat_hien (lan_chay);
CREATE INDEX quyet_dinh_ho_so ON quyet_dinh (ho_so, phien_ban);
