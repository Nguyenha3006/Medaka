"""Nhánh 7, phần tính: đọc bảng theo dõi Excel rồi soát hạn, tiền, báo cáo, chứng từ và cam kết. Không AI.

Chỉ đưa cảnh báo kèm nguồn. Không có hàm nào duyệt, dừng hay chuyển tiền; người phụ trách quyết.
"""
import io
import re
import sys
import unicodedata
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import sheet_languages as bang_tieng  # noqa: E402
import total_rows as dong_tong  # noqa: E402
import wording as loi_van  # noqa: E402

# Cột: (khóa, tên cột, kiểu, bắt buộc)
TRANG = {
    "Cột mốc": [("ma", "Mã", "chu", 1), ("ten", "Tên", "chu", 1), ("han", "Hạn", "ngay", 1), ("xong", "Ngày xong", "ngay", 0), ("chung_tu", "Chứng từ", "chu", 0)],
    "Giải ngân": [("ten", "Đợt", "chu", 1), ("tien", "Số tiền kế hoạch", "tien", 1), ("han", "Ngày kế hoạch", "ngay", 1), ("moc", "Sau cột mốc", "chu", 0), ("da_chuyen", "Đã chuyển", "tien", 0),
                  ("ngay_chuyen", "Ngày chuyển", "ngay", 0), ("nguoi_duyet", "Người duyệt", "chu", 0), ("chung_tu", "Chứng từ", "chu", 0)],
    "Ngân sách": [("ten", "Khoản", "chu", 1), ("tien", "Số tiền", "tien", 1)],
    "Chi tiêu": [("ngay", "Ngày", "ngay", 1), ("khoan", "Khoản", "chu", 1), ("tien", "Số tiền", "tien", 1), ("chung_tu", "Chứng từ", "chu", 0)],
    "Báo cáo": [("ten", "Kỳ", "chu", 1), ("han", "Hạn nộp", "ngay", 1), ("nop", "Ngày nộp", "ngay", 0), ("chung_tu", "Tệp báo cáo", "chu", 0)],
    "Cam kết": [("ten", "Mục", "chu", 1), ("gia_tri", "Giá trị", "bat_ky", 1)],
}
CAM_KET = {loi_van.TEN[k]: k for k in ("total_budget", "launch_date", "annual_revenue", "price_per_month", "partner_schools", "classrooms")}
CO_TONG = {"Giải ngân": "ten", "Ngân sách": "ten", "Chi tiêu": "khoan"}  # trang có thể có dòng Tổng, và cột tên của nó
# Ô ghi "-", "n/a", "chưa nộp", "không có" là đội để trống. "Chưa rõ" thì không phải.
TRONG = re.compile(r"[-–—_.]+|n/?a|(?:chưa|không)(?: (?:có|nộp|chuyển|duyệt|ai duyệt|xong|hoàn thành|giải ngân|nhận|đến hạn|tới hạn))?")
DA_TRA = re.compile(r"(?<!chưa )(?:đã|da) (?:chuyển|chuyen|nhận|nhan|giải ngân|giai ngan|thanh toán|thanh toan|cấp|trả|gửi)|chuyển (?:xong|rồi|đủ)|\bpaid\b")
TEN_LOAI = {"tre_moc": "Trễ mốc", "thieu_bao_cao": "Thiếu báo cáo", "thieu_chung_tu": "Thiếu chứng từ", "chi_vuot": "Chi vượt", "khac_cam_ket": "Khác hồ sơ gốc", "chuyen_truoc_moc": "Chuyển trước khi xong mốc",
            "thieu_nguoi_duyet": "Thiếu người duyệt", "chung_tu_lech": "Chứng từ khác bảng", "chung_tu_trung": "Chứng từ dùng hai lần", "chung_tu_can_xem": "Chứng từ cần người mở xem", "khong_doc_duoc": "Ô không đọc được", "bang_thieu": "Bảng còn thiếu", "khong_khop": "Bảng không khớp",
            "bao_cao_khac_bang": "Báo cáo khác bảng", "doi_tu_neu": "Đội tự nêu"}


class LoiBang(ValueError):
    pass


def _so_tron(v):
    """Số viết đủ chữ số như trong sổ. “:.10g” đổi số từ 10 tỷ trở lên thành 1.18e+10."""
    return str(round(v)) if abs(v) >= 1e9 else f"{v:.10g}"


_LOAI_TIEN = ContextVar("loai_tien", default="VND")   # bảng theo dõi chỉ ghi số, loại tiền lấy từ lịch của dự án


@contextmanager
def loai_tien(te):
    cu = _LOAI_TIEN.set(te)
    try:
        yield
    finally:
        _LOAI_TIEN.reset(cu)


def tien(n):
    return "âm " + tien(-n) if n < 0 else loi_van.gia_tri("total_budget", f"{_LOAI_TIEN.get()} {_so_tron(n)}")


def ngay(d):
    return f"{d.day}/{d.month}/{d.year}"


def _gia_tri(v, kieu):
    if kieu == "ngay":
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, date):
            return v
        if m := re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(v)):
            return date(int(m[3]), int(m[2]), int(m[1]))
        raise ValueError
    if kieu == "tien":
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError
        return v
    return str(v).strip() if kieu == "chu" else v


_gon = dong_tong.gon
_STT = re.compile(r"\s*(?:(\d+(?:\.\d+)+)[.)]?|(\d+)[.)])\s+(?=\S)")
_GACH = re.compile(r"\s*[-–—+•*]\s*(?=\w)")


def _khoa(ten):
    """Tên khoản để so: không phân biệt chữ hoa, chữ thường, số thứ tự hay dấu gạch đầu dòng. “1.2 Thu Âm” và “thu âm” là một khoản."""
    return _gon(_GACH.sub("", _STT.sub("", str(ten), count=1), count=1)) or _gon(ten)


