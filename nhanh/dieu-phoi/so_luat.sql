-- Ban tổ chức duyệt bộ luật trước khi mở vòng. Giữ nguyên bản đã duyệt để biết vòng này chạy theo luật nào.
CREATE TABLE duyet_luat (
  id       TEXT PRIMARY KEY,
  khuon    TEXT NOT NULL,
  bam      TEXT NOT NULL CHECK (length(bam) = 64),     -- mã SHA-256 của mọi luật và mức vận hành
  noi_dung TEXT NOT NULL,
  nguoi    TEXT NOT NULL CHECK (length(trim(nguoi)) > 0),
  luc      TEXT NOT NULL
);
