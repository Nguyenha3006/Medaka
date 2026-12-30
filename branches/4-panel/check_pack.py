"""Đối chiếu bản đã dựng với sổ. Đọc thẳng cơ sở dữ liệu, không dùng lại phần dựng bản, nên phần dựng sai thì ở đây thấy.

Trả về danh sách lỗi; rỗng là đạt. Con số nào không có mã bằng chứng đi kèm cũng là lỗi.
"""
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

import pypdfium2

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import pdf_lock as khoa_pdf  # noqa: E402
from ai_translations import so_chuan  # noqa: E402
from programmes import khuon  # noqa: E402

SO = re.compile(r"\d+(?:[.,]\d+)*")
NHAN = ("data-bc", "data-ph", "data-them", "data-co", "data-tc", "data-tep", "data-cau")
# Từ khen chê, chấm điểm, xếp hạng. Chỉ soát lời của Medaka, không soát lời trích của đội.
CAM = re.compile(r"\b(xuất sắc|ấn tượng|tuyệt vời|nổi bật|rất tốt|tốt nhất|yếu kém|đáng khen|thuyết phục|xếp hạng|hạng \w+|nên cho|đề xuất điểm|điểm mạnh|điểm yếu)\b", re.I)


def _chu(e):
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip()


def _so(s):
    return set(SO.findall(str(s or "")))


def _viet(n):
    """Số trong sổ viết theo lối bản in: '285000.5' -> '285.000,5'."""
    nguyen, _, le = n.partition(".")
    return f"{int(nguyen):,}".replace(",", ".") + ("," + le if le else "")


def doc_nguoc(s):
    """Chữ trên bản in về lại dạng trong sổ: '81 triệu đồng' -> '81000000 VND', 'tháng 6/2027' -> '2027-06'."""
    if m := re.fullmatch(r"tháng (\d+)/(\d{4})", s):
        return f"{m[2]}-{int(m[1]):02d}"
    m = re.fullmatch(r"(-?[\d.]+(?:,\d+)?)(%| [^\d]+)?", s)
    if not m:
        return s
    n, dv = float(m[1].replace(".", "").replace(",", ".")), (m[2] or "").strip()
    he = {"tỷ đồng": 10**9, "triệu đồng": 10**6, "đồng": 1}.get(dv)
    return f"{n * he:.10g} VND" if he else f"{n:.10g} {dv}" if re.fullmatch(r"[A-Z]{3}", dv) else f"{n:.10g}"


def _trong_so(gt):
    if m := re.fullmatch(r"([A-Z]{3}) (-?[\d.]+)", str(gt)):
        return f"{float(m[2]):.10g} {m[1]}"
    return f"{float(gt):.10g}" if re.fullmatch(r"-?\d+(\.\d+)?", str(gt)) else str(gt)


def _noi(b):
    if not b["trang"]:
        return f"{b['ten']} {b['vi_tri']}"
    return f"{b['ten']} trang {b['trang']}" + (", đọc từ ảnh" if "đọc từ ảnh" in (b["vi_tri"] or "") else "")


def _co_trong(trich, goc):
    """Câu trích phải nguyên văn; chỗ che tên, email, điện thoại thì so từng đoạn còn lại, đúng thứ tự."""
    cho = 0
    for doan in re.split(r"\[(?:tên|email|điện thoại)\]", trich):
        i = goc.find(doan, cho)
        if i < 0:
            return False
        cho = i + len(doan)
    return True


def _dung_noi(chu, noi):
    """Chữ ghi nguồn gồm đúng các nơi này, nối nhau bằng dấu chấm phẩy. Tên tệp có thể chứa số, dấu chấm phẩy, dấu cách đôi."""
    for n in sorted({" ".join(x.split()) for x in noi}, key=len, reverse=True):
        if n not in chu:
            return False
        chu = chu.replace(n, "")
    return not chu.replace(";", "").strip()