def _trong(v, k, kieu):
    """Ô trống, hoặc ghi một dấu gạch hay chữ có nghĩa là chưa có. Ô tên thì chỉ xét dấu gạch, vì khoản có thể tên là “Chưa phân loại”."""
    if v is None or not str(v).strip():
        return True
    return isinstance(v, str) and bool((re.compile(r"[-–—_.]+") if kieu == "chu" and k not in ("chung_tu", "nguoi_duyet", "moc") or kieu == "bat_ky" else TRONG).fullmatch(_gon(v)))


def doc(noi_dung, ten_tep):
    """Trả {trang: [hàng]}, mỗi hàng có 'nguon' là tệp, trang và dòng.

    Ô sai kiểu hoặc là công thức chưa có kết quả thì để trống, ghi vào 'loi' và ghi tên cột vào 'chua_ro' của hàng. Không đoán, và không coi như đội để trống.
    """
    import intake_channels as kenh   # nằm trong hàm: kenh nạp sổ, mà sổ nạp tệp này
    kenh.xet_excel(noi_dung)
    try:
        wb, goc = (load_workbook(io.BytesIO(noi_dung), data_only=x) for x in (True, False))
    except Exception as e:
        raise LoiBang("không mở được tệp Excel") from e
    for x in (wb, goc):
        bang_tieng.ve_viet(x, {t: [c[1] for c in cot] for t, cot in TRANG.items()}, {"Cam kết": list(CAM_KET)})
    ra, loi = {}, []
    for trang, cot in TRANG.items():
        if trang not in wb.sheetnames:
            raise LoiBang(f"thiếu trang “{trang}”")
        w = wb[trang]
        dau = {str(o.value).strip(): o.column for o in w[1] if o.value is not None}
        if thieu := [ten for _, ten, _, _ in cot if ten not in dau]:
            raise LoiBang(f"trang {trang} thiếu cột {', '.join(thieu)}")
        ra[trang], ten_cot = [], CO_TONG.get(trang)
        quen = {dau[ten] for _, ten, _, _ in cot}
        # Ô gộp dọc: chữ và ngày thuộc về mọi dòng trong ô gộp. Số tiền thì không tự chia cho từng dòng.
        gop = {(r, c): (g.min_row, g.min_col) for g in w.merged_cells.ranges if g.max_row > g.min_row > 1 for r in range(g.min_row, g.max_row + 1) for c in range(g.min_col, g.max_col + 1)}
        for r in range(2, w.max_row + 1):
            o = {k: w.cell(r, dau[ten]) for k, ten, _, _ in cot}
            rong = all(x.value is None or not str(x.value).strip() for x in o.values())
            for k, _, kieu, _ in cot:
                if kieu != "tien" and not rong and (neo := gop.get((r, o[k].column))):
                    o[k] = w.cell(*neo)
            tho = {k: None if _trong(o[k].value, k, kieu) else o[k].value for k, _, kieu, _ in cot}
            # Công thức cho ra chuỗi rỗng thì openpyxl để data_type là "str"; chưa được tính lần nào thì không.
            chua_tinh = {k for k, x in o.items() if x.value is None and x.data_type != "str" and goc[trang].cell(r, x.column).data_type == "f"}
            if not chua_tinh and all(v is None for v in tho.values()):
                continue
            hang = {"nguon": f"{ten_tep}, trang {trang}, dòng {r}", "chua_ro": [], "gop": {k for k, x in o.items() if (r, x.column) in gop}}
            loi_dong, khac = [], [(w.cell(1, x.column).value, x.value) for x in w[r] if x.column not in quen and isinstance(x.value, str) and x.value.strip()]
            hang["ghi_chu"] = "; ".join(" ".join(v.split()) for ten, v in khac if ten is None or re.search("ghi chú|note|trạng thái|tình trạng|nhận xét", _gon(ten)))
            for k, ten, kieu, can in cot:
                v = tho[k]
                if k in chua_tinh or o[k].data_type == "e":
                    hang[k] = None
                    hang["chua_ro"].append(k)
                    loi_dong.append(_bao("khong_doc_duoc", f"Ô {ten} là công thức " + (f"đang báo lỗi {v}" if v else "chưa có kết quả. Mở tệp bằng Excel, lưu lại rồi nộp lại"), hang["nguon"]))
                    continue
                if v is None:
                    hang[k] = None
                    if kieu == "tien" and k in hang["gop"]:
                        hang["chua_ro"].append(k)
                        loi_dong.append(_bao("khong_doc_duoc", f"Ô {ten} gộp chung với dòng trên nên chưa rõ riêng dòng này là bao nhiêu", hang["nguon"]))
                    elif can:
                        loi_dong.append(_bao("khong_doc_duoc", f"Ô {ten} đang trống", hang["nguon"]))
                    continue
                try:
                    hang[k] = _gia_tri(v, kieu)
                except ValueError:
                    hang[k] = None
                    hang["chua_ro"].append(k)
                    loi_dong.append(_bao("khong_doc_duoc", f"Ô {ten} ghi “{v}”, máy không đọc được nên chưa tính", hang["nguon"]))
            if ten_cot:
                chu = [(x.column, x.value) for x in w[r] if isinstance(x.value, str) and x.value.strip()]
                hang["bac"] = _bac(w, r, o[ten_cot])
                hang["_"] = {"tho": tho, "chu": [v for _, v in chu], "trai": [v for c, v in chu if c < o[ten_cot].column], "cong_thuc": any(_cong_cot(goc[trang].cell(r, o[k].column)) for k, _, kieu, _ in cot if kieu == "tien")}
            if trang == "Giải ngân" and (hang["da_chuyen"] or 0) < 0:   # dòng thu hồi không cần có kế hoạch
                loi_dong = [x for x in loi_dong if not x["noi_dung"].endswith("đang trống")]
            hang["loi"] = loi_dong
            ra[trang].append(hang)
    _xep_cha_con(ra["Ngân sách"], loi)
    _tach_dong_tong(ra, loi)
    for trang in TRANG:
        for x in ra[trang]:
            loi += [y for y in x.pop("loi") if not (x.get("nghi") and y["noi_dung"].endswith("đang trống"))]
    if not any(ra[t] for t in TRANG if t != "Cam kết"):
        raise LoiBang("bảng chưa có dòng nào, mới có tiêu đề")
    for t in TRANG:
        if not ra[t]:
            loi.append(_bao("bang_thieu", f"Trang {t} chưa có dòng nào nên chưa soát được phần này", f"{ten_tep}, trang {t}", muc="luu_y" if t == "Chi tiêu" else "can_xu_ly"))
    ra["loi"] = loi
    return ra


