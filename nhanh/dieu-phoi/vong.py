"""Nhìn cả vòng một lượt: bảng so sánh các hồ sơ, khối lượng máy đã làm và báo cáo vòng để in. Chỉ đọc sổ.

Bảng so sánh xếp theo mã hồ sơ, không xếp hạng và không đề nghị chọn ai. Ô nào hồ sơ ghi nhiều số khác nhau thì hiện đủ các số.
Phần khối lượng chỉ đếm những gì có trong sổ. Thời gian tiết kiệm phụ thuộc cách mỗi ban tổ chức làm tay, nên không tự nêu con số.
"""
import io
import re
import sys
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402
import chuong_trinh  # noqa: E402
import lap_ban  # noqa: E402
import loi_van  # noqa: E402
import tong  # noqa: E402
from kiem import khuon  # noqa: E402

TEN_BUOC = ("Thu nhận", "Kiểm tra", "Tìm lỗi", "Xem lỗi", "Chuẩn bị", "Phân công", "Gộp điểm", "Quyết định", "Báo kết quả", "Theo dõi")
KET_QUA = ("dung_la_loi", "hoi_doi", "bao_nham", "khong_cua_doi", "chua_xem")
_TRANG = re.compile(r"(?:trang|slide) (\d+)")


def _giay(a, b):
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


def _so_trang(so, h):
    """Số trang, slide và sheet máy đã mở, đếm theo phần chữ đã tách."""
    trang = set()
    for d in so.dong(h["ho_so"], h["phien_ban"]):
        m = _TRANG.match(d["vi_tri"] or "")
        trang.add((d["tep"], m[1] if m else (d["vi_tri"] or "").split("!")[0]))
    return len(trang)


def _o(bc, truong, h):
    """Các giá trị khác nhau của một trường, mỗi giá trị kèm nơi ghi. Bỏ số người xem đã chỉ là không phải của đội."""
    bo = {(b["truong"], b["tep"], b["trang"], b["gia_tri_goc"]) for b in bc if b["id"] in set(h["khong_cua_doi"])}
    ds = [b for b in bc if b["truong"] == truong and b["trang_thai"] == "khop" and b["gia_tri_goc"] and (b["truong"], b["tep"], b["trang"], b["gia_tri_goc"]) not in bo]
    ra = []
    for nhom in lap_ban._nhom(ds):
        luc = nhom[0]["thoi_diem"] if all(b["thoi_diem"] for b in nhom) and truong != "launch_date" else None
        ra.append({"chu": loi_van.gia_tri(truong, nhom[0]["gia_tri_goc"]), "phu": ", ".join(filter(None, [luc and loi_van.gia_tri("", luc), "kế hoạch" if all(b["loai"] == "kế hoạch" for b in nhom) else ""])),
                   "noi": list(dict.fromkeys(loi_van.noi(b) for b in nhom))})
    if not ra and truong == "so_thanh_vien" and (ten := {b["gia_tri_goc"].casefold() for b in bc if b["truong"] == "danh_sach_thanh_vien" and b["trang_thai"] == "khop" and b["gia_tri_goc"]}):
        ra.append({"chu": f"{len(ten)} tên", "phu": "đếm từ danh sách", "noi": list(dict.fromkeys(loi_van.noi(b) for b in bc if b["truong"] == "danh_sach_thanh_vien" and b["trang_thai"] == "khop"))})
    return ra


def _dem_xem(canh_bao):
    d = Counter(x["danh_gia"]["ket_qua"] if x["danh_gia"] else "chua_xem" for x in canh_bao)
    return {k: d[k] for k in KET_QUA}


