"""Nhánh 7, phần tính của lịch báo cáo và đợt tiền. Không AI, không đọc sổ, không ghi gì.

Đợt tiền đủ báo cáo thì chỉ chuyển sang “chờ người duyệt”. Không có hàm nào tự duyệt, tự giữ hay tự ghi là đã chuyển.
"""
import calendar
import math
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import translate_text as dich  # noqa: E402
import wording as loi_van  # noqa: E402
import tracking_checks as tinh  # noqa: E402

gon = tinh._gon
VIEC = {"duyet": "Duyệt chi", "giu": "Giữ lại", "da_chuyen": "Ghi đã chuyển", "rut": "Bỏ lần ghi trước"}
# Đang ở trạng thái nào thì người ghi được việc gì.
DUOC = {"cho_bao_cao": ("duyet", "giu"), "cho_duyet": ("duyet", "giu"), "dang_giu": ("duyet", "rut"), "da_duyet": ("da_chuyen", "giu", "rut"), "da_chuyen": ("rut",)}
SAU = {"duyet": "da_duyet", "giu": "dang_giu", "da_chuyen": "da_chuyen"}


def tien(n, te):
    return loi_van.gia_tri("total_budget", f"{te} {tinh._so_tron(n)}")


def la_so(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def la_ngay(x):
    try:
        return date.fromisoformat(str(x)) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(x)) else None
    except ValueError:
        return None


def cong_thang(d, n):
    """31/1 cộng một tháng là 28/2 hoặc 29/2, không nhảy sang tháng 3."""
    nam, thang = d.year + (d.month - 1 + n) // 12, (d.month - 1 + n) % 12 + 1
    return date(nam, thang, min(d.day, calendar.monthrange(nam, thang)[1]))


def loi_mau(m):
    """Những chỗ sai trong mục lich-tien của một chương trình."""
    if not isinstance(m, dict):
        return ["Mức “lich-tien” phải nằm trong ngoặc nhọn { }."]
    ra, dot, ky = [], m.get("dot"), m.get("ky", [])
    if not re.fullmatch(r"[A-Z]{3}", str(m.get("tien_te"))):
        ra.append(f"Mức “lich-tien” có tien_te là “{m.get('tien_te')}”. Viết ba chữ in hoa, ví dụ VND hoặc HKD.")
    if m.get("tong") is not None and not (la_so(m["tong"]) and m["tong"] > 0):
        ra.append("Mức “lich-tien”: tong cần là một số lớn hơn 0, hoặc null nếu mỗi dự án một số khác nhau.")
    if not isinstance(dot, list) or not dot or not isinstance(ky, list) or not all(isinstance(x, dict) for x in (*dot, *ky)):
        return [*ra, "Mức “lich-tien” cần danh sách dot có ít nhất một đợt, và danh sách ky."]
    for x in dot:
        if not str(x.get("ten") or "").strip() or not la_so(x.get("phan_tram")) or x["phan_tram"] <= 0 or not isinstance(x.get("sau_thang"), int) or x["sau_thang"] < 0:
            ra.append(f"Đợt tiền “{x.get('ten') or ''}” cần tên, phan_tram lớn hơn 0 và sau_thang là số tháng.")
    for x in ky:
        if not str(x.get("ten") or "").strip() or not isinstance(x.get("han_thang"), int) or x["han_thang"] < 0:
            ra.append(f"Kỳ báo cáo “{x.get('ten') or ''}” cần tên và han_thang là số tháng.")
    if ra:
        return ra
    if abs((tong := sum(Decimal(str(x["phan_tram"])) for x in dot)) - 100) > Decimal("0.01"):
        ra.append(f"Các đợt tiền cộng lại là {loi_van.so(tong)}%, không phải 100%.")
    for ds, goi in ((dot, "đợt tiền"), (ky, "kỳ báo cáo")):
        if len({gon(x["ten"]) for x in ds}) != len(ds):
            ra.append(f"Có hai {goi} trùng tên.")
    theo = {gon(x["ten"]): x for x in dot}
    for x in ky:
        if x.get("dot") and not (d := theo.get(gon(x["dot"]))):
            ra.append(f"Kỳ báo cáo “{x['ten']}” gắn với “{x['dot']}” nhưng không có đợt tiền tên đó.")
        elif x.get("dot") and x["han_thang"] > d["sau_thang"]:
            ra.append(f"Kỳ báo cáo “{x['ten']}” có hạn sau ngày chi của “{d['ten']}”.")
    return ra


