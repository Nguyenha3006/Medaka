"""Nhánh 4: dựng bản giới thiệu 1 trang và bộ tài liệu chấm từ sổ. Chỉ ghép giá trị và câu trích có sẵn trong sổ.

Tệp này không gọi AI. Có bản tóm tắt AI viết nháp thì in kèm, mỗi câu ghi rõ dựa vào câu trích nào.
Chỉ chạy với hồ sơ có quyết định mới nhất là "Đạt". Mỗi ý mang mã bằng chứng để check_pack.py đối chiếu lại với sổ.
"""
import atexit
import ctypes
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from html import escape
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import chinese_text as tieng_trung  # noqa: E402, F401  nạp trước loi/
import programmes as chuong_trinh  # noqa: E402
import wording as loi_van  # noqa: E402
from doc_tep import DIEN_THOAI, EMAIL  # noqa: E402
from kiem import khuon  # noqa: E402
from so_cai import LoiSo  # noqa: E402

TEN = {**loi_van.TEN, "pain_points": "Vấn đề", "technical_solution": "Cách làm", "demo_video": "Video demo", "expected_outcomes": "Kết quả mong đợi", "budget": "Bảng kinh phí"}
SO_LIEU = ("active_users", "registered_users", "classrooms", "partner_schools", "pilot_weeks", "accuracy", "price_per_month", "monthly_revenue",
           "annual_revenue", "total_budget", "launch_date", "so_thanh_vien")
_SO = re.compile(r"\d+(?:[.,/]\d+)*")  # giữ cả "6/2027", để năm 2027 ở chỗ khác không bị coi là số đang lệch
Y_CHINH = ("pain_points", "technical_solution", "expected_outcomes")
CUNG_TRANG = "Các số này cùng nằm trên một trang, có thể là bảng so sánh hoặc ví dụ."
DAI = 160   # hai bên cùng trích một câu dài hơn chừng này chữ thì mỗi bên chỉ giữ đoạn quanh số của mình


def _cho(b):
    return b["truong"], b["tep"], b["trang"], b["gia_tri_goc"]


def _con_khac(c, loai_bo):
    """Bỏ số không phải của đội rồi, các số còn lại có còn khác nhau không."""
    con = [n for n in c["nguon"] if n["id"] not in loai_bo]
    if len(con) == len(c["nguon"]):
        return True
    return c["chi_tieu"] != "so_thanh_vien" and len({n["gia_tri"] for n in con}) > 1


