"""Tạo ho-so/B01..B05 (PDF in bằng Chrome hoặc Edge, PPTX) và dap-an.json từ sample_content.py. Không gọi AI.

Chạy: python build_b_samples.py. Dừng nếu số trang sai, hoặc cụm chữ của một mục đáp án không nằm trên đúng trang.
"""
import html
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from sample_content import DU_DOAN, HO_SO

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
from ai_doc import tach_trang  # noqa: E402
from doc_tep import doc_tep  # noqa: E402

FONT = {"B01": "Arial", "B02": "Times New Roman", "B03": "Segoe UI", "B04": "Tahoma", "B05": "Calibri"}
DAU = re.compile(r"\{\{([^{}]+)\}\}")


def tach(s):
    """Trả (chữ in ra, [(trường, giá trị, cụm chữ)])."""
    muc = []

    def f(m):
        p = m[1].split("|")
        muc.append(("danh_sach_thanh_vien", p[1], p[1]) if p[0] == "ten" else tuple(p))
        return p[-1]
    return DAU.sub(f, s), muc


def trang_html(s):
    ra, bang = [], []
    for d in [*s.split("\n"), ""]:
        if d.startswith("| "):
            o = [html.escape(x.strip()) for x in d[2:].split(" | ")]
            the = "td" if bang else "th"
            bang.append("<tr>" + "".join(f"<{the}>{x}</{the}>" for x in o) + "</tr>")
            continue
        if bang:
            ra.append("<table>" + "".join(bang) + "</table>")
            bang = []
        if d.startswith("# "):
            ra.append(f"<h1>{html.escape(d[2:])}</h1>")
        elif d.startswith("- "):
            ra.append(f"<p class=g>• {html.escape(d[2:])}</p>")
        elif d:
            ra.append(f"<p>{html.escape(d)}</p>")
    return "<section>" + "".join(ra) + "</section>"


def ghi_pdf(p, trang, font):
    css = (f"@page{{size:A4;margin:22mm}}body{{font:12pt/1.55 '{font}';margin:0}}section{{break-after:page}}section:last-child{{break-after:auto}}"
           "h1{font-size:18pt}table{border-collapse:collapse;margin:10pt 0}td,th{border:1px solid #888;padding:4pt 9pt;text-align:left}.g{margin:3pt 0 3pt 12pt}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        a = Path(d) / "a.html"
        a.write_text(f"<!doctype html><html lang=vi><meta charset=utf-8><style>{css}</style>" + "".join(map(trang_html, trang)), encoding="utf-8")
        td = duong_dan.trinh_duyet()
        subprocess.run([td, "--headless=new", "--disable-gpu", f"--user-data-dir={d}/p", "--no-pdf-header-footer", f"--print-to-pdf={p}", a.as_uri()],
                       check=True, capture_output=True, timeout=50)


def ghi_pptx(p, slides, an):
    prs = Presentation()
    for i, (tua, dong) in enumerate(slides):
        hang = [d[2:].split(" | ") for d in dong if d.startswith("| ")]
        s = prs.slides.add_slide(prs.slide_layouts[5 if hang else 1])
        s.shapes.title.text = tua
        if hang:
            t = s.shapes.add_table(len(hang), len(hang[0]), Inches(1), Inches(1.8), Inches(8), Inches(.5 * len(hang))).table
            for y, h in enumerate(hang):
                for x, o in enumerate(h):
                    t.cell(y, x).text = o.strip()
        else:
            s.placeholders[1].text = "\n".join(dong)
        if an and i == 3:
            r = s.shapes.add_textbox(0, 0, Pt(300), Pt(20)).text_frame.paragraphs[0].add_run()
            r.text, r.font.size, r.font.color.rgb = an, Pt(2), RGBColor(255, 255, 255)
    prs.save(p)


def main():
    truong, loi, viec = [], [], []
    for ma, h in HO_SO.items():
        d = DAY / "ho-so" / ma
        d.mkdir(parents=True, exist_ok=True)
        pdf, sl = [tach(t) for t in h["pdf"]], [(tua, [tach(x) for x in ds]) for tua, ds in h["slide"]]
        viec.append((d / "thuyet-minh.pdf", [t[0] for t in pdf], FONT[ma]))
        ghi_pptx(d / "slide.pptx", [(tua, [x[0] for x in ds]) for tua, ds in sl], h.get("an"))
        for tep, trang in (("thuyet-minh.pdf", [t[1] for t in pdf]), ("slide.pptx", [[m for x in ds for m in x[1]] for _, ds in sl])):
            truong += [(ma, t, g, tep, n, cum) for n, ms in enumerate(trang, 1) for t, g, cum in ms]
        loi += [(ma, *x) for x in h["loi"]]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda v: ghi_pdf(*v), viec))
    gon = lambda s: " ".join(s.replace("|", " ").split())  # noqa: E731
    for ma, h in HO_SO.items():
        for tep, so_trang in (("thuyet-minh.pdf", len(h["pdf"])), ("slide.pptx", len(h["slide"]))):
            chu = {t["trang"]: gon(t["chu"]) for t in tach_trang(doc_tep(DAY / "ho-so" / ma / tep))}
            assert len(chu) == so_trang, (ma, tep, len(chu), so_trang)
            for _, t, g, _, n, cum in (x for x in truong if (x[0], x[3]) == (ma, tep)):
                assert gon(cum) in chu[n], (ma, tep, n, t, cum, chu[n])
    khoa = list(dict.fromkeys(x[:5] for x in truong))
    (DAY / "dap-an.json").write_bytes((json.dumps({
        "ten": {ma: h["ten"] for ma, h in HO_SO.items()}, "so_trang": {ma: [len(h["pdf"]), len(h["slide"])] for ma, h in HO_SO.items()},
        "loi": loi, "du_doan": DU_DOAN, "truong": khoa}, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(len(khoa), "mục trường;", len(loi), "lỗi cài sẵn;", {ma: sum(x[0] == ma for x in khoa) for ma in HO_SO})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