def chia(tong, phan_tram, te):
    """Chia tổng theo phần trăm. Tiền đồng không có số lẻ; phần làm tròn dồn vào đợt cuối để cộng lại đúng bằng tổng."""
    buoc = Decimal(1) if te == "VND" else Decimal("0.01")
    ds = [(Decimal(str(tong)) * Decimal(str(p)) / 100).quantize(buoc) for p in phan_tram]
    ds[-1] = Decimal(str(tong)) - sum(ds[:-1])
    return [int(x) if x == int(x) else float(x) for x in ds]


def tu_mau(mau, tong, bat_dau):
    """Bản nháp lịch từ mẫu của chương trình. Người sửa rồi duyệt."""
    dot, so = mau["dot"], {gon(x["ten"]): i for i, x in enumerate(mau["dot"])}
    return {"bat_dau": bat_dau.isoformat(), "tien_te": mau["tien_te"], "tong": tong,
            "dot": [{"ma": None, "ten": x["ten"], "tien": t, "ngay": cong_thang(bat_dau, x["sau_thang"]).isoformat()} for x, t in zip(dot, chia(tong, [x["phan_tram"] for x in dot], mau["tien_te"]))],
            "ky": [{"ten": x["ten"], "han": cong_thang(bat_dau, x["han_thang"]).isoformat(), "dot": so.get(gon(x.get("dot") or "")), "can_nop": x.get("can_nop") or ""} for x in mau["ky"]]}


def chuan(d, cu=None, da_dung=()):
    """(lịch đã chuẩn, các lỗi) từ những gì người điền. d["ky"][i]["dot"] là số thứ tự của đợt trong d["dot"], hoặc None. cu: lịch hiện hành, để giữ mã của các đợt cũ. da_dung: mọi mã từng có, kể cả đợt đã bỏ, để không dùng lại."""
    loi, dot, ky = [], [], []
    tron = lambda n: int(n) if n == int(n) else n  # noqa: E731
    te, tong, bat_dau = str(d.get("tien_te") or "").strip().upper(), d.get("tong"), la_ngay(d.get("bat_dau"))
    if not re.fullmatch(r"[A-Z]{3}", te):
        loi.append("Loại tiền viết ba chữ, ví dụ VND hoặc HKD.")
    if not la_so(tong) or tong <= 0:
        loi.append("Tổng tiền tài trợ cần là một số lớn hơn 0.")
    if not bat_dau:
        loi.append("Chọn ngày bắt đầu.")
    co = {x["ma"] for x in cu["dot"]} if cu else set()
    so = max((int(m[1:]) for m in {*co, *da_dung}), default=0)
    for i, x in enumerate(d.get("dot") or [], 1):
        ten, ngay = " ".join(str(x.get("ten") or "").split()), la_ngay(x.get("ngay"))
        if not ten or not la_so(x.get("tien")) or x["tien"] <= 0 or not ngay:
            loi.append(f"Đợt tiền thứ {i} cần tên, số tiền lớn hơn 0 và ngày dự kiến chi.")
            continue
        ma = x.get("ma")
        if ma not in co or ma in {y["ma"] for y in dot}:
            so += 1
            ma = f"D{so}"
        dot.append({"ma": ma, "ten": ten, "tien": tron(x["tien"]), "ngay": ngay.isoformat()})
    if not d.get("dot"):
        loi.append("Lịch cần ít nhất một đợt tiền.")
    for i, x in enumerate(d.get("ky") or [], 1):
        ten, han, v = " ".join(str(x.get("ten") or "").split()), la_ngay(x.get("han")), x.get("dot")
        if not ten or not han:
            loi.append(f"Kỳ báo cáo thứ {i} cần tên và hạn nộp.")
            continue
        if v is not None and not (isinstance(v, int) and 0 <= v < len(d["dot"])):
            loi.append(f"Kỳ báo cáo {ten} gắn với một đợt tiền không có trong lịch.")
            continue
        ky.append({"ten": ten, "han": han.isoformat(), "dot": v, "can_nop": str(x.get("can_nop") or "").strip()})
    if loi:
        return None, loi
    for ds, goi in ((dot, "đợt tiền"), (ky, "kỳ báo cáo")):
        if trung := sorted({x["ten"] for i, x in enumerate(ds) if gon(x["ten"]) in {gon(y["ten"]) for y in ds[:i]}}):
            loi.append(f"Có hai {goi} cùng tên {', '.join(trung)}.")
    cong = sum(Decimal(str(x["tien"])) for x in dot)
    if abs(lech := cong - Decimal(str(tong))) > Decimal("0.005"):
        loi.append(f"Các đợt cộng lại được {tien(cong, te)}, {'nhiều' if lech > 0 else 'ít'} hơn tổng tài trợ {tien(tong, te)} là {tien(abs(lech), te)}.")
    for x in ky:
        if x["dot"] is not None:
            y = dot[x["dot"]]
            if x["han"] > y["ngay"]:
                loi.append(f"{x['ten']} có hạn {_ngay(x['han'])}, sau ngày dự kiến chi {y['ten']} là {_ngay(y['ngay'])}. Đợt tiền cần báo cáo này trước, nên hạn phải sớm hơn.")
            x["dot"] = y["ma"]
    return {"bat_dau": bat_dau.isoformat(), "tien_te": te, "tong": tron(tong), "dot": dot, "ky": sorted(ky, key=lambda x: x["han"])}, loi


