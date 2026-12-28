"""Một chỗ khai báo mọi đường dẫn của Medaka. Tệp nào cần gọi mã ở thư mục khác thì nạp tệp này, không tự ghép đường dẫn.

MEDAKA_DU_LIEU: đổi nơi cất sổ và tệp gốc của các đội, mặc định là thư mục du-lieu ở đây.
"""
import os
import shutil
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent
LOI, KHUON, IRT, MAU = GOC / "loi", GOC / "khuon", GOC / "irt", GOC / "mau"
MAY_CHU, GIAO_DIEN, CAU_HINH = GOC / "may-chu", GOC / "giao-dien", GOC / "cau-hinh"
NHANH = GOC / "nhanh"
AI, DIEU_PHOI, HOI_DONG, PHAN_CONG = NHANH / "ai", NHANH / "dieu-phoi", NHANH / "4-hoi-dong", NHANH / "5-phan-cong"
CHAM_DIEM, THONG_BAO, THEO_DOI = NHANH / "5-cham-diem", NHANH / "6-thong-bao", NHANH / "7-theo-doi"
HO_SO_MAU, DEMO = MAU / "moi" / "ho-so", MAU / "demo"
DU_LIEU = Path(os.environ.get("MEDAKA_DU_LIEU") or GOC / "du-lieu")


def trinh_duyet():
    """Chrome, Edge hoặc Chromium trên máy, chỉ dùng khi dựng mẫu PDF. None nếu không có."""
    cho = [os.environ.get("MEDAKA_TRINH_DUYET"), *(Path(os.environ.get(g, "")) / p for g in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")
                                                    for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")),
           *map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    return next((str(p) for p in cho if p and Path(p).is_file()), None)


_CO_MA = (DIEU_PHOI, THEO_DOI, THONG_BAO, CHAM_DIEM, PHAN_CONG, HOI_DONG, AI, MAY_CHU, LOI, KHUON, IRT, MAU, MAU / "moi")
sys.path[:0] = [str(p) for p in _CO_MA if str(p) not in sys.path]