def _mot(so, h, x):
    ma, pb = h["ho_so"], h["phien_ban"]
    p = so.phieu(ma, pb)
    lan = [v for v in p["lan_chay"].values() if v]
    bc = so.doc_bang_chung(ma, pb)[1] if p["lan_chay"]["1"] else []
    con = [c for c in h["canh_bao"] if not c["danh_gia"] or c["danh_gia"]["ket_qua"] != "bao_nham"]
    o = {t: _o(bc, t, h) for t in lap_ban.SO_LIEU}
    d = so.diem(ma) if h["trang_thai"] == "dat" else None
    kq = d and d["trang_thai"] in ("da_gop", "can_ban") and d["ket_qua"]
    return {"ho_so": ma, "ten": h["ten"], "phien_ban": pb, "trang_thai": h["trang_thai"], "buoc": x["tien_do"].index("dang") + 1 if "dang" in x["tien_do"] else None, "ai": x["ai"], "viec": x["viec"], "han": x["han"], "tre": x["tre"],
            "o": o, "lech": sorted({c["chi_tieu"] for c in con if c["loai"] in ("mau_thuan", "can_hoi") and len(o.get(c["chi_tieu"], ())) > 1}),
            "cong_sai": next((c["tom_tat"] for c in con if c["loai"] == "tong_sai"), None),
            "thieu": [c["ten"] for c in con if c["loai"] in ("thieu", "dieu_kien")], "xem": _dem_xem(h["canh_bao"]), "canh_bao": [(c["ten"], c["danh_gia"] and c["danh_gia"]["ket_qua"]) for c in h["canh_bao"]],
            "diem": kq and {"so_giam_khao": kq["so_giam_khao"], "tong": kq["tong"], "tong_thap": kq["tong_thap"], "tong_cao": kq["tong_cao"], "can_ban": [t["ten"] for t in kq["tieu_chi"] if t["can_ban"]], "du_lieu_thu": d["du_lieu_thu"]},
            "lam": {"tep": len(h["tep"]), "trang": _so_trang(so, h), "so_lieu": sum(b["trang_thai"] == "khop" for b in bc), "canh_bao": len(h["canh_bao"]), "giay": round(sum(_giay(v["bat_dau"], v["ket_thuc"]) for v in lan), 1),
                    "da_do": bool(lan) and not any(v["loi"] or "đã lưu" in (v["mo_hinh"] or "") for v in lan)}}   # chạy bằng câu trả lời đã lưu, hoặc AI chưa đọc, thì thời gian không nói lên gì


def lay(so):
    """Mọi hồ sơ dự thi đang có trong sổ. Báo cáo sau xét chọn đã có trang riêng (/bao-cao)."""
    with so._mo():
        hs = [h for h in so.cac_ho_so() if not h["du_an"]]
        buoc = {x["ho_so"]: x for x in tong.tat_ca(so)}
        ds = [_mot(so, h, buoc[h["ho_so"]]) for h in hs]
    truong = [{"ma": t, "ten": loi_van.TEN[t]} for t in lap_ban.SO_LIEU if any(d["o"][t] for d in ds)]
    lam = {k: sum(d["lam"][k] for d in ds) for k in ("tep", "trang", "so_lieu", "canh_bao")}
    do = [d["lam"] for d in ds if d["lam"]["da_do"]]
    lam |= {"giay": round(sum(x["giay"] for x in do), 1), "ho_so_do": len(do), "trang_do": sum(x["trang"] for x in do)}
    lam |= {k: sum(d["xem"][k] for d in ds) for k in KET_QUA}
    return {"chuong_trinh": khuon.nap(chuong_trinh.DANG_CHAY)["ten"], "truong": truong, "ho_so": ds, "lam": lam}


# --- In và xuất

RIENG = (".so-sanh th,.so-sanh td{width:auto!important;font-size:8.4pt;padding:3pt 6pt 3pt 0}.so-sanh .lech{background:#fff8d6}.so-sanh p+p{margin-top:2pt}.so{text-align:right;font-variant-numeric:tabular-nums}"
         "table.deu th,table.deu td{width:auto}.deu td:nth-child(2){width:auto}@page{size:A4 landscape}")