def lay(so, ma, phien_ban=None):
    """Những gì sổ có về bản mới nhất của một hồ sơ đã Đạt, xếp sẵn theo trường. phien_ban: đọc lại đúng bản đã được chọn, dùng cho nhánh 7."""
    h = so.ho_so(ma, phien_ban)
    if h["trang_thai"] != "dat" and not phien_ban:
        raise LoiSo(f"Hồ sơ {ma} chưa được người quyết Đạt, hoặc có thay đổi sau quyết định, nên chưa soạn tài liệu cho giám khảo. Sang Xem lỗi để xem lại và ghi quyết định.")
    lan, bc = so.doc_bang_chung(ma, h["phien_ban"])
    nguoi = {b["gia_tri_goc"] for b in bc if b["truong"] == "danh_sach_thanh_vien" and b["gia_tri_goc"]}

    def che(s):
        s = DIEN_THOAI.sub("[điện thoại]", EMAIL.sub("[email]", s or ""))
        for t in sorted(nguoi, key=len, reverse=True):
            s = s.replace(t, "[tên]")
        return s

    # Số người xem đã chỉ là không phải của đội thì không đi tiếp vào bất kỳ phần nào.
    loai_bo = set(h["khong_cua_doi"])
    goc = {b["id"]: b["trich"] for b in bc}
    o_cam = {_cho(b) for b in bc if b["id"] in loai_bo}  # cùng số ở cùng trang mà máy đọc hai lần thì bỏ cả hai
    bc = [{**b, "trich": che(b["trich"])} for b in bc if b["trang_thai"] == "khop" and _cho(b) not in o_cam]
    con = [c for c in h["canh_bao"] if not c["danh_gia"] or c["danh_gia"]["ket_qua"] != "bao_nham"]
    # Người xem nói máy báo nhầm "Chữ ẩn" hay "Trang không đọc được" thì chữ ở đó vẫn chưa được máy đọc: phải nói cho giám khảo biết.
    chua_doc = [c for c in h["canh_bao"] if c not in con and (c["loai"] == "chu_an" or c["loai"] == "khong_doc_duoc" and not c["chu_tu_anh"] and not any(n["trich"] for n in c["nguon"]))]
    # Chuyện đội khác, chữ ẩn và máy đọc lệch là việc của ban tổ chức, không đưa cho giám khảo.
    khac = [c for c in con if c["loai"] in ("mau_thuan", "can_hoi", "tong_sai", "trung_dong") and _con_khac(c, loai_bo)]
    theo = {}
    for t in {c["chi_tieu"] for c in khac}:
        theo[t] = [c for c in khac if c["chi_tieu"] == t]
    # Bảng cộng sai thì tổng kinh phí cũng chưa chắc: đưa sang cạnh bảng, không để ở phần số liệu.
    so_lieu = [t for t in SO_LIEU if t not in theo and not (t == "total_budget" and any(c["loai"] == "tong_sai" for c in khac))]
    return {"h": h, "che": che, "goc": goc, "chua_doc": chua_doc, "so_lieu": so_lieu, "khuon": lan["khuon"], "khac": theo, "chua_thay": [c for c in con if c["loai"] == "thieu" or (c["loai"] == "dieu_kien" and c["chi_tieu"] != "so_thanh_vien")],
            "chua_chac": [c for c in con if c["loai"] in ("can_nguoi_xem", "khong_doc_duoc") and not (loai_bo & {n["id"] for n in c["nguon"]})], "bc": {t: [b for b in bc if b["truong"] == t] for t in {b["truong"] for b in bc}}}


# --- Từng ý. data-bc, data-ph, data-them: mã trong sổ.

def _nguon(ds):
    return "; ".join(f"<span>{escape(x)}</span>" for x in dict.fromkeys(loi_van.noi(b) for b in ds))


def _nhom(ds):
    """Gộp các nơi ghi cùng giá trị, cùng thời điểm. Nơi không ghi thời điểm nhập vào nhóm cùng giá trị."""
    nhom = {}
    for b in ds:
        nhom.setdefault(b["gia_tri_goc"], []).append(b)
    for ds in nhom.values():
        luc = sorted({b["thoi_diem"] for b in ds if b["thoi_diem"]}) or [None]
        for i, t in enumerate(luc):
            yield [b for b in ds if b["thoi_diem"] == t or (i == 0 and not b["thoi_diem"])]


def _gia_tri(truong, ds):
    # Có nơi không ghi thời điểm thì không gán thời điểm chung; câu trích vẫn cho thấy nơi nào ghi.
    luc = ds[0]["thoi_diem"] if all(b["thoi_diem"] for b in ds) else None
    phu = [loi_van.gia_tri("", luc)] if luc and truong != "launch_date" else []
    phu += ["kế hoạch"] if all(b["loai"] == "kế hoạch" for b in ds) else []
    return f'<b class="gt">{escape(loi_van.gia_tri(truong, ds[0]["gia_tri_goc"]))}</b>' + (f' <span class="phu">{escape(", ".join(phu))}</span>' if phu else "")


def _ma(ds):
    return " ".join(b["id"] for b in ds)


def _dai_dien(ds):
    return next((b for b in ds if b["thoi_diem"]), ds[0])


