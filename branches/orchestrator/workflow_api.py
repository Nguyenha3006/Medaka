"""API cho n8n khi dùng thật: nhận hồ sơ, nhận báo cáo, chạy nhánh 1, 2, 3 và lượt "3 hỏi 1". Không có đường nào ghi quyết định thay người.

loi/api.py giữ nguyên để làm mốc khi đo. n8n/run_with_n8n.py và docker-compose.yml mở tệp này; MEDAKA_SO là thư mục sổ chung với màn hình.
Người gọi phải gửi khóa máy (server/access_guard.py), trừ lúc hỏi máy còn chạy không.
"""
import base64
import binascii
import os
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import api  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import access_guard as cua  # noqa: E402
import recheck as hoi_lai  # noqa: E402
import intake as nhan  # noqa: E402
from so_cai import MAC_DINH, LoiSo  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402


api.KHUON |= chuong_trinh.cac_ma()   # n8n cũng chạy được chương trình tự thêm


class Nop(api.YeuCauDoc):
    khuon: str = chuong_trinh.DANG_CHAY
    giu_tep_cu: bool = False


class NopBaoCao(BaseModel):
    du_an: str = Field(min_length=1, max_length=80)
    ky: str = Field(max_length=60)
    nguoi: str = Field(max_length=120)
    ngay_xet: str
    du_lieu_thu: bool
    tep: list[api.TepB64] = Field(min_length=1, max_length=100)


app = FastAPI(title="Medaka cho n8n", docs_url=None, redoc_url=None)


@app.middleware("http")
async def _khoa(yc, tiep):
    if "MEDAKA_THU" not in os.environ and yc.url.path != "/suc-khoe" and not cua.dung_khoa(yc.headers.get(cua.DAU_KHOA)):
        return JSONResponse({"detail": "Thiếu khóa máy, hoặc khóa đã đổi. Nhập lại luồng vào n8n."}, 401)
    return await tiep(yc)


so = lru_cache(lambda: SoTheoDoi(os.environ.get("MEDAKA_SO") or MAC_DINH))


@app.exception_handler(LoiSo)
def _loi(_, e):
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(chuong_trinh.khuon.LoiKhuon)
def _loi_luat(_, e):
    return JSONResponse({"detail": f"Chưa đọc được bộ luật. {str(e).rstrip('.')}."}, 409)


def _giai(tep):
    try:
        return [(t.ten, base64.b64decode(t.b64, validate=True)) for t in tep]
    except binascii.Error as e:
        raise HTTPException(422, "base64 không hợp lệ") from e


@app.get("/suc-khoe")
def suc_khoe():
    return {"ok": True}


@app.post("/nop")
def nop(yc: Nop):
    return nhan.ho_so(so(), yc.ma, _giai(yc.tep), api._khuon(yc.khuon), yc.giu_tep_cu)


@app.post("/nop-bao-cao")
def nop_bao_cao(yc: NopBaoCao):
    return nhan.bao_cao(so(), yc.du_an, yc.ky, _giai(yc.tep), yc.nguoi, yc.ngay_xet, yc.du_lieu_thu)


@app.post("/nhanh/{n}")
def nhanh(n: int, yc: api.YeuCauNhanh):
    if n not in (1, 2, 3):
        raise HTTPException(404, f"không có nhánh {n} ở đây")
    if yc.khuon != nhan.BAO_CAO:
        api._khuon(yc.khuon)
    return nhan.chay(so(), n, yc.ho_so, yc.phien_ban, yc.khuon)


@app.post("/hoi-lai")
def hoi(yc: api.YeuCauNhanh):
    return hoi_lai.hoi(so(), yc.ho_so, yc.phien_ban)