def _bang(dau, hang, so_cot_so=0, lop="deu"):
    """so_cot_so: số cột cuối là con số, canh phải."""
    can = lambda i, n: ' class="so"' if i >= n - so_cot_so else ""  # noqa: E731
    return (f'<table class="{lop}"><tr>' + "".join(f"<th{can(i, len(dau))}>{escape(x)}</th>" for i, x in enumerate(dau)) + "</tr>"
            + "".join("<tr>" + "".join(f"<td{can(i, len(h))}>{x}</td>" for i, x in enumerate(h)) + "</tr>" for h in hang) + "</table>")


def thoi_gian(giay):
    giay = round(giay)
    return f"{giay} giây" if giay < 90 else f"{round(giay / 60)} phút" if giay < 5400 else f"{loi_van.so(round(giay / 3600, 1))} giờ" if giay < 172800 else f"{round(giay / 86400)} ngày"


def bao_cao(so):
    """Trang HTML cho người quản lý vòng: tới đâu, ai đang giữ việc, cảnh báo nào hay gặp, các hồ sơ khác nhau chỗ nào."""
    d = lay(so)
    if not (ds := d["ho_so"]):
        return None
    ten = lambda x: f"{escape(x['ho_so'])} {escape(x['ten'] if x['ten'] != x['ho_so'] else '')}".strip()  # noqa: E731
    luc, lam = datetime.now(), d["lam"]
    than = f"<header><h1>Báo cáo vòng xét duyệt</h1><p>{escape(d['chuong_trinh'])}. {len(ds)} hồ sơ, tính tới {luc.hour}:{luc.minute:02d} ngày {luc.day}/{luc.month}/{luc.year}.</p></header>"
    theo = {i: [x for x in ds if x["buoc"] == i] for i in range(1, 11)}
    hang = [[f"{i}. {TEN_BUOC[i - 1]}", ", ".join(escape(x["ho_so"]) for x in v), escape(", ".join(dict.fromkeys(x["ai"] for x in v if x["ai"]))), str(len(v))] for i, v in theo.items() if v]
    if xong := [x for x in ds if not x["buoc"]]:
        hang.append(["Đã xong", ", ".join(escape(x["ho_so"]) for x in xong), "", str(len(xong))])
    than += "<section><h2>Đang ở bước nào</h2>" + _bang(("Bước", "Hồ sơ", "Ai đang giữ việc", "Số hồ sơ"), hang, 1) + "</section>"
    if tre := [x for x in ds if x["tre"]]:
        than += "<section class=\"khac\"><h2>Đã trễ hạn</h2><ul>" + "".join(f"<li><b>{ten(x)}</b>: <span>{escape(x['viec'])}</span> <span class=\"ng\">{'/'.join(str(int(n)) for n in x['han'].split('-')[::-1])}</span></li>" for x in tre) + "</ul></section>"
    than += ("<section><h2>So sánh các hồ sơ</h2><p class=\"ghi\">Xếp theo mã hồ sơ, không xếp hạng. Ô nền vàng là hồ sơ ghi nhiều số khác nhau và chưa rõ số nào đúng.</p>"
             '<table class="so-sanh"><tr><th></th>' + "".join(f"<th>{ten(x)}</th>" for x in ds) + "</tr>")
    for t in d["truong"]:
        than += f"<tr><th>{escape(t['ten'])}</th>" + "".join(f'<td{" class=lech" if t["ma"] in x["lech"] else ""}>' + ("".join(f'<p><b>{escape(o["chu"])}</b>' + (f' <span class="phu">{escape(o["phu"])}</span>' if o["phu"] else "") + f'<br/><span class="ng">{escape("; ".join(o["noi"][:2]))}</span></p>' for o in x["o"][t["ma"]]) or "—") + "</td>" for x in ds) + "</tr>"
    if any(x["cong_sai"] for x in ds):
        than += "<tr><th>Bảng kinh phí cộng sai</th>" + "".join(f"<td>{escape(x['cong_sai'] or '') or '—'}</td>" for x in ds) + "</tr>"
    than += "<tr><th>Còn thiếu</th>" + "".join(f"<td>{', '.join(map(escape, dict.fromkeys(x['thieu']))) or '—'}</td>" for x in ds) + "</tr></table></section>"
    if cham := [x for x in ds if x["diem"]]:
        than += "<section><h2>Điểm đã gộp</h2>" + ('<p class="ghi">Bảng điểm giả, chỉ để thử.</p>' if any(x["diem"]["du_lieu_thu"] for x in cham) else "") + _bang(
            ("Hồ sơ", "Tiêu chí các giám khảo lệch nhau nhiều", "Số giám khảo", "Trung bình", "Thấp nhất", "Cao nhất"),
            [[ten(x), ", ".join(map(escape, x["diem"]["can_ban"])) or "—", *(loi_van.so(round(x["diem"][k], 1)) for k in ("so_giam_khao", "tong", "tong_thap", "tong_cao"))] for x in cham], 4) + "</section>"
    dem = {}
    for x in ds:
        for loai, kq in x["canh_bao"]:
            dem.setdefault(loai, Counter())[kq or "chua_xem"] += 1
    if dem:
        than += "<section><h2>Cảnh báo hay gặp</h2>" + _bang(("Cảnh báo", "Đúng là lỗi", "Hỏi đội", "Báo nhầm", "Không phải số của đội", "Chưa xem", "Tổng"),
                                                          [[escape(k), *(str(v[r]) for r in KET_QUA), str(sum(v.values()))] for k, v in sorted(dem.items(), key=lambda t: (-sum(t[1].values()), t[0]))[:12]], 6) + "</section>"
    than += (f"<section><h2>Khối lượng máy đã làm</h2><p>Máy đã mở {lam['tep']} tệp, {lam['trang']} trang, slide và bảng, ghi lại {lam['so_lieu']} chỗ có câu trích, và đưa {lam['canh_bao']} cảnh báo cho người xem.</p>"
             + (f"<p>Đọc và kiểm {lam['ho_so_do']} hồ sơ, {lam['trang_do']} trang hết {thoi_gian(lam['giay'])}, theo giờ ghi trong sổ.</p>" if lam["ho_so_do"] else "") + "</section>")
    than += "<footer>Medaka chỉ tổng hợp từ sổ. Chọn hồ sơ nào là việc của hội đồng.</footer>"
    return f'<html lang="vi"><head><meta charset="utf-8"/><title>Báo cáo vòng xét duyệt</title><style>{_css()}{RIENG}</style></head><body class="mot">{than}</body></html>'


