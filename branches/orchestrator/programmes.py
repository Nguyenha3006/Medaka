"""Chương trình đang chạy và các mức vận hành của nó. Kiểm một tệp chương trình: python branches/orchestrator/programmes.py <mã>

Chương trình có sẵn: luật ở khuon/<mã>.json (đã khóa), mức vận hành ở các tệp trong config/.
Chương trình tự thêm: một tệp config/programmes/<mã>.json, gồm luật như trong khuon/ và mục "muc" chứa các mức vận hành.
Chương trình tải lên ở màn hình Mở vòng: cùng dạng đó, nằm ở du-lieu/chuong-trinh/<mã>.json.
Chọn chương trình ở màn hình Mở vòng, hoặc bằng MEDAKA_CHUONG_TRINH trong .env. Không ghi thì chạy hk-agents.
"""
import difflib
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import open_round as vong_mo  # noqa: E402
from kiem import khuon  # noqa: E402

# Tên mục trong tệp chương trình (giữ nguyên để tệp cũ vẫn đọc được) -> tên tệp trong config/
TEN_TEP = {"cham-diem": "scoring", "lich-tien": "payment-schedule", "nhan-ho-so": "intake", "theo-doi": "tracking", "thong-bao": "notices", "tieu-chi": "criteria", "van-hanh": "operations"}
RIENG, TAI_LEN = duong_dan.CAU_HINH / "programmes", duong_dan.DU_LIEU / "chuong-trinh"
BAO_CAO = "bao-cao-du-an"   # luật riêng cho báo cáo sau xét chọn; để ngoài khuon/ vì khuon/ đang khóa
MUC = ("van-hanh", "cham-diem", "thong-bao", "tieu-chi")
MUC_THEM = ("nhan-ho-so", "lich-tien")   # không ghi thì dùng mức chung trong config/intake.json và config/payment-schedule.json
# Tên các mục có trong một tệp chương trình. Tên khác là gõ sai: phần lõi chỉ bỏ qua nên luật ở đó sẽ mất mà không ai hay.
TANG = ("id", "ke_thua", "ten", "nguon", "cai_dat", "dieu_kien", "phan_bat_buoc", "slide_khac", "nhan_video", "tieu_chi", "moc", "cau_hoi", "khoa", "muc")
# mục -> (cách gọi, các ô bắt buộc, các ô có thể có)
DONG = {"dieu_kien": ("Điều kiện", ("id", "truong", "so_sanh", "noi_dung", "nguon"), ("gia_tri", "tru_khi")), "phan_bat_buoc": ("Phần bắt buộc", ("id", "ten", "nguon", "cach_goi"), ()),
        "tieu_chi": ("Tiêu chí", ("ten", "diem", "nguon"), ()), "moc": ("Mốc", ("ten", "ngay", "nguon"), ())}
TU_KIEM = ("so_thanh_vien", "co_de_an_ppt", "co_video_demo")   # điều kiện máy tự kiểm được
KIEU = {"van-hanh": {"bo_sung_lan": int, "bo_sung_ngay": int, "ai_doc_anh": bool}, "thong-bao": {"gui_phan_hoi": bool, "xac_nhan_ngay": int, "hoi_lai_ngay": int},
        "cham-diem": {"so_giam_khao_toi_thieu": int, "cach_gop": str, "lech_tieu_chi_phan_tram": int, "lech_tong": int, "hieu_chinh_irt": bool}}
DANG_CHAY = vong_mo.dang_mo()["chuong_trinh"]


def _json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))   # Notepad có thể lưu kèm BOM
    except json.JSONDecodeError as e:
        raise khuon.LoiKhuon(f"{p.name} sai cú pháp ở dòng {e.lineno}, cột {e.colno}: thường là thiếu dấu phẩy hoặc dấu ngoặc") from e


def cac_rieng():
    return {p.stem: p for d in (TAI_LEN, RIENG) for p in sorted(d.glob("*.json"))}


