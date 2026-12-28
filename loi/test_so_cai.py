"""Kiểm sổ hồ sơ chung: chỉ thêm, phiên bản, nguồn, phân quyền ghi, quyết định. AI được đóng thế, không gọi mạng."""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import ai_doc
import nhanh
from doc_tep import doc_tep
from so_cai import HUONG, LoiSo, SoCai

MAU = Path(__file__).parents[1] / "mau" / "ho-so"
BANG = ("tep", "lan_chay", "bang_chung", "phat_hien", "nguon_phat_hien", "quyet_dinh")


def bo_tep(ma):
    return [(p.name, p.read_bytes(), doc_tep(p)) for p in sorted((MAU / ma).iterdir())]


def ai_a09(_loi_dan, noi_dung, _khuon):
    """AI đóng thế: chỉ đọc được câu 'The five of us' trong proposal.pdf."""
    cau = "The five of us met at a university club."
    trang = [t["trang_id"] for t in json.loads(noi_dung) if cau in t["noi_dung"]]
    return {"ket_qua": [{"truong": "so_thanh_vien", "gia_tri": "5", "trich_nguyen_van": cau, "trang_id": t} for t in trang]}


def ai_trong(*_):
    return {"ket_qua": []}


def ai_hong(*_):
    raise ai_doc.LoiAI("hết hạn mức")