def _cong_cot(o):
    """Ô dùng SUM hay SUBTOTAL để cộng các ô khác của chính cột đó."""
    c = get_column_letter(o.column)
    return isinstance(o.value, str) and bool(re.match(rf"=\s*(?:SUM|SUBTOTAL)\((?:\s*\d+\s*[,;])?\s*\$?{c}\$?\d+\s*:\s*\$?{c}\$?\d+", o.value, re.I))


def _bac(w, r, o):
    """(số mục như (1, 2), độ thụt đầu dòng) của ô tên khoản. Số mục có thể nằm ở cột số thứ tự bên trái."""
    if not isinstance(o.value, str):
        return None, 0
    chu = o.value
    trai = next((str(x.value).strip() for x in reversed(w[r][:o.column - 1]) if x.value is not None and not isinstance(x.value, (bool, datetime, date))), "")
    so = (m[1] or m[2]) if (m := _STT.match(chu)) else trai.rstrip(".)") if re.fullmatch(r"\d+(?:\.\d+)*[.)]?", trai) else None
    return tuple(map(int, so.split("."))) if so else None, (o.alignment.indent or 0) + len(chu) - len(chu.lstrip()) + (0 if m else 2 * bool(_GACH.match(chu)))


def _xep_cha_con(ds, loi):
    """Bảng ngân sách ghi mục cha rồi tới các mục con trong cùng một cột: chỉ cộng mục con. Mục cha giữ lại để so với phần chi ghi theo mục cha.

    Chỉ coi là cha con khi có số mục (1 rồi 1.1) hoặc dòng dưới thụt vào. Hai bên khác nhau thì nêu cả hai số.
    """
    for i, x in enumerate(ds):
        so, thut = x["bac"]
        if not x["ten"] or dong_tong.la_tong(x["ten"]) or (x["tien"] or 0) < 0 or "tien" in x["chua_ro"]:
            continue
        con = []
        for y in ds[i + 1:]:
            so_y, thut_y = y["bac"]
            sau = so_y[:len(so)] == so and len(so_y) > len(so) if so and so_y else thut_y > thut
            if not sau or y["ten"] and dong_tong.la_tong(y["ten"]):
                break
            con.append(y)
        if con:   # chỉ lấy mục con trực tiếp; mục cháu đã nằm trong mục con của nó
            bac = lambda y: len(y["bac"][0]) if so and y["bac"][0] else y["bac"][1]  # noqa: E731, B023
            x["con"] = [y for y in con if bac(y) == min(map(bac, con))]
    for x in reversed(ds):   # từ dưới lên, để mục con chỉ có tiêu đề đã có số trước khi tính mục cha
        if not (con := x.pop("con", None)) or any(y["tien"] is None for y in con):
            continue
        cong, x["muc_cha"] = sum(y["tien"] for y in con), True
        if x["tien"] is None:   # dòng tiêu đề của một nhóm, không phải ô bỏ quên
            x["tien"], x["loi"] = cong, [y for y in x["loi"] if not y["noi_dung"].endswith("đang trống")]
        elif abs(x["tien"] - cong) > 0.5:
            x["lech_con"] = x["tien"] - cong
            loi.append(_bao("khong_khop", f"Mục {x['ten']} ghi {tien(x['tien'])}, các mục con cộng lại được {tien(cong)}. Chưa rõ số nào đúng", x["nguon"], *(y["nguon"] for y in con)))


def _tach_dong_tong(b, loi):
    """Bỏ dòng tổng ra khỏi các khoản. Khoản thật thì có ngày kèm chứng từ, có mốc, hoặc có tên ở cả hai trang Ngân sách và Chi tiêu."""
    co = lambda x, *khoa: any(x[k] and k not in x["gop"] for k in khoa)  # noqa: E731
    ngan_sach = {_khoa(x["ten"]) for x in b["Ngân sách"] if x["ten"] and not dong_tong.la_tong(x["ten"])}
    da_dung = {_khoa(x["khoan"]) for x in b["Chi tiêu"] if x["khoan"] and x["ngay"]}
    dau_hieu = {"Giải ngân": lambda x: co(x, "moc", "ngay_chuyen", "nguoi_duyet", "chung_tu"), "Ngân sách": lambda x: bool(x["ten"]) and _khoa(x["ten"]) in da_dung,
                "Chi tiêu": lambda x: co(x, "ngay") and (co(x, "chung_tu") or bool(x["khoan"]) and _khoa(x["khoan"]) in ngan_sach)}
    co_ngay = {"Giải ngân": lambda x: co(x, "han"), "Ngân sách": lambda x: False, "Chi tiêu": lambda x: co(x, "ngay")}
    dau = {t: [(dau_hieu[t](x), co_ngay[t](x)) for x in b[t]] for t in CO_TONG}
    for t, ten in CO_TONG.items():
        for x, (d, n) in zip(b[t], dau[t]):
            x["_"] |= {"dau_hieu": d, "co_ngay": n}
        tat_ca = b[t]
        con, tin, tong_hon = dong_tong.xep(t, ten, [(k, c) for k, c, kieu, _ in TRANG[t] if kieu == "tien"], [x for x in tat_ca if not x.get("muc_cha")], tien)
        giu = {id(x) for x in con}
        b[t] = [x for x in tat_ca if id(x) in giu or x.get("muc_cha")]
        loi += [_bao("khong_khop", cau, nguon, muc=muc) for cau, nguon, muc in tin]
        for x in tat_ca:
            del x["_"], x["bac"]
            if "da_chuyen" in tong_hon:
                x["tong_hon"] = True


