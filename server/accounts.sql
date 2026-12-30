-- Cột sai và cho_toi của tai_khoan không còn dùng, giữ lại để sổ cũ mở được. Số lần sai đếm ở ten_la.
CREATE TABLE IF NOT EXISTS tai_khoan (
  id TEXT PRIMARY KEY, dang_nhap TEXT NOT NULL UNIQUE, ten TEXT NOT NULL, khoa_ten TEXT NOT NULL UNIQUE,
  vai TEXT NOT NULL, giam_khao TEXT, mat_khau TEXT NOT NULL,
  phai_doi INTEGER NOT NULL DEFAULT 0, ma_het TEXT, nghi INTEGER NOT NULL DEFAULT 0,
  sai INTEGER NOT NULL DEFAULT 0, cho_toi TEXT, luc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS phien (
  bam TEXT PRIMARY KEY, tai_khoan TEXT NOT NULL REFERENCES tai_khoan(id), luc TEXT NOT NULL, cuoi TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS nhat_ky (
  id INTEGER PRIMARY KEY AUTOINCREMENT, luc TEXT NOT NULL, dang_nhap TEXT, viec TEXT NOT NULL, chi_tiet TEXT
);
-- Đếm số lần sai. dang_nhap là ô của tên người gõ vào (4 chữ số hex, xem _o_ten), nên nhiều nhất 65.536 dòng; máy quen thì là mã tài khoản.
CREATE TABLE IF NOT EXISTS ten_la (
  dang_nhap TEXT PRIMARY KEY, sai INTEGER NOT NULL DEFAULT 0, cho_toi TEXT, luc TEXT NOT NULL
);
-- Trình duyệt đã từng đăng nhập đúng bằng tài khoản này. Chỉ lưu dấu băm của mã trong bánh quy.
CREATE TABLE IF NOT EXISTS may_quen (
  bam TEXT NOT NULL, tai_khoan TEXT NOT NULL REFERENCES tai_khoan(id), luc TEXT NOT NULL, PRIMARY KEY (bam, tai_khoan)
);
CREATE TRIGGER IF NOT EXISTS nhat_ky_khong_de BEFORE INSERT ON nhat_ky WHEN EXISTS (SELECT 1 FROM nhat_ky WHERE id = NEW.id) BEGIN SELECT RAISE(ABORT, 'nhật ký chỉ ghi thêm'); END;
CREATE TRIGGER IF NOT EXISTS nhat_ky_khong_sua BEFORE UPDATE ON nhat_ky BEGIN SELECT RAISE(ABORT, 'nhật ký chỉ ghi thêm'); END;
CREATE TRIGGER IF NOT EXISTS nhat_ky_khong_xoa BEFORE DELETE ON nhat_ky BEGIN SELECT RAISE(ABORT, 'nhật ký chỉ ghi thêm'); END;
