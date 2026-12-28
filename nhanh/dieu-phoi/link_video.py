"""Link video demo khi nhãn đứng một dòng, link nằm dòng dưới cùng trang, như slide có tiêu đề “Demo video” rồi tới link.

loi/kiem.py chỉ nhận nhãn và link cùng một dòng. Tệp này chạy sau, chỉ khi cách đó không thấy gì.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402, F401
import tieng_trung  # noqa: E402
import nhanh  # noqa: E402
from kiem import _bc  # noqa: E402

XA = 3   # link được cách nhãn nhiều nhất mấy dòng
_KEM = r"(?:\s*(?:link|url|liên kết|連結|链接))?"
_LINK = re.compile(r"\W*(?:[^\W\d_][\w' ]{0,24}\s*[:：|]\s*)?https?://\w", re.I)   # “https://…” hoặc “Link: https://…”; câu dài rồi mới tới link thì không nhận


def tim(dong, nhan):
    """Dòng có link video, hoặc None. nhan: các cách gọi video demo trong bộ luật."""
    if not nhan:
        return None
    goi = "|".join(map(re.escape, nhan))
    mot_dong = re.compile(rf"\W*(?:link\s+)?(?:{goi}){_KEM}\s*[:：|–-]\s*https?://\w", re.I)
    rieng = re.compile(rf"[\W\d]*(?:link\s+)?(?:{goi}){_KEM}\W*", re.I)
    for i, d in enumerate(dong):
        if d["co"] is not None:
            continue
        if mot_dong.match(d["chu"]):
            return d
        if rieng.fullmatch(d["chu"]):
            for s in dong[i + 1:i + 1 + XA]:
                if (s["tep"], s["vi_tri"]) != (d["tep"], d["vi_tri"]):
                    break
                if s["co"] is None and _LINK.match(s["chu"]):
                    return s
    return None


def _noi():
    cu = nhanh.lap_bang_chung

    def lap(dong, k, ai=()):
        ra = cu(dong, k, ai)
        co = [m for m in ra if m["chi_tieu"] == "demo_video"]
        if co and not any(m["trich"] for m in co) and (d := tim(dong, [*k["nhan_video"], *tieng_trung.TU["nhan_video"]] if k["nhan_video"] else [])):
            ra = [_bc("demo_video", d) if m is co[0] else m for m in ra if m is co[0] or m not in co]
        return ra
    nhanh.lap_bang_chung = lap


_noi()