def _dong(x):
    return x["nguon"].rsplit(", ", 1)[1]


def _ten(x, mac_dinh=""):
    return x["ten"] or f"{mac_dinh} ở {_dong(x)}".strip()


def ten_bao_cao(ky):
    """Kỳ tên "giữa kỳ" hay "Báo cáo giữa kỳ" đều đọc là "Báo cáo giữa kỳ", không lặp chữ."""
    return ky[:1].upper() + ky[1:] if ky.casefold().startswith("báo cáo") else f"Báo cáo {ky}"


def _soat_o_tien(b, ngay_xet):
    """Số tiền trái với các ô khác trên cùng dòng, hoặc là số âm. Chỉ nêu ra và ghi là chưa rõ, không tự điền số."""
    ra = []
    chua = lambda x, k: (x.__setitem__(k, None), x["chua_ro"].append(k))  # noqa: E731
    for x in b["Giải ngân"]:
        if x.get("nghi") or x["da_chuyen"] or "da_chuyen" in x["chua_ro"]:
            continue
        # Ô ngày không đọc được hay ô gộp chung với đợt khác vẫn là dấu vết đã chuyển. Ghi sẵn người duyệt cho đợt chưa tới ngày thì không.
        co = [chu for k, chu in (("ngay_chuyen", "ngày chuyển"), ("nguoi_duyet", "người duyệt"), ("chung_tu", "chứng từ")) if x[k] or k in x["chua_ro"]]
        if co == ["người duyệt"] and x["han"] and x["han"] > ngay_xet:
            co = []
        if DA_TRA.search(_gon(x["ghi_chu"])):
            co.append(f"ghi chú “{x['ghi_chu']}”")
        if co:
            ra.append(_bao("khong_doc_duoc", f"{_ten(x, 'Đợt')} có {', '.join(co) if co[0].startswith('ghi chú') else 'ghi ' + ', '.join(co)} nhưng ô Đã chuyển {'đang trống' if x['da_chuyen'] is None else 'ghi 0'}, nên chưa rõ đã chuyển hay chưa", x["nguon"]))
            x["chua_ro"].append("da_chuyen")
        elif x.get("tong_hon") and x["han"] and x["han"] <= ngay_xet:
            ra.append(_bao("khong_doc_duoc", f"{_ten(x, 'Đợt')} chưa ghi Đã chuyển, mà dòng tổng ghi đã chuyển nhiều hơn các dòng cộng lại, nên chưa rõ đợt này đã chuyển hay chưa", x["nguon"]))
            x["chua_ro"].append("da_chuyen")
    for trang, k, goi in (("Chi tiêu", "tien", "khoản chi hay khoản hoàn lại"), ("Giải ngân", "da_chuyen", "tiền đã chuyển hay tiền thu hồi")):
        ds = [x for x in b[trang] if x[k]]
        if ds and all(x[k] < 0 for x in ds):
            ra.append(_bao("khong_khop", f"Mọi số ở trang {trang}, cột {next(ten for kh, ten, _, _ in TRANG[trang] if kh == k)}, đều là số âm, chưa rõ là {goi}, nên máy chưa tính", *_trang({trang: ds}, trang)))
            for x in ds:
                chua(x, k)
    co_khoan = {_khoa(x["ten"]) for x in b["Ngân sách"] if x["ten"] and (x["tien"] or 0) > 0}
    for trang, k in (("Chi tiêu", "tien"), ("Giải ngân", "da_chuyen"), ("Giải ngân", "tien"), ("Ngân sách", "tien")):
        for x in b[trang]:
            if x[k] is None or x[k] >= 0 or trang == "Giải ngân" and k == "tien" and (x["da_chuyen"] or 0) < 0:
                continue
            ten = x[CO_TONG[trang]] or f"D{_dong(x)[1:]}"
            goi = {"Chi tiêu": "một khoản hoàn lại", "Giải ngân": "tiền thu hồi" if k == "da_chuyen" else None, "Ngân sách": "phần điều chỉnh giảm" if x.get("ten") and _khoa(x["ten"]) in co_khoan else None}[trang]
            if goi:
                ra.append(_bao("khong_khop", f"{ten} ghi số tiền {tien(x[k])}{' ở trang Ngân sách' if trang == 'Ngân sách' else ''}, máy trừ ra như {goi}", x["nguon"], muc="luu_y"))
            else:
                ra.append(_bao("khong_doc_duoc", f"{ten} ghi số tiền {tien(x[k])} ở trang {trang}, máy chưa tính số này", x["nguon"]))
                chua(x, k)
    return ra


_SO = r"(?:\d{1,2}|[ivx]+)(?![\w/.%])"
_DOT = re.compile(rf"(?:đợt|dot|lần)\s*({_SO}(?:\s*(?:,|và|&|\+|-|–|đến)\s*(?:đợt\s*)?{_SO}(?!\s*(?:triệu|tr\b|tỷ|%)))*)")
_LA_MA = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}


