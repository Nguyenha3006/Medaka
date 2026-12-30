-- Nhánh 7. Các bảng ở đây chỉ ghi bảng theo dõi, chứng từ và cảnh báo, không có quyết định chi tiền nào. Lịch và từng lần người duyệt chi nằm ở schedule_ledger.sql.
CREATE TABLE nap_theo_doi (
  id          TEXT PRIMARY KEY,
  hoi_dong    TEXT NOT NULL REFERENCES hoi_dong (id),               -- quyết định "Được chọn" của hội đồng
  ten         TEXT NOT NULL,
  bam         TEXT NOT NULL,
  ngay_xet    TEXT NOT NULL,
  du_lieu_thu INTEGER NOT NULL CHECK (du_lieu_thu IN (0, 1)),
  ket_qua     TEXT NOT NULL,
  cau_hinh    TEXT NOT NULL,
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);

CREATE TABLE chung_tu (
  id       TEXT PRIMARY KEY,
  hoi_dong TEXT NOT NULL REFERENCES hoi_dong (id),
  ten      TEXT NOT NULL,
  bam      TEXT NOT NULL,
  nguoi    TEXT NOT NULL,
  luc      TEXT NOT NULL
);