def _doc_luat(ma, goc=khuon.doc):
    if ma == BAO_CAO:
        return _json(duong_dan.CAU_HINH / "project-report.json")
    if p := cac_rieng().get(ma):
        if (khuon.THU_MUC / p.name).exists():
            raise khuon.LoiKhuon(f"Mã {ma} đã có trong khuon/. Đặt mã khác cho chương trình của bạn.")
        if hong := _hong(d := _json(p)):
            raise khuon.LoiKhuon(f"Tệp {p.name} còn chỗ sai. " + " ".join(hong))
        return {k: v for k, v in d.items() if k != "muc"}
    try:
        return goc(ma)
    except FileNotFoundError as e:
        raise khuon.LoiKhuon(f"Không có chương trình {ma}. Các mã đang có: {', '.join(sorted(m for m in cac_ma() if m in muc('cham-diem')))}.") from e


khuon.doc = _doc_luat   # khuon.nap gọi hàm này, nên phần lõi đã khóa cũng thấy chương trình tự thêm


def cac_ma():
    return {p.stem for p in khuon.THU_MUC.glob("*.json")} - {"nen", "ho-so-gia-lap"} | set(cac_rieng())


def muc(ten, ma=None):
    """Tệp config/<tên>.json, thêm phần của các chương trình tự thêm. Có mã thì chỉ trả phần của chương trình đó, hoặc None."""
    d = _json(duong_dan.CAU_HINH / f"{TEN_TEP.get(ten, ten)}.json")
    for m, p in cac_rieng().items():
        try:
            if not isinstance(tep := _json(p), dict) or not isinstance(them := tep.get("muc") or {}, dict):
                raise khuon.LoiKhuon(f"Tệp {p.name} còn chỗ sai: cả tệp và mục “muc” phải nằm trong ngoặc nhọn {{ }}.")
        except khuon.LoiKhuon:
            if m in (ma, DANG_CHAY):
                raise
            continue   # tệp của chương trình khác đang soạn dở thì không được làm hỏng vòng đang chạy
        if ten in them:
            d[m] = them[ten]
    return d.get(ma) if ma else d


def nhan_ho_so(ma):
    """Giờ chốt, múi giờ, mốc nào là hạn nộp và mẫu tiêu đề thư của một chương trình."""
    d = muc("nhan-ho-so")
    return {**d["mac_dinh"], **(d.get(ma) or {})}


def cuoi_ngay(ngay, ma, gio="23:59"):
    return datetime.fromisoformat(f"{ngay}T{gio}:00{nhan_ho_so(ma)['mui_gio']}")


def han_nop(ma):
    """{"ten", "luc", "nguon"}: hạn nộp có giờ và múi giờ. None khi bộ luật không ghi hạn. Tính hết phút ghi trong hạn."""
    m, moc = nhan_ho_so(ma), khuon.nap(ma)["moc"]
    x = next((x for x in moc if x["ten"] == m.get("moc_nop")), None) or next((x for x in moc if re.search(r"hạn.*nộp|nộp.*hạn|deadline", x["ten"], re.I)), None)
    return x and {"ten": x["ten"], "luc": cuoi_ngay(x["ngay"], ma, m["gio_nop"]), "nguon": x["nguon"]}


def cach_xep(ma):
    """Ai xếp mục bằng chứng vào tiêu chí, in trong bộ tài liệu chấm."""
    return "theo bộ luật ban tổ chức đã duyệt" if ma in cac_rieng() else muc("tieu-chi")["trang_thai"]


def _la_ngay(x):
    try:
        return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", str(x)) and date.fromisoformat(x))
    except ValueError:
        return False