def _so_dot(ten):
    """“Đợt 2 (thực chuyển)” là {2}, “Đợt 1 và 2” là {1, 2}, “Đợt 1-3” là {1, 2, 3}."""
    ra = set()
    for m in _DOT.finditer(_gon(ten or "")):
        so = [int(x) if x.isdigit() else _LA_MA.get(x, 0) for x in re.findall(r"(?<!\w)(?:\d+|[ivx]+)(?!\w)", m[1])]
        ra |= set(range(so[0], so[-1] + 1)) if len(so) == 2 and re.search(r"-|–|đến", m[1]) else set(so)
    return ra


def _cung_dot(x, y):
    """Hai dòng ở trang Giải ngân có thể nói về cùng một đợt: cùng số đợt, tên này nằm trong tên kia, hoặc cùng số tiền và cùng hạn hay cùng mốc."""
    a, b = _so_dot(x["ten"]), _so_dot(y["ten"])
    if a and b:
        return bool(a & b)
    ten = [_gon(z["ten"]) for z in (x, y) if z["ten"]]
    if len(ten) == 2 and any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", q) for p, q in (ten, ten[::-1])):
        return True
    return bool(x["tien"]) and x["tien"] in (y["da_chuyen"], y["tien"]) and any(x[k] and x[k] == y[k] for k in ("han", "moc"))


def _soat_dot(b):
    """Đợt chưa ghi Đã chuyển mà một dòng khác của cùng đợt đã ghi chuyển thì không đề nghị chuyển nữa, chỉ nêu cả hai dòng. Trả (cảnh báo, id các dòng đó)."""
    ra, cho, ds = [], set(), [x for x in b["Giải ngân"] if not x.get("nghi")]
    for x in ds:
        if x["da_chuyen"] or "da_chuyen" in x["chua_ro"]:
            continue
        if kia := [y for y in ds if y is not x and (y["da_chuyen"] or "da_chuyen" in y["chua_ro"]) and _cung_dot(x, y)]:
            cho.add(id(x))
            da = " và ".join(f"{_dong(y)} ghi {'đã chuyển ' + tien(y['da_chuyen']) if (y['da_chuyen'] or 0) > 0 else 'thu hồi ' + tien(-y['da_chuyen']) if y['da_chuyen'] else 'chưa rõ đã chuyển hay chưa'}" for y in kia)
            ra.append(_bao("khong_khop", f"{_ten(x, 'Đợt')} ở {_dong(x)} chưa ghi Đã chuyển, nhưng {da}, có thể là cùng một đợt. Chưa rõ còn phải chuyển bao nhiêu", x["nguon"], *(y["nguon"] for y in kia)))
    xong = set()
    for x in ds:
        nhom = [y for y in ds if (y["da_chuyen"] or 0) > 0 and (y is x or _cung_dot(x, y))]
        if (x["da_chuyen"] or 0) <= 0 or id(x) in xong or not x["tien"] or "da_chuyen" in x["gop"]:
            continue
        xong |= {id(y) for y in nhom}
        n = sum(y["da_chuyen"] for y in nhom)
        if len(nhom) > 1 and n > x["tien"] and all(y["tien"] in (None, 0, x["tien"]) for y in nhom):
            ra.append(_bao("chi_vuot", f"{_ten(x, 'Đợt')} ghi đã chuyển ở {len(nhom)} dòng, cộng lại {tien(n)}, kế hoạch ghi {tien(x['tien'])}. Cần xem có ghi trùng hay chuyển hai lần không", *(y["nguon"] for y in nhom)))
        elif n < x["tien"] and len(nhom) == 1 and not any(id(y) in cho and _cung_dot(x, y) for y in ds if y is not x) and not any((y["da_chuyen"] or 0) < 0 and _cung_dot(x, y) for y in ds):
            ra.append(_bao("khong_khop", f"{_ten(x, 'Đợt')} mới chuyển {tien(n)}, kế hoạch là {tien(x['tien'])}, còn {tien(x['tien'] - n)}", x["nguon"], muc="luu_y"))
    return ra, cho


def _tong(ds, k):
    """Tổng một cột: số chắc, thấp nhất và cao nhất khi có dòng chưa rõ là khoản hay dòng tổng, số ô chưa đọc được."""
    ngo, chac = [x[k] for x in ds if x.get("nghi") and x[k]] + [x["lech_con"] for x in ds if x.get("lech_con")], sum(x[k] or 0 for x in ds if not x.get("nghi") and not x.get("muc_cha"))
    return chac, chac + sum(v for v in ngo if v < 0), chac + sum(v for v in ngo if v > 0), sum(k in x["chua_ro"] for x in ds)


def dot_doi_ghi(b):
    """Từng dòng ở trang Giải ngân: đội ghi đã nhận bao nhiêu."""
    return [{"ten": x["ten"], "da_chuyen": x["da_chuyen"], "chua_ro": bool(x.get("nghi") or "da_chuyen" in x["chua_ro"]), "nguon": x["nguon"]} for x in b["Giải ngân"]]


def _nhieu_hon(a, b):
    """a nhiều hơn b: "chac", "co_the" khi còn chỗ chưa rõ, hoặc ""."""
    return "chac" if a[1] > b[2] and not a[3] and not b[3] else "co_the" if a[2] > b[1] else ""


def _chu(t):
    """Số tiền thành chữ. Không viết “ít nhất”, vì ô chưa đọc được có thể là số âm."""
    return (tien(t[0]) if t[1] == t[2] else f"{tien(t[1])} hoặc {tien(t[2])}") + (f" chưa kể {t[3]} ô chưa rõ" if t[3] else "")


def _bao(loai, noi_dung, *nguon, muc="can_xu_ly"):
    return {"loai": loai, "muc": muc, "noi_dung": noi_dung, "nguon": [n if isinstance(n, dict) else {"noi": n} for n in nguon]}