def _quanh_so(b):
    """Đoạn quanh con số trong câu trích dài, vẫn nguyên văn."""
    from application_room import SO, con_so   # application_room.py nạp tệp này trước
    chu = " ".join(b["trich"].split())
    if not (x := con_so(b["gia_tri_goc"], chu)):
        return b["trich"]
    m = [m for m in SO.finditer(chu) if m[0] == x[0]][x[1]]
    dau, cuoi = chu.rfind(" ", 0, max(0, m.start() - 60)) + 1, chu.find(" ", min(len(chu), m.end() + 60))
    return ("…" if dau else "") + (chu[dau:cuoi] + "…" if cuoi > 0 else chu[dau:])


def _o(truong, ds, rut=False):
    """Một giá trị: số, nguồn, câu trích."""
    b = _dai_dien(ds)
    return f'<div class="o" data-bc="{_ma(ds)}" data-truong="{truong}"><p>{_gia_tri(truong, ds)}</p><p class="trich">“{escape(_quanh_so(b) if rut else b["trich"])}”</p><p class="ng">{_nguon(ds)}</p></div>'


def _khac_nhau(d, truong):
    """Mọi số đều được ghi ra, xếp theo thứ tự trong sổ. Không chọn số nào."""
    ra = []
    for c in d["khac"][truong]:
        ma = {(n["tep"], n["trang"], n["gia_tri"]) for n in c["nguon"]}
        ds = [b for b in d["bc"].get(truong, []) if (b["tep"], b["trang"], b["gia_tri_goc"]) in ma]
        nhom = list(_nhom(ds))
        if c["loai"] in ("mau_thuan", "can_hoi") and len(nhom) > 1:
            trich = {_dai_dien(x)["trich"] for x in nhom}
            o = "".join(_o(truong, x, len(trich) == 1 and len(min(trich)) > DAI) for x in nhom)
        else:
            o = f'<div class="o rong" data-ph="{c["id"]}"><p class="gt">{escape(c["tom_tat"])}</p><p class="ng">{_nguon([n for n in c["nguon"] if n["tep"]])}</p></div>'
            if c["loai"] == "tong_sai":
                o += "".join(_o("total_budget", x) for x in _nhom(d["bc"].get("total_budget", [])))
        ra.append(f'<div class="cap"><h3>{escape(TEN.get(truong, c["ten"]))}</h3><div class="canh">{o}</div>' + (f'<p class="ghi" style="grid-column:2">{CUNG_TRANG}</p>' if c["cung_cho"] else "") + "</div>")
    return "".join(ra)


def _hang(d, truong, ten=True):
    ra = []
    for i, ds in enumerate(_nhom(d["bc"].get(truong, []))):
        b = next((b for b in ds if b["thoi_diem"]), ds[0])
        ra.append(f'<tr data-bc="{_ma(ds)}" data-truong="{truong}"><th>{escape(TEN[truong]) if ten and not i else ""}</th><td>{_gia_tri(truong, ds)}</td>'
                  f'<td class="trich">“{escape(b["trich"])}”</td><td class="ng">{_nguon(ds)}</td></tr>')
    return "".join(ra)


def _y(d, truong):
    return "".join(f'<div class="y" data-bc="{b["id"]}"><h3>{escape(TEN[truong])}</h3><p class="trich lon">“{escape(b["trich"])}”</p><p class="ng">{escape(loi_van.noi(b))}</p></div>'
                   for b in d["bc"].get(truong, [])[:1] if b["trich"])