class CoSo(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.so = SoCai(d.name)

    def sql(self, lenh, *t):
        c = sqlite3.connect(self.so.thu_muc / "so.db")
        try:
            c.execute("PRAGMA foreign_keys = ON")
            ra = c.execute(lenh, t).fetchall()
            c.commit()
            return ra
        finally:
            c.close()

    def chay(self, ma, goi=ai_trong, tep=None):
        pb, _ = self.so.nop(ma, tep or bo_tep(ma))
        nhanh.chay_1(self.so, ma, pb, goi=goi, mo_hinh="gia")
        nhanh.chay_2(self.so, ma, pb)
        nhanh.chay_3(self.so, ma, pb)
        return self.so.phieu(ma, pb)


class ChiThem(CoSo):
    def test_chan_sua_xoa_va_chen_de_o_moi_bang(self):
        self.chay("A02")
        self.so.quyet_dinh("A02", 1, "Lan", "dat", "ổn")
        for b in BANG:
            truoc = self.sql(f"SELECT * FROM {b}")
            cot = [r[1] for r in self.sql(f"PRAGMA table_info({b})")]
            self.assertTrue(truoc, b)
            for lenh in (f"UPDATE {b} SET {cot[-1]} = {cot[-1]}", f"UPDATE OR REPLACE {b} SET {cot[0]} = 'x'", f"DELETE FROM {b}",
                         f"INSERT OR REPLACE INTO {b} SELECT * FROM {b}",
                         f"INSERT OR REPLACE INTO {b} (rowid, {', '.join(cot)}) SELECT rowid, {', '.join(['id || 9' if c == 'id' else c for c in cot])} FROM {b}"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "sổ chỉ thêm", msg=lenh):
                    self.sql(lenh)
            self.assertEqual(self.sql(f"SELECT * FROM {b}"), truoc)

    def test_loi_giua_chung_thi_khong_ghi_gi(self):
        self.so.nop("A02", bo_tep("A02"))
        with mock.patch.object(nhanh, "lap_bang_chung", return_value=[{"chi_tieu": "x"}]), self.assertRaises(KeyError):
            nhanh.chay_1(self.so, "A02", 1, goi=ai_trong)
        self.assertEqual(self.sql("SELECT * FROM lan_chay"), [])


class PhienBan(CoSo):
    def test_nop_lai_giu_ban_cu(self):
        self.chay("A02")
        moi = [t for t in bo_tep("A02") if t[0] != "budget.xlsx"]
        self.assertEqual(self.so.nop("A02", moi), (2, True))
        cu, ban_2 = self.so.phieu("A02", 1), self.so.phieu("A02")
        self.assertIn("tong_sai", [p["loai"] for p in cu["phat_hien"]])
        self.assertEqual((ban_2["phien_ban"], ban_2["phat_hien"], ban_2["chua_chay"]), (2, [], [1, 2, 3]))
        for t in cu["tep"]:
            self.assertEqual(hashlib.sha256((self.so.thu_muc / "tep" / t["bam"]).read_bytes()).hexdigest(), t["bam"])

    def test_gui_trung_khong_tao_ban_moi_nhung_quay_ve_noi_dung_cu_thi_co(self):
        a, b = [("a.pdf", b"1", [])], [("a.pdf", b"2", [])]
        self.assertEqual([self.so.nop("X", t) for t in (a, a, b, a)], [(1, True), (1, False), (2, True), (3, True)])

    def test_nop_cung_luc_khong_trung_phien_ban(self):
        with ThreadPoolExecutor(8) as ex:
            ds = list(ex.map(lambda i: self.so.nop("X", [("a.pdf", bytes([i]), [])])[0], range(16)))
        self.assertEqual(sorted(ds), list(range(1, 17)))

    def test_tu_choi_bo_tep_sai(self):
        for ma, tep in (("X", []), (" ", [("a.pdf", b"1", [])]), ("X", [("a.pdf", b"1", []), ("a.pdf", b"2", [])])):
            with self.assertRaises(LoiSo):
                self.so.nop(ma, tep)


class LuotChay(CoSo):
    def test_luu_thoi_gian_mo_hinh_loi_dan_bo_luat(self):
        lan = self.chay("A02")["lan_chay"]
        self.assertEqual([lan[n]["mo_hinh"] for n in "123"], ["gia", None, None])
        self.assertEqual([lan[n]["ban_loi_dan"] for n in "123"], [nhanh.ban_loi_dan(), None, None])
        for x in lan.values():
            self.assertLessEqual(x["bat_dau"], x["ket_thuc"])
            self.assertEqual((x["khuon"], x["ban_bo_luat"]), ("hk-agents", nhanh.ban_bo_luat("hk-agents")))

    def test_doi_loi_dan_hay_bo_luat_thi_doi_phien_ban(self):
        cu = nhanh.ban_loi_dan(), nhanh.ban_bo_luat("hk-agents")
        doc = nhanh.khuon.doc
        with mock.patch.object(nhanh, "LOI_DAN", "khác"), mock.patch.object(nhanh.khuon, "doc", lambda m: {**doc(m), **({"them": 1} if m == "nen" else {})}):
            self.assertTrue(all(a != b for a, b in zip(cu, (nhanh.ban_loi_dan(), nhanh.ban_bo_luat("hk-agents")))))

    def test_ho_so_sach_khac_ho_so_chua_kiem(self):
        self.so.nop("A05", bo_tep("A05"))
        self.assertEqual(self.so.phieu("A05")["chua_chay"], [1, 2, 3])
        p = self.chay("A05")
        self.assertEqual(([x["loai"] for x in p["phat_hien"]], p["chua_chay"]), (["dieu_kien"], []))   # chỉ hỏi số thành viên

    def test_ai_hong_van_soat_bang_luat_va_ghi_ly_do(self):
        p = self.chay("A02", ai_hong)
        self.assertIn("hết hạn mức", p["lan_chay"]["1"]["loi"])
        self.assertIn(("mau_thuan", "so_thanh_vien"), [(x["loai"], x["chi_tieu"]) for x in p["phat_hien"]])

    def test_ai_hong_lan_sau_khong_che_lan_doc_tot(self):
        tot = self.chay("A09", ai_a09)["lan_chay"]["1"]["id"]
        nhanh.chay_1(self.so, "A09", 1, goi=ai_hong, mo_hinh="gia")
        self.assertEqual(self.so.phieu("A09")["lan_chay"]["1"]["id"], tot)

    def test_bang_chung_moi_thi_nhanh_2_3_can_chay_lai(self):
        self.chay("A09")
        nhanh.chay_1(self.so, "A09", 1, goi=ai_a09, mo_hinh="gia")
        self.assertEqual(self.so.phieu("A09")["can_chay_lai"], [2, 3])


class Nguon(CoSo):
    def test_moi_phat_hien_tro_ve_bang_chung_that(self):
        tat = {ma: self.chay(ma, ai_a09) for ma in ("A02", "A03", "A04", "A07", "A09", "A10")}
        dong = {(ma, t["ten"]): t for ma in tat for t in tat[ma]["tep"]}
        for ma, p in tat.items():
            self.assertTrue(p["phat_hien"])
            for x in p["phat_hien"]:
                self.assertTrue(x["nguon"], (ma, x))
                for n in x["nguon"]:
                    if n["trang_thai"] != "khong_thay":
                        self.assertIn((n["ho_so"], n["tep"]), dong)
                        cac = [d["chu"] for d in self.so.dong(n["ho_so"], 1) if (d["tep"], d["vi_tri"]) == (n["tep"], n["vi_tri"])]
                        self.assertIn(" ".join(n["trich"].split()), " ".join(" ".join(cac).split()))

    def test_mau_thuan_giua_hai_tep(self):
        p = next(x for x in self.chay("A09", ai_a09)["phat_hien"] if x["chi_tieu"] == "so_thanh_vien")
        self.assertEqual(p["noi_dung"], "ghi 5 người, danh sách có 3 tên")
        self.assertEqual([(n["tep"], n["trang"]) for n in p["nguon"]], [("proposal.pdf", 2)] + [("deck.pptx", 2)] * 3)
        self.assertEqual(p["nguon"][0]["trich"], "The five of us met at a university club.")

    def test_tien_ghi_kem_don_vi_va_doc_ra_so(self):
        self.chay("A07")
        bc = [m for m in self.so.doc_bang_chung("A07", 1)[1] if m["chi_tieu"] == "total_budget" and m["trich"]]
        self.assertEqual({(m["gia_tri_goc"], m["gia_tri"]) for m in bc}, {("HKD 200000", 200000), ("HKD 250000", 250000)})

    def test_thieu_thi_tro_ve_dong_khong_thay(self):
        ph = {(x["loai"], x["chi_tieu"]): x for x in self.chay("A10")["phat_hien"] + self.chay("A07")["phat_hien"]}
        for khoa in (("dieu_kien", "de_an_ppt"), ("thieu", "expected_outcomes")):
            self.assertEqual([n["trang_thai"] for n in ph[khoa]["nguon"]], ["khong_thay"])

    def test_phat_hien_khong_nguon_bi_tu_choi(self):
        p = self.chay("A02")
        with self.assertRaisesRegex(LoiSo, "không có bằng chứng"):
            self.so.ghi_lan_chay(3, "A02", 1, "t", "k", "b", doc_tu=p["lan_chay"]["1"]["id"], phat_hien=[{"loai": "tong_sai", "chi_tieu": "x", "noi_dung": "y", "nguon": []}])

    def test_email_trung_giua_hai_lan_nop_rieng(self):
        self.chay("A02")
        ph = [x for x in self.chay("A10")["phat_hien"] if x["loai"] == "trung_ho_so"]
        self.assertEqual([[n["ho_so"] for n in x["nguon"]] for x in ph], [["A10", "A02"]])
        gui = json.dumps(nhanh.cho_thu(self.so.phieu("A10")["phat_hien"]))
        self.assertNotIn("A02", gui)
        self.assertNotIn("@", gui)

    def test_email_trung_gan_co_ca_doi_nop_truoc_va_giu_phat_hien_cu(self):
        cu = self.chay("A02")
        self.so.quyet_dinh("A02", 1, "Lan", "dat", "ổn")
        self.assertFalse(self.so.phieu("A02")["kiem_lai_sau_quyet_dinh"])
        truoc = self.sql("SELECT * FROM phat_hien"), self.sql("SELECT * FROM lan_chay")
        self.chay("A10")
        moi = self.so.phieu("A02")
        self.assertEqual([x["noi_dung"] for x in moi["phat_hien"] if x["loai"] == "trung_ho_so"], ["trùng email liên hệ với A10"])
        self.assertEqual({x["loai"] for x in cu["phat_hien"]} | {"trung_ho_so"}, {x["loai"] for x in moi["phat_hien"]})
        self.assertTrue(moi["kiem_lai_sau_quyet_dinh"])
        self.assertTrue(set(truoc[0]) <= set(self.sql("SELECT * FROM phat_hien")) and set(truoc[1]) <= set(self.sql("SELECT * FROM lan_chay")))

    def test_khong_kiem_lai_doi_khac_khi_khong_co_gi_moi(self):
        self.chay("A02")
        self.assertEqual(nhanh.chay_1(self.so, "A10", self.so.nop("A10", bo_tep("A10"))[0], goi=ai_trong)["loi"], None)
        self.assertEqual([nhanh.chay_3(self.so, "A10", 1)["kiem_lai_doi_khac"] for _ in range(2)], [["A02"], []])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lan_chay WHERE ho_so = 'A02' AND nhanh = 3"), [(2,)])

    def test_sua_email_o_ban_moi_thi_doi_kia_het_co(self):
        self.chay("A02")
        self.chay("A10")
        self.chay("A10", tep=[("proposal.pdf", b"moi", [{"tep": "proposal.pdf", "vi_tri": "trang 1", "chu": "Contact: moi@example.com", "co": None}])])
        self.assertNotIn("trung_ho_so", [x["loai"] for x in self.so.phieu("A02")["phat_hien"]])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM phat_hien WHERE loai = 'trung_ho_so'"), [(2,)])

    def test_hai_phien_ban_cua_mot_doi_khong_bi_bao_trung(self):
        self.chay("A02")
        p = self.chay("A02", tep=bo_tep("A02")[1:])
        self.assertEqual(p["phien_ban"], 2)
        self.assertNotIn("trung_ho_so", [x["loai"] for x in p["phat_hien"]])


class PhanQuyen(CoSo):
    def test_nhanh_ghi_sai_phan_bi_co_so_du_lieu_chan(self):
        p = self.chay("A02")
        bc = self.so.doc_bang_chung("A02", 1)[1]
        cu, ten = p["lan_chay"]["1"]["id"], lambda loai: [{"loai": loai, "chi_tieu": "x", "noi_dung": "y", "nguon": bc[:1]}]
        sai = [(2, {"bang_chung": bc[:1]}), (3, {"bang_chung": bc[:1]}), (1, {"phat_hien": ten("tong_sai")}), (2, {"phat_hien": ten("tong_sai")}), (3, {"phat_hien": ten("dieu_kien")})]
        truoc = self.sql("SELECT COUNT(*) FROM lan_chay")
        for n, ghi in sai:
            with self.assertRaises(sqlite3.IntegrityError, msg=(n, ghi)):
                self.so.ghi_lan_chay(n, "A02", 1, "t", "k", "b", doc_tu=None if n == 1 else cu, **ghi)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lan_chay"), truoc)

    def test_gan_nham_luot_chay_cua_nhanh_khac_cung_bi_chan(self):
        lan_2 = self.chay("A02")["lan_chay"]["2"]["id"]
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT INTO bang_chung (id, lan_chay, nhanh, truong, trich_that, trang_thai, cach_doc) VALUES ('z', ?, 1, 'x', 0, 'khong_thay', 'luật')", lan_2)


class QuyetDinh(CoSo):
    def test_luu_du_va_doi_y_thi_them_dong(self):
        self.chay("A02")
        self.so.quyet_dinh("A02", 1, "Lan", "yeu_cau_bo_sung", "Tổng ngân sách sai")
        self.so.quyet_dinh("A02", 1, "Minh", "dat", "Đội đã giải thích")
        q = self.so.phieu("A02")["quyet_dinh"]
        self.assertEqual([(x["nguoi"], x["huong"], x["ly_do"]) for x in q], [("Lan", "yeu_cau_bo_sung", "Tổng ngân sách sai"), ("Minh", "dat", "Đội đã giải thích")])
        self.assertTrue(all(x["luc"] for x in q))

    def test_bat_buoc_ly_do_nguoi_va_mot_trong_4_huong(self):
        self.chay("A02")
        self.assertEqual(len(HUONG), 4)
        for nguoi, huong, ly_do in (("Lan", "dat", " \n"), ("", "dat", "ổn"), ("Lan", "loai", "ổn"), ("Lan", "dat", None)):
            with self.assertRaises(LoiSo):
                self.so.quyet_dinh("A02", 1, nguoi, huong, ly_do)
        for nguoi, huong, ly_do in (("Lan", "dat", "  "), ("Lan", "dat", None), ("Lan", "loai", "ổn")):   # ghi thẳng, bỏ qua mã Python
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql("INSERT INTO quyet_dinh VALUES ('z', 'A02', 1, ?, 't', ?, ?)", nguoi, huong, ly_do)

    def test_khong_quyet_khi_chua_kiem_xong_hoac_da_co_ban_moi(self):
        self.so.nop("A02", bo_tep("A02"))
        with self.assertRaisesRegex(LoiSo, "chưa kiểm xong"):
            self.so.quyet_dinh("A02", 1, "Lan", "dat", "ổn")
        self.chay("A02")
        self.so.nop("A02", bo_tep("A02")[1:])
        with self.assertRaisesRegex(LoiSo, "phiên bản 2"):
            self.so.quyet_dinh("A02", 1, "Lan", "dat", "ổn")


if __name__ == "__main__":
    unittest.main()
