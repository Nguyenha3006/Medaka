-- Bản AI viết nháp cho nhánh 4 và 6. Mỗi lần viết là một dòng, kể cả lần hỏng. Người duyệt ở bảng duyet_bo và thu_duyet.
CREATE TABLE nhap_ai (
  id          TEXT PRIMARY KEY,
  loai        TEXT NOT NULL CHECK (loai IN ('tom_tat', 'thu')),
  ho_so       TEXT NOT NULL,
  dua_tren    TEXT NOT NULL CHECK (length(dua_tren) = 64),  -- mã SHA-256 của đúng những gì AI đã đọc; dữ liệu đổi thì bản nháp hết dùng được
  mo_hinh     TEXT NOT NULL,
  ban_loi_dan TEXT NOT NULL,
  ket_qua     TEXT,
  loi         TEXT,
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL,
  CHECK ((ket_qua IS NULL) <> (loi IS NULL))
);