def _con_ho(d):
    """Chưa thấy, đọc chưa chắc, và lỗi người xem thêm."""
    ra = [f'<li data-ph="{c["id"]}"><b>{escape(c["ten"])}</b>: {"có nhắc tới nhưng chưa thấy địa chỉ link" if c["goi_y"] else "chưa tìm thấy"} <span class="ng">Đã tìm trong {escape(", ".join(t["ten"] for t in d["h"]["tep"]))}</span></li>' for c in d["chua_thay"]]
    ra += [f'<li data-{"bc" if c["loai"] == "can_nguoi_xem" else "ph"}="{c["id"]}"><b>{escape(c["ten"])}</b>: máy đọc chưa chắc, cần mở tệp gốc <span class="ng">{_nguon(c["nguon"])}</span></li>' for c in d["chua_chac"]]
    ra += [f'<li data-ph="{c["id"]}"><b>Chữ máy chưa đọc</b>: có chữ không nằm trong bản này, cần mở tệp gốc <span class="ng">{_nguon(c["nguon"])}</span></li>' for c in d["chua_doc"]]
    ra += [f'<li data-them="{x["id"]}"><b>Người xem ghi thêm</b>: <span class="loi">{escape(x["noi_dung"])}</span> <span class="ng">{escape(loi_van.noi(x))}</span></li>' for x in d["h"]["nguoi_them"]]
    return "".join(ra)


def _dau(d, ten_ban):
    h, q = d["h"], d["h"]["quyet_dinh"][-1]
    ngay = "/".join(str(int(x)) for x in q["luc"][:10].split("-")[::-1])
    return (f'<header><div class="nhan"><span class="thu">Bản thử, dữ liệu giả lập</span><span class="nhap">Nháp, chờ người duyệt</span></div>'
            f'<h1><span data-co="ho_so">{escape(h["ho_so"])}</span> <span data-co="ten">{escape(h["ten"])}</span></h1>'
            f'<p>{ten_ban}. Hồ sơ phiên bản <span data-co="phien_ban">{h["phien_ban"]}</span>, được <span data-co="nguoi">{escape(q["nguoi"])}</span> quyết Đạt ngày <span data-co="ngay">{ngay}</span>.</p></header>')


def cho_ai(d):
    """Những gì AI được đọc để viết tóm tắt: câu trích đã che tên, email, và chỉ mục không còn ghi khác nhau."""
    # Số thành viên thường nằm trong câu liệt kê tên đã che, và bảng bên dưới đã có, nên không đưa.
    ds = [b for t in Y_CHINH for b in d["bc"].get(t, [])[:1]] + [ds[0] for t in d["so_lieu"] if t != "so_thanh_vien" for ds in _nhom(d["bc"].get(t, []))]
    lech = {n for t in d["khac"] if t != "budget" for b in d["bc"].get(t, []) for n in _SO.findall(loi_van.gia_tri(t, b["gia_tri_goc"]))}
    return {"trich": [{"id": b["id"], "muc": TEN[b["truong"]], "ke_hoach": b["loai"] == "kế hoạch", "trich": b["trich"]} for b in ds if b["trich"]], "so_dang_lech": sorted(lech)}


def _dich(c):
    """Bản tiếng Anh và tiếng Trung AI viết cùng lúc. Giấy in ra vẫn là tiếng Việt, màn hình lấy bản này khi đổi tiếng."""
    return "".join(f' data-{t}="{escape(c[f"chu_{t}"])}"' for t in ("en", "zh") if c.get(f"chu_{t}"))


def _tom_tat(d):
    if not d.get("tom_tat"):
        return ""
    theo = {b["id"]: b for ds in d["bc"].values() for b in ds}
    cau = "".join(f'<p class="cau" data-cau="{" ".join(c["nguon"])}"><span class="viet"{_dich(c)}>{escape(c["chu"])}</span> <span class="ng">{_nguon([theo[n] for n in c["nguon"]])}</span></p>' for c in d["tom_tat"]["ket_qua"]["cau"])
    return f'<section class="tom-tat"><h2>Tóm tắt <span class="ghi">AI viết nháp từ câu trích của đội, người duyệt đọc lại trước khi chuyển</span></h2>{cau}</section>'


