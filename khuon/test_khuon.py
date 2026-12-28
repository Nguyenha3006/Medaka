import unittest

import khuon as K


def tang(*ma):
    return [K.doc(m) for m in ma]


def can_xem(kq, ten):
    return {(tt, qt["id"]) for tt, qt in kq[ten] if tt in ("người quyết", "hỏi lại")}


class ThuKhuon(unittest.TestCase):
    def test_nap_moi_khuon(self):
        for ma in ("hkust", "cuhk", "hk-agents"):
            K.nap(ma)

    def test_khach_hang_khong_duoc_noi_long(self):
        t = tang("nen", "itc-tsssu", "cuhk")
        next(q for q in t[2]["dieu_kien"] if q["id"] == "tran_tien")["gia_tri"] = 2000000
        with self.assertRaisesRegex(K.LoiKhuon, "nới lỏng"):
            K.gop(t)

    def test_khong_doi_duoc_nguyen_tac_khoa(self):
        t = tang("nen", "hk-agents")
        t[1]["cai_dat"]["tu_dong_loai"] = {"gia_tri": True, "nguon": "x"}
        with self.assertRaisesRegex(K.LoiKhuon, "đã khóa"):
            K.gop(t)

    def test_quy_tac_phai_co_nguon(self):
        t = tang("nen", "hk-agents")
        del t[1]["dieu_kien"][0]["nguon"]
        with self.assertRaisesRegex(K.LoiKhuon, "thiếu nguồn"):
            K.gop(t)

    def test_phan_bat_buoc_tang_con_them_duoc_khong_bo_duoc(self):
        con = {"id": "c", "ten": "c", "phan_bat_buoc": [{"id": "pain_points", "ten": "Pain", "nguon": "x", "cach_goi": ["Trăn trở"]}]}
        k = K.gop([*tang("nen", "hk-agents"), con])
        self.assertEqual(len(k["phan_bat_buoc"]), 4)
        self.assertTrue({"Trăn trở", "Vấn đề"} <= set(k["phan_bat_buoc"]["pain_points"]["cach_goi"]))
        del con["phan_bat_buoc"][0]["nguon"]
        with self.assertRaisesRegex(K.LoiKhuon, "thiếu nguồn"):
            K.gop([*tang("nen", "hk-agents"), con])

    def test_trong_so_phai_du_100(self):
        t = tang("nen", "hk-agents")
        t[1]["tieu_chi"][0]["diem"] = 29
        with self.assertRaisesRegex(K.LoiKhuon, "99"):
            K.gop(t)

    def test_cung_ho_so_khac_ket_qua(self):
        hs = K.doc("ho-so-gia-lap")
        ust, cu = K.xet(K.nap("hkust"), hs), K.xet(K.nap("cuhk"), hs)
        trung = ("người quyết", "phu_trach_duy_nhat")
        tuoi = ("người quyết", "tuoi_cong_ty")
        self.assertEqual(can_xem(ust, "Lumen"), {trung})
        self.assertEqual(can_xem(cu, "Lumen"), {trung, ("người quyết", "co_phan_tich_cuc")})
        self.assertEqual(can_xem(ust, "Tide"), set())
        self.assertEqual(can_xem(cu, "Tide"), {("hỏi lại", "trl_ky_thuat")})
        self.assertEqual(can_xem(ust, "Kelp"), set())
        self.assertEqual(can_xem(cu, "Kelp"), {("người quyết", "tran_tien")})
        self.assertEqual(can_xem(ust, "Reef"), {trung, tuoi})
        self.assertEqual(can_xem(cu, "Reef"), {trung, tuoi})

    def test_moc_thoi_gian(self):
        self.assertEqual(len(K.soat_moc(K.nap("hk-agents"))), 1)
        self.assertEqual(K.soat_moc(K.nap("cuhk")), [])


if __name__ == "__main__":
    unittest.main()
