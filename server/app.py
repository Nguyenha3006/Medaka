"""Màn hình Medaka, chạy trên máy này: python server/app.py [tên sổ] [--mo], rồi mở http://127.0.0.1:8020

Tên sổ là một thư mục trong du-lieu/, mở lại đúng tên thì mọi thứ vẫn còn. Mặc định là MEDAKA_TEN_SO trong .env, không có thì là "demo".
Sổ có tên bắt đầu bằng demo được điền sẵn hồ sơ mẫu, sổ tên khác thì trống. --mo: tự mở trình duyệt.
Mở kèm trang nộp cho thí sinh ở http://127.0.0.1:8040 (applicant_portal.py). Bộ luật đã duyệt thì bài nộp tới là máy tự nhận và chạy nhánh 1, 2, 3.
Không gửi thư. Chỉ gọi AI khi có hồ sơ hoặc báo cáo mới, hoặc khi bấm một nút có chữ AI. Email, số điện thoại và tên người máy nhận ra được đã che trước khi gửi.
"""
import base64
import binascii
import hashlib
import html
import mimetypes
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

import applicant_portal as cong_nop
import access_guard as cua
import source_pages as trang_goc
from access_guard import TenNguoi
from slides_to_pdf import DoiNen, libreoffice, ten_pdf
from review_ledger import LoiCanDoc, LoiDaDoi, LoiSo
from accounts import CHU, GIAM_KHAO, PHIEN_DAI, VAI, LoiTaiKhoan, TaiKhoan

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
import management_report as bao_cao  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import rulebook_ledger as so_luat  # noqa: E402
import rulebook_excel as luat_excel  # noqa: E402
import open_round as vong_mo  # noqa: E402
from open_round import MAU_CUA  # noqa: E402
import read_images as doc_anh  # noqa: E402
import call_ai as goi_ai  # noqa: E402
import mailbox_intake as hop_thu  # noqa: E402
import intake as nhan  # noqa: E402
import build_sample_scores as tao_diem_thu  # noqa: E402
import build_sample_reports as tao_du_lieu  # noqa: E402
import build_sample_judges as tao_giam_khao  # noqa: E402
import auto_intake as tiep_nhan  # noqa: E402
import progress as tong  # noqa: E402
import round_report as vong  # noqa: E402
from call_ai import goi_gemini  # noqa: E402
from approval_ledger import BAN  # noqa: E402
from score_sheets import LoiCoPhieu  # noqa: E402
from tracking_ledger import SoTheoDoi  # noqa: E402

