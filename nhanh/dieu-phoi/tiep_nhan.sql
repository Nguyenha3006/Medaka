-- Mỗi bài nộp Medaka tự nhận: tới lúc nào, giờ đó lấy ở đâu, hạn nào được áp dụng, máy xếp vào nhóm nào và vì sao.
CREATE TABLE tiep_nhan (
  id       TEXT PRIMARY KEY,
  muc      TEXT NOT NULL,
  ten      TEXT NOT NULL,
  nguon    TEXT NOT NULL CHECK (nguon IN ('cong_nop', 'hop_thu', 'hop_nhan')),
  ho_so    TEXT,
  gui      TEXT,
  khoa     TEXT,
  luc_den  TEXT NOT NULL,
  gio_tu   TEXT NOT NULL CHECK (gio_tu IN ('may_medaka', 'may_chu_thu', 'trong_thu', 'nguoi_gui', 'tep')),
  loai_han TEXT NOT NULL CHECK (loai_han IN ('nop', 'bo_sung')),
  han      TEXT,
  tre_giay INTEGER,
  xep      TEXT NOT NULL CHECK (xep IN ('dung_han', 'tre_han', 'cho_nguoi')),
  vi_sao   TEXT,
  chi_tiet TEXT NOT NULL,
  luc      TEXT NOT NULL
);
-- Việc làm với bài nộp đó: máy đưa vào sổ hoặc báo hỏng, người nhận hoặc không nhận kèm lý do. Dòng cuối là tình trạng hiện tại.
CREATE TABLE tiep_nhan_viec (
  id         TEXT PRIMARY KEY,
  tiep_nhan  TEXT NOT NULL REFERENCES tiep_nhan(id),
  viec       TEXT NOT NULL CHECK (viec IN ('vao_so', 'hong', 'nhan', 'khong_nhan')),
  ho_so      TEXT,
  phien_ban  INTEGER,
  giu_tep_cu INTEGER NOT NULL DEFAULT 0 CHECK (giu_tep_cu IN (0, 1)),
  nguoi      TEXT,
  ly_do      TEXT,
  luc        TEXT NOT NULL,
  CHECK (viec NOT IN ('nhan', 'khong_nhan') OR (length(trim(nguoi)) > 0 AND length(trim(ly_do)) > 0)),
  CHECK (viec <> 'vao_so' OR (ho_so IS NOT NULL AND phien_ban >= 1))
);