def _la_so(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _goi(muc, q, i):
    return f"{DONG[muc][0]} “{q.get('ten') or q.get('id') or 'thứ ' + str(i)}”"


def _y_ban(x, cac):
    """Gợi ý cho một tên gõ sai."""
    gan = difflib.get_close_matches(x, cac, 1, 0.6)
    return f" Có phải bạn định viết “{gan[0]}”?" if gan else ""


def _hong(d):
    """Những chỗ làm Medaka dừng giữa chừng khi đọc tệp này. Kể hết một lượt, mỗi chỗ một câu."""
    if not isinstance(d, dict):
        return ["Cả tệp phải nằm trong một cặp ngoặc nhọn { }."]
    ra = [f"Mục “{x}” phải nằm trong ngoặc vuông [ ]." for x in (*DONG, "slide_khac", "nhan_video") if not isinstance(d.get(x, []), list)]
    ra += [f"Mục “{x}” phải nằm trong ngoặc nhọn {{ }}." for x in ("cai_dat", "cau_hoi", "muc") if not isinstance(d.get(x, {}), dict)]
    if not str(d.get("ten") or "").strip():
        ra.append("Thiếu tên chương trình (ten).")
    for muc_, (_, can, _) in DONG.items():
        for i, q in enumerate(d.get(muc_) if isinstance(d.get(muc_), list) else [], 1):
            if not isinstance(q, dict):
                ra.append(f"{DONG[muc_][0]} thứ {i} phải nằm trong ngoặc nhọn {{ }}.")
                continue
            goi = _goi(muc_, q, i)
            if thieu := [f"nguồn ({x})" if x == "nguon" else x for x in can if q.get(x) in (None, "", []) and (muc_, x) != ("moc", "ngay")]:
                ra.append(f"{goi} thiếu {', '.join(thieu)}.")
            if muc_ == "tieu_chi" and "diem" in q and not _la_so(q["diem"]):
                ra.append(f"{goi} có diem là “{q['diem']}”. Viết một số, không đặt trong ngoặc kép.")
            if muc_ == "phan_bat_buoc" and "cach_goi" in q and not isinstance(q["cach_goi"], list):
                ra.append(f"{goi}: cach_goi phải nằm trong ngoặc vuông [ ].")
            if muc_ == "moc" and not _la_ngay(q.get("ngay")):
                ra.append(f"{goi} có ngày “{q.get('ngay') or ''}”. Viết năm-tháng-ngày, ví dụ 2027-03-31.")
            if muc_ == "dieu_kien":
                ra += [f"{goi} {x}." for x in _loi_dieu_kien(q)]
    tc = d.get("tieu_chi")
    if isinstance(tc, list) and tc and all(isinstance(t, dict) and _la_so(t.get("diem")) for t in tc) and (tong := sum(t["diem"] for t in tc)) != 100:
        ra.append(f"Tổng điểm các tiêu chí là {tong}, không phải 100.")
    return ra


def _loi_dieu_kien(q):
    """Điều kiện viết sai thì tới lúc soát hồ sơ máy mới dừng. Bắt ngay từ đây."""
    dau, gt, tru, ra = q.get("so_sanh"), q.get("gia_tri"), q.get("tru_khi") or {}, []
    if not isinstance(tru, dict) or tru and not {"truong", "so_sanh", "gia_tri"} <= set(tru):
        ra.append("có tru_khi chưa đủ truong, so_sanh, gia_tri")
        tru = {}
    ra += [f"có so_sanh là “{d}”, chỉ dùng được {', '.join(khuon.PHEP)}" for d in (dau, tru.get("so_sanh")) if d and d not in khuon.PHEP and d != "duy_nhat"]
    if q.get("truong") == "so_thanh_vien" and not _la_so(gt):
        ra.append("cần gia_tri là một số, không đặt trong ngoặc kép")
    elif q.get("truong") in ("co_de_an_ppt", "co_video_demo") and not isinstance(gt, bool):
        ra.append("cần gia_tri là true hoặc false, không đặt trong ngoặc kép")
    elif gt is None and dau in khuon.PHEP:
        ra.append("thiếu gia_tri")
    return ra


def _la(d, ma):
    """Tệp đọc được nhưng gần như chắc là gõ sai: luật ở chỗ đó sẽ mất, hoặc nói một đằng kiểm một nẻo."""
    bo_qua = lambda x: str(x).startswith("ghi_chu")  # noqa: E731
    ra = [f"Có mục “{x}” Medaka không biết nên sẽ bỏ qua.{_y_ban(x, TANG)}" for x in d if x not in TANG and not bo_qua(x)]
    for muc_, (_, can, them) in DONG.items():
        for i, q in enumerate(d.get(muc_, []), 1):
            ra += [f"{_goi(muc_, q, i)} có ô “{x}” Medaka không biết.{_y_ban(x, can + them)}" for x in q if x not in can + them and not bo_qua(x)]
    ra += [f"Mục “muc” có mức “{x}” Medaka không biết.{_y_ban(x, MUC + MUC_THEM)}" for x in d.get("muc", {}) if x not in MUC + MUC_THEM and not bo_qua(x)]
    if d.get("id") != ma:
        ra.append(f"Tệp tên {ma}.json nhưng id ghi “{d.get('id') or ''}”. Hai chỗ phải giống nhau.")
    for i, q in enumerate(d.get("dieu_kien", []), 1):
        gt = q.get("gia_tri")
        if q["truong"] == "so_thanh_vien" and q["so_sanh"] in ("<=", ">=", "==") and (ghi := re.findall(r"\d+", str(q["noi_dung"]))) and str(gt) not in ghi:
            ra.append(f"{_goi('dieu_kien', q, i)} có gia_tri là {gt} nhưng noi_dung ghi “{q['noi_dung']}”. Câu này đi vào thư gửi đội nên hai chỗ phải khớp.")
    return ra


def _loi_muc(ten, m):
    """Một mức vận hành: đủ ô, đúng kiểu."""
    if not isinstance(m, dict):
        return [f"Mức “{ten}” phải nằm trong ngoặc nhọn {{ }}."]
    chu = {int: "một số, không đặt trong ngoặc kép", bool: "true hoặc false, không đặt trong ngoặc kép", str: "một câu chữ"}
    dung = lambda x, k: isinstance(x, k) and (k is not int or not isinstance(x, bool) and x >= 0)  # noqa: E731
    thieu = [x for x in KIEU[ten] if x not in m]
    return [f"Mức “{ten}” thiếu {', '.join(thieu)}."] * bool(thieu) + [f"Mức “{ten}”: {x} cần là {chu[k]}." for x, k in KIEU[ten].items() if x in m and not dung(m[x], k)]


def _loi_nhan(ma, moc):
    m, ra = nhan_ho_so(ma), []
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(m.get("gio_nop"))):
        ra.append(f"Mức “nhan-ho-so” có gio_nop là “{m.get('gio_nop')}”. Viết giờ:phút, ví dụ 23:59.")
    if not re.fullmatch(r"[+-](0\d|1[0-4]):[0-5]\d", str(m.get("mui_gio"))):
        ra.append(f"Mức “nhan-ho-so” có mui_gio là “{m.get('mui_gio')}”. Viết dạng +08:00 cho Hong Kong, +07:00 cho Việt Nam.")
    if (t := m.get("moc_nop")) and t not in [x["ten"] for x in moc]:
        ra.append(f"Mức “nhan-ho-so” chọn mốc “{t}” làm hạn nộp nhưng mục moc không có mốc tên đó.")
    return ra


