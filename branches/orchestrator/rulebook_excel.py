"""Bộ luật dạng Excel: ban tổ chức tải mẫu, sửa theo thể lệ của mình rồi tải lên. Máy đổi thành tệp chương trình và kiểm bằng chuong_trinh.kiem_tep.

Mẫu tải về điền sẵn bộ luật đang chạy, để người điền thấy mỗi ô trông thế nào.
"""
import io
import json
import re
import sqlite3
import sys
import threading
import unicodedata
from datetime import date, datetime, time
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import sheet_languages as bang_tieng  # noqa: E402
import programmes as chuong_trinh  # noqa: E402
import intake_channels as kenh  # noqa: E402
import build_pack as lap_ban  # noqa: E402
import payment_schedule as lich  # noqa: E402
import open_round as vong_mo  # noqa: E402
from so_cai import LoiSo  # noqa: E402

khuon = chuong_trinh.khuon
# nhãn ở cột A -> (mục, ô, kiểu, lời dặn)
CHUNG = {
    "Tên chương trình": (None, "ten", str, "Tên thí sinh sẽ thấy trên trang nộp"),
    "Mã chương trình": (None, "id", str, "Chữ thường không dấu, số và dấu gạch, ví dụ quy-truong-toi-2027. Mỗi vòng một mã riêng"),
    "Tài liệu thể lệ": (None, "tai_lieu", str, "Tên văn bản ban hành, để ai cũng tra lại được"),
    "Giờ chốt nhận bài": ("nhan-ho-so", "gio_nop", "gio", "Giờ:phút trong ngày hạn nộp ở thẻ Mốc"),
    "Múi giờ": ("nhan-ho-so", "mui_gio", "mui", "+08:00 cho Hong Kong, +07:00 cho Việt Nam"),
    "Số lần được bổ sung": ("van-hanh", "bo_sung_lan", int, "Đội thiếu giấy tờ thì được nộp thêm mấy lần"),
    "Số ngày cho mỗi lần bổ sung": ("van-hanh", "bo_sung_ngay", int, ""),
    "Cho AI đọc trang chỉ có ảnh": ("van-hanh", "ai_doc_anh", bool, "Có hoặc Không. Ảnh không che được tên, email và số điện thoại"),
    "Số giám khảo ít nhất": ("cham-diem", "so_giam_khao_toi_thieu", int, "Cho mỗi hồ sơ"),
    "Bàn lại khi một tiêu chí lệch quá (%)": ("cham-diem", "lech_tieu_chi_phan_tram", int, "Phần trăm của điểm tối đa"),
    "Bàn lại khi tổng điểm lệch quá": ("cham-diem", "lech_tong", int, "Số điểm trên thang 100"),
    "Gửi phản hồi cho đội không được chọn": ("thong-bao", "gui_phan_hoi", bool, "Có hoặc Không"),
    "Đội được chọn xác nhận trong (ngày)": ("thong-bao", "xac_nhan_ngay", int, ""),
    "Đội khác hỏi lại trong (ngày)": ("thong-bao", "hoi_lai_ngay", int, ""),
}
# Phần cấp tiền, không bắt buộc: cuộc thi không cấp tiền thì để trống, tệp làm từ mẫu cũ không có các thẻ này vẫn đọc được.
TIEN = {"Loại tiền": ("tien_te", "Ba chữ, ví dụ VND hoặc HKD. Để trống nếu chương trình không cấp tiền"), "Tổng tiền mỗi dự án": ("tong", "Chỉ ghi số. Để trống nếu mỗi dự án một số khác nhau")}
THE_TIEN = {"Đợt tiền": ("Tên đợt", "Phần trăm", "Chi sau mấy tháng từ ngày bắt đầu", "Ở đâu trong thể lệ"), "Kỳ báo cáo": ("Tên kỳ", "Hạn nộp, sau mấy tháng", "Mở đợt tiền nào", "Đội phải nộp gì, cách nhau bằng dấu ;", "Ở đâu trong thể lệ")}
DIEU_KIEN = {"Số người tối đa": "so_thanh_vien", "Phải có slide .pptx": "co_de_an_ppt", "Phải có link video demo": "co_video_demo"}
THE = {"Điều kiện": ("Điều kiện", "Giá trị", "Câu ghi trong thư cho đội", "Ở đâu trong thể lệ"), "Phần bắt buộc": ("Tên phần", "Các cách gọi khác, cách nhau bằng dấu ;", "Ở đâu trong thể lệ"),
       "Tiêu chí": ("Tiêu chí", "Điểm tối đa", "Chấm điều gì", "Ở đâu trong thể lệ", "Bằng chứng đặt cạnh, cách nhau bằng dấu ;"), "Mốc": ("Tên mốc", "Ngày", "Là hạn nộp bài", "Ở đâu trong thể lệ")}
