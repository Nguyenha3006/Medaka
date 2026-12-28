-- Báo cáo sau xét chọn. Mã riêng như B02-BC1 để không đè lên hồ sơ dự thi. Tệp nằm ở bảng tep như mọi hồ sơ, đi qua nhánh 1, 2, 3 rồi người xem lỗi.
CREATE TABLE bao_cao_du_an (
  ma       TEXT PRIMARY KEY,
  id       TEXT NOT NULL UNIQUE,
  du_an    TEXT NOT NULL,
  ky       TEXT NOT NULL CHECK (length(trim(ky)) > 0),
  luc      TEXT NOT NULL
);

-- Mỗi lần nộp một phiên bản. vai: {tên tệp: bang | bao_cao | chung_tu}, do mã xếp theo bảng theo dõi.
CREATE TABLE nop_bao_cao (
  id          TEXT PRIMARY KEY,
  ho_so       TEXT NOT NULL REFERENCES bao_cao_du_an (ma),
  phien_ban   INTEGER NOT NULL,
  vai         TEXT NOT NULL,
  ngay_xet    TEXT NOT NULL,
  du_lieu_thu INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);

-- Bảng theo dõi được tính từ báo cáo nào, sau quyết định nào của người xem lỗi.
CREATE TABLE nap_tu_bao_cao (
  nap        TEXT PRIMARY KEY REFERENCES nap_theo_doi (id),
  id         TEXT NOT NULL UNIQUE,
  quyet_dinh TEXT NOT NULL REFERENCES quyet_dinh (id),
  ho_so      TEXT NOT NULL,
  phien_ban  INTEGER NOT NULL
);

-- AI đọc phần chữ của báo cáo. Mỗi lần đọc một dòng, kể cả lần hỏng.
CREATE TABLE doc_bao_cao (
  id          TEXT PRIMARY KEY,
  nap         TEXT NOT NULL REFERENCES nap_theo_doi (id),
  mo_hinh     TEXT NOT NULL,
  ban_loi_dan TEXT NOT NULL,
  ket_qua     TEXT,
  loi         TEXT,
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL,
  CHECK ((ket_qua IS NULL) <> (loi IS NULL))
);