def doi_duoc(cu, moi, dot_da_ghi, ky_da_nop):
    """Chỗ trong lịch cũ mà lịch mới không được đổi: đợt đã duyệt chi hoặc đã chuyển, và kỳ đã có báo cáo."""
    loi, theo, ky = [], {x["ma"]: x for x in moi["dot"]}, {gon(x["ten"]) for x in moi["ky"]}
    for x in cu["dot"]:
        if x["ma"] in dot_da_ghi and (not (y := theo.get(x["ma"])) or (y["ten"], y["tien"]) != (x["ten"], x["tien"])):
            loi.append(f"{x['ten']} đã được duyệt chi nên giữ nguyên tên và số tiền. Bỏ lần duyệt trước nếu cần đổi.")
    if dot_da_ghi and cu["tien_te"] != moi["tien_te"]:
        loi.append("Đã có đợt được duyệt chi nên không đổi loại tiền.")
    loi += [f"{x['ten']} đã có báo cáo nên giữ nguyên trong lịch." for x in cu["ky"] if gon(x["ten"]) in ky_da_nop and gon(x["ten"]) not in ky]
    return loi


def _ngay(s):
    return tinh.ngay(date.fromisoformat(s))


def con_hieu_luc(su_kien):
    """Các lần ghi còn hiệu lực của một đợt: “rut” bỏ lần ghi ngay trước nó."""
    ra = []
    for x in su_kien:
        ra = ra[:-1] if x["viec"] == "rut" else [*ra, x]
    return ra


def _ky(x, bc, hom_nay, nhac):
    """bc: {ma, trang_thai, nop, nop_cuoi, nhan, han_bo_sung} của báo cáo đã nộp cho kỳ này, các ngày là date; hoặc None."""
    han = date.fromisoformat(x["han"])
    ra = {**x, "bao_cao": bc and bc["ma"], "nop": bc and bc["nop"].isoformat(), "nop_tre": max((bc["nop"] - han).days, 0) if bc else 0, "nhan": None, "cho_ngay": None, "han_bo_sung": None, "con_ngay": (han - hom_nay).days}
    if not bc:
        return {**ra, "trang_thai": "tre" if han < hom_nay else "sap_toi" if han <= hom_nay + timedelta(days=nhac) else "chua_toi"}
    if bc["trang_thai"] == "bao_cao_sau_xet_chon":
        return {**ra, "trang_thai": "da_nhan", "nhan": bc["nhan"].isoformat()}
    if bc["trang_thai"] == "yeu_cau_bo_sung":
        return {**ra, "trang_thai": "doi_bo_sung", "han_bo_sung": bc["han_bo_sung"]}
    return {**ra, "trang_thai": "quy_xem", "cho_ngay": (hom_nay - bc["nop_cuoi"]).days}