def ban_1_trang(d):
    than = _dau(d, "Bản giới thiệu cho giám khảo") + _tom_tat(d)
    # Tóm tắt đã dẫn câu trích nào thì không in lại câu đó, để vừa một trang. Bộ tài liệu chấm vẫn có đủ.
    da_dan = {n for c in (d.get("tom_tat") or {"ket_qua": {"cau": []}})["ket_qua"]["cau"] for n in c["nguon"]}
    if y := "".join(_y(d, t) for t in Y_CHINH if not any(b["id"] in da_dan for b in d["bc"].get(t, []))):
        than += f'<section class="hai">{y}</section>'
    hang = "".join(_hang(d, t) for t in d["so_lieu"])
    if hang:
        than += f'<section><h2>Số liệu đội nêu</h2><table>{hang}</table></section>'
    if d["khac"]:
        than += '<section class="khac"><h2>Hồ sơ ghi khác nhau, chưa rõ số nào đúng</h2>' + "".join(_khac_nhau(d, t) for t in sorted(d["khac"], key=lambda t: SO_LIEU.index(t) if t in SO_LIEU else 99)) + "</section>"
    if ho := _con_ho(d):
        than += f'<section><h2>Chưa thấy hoặc cần xem lại</h2><ul>{ho}</ul></section>'
    than += "<footer>Trong dấu ngoặc kép là lời của đội. Medaka chép hoặc tóm lại từ hồ sơ, không nhận xét, không đề nghị điểm, và chưa ai xác nhận các số này là đúng.</footer>"
    return _trang("mot gon" if d.get("tom_tat") else "mot", f'{d["h"]["ho_so"]} bản giới thiệu', than)


def bo_tai_lieu(d):
    """Ba phần: tệp gốc, bằng chứng xếp theo tiêu chí, phiếu chấm để trống."""
    tc = khuon.nap(d["khuon"])["tieu_chi"]
    xep = chuong_trinh.muc("tieu-chi", d["khuon"])
    if len(tc) != len(xep):
        raise LoiSo("criteria.json không khớp số tiêu chí trong khuon/.")
    than = _dau(d, "Bộ tài liệu chấm")
    than += '<section><h2>Tệp gốc</h2><ul>' + "".join(f'<li data-tep="{t["bam"]}">{escape(t["ten"])}</li>' for t in d["h"]["tep"]) + "</ul>"
    than += '<p class="ghi">Máy chỉ trích một số mục. Phần này giúp tìm nhanh, không thay việc đọc tệp gốc.</p><p class="ghi">Tên người và email đã được ẩn trong tài liệu này. Tệp gốc vẫn còn các thông tin đó.</p></section>'
    than += "<section><h2>Bằng chứng xếp theo tiêu chí</h2>" + f'<p class="ghi">Cách xếp: {escape(chuong_trinh.cach_xep(d["khuon"]))}.</p>'
    da_dung = set()
    for i, (t, x) in enumerate(zip(tc, xep)):
        than += f'<div class="tc"><h3 class="ten-tc" data-tc="{i}">{escape(t["ten"])}</h3><p class="ghi">{escape(x["y"])}</p>'
        than += "".join(_y(d, k) for k in x["truong"] if k in Y_CHINH)
        hang = "".join(_hang(d, k) for k in x["truong"] if k in d["so_lieu"])
        than += f"<table>{hang}</table>" if hang else ""
        than += "".join('<p class="chua-ro">Ghi khác nhau, chưa rõ số nào đúng</p>' * (n == 0) + _khac_nhau(d, k) for n, k in enumerate(k for k in x["truong"] if k in d["khac"]))
        da_dung |= set(x["truong"])
        video = d["bc"].get("demo_video", []) if "demo_video" in x["truong"] else []
        than += "".join(f'<div class="y" data-bc="{b["id"]}"><h3>Video demo</h3><p class="trich">“{escape(b["trich"])}”</p><p class="ng">{escape(loi_van.noi(b))}</p></div>' for b in video) + "</div>"
    if sot := (set(d["khac"]) | set(SO_LIEU)) - da_dung:
        raise LoiSo(f"criteria.json chưa xếp: {', '.join(sorted(sot))}")
    if ho := _con_ho(d):
        than += f'<div class="tc"><h3 class="ten-tc">Chưa thấy hoặc cần xem lại</h3><ul>{ho}</ul></div>'
    than += '</section><section class="phieu"><h2>Phiếu chấm hồ sơ <span data-co="ho_so">' + escape(d["h"]["ho_so"]) + '</span></h2><p class="ke">Giám khảo:<i></i>Ngày:<i class="ngan"></i></p>'
    than += '<p class="hop"><span></span>Tôi không có quan hệ với đội này.</p><p class="hop"><span></span>Tôi có quan hệ với đội này và dừng chấm. Báo ban tổ chức.</p>'
    than += "<table><tr><th>Tiêu chí</th><th>Tối đa</th><th>Điểm</th><th>Lý do, kèm tệp và trang đã xem</th></tr>"
    than += "".join(f'<tr data-tc="{i}"><td>{escape(t["ten"])}</td><td class="toi-da">{t["diem"]}</td><td></td><td></td></tr>' for i, t in enumerate(tc))
    than += '</table><p class="ghi">Ô điểm để trống. Medaka không điền điểm và không đề nghị điểm.</p></section>'
    return _trang("bo", f'{d["h"]["ho_so"]} bộ tài liệu chấm', than)