def _css():
    return (duong_dan.HOI_DONG / "ban-in.css").read_text(encoding="utf-8")


def bang_tinh(so):
    """Bảng so sánh thành tệp Excel. Mỗi ô ghi đủ các số và nơi ghi."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    d, wb = lay(so), Workbook()
    ws = wb.active
    ws.title = "So sánh"
    an_toan = lambda s: "'" + s if s[:1] in "=+-@" else s  # noqa: E731  (tên dự án là chữ của đội, không để thành công thức)
    ws.append(["", *(an_toan(f"{x['ho_so']} {x['ten']}") for x in d["ho_so"])])
    for t in d["truong"]:
        ws.append([t["ten"], *("\n".join(f"{o['chu']}{' (' + o['phu'] + ')' if o['phu'] else ''}, {'; '.join(o['noi'])}" for o in x["o"][t["ma"]]) for x in d["ho_so"])])
        for x, c in zip(d["ho_so"], ws[ws.max_row][1:]):
            if t["ma"] in x["lech"]:
                c.fill = PatternFill("solid", fgColor="FFF3B0")
    ws.append(["Bảng kinh phí cộng sai", *(x["cong_sai"] or "" for x in d["ho_so"])])
    ws.append(["Còn thiếu", *(", ".join(dict.fromkeys(x["thieu"])) for x in d["ho_so"])])
    ws.append(["Cảnh báo chưa xem", *(x["xem"]["chua_xem"] for x in d["ho_so"])])
    for h in ws:
        for c in h:
            c.font, c.alignment = Font(name="Arial", size=10, bold=c.row == 1 or c.column == 1), Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = 26 if i == 1 else 38
    wb.save(ra := io.BytesIO())
    return ra.getvalue()
