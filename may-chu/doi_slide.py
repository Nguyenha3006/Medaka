"""Đổi slide PPTX sang PDF bằng LibreOffice, để màn hình hiện được trang gốc. Mọi việc chạy trên máy này, không gửi tệp đi đâu.

Màn hình tự gọi khi có slide mới. Chạy tay: python may-chu/doi_slide.py <thư mục sổ>, ví dụ du-lieu/demo. Slide đã đổi rồi thì bỏ qua.
Bản Docker có sẵn LibreOffice. Máy không có LibreOffice vẫn dùng được mọi phần khác, chỉ thay ảnh slide bằng chữ đã tách.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import pypdfium2
from pptx import Presentation

_khoa = threading.Lock()   # LibreOffice chạy từng lượt một
CHUA_CO = "Máy này chưa có LibreOffice nên chưa hiện được ảnh slide. Cài từ libreoffice.org rồi mở lại Medaka, hoặc chạy bản Docker."


def ten_pdf(bam):
    """Tên ngắn, vì đường dẫn trên Windows chỉ dài tối đa 260 ký tự."""
    return f"{bam[:16]}.pdf"


def libreoffice():
    """Đường dẫn chương trình LibreOffice, hoặc None. MEDAKA_LIBREOFFICE: chỉ rõ chỗ cài nếu máy không tự tìm thấy."""
    cho = [os.environ.get("MEDAKA_LIBREOFFICE"), shutil.which("soffice"), shutil.which("libreoffice"),
           *(Path(os.environ.get(g, "")) / "LibreOffice/program/soffice.exe" for g in ("ProgramFiles", "ProgramFiles(x86)")), "/Applications/LibreOffice.app/Contents/MacOS/soffice"]
    return next((str(p) for p in cho if p and Path(p).is_file()), None)


def _chua_doi(so):
    c = sqlite3.connect(so / "so.db")
    try:
        return [b for (b,) in c.execute("SELECT DISTINCT bam FROM tep WHERE lower(ten) LIKE '%.pptx'") if not (so / "slide-pdf" / ten_pdf(b)).exists()]
    finally:
        c.close()


def _chay_lo(lo, d, ten, sang):
    """Hồ sơ người dùng riêng để không đụng cửa sổ LibreOffice đang mở; tệp của đội không được chạy macro hay tải gì từ mạng."""
    subprocess.run([lo, f"-env:UserInstallation={(d / 'ho-so').as_uri()}", "--headless", "--norestore", "--convert-to", sang, "--outdir", str(d), str(d / ten)], check=True, capture_output=True, timeout=180)


def doi_tep(lo, noi_dung, duoi, dich):
    """Đổi Word sang PDF, hoặc bản Office cũ sang bản mới, cho kenh.py. duoi và dich có cả dấu chấm."""
    with _khoa, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = Path(d)
        (d / f"a{duoi}").write_bytes(noi_dung)
        _chay_lo(lo, d, f"a{duoi}", dich[1:])
        return (d / f"a{dich}").read_bytes()


def doi_mot(lo, goc, dich):
    """Đổi một slide. Số trang PDF khác số slide thì không dùng, vì câu trích sẽ trỏ nhầm trang."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = Path(d)
        shutil.copyfile(goc, d / "a.pptx")
        _chay_lo(lo, d, "a.pptx", "pdf:impress_pdf_Export:{\"ExportHiddenSlides\":{\"type\":\"boolean\",\"value\":\"true\"}}")
        pdf = pypdfium2.PdfDocument(d / "a.pdf")
        so_trang, so_slide = len(pdf), len(Presentation(d / "a.pptx").slides)
        pdf.close()
        if so_trang != so_slide:
            raise ValueError(f"có {so_slide} slide nhưng PDF có {so_trang} trang")
        dich.parent.mkdir(exist_ok=True)
        tam = dich.with_suffix(".tam")
        shutil.copyfile(d / "a.pdf", tam)
        tam.replace(dich)   # người đang xem không bao giờ gặp tệp đổi dở


def doi(so):
    """Trả (số slide vừa đổi, {mã băm: lý do hỏng}). Một slide hỏng không chặn các slide khác."""
    so, hong, xong = Path(so), {}, 0
    with _khoa:
        bam = _chua_doi(so)
        if bam and not (lo := libreoffice()):
            return 0, {b: CHUA_CO for b in bam}
        for b in bam:
            try:
                doi_mot(lo, so / "tep" / b, so / "slide-pdf" / ten_pdf(b))
                xong += 1
            except (OSError, ValueError, subprocess.SubprocessError, pypdfium2.PdfiumError) as e:
                hong[b] = f"Chưa đổi được slide này để xem: {e if isinstance(e, ValueError) else 'LibreOffice không mở được tệp'}."
    return xong, hong


class DoiNen:
    """Đổi slide ở nền cho màn hình: mở hồ sơ là có chữ ngay, ảnh tới sau. Slide hỏng thì không thử lại cho tới khi mở lại Medaka."""

    def __init__(self, so):
        self.so, self.hong, self._chay = Path(so), {}, None

    def trang_thai(self, bam):
        """None nếu đã có ảnh, "dang_doi", hoặc câu nói vì sao chưa có."""
        if (self.so / "slide-pdf" / ten_pdf(bam)).exists():
            return None
        if bam in self.hong:
            return self.hong[bam]
        if not libreoffice():
            return CHUA_CO
        if not (self._chay and self._chay.is_alive()):
            self._chay = threading.Thread(target=self._doi, daemon=True)
            self._chay.start()
        return "dang_doi"

    def _doi(self):
        self.hong.update(doi(self.so)[1])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    n, hong = doi(sys.argv[1])
    print("đã đổi", n, "tệp slide sang PDF", *(f"\n{b[:8]}: {x}" for b, x in hong.items()))
    sys.exit(bool(hong))
