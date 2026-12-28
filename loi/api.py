"""API nội bộ cho n8n. Chạy trong thư mục loi: python -m uvicorn api:app --host 127.0.0.1 --port 8016

Luồng chính đi qua sổ hồ sơ: /nop, /nhanh/1, /nhanh/2, /nhanh/3, /phieu, /quyet-dinh. Tệp gốc và sổ nằm ở medaka/du-lieu.
/doc, /doc-ai, /soat để thử nhanh, không ghi gì. Không gửi thư, không loại hồ sơ.
Chỉ /nhanh/1 và /doc-ai gọi AI, với chữ ẩn đã bỏ và email, số điện thoại đã che.
"""
import base64
import binascii
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ai_doc import LoiAI, cho_so, trich_truong
from doc_tep import DOC, cho_ai, doc_tep
from hieu_chinh import hieu_chinh
from kiem import soat

sys.path.insert(0, str(Path(__file__).parents[1] / "khuon"))
import khuon  # noqa: E402
import nhanh  # noqa: E402
from so_cai import LoiSo, SoCai  # noqa: E402

app = FastAPI(title="Medaka", version="0.1")
TOI_DA = 100 * 1024 * 1024
KHUON = {p.stem for p in khuon.THU_MUC.glob("*.json")} - {"nen", "ho-so-gia-lap"}


class HoSo(BaseModel):
    ma: str = Field(min_length=1, max_length=80)
    dong: list[dict]
    so: Optional[list[dict]] = None


class TepB64(BaseModel):
    ten: str
    b64: str


class YeuCauDoc(BaseModel):
    ma: str = Field(min_length=1, max_length=80)
    tep: list[TepB64] = Field(min_length=1, max_length=20)
    khuon: str = "hk-agents"


class YeuCauNhanh(BaseModel):
    ho_so: str = Field(min_length=1, max_length=80)
    phien_ban: int = Field(ge=1)
    khuon: str = "hk-agents"


class YeuCauPhieu(BaseModel):
    ho_so: str = Field(min_length=1, max_length=80)
    phien_ban: Optional[int] = Field(None, ge=1)


class YeuCauQuyetDinh(BaseModel):
    ho_so: str = Field(min_length=1, max_length=80)
    phien_ban: int = Field(ge=1)
    nguoi: str = Field(max_length=120)
    huong: str
    ly_do: str = Field(max_length=5000)


class YeuCauSoat(BaseModel):
    khuon: str = "hk-agents"
    ho_so: list[HoSo] = Field(min_length=1, max_length=500)


class YeuCauCham(BaseModel):
    trong_so: dict[str, float]
    cham: list[dict]
    muc_cao: int = Field(5, ge=2, le=10)


@lru_cache
def so_cai():
    return SoCai()


@app.exception_handler(LoiSo)
def _loi_so(_, e):
    return JSONResponse({"detail": str(e)}, 409)


def _khuon(ma):
    if ma not in KHUON:
        raise HTTPException(404, f"không có khuôn '{ma}'")
    return ma


@app.get("/suc-khoe")
def suc_khoe():
    return {"ok": True, "khuon": sorted(KHUON)}


def _tach(cac_tep):
    """Kiểm từng tệp rồi tách chữ: [(tên, nội dung, các dòng)]."""
    ra = []
    for ten, nd in cac_tep:
        ten = Path(ten or "").name
        if Path(ten).suffix.lower() not in DOC:
            raise HTTPException(415, f"{ten}: chỉ nhận {', '.join(DOC)}")
        if len(nd) > TOI_DA:
            raise HTTPException(413, f"{ten}: lớn hơn 100 MB")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ("tep" + Path(ten).suffix.lower())
            p.write_bytes(nd)
            try:
                ra.append((ten, nd, [{**x, "tep": ten} for x in doc_tep(p)]))
            except Exception as e:
                raise HTTPException(422, f"{ten}: không mở được tệp") from e
    return ra


@app.post("/nop")
def nop(yc: YeuCauDoc):
    """Nhận đủ bộ tệp của một lần nộp, tệp gửi dạng base64. Nộp lại thì thành phiên bản mới; gửi trùng y hệt thì giữ phiên bản cũ."""
    try:
        tep = [(t.ten, base64.b64decode(t.b64, validate=True)) for t in yc.tep]
    except binascii.Error as e:
        raise HTTPException(422, "base64 không hợp lệ") from e
    ma, ma_khuon = yc.ma.strip(), _khuon(yc.khuon)
    phien_ban, moi = so_cai().nop(ma, _tach(tep))
    return {"ho_so": ma, "phien_ban": phien_ban, "moi": moi, "khuon": ma_khuon}


@app.post("/nhanh/{so_nhanh}")
def chay_nhanh(so_nhanh: int, yc: YeuCauNhanh):
    chay = {1: nhanh.chay_1, 2: nhanh.chay_2, 3: nhanh.chay_3}.get(so_nhanh)
    if not chay:
        raise HTTPException(404, f"chưa có nhánh {so_nhanh}")
    return chay(so_cai(), yc.ho_so, yc.phien_ban, _khuon(yc.khuon))


@app.post("/phieu")
def phieu(yc: YeuCauPhieu):
    p = so_cai().phieu(yc.ho_so, yc.phien_ban)
    return {**p, "cho_thu": nhanh.cho_thu(p["phat_hien"])}


@app.post("/quyet-dinh")
def quyet_dinh(yc: YeuCauQuyetDinh):
    return so_cai().quyet_dinh(**yc.model_dump())


@app.post("/doc")
def doc(ma: str = Form(), tep: list[UploadFile] = File()):
    dong = [d for *_, ds in _tach((t.filename, t.file.read(TOI_DA + 1)) for t in tep) for d in ds]
    return {"ma": ma, "dong": dong, "dong_cho_ai": cho_ai(dong)}


@app.post("/doc-ai")
def doc_ai(h: HoSo):
    """AI lỗi thì so = null và có 'loi', để luồng vẫn soát bằng luật và ghi rõ là AI chưa đọc."""
    try:
        kq = trich_truong(h.ma, h.dong)
        return {"ma": h.ma, "dong": h.dong, "truong": kq, "so": cho_so(kq, h.dong), "loi": None}
    except LoiAI as e:
        return {"ma": h.ma, "dong": h.dong, "truong": None, "so": None, "loi": str(e)}
    except (KeyError, TypeError) as e:
        raise HTTPException(422, f"dữ liệu thiếu trường hoặc sai kiểu: {e}") from e


@app.post("/soat")
def soat_ho_so(yc: YeuCauSoat):
    _khuon(yc.khuon)
    if len({h.ma for h in yc.ho_so}) != len(yc.ho_so):
        raise HTTPException(422, "mã hồ sơ bị trùng")
    try:
        return {"khuon": yc.khuon, "ket_qua": soat([h.model_dump() for h in yc.ho_so], yc.khuon)}
    except (KeyError, TypeError) as e:
        raise HTTPException(422, f"dữ liệu thiếu trường hoặc sai kiểu: {e}") from e


@app.post("/hieu-chinh")
def hieu_chinh_giam_khao(yc: YeuCauCham):
    try:
        return hieu_chinh(yc.cham, yc.trong_so, yc.muc_cao)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, str(e)) from e
