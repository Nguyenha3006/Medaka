"""API nội bộ cho n8n. Chạy trong thư mục loi: python -m uvicorn api:app --host 127.0.0.1 --port 8016

Không lưu tệp, không gửi thư, không loại hồ sơ. Chỉ /doc-ai gọi AI, với chữ ẩn đã bỏ và email, số điện thoại đã che.
"""
import base64
import binascii
import sys
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from ai_doc import LoiAI, cho_so, trich_truong
from doc_tep import DOC, cho_ai, doc_tep
from hieu_chinh import hieu_chinh
from kiem import soat

sys.path.insert(0, str(Path(__file__).parents[1] / "khuon"))
import khuon  # noqa: E402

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


class YeuCauSoat(BaseModel):
    khuon: str = "hk-agents"
    ho_so: list[HoSo] = Field(min_length=1, max_length=500)


class YeuCauCham(BaseModel):
    trong_so: dict[str, float]
    cham: list[dict]
    muc_cao: int = Field(5, ge=2, le=10)


@app.get("/suc-khoe")
def suc_khoe():
    return {"ok": True, "khuon": sorted(KHUON)}


def _doc(ma, cac_tep):
    dong = []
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
                dong += [{**x, "tep": ten} for x in doc_tep(p)]
            except Exception as e:
                raise HTTPException(422, f"{ten}: không mở được tệp") from e
    return {"ma": ma, "dong": dong, "dong_cho_ai": cho_ai(dong)}


@app.post("/doc")
def doc(ma: str = Form(), tep: list[UploadFile] = File()):
    return _doc(ma, ((t.filename, t.file.read(TOI_DA + 1)) for t in tep))


@app.post("/doc-json")
def doc_json(yc: YeuCauDoc):
    """Cho n8n: số tệp thay đổi theo từng hồ sơ nên gửi base64 trong JSON."""
    try:
        return _doc(yc.ma, [(t.ten, base64.b64decode(t.b64, validate=True)) for t in yc.tep])
    except binascii.Error as e:
        raise HTTPException(422, "base64 không hợp lệ") from e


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
    if yc.khuon not in KHUON:
        raise HTTPException(404, f"không có khuôn '{yc.khuon}'")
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