def _ten_khai(c, ho_so):
    """Tên dự án đội gõ ở trang nộp. Chỉ dùng khi máy không đọc được tên trong tệp, đúng như lúc dựng bản."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'tiep_nhan'").fetchone():
        return set()
    r = c.execute("SELECT t.chi_tiet FROM tiep_nhan t WHERE t.nguon = 'cong_nop' AND (SELECT v.viec || ' ' || v.ho_so FROM tiep_nhan_viec v WHERE v.tiep_nhan = t.id ORDER BY v.id DESC LIMIT 1) = ? "
                  "ORDER BY t.id DESC LIMIT 1", (f"vao_so {ho_so}",)).fetchone()
    khai = " ".join(str((json.loads(r[0]).get("thu") or {}).get("tieu_de") or "").split()) if r else ""
    return {khai[:120].strip()} if khai else set()


def kiem(html, so_db, ho_so):
    goc, loi = ET.fromstring(html).find("body"), []
    c = sqlite3.connect(f"file:{Path(so_db).as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    mot = lambda sql, *a: c.execute(sql, a).fetchone()  # noqa: E731
    try:
        pb = mot("SELECT max(phien_ban) n FROM tep WHERE ho_so = ?", ho_so)["n"]
        qd = mot("SELECT * FROM quyet_dinh WHERE ho_so = ? AND phien_ban = ? ORDER BY id DESC LIMIT 1", ho_so, pb)
        if not qd or qd["huong"] != "dat":
            return ["hồ sơ chưa được người quyết Đạt"]
        lan = {n: r["id"] for n in (1, 2, 3) if (r := mot("SELECT id FROM lan_chay WHERE ho_so = ? AND phien_ban = ? AND nhanh = ? ORDER BY id DESC LIMIT 1", ho_so, pb, n))}
        tieu_chi = khuon.nap(mot("SELECT khuon FROM lan_chay WHERE id = ?", lan[1])["khuon"])["tieu_chi"]
        ten = {" ".join(r["gia_tri"].split()) for r in c.execute("SELECT gia_tri FROM bang_chung WHERE lan_chay = ? AND truong = 'project_name' AND gia_tri IS NOT NULL", (lan[1],))}
        dung = {"ho_so": {ho_so}, "phien_ban": {str(pb)}, "nguoi": {qd["nguoi"]}, "ngay": {"/".join(str(int(x)) for x in qd["luc"][:10].split("-")[::-1])}, "ten": (ten or _ten_khai(c, ho_so)) | {ho_so}}
        cac_tep = sorted((" ".join(r["ten"].split()) for r in c.execute("SELECT ten FROM tep WHERE ho_so = ? AND phien_ban = ?", (ho_so, pb))), key=len, reverse=True)

        def bo_ten_tep(chu):
            """Con số nằm trong tên tệp thật của hồ sơ, như “thuyet-minh (2).pdf”, không phải số liệu."""
            for t in cac_tep:
                chu = chu.replace(t, " ")
            return chu

        BC = "SELECT b.*, t.ten FROM bang_chung b LEFT JOIN tep t ON t.id = b.tep_id WHERE b.id = ? AND b.lan_chay = ?"

        # Đội khác nộp thì máy kiểm lại và cảnh báo có mã mới. Cùng nội dung, cùng bằng chứng thì vẫn là cảnh báo người xem đã đánh giá.
        nguon_cua, khoa_cua = {}, {}
        for r in c.execute("SELECT n.phat_hien, n.bang_chung FROM nguon_phat_hien n JOIN phat_hien p ON p.id = n.phat_hien JOIN lan_chay l ON l.id = p.lan_chay WHERE l.ho_so = ? AND l.phien_ban = ? ORDER BY n.thu_tu", (ho_so, pb)):
            nguon_cua.setdefault(r["phat_hien"], []).append(r["bang_chung"])
        for p in c.execute("SELECT p.* FROM phat_hien p JOIN lan_chay l ON l.id = p.lan_chay WHERE l.ho_so = ? AND l.phien_ban = ?", (ho_so, pb)):
            khoa_cua[p["id"]] = (p["loai"], p["chi_tieu"], p["noi_dung"], p["quy_tac"] or "", *nguon_cua.get(p["id"], ()))
        cuoi = {}
        for d in c.execute("SELECT * FROM danh_gia ORDER BY id"):
            cuoi[khoa_cua.get(d["phat_hien"], d["phat_hien"]) if d["phat_hien"] else d["bang_chung"]] = d
        ket_qua = lambda ph: d["ket_qua"] if (d := cuoi.get(khoa_cua[ph])) else None  # noqa: E731
        hien_co = {khoa_cua[r["id"]] for r in c.execute("SELECT id FROM phat_hien WHERE lan_chay IN (?, ?, ?)", tuple(lan.get(n) for n in (1, 2, 3)))} | {r["id"] for r in c.execute("SELECT id FROM bang_chung WHERE lan_chay = ?", (lan[1],))}
        bo = {r["bang_chung"] for k, d in cuoi.items() if k in hien_co and d["ket_qua"] == "khong_cua_doi" for r in c.execute("SELECT bang_chung FROM so_khong_cua_doi WHERE danh_gia = ?", (d["id"],))}

        cap = {}
        for r in c.execute("SELECT n.phat_hien, n.bang_chung, b.gia_tri FROM nguon_phat_hien n JOIN phat_hien p ON p.id = n.phat_hien JOIN bang_chung b ON b.id = n.bang_chung WHERE p.lan_chay = ? AND p.loai IN ('mau_thuan', 'can_hoi')", (lan.get(3),)).fetchall():
            if r["bang_chung"] not in bo and ket_qua(r["phat_hien"]) != "bao_nham":
                cap.setdefault(r["phat_hien"], {})[r["bang_chung"]] = r["gia_tri"]
        dang_lech = {i for x in cap.values() if len(set(x.values())) > 1 for i in x}

        def y(e):
            """Soát một ý có mã trong sổ."""
            chu, o = _chu(e), {k: [x for x in e.iter() if k in (x.get("class") or "").split()] for k in ("gt", "ng", "trich", "phu")}
            if "data-co" in e.attrib:
                return [] if chu in dung[e.get("data-co")] else [f"{e.get('data-co')} khác sổ: {chu}"]
            if "data-tc" in e.attrib:
                t = tieu_chi[int(e.get("data-tc"))]
                return [] if t["ten"] in chu and _so(chu) - _so(t["ten"]) <= {str(t["diem"])} else [f"tiêu chí khác khuôn: {chu}"]
            if "data-tep" in e.attrib:
                t = mot("SELECT ten FROM tep WHERE bam = ? AND ho_so = ? AND phien_ban = ?", e.get("data-tep"), ho_so, pb)
                return [] if t and " ".join(t["ten"].split()) == chu else [f"tệp không có trong sổ: {chu}"]
            if "data-them" in e.attrib:
                x = mot("SELECT l.*, t.ten, NULL vi_tri FROM loi_nguoi_them l JOIN tep t ON t.id = l.tep_id WHERE l.id = ? AND t.ho_so = ? AND NOT EXISTS (SELECT 1 FROM rut_loi_them r WHERE r.loi = l.id)", e.get("data-them"), ho_so)
                return [] if x and chu == " ".join(f"Người xem ghi thêm: {x['noi_dung']} {_noi(x)}".split()) else [f"khác lời người xem ghi: {chu}"]
            if "data-ph" in e.attrib:
                p = mot("SELECT * FROM phat_hien WHERE id = ?", e.get("data-ph"))
                if not p or p["lan_chay"] not in lan.values():
                    return [f"phát hiện không thuộc lần kiểm mới nhất: {chu}"]
                ds = c.execute("SELECT b.*, t.ten FROM nguon_phat_hien n JOIN bang_chung b ON b.id = n.bang_chung LEFT JOIN tep t ON t.id = b.tep_id WHERE n.phat_hien = ?", (p["id"],)).fetchall()
                if o["gt"] and bo & {b["id"] for b in ds}:
                    return [f"dùng số không phải của đội: {chu}"]
                co = _so(p["noi_dung"].replace(".", ",")) | _so(p["noi_dung"]) | {str(len({b["gia_tri"] for b in ds if b["truong"] == "danh_sach_thanh_vien"}))}
                co |= {n for b in ds for n in _so(b["trich"]) | _so(b["trang"]) | _so(b["ten"])}
                if p["loai"] == "tong_sai":
                    hai = re.findall(r"\d+(?:\.\d+)?", p["noi_dung"])
                    co |= {_viet(n) for n in hai} | ({_viet(f"{abs(Decimal(hai[0]) - Decimal(hai[1])).normalize():f}")} if len(hai) == 2 else set())   # mức lệch là phép trừ của hai số trong sổ
                noi = {_noi(b) for b in ds if b["ten"]}
                sai = [] if not noi or p["loai"] in ("thieu", "dieu_kien") else [f"nguồn khác sổ: {_chu(n)}" for n in o["ng"] if not _dung_noi(_chu(n), noi)]
                con = chu
                for n in o["ng"] if noi and not sai else ():  # nơi ghi đã khớp sổ thì số trang, số hàng trong đó không phải số liệu
                    con = con.replace(_chu(n), " ") if _dung_noi(_chu(n), noi) else con
                return sai + [f"số {n} không có trong sổ: {chu}" for n in _so(bo_ten_tep(con)) - co]
            if "data-cau" in e.attrib:
                # Câu AI viết: nguồn có thật, dùng được, và mọi con số nằm trong đúng các câu trích đó.
                ds = [mot(BC, i, lan[1]) for i in e.get("data-cau").split()]
                if not ds or None in ds:
                    return [f"câu tóm tắt không có nguồn trong sổ: {chu}"]
                viet = " ".join(_chu(x) for x in e.iter() if x.get("class") == "viet")
                sai = [f"câu tóm tắt dùng bằng chứng không dùng được: {chu}" for b in ds if b["id"] in bo or b["trang_thai"] != "khop"]
                sai += [f"câu tóm tắt dựa vào số đang ghi khác nhau: {chu}" for b in ds if b["id"] in dang_lech]
                sai += [f"số {n} không có trong câu trích của nguồn: {viet}" for n in _so(viet) - {n for b in ds for n in _so(b["trich"])}]
                sai += [f"bản dịch lệch số so với câu tiếng Việt: {b}" for x in e.iter() if x.get("class") == "viet" for t in ("en", "zh") if (b := x.get(f"data-{t}")) and so_chuan(b) != so_chuan(_chu(x))]
                return sai + [f"nguồn khác sổ: {_chu(n)}" for n in o["ng"] if {_chu(x) for x in n} != {" ".join(_noi(b).split()) for b in ds}] + ([] if o["ng"] else [f"thiếu nguồn: {chu}"])
            ds = [mot(BC, i, lan[1]) for i in e.get("data-bc").split()]
            if not ds or None in ds:
                return [f"bằng chứng không thuộc lần đọc mới nhất: {chu}"]
            sai = [f"dùng số không phải của đội: {chu}" for b in ds if b["id"] in bo]
            if o["gt"] or o["trich"]:
                sai += [f"bằng chứng chưa khớp mà vẫn được dùng: {chu}" for b in ds if b["trang_thai"] != "khop"]
            if e.get("data-truong") and {b["truong"] for b in ds} != {e.get("data-truong")}:
                sai.append(f"sai trường: {chu}")
            sai += [f"giá trị khác sổ: {_chu(g)}" for g in o["gt"] for b in ds if doc_nguoc(_chu(g)) != _trong_so(b["gia_tri"])]
            sai += [f"nguồn khác sổ: {_chu(n)}" for n in o["ng"] if not _dung_noi(_chu(n), {_noi(b) for b in ds})]
            if not o["ng"]:
                sai.append(f"thiếu nguồn: {chu}")
            sai += [f"câu trích không có trong sổ: {_chu(t)}" for t in o["trich"] if not any(_co_trong(_chu(t).strip("“”").strip("…"), re.sub(r"\s+", " ", b["trich"] or "").strip()) for b in ds)]
            luc = {n for b in ds if b["thoi_diem"] for n in (f"tháng {int(b['thoi_diem'][5:7])}/{b['thoi_diem'][:4]}",)}
            for x in o["phu"]:
                sai += [f"thời điểm hoặc loại khác sổ: {p}" for p in _chu(x).split(", ") if p not in luc and p not in {b["loai"] for b in ds}]
            # Còn con số nào nằm ngoài các ô đã soát thì không rõ từ đâu ra.
            da_soat = {n for k in o.values() for x in k for n in _so(_chu(x))}
            return sai + [f"số {n} không có nguồn: {chu}" for n in _so(chu) - da_soat]

        def di(e):
            if any(k in e.attrib for k in NHAN):
                loi.extend(y(e))
                return
            for s in [e.text, *(x.tail for x in e)]:
                loi.extend(f"số {n} không gắn mã bằng chứng: {s.strip()}" for n in _so(s))
            for x in e:
                di(x)

        di(goc)
        # Lời trích, tên dự án và tên tệp là chữ của đội, không phải lời của Medaka.
        cua_doi = {id(x) for e in goc.iter() if {"trich", "loi", "ng"} & set((e.get("class") or "").split()) or {"data-co", "data-tep"} & set(e.attrib) for x in e.iter()}
        loi += [f"lời khen chê hoặc xếp hạng: {m[0]}" for e in goc.iter() if id(e) not in cua_doi and (m := CAM.search(" ".join([e.text or "", *(x.tail or "" for x in e)])))]
        # Mâu thuẫn chưa được người xem gỡ thì mọi giá trị phải có mặt trên bản.
        co = {i for e in goc.iter("div") if "o" in (e.get("class") or "").split() and e.get("data-bc") for i in e.get("data-bc").split()}
        for p in c.execute("SELECT * FROM phat_hien WHERE lan_chay = ? AND loai IN ('mau_thuan', 'can_hoi')", (lan[3],)).fetchall():
            if ket_qua(p["id"]) == "bao_nham":
                continue
            ds = {r["id"]: r["gia_tri"] for r in c.execute("SELECT b.id, b.gia_tri FROM nguon_phat_hien n JOIN bang_chung b ON b.id = n.bang_chung WHERE phat_hien = ?", (p["id"],)) if r["id"] not in bo}
            if bo and (len(set(ds.values())) < 2 or p["chi_tieu"] == "so_thanh_vien") and set(ds) != {r["bang_chung"] for r in c.execute("SELECT bang_chung FROM nguon_phat_hien WHERE phat_hien = ?", (p["id"],))}:
                continue
            ds = set(ds)
            if not ds <= co and not any(e.get("data-ph") == p["id"] for e in goc.iter()):
                loi.append(f"thiếu một bên của mâu thuẫn: {p['chi_tieu']} {p['noi_dung']}")
    finally:
        c.close()
    return loi


def kiem_pdf(pdf, html, mot_trang):
    """Bản PDF phải mang đúng những con số của bản đã soát, và bản giới thiệu phải vừa một trang."""
    with khoa_pdf.KHOA:
        d = pypdfium2.PdfDocument(pdf)
        try:
            chu, n = " ".join(t.get_textpage().get_text_range() for t in d), len(d)
        finally:
            d.close()
    a, b = _so(chu), _so(" ".join(ET.fromstring(html).find("body").itertext()))
    loi = [f"PDF có số lạ: {x}" for x in sorted(a - b)] + [f"PDF thiếu số: {x}" for x in sorted(b - a)]
    return loi + ([f"bản giới thiệu dài {n} trang"] if mot_trang and n != 1 else [])
