"""Báo cáo quản lý 1 trang cho mọi dự án đang theo dõi. Mỗi cảnh báo kèm nguồn; dài quá thì ghi rõ còn bao nhiêu cảnh báo chưa in."""
import sys
from datetime import date
from html import escape
from itertools import accumulate
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
from build_pack import in_pdf  # noqa: E402,F401
from tracking_checks import ngay  # noqa: E402

CHO = 32  # số dòng chữ dành cho cảnh báo trên một trang: 16 cảnh báo, mỗi cảnh báo một dòng nội dung và một dòng nguồn
CSS = (duong_dan.HOI_DONG / "print.css").read_text(encoding="utf-8")
RIENG = "table.tom th{width:auto}td:nth-child(2){width:auto}.so{text-align:right;font-variant-numeric:tabular-nums}.cb{display:grid;grid-template-columns:82pt 1fr;gap:0 8pt;border-top:.5pt solid #b9c9c5;padding:3pt 0;break-inside:avoid}.cb b{color:#a3231a}.cb.luu b,.doi{color:#7a4d00}h3{margin:7pt 0 2pt;font-size:10pt}"


def _nguon(ds):
    chu = list(dict.fromkeys(n["noi"].replace("theo-doi.xlsx, ", "") if n["noi"].startswith("theo-doi.xlsx") else n["noi"] for n in ds))
    return "; ".join(chu[:3]) + (f" và {len(chu) - 3} nơi khác" if len(chu) > 3 else "")


def _ngan(chu):
    """Ô trong bảng chỉ đủ chỗ cho con số. Còn chỗ chưa rõ thì ghi "chưa chắc", phần cảnh báo nói rõ vì sao."""
    return chu.split(", chưa")[0] + " (chưa chắc)" if ", chưa" in chu else chu


def lap(cac_du_an):
    ds = [d for d in cac_du_an if d["ket_qua"]]
    if not ds:
        return None
    luc = sorted({d["nap"]["ngay_xet"] for d in ds})
    thu = any(d["nap"]["du_lieu_thu"] for d in ds)
    than = '<header><div class="nhan">' + ('<span class="thu">Dữ liệu giả, chỉ để thử</span>' if thu else "") + "</div><h1>Tình hình các dự án</h1>"
    than += f"<p>{len(ds)} dự án, xét tới ngày {' và '.join(ngay(date.fromisoformat(x)) for x in luc)}. Số liệu lấy từ bảng theo dõi của từng dự án.</p></header>"
    than += '<section><table class="tom"><tr><th>Dự án</th>' + "".join(f'<th class="so">{x}</th>' for x in ("Mốc đã xong", "Báo cáo đã nộp", "Ngân sách", "Đã chuyển", "Đã chi", "Cần xử lý", "Lưu ý")) + "</tr>"
    for d in ds:
        k = d["ket_qua"]
        o = (*(_ngan(k["chu"][x]) for x in ("moc", "bao_cao", "ngan_sach", "da_chuyen", "da_chi")), *(str(sum(x["muc"] == m for x in k["canh_bao"])) for m in ("can_xu_ly", "luu_y")))
        than += f"<tr><th>{escape(d['ho_so'])} {escape(d['ten'])}</th>" + "".join(f'<td class="so">{escape(x)}</td>' for x in o) + "</tr>"
    than += '</table><p class="ghi">Báo cáo đã nộp tính trên số báo cáo đã tới hạn.' + (" Số ghi “chưa chắc” là còn ô hoặc dòng máy chưa hiểu, xem phần cảnh báo." if "(chưa chắc)" in than else "") + "</p></section><section><h2>Cảnh báo</h2>"
    # Chia đều chỗ in: việc cần xử lý trước, rồi tới lưu ý.
    xep = sorted(((d["ho_so"], i, x) for d in ds for i, x in enumerate(d["ket_qua"]["canh_bao"])), key=lambda t: (t[2]["muc"] != "can_xu_ly", t[1]))
    dong = list(accumulate(2 + len(x["noi_dung"]) // 100 for *_, x in xep))
    cho = [(d, x) for d in ds for x in (*d["ket_qua"]["cho_quyet"], *d["ket_qua"]["sap_toi"])]
    con = max(CHO - 3 * (len(ds) - 1) - (2 + len(cho[:6]) if cho else 0), 6)   # mỗi dự án thêm một hàng trong bảng và một tiêu đề; phần "chờ người quyết" cũng cần chỗ
    in_ra = {(m, i) for (m, i, _), n in zip(xep, dong) if n <= con}
    bo = len(xep) - len(in_ra)
    for d in ds:
        cb = [x for i, x in enumerate(d["ket_qua"]["canh_bao"]) if (d["ho_so"], i) in in_ra]
        than += f"<h3>{escape(d['ho_so'])} {escape(d['ten'])}</h3>" + (f'<p class="doi">{escape(d["can_quyet_lai"])}</p>' if d["can_quyet_lai"] else "")
        than += "".join(f'<div class="cb{"" if x["muc"] == "can_xu_ly" else " luu"}"><b>{escape(x["ten"])}</b><div>{escape(x["noi_dung"])}<p class="ng">{escape(_nguon(x["nguon"]))}</p></div></div>' for x in cb) \
            or ("<p>Không có cảnh báo.</p>" if not d["ket_qua"]["canh_bao"] else "<p>Cảnh báo của dự án này xem trên màn hình.</p>")
    than += f"<p>Còn {bo} cảnh báo không vừa trang này, xem trên màn hình.</p>" if bo > 0 else ""
    if cho:
        than += "</section><section><h2>Chờ người quyết hoặc sắp tới hạn</h2><ul>" + "".join(f'<li>{escape(d["ho_so"])}: {escape(x["noi_dung"])} <span class="ng">{escape(_nguon(x["nguon"]))}</span></li>' for d, x in cho[:6]) + "</ul>"
        than += f"<p>Còn {len(cho) - 6} mục nữa trên màn hình.</p>" if len(cho) > 6 else ""
    than += "</section><footer>Medaka chỉ tính số và nhắc việc. Việc duyệt, dừng hay chuyển tiền do người phụ trách quyết. Nguồn không ghi tên tệp là ở bảng theo dõi của dự án đó.</footer>"
    return f'<html lang="vi"><head><meta charset="utf-8"/><title>Tình hình các dự án</title><style>{CSS}{RIENG}</style></head><body class="mot">{than}</body></html>'
