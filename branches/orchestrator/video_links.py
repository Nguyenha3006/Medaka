"""Link video demo ở hai kiểu mà loi/kiem.py không nhận: nhãn đứng một dòng rồi link nằm dòng dưới, và link gắn sau chữ trong PPTX, như chữ “Demo video” bấm vào thì mở video.

loi/kiem.py chỉ nhận nhãn và link viết ra cùng một dòng. Tệp này chạy sau, chỉ khi cách đó không thấy gì.
"""
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402, F401
import chinese_text as tieng_trung  # noqa: E402
import nhanh  # noqa: E402
from pptx import Presentation  # noqa: E402
from kiem import _bc  # noqa: E402

XA = 3   # link được cách nhãn nhiều nhất mấy dòng
_KEM = r"(?:\s*(?:link|url|liên kết|連結|链接))?"
_LINK = re.compile(r"\W*(?:[^\W\d_][\w' ]{0,24}\s*[:：|]\s*)?https?://\w", re.I)   # “https://…” hoặc “Link: https://…”; câu dài rồi mới tới link thì không nhận


_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_A, _R = "{http://schemas.openxmlformats.org/drawingml/2006/main}", "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_NHAC = re.compile(r"video|影片|視頻|视频", re.I)


def _slide(vi_tri):
    m = re.match(r"slide (\d+)", vi_tri or "")
    return int(m[1]) if m else None


_gon = lambda s: re.sub(r"\s+", "", s)  # noqa: E731


def _link_cua(slide):
    """{chữ của đoạn, bỏ khoảng trắng: [chữ có gắn link]} trên một slide. Chỉ tính link http ra ngoài. Không giữ địa chỉ link: không đưa cho AI, không ghi vào sổ."""
    ra = {}

    def web(h):
        r = slide.part.rels.get(h.get(_R) or "") if h is not None else None
        return r is not None and r.is_external and bool(re.match(r"https?://\w", r.target_ref, re.I))

    def chu(e):
        return "".join(t.text or "" for t in e.iter(_A + "t"))
    ca_hinh = {id(d) for h in slide._element.iter(_P + "sp") if web(h.find(f"{_P}nvSpPr/{_P}cNvPr/{_A}hlinkClick")) for d in h.iter(_A + "p")}   # link gắn vào cả hình, như một nút bấm
    for doan in slide._element.iter(_A + "p"):
        cum, truoc = [], False
        for r in doan.iter(_A + "r", _A + "fld"):   # hai đoạn chữ liền nhau cùng gắn link là một cụm, vì PowerPoint hay cắt vụn chữ
            if co := id(doan) in ca_hinh or web(r.find(f"{_A}rPr/{_A}hlinkClick")):
                cum = [*cum[:-1], cum[-1] + chu(r)] if truoc else [*cum, chu(r)]
            truoc = co
        if cum:
            ra.setdefault(_gon(chu(doan)), []).extend(cum)
    return ra


def gan(ten, noi_dung, dong):
    """Thêm khóa "link": [chữ có gắn link] vào dòng của tệp PPTX, chỉ ở những slide có nhắc tới video."""
    can = {_slide(d["vi_tri"]) for d in dong if d["co"] is None and _NHAC.search(d["chu"])} - {None}
    if Path(ten).suffix.lower() != ".pptx" or not can:
        return dong
    try:
        co = {i: _link_cua(s) for i, s in enumerate(Presentation(io.BytesIO(noi_dung)).slides, 1) if i in can}
    except Exception:   # lõi đã mở được tệp này; ở đây không mở được thì để như cũ
        return dong
    ra = []
    for d in dong:
        cua, o = co.get(_slide(d["vi_tri"]), {}), [d["chu"], *(d["chu"].split(" | ") if " | " in d["chu"] else ())]   # hàng của bảng là nhiều ô nối lại
        x = [c for k in o for c in cua.get(_gon(k), ())] if d["co"] is None else []
        ra.append({**d, "link": x} if x else d)
    return ra


def tim(dong, nhan):
    """Dòng có link video, hoặc None. nhan: các cách gọi video demo trong bộ luật."""
    if not nhan:
        return None
    goi = "|".join(map(re.escape, nhan))
    dau = re.compile(rf"[\W\d]*(?:link\s+)?(?:{goi})(?!\w)", re.I)
    trong = re.compile("|".join(re.escape(x) if tieng_trung.HAN.search(x) else rf"(?<!\w){re.escape(x)}(?!\w)" for x in nhan), re.I)
    mot_dong = re.compile(rf"\W*(?:link\s+)?(?:{goi}){_KEM}\s*[:：|–-]\s*https?://\w", re.I)
    rieng = re.compile(rf"[\W\d]*(?:link\s+)?(?:{goi}){_KEM}\W*", re.I)
    for i, d in enumerate(dong):
        if d["co"] is not None:
            continue
        if mot_dong.match(d["chu"]) or d.get("link") and (dau.match(d["chu"]) or any(trong.search(x) for x in d["link"])):
            return d
        if rieng.fullmatch(d["chu"]):
            for xa, s in enumerate(dong[i + 1:i + 1 + XA]):
                if (s["tep"], s["vi_tri"]) != (d["tep"], d["vi_tri"]):
                    break
                if s["co"] is None and (_LINK.match(s["chu"]) or not xa and s.get("link")):   # link gắn sau chữ thì chỉ nhận dòng ngay dưới, dòng xa hơn hay là link mã nguồn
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