def _trang(lop, ten, than):
    return f'<html lang="vi"><head><meta charset="utf-8"/><title>{escape(ten)}</title><style>{(DAY / "print.css").read_text(encoding="utf-8")}</style></head><body class="{lop}">{than}</body></html>'


# --- In PDF. Trình duyệt chạy ngầm, và LibreOffice của slides_to_pdf.py, phải tắt cùng Medaka, kể cả khi Medaka bị tắt ngang. Chỉ đụng tới đúng cây tiến trình mở ở đây, không tìm theo tên nên không chạm Chrome của người dùng.

_DANG_IN = set()   # Linux, macOS: nhóm tiến trình đang in, để tắt khi Python thoát


def _tat_nhom(pid):
    _DANG_IN.discard(pid)
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


atexit.register(lambda: [_tat_nhom(pid) for pid in [*_DANG_IN]])


class QuaBoNho(subprocess.SubprocessError):
    """Lệnh đòi nhiều bộ nhớ hơn mức cho phép nên đã bị tắt."""


def _bo_nho_nhom(nhom):
    """Linux: số byte bộ nhớ cả nhóm tiến trình đang giữ. Không dùng setrlimit, vì nó đếm cả vùng địa chỉ LibreOffice chỉ đặt chỗ mà không dùng. macOS không có /proc nên ra 0, ở đó chỉ còn giới hạn giờ."""
    trang = 0
    for p in Path("/proc").glob("[0-9]*/stat"):
        try:
            o = p.read_text(errors="replace").rsplit(")", 1)[1].split()   # tên tiến trình có thể chứa dấu cách và ngoặc
        except OSError:   # vừa thoát
            continue
        trang += int(o[21]) if int(o[2]) == nhom else 0
    return trang * os.sysconf("SC_PAGE_SIZE")


def _doi_xong(p, giay, qua):
    """Đợi lệnh xong và trả mã thoát. qua(): đã chạm trần bộ nhớ chưa."""
    het = time.monotonic() + giay
    while True:
        try:
            ma = p.wait(max(0, min(.3, het - time.monotonic())))
        except subprocess.TimeoutExpired:
            ma = None
        if qua():
            raise QuaBoNho(f"{p.args[0]} cần quá nhiều bộ nhớ")
        if ma is not None:
            return ma
        if time.monotonic() >= het:
            raise subprocess.TimeoutExpired(p.args, giay)


