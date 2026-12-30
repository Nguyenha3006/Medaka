"""Tự nhận hồ sơ: thí sinh nộp là máy lấy vào, so với hạn, xếp đúng hạn hay trễ hạn, rồi chạy nhánh 1, 2, 3. Không ai phải tải từng bộ lên.

Mọi nguồn đổ về một chỗ là thư mục hop-nhan của sổ: trang nộp cho thí sinh (server/applicant_portal.py), hộp thư (mailbox_intake.py), hoặc tệp ai đó lưu vào.
Đúng hạn và rõ ràng thì máy tự đưa vào sổ. Trễ hạn, hoặc không chắc là của ai, thì để người quyết: máy không tự loại bài nào.
"""
import hashlib
import json
import re
import sqlite3
import sys
import threading
import traceback
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import read_images as doc_anh  # noqa: E402
import intake_channels as kenh  # noqa: E402
import intake as nhan  # noqa: E402
from call_ai import goi_gemini  # noqa: E402
from so_cai import LoiSo, _ma_moi, bay_gio  # noqa: E402
from rulebook_ledger import KHUON  # noqa: E402
from review_ledger import _bat_buoc  # noqa: E402

DA_QUYET = ("dat", "khong_dat", "qua_han", "khong_dat_hoac_qua_han", "bao_cao_sau_xet_chon", "can_quyet_lai")
KHOA = threading.Lock()   # hai người nộp cùng lúc không lấy trùng mã


def han_nop():
    return chuong_trinh.han_nop(KHUON)


def tre(luc, han):
    """Trễ bao nhiêu giây; 0 là đúng hạn. Hạn 23:59 thì 23:59:59 vẫn đúng hạn."""
    return max(0, int((luc - han - timedelta(minutes=1)).total_seconds()) + 1) if luc >= han + timedelta(minutes=1) else 0


# --- Một bài nộp nằm trong hộp

def ghi_kem(so, ten, **k):
    """Ghi giờ tới và nguồn của một mục, trước khi đặt mục đó vào hộp. Người lưu tệp tay vào hộp thì không có tệp này."""
    (kenh.thu_muc_hop(so) / f".{ten}.nop.json").write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")


