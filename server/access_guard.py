"""Cửa của màn hình ban tổ chức: ai đã đăng nhập, vai của họ được đọc và bấm những gì. Mọi yêu cầu đi qua đây trước khi tới mã khác.

Mặc định là đóng. Lệnh ghi nào không có trong QUYEN thì chỉ chủ vòng dùng được, và giám khảo chỉ mở được đúng các đường trong GIAM_KHAO_DOC.
Tên ghi vào sổ lấy từ tài khoản đang đăng nhập, không lấy tên trình duyệt gửi lên.
n8n không có người đăng nhập nên dùng khóa máy, chỉ mở được đúng các đường luồng n8n cần.
"""
import hmac
import os
import re
import secrets
import sys
from contextvars import ContextVar
from pathlib import Path
from typing import Annotated

from fastapi import HTTPException, Request
from pydantic import AfterValidator, Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse, Response

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
from accounts import CHU, GIAM_KHAO, GIU_TIEN, HOI_DONG, MAY, MAY_QUEN, SOAT, VAI, XEM  # noqa: E402

DANG_VAO = ContextVar("medaka_dang_vao", default=None)   # tài khoản của yêu cầu đang xử lý; None khi bài thử chạy không có cửa
DAU_KHOA = "x-medaka-may"
TEP_KHOA = Path(os.environ.get("MEDAKA_KHOA_MAY") or duong_dan.DU_LIEU / "khoa-may.txt")

QUYEN = {   # chủ vòng luôn được, nên không ghi lại ở đây
    **dict.fromkeys(("/api/danh-gia", "/api/them-loi", "/api/rut-loi", "/api/quyet-dinh", "/api/ai/tom-tat", "/api/duyet-bo", "/api/phan-cong", "/api/phan-cong-vong", "/api/nap-bang", "/api/nap-diem-thu",
                     "/api/nop-ho-so", "/api/tiep-nhan/nhan", "/api/tiep-nhan/khong-nhan"), {SOAT}),
    **dict.fromkeys(("/api/ai/thu", "/api/duyet-thu"), {SOAT, HOI_DONG}),
    "/api/hoi-dong": {HOI_DONG},
    "/api/viec": {SOAT, HOI_DONG, GIU_TIEN},
    **dict.fromkeys(("/api/phong/da-hoi", "/api/phong/hoi"), {SOAT, HOI_DONG, GIAM_KHAO}),
    **dict.fromkeys(("/api/phieu", "/api/tap/nop", "/api/tap/xem"), {GIAM_KHAO}),
    **dict.fromkeys(("/api/nop-bao-cao", "/api/bao-cao-thu", "/api/ai/bao-cao", "/api/dot-tien/nhac"), {SOAT, GIU_TIEN}),
    **dict.fromkeys(("/api/dot-tien/nhap", "/api/dot-tien/lich", "/api/dot-tien/quyet"), {GIU_TIEN}),
    **dict.fromkeys(("/api/tai-khoan/ra", "/api/tai-khoan/doi-mat-khau"), set(VAI)),
}
CHI_CHU_DOC = ("/api/tai-khoan",)
KHONG_CAN = {("GET", "/"), ("GET", "/api/toi"), ("GET", "/api/may"), ("POST", "/api/tai-khoan/vao"), ("POST", "/api/tai-khoan/dau-tien")}
DOI_MK_TRUOC = {("GET", "/"), ("GET", "/api/toi"), ("GET", "/api/may"), ("POST", "/api/tai-khoan/ra"), ("POST", "/api/tai-khoan/doi-mat-khau")}
NHO_MAY = {("POST", f"/api/tai-khoan/{x}") for x in ("vao", "dau-tien", "doi-mat-khau")}
GIAM_KHAO_DOC = re.compile(r"/|/api/(?:toi|may|ho-so|tong|tap|phieu|phieu/[^/]+|phong/[^/]+|tap/bai-lam/[^/]+|chu/[^/]+/\d+)|/trang/[^/]+/\d+\.png|/giam-khao/[^/]+/[^/]+")
MAY_DOC = re.compile(r"/bao-cao|/api/(?:tong|may|(?:ho-so|bo|diem|thong-bao|theo-doi|phan-cong)/[^/]+|qua-buoc/[^/]+/[^/]+)")
MAY_GHI = {"/api/ai/tom-tat", "/api/ai/thu", "/api/ai/bao-cao"}


def khoa_may(tao=False):
    """Khóa để n8n gọi vào. Máy tự sinh ở lần mở đầu tiên; xóa tệp rồi mở lại thì có khóa mới, khi đó nhập lại luồng n8n."""
    if tao and not TEP_KHOA.is_file():
        TEP_KHOA.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(TEP_KHOA, "x", encoding="ascii") as f:
                f.write(secrets.token_urlsafe(32))
        except FileExistsError:
            pass
    return TEP_KHOA.read_text(encoding="ascii").strip() if TEP_KHOA.is_file() else ""


def dung_khoa(gui):
    k = khoa_may()
    return bool(k) and hmac.compare_digest(k.encode(), (gui or "").encode())


def ten_that(ten):
    """Tên người bấm: có đăng nhập thì là tên của tài khoản, vào bằng khóa máy thì là "n8n", bất kể bên kia gửi gì."""
    x = DANG_VAO.get()
    return x["ten"] if x else ten


