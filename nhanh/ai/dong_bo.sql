-- Những dòng một lượt AI đọc thấy nhưng AI đọc lại không đồng ý, nên không vào sổ bằng chứng. Giữ ở đây để người xem lỗi vẫn thấy.
CREATE TABLE dong_bo (
  id       TEXT PRIMARY KEY,
  lan_chay TEXT NOT NULL REFERENCES lan_chay (id),
  truong   TEXT NOT NULL,
  gia_tri  TEXT NOT NULL,
  trich    TEXT NOT NULL,   -- như AI chép, email và điện thoại đã che
  tep      TEXT NOT NULL,
  trang    INTEGER NOT NULL,
  ly_do    TEXT NOT NULL
);
