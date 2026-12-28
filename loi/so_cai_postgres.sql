-- PostgreSQL: sổ chỉ thêm. CHƯA CHẠY THỬ trên PostgreSQL thật.
-- ON CONFLICT DO UPDATE cũng bị trigger UPDATE chặn. Tài khoản của API không nên là chủ bảng, để không tự gỡ được trigger.
CREATE FUNCTION chi_them() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'sổ chỉ thêm: không được sửa hay xóa'; END $$;
CREATE TRIGGER tep_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON tep FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
CREATE TRIGGER lan_chay_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON lan_chay FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
CREATE TRIGGER bang_chung_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON bang_chung FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
CREATE TRIGGER phat_hien_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON phat_hien FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
CREATE TRIGGER nguon_phat_hien_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON nguon_phat_hien FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
CREATE TRIGGER quyet_dinh_chi_them BEFORE UPDATE OR DELETE OR TRUNCATE ON quyet_dinh FOR EACH STATEMENT EXECUTE FUNCTION chi_them();
