"""Trang nộp hồ sơ cho thí sinh, chạy ở cổng riêng. Chỉ có hai việc: hiện hạn nộp và nhận tệp. Không có đường nào xem hồ sơ, điểm hay quyết định.

Tách khỏi màn hình của ban tổ chức để sau này chỉ mở đúng cổng này cho người ngoài. Bản này chỉ nghe ở 127.0.0.1.
Trang không nói mã hồ sơ nào đã có, và không nói bài nộp lại có khớp người nộp trước hay không: việc đó máy xếp ở phía ban tổ chức.
"""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.formparsers import MultiPartException
from starlette.middleware.trustedhost import TrustedHostMiddleware

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
import call_ai as goi_ai  # noqa: E402
import intake_channels as kenh  # noqa: E402
import rulebook_ledger as so_luat  # noqa: E402
import auto_intake as tiep_nhan  # noqa: E402
from so_cai import LoiSo  # noqa: E402

TRANG = duong_dan.GIAO_DIEN / "public" / "applicant-portal.html"
TOI_DA = 200 * 2**20
EMAIL = re.compile(r"[^@\s<>,;\"]{1,80}@[^@\s<>,;\"]+\.[^@\s<>,;\"]{2,}")


def _loi(ma, so=400):
    """Trang tự đổi mã lỗi thành câu, theo thứ tiếng người nộp đang chọn."""
    return JSONResponse({"loi": ma}, so)


def chan_trang_la(app):
    """Trang web khác đang mở trong trình duyệt không gửi được lệnh vào đây, cũng không nhúng được màn hình này để lừa bấm."""
    @app.middleware("http")
    async def _chan(yc: Request, tiep):
        if yc.method not in ("GET", "HEAD") and yc.headers.get("sec-fetch-site", "none") not in ("same-origin", "none"):
            return JSONResponse({"detail": "Lệnh này gửi từ một trang web khác nên Medaka không nhận.", "loi": "loi_khac"}, 403)
        ra = await tiep(yc)
        ra.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return ra


def tao_cong(so):
    app = FastAPI(title="Medaka, trang nộp hồ sơ", docs_url=None, redoc_url=None, openapi_url=None)
    chan_trang_la(app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.get("/")
    def trang():
        return FileResponse(TRANG, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer"})

    @app.get("/vong")
    def vong():
        luat, han, nay = so.luat(), tiep_nhan.han_nop(), datetime.now(timezone.utc)
        return {"ten": luat["ten"], "mo": luat["trang_thai"] == "da_duyet", "han": han and han["luc"].isoformat(timespec="minutes"), "gio_may": nay.isoformat(timespec="seconds"), "co_ai": goi_ai.co_khoa(), **goi_ai.noi_gui(),
                "loai": sorted(kenh.NHAN), "toi_da_mb": TOI_DA // 2**20, "toi_da_tep": kenh.TOI_DA_TEP, "can_co": [d["ten"] for n in luat["nhom"] if n["ten"] == "Hồ sơ phải có gì" for d in n["dong"]], "bo_sung_ngay": so_luat.van_hanh(so_luat.KHUON)["bo_sung_ngay"]}

    @app.post("/nop")
    async def nop(yc: Request):
        luc = datetime.now(timezone.utc)   # giờ bắt đầu nhận, để tệp nặng không làm người nộp bị trễ
        co = yc.headers.get("content-length", "")
        if not co.isdigit():
            return _loi("thieu_do_dai", 411)
        if int(co) > TOI_DA + 2**20:
            return _loi("qua_lon", 413)
        if so.luat()["trang_thai"] != "da_duyet":
            return _loi("chua_mo", 409)
        try:
            async with yc.form(max_files=kenh.TOI_DA_TEP, max_fields=10) as f:
                chu = lambda k, n: re.sub(r"[\x00-\x1f\x7f]", " ", f.get(k) if isinstance(f.get(k), str) else "").strip()[:n]  # noqa: E731
                gui, ma, khoa = chu("email", 200), chu("ma", 80), chu("khoa", 20)
                tep = [(t.filename, t.file) for t in f.getlist("tep") if not isinstance(t, str) and t.filename and t.size]
                if not EMAIL.fullmatch(gui):
                    return _loi("email")
                try:
                    sai = ma and tiep_nhan._ma_sai(ma, so)
                except LoiSo:   # sổ có hai mã chỉ khác chữ hoa chữ thường: vẫn nhận, để người ở bước Nhận hồ sơ chọn
                    sai = False
                if sai:
                    return _loi("ma")
                if not tep:
                    return _loi("khong_tep")
                if not any(kenh._duoi(t) in kenh.NHAN for t, _ in tep):
                    return _loi("khong_doc_duoc")
                if chu("dong_y", 5) != "1":
                    return _loi("dong_y")
                bn = tiep_nhan.dat_vao_hop(so, luc, gui, chu("ten", 200), tep, ma, khoa)
        except MultiPartException:
            return _loi("qua_nhieu")
        except OSError:
            return _loi("chua_ghi", 500)
        han = tiep_nhan.han_nop()
        giay = tiep_nhan.tre(luc, han["luc"]) if han else 0
        return {**bn, "luc": luc.isoformat(timespec="seconds"), "tre_giay": giay, "tep": [{**t, "doc_duoc": kenh._duoi(t["ten"]) in kenh.NHAN} for t in bn["tep"]]}

    return app