def soat(b, ngay_xet, goc, tep_co, cau_hinh):
    """b: kết quả của doc(). goc: {trường: [{gia_tri, noi, trich}]} từ hồ sơ gốc. tep_co: tên các chứng từ đã nạp.

    Ô không đọc được thì chỉ có cảnh báo "không đọc được", không kết luận gì từ ô đó. Tổng có ô chưa rõ thì nói rõ là còn thiếu mấy ô.
    """
    b = {t: ds if t == "loi" else [{**x, "chua_ro": [*x["chua_ro"]]} for x in ds] for t, ds in b.items()}
    ra = [*b["loi"], *_soat_o_tien(b, ngay_xet)]
    them, co_the_da_chuyen = _soat_dot(b)
    ra += them
    khoan_chac = lambda trang: [x for x in b[trang] if not x.get("nghi")]  # noqa: E731
    CHO_RO = "Rõ chỗ này rồi mới biết"

    def chung_tu(x, viec):
        if "chung_tu" in x["chua_ro"]:
            return
        if not x["chung_tu"]:
            ra.append(_bao("thieu_chung_tu", f"{viec} chưa có chứng từ", x["nguon"]))
        elif x["chung_tu"] not in tep_co:
            ra.append(_bao("thieu_chung_tu", f"{viec} ghi chứng từ {x['chung_tu']} nhưng chưa nạp tệp này", x["nguon"]))

    moc = {}
    for x in b["Cột mốc"]:
        if x["ma"]:
            moc[x["ma"]] = x
        if "xong" in x["chua_ro"]:
            continue
        if x["xong"]:
            chung_tu(x, f"Mốc {_ten(x)}")
            if x["han"] and x["xong"] > x["han"]:
                ra.append(_bao("tre_moc", f"Mốc {_ten(x)} xong muộn {(x['xong'] - x['han']).days} ngày, hạn {ngay(x['han'])}", x["nguon"], muc="luu_y"))
        elif x["han"] and x["han"] < ngay_xet:
            ra.append(_bao("tre_moc", f"Mốc {_ten(x)} trễ {(ngay_xet - x['han']).days} ngày, hạn {ngay(x['han'])}", x["nguon"]))
    for x in b["Báo cáo"]:
        if "nop" in x["chua_ro"]:
            continue
        if not x["nop"]:
            if x["han"] and x["han"] < ngay_xet:
                ra.append(_bao("thieu_bao_cao", f"{ten_bao_cao(_ten(x))} chưa nộp, quá hạn {(ngay_xet - x['han']).days} ngày", x["nguon"]))
        elif x["chung_tu"] not in tep_co and "chung_tu" not in x["chua_ro"]:
            ra.append(_bao("thieu_bao_cao", f"{ten_bao_cao(_ten(x))} ghi đã nộp nhưng chưa có tệp", x["nguon"]))
    for x in khoan_chac("Giải ngân"):
        ten = _ten(x, "Đợt")
        if x["da_chuyen"]:
            viec = "đã chuyển" if x["da_chuyen"] > 0 else "thu hồi"
            chung_tu(x, f"{ten} {viec} {tien(abs(x['da_chuyen']))}")
            if not x["nguoi_duyet"] and "nguoi_duyet" not in x["chua_ro"]:
                ra.append(_bao("thieu_nguoi_duyet", f"{ten} {viec} nhưng không ghi ai duyệt", x["nguon"]))
            if x["tien"] is not None and x["da_chuyen"] > max(x["tien"], 0) and "da_chuyen" not in x["gop"]:
                ra.append(_bao("chi_vuot", f"{ten} đã chuyển {tien(x['da_chuyen'])}, kế hoạch là {tien(x['tien'])}", x["nguon"]))
            m = moc.get(x["moc"])
            if x["da_chuyen"] > 0 and m and "xong" not in m["chua_ro"] and (not m["xong"] or (x["ngay_chuyen"] and x["ngay_chuyen"] < m["xong"])):
                ra.append(_bao("chuyen_truoc_moc", f"{ten} đã chuyển khi mốc {_ten(m)} chưa xong", x["nguon"], m["nguon"]))
        if x["moc"] and x["moc"] not in moc:
            ra.append(_bao("khong_khop", f"{ten} phụ thuộc mốc {x['moc']} nhưng trang Cột mốc không có mã này", x["nguon"]))
    # Một khoản có thể ghi nhiều dòng, ở cả hai trang.
    chi, khoan = defaultdict(list), defaultdict(list)
    for x in khoan_chac("Ngân sách"):
        khoan[_khoa(x["ten"]) if x["ten"] else None].append({**x, "muc_cha": False, "lech_con": 0})   # so riêng từng khoản thì mục cha cũng là một khoản
    for x in khoan_chac("Chi tiêu"):
        if x["khoan"]:
            chung_tu(x, f"Khoản hoàn lại {tien(-x['tien'])} của {x['khoan']}" if (x["tien"] or 0) < 0 else f"Khoản chi {tien(x['tien']) if x['tien'] is not None else 'chưa rõ số tiền'} cho {x['khoan']}")
            chi[_khoa(x["khoan"])].append(x)
    for khoa, ds in chi.items():
        ten, t, k, nguon = ds[0]["khoan"], _tong(ds, "tien"), khoan.get(khoa), [x["nguon"] for x in ds]
        n, da = t[0], sum(x["tien"] for x in ds if (x["tien"] or 0) > 0)
        if n < 0 and da and not t[3]:
            ra.append(_bao("khong_khop", f"{ten} ghi hoàn lại {tien(da - n)}, nhiều hơn {tien(da)} đã chi cho khoản này", *nguon))
        if not k:
            if b["Ngân sách"] and not any("ten" in x["chua_ro"] for x in b["Ngân sách"]):
                ra.append(_bao("khong_khop", f"{ten} ghi hoàn lại {tien(-n)} nhưng ngân sách không có khoản này, nên chưa rõ hoàn cho khoản nào", *nguon) if n < 0 else
                          _bao("chi_vuot", f"Đã chi {_chu(t)} cho {ten}, khoản này không có trong ngân sách", *nguon))
        elif all(x["tien"] is not None for x in k):
            cho_phep = _tong(k, "tien")
            if cho_phep[0] < 0:
                ra.append(_bao("khong_khop", f"Ngân sách của {ten} cộng lại ra {tien(cho_phep[0])}", *(x["nguon"] for x in k)))
            elif hon := _nhieu_hon(t, cho_phep):
                ra.append(_bao("chi_vuot", f"{ten} đã chi {_chu(t)}, ngân sách {tien(cho_phep[0])}" + (f", vượt {tien(n - cho_phep[0])}" if hon == "chac" else f". {CHO_RO} có vượt không"), *(x["nguon"] for x in k), *nguon))
    duoc, da_chuyen, da_chi = _tong(b["Ngân sách"], "tien"), _tong(b["Giải ngân"], "da_chuyen"), _tong(b["Chi tiêu"], "tien")
    ro_so = lambda a, c: a[1] == a[2] and c[1] == c[2]  # noqa: E731
    if b["Giải ngân"] and (hon := _nhieu_hon(da_chi, da_chuyen)):
        ra.append(_bao("chi_vuot", (f"Tổng đã chi {_chu(da_chi)}, nhiều hơn số đã nhận {_chu(da_chuyen)}" + (f", chênh {tien(da_chi[0] - da_chuyen[0])}" if ro_so(da_chi, da_chuyen) else "")) if hon == "chac" else
                       f"Tổng đã chi {_chu(da_chi)}, đã nhận {_chu(da_chuyen)}. {CHO_RO} chi có nhiều hơn nhận không", *_trang(b, "Chi tiêu"), *_trang(b, "Giải ngân")))
    if b["Ngân sách"] and all(x["tien"] is not None for x in b["Ngân sách"]) and (hon := _nhieu_hon(da_chuyen, duoc)):
        ra.append(_bao("chi_vuot", f"Tổng đã chuyển {_chu(da_chuyen)}, nhiều hơn ngân sách {_chu(duoc)}" if hon == "chac" else f"Tổng đã chuyển {_chu(da_chuyen)}, ngân sách {_chu(duoc)}. {CHO_RO} chuyển có nhiều hơn ngân sách không",
                       *_trang(b, "Giải ngân"), *_trang(b, "Ngân sách")))
    _cam_ket(b, goc, duoc[0] if duoc[1] == duoc[2] else 0, cau_hinh, ra)
    gan = [{"noi_dung": f"{ten} {_ten(x)}, hạn {ngay(x['han'])}", "nguon": [{"noi": x["nguon"]}]} for trang, ten, xong in (("Cột mốc", "Mốc", "xong"), ("Báo cáo", "Báo cáo", "nop"), ("Giải ngân", "", "da_chuyen"))
           for x in b[trang] if not x[xong] and xong not in x["chua_ro"] and not x.get("nghi") and id(x) not in co_the_da_chuyen and x["han"] and ngay_xet <= x["han"] <= ngay_xet + timedelta(days=cau_hinh["sap_toi_han_ngay"])]
    # Đợt đã tới ngày kế hoạch mà chưa chuyển: chỉ nhắc người quyết, nêu mốc đi kèm đã xong hay chưa.
    tt_moc = lambda m: "chưa rõ đã xong hay chưa" if "xong" in m["chua_ro"] else "đã xong" if m["xong"] else "chưa xong"  # noqa: E731
    cho = [{"noi_dung": f"{_ten(x, 'Đợt')}, {tien(x['tien']) if x['tien'] is not None else 'chưa rõ số tiền'}, tới ngày kế hoạch {ngay(x['han'])}. "
            + (f"Mốc {_ten(moc[x['moc']])} {tt_moc(moc[x['moc']])}" if x["moc"] in moc else f"Mốc {x['moc']} không có trong bảng" if x["moc"] else "Chưa rõ gắn với mốc nào" if "moc" in x["chua_ro"] else "Không gắn với mốc nào")
            + (f". Bảng có ghi chú “{x['ghi_chu']}”" if x["ghi_chu"] else ""),
            "nguon": [{"noi": x["nguon"]}]} for x in khoan_chac("Giải ngân")
           if not x["da_chuyen"] and "da_chuyen" not in x["chua_ro"] and id(x) not in co_the_da_chuyen and x["han"] and x["han"] <= ngay_xet]
    chua_ro = {ten: sum(k in x["chua_ro"] for x in b[trang]) for ten, trang, k in (("moc_xong", "Cột mốc", "xong"), ("bao_cao_nop", "Báo cáo", "nop"), ("ngan_sach", "Ngân sách", "tien"), ("da_chuyen", "Giải ngân", "da_chuyen"), ("da_chi", "Chi tiêu", "tien"))}
    # Có dòng chưa rõ là khoản hay dòng tổng: giữ cả hai số để màn hình ghi cả hai.
    khoang = {ten: {"thap": t[1], "cao": t[2], "dong": [_dong(x) for x in b[trang] if x.get("nghi") and x[k] or x.get("lech_con")], **({"cha_con": True} if any(x.get("lech_con") for x in b[trang]) else {})} for ten, t, trang, k in (("ngan_sach", duoc, "Ngân sách", "tien"), ("da_chuyen", da_chuyen, "Giải ngân", "da_chuyen"), ("da_chi", da_chi, "Chi tiêu", "tien")) if t[1] != t[2]}
    return {"ngay_xet": ngay_xet.isoformat(), "canh_bao": sorted(ra, key=lambda x: x["muc"] != "can_xu_ly"), "sap_toi": [{**x, "noi_dung": x["noi_dung"].strip()} for x in gan], "cho_quyet": cho,
            "so": {"moc_xong": sum(bool(x["xong"]) for x in b["Cột mốc"]), "moc": len(b["Cột mốc"]), "bao_cao_nop": sum(bool(x["nop"]) for x in b["Báo cáo"]),
                   "bao_cao_den_han": sum(bool(x["han"] and x["han"] <= ngay_xet) for x in b["Báo cáo"]), "ngan_sach": duoc[0], "da_chuyen": da_chuyen[0], "da_chi": da_chi[0], "chua_ro": chua_ro,
                   **({"khoang": khoang} if khoang else {})}}