TRANG = duong_dan.GIAO_DIEN / "public"
BAN_DUNG = duong_dan.GIAO_DIEN / "dist"   # giao diện mới, dựng từ repo medaka-ui-2 bằng `npm run gop`
mimetypes.add_type("text/javascript", ".js")   # có máy Windows khai .js là text/plain, trình duyệt sẽ không chạy tệp đó
CONG, CONG_NOP = int(os.environ.get("MEDAKA_CONG", 8020)), int(os.environ.get("MEDAKA_CONG_NOP", 8040))
TRONG_DOCKER = bool(os.environ.get("MEDAKA_NGHE"))
Tieng = Literal["vi", "en", "zh"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def dia_chi_mo(cong=CONG):
    """Địa chỉ người dùng gõ vào trình duyệt. Trong Docker, cổng ngoài máy có thể khác cổng Medaka đang nghe."""
    return f"http://127.0.0.1:{os.environ.get('MEDAKA_CONG_NGOAI') or cong}"


class YeuCau(BaseModel):
    ho_so: str = Field(min_length=1, max_length=80)
    phien_ban: int = Field(ge=1)
    nguoi: TenNguoi


class DanhGia(YeuCau):
    canh_bao: str
    ket_qua: str
    so_sai: list[str] = Field(default=[], max_length=50)
    da_xem: str | None = None   # mã đánh giá mà trang đang hiện; không gửi nghĩa là trang chưa thấy ai đánh giá


class ThemLoi(YeuCau):
    tep: str
    trang: int
    noi_dung: str = Field(max_length=1000)
    xu_ly: str


class RutLoi(YeuCau):
    loi: str


class Quyet(YeuCau):
    huong: str
    ly_do: str = Field(max_length=5000)
    vi_sao: str | None = None
    ly_do_cho_qua: str | None = Field(None, max_length=5000)
    thu_may: str | None = None
    thu_duyet: str | None = Field(None, max_length=20000)
    dau: str
    da_doc: list[str] = Field(default=[], max_length=2000)   # các câu ngoài thư mẫu mà người duyệt đã đọc lại


class DuyetBo(YeuCau):
    bam: str


class NapBang(BaseModel):
    nguoi: TenNguoi
    ten: str = Field(max_length=200)
    b64: str = Field(max_length=8_000_000)
    du_lieu_thu: bool
    thay_phieu: bool = False   # người nạp đã được báo là hồ sơ có phiếu giám khảo tự nộp


class HoiDong(YeuCau):
    ket_qua: str
    ly_do: str = Field(max_length=5000)
    nguoi_phu_trach: str = Field(max_length=120)
    phan_hoi: str = Field("", max_length=5000)
    du_lieu_thu: bool
    can_cu_da_xem: str
    quyet_da_xem: str | None


class DuyetThu(BaseModel):
    ho_so: str
    hoi_dong: str
    thu_may: str
    noi_dung: str = Field(max_length=20000)
    nguoi: TenNguoi
    duyet_da_xem: str | None = None
    da_doc: list[str] = Field(default=[], max_length=2000)


class SuaViec(BaseModel):
    viec: str
    nguoi: TenNguoi
    nguoi_phu_trach: str | None = Field(None, max_length=120)
    han: str | None = None
    xong: bool | None = None


class Tep(BaseModel):
    ten: str = Field(max_length=200)
    b64: str = Field(max_length=70_000_000)   # khoảng 50 MB, vì slide có ảnh thường nặng hơn 6 MB


class NopBaoCao(BaseModel):
    ho_so: str
    ky: str = Field(max_length=60)
    nguoi: TenNguoi
    tep: list[Tep] = Field(min_length=1, max_length=100)
    ngay_xet: str
    du_lieu_thu: bool


class NopHoSo(BaseModel):
    ma: str = Field(max_length=80)
    tep: list[Tep] = Field(min_length=1, max_length=20)
    giu_tep_cu: bool = False


class KhongNhan(BaseModel):
    id: str
    nguoi: TenNguoi
    ly_do: str = Field(max_length=2000)


class BoLuatMoi(BaseModel):
    ten: str = Field(max_length=300)
    b64: str = Field(max_length=8_000_000)
    mo: bool = False


class DoiVong(BaseModel):
    so: str = Field(max_length=80)


class NhanBai(KhongNhan):
    ma: str = Field(max_length=80)
    giu_tep_cu: bool = False


class NapThu(BaseModel):
    ho_so: str
    nguoi: TenNguoi


class HoiPhong(YeuCau):
    cau_hoi: str = Field(max_length=2000)


class DuyetLuat(BaseModel):
    bam: str
    nguoi: TenNguoi


class GiamKhao(BaseModel):
    nguoi: TenNguoi
    ten: str = Field(max_length=200)
    don_vi: str = Field("", max_length=300)
    email: str = Field("", max_length=300)
    chuyen_mon: str = Field("", max_length=1000)
    khai_bao: str = Field("", max_length=1000)
    du_lieu_thu: bool


class BoGiamKhao(BaseModel):
    khoa: str
    nguoi: TenNguoi


class Nguoi(BaseModel):
    nguoi: TenNguoi


class NguonChuan(BaseModel):
    tep: str = Field(max_length=200)
    trang: int = Field(ge=1)
    trich: str = Field("", max_length=1000)


class Chuan(BaseModel):
    diem: float
    ly_do: str = Field(max_length=2000)
    nguon: list[NguonChuan] = Field(default=[], max_length=5)


class DatBaiTap(BaseModel):
    ten: str = Field(max_length=200)
    tep: list[Tep] = Field(min_length=1, max_length=5)
    chuan: list[Chuan] = Field(max_length=30)
    bat_buoc: bool
    du_lieu_thu: bool
    nguoi: TenNguoi


class BaiTapSan(BaseModel):
    bat_buoc: bool
    nguoi: TenNguoi


class CaiTap(BaiTapSan):
    bai: str


class NopTap(BaseModel):
    bai: str
    giam_khao: str
    diem: list[float] = Field(max_length=30)
    ghi_chu: list[str] = Field(max_length=30)
    nguoi: TenNguoi


class XemTap(BaseModel):
    lam: str
    y_kien: str = Field("", max_length=2000)
    nguoi: TenNguoi


class DotTien(BaseModel):
    ma: str | None = None
    ten: str = Field(max_length=120)
    tien: float | None = None
    ngay: str = Field("", max_length=10)


class KyBaoCao(BaseModel):
    ten: str = Field(max_length=60)
    han: str = Field("", max_length=10)
    dot: int | None = None
    can_nop: str = Field("", max_length=1000)


class Lich(BaseModel):
    bat_dau: str = Field(max_length=10)
    tien_te: str = Field(max_length=3)
    tong: float | None = None
    dot: list[DotTien] = Field(max_length=20)
    ky: list[KyBaoCao] = Field(max_length=40)


class NhapLich(BaseModel):
    tong: float
    tien_te: str = Field(max_length=3)
    bat_dau: str = Field(max_length=10)


class DuyetLich(BaseModel):
    ho_so: str
    lich: Lich
    ly_do: str = Field("", max_length=2000)
    nguoi: TenNguoi
    lich_da_xem: str | None


class QuyetDot(BaseModel):
    ho_so: str
    dot: str
    viec: str
    ly_do: str = Field("", max_length=2000)
    ngay: str | None = None
    chung_tu: str = Field("", max_length=300)
    nguoi: TenNguoi
    da_xem: str | None
    lich_da_xem: str


class ThuNhac(BaseModel):
    ho_so: str
    ky: str
    thu_may: str
    noi_dung: str = Field(max_length=20000)
    nguoi: TenNguoi
    da_doc: list[str] = Field(default=[], max_length=2000)


class PhieuCham(YeuCau):
    diem: list[float | None] = Field(max_length=30)
    nhan_xet: list[str] = Field(max_length=30)
    quan_he: bool = False


class ChuDauTien(BaseModel):
    dang_nhap: str = Field(max_length=80)
    ten: str = Field(max_length=120)
    mat_khau: str = Field(max_length=400)


class DangNhap(BaseModel):
    dang_nhap: str = Field(max_length=80)
    mat_khau: str = Field(max_length=400)


class DoiMatKhau(BaseModel):
    cu: str = Field(max_length=400)
    moi: str = Field(max_length=400)


class ThemTaiKhoan(BaseModel):
    dang_nhap: str = Field(max_length=80)
    ten: str = Field(max_length=120)
    vai: list[str] = Field(max_length=10)
    giam_khao: str | None = Field(None, max_length=200)


class SuaTaiKhoan(BaseModel):
    id: str = Field(max_length=40)
    vai: list[str] = Field(max_length=10)
    giam_khao: str | None = Field(None, max_length=200)
    nghi: bool = False


class MaTaiKhoan(BaseModel):
    id: str = Field(max_length=40)


class Giao(YeuCau):
    bam: str
    chon: dict[str, str | None] = Field(max_length=100)
    giao_da_xem: str | None = None


class GiaoMot(BaseModel):
    ho_so: str = Field(min_length=1, max_length=80)
    phien_ban: int = Field(ge=1)
    bam: str
    giam_khao: list[str] = Field(max_length=100)


class GiaoVong(BaseModel):
    nguoi: TenNguoi
    ds: list[GiaoMot] = Field(max_length=1000)


def tao_app(thu_muc, goi=goi_gemini, goi_anh=doc_anh.goi_anh, tk=None):
    """goi, goi_anh: hàm gọi AI, bài thử truyền hàm giả vào đây. tk: sổ tài khoản; chỉ bài thử (MEDAKA_THU) mới chạy được khi không có."""
    if tk is None and "MEDAKA_THU" not in os.environ:
        tk = TaiKhoan()
    so, tm, doi_nen = SoTheoDoi(thu_muc), Path(thu_muc), DoiNen(thu_muc)
    app = FastAPI(title="Medaka, người xem lỗi", docs_url=None, redoc_url=None)
    app.state.so, app.state.goi, app.state.tu_nhan, app.state.doc_thu, app.state.cong_nop, app.state.mo_lai = so, (goi, goi_anh), None, None, None, None   # mo_tu_nhan và phần khởi động điền vào
    if tk:
        cua.khoa_may(tao=True)
        app.add_middleware(cua.Cua, tk=tk)
    cong_nop.chan_trang_la(app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.exception_handler(RequestValidationError)
    def _loi_dien(_, e):
        """Không gửi lại thứ bên kia vừa gửi: trong đó có thể có mật khẩu, hoặc NaN mà JSON không viết được."""
        return JSONResponse({"detail": [{k: x[k] for k in ("type", "loc", "msg")} for x in e.errors()]}, 422)

    @app.exception_handler(UnicodeEncodeError)
    def _loi_chu(_, e):
        return JSONResponse({"detail": "Có ký tự hỏng trong phần vừa gửi. Gõ lại rồi thử tiếp."}, 422)

    @app.exception_handler(LoiTaiKhoan)
    def _loi_tai_khoan(_, e):
        return JSONResponse({"detail": str(e)}, e.ma)

    @app.exception_handler(LoiSo)
    async def _loi(yc: Request, e):
        if yc.method == "POST" and not isinstance(e, (LoiDaDoi, LoiCanDoc, LoiCoPhieu)):   # ba loại này chỉ là "đọc lại rồi bấm", không phải làm sai bước
            try:
                than = await yc.json()
            except ValueError:
                than = {}
            than = than if isinstance(than, dict) else {}
            if x := cua.DANG_VAO.get():
                than["nguoi"] = x["ten"]
            await run_in_threadpool(so.ghi_tu_choi, yc.url.path, than, str(e))
        return JSONResponse({"detail": str(e), "co_phieu": isinstance(e, LoiCoPhieu), "da_doi": isinstance(e, LoiDaDoi), "can_doc": getattr(e, "cau", None), "vi_sao": getattr(e, "vi_sao", None)}, 409)

    @app.exception_handler(chuong_trinh.khuon.LoiKhuon)
    def _loi_luat(_, e):
        """Có người sửa hỏng tệp luật giữa vòng. Màn hình phải nói rõ là hồ sơ chưa mất."""
        return JSONResponse({"detail": f"Chưa đọc được bộ luật nên màn hình tạm dừng. Hồ sơ và quyết định trong sổ vẫn còn nguyên. {str(e).rstrip('.')}. Sửa tệp rồi tải lại trang."}, 409)

    def pdf(t):
        """PDF để xem của một tệp: chính nó, hoặc bản đã đổi từ slide. None nếu chưa đổi."""
        p = tm / "tep" / t["bam"] if t["ten"].lower().endswith(".pdf") else tm / "slide-pdf" / ten_pdf(t["bam"])
        return str(p) if p.exists() and t["ten"].lower().endswith((".pdf", ".pptx")) else None

    def so_trang(t):
        return trang_goc.so_trang(p) if (p := pdf(t)) else None

    def dem_trang(h, t):
        """Số trang đếm theo phần chữ đã tách, dùng khi chưa có ảnh. Slide nào cũng có ít nhất một dòng, kể cả slide không có chữ."""
        return max((int(m[1]) for d in so.dong(h["ho_so"], h["phien_ban"]) if d["tep"] == t["ten"] and (m := re.match(r"(?:trang|slide) (\d+)", d["vi_tri"] or ""))), default=None)

    def gan_anh(n, trich):
        """Nguồn này có ảnh trang không, và tô vàng chỗ nào trên ảnh."""
        p = pdf({"ten": n["tep"], "bam": n["bam"]}) if n["bam"] and n["trang"] else None
        n["co_anh"], n["to_sang"] = bool(p), trang_goc.to_sang(p, n["trang"], trich) if p and trich else []
        return p

    def ba_tieng(t):
        """Thêm thư nháp ở cả ba thứ tiếng và địa chỉ của đội cho màn hình duyệt thư."""
        if t["thu"]:
            t["thu"]["toi"] = tiep_nhan.mail_doi(so, t["ho_so"])
            t["thu"]["cac"] = so.thu_cac_tieng(t["ho_so"], t)
        return t

    def day_du(h):
        """Thêm chỗ tô sáng, số trang và các hướng được chọn cho màn hình."""
        h["huong"] = so.huong_duoc(h["ho_so"])
        h["thu_cac"] = so.thu_bo_sung(h["ho_so"], h)
        h["nguon_nop"] = n = so.nguon_nop(h["ho_so"], h["phien_ban"])
        if n and not n.get("tiep_nhan") and h["phien_ban"] == 1 and not h["du_an"] and (han := tiep_nhan.han_nop()):   # người tải lên hoặc qua n8n: vẫn so với hạn để người thấy
            n["tiep_nhan"] = {"luc_den": n["luc"], "gio_tu": "may_medaka", "loai_han": "nop", "han": han["luc"].isoformat(), "tre_giay": tiep_nhan.tre(datetime.fromisoformat(n["luc"]), han["luc"])}
        for x in h["canh_bao"]:
            if gy := x.pop("goi_y"):   # máy chưa đọc được số người: mở đúng chỗ có câu nói về số người để người xem tự so
                x["nguon"] = gy
            for n in x["nguon"]:
                gan_anh(n, n["trich"])
        for t in h["tep"]:
            t["so_trang"] = so_trang(t)
            t["so_trang_chu"] = t["so_trang"] or dem_trang(h, t)
            t["doi_slide"] = doi_nen.trang_thai(t["bam"]) if t["ten"].lower().endswith(".pptx") else None
        return h

    def tep(bam):
        t = so.tep_theo_bam(bam)
        if not t or cua.chi_giam_khao() and t["ho_so"] and t["ho_so"] not in cua_giam_khao():
            raise HTTPException(404, "không có tệp này")
        return t

    if (BAN_DUNG / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=BAN_DUNG / "assets"))

    @app.get("/")
    def trang_chu():
        """Giao diện mới. Thiếu bản dựng thì mở màn hình cũ, để máy vẫn dùng được."""
        moi = BAN_DUNG / "index.html"
        return FileResponse(moi if moi.is_file() else TRANG / "old-review.html", headers={"Cache-Control": "no-store"})

    @app.get("/man-hinh-cu")
    def man_hinh_cu():
        return FileResponse(TRANG / "old-review.html", headers={"Cache-Control": "no-store"})

    # --- Tài khoản và phiên đăng nhập

    def toi_la(x):
        """Màn hình cần biết: đã bật đăng nhập chưa, có ai chưa, người đang vào là ai và được bấm gì."""
        return {"can_dang_nhap": bool(tk), "chua_co_ai": bool(tk) and tk.chua_co_ai(), "vai": VAI,
                "toi": x and not x.get("may") and {**{k: x[k] for k in ("dang_nhap", "ten", "vai", "giam_khao", "phai_doi")}, "quyen": cua.quyen_cua(x), "chi_giam_khao": cua.chi_giam_khao(x)}}

    def vao(yc, ma_va_nguoi):
        ma, x = ma_va_nguoi
        ra = JSONResponse(toi_la(x), headers={"Cache-Control": "no-store"})
        ra.set_cookie(cua.ten_banh(yc), ma, max_age=int(PHIEN_DAI.total_seconds()), httponly=True, samesite="strict", secure=yc.url.scheme == "https")
        return ra

    def can_tk():
        if not tk:
            raise HTTPException(404, "Bản chạy thử này không có tài khoản.")
        return tk

    @app.get("/api/toi")
    def toi():
        return JSONResponse(toi_la(cua.DANG_VAO.get()), headers={"Cache-Control": "no-store"})

    @app.post("/api/tai-khoan/dau-tien")
    def chu_dau_tien(yc: Request, th: ChuDauTien):
        return vao(yc, can_tk().tao_chu_dau_tien(**th.model_dump()))

    @app.post("/api/tai-khoan/vao")
    def dang_nhap(yc: Request, th: DangNhap):
        return vao(yc, can_tk().dang_nhap(**th.model_dump()))

    @app.post("/api/tai-khoan/ra")
    def dang_xuat(yc: Request):
        can_tk().dang_xuat(yc.cookies.get(cua.ten_banh(yc)))
        ra = JSONResponse(toi_la(None))
        ra.delete_cookie(cua.ten_banh(yc), httponly=True, samesite="strict")
        return ra

    def id_cua_toi():
        x = cua.DANG_VAO.get()
        if not x or x.get("may"):
            raise HTTPException(401, "Bạn chưa đăng nhập.")
        return x

    @app.post("/api/tai-khoan/doi-mat-khau")
    def doi_mat_khau(yc: Request, th: DoiMatKhau):
        return vao(yc, can_tk().doi_mat_khau(id_cua_toi()["id"], th.cu, th.moi))

    @app.get("/api/tai-khoan")
    def cac_tai_khoan():
        return {"cac": can_tk().cac(), "nhat_ky": tk.nhat_ky(100), "vai": VAI, "giam_khao": [{"khoa": g["khoa"], "ten": g["ten"]} for g in so.cac_giam_khao()], "toi": id_cua_toi()["id"]}

    def gk_co_that(khoa):
        if khoa and not any(g["khoa"] == khoa for g in so.cac_giam_khao()):
            raise LoiTaiKhoan("Không có giám khảo này trong danh sách của vòng đang mở.")

    @app.post("/api/tai-khoan/them")
    def them_tai_khoan(th: ThemTaiKhoan):
        gk_co_that(th.giam_khao if GIAM_KHAO in th.vai else None)
        ma = can_tk().them(th.dang_nhap, th.ten, th.vai, th.giam_khao, id_cua_toi()["dang_nhap"])
        return JSONResponse({"ma_tam": ma, **cac_tai_khoan()}, headers={"Cache-Control": "no-store"})

    @app.post("/api/tai-khoan/sua")
    def sua_tai_khoan(th: SuaTaiKhoan):
        can_tk().sua(th.id, th.vai, th.giam_khao, th.nghi, id_cua_toi()["dang_nhap"])
        return cac_tai_khoan()

    @app.post("/api/tai-khoan/cap-lai")
    def cap_lai_ma(th: MaTaiKhoan):
        if th.id == id_cua_toi()["id"]:
            raise LoiTaiKhoan("Đổi mật khẩu của chính bạn ở mục Đổi mật khẩu.")
        ma = can_tk().cap_lai(th.id, id_cua_toi()["dang_nhap"])
        return JSONResponse({"ma_tam": ma, **cac_tai_khoan()}, headers={"Cache-Control": "no-store"})

    # --- Giám khảo chỉ thấy hồ sơ giao cho mình

    def rieng(ma):
        """Người chỉ có vai giám khảo mở hồ sơ không giao cho mình thì báo như hồ sơ không có."""
        if cua.chi_giam_khao() and ma not in cua_giam_khao():
            raise HTTPException(404, "Hồ sơ này không được giao cho bạn.")
        return ma

    def cua_giam_khao():
        return {x["ho_so"] for x in so.viec_cua_giam_khao(cua.DANG_VAO.get()["giam_khao"])}

    def khoa_cua_toi():
        x = cua.DANG_VAO.get()
        if not x or GIAM_KHAO not in x["vai"]:
            raise HTTPException(403, "Phiếu chấm chỉ mở cho tài khoản có vai Giám khảo.")
        return x["giam_khao"]

    @app.get("/api/phieu")
    def phieu_cua_toi():
        return so.viec_cua_giam_khao(khoa_cua_toi())

    @app.get("/api/phieu/{ma}")
    def mot_phieu(ma: str):
        return so.phieu_cua(ma, khoa_cua_toi())

    @app.post("/api/phieu")
    def nop_phieu(yc: PhieuCham):
        return so.nop_phieu(yc.ho_so, yc.phien_ban, khoa_cua_toi(), yc.diem, yc.nhan_xet, yc.quan_he, yc.nguoi)

    @app.get("/api/tien-do-phieu/{ma}")
    def tien_do_phieu(ma: str):
        return so.tien_do_phieu(ma)

    @app.get("/api/may")
    def may():
        """Máy này đang chạy với gì, để màn hình nói thật cho người dùng: có khóa AI không, đổi được slide không, chương trình nào. Docker cũng hỏi ở đây."""
        if tk and not cua.DANG_VAO.get():
            return {"dang_chay": True}
        return {**goi_ai.trang_thai(), "libreoffice": bool(libreoffice()), "chuong_trinh": chuong_trinh.DANG_CHAY, "so": tm.name}

    @app.get("/api/ho-so")
    def ds():
        if cua.chi_giam_khao():
            return [{"ho_so": x["ho_so"], "ten": x["ten"], "phien_ban": x["phien_ban"], "so_muc": 0, "da_xem": 0, "trang_thai": "dat", "so_canh_bao": 0, "so_nguoi_them": 0, "bao_cao": False} for x in so.viec_cua_giam_khao(khoa_cua_toi())]
        return [{**{k: h[k] for k in ("ho_so", "ten", "phien_ban", "so_muc", "da_xem", "trang_thai")}, "so_canh_bao": len(h["canh_bao"]), "so_nguoi_them": len(h["nguoi_them"]), "bao_cao": bool(h["du_an"])} for h in so.cac_ho_so()]

    @app.get("/api/ho-so/{ma}")
    def mot(ma: str):
        return {**day_du(so.ho_so(ma)), "dia_chi": dia_chi_mo()}   # n8n dùng dia_chi để ghép đường dẫn cho người bấm

    @app.get("/trang/{bam}/{trang}.png")
    def anh(bam: str, trang: int):
        p = pdf(tep(bam))
        if not p or not 1 <= trang <= trang_goc.so_trang(p):
            raise HTTPException(404, "không có trang này")
        return Response(trang_goc.anh(p, trang), media_type="image/png", headers={"Cache-Control": "max-age=86400"})

    @app.get("/api/chu/{bam}/{trang}")
    def chu(bam: str, trang: int):
        """Chữ đã tách của một trang, dùng khi chưa có ảnh trang gốc. Bảng tính không chia trang nên trang 1 là cả tệp, mỗi dòng kèm tên ô."""
        t = tep(bam)
        if t["ten"].lower().endswith(".xlsx"):
            return [f"{d['vi_tri']}: {d['chu']}" for d in so.dong(t["ho_so"], t["phien_ban"]) if trang == 1 and d["tep"] == t["ten"] and d["chu"]]
        return [d["chu"] for d in so.dong(t["ho_so"], t["phien_ban"]) if d["tep"] == t["ten"] and d["chu"] and re.match(rf"(?:trang|slide) {trang}\b", d["vi_tri"])]

    @app.post("/api/danh-gia")
    def danh_gia(yc: DanhGia):
        return day_du(so.danh_gia(**yc.model_dump()))

    @app.post("/api/them-loi")
    def them_loi(yc: ThemLoi):
        return day_du(so.them_loi(**yc.model_dump(), so_trang=so_trang))

    @app.post("/api/rut-loi")
    def rut_loi(yc: RutLoi):
        return day_du(so.rut_loi(**yc.model_dump()))

    @app.post("/api/quyet-dinh")
    def quyet_dinh(yc: Quyet):
        return day_du(so.quyet(**yc.model_dump()))

    # --- Quy trình sau bước xem lỗi

    @app.get("/quy-trinh")
    def trang_quy_trinh():
        return FileResponse(TRANG / "next-steps.html", headers={"Cache-Control": "no-store"})

    @app.get("/chung.{duoi}")
    def chung(duoi: str):
        if duoi not in ("js", "css"):
            raise HTTPException(404, "không có tệp này")
        return FileResponse(TRANG / f"common.{duoi}", headers={"Cache-Control": "no-store"})

    def in_ban(html):
        return Response("<!DOCTYPE html>" + html, media_type="text/html", headers={"Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})

    def ban(ten):
        if ten not in BAN:
            raise HTTPException(404, "không có bản này")
        return ten

    def bo(b):
        return {**{k: b[k] for k in ("ho_so", "ten", "phien_ban", "bam", "trang_thai")}, "duyet": b["duyet"] and {k: b["duyet"][k] for k in ("nguoi", "luc")},
                "tom_tat": b["tom_tat"] and {**{k: b["tom_tat"][k] for k in ("mo_hinh", "luc")}, "so_cau": len(b["tom_tat"]["ket_qua"]["cau"]), "bo": b["tom_tat"]["ket_qua"]["bo"]}}

    @app.get("/api/bo/{ma}")
    def xem_bo(ma: str):
        return bo(so.bo(ma))

    @app.post("/api/ai/tom-tat")
    def ai_tom_tat(yc: NapThu):
        return bo(so.viet_tom_tat(yc.ho_so, yc.nguoi, goi))

    @app.post("/api/ai/thu")
    def ai_thu(yc: NapThu):
        return ba_tieng(so.viet_thu(yc.ho_so, yc.nguoi, goi))

    @app.get("/ban-nhap/{ma}/{ten}")
    def ban_nhap(ma: str, ten: str):
        return in_ban(so.bo(ma)["ban"][ban(ten)])

    @app.get("/giam-khao/{ma}/{ten}")
    def cho_giam_khao(ma: str, ten: str):
        return in_ban(so.bo_cho_giam_khao(rieng(ma))[ban(ten)])

    @app.post("/api/duyet-bo")
    def duyet_bo(yc: DuyetBo):
        return bo(so.duyet_bo(**yc.model_dump()))

    # --- Phòng hồ sơ: trợ lý dẫn giám khảo qua từng trang, giám khảo hỏi thì trả lời kèm trang

    def mo_trang(x):
        """Đi khắp câu trả lời, gắn ảnh trang vào mỗi nguồn và bỏ câu nguyên văn chưa che tên."""
        if isinstance(x, dict):
            if "goc" in x:
                p = gan_anh(x, x.pop("goc"))
                x["moc"] = trang_goc.moc(p, x["trang"], x["to_sang"], x.pop("so", None))
            for v in x.values():
                mo_trang(v)
        elif isinstance(x, list):
            for v in x:
                mo_trang(v)
        return x

    @app.get("/api/phong/{ma}")
    def xem_phong(ma: str):
        p = mo_trang(so.phong(rieng(ma)))
        return {**p, "co_ai": goi_ai.co_khoa(), **goi_ai.noi_gui(), "tep": [{"ten": t["ten"], "bam": t["bam"], "so_trang": so_trang(t), "doi_slide": doi_nen.trang_thai(t["bam"]) if t["ten"].lower().endswith(".pptx") else None} for t in so.ho_so(ma)["tep"]]}

    @app.post("/api/phong/da-hoi")
    def da_hoi(yc: NapThu):
        return mo_trang(so.da_hoi(rieng(yc.ho_so), yc.nguoi))

    @app.post("/api/phong/hoi")
    def hoi_phong(yc: HoiPhong):
        return mo_trang(so.hoi_phong(rieng(yc.ho_so), yc.phien_ban, yc.cau_hoi, yc.nguoi, goi))

    def giai(b64):
        try:
            return base64.b64decode(b64, validate=True)
        except binascii.Error as e:
            raise HTTPException(422, "Tệp gửi lên bị hỏng.") from e

    @app.get("/api/diem/{ma}")
    def diem(ma: str):
        return so.diem(ma)

    @app.post("/api/nap-bang")
    def nap_bang(yc: NapBang):
        return so.nap_bang(yc.ten, giai(yc.b64), yc.nguoi, yc.du_lieu_thu, thay_phieu=yc.thay_phieu)

    def tai_xlsx(noi_dung, ten):
        return Response(noi_dung, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{re.sub(r"[^A-Za-z0-9._-]+", "-", ten)}"'})

    @app.get("/mau-bang-cham/{ma}.xlsx")
    def mau_bang_cham(ma: str, tieng: Tieng = "vi"):
        return tai_xlsx(tao_diem_thu.mau_trong(ma, so.duoc_giao(ma), tieng=tieng), f"bang-cham-{ma}.xlsx")

    @app.get("/mau-giam-khao.xlsx")
    def mau_giam_khao(tieng: Tieng = "vi"):
        return tai_xlsx(tao_giam_khao.mau_trong(tieng), "danh-sach-giam-khao.xlsx")

    @app.post("/api/nap-diem-thu")
    def nap_diem_thu(yc: NapThu):
        """Điểm giả lập có sẵn cho đúng những giám khảo đang được giao, luôn ghi là dữ liệu thử. Không bao giờ đè lên phiếu thật."""
        ds, gk = tao_diem_thu.phieu(yc.ho_so), so.duoc_giao(yc.ho_so)
        return so.nap_bang(f"bang-cham-thu-{yc.ho_so}.xlsx", tao_diem_thu.tao({yc.ho_so: [ds[i % len(ds)] for i in range(len(gk))]}, gk=gk), yc.nguoi, True)

    # --- Mở vòng: duyệt bộ luật, danh sách giám khảo

    @app.get("/mo-vong")
    def trang_mo_vong():
        return FileResponse(TRANG / "open-round.html", headers={"Cache-Control": "no-store"})

    @app.get("/api/luat")
    def luat():
        l = so.luat()
        return {**l, "loi_tep": so_luat.loi_tep(l["khuon"]) if l["trang_thai"] != "da_duyet" else []}

    @app.post("/api/duyet-luat")
    def duyet_luat(yc: DuyetLuat):
        return so.duyet_luat(yc.bam, yc.nguoi)

    @app.get("/api/giam-khao")
    def giam_khao():
        return so.cac_giam_khao()

    @app.post("/api/giam-khao")
    def ghi_giam_khao(yc: GiamKhao):
        return so.ghi_giam_khao([yc.model_dump()], yc.nguoi, yc.du_lieu_thu)

    @app.post("/api/nap-giam-khao")
    def nap_giam_khao(yc: NapBang):
        return so.nap_giam_khao(giai(yc.b64), yc.nguoi, yc.du_lieu_thu)

    @app.post("/api/giam-khao-thu")
    def giam_khao_thu(yc: Nguoi):
        return so.ghi_giam_khao(tao_giam_khao.DS, yc.nguoi, True)

    @app.post("/api/bo-giam-khao")
    def bo_giam_khao(yc: BoGiamKhao):
        return so.bo_giam_khao(yc.khoa, yc.nguoi)

    # --- Lớp tập chấm: chấm thử một bài mẫu, nộp xong mới thấy điểm chuẩn

    def lop(x):
        if x["bai"]:
            for t in x["bai"]["tep"]:
                t["so_trang"] = so_trang(t)
        return x

    @app.get("/api/tap")
    def lop_tap():
        x = lop(so.lop_tap())
        return {**x, "giam_khao": [g for g in x["giam_khao"] if g["khoa"] == khoa_cua_toi()]} if cua.chi_giam_khao() else x

    @app.get("/api/tap/ca-lop")
    def ca_lop_tap():
        return mo_trang(so.ca_lop_tap())

    @app.get("/api/tap/bai-lam/{khoa}")
    def ket_qua_tap(khoa: str):
        cua.khoa_giam_khao(khoa)
        return mo_trang(so.ket_qua_tap(khoa))

    @app.post("/api/tap/bai")
    def dat_bai_tap(yc: DatBaiTap):
        return lop(so.dat_bai(yc.ten, [(t.ten, giai(t.b64), None) for t in yc.tep], [x.model_dump() for x in yc.chuan], yc.bat_buoc, yc.nguoi, yc.du_lieu_thu))

    @app.post("/api/tap/mau-san")
    def dat_mau_san(yc: BaiTapSan):
        return lop(so.dat_mau_san(yc.bat_buoc, yc.nguoi))

    @app.post("/api/tap/cai")
    def cai_tap(yc: CaiTap):
        return lop(so.cai_tap(**yc.model_dump()))

    @app.post("/api/tap/nop")
    def nop_tap(yc: NopTap):
        cua.khoa_giam_khao(yc.giam_khao)
        return mo_trang(so.nop_tap(**yc.model_dump()))

    @app.post("/api/tap/xem")
    def xem_xong_tap(yc: XemTap):
        if (x := cua.DANG_VAO.get()) and CHU not in x["vai"] and so.ket_qua_tap(khoa_cua_toi())["id"] != yc.lam:
            raise HTTPException(403, "Bạn chỉ mở được bài tập chấm của chính mình.")
        return mo_trang(so.xem_xong_tap(**yc.model_dump()))

    # --- Phân công giám khảo

    @app.get("/api/phan-cong-vong")
    def xem_phan_cong_vong():
        return so.goi_y_vong()

    @app.post("/api/phan-cong-vong")
    def phan_cong_vong(yc: GiaoVong):
        return so.giao_vong([x.model_dump() for x in yc.ds], yc.nguoi)

    @app.get("/api/phan-cong/{ma}")
    def xem_phan_cong(ma: str):
        return so.phan_cong(ma)

    @app.post("/api/phan-cong")
    def phan_cong(yc: Giao):
        return so.giao(**yc.model_dump())

    @app.get("/api/thong-bao/{ma}")
    def thong_bao(ma: str):
        return ba_tieng(so.thong_bao(ma))

    @app.post("/api/hoi-dong")
    def hoi_dong(yc: HoiDong):
        return ba_tieng(so.ghi_hoi_dong(**yc.model_dump()))

    @app.post("/api/duyet-thu")
    def duyet_thu(yc: DuyetThu):
        return ba_tieng(so.duyet_thu(**yc.model_dump()))

    @app.get("/api/viec")
    def viec():
        return so.viec_theo_doi()

    @app.post("/api/viec")
    def sua_viec(yc: SuaViec):
        return ba_tieng(so.sua_viec(**yc.model_dump()))

    @app.get("/api/theo-doi/{ma}")
    def theo_doi(ma: str):
        return so.theo_doi(ma)

    def nhan_bao_cao(du_an, ky, tep, nguoi, ngay_xet, thu):
        """Báo cáo đi lại đúng nhánh 1, 2, 3 như hồ sơ, rồi chờ người xem lỗi. Nộp trùng y hệt thì không chạy lại."""
        b = nhan.bao_cao(so, du_an, ky, tep, nguoi, ngay_xet, thu)
        if so.ho_so(b["ho_so"])["may_chua_xong"]:
            nhan.ca_ba(so, b["ho_so"], b["phien_ban"], b["khuon"], goi, goi_anh)
        return b

    @app.post("/api/nop-ho-so")
    def nop_ho_so(yc: NopHoSo):
        """Nộp thẳng trên màn hình khi không dùng n8n: cũng chạy nhánh 1, 2, 3 rồi 3 hỏi 1 như luồng n8n."""
        return chay_moi(nhan.ho_so(so, yc.ma, [(t.ten, giai(t.b64)) for t in yc.tep], chuong_trinh.DANG_CHAY, yc.giu_tep_cu, "man_hinh"))

    def chay_moi(n):
        nhan.ca_ba(so, n["ho_so"], n["phien_ban"], n["khuon"], goi, goi_anh)
        return {**n, "ai": so.phieu(n["ho_so"], n["phien_ban"])["lan_chay"]["1"]["loi"]}

    # --- Đổi bộ luật bằng cách mở vòng mới. Vòng đang chạy thì không sửa được luật của nó.

    @app.get("/mau-bo-luat.xlsx")
    def mau_bo_luat(ma: str | None = None, tieng: Tieng = "vi"):
        """Điền sẵn bộ luật đang chạy, hoặc của một chương trình khác có sẵn trên máy."""
        if ma and ma not in chuong_trinh.cac_ma():
            raise HTTPException(404, "không có chương trình này")
        return Response(luat_excel.mau(ma, tieng), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="mau-bo-luat.xlsx"', "Cache-Control": "no-store"})

    @app.get("/api/cac-vong")
    def cac_vong():
        return {"dang": tm.name, "cac": luat_excel.cac_vong()}

    @app.post("/api/bo-luat")
    def bo_luat_moi(yc: BoLuatMoi):
        kq = luat_excel.tai_len(yc.ten, giai(yc.b64), yc.mo)
        return {**kq, "da_mo": (da := yc.mo and not kq["loi"]), "tu_mo_lai": da and mo_lai()}

    @app.post("/api/doi-vong")
    def doi_vong(yc: DoiVong):
        luat_excel.doi_vong(yc.so)
        return {"tu_mo_lai": mo_lai()}

    def mo_lai():
        """Bộ luật đọc một lần lúc khởi động, nên đổi vòng thì máy chủ tự tắt và mở lại. False: người phải tự làm việc đó."""
        if app.state.mo_lai:
            app.state.mo_lai()
        return bool(app.state.mo_lai)

    # --- Bài nộp máy tự nhận

    @app.get("/api/tiep-nhan")
    def bai_nop():
        """Mọi bài nộp đã tới: đúng hạn, trễ hạn, cần người xem. chay: phần tự nhận có đang chạy không."""
        s = app.state
        return {**tiep_nhan.xem(so), "cong_nop": s.cong_nop, "chay": bool(s.tu_nhan and s.tu_nhan.is_alive()), "loi": s.tu_nhan and s.tu_nhan.loi, "hop_thu": s.doc_thu and s.doc_thu.tinh_trang(), "co_ai": goi_ai.co_khoa()}

    @app.post("/api/tiep-nhan/nhan")
    def nhan_bai(yc: NhanBai):
        tiep_nhan.nhan_bai(so, **yc.model_dump())
        return bai_nop()

    @app.post("/api/tiep-nhan/khong-nhan")
    def khong_nhan(yc: KhongNhan):
        tiep_nhan.khong_nhan(so, **yc.model_dump())
        return bai_nop()

    @app.get("/tep-nop/{id}/{bam}")
    def tep_nop(id: str, bam: str):
        """Tải tệp của một bài chưa vào sổ, để người mở xem trước khi quyết."""
        if t := next((t for t in tiep_nhan.goc(so, id) if t["bam"] == bam), None):
            return tai_ve(t["ten"], bam)
        raise HTTPException(404, "không có tệp này")

    def tai_ve(ten, bam):
        return FileResponse(tm / "tep" / bam, media_type="application/octet-stream", filename=ten, headers={"X-Content-Type-Options": "nosniff"})

    @app.get("/tep-goc/{ma}/{bam}")
    def tep_goc(ma: str, bam: str):
        """Tải tệp gốc đội đã gửi, kể cả tệp máy bỏ qua như video. Chỉ tải về, không mở trong trình duyệt."""
        for n in so.cac_nguon_nop():
            for t in (*n["tep"], *n["bo_qua"]) if n["ho_so"] == ma else ():
                if bam in (t.get("bam_goc"), t.get("bam")) and (tm / "tep" / bam).is_file():
                    return tai_ve(t.get("ten_goc") or t["ten"], bam)
        raise HTTPException(404, "không có tệp này")

    @app.post("/api/nop-bao-cao")
    def nop_bao_cao(yc: NopBaoCao):
        return nhan_bao_cao(yc.ho_so, yc.ky, [(t.ten, giai(t.b64)) for t in yc.tep], yc.nguoi, yc.ngay_xet, yc.du_lieu_thu)

    @app.post("/api/bao-cao-thu")
    def nop_bao_cao_thu(yc: NapThu):
        """Báo cáo giả có sẵn cho B02, B03, B04; luôn ghi là dữ liệu thử, xét ở một ngày giả lập."""
        if yc.ho_so not in tao_du_lieu.DU_AN:
            raise LoiSo("Báo cáo giả chỉ có cho B02, B03 và B04.")
        ky = next((k["ten"] for k in so.lich(yc.ho_so)["ky"] if not k["bao_cao"]), tao_du_lieu.KY[yc.ho_so])   # có lịch thì nộp cho kỳ đang chờ, để thử được cả đợt tiền
        return nhan_bao_cao(yc.ho_so, ky, tao_du_lieu.co_san(yc.ho_so), yc.nguoi, tao_du_lieu.NGAY_XET.isoformat(), True)

    @app.post("/api/ai/bao-cao")
    def ai_bao_cao(yc: NapThu):
        return so.ai_doc_bao_cao(yc.ho_so, yc.nguoi, goi)

    @app.get("/mau-theo-doi/{ma}.xlsx")
    def mau_theo_doi(ma: str, tieng: Tieng = "vi"):
        return Response(tao_du_lieu.mau_trong(so.theo_doi(ma), so.lich(ma), tieng), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="theo-doi-{re.sub(r"[^A-Za-z0-9-]", "-", ma)}.xlsx"', "Cache-Control": "no-store"})

    # --- Lịch báo cáo và đợt tiền. Medaka chỉ tính hạn và ghi lại điều người quyết, không chuyển tiền

    @app.get("/api/dot-tien")
    def dot_tien():
        return so.cac_lich()

    @app.get("/api/dot-tien/{ma}")
    def dot_tien_mot(ma: str):
        return so.lich(ma)

    @app.post("/api/dot-tien/nhap")
    def nhap_lich(yc: NhapLich):
        return so.nhap_lich(**yc.model_dump())

    @app.post("/api/dot-tien/lich")
    def duyet_lich(yc: DuyetLich):
        return so.duyet_lich(**yc.model_dump())

    @app.post("/api/dot-tien/quyet")
    def quyet_dot(yc: QuyetDot):
        return so.quyet_dot(**yc.model_dump())

    @app.post("/api/dot-tien/nhac")
    def duyet_nhac(yc: ThuNhac):
        return so.duyet_nhac(**yc.model_dump())

    @app.get("/api/tong")
    def tong_the():
        return [] if cua.chi_giam_khao() else tong.tat_ca(so)

    @app.get("/api/qua-buoc/{ma}/{buoc}")
    def qua_buoc(ma: str, buoc: str, phien_ban: int | None = None):
        if buoc not in tong.BUOC:
            raise HTTPException(404, "không có bước này")
        return tong.qua_buoc(so, ma, buoc, phien_ban)

    @app.get("/bao-cao")
    def trang_bao_cao():
        if not (html := bao_cao.lap(so.cac_du_an())):
            raise LoiSo("Chưa có dự án nào nạp bảng theo dõi.")
        return in_ban(html)

    @app.get("/api/vong")
    def ca_vong():
        return vong.lay(so)

    @app.get("/bao-cao-vong")
    def trang_bao_cao_vong():
        if not (html := vong.bao_cao(so)):
            raise LoiSo("Chưa có hồ sơ nào trong sổ.")
        return in_ban(html)

    @app.get("/bang-so-sanh.xlsx")
    def bang_so_sanh(tieng: Tieng = "vi"):
        return Response(vong.bang_tinh(so, tieng), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="so-sanh-ho-so.xlsx"', "Cache-Control": "no-store"})

    return app


def mo_tu_nhan(app, nghe="127.0.0.1", cong=CONG_NOP):
    """Mở trang nộp cho thí sinh, bắt đầu ngó hộp nhận, và đọc hộp thư nếu .env có tài khoản. Trả địa chỉ trang nộp."""
    s = app.state
    if not TRONG_DOCKER:
        cong = cong_trong(cong)
    s.may_nop = uvicorn.Server(uvicorn.Config(cong_nop.tao_cong(s.so), host=nghe, port=cong, log_level="warning", timeout_graceful_shutdown=5))
    s.luong_nop = threading.Thread(target=s.may_nop.run, daemon=True, name="cong-nop")
    s.luong_nop.start()
    s.cong_nop = f"http://127.0.0.1:{os.environ.get('MEDAKA_CONG_NOP_NGOAI') or cong}"
    if ch := hop_thu.cau_hinh():
        s.doc_thu = hop_thu.DocThu(s.so, ch)
        s.doc_thu.start()
    s.tu_nhan = tiep_nhan.TuNhan(s.so, *s.goi)
    s.tu_nhan.start()
    return s.cong_nop


def chay(app, nghe, cong):
    """Chạy tới khi người tắt. Người đổi vòng thì đóng gọn mọi luồng rồi mở lại trên đúng các cổng cũ."""
    s, may = app.state, uvicorn.Server(uvicorn.Config(app, host=nghe, port=cong, log_level="warning", timeout_graceful_shutdown=5))
    doi = threading.Event()

    def tat():
        doi.set()
        may.should_exit = True
    s.mo_lai = lambda: threading.Timer(0.5, tat).start()   # chờ câu trả lời về tới trình duyệt đã
    may.run()
    if not doi.is_set():
        return
    s.may_nop.should_exit = True
    for t in (x for x in (s.tu_nhan, s.doc_thu) if x):
        t.dung.set()
        t.join(120)   # máy đang đọc dở một bài thì đợi xong bài đó
    s.luong_nop.join(15)
    os.environ |= {"MEDAKA_CONG": str(cong), "MEDAKA_CONG_NOP": str(s.may_nop.config.port)}
    lenh = [sys.executable, *(x for x in sys.orig_argv[1:] if x not in sys.argv[1:])]   # đúng lệnh cũ, bỏ --mo và tên sổ
    if sys.platform == "win32":
        sys.exit(subprocess.call(lenh))
    os.execv(sys.executable, lenh)


def dung_demo(dich):
    """Sổ và slide đã đổi lấy từ mau/demo; tệp gốc lấy từ mau/moi/ho-so, phải đúng mã băm ghi trong sổ."""
    tam = dich.with_name(dich.name + ".tam")
    shutil.rmtree(tam, ignore_errors=True)
    tam.mkdir(parents=True)
    shutil.copyfile(duong_dan.DEMO / "so.db", tam / "so.db")
    for d in ("slide-pdf", "hop-nhan", "doi"):   # hop-nhan: một email giả lập để thử nhận hồ sơ; doi: bản PDF của tệp Word trong email đó
        shutil.copytree(duong_dan.DEMO / d, tam / d)
    (tam / "tep").mkdir()
    c = sqlite3.connect(tam / "so.db")
    try:
        tep = c.execute("SELECT DISTINCT ho_so, ten, bam FROM tep").fetchall()
    finally:
        c.close()
    for ma, ten, bam in tep:
        nd = (duong_dan.HO_SO_MAU / ma / ten).read_bytes()
        if hashlib.sha256(nd).hexdigest() != bam:
            raise SystemExit(f"DỪNG: mau/moi/ho-so/{ma}/{ten} đã khác bản ghi trong sổ demo")
        (tam / "tep" / bam).write_bytes(nd)
    tam.rename(dich)


def ten_so():
    """Sổ mở khi người dùng không nói tên."""
    v = vong_mo.dang_mo()
    return v["so"] if v["chuong_trinh"] == chuong_trinh.DANG_CHAY else chuong_trinh.DANG_CHAY


def chuan_bi(ten=None):
    ten = ten or ten_so()
    if not re.fullmatch(r"[\w-]{1,40}", ten):
        raise SystemExit(f"Tên sổ “{ten}” chưa dùng được. Tên sổ chỉ gồm chữ, số và dấu gạch, dài tối đa 40 ký tự, ví dụ vong-1. Tên này ghi ở MEDAKA_TEN_SO trong .env.")
    try:
        so_luat.gom(chuong_trinh.DANG_CHAY)
    except (chuong_trinh.khuon.LoiKhuon, LoiSo) as e:
        raise SystemExit(f"{str(e).rstrip('.')}. " + (f"Vòng này được chọn ở màn hình Mở vòng; xóa tệp {vong_mo.TEP} thì Medaka mở lại vòng ghi trong .env." if vong_mo.dang_mo() != vong_mo.goc() else "Chương trình đang chọn ghi ở MEDAKA_CHUONG_TRINH trong .env.") + " Hồ sơ trong các sổ vẫn còn nguyên.") from e
    dich, la_demo = duong_dan.DU_LIEU / ten, ten.lower().startswith("demo")
    if la_demo and chuong_trinh.DANG_CHAY != MAU_CUA:
        raise SystemExit(f"Sổ {ten} chỉ có hồ sơ mẫu của chương trình {MAU_CUA}, còn .env đang chọn {chuong_trinh.DANG_CHAY}. Đặt tên sổ khác, không bắt đầu bằng demo.")
    if la_demo and not dich.exists():
        dung_demo(dich)
    dich.mkdir(parents=True, exist_ok=True)
    return dich


def _dang_nghe(cong):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", cong)) == 0


def cong_trong(dau):
    """Cửa sổ demo trước còn mở thì dùng cổng kế tiếp."""
    for cong in range(dau, dau + 20):
        if not _dang_nghe(cong):
            return cong
    raise SystemExit("Đang có quá nhiều cửa sổ Medaka mở. Đóng bớt rồi thử lại.")


def mo_trinh_duyet(dia_chi, cong):
    for _ in range(100):
        if _dang_nghe(cong):
            webbrowser.open(dia_chi)
            return
        time.sleep(0.1)


def loi_chao(demo=True):
    o, ly_do = goi_ai.noi_gui(), goi_ai.vi_sao_khong()
    if o["tai_cho"]:
        return f"AI chạy ngay trên máy này ({o['ten_ai']}): nội dung hồ sơ bạn nộp không gửi đi đâu."
    if o["noi_ai"]:
        return f"AI đang bật: nội dung hồ sơ bạn nộp sẽ được gửi tới {o['ten_ai']} để AI đọc."
    chi_may = f"{'5 hồ sơ mẫu đã được AI đọc sẵn, ' if demo else ''}hồ sơ bạn nộp chỉ có phần máy kiểm."
    return f"Chưa có khóa AI: {chi_may} Muốn dùng AI thì điền khóa AI vào .env." if ly_do == goi_ai.CHUA_CO_KHOA else f"Chưa bật được AI: {ly_do}. Trong lúc này, {chi_may}"


def bao_chua_mo_duoc(loi):
    """Docker chạy ở nền nên câu báo lỗi chỉ nằm trong log, người dùng thấy mỗi chữ "unhealthy". Mở một trang nói rõ lý do thay cho Medaka."""
    app, trang = FastAPI(docs_url=None, redoc_url=None), (
        '<!DOCTYPE html><html lang="vi"><meta charset="utf-8"><title>Medaka chưa mở được</title><body style="font:16px/1.6 system-ui;max-width:640px;margin:12vh auto;padding:0 20px;color:#2b2440">'
        f'<h1 style="font-size:24px">Medaka chưa mở được</h1><p>{html.escape(loi)}</p><p>Sửa xong thì chạy lại lệnh này trong thư mục <code>medaka</code>, rồi tải lại trang:</p>'
        '<pre style="background:#f3f0fa;padding:12px;border-radius:8px">docker compose up --build -d</pre>')

    @app.get("/api/may")   # Docker hỏi địa chỉ này để biết đã mở xong chưa
    def may():
        return {"chua_mo_duoc": loi}

    @app.get("/{duong:path}")
    def moi_trang(duong: str):
        return Response(trang, 503, media_type="text/html", headers={"Cache-Control": "no-store"})
    return app


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    # Trong Docker phải nghe mọi địa chỉ của vùng chứa; compose chỉ mở cổng đó ở 127.0.0.1 của máy.
    nghe, mo = os.environ.get("MEDAKA_NGHE", "127.0.0.1"), "--mo" in sys.argv
    try:
        d = chuan_bi(next((x for x in sys.argv[1:] if not x.startswith("-")), None))
    except SystemExit as e:
        if not TRONG_DOCKER:
            raise
        print(f"Chưa mở được Medaka: {e}\nLý do này cũng hiện ở {dia_chi_mo()}", flush=True)
        uvicorn.run(bao_chua_mo_duoc(str(e)), host=nghe, port=CONG, log_level="warning")
        sys.exit(1)
    cong = cong_trong(CONG) if mo else CONG
    app = tao_app(d)
    if mo:
        threading.Thread(target=mo_trinh_duyet, args=(dia_chi_mo(cong), cong), daemon=True).start()
    if cong != CONG:
        print(f"Cổng {CONG} đang bận, có thể một cửa sổ Medaka khác còn mở, nên lần này Medaka dùng cổng {cong}.")
    nop = mo_tu_nhan(app, nghe)
    print(f"Mở {dia_chi_mo(cong)}  (sổ: {d.name}, dữ liệu ở {d})\nTrang nộp cho thí sinh: {nop}\n{loi_chao(d.name.lower().startswith('demo'))}\n{'Dừng: docker compose down.' if TRONG_DOCKER else 'Đóng cửa sổ này hoặc bấm Ctrl+C để dừng.'} Dữ liệu vẫn còn cho lần sau.", flush=True)
    chay(app, nghe, cong)
