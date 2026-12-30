-- Phần sổ của màn hình Người xem lỗi. Thêm vào sổ chung, không sửa bảng nào của các nhánh.

-- Đánh giá của người về một cảnh báo của máy. Đổi ý thì thêm dòng; dòng cuối là đánh giá hiện hành.
CREATE TABLE danh_gia (
  id         TEXT PRIMARY KEY,
  phat_hien  TEXT REFERENCES phat_hien (id),
  bang_chung TEXT REFERENCES bang_chung (id),   -- khi cảnh báo là một chỗ máy đọc chưa chắc
  ket_qua    TEXT NOT NULL CHECK (ket_qua IN ('dung_la_loi', 'hoi_doi', 'bao_nham', 'khong_cua_doi')),
  nguoi      TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc        TEXT NOT NULL,
  CHECK ((phat_hien IS NULL) <> (bang_chung IS NULL))
);

-- Với kết quả 'khong_cua_doi': người xem chỉ ra số nào không phải của đội, ví dụ số của đối thủ. Số đó không được dùng ở nhánh nào về sau.
-- 'bao_nham' thì khác: chỉ nói cảnh báo sai, không xác nhận số nào đúng.
CREATE TABLE so_khong_cua_doi (
  id         TEXT PRIMARY KEY,
  danh_gia   TEXT NOT NULL REFERENCES danh_gia (id),
  bang_chung TEXT NOT NULL REFERENCES bang_chung (id)
);

-- Lỗi máy bỏ sót, do người thêm. Tách khỏi phat_hien để không lẫn vào kết quả của máy.
CREATE TABLE loi_nguoi_them (
  id       TEXT PRIMARY KEY,
  tep_id   TEXT NOT NULL REFERENCES tep (id),
  trang    INTEGER NOT NULL CHECK (trang >= 1),
  noi_dung TEXT NOT NULL CHECK (length(trim(noi_dung)) > 0),
  xu_ly    TEXT NOT NULL CHECK (xu_ly IN ('dung_la_loi', 'hoi_doi')),
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL
);

CREATE TABLE rut_loi_them (
  loi   TEXT PRIMARY KEY REFERENCES loi_nguoi_them (id),
  id    TEXT NOT NULL UNIQUE,
  nguoi TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc   TEXT NOT NULL
);

-- Hoàn cảnh của từng quyết định. thu_may là bản máy soạn, thu_duyet là đúng bản người đã duyệt, có thể đã sửa tay. Chưa gửi đi đâu.
CREATE TABLE quyet_dinh_them (
  quyet_dinh    TEXT PRIMARY KEY REFERENCES quyet_dinh (id),
  vi_sao        TEXT CHECK (vi_sao IN ('qua_han', 'khong_dat')),
  so_canh_bao   INTEGER NOT NULL,
  so_chua_xem   INTEGER NOT NULL,
  so_con_loi    INTEGER NOT NULL,
  ly_do_cho_qua TEXT,
  thu_may       TEXT,
  thu_duyet     TEXT,
  CHECK ((thu_may IS NULL) = (thu_duyet IS NULL)),
  CHECK (thu_duyet IS NULL OR length(trim(thu_duyet)) > 0),
  CHECK (so_chua_xem = 0 OR (vi_sao IS NOT NULL AND vi_sao = 'qua_han'))
);
