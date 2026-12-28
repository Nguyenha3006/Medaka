"""Link video demo nằm dưới tiêu đề hoặc trong ô bảng. Mọi link đều bịa."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import moi_truong  # noqa: E402, F401
import duong_dan  # noqa: E402, F401
import khuon  # noqa: E402
import link_video  # noqa: E402
import may_chu  # noqa: E402
import nhan  # noqa: E402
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
        def slide(*dong):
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
                nhan.ho_so(so, ma, [("deck.pptx", slide(*dong))])
                nhan.ca_ba(so, ma, 1)
                self.assertEqual(thieu, "video" in [c["chi_tieu"] for c in so.ho_so(ma)["canh_bao"]], ma)


if __name__ == "__main__":
    unittest.main()