TEN_BC = {**lap_ban.TEN, "demo_video": "Video demo"}
CAN_XEP = [*dict.fromkeys([*lap_ban.Y_CHINH, *lap_ban.SO_LIEU, "budget", "demo_video"])]
# Chỗ bỏ trống ở cột bằng chứng thì đoán theo tên tiêu chí. Chỉ để giám khảo tìm cho nhanh, không ảnh hưởng điểm.
DOAN = [("tong_kinh_phi|kinh phi|ngan sach|chi phi|tai chinh|kinh doanh|thuong mai|經費|預算|開支|商業|市場|thi truong|budget|cost|market|business|commercial", ("total_budget", "budget", "price_per_month", "monthly_revenue", "annual_revenue")),
        ("doi ngu|團隊|人手|nhan su|nang luc|team|capab", ("so_thanh_vien", "launch_date")), ("van de|問題|需要|需求|nhu cau|thuc trang|problem|need|pain|relevan", ("pain_points",)),
        ("giai phap|技術|科技|創新|方案|做法|cach lam|cong nghe|ky thuat|doi moi|sang tao|solution|techn|innovat", ("technical_solution", "accuracy")),
        ("ket qua|成果|成效|影響|試驗|tac dong|hieu qua|trien khai|thu nghiem|impact|outcome|result|traction|implement", ("expected_outcomes", "pilot_weeks", "active_users", "registered_users", "partner_schools", "classrooms", "demo_video"))]


def _tran(x):
    s = unicodedata.normalize("NFD", str(x or "").lower().replace("đ", "d"))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _slug(x, cu=()):
    goc = re.sub(r"[^a-z0-9]+", "_", _tran(x)).strip("_")[:40] or "muc"
    ra, i = goc, 2
    while ra in cu:
        ra, i = f"{goc}_{i}", i + 1
    return ra


# --- Mẫu để tải về

def mau(ma=None, tieng="vi"):
    ma = ma or chuong_trinh.DANG_CHAY
    k, nhan = khuon.nap(ma), chuong_trinh.nhan_ho_so(ma)
    muc = {t: chuong_trinh.muc(t, ma) or {} for t in ("van-hanh", "cham-diem", "thong-bao")} | {"nhan-ho-so": nhan}
    chung = {"ten": k["ten"], "id": "", "tai_lieu": khuon.doc(ma).get("nguon", {}).get("tai_lieu", "")}
    co = lambda x: "Có" if x is True else "Không" if x is False else x  # noqa: E731
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Thông tin"
    ws.append(["Mục", "Điền ở đây", "Lời dặn"])
    for ten, (m, o, _, dan) in CHUNG.items():
        ws.append([ten, co(chung[o] if m is None else muc[m].get(o)), dan])
    lt = chuong_trinh.muc("lich-tien", ma) or {"dot": [], "ky": []}
    for ten, (o, dan) in TIEN.items():
        ws.append([ten, lt.get(o), dan])
    ws = wb.create_sheet("Điều kiện")
    ws.append(THE["Điều kiện"])
    theo = {q["truong"]: q for q in k["dieu_kien"].values()}
    for ten, t in DIEU_KIEN.items():
        q = theo.get(t)
        ws.append([ten, co(q["gia_tri"]) if q else "Không" if t != "so_thanh_vien" else None, q and q["noi_dung"], q and q["nguon"]])
    for q in theo.values():
        if q["truong"] not in DIEU_KIEN.values():
            so = q["gia_tri"] if type(q["gia_tri"]) in (int, float) else None
            cau = q["noi_dung"] + (f": {so:,}".replace(",", ".") if so and str(so) not in q["noi_dung"] else "")   # “Trần tài trợ mỗi năm (HK$)” phải kèm con số
            ws.append([cau, "Người tự kiểm", cau, q["nguon"]])
    ws = wb.create_sheet("Phần bắt buộc")
    ws.append(THE["Phần bắt buộc"])
    for p in k["phan_bat_buoc"].values():
        ws.append([p["ten"], "; ".join(p["cach_goi"]), p["nguon"]])
    ws = wb.create_sheet("Tiêu chí")
    ws.append(THE["Tiêu chí"])
    for t, x in zip(k["tieu_chi"], chuong_trinh.muc("tieu-chi", ma) or [{}] * len(k["tieu_chi"])):
        ws.append([t["ten"], t["diem"], x.get("y"), t["nguon"], "; ".join(TEN_BC[i] for i in x.get("truong", []))])
    ws, han = wb.create_sheet("Mốc"), chuong_trinh.han_nop(ma)
    ws.append(THE["Mốc"])
    for m in k["moc"]:
        ws.append([m["ten"], date.fromisoformat(m["ngay"]), "x" if han and m["ten"] == han["ten"] else None, m["nguon"]])
    ws = wb.create_sheet("Đợt tiền")
    ws.append(THE_TIEN["Đợt tiền"])
    for x in lt["dot"]:
        ws.append([x["ten"], x["phan_tram"], x["sau_thang"], x.get("nguon")])
    ws = wb.create_sheet("Kỳ báo cáo")
    ws.append(THE_TIEN["Kỳ báo cáo"])
    for x in lt["ky"]:
        ws.append([x["ten"], x["han_thang"], x.get("dot"), x.get("can_nop"), x.get("nguon")])
    for ws in wb:
        for i, c in enumerate(ws[1]):
            c.font, c.fill = Font(name="Arial", bold=True, color="FFFFFF"), PatternFill("solid", fgColor="3D2E6B")
            ws.column_dimensions[c.column_letter].width = (38, 34, 60, 40, 60)[i]
        for hang in ws.iter_rows(min_row=2):
            for c in hang:
                c.font, c.alignment = Font(name="Arial"), Alignment(wrap_text=True, vertical="top")
                if isinstance(c.value, date):
                    c.number_format = "yyyy-mm-dd"
        ws.freeze_panes = "A2"
    for hang in wb["Thông tin"].iter_rows(min_row=2, min_col=2, max_col=2):
        hang[0].fill, hang[0].number_format = PatternFill("solid", fgColor="FFF7D6"), "@"
    ra = io.BytesIO()
    wb.save(ra)
    return bang_tieng.sang(ra.getvalue(), tieng)