TenNguoi = Annotated[str, Field(max_length=120), AfterValidator(ten_that)]


def duoc_ghi(vai, duong):
    return CHU in vai or bool(QUYEN.get(duong, set()) & set(vai))


def chi_giam_khao(x=None):
    """Người này chỉ có vai giám khảo, nên chỉ được thấy hồ sơ giao cho mình."""
    x = x or DANG_VAO.get()
    return bool(x and not x.get("may") and set(x["vai"]) == {GIAM_KHAO})


def khoa_giam_khao(khoa):
    """Bài tập chấm: giám khảo chỉ làm và xem bài của chính mình. Chủ vòng làm hộ được, người khác thì không."""
    x = DANG_VAO.get()
    if x and CHU not in x["vai"] and GIAM_KHAO in x["vai"] and x["giam_khao"] != khoa:
        raise HTTPException(403, "Bạn chỉ mở được bài tập chấm của chính mình.")


def quyen_cua(x):
    """Các lệnh ghi người này được bấm, để màn hình khóa nút thay vì đợi máy chủ từ chối."""
    return None if CHU in x["vai"] else sorted(d for d, v in QUYEN.items() if v & set(x["vai"]))


class Cua:
    """Lớp ASGI nằm ngoài mọi đường của màn hình."""

    def __init__(self, app, tk):
        self.app, self.tk = app, tk

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if scope["type"] == "websocket":
                return
            return await self.app(scope, receive, send)
        yc, cach, duong = Request(scope), "GET" if scope["method"] == "HEAD" else scope["method"], scope["path"]
        if duong.startswith("/assets/") and cach == "GET":
            return await self.app(scope, receive, send)
        x, loi = await run_in_threadpool(self._ai, yc), None
        if (cach, duong) not in KHONG_CAN:
            if not x:
                loi = 401, "Bạn chưa đăng nhập, hoặc phiên đã hết hạn. Đăng nhập lại rồi làm tiếp."
            elif not self._qua(x, cach, duong):
                loi = 403, self._vi_sao(x, cach, duong)
        if loi:
            if x and cach != "GET":
                await run_in_threadpool(self.tk.ghi_nhat_ky, x["dang_nhap"], "bi_chan", duong[:200])
            return await JSONResponse({"detail": loi[1], "can_vao": loi[0] == 401, "phai_doi": bool(x and x.get("phai_doi"))}, loi[0], {"Cache-Control": "no-store"})(scope, receive, send)
        the, may = DANG_VAO.set(x), None
        if (cach, duong) in NHO_MAY:
            may = {"gui": cookie_parser(yc.headers.get("cookie", "")).get(ten_banh(yc) + "_may"), "moi": None}
        the_may = MAY.set(may)
        try:
            await self.app(scope, receive, self._kem_may(yc, may, send) if may else send)
        finally:
            MAY.reset(the_may)
            DANG_VAO.reset(the)

    @staticmethod
    def _kem_may(yc, may, send):
        """Đăng nhập xong thì gửi về bánh quy nhớ máy. Nó không mở được gì, chỉ cho máy này hạn mức gõ sai riêng, nên đăng xuất vẫn giữ."""
        async def gui(tin):
            if tin["type"] == "http.response.start" and tin["status"] == 200 and may["moi"]:
                r = Response()
                r.set_cookie(ten_banh(yc) + "_may", may["moi"], max_age=int(MAY_QUEN.total_seconds()), path="/api/tai-khoan", httponly=True, samesite="strict", secure=yc.url.scheme == "https")
                tin = {**tin, "headers": [*tin["headers"], *(h for h in r.raw_headers if h[0] == b"set-cookie")]}
            await send(tin)
        return gui

    def _ai(self, yc):
        if gui := yc.headers.get(DAU_KHOA):
            return {"may": True, "ten": "n8n", "dang_nhap": "n8n", "vai": [], "giam_khao": None} if dung_khoa(gui) else None
        return self.tk.cua_phien(cookie_parser(yc.headers.get("cookie", "")).get(ten_banh(yc)))

    @staticmethod
    def _qua(x, cach, duong):
        if x.get("may"):
            return bool(MAY_DOC.fullmatch(duong)) if cach == "GET" else cach == "POST" and duong in MAY_GHI
        if x["phai_doi"]:
            return (cach, duong) in DOI_MK_TRUOC
        if cach == "GET":
            if CHU not in x["vai"] and duong.startswith(CHI_CHU_DOC):
                return False
            return not chi_giam_khao(x) or bool(GIAM_KHAO_DOC.fullmatch(duong))
        return cach == "POST" and duoc_ghi(x["vai"], duong)

    @staticmethod
    def _vi_sao(x, cach, duong):
        if x.get("phai_doi"):
            return "Đặt mật khẩu mới trước khi làm việc khác."
        if x.get("may"):
            return "Khóa của n8n không mở được đường này."
        co = [VAI[v] for v in VAI if v in QUYEN.get(duong, ())] if cach == "POST" else []
        return f"Việc này cần vai {' hoặc '.join([VAI[CHU], *co])}. Bạn đang có vai {', '.join(VAI[v] for v in x['vai'])}."


def ten_banh(yc):
    """Bánh quy không phân biệt cổng, nên tên có số cổng để hai cửa sổ Medaka không đăng xuất lẫn nhau."""
    return f"medaka_{yc.url.port or 80}"
