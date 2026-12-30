-- Người duyệt bộ tài liệu trước khi chuyển cho giám khảo. Giữ nguyên bản đã duyệt để giám khảo nhận đúng bản đó.
CREATE TABLE duyet_bo (
  id          TEXT PRIMARY KEY,
  quyet_dinh  TEXT NOT NULL REFERENCES quyet_dinh (id),   -- quyết định "Đạt" mà bộ này dựa vào
  bam         TEXT NOT NULL CHECK (length(bam) = 64),     -- mã SHA-256 của cả hai bản
  ban_1_trang TEXT NOT NULL,
  bo_tai_lieu TEXT NOT NULL,
  nguoi       TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc         TEXT NOT NULL
);