def xem(lich, su_kien, bao_cao, hom_nay, nhac, phu_trach):
    """su_kien: các dòng quyet_dot theo thứ tự ghi. bao_cao: {tên kỳ đã gọn: báo cáo}. Trả {dot, ky, viec, tien}."""
    te = lich["tien_te"]
    ky = [_ky(x, bao_cao.get(gon(x["ten"])), hom_nay, nhac) for x in lich["ky"]]
    dot, viec, truoc = [], [], None
    for x in lich["dot"]:
        can = [k for k in ky if k["dot"] == x["ma"]]
        thieu = [k["ten"] for k in can if k["trang_thai"] != "da_nhan"]
        cac = con_hieu_luc([s for s in su_kien if s["dot"] == x["ma"]])
        cuoi, den = cac[-1] if cac else None, (date.fromisoformat(x["ngay"]) - hom_nay).days
        tt = SAU[cuoi["viec"]] if cuoi else "cho_bao_cao" if thieu else "cho_duyet"
        duyet = next((s for s in reversed(cac) if s["viec"] == "duyet"), None)
        cho_dot, truoc = truoc, x["ten"] if tt not in ("da_duyet", "da_chuyen") else None   # tên đợt liền trước nếu đợt đó chưa được duyệt
        # Báo cáo bị mở lại sau khi duyệt chi: người duyệt lúc đó chưa biết, nên nhắc. Không tự rút lần duyệt.
        mo_lai = sorted(set(thieu) - set(duyet["thieu"])) if duyet and tt in ("da_duyet", "da_chuyen") else []
        dot.append({**x, "chu_tien": tien(x["tien"], te), "can": [k["ten"] for k in can], "thieu": thieu, "trang_thai": tt, "cho_dot": cho_dot, "duoc": [v for v in DUOC[tt] if v != "duyet" or not thieu and not cho_dot], "con_ngay": den, "mo_lai": mo_lai,
                    "ghi": cuoi and {k: cuoi[k] for k in ("id", "viec", "nguoi", "luc", "ly_do", "ngay", "chung_tu", "thieu")}})
    dem = lambda n: f"{abs(n)} ngày"  # noqa: E731
    v = lambda loai, ai, noi_dung, han, gap, **k: viec.append({"loai": loai, "ai": ai, "noi_dung": noi_dung, "han": han, "gap": gap, **k})  # noqa: E731
    ten_dot = {x["ma"]: x for x in dot}
    for k in ky:
        cho = f". {ten_dot[k['dot']]['ten']} đang chờ báo cáo này" if k["dot"] and ten_dot[k["dot"]]["trang_thai"] == "cho_bao_cao" else ""
        if k["trang_thai"] == "tre":
            v("bao_cao_tre", "Đội dự án", f"{k['ten']} quá hạn {dem(k['con_ngay'])}{cho}", k["han"], True, ky=k["ten"])
        elif k["trang_thai"] == "sap_toi":
            v("bao_cao_sap_toi", "Đội dự án", f"{k['ten']} " + (f"tới hạn sau {dem(k['con_ngay'])}" if k["con_ngay"] else "tới hạn hôm nay") + cho, k["han"], False, ky=k["ten"])
        elif k["trang_thai"] == "quy_xem":
            v("quy_xem", "Người xem lỗi", f"Xem {k['ten']}, đội nộp " + (f"{dem(k['cho_ngay'])} trước" if k["cho_ngay"] else "hôm nay") + cho, None, bool(cho), ky=k["ten"], bao_cao=k["bao_cao"])
        elif k["trang_thai"] == "doi_bo_sung":
            v("doi_bo_sung", "Đội dự án", f"Nộp bản bổ sung của {k['ten']}{cho}", k["han_bo_sung"], bool(k["han_bo_sung"] and k["han_bo_sung"] < hom_nay.isoformat()), ky=k["ten"], bao_cao=k["bao_cao"])
    for x in dot:
        if x["trang_thai"] == "cho_duyet" and not x["cho_dot"] and (x["can"] or x["con_ngay"] <= nhac):
            v("cho_duyet", phu_trach, f"Quyết {x['ten']}, {x['chu_tien']}. " + ("Đã nhận đủ báo cáo" if x["can"] else "Đợt này không cần báo cáo"), x["ngay"], x["con_ngay"] <= 0, dot=x["ma"])
        elif x["trang_thai"] == "da_duyet":
            v("cho_chuyen", phu_trach, f"Chuyển {x['ten']}, {x['chu_tien']}, rồi ghi ngày chuyển", x["ngay"], x["con_ngay"] < 0, dot=x["ma"])
        elif x["trang_thai"] == "dang_giu":
            v("dang_giu", phu_trach, f"{x['ten']} đang được giữ lại. Xem lại khi lý do đã hết", None, False, dot=x["ma"])
        if x["mo_lai"]:
            v("mo_lai", phu_trach, f"{', '.join(x['mo_lai'])} bị mở lại sau khi {x['ten']} được duyệt chi. Xem lại " + ("trước khi chuyển" if x["trang_thai"] == "da_duyet" else "vì tiền đã chuyển"), None, True, dot=x["ma"])
    viec.sort(key=lambda x: (x["loai"] != "mo_lai", not x["gap"], x["han"] or "9999"))
    cong = lambda *tt: sum(x["tien"] for x in dot if x["trang_thai"] in tt)  # noqa: E731
    so = {"tong": lich["tong"], "da_chuyen": cong("da_chuyen"), "da_duyet": cong("da_duyet"), "cho_duyet": cong("cho_duyet")}
    return {"dot": dot, "ky": ky, "viec": viec, "tien": {**so, "con_lai": lich["tong"] - so["da_chuyen"], "chu": {k: tien(n, te) for k, n in (*so.items(), ("con_lai", lich["tong"] - so["da_chuyen"]))}}}