def _job(tran=None):
    """Windows: hộp tiến trình tự tắt mọi thứ bên trong khi tay cầm cuối cùng đóng lại. Medaka thoát kiểu gì thì Windows cũng đóng tay cầm này.
    tran: số byte cả hộp được dùng. Trả (kernel32, hộp, hàm cho biết đã có lần xin bộ nhớ nào bị từ chối vì chạm trần chưa)."""
    k, w = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.c_void_p
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w, [w, w]
    k.SetInformationJobObject.argtypes = [w, ctypes.c_int, w, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes, k.CloseHandle.argtypes, k.TerminateJobObject.argtypes = [w, w], [w], [w, ctypes.c_uint]
    k.CreateIoCompletionPort.restype, k.CreateIoCompletionPort.argtypes = w, [w, w, w, ctypes.c_uint32]
    k.GetQueuedCompletionStatus.argtypes = [w, w, w, w, ctypes.c_uint32]
    job = k.CreateJobObjectW(None, None)
    tin = (ctypes.c_uint64 * 18)()   # JOBOBJECT_EXTENDED_LIMIT_INFORMATION trên máy 64 bit, LimitFlags nằm ở byte 16
    tin[2] = 0x2000   # KILL_ON_JOB_CLOSE
    if tran:
        tin[2] |= 0x200   # JOB_MEMORY
        tin[15] = tran   # JobMemoryLimit
    if not job:
        raise OSError(ctypes.get_last_error(), "Windows không mở được hộp tiến trình")
    k.SetInformationJobObject(job, 9, ctypes.byref(tin), ctypes.sizeof(tin))
    cong = k.CreateIoCompletionPort(ctypes.c_void_p(-1), None, None, 1) if tran else None   # Windows báo chuyện chạm trần vào đây
    if cong:
        k.SetInformationJobObject(job, 7, ctypes.byref((w * 2)(None, cong)), ctypes.sizeof(w * 2))

    def qua():
        ma, khoa, tin_kem = ctypes.c_uint32(), w(), w()
        while cong and k.GetQueuedCompletionStatus(cong, ctypes.byref(ma), ctypes.byref(khoa), ctypes.byref(tin_kem), 0):
            if ma.value in (9, 10):   # PROCESS_MEMORY_LIMIT, JOB_MEMORY_LIMIT
                return True
        return False
    qua.dong = lambda: cong and k.CloseHandle(cong)
    return k, job, qua


def _chay_kin(lenh, giay, tran=None):
    """Chạy một lệnh tới khi xong, hết giờ, hoặc cả cây tiến trình dùng quá tran byte bộ nhớ, rồi tắt sạch nó và mọi tiến trình con."""
    im = dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL)
    if os.name != "nt":
        p = subprocess.Popen(lenh, start_new_session=True, **im)
        _DANG_IN.add(p.pid)
        try:
            ma = _doi_xong(p, giay, lambda: tran and _bo_nho_nhom(p.pid) > tran)
        finally:
            _tat_nhom(p.pid)
            p.wait()
    else:
        k, job, qua = _job(tran)
        p = subprocess.Popen(lenh, creationflags=0x4, **im)   # mở ở trạng thái dừng, vào hộp rồi mới cho chạy, để không tiến trình con nào lọt ra ngoài
        try:
            k.AssignProcessToJobObject(job, int(p._handle))
            ctypes.WinDLL("ntdll").NtResumeProcess(ctypes.c_void_p(int(p._handle)))
            ma = _doi_xong(p, giay, qua)
        finally:
            k.TerminateJobObject(job, 1)
            k.CloseHandle(job)
            qua.dong()
            p.kill()
            p.wait()
    if ma:
        raise subprocess.CalledProcessError(ma, lenh)


def in_pdf(html, dich):
    td = duong_dan.trinh_duyet()
    if not td:
        raise LoiSo("Cần Chrome hoặc Edge để in PDF.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tam:
        (Path(tam) / "a.html").write_text("<!DOCTYPE html>" + html, encoding="utf-8")
        _chay_kin([td, "--headless=new", "--disable-gpu", f"--user-data-dir={tam}/p", "--no-pdf-header-footer", f"--print-to-pdf={tam}/a.pdf", (Path(tam) / "a.html").as_uri()], 60)
        Path(dich).write_bytes((Path(tam) / "a.pdf").read_bytes())
