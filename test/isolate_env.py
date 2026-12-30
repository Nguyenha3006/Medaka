"""Tách bộ test khỏi tệp .env và khóa AI của người đang dùng máy. Mọi bài thử nạp tệp này trước tiên.

Không có tệp này thì ai chọn chương trình khác trong .env sẽ thấy test hỏng, còn ai đã điền khóa thì test gửi hồ sơ mẫu tới Google.
"""
import atexit
import os
import re
import shutil
import socket
import sys
import tempfile
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
if "MEDAKA_THU" not in os.environ:   # tiến trình con do bài thử mở thì giữ các biến bài thử đã đặt
    for x in (*re.findall(r"(?m)^([A-Z_]+)=", (GOC / ".env.example").read_text(encoding="utf-8")), "MEDAKA_NGHE", "MEDAKA_CONG_NGOAI"):
        os.environ.pop(x, None)
    os.environ["MEDAKA_THU"] = "1"
    if "MEDAKA_DU_LIEU" not in os.environ:   # vòng người dùng đang chọn ở du-lieu/dang-mo.json không được lọt vào bài thử
        os.environ["MEDAKA_DU_LIEU"] = tempfile.mkdtemp(prefix="medaka-thu-")
        atexit.register(shutil.rmtree, os.environ["MEDAKA_DU_LIEU"], True)
sys.path.insert(0, str(GOC))
import paths as duong_dan  # noqa: E402,F401
import ai_doc  # noqa: E402
import requests  # noqa: E402

ai_doc.doc_env.__defaults__ = (GOC / "test" / "khong-co.env",)
_gui, _tim = requests.Session.request, socket.getaddrinfo


def _chi_trong_may(self, method, url, *a, **k):
    if not str(url).startswith(("http://127.0.0.1", "http://localhost")):
        raise AssertionError("Bài thử không được gọi ra mạng")
    return _gui(self, method, url, *a, **k)


def _chi_tim_trong_may(host, *a, **k):
    """Thư viện của hãng (anthropic, imaplib) không đi qua requests, nên chặn cả ở chỗ tìm địa chỉ máy."""
    if host not in (None, "", "localhost", "127.0.0.1", "::1", "0.0.0.0", socket.gethostname()):
        raise AssertionError("Bài thử không được gọi ra mạng")
    return _tim(host, *a, **k)


requests.Session.request, socket.getaddrinfo = _chi_trong_may, _chi_tim_trong_may