def chu_so(s):
    """Các con số tóm tắt thành chữ cho màn hình và báo cáo quản lý. Còn chỗ chưa rõ thì nói ngay cạnh số."""
    ro, khoang = s.get("chua_ro", {}), s.get("khoang", {})  # bảng nạp từ trước chưa có hai mục này
    dem = lambda k, tren: f"{s[k]}/{s[tren]}" + (f" ({ro[k]} chưa rõ)" if ro.get(k) else "")  # noqa: E731

    def so_tien(k):
        g = khoang.get(k)
        return (f"{tien(g['thap'])} hoặc {tien(g['cao'])}, chưa rõ {' và '.join(g['dong'])} {'theo mục cha hay mục con' if g.get('cha_con') else 'là khoản hay dòng tổng'}" if g else tien(s[k])) + (f", chưa kể {ro[k]} ô chưa rõ" if ro.get(k) else "")
    return {"moc": dem("moc_xong", "moc"), "bao_cao": dem("bao_cao_nop", "bao_cao_den_han"), **{k: so_tien(k) for k in ("ngan_sach", "da_chuyen", "da_chi")}}


def so_bao_cao(b, ai):
    """So câu AI chép từ báo cáo bằng chữ với bảng theo dõi. Khác nhau thì nêu cả hai nơi, không chọn bên nào."""
    ra, moc = [], {x["ma"]: x for x in b["Cột mốc"]}
    for x in ai["moc"]:
        m = moc.get(x["ma"])
        if m and "xong" not in m["chua_ro"] and bool(m["xong"]) != (x["tinh_trang"] == "xong"):
            bang = f"bảng ghi xong ngày {ngay(m['xong'])}, báo cáo viết là chưa xong" if m["xong"] else "bảng chưa ghi ngày xong, báo cáo viết là đã xong"
            ra.append(_bao("bao_cao_khac_bang", f"Mốc {_ten(m)}: {bang}", m["nguon"], {"noi": x["noi"], "trich": x["trich"]}))
    return ra + [_bao("doi_tu_neu", x["trich"], x["noi"], muc="luu_y") for x in ai["kho_khan"]]