def _kem(p):
    try:
        return json.loads((p.parent / f".{p.name}.nop.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gio(x):
    try:
        d = datetime.fromisoformat(x) if x else None
    except ValueError:
        return None
    return d if d and d.tzinfo else None


def _luc_den(p, k, thu, han):
    """(giờ tới, lấy ở đâu, câu cần hỏi người). Giờ người gửi tự ghi có thể sai, nên chỉ tin khi có giờ khác chứng minh."""
    if d := _gio(k.get("luc")):
        return d, k.get("gio_tu", "may_medaka"), None
    if d := _gio((thu or {}).get("nhan")):
        return d, "trong_thu", None
    t, gui = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc), _gio((thu or {}).get("luc"))
    if not han or not tre(t, han):   # tệp đã nằm trên máy này trước hạn thì chắc chắn tới trước hạn
        return t, "tep", None
    if gui and tre(gui, han):
        return gui, "nguoi_gui", None
    return (gui, "nguoi_gui", "Thư chỉ có giờ do người gửi ghi, chưa chắc tới trước hạn") if gui else (t, "tep", "Tệp được lưu vào hộp sau hạn và không ghi giờ gửi")


def _dia_chi(x):
    return parseaddr(str(x or ""))[1].strip().lower() or None


def mail_doi(so, ma):
    """Địa chỉ đội dùng ở lần nộp gần nhất có ghi địa chỉ, để điền sẵn người nhận thư. Tệp do người tải lên thì không có, trả None."""
    return next((d for n in reversed(so.cac_nguon_nop()) if n["ho_so"] == ma and (d := _dia_chi((n.get("thu") or {}).get("gui")))), None)


def _nguoi_cu(so, ma):
    """(các địa chỉ, các khóa nộp lại) của những lần nộp trước cho mã này."""
    with so._mo() as c:
        ds = so._chay(c, "SELECT t.gui, t.khoa FROM tiep_nhan t JOIN tiep_nhan_viec v ON v.tiep_nhan = t.id WHERE v.viec = 'vao_so' AND v.ho_so = ?", ma)
    return ({d["gui"] for d in ds} | {_dia_chi((n.get("thu") or {}).get("gui")) for n in so.cac_nguon_nop() if n["ho_so"] == ma}) - {None}, {d["khoa"] for d in ds} - {None}


_ma_sai = nhan.ma_sai


def _hoi_ma_cu(so, h, nguon, gui, khoa):
    """Mã này đã có hồ sơ h: vì sao máy không tự ghi thêm bản mới, None là ghi được."""
    dia_chi, cac_khoa = _nguoi_cu(so, h["ho_so"])
    if h["du_an"]:
        return "Mã này là báo cáo của một dự án đã được chọn"
    if not (khoa in cac_khoa if nguon == "cong_nop" else gui and gui in dia_chi):
        return "Mã này đã có hồ sơ, và chưa chắc cùng một người nộp"
    return "Hồ sơ này đã có quyết định" if h["trang_thai"] in DA_QUYET else None


def xep(so, p, k, x):
    """Xếp một mục mới vào nhóm. x: kết quả kenh.xem, k: phần ghi kèm. Trả các cột của bảng tiep_nhan."""
    ma, gui, khoa, thu = k.get("ma") or x["ma"], _dia_chi(k.get("gui") or (x["thu"] or {}).get("gui")), k.get("khoa"), x["thu"]
    try:
        ma = nhan.ma_dung(so, ma) or None
    except LoiSo as e:   # không rõ là hồ sơ nào trong sổ: để người chọn, không dừng các bài sau
        x = {**x, "loi": x["loi"] or str(e).rstrip(".")}
    h = _dang_giu(so, ma)
    loai, han, hoi = "nop", (han_nop() or {}).get("luc"), None
    if h and h["trang_thai"] == "yeu_cau_bo_sung" and h["bo_sung"]["han"]:
        loai, han = "bo_sung", chuong_trinh.cuoi_ngay(h["bo_sung"]["han"], KHUON)
    luc, gio_tu, hoi_gio = _luc_den(p, k, thu, han)
    giay = tre(luc, han) if han else 0
    if x["loi"]:
        hoi = x["loi"]
    elif not x["tep"]:
        hoi = "Không có tệp nào máy đọc được"
    elif h:
        hoi = _hoi_ma_cu(so, h, k.get("nguon"), gui, khoa)
    elif _ma_sai(ma):
        hoi = "Không thấy mã hồ sơ trong tiêu đề"
    nhom = "tre_han" if giay and not x["loi"] and gio_tu != "tep" else "cho_nguoi" if hoi or hoi_gio else "dung_han"
    vi_sao = hoi or (hoi_gio if nhom == "cho_nguoi" else "Bản nộp trước vẫn được giữ" if giay and h else None)
    return {"ho_so": ma if h or not _ma_sai(ma) else None, "gui": gui, "khoa": khoa, "luc_den": luc.isoformat(timespec="seconds"), "gio_tu": gio_tu, "loai_han": loai, "han": han and han.isoformat(timespec="seconds"),
            "tre_giay": giay if han else None, "xep": nhom, "vi_sao": vi_sao}


def _dang_co(so):
    with so._mo() as c:
        return so._chay(c, "SELECT DISTINCT ho_so FROM tep")


def _dang_giu(so, ma):
    return so.ho_so(ma) if ma and any(t["ho_so"] == ma for t in _dang_co(so)) else None


# --- Ghi sổ

def _dong(so, c, dk="1 = 1", *ts):
    """Các bài nộp kèm việc mới nhất."""
    return so._chay(c, f"SELECT t.*, v.viec, v.ho_so AS vao_ho_so, v.phien_ban, v.giu_tep_cu, v.nguoi, v.ly_do, v.luc AS luc_viec FROM tiep_nhan t LEFT JOIN tiep_nhan_viec v "
                       f"ON v.id = (SELECT id FROM tiep_nhan_viec WHERE tiep_nhan = t.id ORDER BY id DESC LIMIT 1) WHERE {dk} ORDER BY t.luc_den DESC, t.id DESC", *ts)


def tinh_trang(d):
    if d["viec"]:
        return {"vao_so": "da_vao_so", "hong": "cho_nguoi", "nhan": "dang_doc", "khong_nhan": "khong_nhan"}[d["viec"]]
    return {"dung_han": "dang_doc"}.get(d["xep"], d["xep"])


def _ghi_viec(so, tn, viec, **k):
    with so._mo() as c:
        so._them(c, "tiep_nhan_viec", id=_ma_moi(), tiep_nhan=tn, viec=viec, luc=bay_gio(), **k)


def _ghi_moi(so, p):
    """Một mục vừa thấy trong hộp: cất bản gốc vào kho, xếp nhóm, ghi một dòng."""
    cac, k = kenh._doc_muc(p), _kem(p)
    muc = kenh.bam((p.name + kenh._bam_muc(cac)).encode()) if k else kenh._bam_muc(cac)   # hai lần nộp cùng bộ tệp vẫn là hai bài
    x = {"loi": None, "tep": [], "bo_qua": [], "thu": None, "ma": None}
    with so._mo() as c:
        if so._chay(c, "SELECT 1 FROM tiep_nhan WHERE muc = ? AND ten = ?", muc, p.name):
            return
    try:
        x |= kenh.xem(cac)
    except LoiSo as e:
        x["loi"] = str(e).rstrip(".")
    if not x["ma"] and (m := re.match(r"\W*([A-Za-z]+[-_]?\d+)(?![A-Za-z0-9])", p.stem)) and k.get("nguon") != "hop_thu":
        x["ma"] = m[1]
    if k.get("gui"):
        x["thu"] = {"gui": k["gui"], "tieu_de": k.get("tieu_de", ""), "luc": k.get("luc")}
    goc = [{"ten": t, "bam": kenh.bam(nd)} for t, nd in cac]
    for g, (_, nd) in zip(goc, cac):
        so._luu_tep(g["bam"], nd)
    da = next((n for n in so.cac_nguon_nop() if n["muc"] == muc), None)   # người đã nhận mục này từ trước khi có phần tự nhận
    dong = {**xep(so, p, k, x), "id": _ma_moi(), "muc": muc, "ten": p.name, "nguon": k.get("nguon", "hop_nhan"), "luc": bay_gio(),
            "chi_tiet": json.dumps({"goc": goc, "co": sum(len(nd) for _, nd in cac), "tep": x["tep"], "bo_qua": x["bo_qua"], "thu": x["thu"]}, ensure_ascii=False)}
    with so._mo() as c:
        so._them(c, "tiep_nhan", **dong)
        if da:
            so._them(c, "tiep_nhan_viec", id=_ma_moi(), tiep_nhan=dong["id"], viec="vao_so", ho_so=da["ho_so"], phien_ban=da["phien_ban"], luc=bay_gio())


DO_DANG = 2   # máy tắt giữa chừng bấy nhiêu lần ở cùng một bài thì không tự đọc bài đó nữa, để một tệp làm treo máy không chặn mọi bài đến sau


def _dem_do_dang(so, id, doi=None):
    """Số lần đã bắt đầu đọc bài này mà chưa đọc xong. doi: ghi số mới, 0 là xóa. Tệp nhỏ cạnh sổ, vì lúc tiến trình bị tắt thì không kịp ghi gì vào sổ."""
    p = so.thu_muc / "dang-doc.json"
    try:
        dem = json.loads(p.read_text(encoding="utf-8"))
        n = int(dem.get(id, 0))
    except (OSError, ValueError, AttributeError, TypeError):
        dem, n = {}, 0
    if doi is not None:
        dem = {**{k: v for k, v in dem.items() if k != id}, **({id: doi} if doi else {})}
        tam = p.with_suffix(".tam")
        tam.write_text(json.dumps(dem), encoding="utf-8")
        tam.replace(p)
    return n


def _dua_vao_so(so, d, goi, goi_anh):
    n = _dem_do_dang(so, d["id"])
    if n >= DO_DANG:
        _dem_do_dang(so, d["id"], 0)
        return _ghi_viec(so, d["id"], "hong", ho_so=d["vao_ho_so"] or d["ho_so"], ly_do="Máy bị tắt giữa chừng nhiều lần khi đọc bài này. Mở tệp xem trước rồi hãy cho nhận lại")
    _dem_do_dang(so, d["id"], n + 1)
    try:
        _doc_mot_bai(so, d, goi, goi_anh)
    finally:
        _dem_do_dang(so, d["id"], 0)


def _doc_mot_bai(so, d, goi, goi_anh):
    ct = json.loads(d["chi_tiet"])
    ma = d["vao_ho_so"] or d["ho_so"]
    giu = bool(d["giu_tep_cu"]) if d["viec"] == "nhan" else d["loai_han"] == "bo_sung"
    kem = {"nguon": d["nguon"], "tiep_nhan": {k: d[k] for k in ("luc_den", "gio_tu", "loai_han", "han", "tre_giay", "nguoi", "ly_do")}}
    if ct["thu"] and d["nguon"] == "cong_nop":
        kem["thu"] = ct["thu"]
    try:
        ma = nhan.ma_dung(so, ma)
        # Lúc xếp nhóm thì mã còn trống, nhưng một bài tới cùng lúc có thể vừa vào sổ với chính mã này. Người đã cho nhận, hay chính bài này đang đọc lại, thì không hỏi nữa.
        if not d["viec"] and (h := _dang_giu(so, ma)) and not any((n["muc"], n["ho_so"]) == (d["muc"], ma) for n in so.cac_nguon_nop()) and (hoi := _hoi_ma_cu(so, h, d["nguon"], d["gui"], d["khoa"])):
            return _ghi_viec(so, d["id"], "hong", ho_so=ma, ly_do=hoi)
        tep = [(g["ten"], (so.thu_muc / "tep" / g["bam"]).read_bytes()) for g in ct["goc"]]
        n = nhan.ho_so(so, ma, tep, KHUON, giu, "hop_nhan", d["muc"], kem)
        ma = n["ho_so"]
        nhan.ca_ba(so, ma, n["phien_ban"], n["khuon"], goi, goi_anh)
    except sqlite3.OperationalError:
        raise   # sổ đang bận: lượt sau thử lại, không phải lỗi của bài này
    except Exception as e:   # một bài hỏng không được chặn các bài sau
        if not isinstance(e, LoiSo):
            traceback.print_exc()
        return _ghi_viec(so, d["id"], "hong", ho_so=ma, ly_do=str(e).rstrip(".") if isinstance(e, LoiSo) else "Máy gặp lỗi khi đọc bài này")
    _ghi_viec(so, d["id"], "vao_so", ho_so=ma, phien_ban=n["phien_ban"], giu_tep_cu=int(giu))


def mo_nhan(so):
    """Bộ luật đã duyệt và chưa đổi thì mới nhận."""
    return so.luat()["trang_thai"] == "da_duyet"


def _muc_cho(so):
    return [p for p in sorted(kenh.thu_muc_hop(so).iterdir(), key=lambda p: (p.stat().st_mtime, p.name)) if not p.name.startswith((".", "~$")) and (p.is_dir() or kenh._duoi(p.name) in kenh.GOI)]


def _dau(p):
    tep = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
    return [(str(f), s.st_mtime_ns, s.st_size) for f in tep for s in (f.stat(),)]


def mot_luot(so, goi=goi_gemini, goi_anh=doc_anh.goi_anh, da_thay=None, nghi=lambda: False):
    """Nhận hết những gì đang có trong hộp. da_thay: {tên mục: (dấu, đã ghi chưa)} của các lượt trước, để không đọc lại tệp và không đọc tệp đang chép dở. nghi() là True thì dừng sau bài đang đọc, các bài còn lại đợi lần mở sau. Trả số bài vừa đọc xong."""
    if not mo_nhan(so):
        return 0
    for p in _muc_cho(so):
        try:
            dau = _dau(p)
            cu, xong = (da_thay or {}).get(p.name, (None, False))
            if xong and cu == dau:
                continue
            if on := da_thay is None or cu == dau or bool(_kem(p)):   # tệp người ta đang chép vào thì đợi tới lượt sau, khi nó đứng yên
                _ghi_moi(so, p)
        except OSError:   # tệp đang bị chương trình khác giữ
            continue
        if da_thay is not None:
            da_thay[p.name] = (dau, on)
    so_bai = 0
    while not nghi() and mo_nhan(so):   # đọc lại sổ sau mỗi bài: trong lúc máy đọc, người có thể vừa bấm nhận thêm
        with so._mo() as c:
            cho = [d for d in _dong(so, c) if tinh_trang(d) == "dang_doc"]
        if not cho:
            break
        _dua_vao_so(so, cho[-1], goi, goi_anh)   # bài tới trước làm trước
        so_bai += 1
    return so_bai


# --- Người quyết những bài máy để lại

def _lay(so, id):
    with so._mo() as c:
        if not (ds := _dong(so, c, "t.id = ?", id)):
            raise LoiSo("Không có bài nộp này.")
    return ds[0]


def goc(so, id):
    return json.loads(_lay(so, id)["chi_tiet"])["goc"]


def nhan_bai(so, id, nguoi, ma, ly_do, giu_tep_cu=False):
    """Người cho nhận một bài trễ hạn hoặc chưa rõ. Máy sẽ đọc bài đó ở lượt kế tiếp."""
    nguoi, ly_do, ma = _bat_buoc(nguoi, "tên người nhận"), _bat_buoc(ly_do, "lý do nhận"), nhan.ma_dung(so, _bat_buoc(ma, "mã hồ sơ"))
    if _ma_sai(ma, so):
        raise LoiSo(nhan.MA_SAI)
    so.can_luat()
    d = _lay(so, id)
    if tinh_trang(d) in ("da_vao_so", "dang_doc"):
        raise LoiSo("Bài này đã được nhận rồi.")
    if giu_tep_cu and not any(x["ho_so"] == ma for x in _dang_co(so)):
        raise LoiSo(f"Chưa có hồ sơ {ma} nên chưa có gì để bổ sung.")
    _ghi_viec(so, id, "nhan", ho_so=ma, giu_tep_cu=int(giu_tep_cu), nguoi=nguoi, ly_do=ly_do)


def khong_nhan(so, id, nguoi, ly_do):
    nguoi, ly_do = _bat_buoc(nguoi, "tên người quyết"), _bat_buoc(ly_do, "lý do không nhận")
    if tinh_trang(d := _lay(so, id)) in ("da_vao_so", "dang_doc"):
        raise LoiSo("Bài này đã vào sổ, xử lý tiếp ở màn hình Xem lỗi.")
    if d["viec"] != "khong_nhan":
        _ghi_viec(so, id, "khong_nhan", nguoi=nguoi, ly_do=ly_do)


def _ten_hien(ten, d, ct):
    """Tên đọc được trong hồ sơ. Chưa đọc được (tên trùng mã) thì dùng tên thí sinh gõ ở trang nộp."""
    ma = d["vao_ho_so"] or d["ho_so"]
    return (ct["thu"] or {}).get("tieu_de") or ma if ten.get(ma) == ma and d["nguon"] == "cong_nop" else ten.get(ma)


def xem(so):
    """Mọi thứ màn hình Bài nộp cần."""
    han, mo = han_nop(), mo_nhan(so)
    with so._mo() as c:
        ds = _dong(so, c)
        quyet = {d["tiep_nhan"]: d for d in so._chay(c, "SELECT tiep_nhan, nguoi, ly_do, MAX(id) FROM tiep_nhan_viec WHERE nguoi IS NOT NULL GROUP BY tiep_nhan")}   # người quyết lần cuối, kể cả khi sau đó máy đã đưa vào sổ
    ten = {h["ho_so"]: h["ten"] for h in so.cac_ho_so()}
    muc = []
    for d in ds:
        ct, tt, q = json.loads(d["chi_tiet"]), tinh_trang(d), quyet.get(d["id"])
        muc.append({**{k: d[k] for k in ("id", "nguon", "luc_den", "gio_tu", "loai_han", "han", "tre_giay", "xep", "phien_ban", "luc_viec")}, "tinh_trang": tt, "ho_so": d["vao_ho_so"] or d["ho_so"], "ten": _ten_hien(ten, d, ct) if tt == "da_vao_so" else None,
                    "vi_sao": d["ly_do"] if d["viec"] == "hong" else d["vi_sao"], "nguoi": q and q["nguoi"], "ly_do": q and q["ly_do"], "co": ct["co"], "tep": ct["tep"], "bo_qua": ct["bo_qua"], "thu": ct["thu"], "goc": ct["goc"], "muc": d["ten"], "dang_co": (d["vao_ho_so"] or d["ho_so"]) in ten})
    da_ghi = {(d["ten"]) for d in ds}
    return {"mo": mo, "han": han and {**han, "luc": han["luc"].isoformat(timespec="minutes"), "qua": bool(tre(datetime.now(timezone.utc), han["luc"]))}, "thu_muc": str(kenh.thu_muc_hop(so)),
            "mau_tieu_de": chuong_trinh.nhan_ho_so(KHUON).get("mau"), "cho_duyet": 0 if mo else sum(p.name not in da_ghi for p in _muc_cho(so)), "muc": muc}


# --- Cấp mã và nhận bài từ trang nộp

def _ten_tep(ten, da_co):
    """Tên tệp giữ được trên mọi máy: bỏ ký tự Windows không cho, tên trùng thì đánh số."""
    p = Path(re.sub(r'[<>:"|?*]', "_", kenh._ten(ten)).lstrip(".~$ ").rstrip(". ") or "tep")
    than, duoi = re.sub(r"(?i)^(con|prn|aux|nul|com\d|lpt\d)$", r"\1_", p.stem)[:90], p.suffix[:10]
    ra, i = than + duoi, 2
    while ra.casefold() in da_co:
        ra, i = f"{than} ({i}){duoi}", i + 1
    da_co.add(ra.casefold())
    return ra


def _ma_ke_tiep(so):
    with so._mo() as c:
        co = [r["ho_so"] for r in so._chay(c, "SELECT ho_so FROM tep UNION SELECT ho_so FROM tiep_nhan WHERE ho_so IS NOT NULL")]
    co += [k["ma"] for p in kenh.thu_muc_hop(so).iterdir() if not p.name.startswith(".") and (k := _kem(p)).get("ma")]
    so_cu = [int(m[1]) for x in co if (m := re.fullmatch(r"WEB-(\d+)", x, re.I))]
    return f"WEB-{max(so_cu, default=0) + 1:03d}"


def dat_vao_hop(so, luc, gui, ten_du_an, tep, ma=None, khoa=None):
    """Một lần nộp trên trang nộp: ghi thành một thư mục trong hộp. tep: [(tên, tệp đang mở để đọc)]. Trả biên nhận."""
    import secrets
    import shutil
    hop, moi = kenh.thu_muc_hop(so), secrets.token_hex(3).upper()
    so_bn = f"{luc.astimezone(han_nop()['luc'].tzinfo if han_nop() else None):%Y%m%d-%H%M%S}-{moi}"
    khoa = (khoa or "").strip().upper() or "-".join((secrets.token_hex(2) + secrets.token_hex(2))[i:i + 4] for i in (0, 4)).upper()
    tam, da_co, ghi = hop / f".tam-{so_bn}", set(), []
    tam.mkdir()
    try:
        for ten, f in tep:
            ten_moi = _ten_tep(ten, da_co)
            with open(tam / ten_moi, "wb") as ra:
                shutil.copyfileobj(f, ra)
            with open(tam / ten_moi, "rb") as doc:
                ghi.append({"ten": ten_moi, "co": (tam / ten_moi).stat().st_size, "bam": hashlib.file_digest(doc, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else kenh.bam(doc.read())})
        with KHOA:
            ma = (ma or "").strip() or _ma_ke_tiep(so)
            ghi_kem(so, f"web-{so_bn}", nguon="cong_nop", gio_tu="may_medaka", luc=luc.isoformat(timespec="seconds"), ma=ma, gui=gui, tieu_de=ten_du_an, khoa=hashlib.sha256(khoa.encode()).hexdigest())
            tam.rename(hop / f"web-{so_bn}")
    except BaseException:
        shutil.rmtree(tam, ignore_errors=True)
        raise
    return {"bien_nhan": so_bn, "ma": ma, "khoa": khoa, "luc": luc, "tep": ghi}


# --- Chạy nền

class TuNhan(threading.Thread):
    """Ngó hộp mỗi vài giây. Một lượt hỏng thì ghi lại câu lỗi rồi thử tiếp, không dừng việc nhận."""

    def __init__(self, so, goi=goi_gemini, goi_anh=doc_anh.goi_anh, nghi=3):
        super().__init__(daemon=True, name="tu-nhan")
        self.so, self.goi, self.goi_anh, self.nghi = so, goi, goi_anh, nghi
        self.loi, self.dung, self.da_thay = None, threading.Event(), {}

    def run(self):
        while not self.dung.is_set():
            try:
                mot_luot(self.so, self.goi, self.goi_anh, self.da_thay, self.dung.is_set)
                self.loi = None
            except Exception as e:
                self.loi = str(e) if isinstance(e, LoiSo) else "Phần tự nhận đang gặp lỗi và vẫn thử lại. Chi tiết ghi ở cửa sổ chạy Medaka."
                traceback.print_exc()
            self.dung.wait(self.nghi)
