-- SQLite: sổ chỉ thêm. INSERT OR REPLACE xóa dòng cũ mà không gọi trigger DELETE, nên phải chặn riêng ở INSERT.
-- Trigger *_rowid chặn cách chèn đè qua cột rowid ẩn của SQLite.
CREATE TRIGGER tep_update BEFORE UPDATE ON tep BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER tep_delete BEFORE DELETE ON tep BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER tep_de BEFORE INSERT ON tep WHEN EXISTS (SELECT 1 FROM tep WHERE id = NEW.id OR (ho_so = NEW.ho_so AND phien_ban = NEW.phien_ban AND ten = NEW.ten) OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
CREATE TRIGGER lan_chay_update BEFORE UPDATE ON lan_chay BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER lan_chay_delete BEFORE DELETE ON lan_chay BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER lan_chay_de BEFORE INSERT ON lan_chay WHEN EXISTS (SELECT 1 FROM lan_chay WHERE id = NEW.id OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
CREATE TRIGGER bang_chung_update BEFORE UPDATE ON bang_chung BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER bang_chung_delete BEFORE DELETE ON bang_chung BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER bang_chung_de BEFORE INSERT ON bang_chung WHEN EXISTS (SELECT 1 FROM bang_chung WHERE id = NEW.id OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
CREATE TRIGGER phat_hien_update BEFORE UPDATE ON phat_hien BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER phat_hien_delete BEFORE DELETE ON phat_hien BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER phat_hien_de BEFORE INSERT ON phat_hien WHEN EXISTS (SELECT 1 FROM phat_hien WHERE id = NEW.id OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
CREATE TRIGGER nguon_phat_hien_update BEFORE UPDATE ON nguon_phat_hien BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER nguon_phat_hien_delete BEFORE DELETE ON nguon_phat_hien BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER nguon_phat_hien_de BEFORE INSERT ON nguon_phat_hien WHEN EXISTS (SELECT 1 FROM nguon_phat_hien WHERE phat_hien = NEW.phat_hien AND bang_chung = NEW.bang_chung OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
CREATE TRIGGER quyet_dinh_update BEFORE UPDATE ON quyet_dinh BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER quyet_dinh_delete BEFORE DELETE ON quyet_dinh BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: không được sửa hay xóa'); END;
CREATE TRIGGER quyet_dinh_de BEFORE INSERT ON quyet_dinh WHEN EXISTS (SELECT 1 FROM quyet_dinh WHERE id = NEW.id OR rowid = NEW.rowid)
BEGIN SELECT RAISE(ABORT, 'sổ chỉ thêm: dòng này đã có'); END;
