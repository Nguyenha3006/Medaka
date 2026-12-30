"""Chạy: python -m unittest test_recheck. Nhánh 3 hỏi lại nhánh 1, đọc trang ảnh, đọc báo cáo bằng chữ. AI ở đây là giả, có lúc cố tình trả sai."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import read_images as doc_anh  # noqa: E402
import read_reports as doc_bao_cao  # noqa: E402
import recheck as hoi_lai  # noqa: E402
from ai_doc import LoiAI  # noqa: E402
from app import dung_demo  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402

TRANG = {"T1": "Doanh thu tháng 11/2026: 81 triệu đồng.\nGiá mỗi gói 39.000 đồng."}
MUC = [{"ma": "N1", "id": "x", "gia_tri": "81 triệu đồng", "trich": "Doanh thu tháng 11/2026: 81 triệu đồng.", "trang_id": "T1"}]
DUNG = {"ma": "N1", "noi_ve": "Doanh thu của riêng tháng 11/2026", "cua_ai": "doi", "luc": "da_co", "can_cu": "Doanh thu tháng 11/2026: 81 triệu đồng."}


class HoiLai(unittest.TestCase):
    def chay(self, *cac_luot):
        """Mỗi phần tử là câu trả lời của một lượt. Trả kết quả và số lần đã hỏi."""
        gui = []

        def goi(ld, nd, khuon):
            gui.append((ld, json.loads(nd)))
            tra = cac_luot[len(gui) - 1]
            if isinstance(tra, Exception):
                raise tra
            return {"tra_loi": [tra]}
        return hoi_lai.doc_lai(MUC, TRANG, goi), gui

    def test_ro_ngay_thi_chi_hoi_mot_luot(self):
        kq, gui = self.chay(DUNG)
        self.assertEqual([(x[0], list(x[1]), x[2]) for x in kq], [(1, ["N1"], {})])
        self.assertEqual(len(gui), 1)
        self.assertNotIn("id", gui[0][1]["can_doc_lai"][0])   # mã trong sổ không gửi ra ngoài

    def test_cau_sai_thi_hoi_dung_mot_luot_nua(self):
        for sua, ly_do in (({"can_cu": "Doanh thu cả năm là 81 tỷ đồng."}, "không có trên trang"), ({"noi_ve": "Doanh thu 95 triệu đồng của tháng 11"}, "số 95"),
                           ({"noi_ve": ""}, "trống"), ({"noi_ve": "Doanh thu ấn tượng nhất của đội"}, "nhận xét"), ({"cua_ai": "ai đó"}, "thiếu")):
            kq, gui = self.chay({**DUNG, **sua}, DUNG)
            self.assertIn(ly_do, kq[0][2]["N1"])
            self.assertIn(kq[0][2]["N1"], gui[1][0])   # lượt hai nói rõ lượt một sai gì
            self.assertEqual((len(kq), list(kq[1][1]), kq[1][2]), (2, ["N1"], {}))

    def test_kem_ban_dich_dung_so(self):
        en, zh = "Revenue for November 2026 alone", "只計 2026 年 11 月的收入"
        kq, _ = self.chay({**DUNG, "noi_ve_en": en, "noi_ve_zh": zh})
        self.assertEqual((kq[0][1]["N1"]["noi_ve_en"], kq[0][1]["N1"]["noi_ve_zh"]), (en, zh))
        kq, gui = self.chay({**DUNG, "noi_ve_en": "Revenue for October 2026", "noi_ve_zh": zh})   # bản dịch sai số thì bỏ riêng nó, không hỏi lại
        self.assertEqual((len(gui), "noi_ve_en" in kq[0][1]["N1"], kq[0][1]["N1"]["noi_ve_zh"]), (1, False, zh))

    def test_hai_luot_van_sai_thi_de_nguoi(self):
        sai = {**DUNG, "can_cu": "câu bịa"}
        kq, gui = self.chay(sai, sai)
        self.assertEqual((len(gui), kq[-1][1], list(kq[-1][2])), (2, {}, ["N1"]))

    def test_ai_ban(self):
        kq, _ = self.chay(LoiAI("Gemini báo lỗi 503"))
        self.assertEqual((kq[0][1], kq[0][3]), ({}, "Gemini báo lỗi 503"))


class TrongSo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.td = Path(t.name) / "so"

    def test_khong_so_nao_bi_sua_khong_canh_bao_nao_mat(self):
        dung_demo(self.td)
        so = SoTheoDoi(self.td)
        bo = lambda h: [{k: v for k, v in x.items() if k != "doc_lai"} for x in h["canh_bao"]]  # noqa: E731
        truoc, bc = so.ho_so("B04"), so.doc_bang_chung("B04", 1)

        def goi(ld, nd, khuon):
            ds = json.loads(nd)["can_doc_lai"]
            return {"tra_loi": [{"ma": m["ma"], "noi_ve": "Con số nêu trong câu này", "cua_ai": "doi", "luc": "da_co", "can_cu": m["trich"] if i else "câu bịa"} for i, m in enumerate(ds)]}
        kq = hoi_lai.hoi(so, "B04", 1, goi)
        sau = so.ho_so("B04")
        self.assertEqual((kq["chua_ro"], kq["da_ro"] > 0), (1, True))
        self.assertEqual((bo(sau), so.doc_bang_chung("B04", 1), sau["trang_thai"]), (bo(truoc), bc, truoc["trang_thai"]))
        dl = [d for x in sau["canh_bao"] for d in x["doc_lai"]]
        self.assertTrue(any(d.get("noi_ve") for d in dl) and any(d.get("chua_ro") for d in dl))

    def nop_trang_anh(self):
        from PIL import Image
        from pptx import Presentation
        from pptx.util import Inches
        Image.new("RGB", (40, 30), "white").save(anh := io.BytesIO(), "PNG")
        p = Presentation()
        p.slides.add_slide(p.slide_layouts[5]).shapes.title.text = "Dự án thử"
        for _ in range(2):
            anh.seek(0)
            p.slides.add_slide(p.slide_layouts[6]).shapes.add_picture(anh, Inches(1), Inches(1))
        p.save(b := io.BytesIO())
        import intake as nhan
        so = SoTheoDoi(self.td)
        so.duyet_luat(so.luat()["bam"], "An")
        nhan.ho_so(so, "A1", [("slide.pptx", b.getvalue())])
        return so

    def test_doc_trang_anh(self):
        so, goi_lan = self.nop_trang_anh(), []

        def goi(anh):
            goi_lan.append(anh)
            if len(goi_lan) == 2:
                raise LoiAI("Gemini báo lỗi 503")
            return ["Doanh thu:   81 triệu đồng", " "]
        self.assertEqual(doc_anh.doc(so, "A1", 1, goi), 1)   # trang thứ hai gặp lúc AI bận
        self.assertEqual((goi_lan[0][0][0], len(so.trang_can_doc_anh("A1", 1))), ("image/png", 1))
        tu_anh = [d for d in so.dong("A1", 1) if "đọc từ ảnh" in d["vi_tri"]]
        self.assertEqual([(d["chu"], d["vi_tri"].startswith("slide 2")) for d in tu_anh], [("Doanh thu: 81 triệu đồng", True)])
        self.assertEqual(sum(d["co"] == "khong_doc_duoc" for d in so.dong("A1", 1)), 2)   # vẫn nhắc người mở ảnh gốc
        self.assertEqual(doc_anh.doc(so, "A1", 1, goi), 1)   # chạy lại chỉ đọc trang còn thiếu
        self.assertEqual((doc_anh.doc(so, "A1", 1, goi), len(goi_lan)), (0, 3))

    def test_anh_hong_anh_lien_ket_khong_lam_nhanh_1_dung(self):
        """Slide có ảnh liên kết ra ngoài tệp, ảnh hỏng hoặc thiếu ảnh: bỏ qua trang đó, đọc tiếp các trang khác, và không thử lại mãi."""
        from PIL import Image
        from pptx import Presentation
        from pptx.oxml.ns import qn
        import intake as nhan
        p = Presentation()
        for kieu in ("lien_ket", "hong", "thieu", "tot"):
            Image.new("RGB", (40, 30), {"lien_ket": "red", "hong": "blue", "thieu": "green", "tot": "white"}[kieu]).save(f := io.BytesIO(), "PNG")
            f.seek(0)
            h = p.slides.add_slide(p.slide_layouts[6]).shapes.add_picture(f, 0, 0)
            blip = h._element.find(f".//{qn('a:blip')}")
            if kieu == "lien_ket":
                blip.set(qn("r:link"), blip.attrib.pop(qn("r:embed")))
            elif kieu == "hong":
                h.part.related_part(blip.get(qn("r:embed")))._blob = b"khong phai anh"
            elif kieu == "thieu":
                blip.set(qn("r:embed"), "rId99")
        p.save(b := io.BytesIO())
        so, goi_lan = SoTheoDoi(self.td), []
        so.duyet_luat(so.luat()["bam"], "An")
        nhan.ho_so(so, "A1", [("slide.pptx", b.getvalue())])

        def goi(anh):
            goi_lan.append(anh)
            return ["Doanh thu: 81 triệu đồng"]
        self.assertEqual((doc_anh.doc(so, "A1", 1, goi), len(goi_lan)), (1, 1))
        self.assertEqual((so.trang_can_doc_anh("A1", 1), doc_anh.doc(so, "A1", 1, goi), len(goi_lan)), ([], 0, 1))
        self.assertEqual(sum(d["co"] == "khong_doc_duoc" for d in so.dong("A1", 1)), 4)   # cả bốn trang vẫn nhắc người mở ra xem


class DocBaoCao(unittest.TestCase):
    DONG = [{"tep": "bc.pdf", "vi_tri": "trang 1", "chu": x, "co": None} for x in ("Bản thử đã xong từ tháng 6.", "Khó khăn: thu âm tốn hơn dự tính.")]
    MOC = [{"ma": "M1", "ten": "Bản thử"}, {"ma": "M2", "ten": "Ra mắt"}]

    def doc(self, moc, kho=()):
        return doc_bao_cao.doc(self.DONG, self.MOC, lambda *a: {"cot_moc": [{"trang_id": "T1", **m} for m in moc], "kho_khan": [{"trich": k, "trang_id": "T1"} for k in kho]})

    def test_chi_giu_cau_co_that(self):
        kq = self.doc([{"ma": "M1", "tinh_trang": "xong", "trich": "Bản thử đã xong từ tháng 6."}, {"ma": "M2", "tinh_trang": "xong", "trich": "Đã ra mắt toàn quốc."}],
                      ["Khó khăn: thu âm tốn hơn dự tính.", "Khó khăn: thu âm tốn hơn dự tính.", "Đội thiếu tiền."])
        self.assertEqual(([m["ma"] for m in kq["moc"]], [k["trich"] for k in kq["kho_khan"]], len(kq["bo"])), (["M1"], ["Khó khăn: thu âm tốn hơn dự tính."], 2))
        self.assertIn("bc.pdf trang 1", kq["moc"][0]["noi"])

    def test_khong_nhac_thi_bo_qua_va_sai_khuon_thi_bao(self):
        self.assertEqual(self.doc([{"ma": "M1", "tinh_trang": "khong_nhac", "trich": ""}, {"ma": "M9", "tinh_trang": "xong", "trich": "Bản thử đã xong từ tháng 6."}])["moc"], [])
        with self.assertRaisesRegex(LoiAI, "định dạng"):
            doc_bao_cao.doc(self.DONG, self.MOC, lambda *a: ["sai"])


if __name__ == "__main__":
    unittest.main()