# --- Đọc tệp người tải lên

def _co_khong(x):
    return {"co": True, "yes": True, "true": True, "x": True, "是": True, "有": True, "khong": False, "no": False, "false": False, "否": False, "沒有": False, "没有": False}.get(_tran(x))


def _o(x, kieu):
    """Một ô ở thẻ Thông tin, đổi về đúng kiểu. None là không hiểu được."""
    if kieu is str:
        return str(x).strip()
    if kieu is bool:
        return _co_khong(x)
    if kieu is int:
        s = str(x).strip().removesuffix(".0")
        return int(s) if s.isdigit() else None
    if kieu == "gio":
        if isinstance(x, (time, datetime)):
            return f"{x:%H:%M}"
        m = re.fullmatch(r"(\d{1,2})[:hg](\d\d)(?::\d\d)?", str(x).strip())
        return f"{int(m[1]):02d}:{m[2]}" if m else None
    m = re.fullmatch(r"(?:GMT|UTC)?\s*([+-]?)(\d{1,2})(?::?(\d\d))?(?:\.0)?", str(x).strip(), re.I)
    return f"{m[1] or '+'}{int(m[2]):02d}:{m[3] or '00'}" if m else None


def _ngay(x):
    if isinstance(x, datetime):
        return x.date().isoformat()
    if isinstance(x, date):
        return x.isoformat()
    s = str(x or "").strip()
    for dang in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, dang).date().isoformat()
        except ValueError:
            pass
    return None


def _hang(wb, the, loi, bat_buoc=True):
    """Các hàng có chữ của một thẻ: [(số hàng, [ô])]."""
    ws = next((w for w in wb if _tran(w.title) == _tran(the)), None)
    if ws is None and not bat_buoc:
        return []
    if ws is None:
        loi.append(f"Thiếu thẻ “{the}”. Tải lại mẫu rồi điền vào đúng các thẻ có sẵn.")
        return []
    n = len({**THE, **THE_TIEN}.get(the, "abc"))
    ra = [(i, [c.strip() if isinstance(c, str) else c for c in (*h, *[None] * n)][:n]) for i, h in enumerate(ws.iter_rows(min_row=2, max_row=500, max_col=n, values_only=True), 2)]
    return [(i, h) for i, h in ra if any(x not in (None, "") for x in h)]