def _trang(b, trang):
    ds = [x["nguon"] for x in b[trang]]
    return [ds[0] + (f" đến {ds[-1].rsplit(' ', 1)[1]}" if len(ds) > 1 else "")] if ds else []


def _chuan(truong, v):
    """Giá trị trong bảng theo dõi về cùng dạng với sổ, để so. None nếu không đọc được."""
    if truong == "launch_date":
        if isinstance(v, (datetime, date)):
            return f"{v.year}-{v.month:02d}"
        m = re.fullmatch(r"\s*(?:tháng )?(\d{1,2})/(\d{4})\s*", str(v))
        return f"{m[2]}-{int(m[1]):02d}" if m else None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return f"{_LOAI_TIEN.get()} {_so_tron(v)}" if truong in ("total_budget", "annual_revenue", "price_per_month") else _so_tron(v)


def _cam_ket(b, goc, ngan_sach, cau_hinh, ra):
    """So với hồ sơ gốc. Hồ sơ gốc ghi hai số thì nêu cả hai, không chọn."""
    can_so = [(CAM_KET.get(x["ten"]), _chuan(CAM_KET.get(x["ten"]), x["gia_tri"]), x["nguon"], x) for x in b["Cam kết"] if x["ten"] and x["gia_tri"] is not None]
    if ngan_sach and all(x["tien"] is not None for x in b["Ngân sách"]):
        can_so.append(("total_budget", f"{_LOAI_TIEN.get()} {_so_tron(ngan_sach)}", _trang(b, "Ngân sách")[0], {"ten": "Tổng ngân sách"}))
    for truong, mau in cau_hinh["cot_moc_trong_ho_so"].items():
        can_so += [(truong, f"{x['han'].year}-{x['han'].month:02d}", x["nguon"], {"ten": f"Hạn mốc {_ten(x)}"}) for x in b["Cột mốc"] if x["ten"] and x["han"] and re.search(mau, x["ten"], re.I)]
    for truong, v, nguon, x in can_so:
        if not truong or v is None:
            ra.append(_bao("khong_doc_duoc", f"Mục cam kết “{x['ten']}” chưa so được với hồ sơ gốc", nguon))
            continue
        ds = goc.get(truong, [])
        if not ds:
            ra.append(_bao("khac_cam_ket", f"{x['ten']}: hồ sơ gốc không ghi mục này nên chưa so được", nguon, muc="luu_y"))
            continue
        cac = list(dict.fromkeys(g["gia_tri"] for g in ds))
        chu = " và ".join(loi_van.gia_tri(truong, g) for g in cac)
        kem = [{"noi": g["noi"], "trich": g["trich"]} for g in ds]
        if v not in cac:
            ra.append(_bao("khac_cam_ket", f"{x['ten']} đang ghi {loi_van.gia_tri(truong, v)}, hồ sơ gốc ghi {chu}", nguon, *kem))
        elif len(cac) > 1:
            ra.append(_bao("khac_cam_ket", f"{x['ten']} đang ghi {loi_van.gia_tri(truong, v)}, hồ sơ gốc ghi cả {chu} và chưa rõ số nào đúng", nguon, *kem, muc="luu_y"))
