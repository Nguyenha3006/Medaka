"""Link video demo nằm dưới tiêu đề hoặc trong ô bảng. Mọi link đều bịa."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402, F401
import paths as duong_dan  # noqa: E402, F401
import khuon  # noqa: E402
import video_links as link_video  # noqa: E402
import app as may_chu  # noqa: E402
import intake as nhan  # noqa: E402
from pptx import Presentation  # noqa: E402

K = khuon.nap("hk-agents")
NHAN = [*K["nhan_video"], *link_video.tieng_trung.TU["nhan_video"]]


def d(*chu, vi_tri="slide 8 ()", tep="deck.pptx", co=None):
    return [{"tep": tep, "vi_tri": vi_tri, "chu": c, "co": co} for c in chu]


class LinkVideo(unittest.TestCase):
    def test_nhan(self):
        for dong in (d("Demo video", "https://x.vn/a"), d("Video demo:", "Link: https://x.vn/a"), d("5. Demo video link", "Bản 3 phút", "https://x.vn/a"),
                     d("Demo video | https://x.vn/a"), d("Demo video link: https://x.vn/a"), d("示範影片", "https://x.vn/a")):
            self.assertIn("https://x.vn/a", (link_video.tim(dong, NHAN) or {"chu": ""})["chu"], dong)

    def test_khong_nhan(self):
        for dong in (d("Demo video sẽ gửi sau", "https://x.vn"), d("Demo video", "Đang quay, tạm xem trang của đội https://x.vn"), d("Website", "https://x.vn"),
                     d("Demo video") + d("https://x.vn", vi_tri="slide 9 ()"), d("Demo video") + d("https://x.vn", tep="khac.pptx"),
                     d("Demo video", "https://x.vn", co="chu_an"), d("Demo video", "a", "b", "c", "https://x.vn"), d("Demo video")):
            self.assertIsNone(link_video.tim(dong, NHAN), dong)
        self.assertIsNone(link_video.tim(d("Demo video", "https://x.vn"), []))

    def test_nop_ho_so(self):
        """Link viết ra dưới tiêu đề, và link gắn sau chữ: người xem slide thấy được link thì máy không được báo thiếu."""
        def mot_slide(*dong):
            p = Presentation()
            s = p.slides.add_slide(p.slide_layouts[1])
            s.shapes.title.text, s.placeholders[1].text = dong
            b = io.BytesIO()
            p.save(b)
            return b.getvalue()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = may_chu.SoTheoDoi(Path(t))
            so.duyet_luat(so.luat()["bam"], "Người thử") if not so.luat()["duyet"] else None
            for ma, dong, thieu in (("V1", ("Demo video", "https://example.com/a"), False), ("V2", ("Demo video", "Sẽ gửi sau"), True)):
                nhan.ho_so(so, ma, [("deck.pptx", mot_slide(*dong))])
                nhan.ca_ba(so, ma, 1)
                self.assertEqual(thieu, "video" in [c["chi_tieu"] for c in so.ho_so(ma)["canh_bao"]], ma)
            x = next(c for c in so.ho_so("V2")["canh_bao"] if c["chi_tieu"] == "video")   # có nhắc video mà không có link: chỉ rõ chỗ, không nói là không tìm thấy gì
            self.assertEqual((x["muc"], [(n["tep"], n["trang"], n["trich"]) for n in x["goi_y"]]), ("xem", [("deck.pptx", 1, "Demo video")]))
        LINK = "https://example.com/a"

        def slide(*doan, ca_hinh=None):
            """doan: mỗi đoạn là các (chữ, link) nối nhau."""
            p = Presentation()
            s = p.slides.add_slide(p.slide_layouts[6])
            h = s.shapes.add_textbox(0, 0, p.slide_width, p.slide_height)
            for i, cac in enumerate(doan):
                d = h.text_frame.paragraphs[0] if not i else h.text_frame.add_paragraph()
                for chu, link in cac:
                    r = d.add_run()
                    r.text = chu
                    if link:
                        r.hyperlink.address = link
            if ca_hinh:
                h.click_action.hyperlink.address = ca_hinh
            b = io.BytesIO()
            p.save(b)
            return b.getvalue()
        co = {"T1": slide([("Demo video", LINK)]), "T2": slide([("Demo video ", None), ("Google Drive, 2 min 47 s", LINK)]), "T3": slide([("Xem ", None), ("de", LINK), ("mo video", LINK), (" của đội", None)]),
              "T4": slide([("Demo video", None)], [("Bấm vào đây", LINK)]), "T5": slide([("Demo video", None)], ca_hinh=LINK)}
        khong = {"K1": slide([("Demo video", None)], [("Đang quay", None)], [("Mã nguồn", LINK)]), "K2": slide([("Demo video", "mailto:a@example.com")]), "K3": slide([("Website của đội, sắp có demo video", None)], [("Website", LINK)])}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            so = may_chu.SoTheoDoi(Path(t))
            so.duyet_luat(so.luat()["bam"], "Người thử") if not so.luat()["duyet"] else None
            for ma, nd in {**co, **khong}.items():
                nhan.ho_so(so, ma, [("deck.pptx", nd)])
                nhan.ca_ba(so, ma, 1)
                self.assertEqual(ma in khong, "video" in [c["chi_tieu"] for c in so.ho_so(ma)["canh_bao"]], ma)
                self.assertNotIn("example.com", str(so.dong(ma, 1)), ma)   # địa chỉ link không đi vào sổ, nên không tới AI


if __name__ == "__main__":
    unittest.main()