def _so(x):
    """“45”, “45%”, “45,5” hoặc ô số. None là không hiểu được."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return int(x) if x == int(x) else x
    s = str(x or "").strip().removesuffix("%").strip()
    return int(s) if s.isdigit() else float(s.replace(",", ".")) if re.fullmatch(r"\d+[.,]\d{1,2}", s) else None


def _doc_tien(wb, dien, loi):
    """Mục lich-tien từ hai thẻ Đợt tiền và Kỳ báo cáo, hoặc None nếu bỏ trống cả phần này."""
    dot, ky = _hang(wb, "Đợt tiền", loi, False), _hang(wb, "Kỳ báo cáo", loi, False)
    te, tong = (dien.get(_tran(t)) for t in TIEN)
    if not dot and not ky and te in (None, "") and tong in (None, ""):
        return None
    ra, dau = {"tien_te": str(te or "").strip().upper(), "tong": None if tong in (None, "") else _so(tong), "dot": [], "ky": []}, len(loi)
    if not ra["tien_te"]:
        loi.append("Thẻ Thông tin: “Loại tiền” chưa điền, trong khi có đợt tiền hoặc kỳ báo cáo.")
    if tong not in (None, "") and ra["tong"] is None:
        loi.append(f"Thẻ Thông tin: “Tổng tiền mỗi dự án” ghi “{tong}”, cần một số.")
    if not dot:
        loi.append("Thẻ Đợt tiền chưa có đợt nào.")
    for i, (ten, pt, thang, o) in dot:
        if not ten or (p := _so(pt)) is None or not isinstance(t := _so(0 if thang in (None, "") else thang), int):
            loi.append(f"Thẻ Đợt tiền, hàng {i}: cần tên, phần trăm là một số và số tháng.")
            continue
        ra["dot"].append({"ten": str(ten), "phan_tram": p, "sau_thang": t, **({"nguon": str(o)} if o else {})})
    for i, (ten, thang, mo, can, o) in ky:
        if not ten or not isinstance(t := _so(thang), int):
            loi.append(f"Thẻ Kỳ báo cáo, hàng {i}: cần tên và hạn nộp là số tháng.")
            continue
        ra["ky"].append({"ten": str(ten), "han_thang": t, "dot": str(mo) if mo else None, "can_nop": str(can or ""), **({"nguon": str(o)} if o else {})})
    if ra["dot"] and abs(sum(x["phan_tram"] for x in ra["dot"]) - 1) < 0.001:   # gõ 45% trong Excel thì ô lưu là 0,45
        for x in ra["dot"]:
            x["phan_tram"] = _so(round(x["phan_tram"] * 100, 4))
    if len(loi) == dau:   # còn sai ở mức cả bảng: không đủ 100%, trùng tên, gắn với đợt không có
        loi += lich.loi_mau(ra)
    return ra


def _tach(x):
    return [y.strip() for y in re.split(r"[;；\n]", str(x or "")) if y.strip()]


def doc(noi_dung):
    """(chương trình, các lỗi). Chương trình có đúng dạng của một tệp config/programmes/<mã>.json."""
    kenh.xet_excel(noi_dung)
    try:
        wb = openpyxl.load_workbook(io.BytesIO(noi_dung), data_only=True)
    except Exception as e:   # openpyxl ném nhiều loại lỗi khác nhau khi tệp hỏng hoặc có mật khẩu
        raise LoiSo("Không mở được tệp này. Medaka đọc bộ luật ở tệp .xlsx làm từ mẫu tải về, hoặc tệp .json.") from e
    bang_tieng.ve_viet(wb, {"Thông tin": ["Mục"], **THE, **THE_TIEN}, {"Thông tin": [*CHUNG, *TIEN], "Điều kiện": list(DIEU_KIEN)})
    loi, muc, chung = [], {"van-hanh": {}, "nhan-ho-so": {}, "cham-diem": {"cach_gop": "trung bình", "hieu_chinh_irt": False}, "thong-bao": {}}, {}
    dien = {_tran(h[0]): h[1] for _, h in _hang(wb, "Thông tin", loi)}
    if loi:
        return None, loi
    for ten, (m, o, kieu, _) in CHUNG.items():
        x = dien.get(_tran(ten))
        gt = None if x in (None, "") else _o(x, kieu)
        if gt is None:
            loi.append(f"Thẻ Thông tin: “{ten}” " + ("chưa điền." if x in (None, "") else f"ghi “{x}”, máy không hiểu."))
        (chung if m is None else muc[m])[o] = gt
    nguon = chung["tai_lieu"] or "thể lệ"
    d = {"id": _slug(chung["id"]).replace("_", "-") if chung["id"] else "", "ke_thua": "nen", "ten": chung["ten"] or "", "nguon": {"tai_lieu": nguon, "ban": f"tải lên ngày {date.today():%d/%m/%Y}"}, "cai_dat": {}, "dieu_kien": [], "phan_bat_buoc": [],
         "slide_khac": ["Đội ngũ", "Team", "Demo", "Video demo"], "nhan_video": ["demo video", "video demo", "video giới thiệu"], "tieu_chi": [], "moc": [], "muc": muc}
    biet = {_tran(k): v for k, v in DIEU_KIEN.items()}
    for i, (ten, gt, cau, o) in _hang(wb, "Điều kiện", loi):
        t = biet.get(_tran(ten))
        if t == "so_thanh_vien":
            if gt in (None, "") or _co_khong(gt) is False:
                continue
            if (so := _o(gt, int)) is None:
                loi.append(f"Thẻ Điều kiện, hàng {i}: số người tối đa ghi “{gt}”, cần một số.")
                continue
            d["dieu_kien"].append({"id": t, "truong": t, "so_sanh": "<=", "gia_tri": so, "noi_dung": cau or f"Đội không quá {so} người", "nguon": o or nguon})
        elif t:
            if _co_khong(gt):
                d["dieu_kien"].append({"id": t, "truong": t, "so_sanh": "==", "gia_tri": True, "noi_dung": cau or {"co_de_an_ppt": "Có slide trình bày", "co_video_demo": "Có video demo"}[t], "nguon": o or nguon})
            elif gt not in (None, "") and _co_khong(gt) is None:
                loi.append(f"Thẻ Điều kiện, hàng {i}: ghi “{gt}”, cần Có hoặc Không.")
        else:   # điều kiện khác: máy không tự kiểm được, chỉ nhắc người
            ma = _slug(ten or cau, {q["id"] for q in d["dieu_kien"]})
            d["dieu_kien"].append({"id": ma, "truong": ma, "so_sanh": "==", "gia_tri": True, "noi_dung": cau or ten, "nguon": o or nguon})
    chinh = {ma: {_tran(x) for x in (p["ten"], *p["cach_goi"])} for ma, p in khuon.nap(vong_mo.MAU_CUA)["phan_bat_buoc"].items()}
    for i, (ten, goi, o) in _hang(wb, "Phần bắt buộc", loi):
        if not ten:
            loi.append(f"Thẻ Phần bắt buộc, hàng {i}: thiếu tên phần.")
            continue
        cach, da = list(dict.fromkeys([str(ten), *_tach(goi)])), {p["id"] for p in d["phan_bat_buoc"]}
        ma = next((m for m, x in chinh.items() if m not in da and x & {_tran(c) for c in cach}), None) or _slug(ten, da)
        d["phan_bat_buoc"].append({"id": ma, "ten": str(ten), "nguon": o or nguon, "cach_goi": cach})
    co = {_tran(c) for p in d["phan_bat_buoc"] for c in p["cach_goi"]}
    d["slide_khac"] = [x for x in d["slide_khac"] if _tran(x) not in co]
    nguoc, xep = {_tran(bang_tieng.cau(v, t)): k for k, v in TEN_BC.items() for t in ("en", "zh", "vi")}, []
    for i, (ten, diem, y, o, bc) in _hang(wb, "Tiêu chí", loi):
        so = float(diem) if isinstance(diem, (int, float)) and not isinstance(diem, bool) else _o(diem, int)
        if not ten or so is None:
            loi.append(f"Thẻ Tiêu chí, hàng {i}: cần tên và điểm tối đa là một số.")
            continue
        if la := [x for x in _tach(bc) if _tran(x) not in nguoc]:
            loi.append(f"Thẻ Tiêu chí, hàng {i}: máy không biết bằng chứng “{', '.join(la)}”. Dùng các tên có sẵn trong mẫu, hoặc để trống.")
        d["tieu_chi"].append({"ten": str(ten), "diem": int(so) if so == int(so) else so, "nguon": o or nguon})
        xep.append({"y": str(y or ten), "truong": [nguoc[_tran(x)] for x in _tach(bc) if _tran(x) in nguoc]})
    if xep:
        da = {t for x in xep for t in x["truong"]}
        for mau_, truong in DOAN:
            for t in truong:
                if t not in da and (vao := next((x for x, c in zip(xep, d["tieu_chi"]) if re.search(mau_, _tran(c["ten"]))), None)):
                    vao["truong"].append(t)
                    da.add(t)
        xep[-1]["truong"] += [t for t in CAN_XEP if t not in da]
    muc["tieu-chi"] = xep
    for i, (ten, ngay, la_han, o) in _hang(wb, "Mốc", loi):
        if not ten or not (n := _ngay(ngay)):
            loi.append(f"Thẻ Mốc, hàng {i}: cần tên mốc và ngày, ví dụ 2027-03-31.")
            continue
        d["moc"].append({"ten": str(ten), "ngay": n, "nguon": o or nguon})
        if _co_khong(la_han):
            if muc["nhan-ho-so"].get("moc_nop"):
                loi.append("Thẻ Mốc: chỉ đánh dấu x ở một mốc là hạn nộp bài.")
            muc["nhan-ho-so"]["moc_nop"] = str(ten)
    if tien := _doc_tien(wb, dien, loi):
        muc["lich-tien"] = tien
    return d, loi


# --- Tải lên và mở vòng

_khoa = threading.Lock()


def _so_ho_so(so):
    """Số hồ sơ đang có trong một sổ, không mở sổ đó ra."""
    p = duong_dan.DU_LIEU / so / "so.db"
    if not p.exists():
        return 0
    c = sqlite3.connect(p)
    try:
        return c.execute("SELECT COUNT(DISTINCT ho_so) FROM tep").fetchone()[0]
    except sqlite3.OperationalError:   # sổ vừa tạo, chưa có bảng
        return 0
    finally:
        c.close()


def cac_vong():
    """Các vòng đã mở trên máy này, để chuyển qua lại."""
    ra = []
    for v in vong_mo.cac():
        try:
            ten = khuon.doc(v["chuong_trinh"])["ten"]
        except khuon.LoiKhuon:
            continue
        ra.append({**v, "ten": ten, "so_ho_so": _so_ho_so(v["so"])})
    return ra


def tai_len(ten_tep, noi_dung, mo=False):
    """Kiểm một bộ luật tải lên; không còn lỗi và mo=True thì lưu lại và chọn làm vòng đang mở. Trả những gì người cần đọc trước khi bấm."""
    if ten_tep.lower().endswith(".json"):
        try:
            d, loi = json.loads(noi_dung.decode("utf-8-sig")), []
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise LoiSo("Tệp .json này sai cú pháp, thường là thiếu dấu phẩy hoặc dấu ngoặc.") from e
    else:
        d, loi = doc(noi_dung)
    tra = lambda **k: {"loi": loi, "luu_y": [], "ten": (d or {}).get("ten") if isinstance(d, dict) else None, "ma": None, "nhom": [], **k}  # noqa: E731
    if loi or not isinstance(d, dict):
        loi = loi or ["Cả tệp phải nằm trong một cặp ngoặc nhọn { }."]
        return tra()
    ma = str(d.get("id") or "")
    if ma in chuong_trinh.cac_ma() - {p.stem for p in chuong_trinh.TAI_LEN.glob("*.json")} or ma.startswith("demo") or _so_ho_so(ma):
        loi = [f"Mã chương trình “{ma}” đã dùng rồi. Đặt mã khác, ví dụ {ma}-2."]
        return tra()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", ma):
        loi = chuong_trinh.kiem_tep(ma)
        return tra()
    p = chuong_trinh.TAI_LEN / f"{ma}.json"
    with _khoa:   # kiem_tep đọc từ tệp, nên ghi thử rồi trả lại như cũ nếu chưa mở
        cu, giu = p.read_bytes() if p.exists() else None, False
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            loi = chuong_trinh.kiem_tep(ma)
            if loi:
                return tra(ma=ma)
            import rulebook_ledger as so_luat
            g, giu = so_luat.gom(ma), mo
            if mo:
                vong_mo.chon(ma, ma)
            return tra(ma=ma, ten=g["ten"], nhom=g["nhom"], luu_y=chuong_trinh.luu_y(ma))
        finally:
            if not giu:
                p.unlink() if cu is None else p.write_bytes(cu)


def doi_vong(so):
    v = next((v for v in vong_mo.cac() if v["so"] == so), None)
    if not v:
        raise LoiSo("Không có vòng này trên máy.")
    vong_mo.chon(v["chuong_trinh"], v["so"])