def so_voi_doi(dot, cac_dong, ngay_xet, te):
    """So các lần chuyển ghi trong sổ của quỹ với trang Giải ngân trong bảng theo dõi của đội. Khác thì nêu cả hai số, không chọn bên nào.

    cac_dong: [{ten, da_chuyen, chua_ro, nguon}] lưu lúc nhận báo cáo. Chỉ so những lần chuyển trước ngày xét của báo cáo đó.
    """
    ra = []
    for x in dot:
        so = tinh._so_dot(x["ten"])
        cung = [d for d in cac_dong if d["ten"] and (tinh._so_dot(d["ten"]) == so if so and tinh._so_dot(d["ten"]) else gon(d["ten"]) == gon(x["ten"]))]
        if any(d["chua_ro"] for d in cung):
            continue
        doi, quy = sum(d["da_chuyen"] or 0 for d in cung), x["tien"] if x["trang_thai"] == "da_chuyen" and x["ghi"]["ngay"] <= ngay_xet else 0
        if abs(doi - quy) <= 0.5 or quy == 0 and x["trang_thai"] == "da_chuyen":
            continue
        ben_quy = f"sổ của quỹ ghi đã chuyển {tien(quy, te)} ngày {_ngay(x['ghi']['ngay'])}" if quy else "sổ của quỹ chưa ghi chuyển"
        ra.append({"dot": x["ma"], "noi_dung": f"{x['ten']}: {ben_quy}, bảng của đội " + (f"ghi đã nhận {tien(doi, te)}" if doi else "chưa ghi đã nhận"), "nguon": [d["nguon"] for d in cung]})
    return ra


NHAC = {
    "vi": {"chao": "Kính gửi đội {ten},", "tre": "Theo lịch đã thống nhất, {ky} của dự án có hạn nộp ngày {han}. Tới nay chúng tôi chưa nhận được báo cáo này.", "sap": "Chúng tôi nhắc đội về {ky} của dự án, hạn nộp ngày {han}.",
           "can": "Đội cần nộp:", "dot": "{dot} chỉ được xem xét sau khi chúng tôi nhận và đọc xong báo cáo này.", "them": "Nếu cần thêm thời gian, đội trả lời thư này, nói rõ lý do và ngày có thể nộp.", "ket": "Trân trọng,\nBan tổ chức"},
    "en": {"chao": "Dear {ten} team,", "tre": "Under the agreed schedule, {ky} for your project was due on {han}. We have not received it yet.", "sap": "This is a reminder about {ky} for your project, due on {han}.",
           "can": "Please submit:", "dot": "{dot} will only be considered after we have received and read this report.", "them": "If you need more time, please reply to this letter with the reason and the date you can submit.", "ket": "Yours sincerely,\nThe organisers"},
    "zh": {"chao": "致 {ten} 團隊：", "tre": "按照已協定的時間表，貴項目的{ky}應於 {han}提交。我們至今仍未收到。", "sap": "謹此提醒，貴項目的{ky}須於 {han}提交。",
           "can": "請提交以下文件：", "dot": "我們收到並閱讀此報告後，才會考慮{dot}。", "them": "如需要更多時間，請回覆本函，說明原因和可以提交的日期。", "ket": "主辦機構謹啟"}}


def thu_nhac(ten_doi, ky, ten_dot, tieng="vi"):
    """Thư nhắc theo mẫu. Chỉ ghi những gì có trong lịch, không hứa tiền."""
    k, d = NHAC[tieng], lambda x: dich.dich(x, tieng)
    mo = k["tre" if ky["trang_thai"] == "tre" else "sap"].format(ky=d(ky["ten"]), han=dich.ngay(date.fromisoformat(ky["han"]), tieng))
    can = [x.strip() for x in re.split(r"[;\n]", ky["can_nop"]) if x.strip()]
    doan = [k["chao"].format(ten=ten_doi), mo, *([k["can"] + "\n" + "\n".join(f"- {d(x)}" for x in can)] if can else []), *([k["dot"].format(dot=d(ten_dot))] if ten_dot else []), k["them"]]
    return "\n\n".join([*doan, k["ket"]])