def luu_y(ma):
    """Chỗ không sai nhưng nên biết trước khi mở vòng."""
    ra = []
    for q in khuon.nap(ma)["dieu_kien"].values():
        if q["truong"] not in TU_KIEM:
            ra.append(f"Điều kiện “{q['id']}”: máy không tự kiểm được “{q['truong']}”, nên hồ sơ nào cũng có một cảnh báo để người tự kiểm.{_y_ban(q['truong'], TU_KIEM)}")
    if not han_nop(ma):
        ra.append("Không có mốc nào là hạn nộp, nên bài nộp lúc nào cũng tính là đúng hạn.")
    return ra


def kiem_tep(ma):
    """Những chỗ phải sửa trước khi mở vòng. Rỗng là dùng được."""
    import build_pack as lap_ban
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", ma):
        return ["Mã chương trình chỉ gồm chữ thường không dấu, số và dấu gạch, dài 2 tới 40 ký tự."]
    try:
        if p := cac_rieng().get(ma):
            loi = (hong := _hong(d := _json(p))) or _la(d, ma)
            if hong:
                return loi
        else:
            loi = []
        k = khuon.nap(ma)
    except khuon.LoiKhuon as e:
        return [str(e)]
    except KeyError as e:
        return [f"Bộ luật {ma} thiếu mục {e}."]
    loi += [f"Thiếu mức “{t}”." for t in MUC if not muc(t, ma)]
    if not k["tieu_chi"]:
        loi.append("Chưa có tiêu chí chấm (tieu_chi).")
    loi += [x for t in KIEU if (m := muc(t, ma)) for x in _loi_muc(t, m)]
    loi += _loi_nhan(ma, k["moc"])
    if m := muc("lich-tien", ma):
        import payment_schedule as lich
        loi += lich.loi_mau(m)
    if isinstance(m := muc("cham-diem", ma), dict) and m.get("cach_gop", "trung bình") != "trung bình":
        loi.append(f"Mức “cham-diem” có cach_gop là “{m['cach_gop']}”. Hiện Medaka chỉ gộp bằng “trung bình”.")
    xep = muc("tieu-chi", ma) or []
    if xep and not (isinstance(xep, list) and all(isinstance(x, dict) and isinstance(x.get("truong"), list) for x in xep)):
        return [*loi, "Mức “tieu-chi” phải là danh sách trong ngoặc vuông, mỗi dòng có y và truong."]
    if xep and len(xep) != len(k["tieu_chi"]):
        loi.append(f"Có {len(k['tieu_chi'])} tiêu chí nhưng mức “tieu-chi” có {len(xep)} dòng. Hai bên phải bằng nhau và cùng thứ tự.")
    co = {t for x in xep for t in x["truong"]}
    if la := co - set(lap_ban.TEN) - {"demo_video"}:
        loi.append(f"Mức “tieu-chi” có mục Medaka không biết: {', '.join(sorted(la))}.")
    if xep and (sot := {*lap_ban.SO_LIEU, *lap_ban.Y_CHINH, "budget", "demo_video"} - co):
        loi.append(f"Mức “tieu-chi” chưa xếp: {', '.join(sorted(sot))}.")
    if "nguoi_quyet_cuoi" not in k["khoa"]:   # tầng nền giữ các điều không ai được đổi, như máy không tự loại hồ sơ
        loi.append('Thiếu dòng "ke_thua": "nen".')
    if not loi:   # đọc thử đúng như trang Mở vòng, để chỗ nào còn sót thì lộ ra ở đây
        import rulebook_ledger as so_luat
        try:
            so_luat.gom(ma)
        except KeyError as e:
            loi.append(f"Trang Mở vòng chưa đọc được tệp này: có mục thiếu {e}.")
    return loi


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ma = sys.argv[1] if len(sys.argv) > 1 else DANG_CHAY
    if loi := kiem_tep(ma):
        sys.exit(f"Chương trình {ma} chưa dùng được:\n" + "\n".join("- " + x for x in loi))
    k = khuon.nap(ma)
    print(f"Chương trình {ma} dùng được: {k['ten']}.")
    print(f"Máy đọc thấy {len(k['dieu_kien'])} điều kiện, {len(k['phan_bat_buoc'])} phần bắt buộc, {len(k['tieu_chi'])} tiêu chí, {len(k['moc'])} mốc. Số nào khác thể lệ thì xem lại tệp.")
    print(*("Lưu ý: " + x for x in luu_y(ma)), sep="\n", end="")
