"""Một vòng quỹ khởi nghiệp của trường, bằng tiếng Anh và đô la Hong Kong, đi đủ 10 bước như người trong văn phòng bấm.

Luật soạn từ bộ luật HKUST có sẵn (thể lệ TSSSU công khai), nhưng trường, đội, giám khảo và mọi con số trong hồ sơ đều bịa. Không gọi AI, không gửi gì ra ngoài.
Chạy: python campus_round.py mo, rồi python campus_round.py chay, cùng một MEDAKA_DU_LIEU. Lệnh chay in kết quả từng bước dạng JSON.
"""
import base64
import io
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402

MA, HS = "campus-fund-2027", "HS1"
SO = duong_dan.DU_LIEU / MA
OFFICER, CHAIR = "Officer Example", "Chair Example"
JUDGES = ("Judge Example One", "Judge Example Two", "Judge Example Three")
b64 = lambda x: base64.b64encode(x).decode()  # noqa: E731
xa = lambda n: date.today() + timedelta(days=n)  # noqa: E731


def ghi(wb):
    wb.save(ra := io.BytesIO())
    return ra.getvalue()


def bo_luat():
    """Mẫu tiếng Anh của bộ luật HKUST, điền nốt những ô thể lệ công khai không ghi."""
    import rulebook_excel as luat_excel
    wb = load_workbook(io.BytesIO(luat_excel.mau("hkust", "en")))
    dien = {"Programme name": "Campus Start-up Fund 2027 (made-up round)", "Programme code": MA, "Rules document": "Example rules based on the public TSSSU guidelines", "Closing time": "17:00", "Time zone": "+08:00", "Minimum number of judges": 3,
            "Discuss again when a criterion differs by more than (%)": 30, "Discuss again when total scores differ by more than": 15, "Currency": "HKD", "Total per project": 480000, "Let AI read image-only pages": "No",
            "Number of supplementary submissions": 2, "Days allowed for each supplement": 7, "Send feedback to teams not selected": "Yes", "Selected teams confirm within (days)": 14, "Other teams may ask questions within (days)": 7}
    for h in wb["Settings"].iter_rows(min_row=2):
        if h[0].value in dien:
            h[1].value = dien.pop(h[0].value)
    assert not dien, dien
    for h in wb["Eligibility"].iter_rows(min_row=2):
        if h[0].value == "Maximum team size":
            h[1].value = 6
        if h[0].value == "A .pptx deck is required":
            h[1].value = "Yes"
    for ten, dong in (("Required sections", [("Problem", "Problem; The problem; Customer need"), ("Product and technology", "Our solution; Technology; How it works"), ("Business plan", "Business plan; Milestones; Budget")]),
                      ("Dates", [("Submission deadline", xa(30), "x"), ("Results announced", xa(90))]), ("Payments", [("First payment", 30, 0), ("Second payment", 40, 6), ("Final payment", 30, 12)]),
                      ("Report periods", [("Interim report", 5, "Second payment", "Progress report; receipts"), ("Final report", 11, "Final payment", "Final report; receipts")])):
        for d in dong:
            wb[ten].append(d)
    return ghi(wb)


def ho_so():
    """Slide ghi 350 người dùng, bản kinh phí cộng sai 15.000. Đội bịa."""
    from pptx import Presentation
    p = Presentation()
    for tua, dong in (("BenchShare", ["Project name: BenchShare", "Contact: team@benchshare.example", "Share laboratory benches between research groups"]), ("Our team", ["Chan Tai Man, lead", "Lee Siu Ming, engineer", "Wong Ka Yan, research", "Ho Mei Ling, design"]),
                      ("The problem", ["Research groups wait days for a free bench while other benches stay empty"]), ("Our solution", ["Sensors show which benches are free and a booking agent offers the next slot", "350 active users, December 2026"]),
                      ("Business plan", ["Public launch: June 2027", "Total budget: HK$480,000", "210 active users, December 2026"]), ("Demo", ["Demo video: https://example.com/benchshare"])):
        s = p.slides.add_slide(p.slide_layouts[1])
        s.shapes.title.text, s.placeholders[1].text = tua, "\n".join(dong)
    p.save(slide := io.BytesIO())
    wb = Workbook()
    wb.active.title = "Budget"
    for h in (("Item", "Amount (HK$)"), ("Sensors", 180000), ("Software", 210000), ("Pilot support", 75000), ("Total", 480000)):
        wb.active.append(h)
    return [("deck.pptx", slide.getvalue()), ("budget.xlsx", ghi(wb))]


def hoa_don(*dong):
    from pptx import Presentation
    from pptx.util import Inches
    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[6])
    s.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(5)).text_frame.text = "\n".join(dong)
    p.save(ra := io.BytesIO())
    return ra.getvalue()


def mo():
    import rulebook_excel as luat_excel
    r = luat_excel.tai_len("campus-rulebook.xlsx", bo_luat(), mo=True)
    print(json.dumps({k: r[k] for k in ("loi", "luu_y", "ten", "ma")}, ensure_ascii=False))


def chay():
    import app as may_chu
    from fastapi.testclient import TestClient
    c, kq = TestClient(may_chu.tao_app(SO)), {}

    def goi(cach, duong, **than):
        r = c.get(duong) if cach == "get" else c.post(duong, json=than)
        if r.status_code != 200:
            raise SystemExit(f"{duong}: {r.status_code} {r.text[:600]}")
        return r.json() if "json" in r.headers["content-type"] else r.content
    doc = lambda duong: goi("get", duong)  # noqa: E731
    luat = doc("/api/luat")
    goi("post", "/api/duyet-luat", bam=luat["bam"], nguoi=OFFICER)
    kq["luat"] = {"ten": luat["ten"], "tieu_chi": [(d["ten"], d["gia_tri"]) for n in luat["nhom"] if n["ten"].startswith("Tiêu chí") for d in n["dong"]]}
    goi("post", "/api/nop-ho-so", ma=HS, tep=[{"ten": t, "b64": b64(x)} for t, x in ho_so()])
    h = doc(f"/api/ho-so/{HS}")
    kq["canh_bao"] = [[x["loai"], x["chi_tieu"]] for x in h["canh_bao"]]
    # 4. Người soát trả lời từng cảnh báo rồi quyết Đạt
    for x in h["canh_bao"]:
        goi("post", "/api/danh-gia", ho_so=HS, phien_ban=1, nguoi=OFFICER, canh_bao=x["id"], ket_qua="dung_la_loi" if x["chi_tieu"] == "budget" else "hoi_doi")
    h = doc(f"/api/ho-so/{HS}")
    kq["con_loi"] = h["con_loi"]
    goi("post", "/api/quyet-dinh", ho_so=HS, phien_ban=1, nguoi=OFFICER, huong="dat", ly_do="Open points were answered by phone (made-up)", ly_do_cho_qua="Team confirmed 210 users (made-up)" if h["con_loi"] else None, dau=h["dau"])
    # 5. Bộ tài liệu
    bo = doc(f"/api/bo/{HS}")
    goi("post", "/api/duyet-bo", ho_so=HS, phien_ban=1, nguoi=OFFICER, bam=bo["bam"])
    # 6. Giám khảo nạp từ bảng tiếng Anh, giao cả vòng
    wb = load_workbook(io.BytesIO(goi("get", "/mau-giam-khao.xlsx?tieng=en")))
    for i, ten in enumerate(JUDGES, 1):
        wb.active.append([ten, f"Example University {i}", f"judge{i}@example.com", "education, software", "No"])
    goi("post", "/api/nap-giam-khao", nguoi=OFFICER, ten="judges.xlsx", b64=b64(ghi(wb)), du_lieu_thu=True)
    v = doc("/api/phan-cong-vong")
    kq["phan_cong"] = [[x["ho_so"], [g["ten"] for g in x["giam_khao"]]] for x in v["de_nghi"]]
    goi("post", "/api/phan-cong-vong", nguoi=OFFICER, ds=[{"ho_so": x["ho_so"], "phien_ban": x["phien_ban"], "bam": x["bam"], "giam_khao": [g["khoa"] for g in x["giam_khao"]]} for x in v["de_nghi"]])
    # 7. Ba giám khảo điền bảng tiếng Anh. Một người chấm thấp hẳn ở tiêu chí đầu.
    wb = load_workbook(io.BytesIO(goi("get", f"/mau-bang-cham/{HS}.xlsx?tieng=en")))
    for i, diem in enumerate(((25, 20, 16, 12, 8), (24, 21, 15, 11, 8), (13, 19, 15, 12, 7))):
        for cot, x in zip("CDEFGH", ("No", *diem)):
            wb["Scores"][f"{cot}{3 + i}"] = x
    r = goi("post", "/api/nap-bang", nguoi=OFFICER, ten="scores.xlsx", b64=b64(ghi(wb)), du_lieu_thu=True)
    d = doc(f"/api/diem/{HS}")
    kq["diem"] = {"tong": d["ket_qua"]["tong"], "chenh_tong": d["ket_qua"]["chenh_tong"], "can_ban": [t["ten"] for t in d["ket_qua"]["tieu_chi"] if t["can_ban"]], "loi": d["loi"]}
    # 8 và 9. Hội đồng ghi kết quả, người duyệt lá thư tiếng Anh
    t = doc(f"/api/thong-bao/{HS}")
    t = goi("post", "/api/hoi-dong", ho_so=HS, phien_ban=1, nguoi=CHAIR, ket_qua="duoc_chon", ly_do="Discussed the 12-point gap on innovation (made-up)", nguoi_phu_trach=OFFICER, phan_hoi="", du_lieu_thu=True, can_cu_da_xem=t["can_cu"] or "", quyet_da_xem=None)
    kq["thu"] = t["thu"]["may"]
    t = goi("post", "/api/duyet-thu", ho_so=HS, hoi_dong=t["hoi_dong"]["id"], thu_may=t["thu"]["may"], noi_dung=t["thu"]["may"], nguoi=OFFICER)
    kq["thu_duyet"] = bool(t["thu"]["duyet"])
    # 10. Lịch tiền theo bộ luật, chi đợt đầu, rồi nhận báo cáo giữa kỳ
    n = goi("post", "/api/dot-tien/nhap", tong=480000, tien_te="HKD", bat_dau=xa(-170).isoformat())
    l = goi("post", "/api/dot-tien/lich", ho_so=HS, lich=n, nguoi=CHAIR, lich_da_xem=None)
    kq["lich"] = {"dot": [[x["ten"], x["tien"], x["ngay"]] for x in l["dot"]], "ky": [[x["ten"], x["han"]] for x in l["ky"]]}
    dot = lambda: {x["ten"]: x for x in doc(f"/api/dot-tien/{HS}")["dot"]}  # noqa: E731

    def quyet(ten, viec, **k):
        x = dot()[ten]
        r = c.post("/api/dot-tien/quyet", json={"ho_so": HS, "dot": x["ma"], "viec": viec, "nguoi": CHAIR, "da_xem": x["ghi"] and x["ghi"]["id"], "lich_da_xem": l["lich"]["id"], **k})
        return r.status_code, r.json().get("detail") if r.status_code != 200 else ""
    quyet("First payment", "duyet")
    kq["dot_1"] = quyet("First payment", "da_chuyen", ngay=xa(-168).isoformat(), chung_tu="BANK-0001")
    kq["dot_2_khi_chua_co_bao_cao"] = quyet("Second payment", "duyet")
    wb = load_workbook(io.BytesIO(goi("get", f"/mau-theo-doi/{HS}.xlsx?tieng=en")))
    wb["Milestones"].append(["M1", "Pilot with four laboratories", xa(-30), xa(-32), "m1.pptx"])
    for cot, x in zip("EFGH", (144000, xa(-168), CHAIR, "bank-1.pptx")):
        wb["Payments"][f"{cot}2"] = x
    for h in (("Sensors", 180000), ("Software", 210000), ("Pilot support", 90000)):
        wb["Budget"].append(h)
    for h in ((xa(-150), "Sensors", 90000, "inv-1.pptx"), (xa(-120), "Software", 48000, "inv-2.pptx")):
        wb["Spending"].append(h)
    wb["Report"]["C2"], wb["Report"]["D2"] = xa(-20), "interim-report.pptx"
    vn = lambda n: f"{xa(n):%d/%m/%Y}"  # noqa: E731
    tep = {"tracking.xlsx": ghi(wb), "m1.pptx": hoa_don("Milestone record", "Pilot with four laboratories", f"Date: {vn(-32)}"), "bank-1.pptx": hoa_don("Bank advice", "Amount: HK$144,000", f"Date: {vn(-168)}"),
           "inv-1.pptx": hoa_don("Invoice No. INV-101", "Sensors", "Total: HK$90,000", f"Date: {vn(-150)}"), "inv-2.pptx": hoa_don("Invoice No. INV-102", "Software", "Total: HK$38,000", f"Date: {vn(-120)}"),
           "interim-report.pptx": hoa_don("Interim report", "BenchShare", "The pilot ran in four laboratories. Difficulty: two sensors were replaced.")}
    goi("post", "/api/nop-bao-cao", ho_so=HS, ky="Interim report", nguoi=OFFICER, ngay_xet=date.today().isoformat(), du_lieu_thu=True, tep=[{"ten": k, "b64": b64(x)} for k, x in tep.items()])
    t = doc(f"/api/theo-doi/{HS}")
    kq["dot_2_khi_chua_nhan_bao_cao"] = quyet("Second payment", "duyet")
    bc = t["cac_bao_cao"][0]["ma"]
    h = doc(f"/api/ho-so/{bc}")
    kq["bao_cao"] = [[x["loai"], x["chi_tieu"]] for x in h["canh_bao"]]
    for x in h["canh_bao"]:
        goi("post", "/api/danh-gia", ho_so=bc, phien_ban=h["phien_ban"], nguoi=OFFICER, canh_bao=x["id"], ket_qua="hoi_doi")
    h = doc(f"/api/ho-so/{bc}")
    goi("post", "/api/quyet-dinh", ho_so=bc, phien_ban=h["phien_ban"], nguoi=OFFICER, huong="bao_cao_sau_xet_chon", ly_do="Report accepted (made-up)", ly_do_cho_qua="Answered by the team (made-up)" if h["con_loi"] else None, dau=h["dau"])
    t = doc(f"/api/theo-doi/{HS}")   # nhận báo cáo rồi máy mới tính số
    kq["theo_doi"] = {"canh_bao": [[x["loai"], x["muc"], x["noi_dung"]] for x in t["ket_qua"]["canh_bao"]], "chung_tu": t["ket_qua"]["chung_tu"]}
    kq["dot_2"] = quyet("Second payment", "duyet")
    kq["dot_cuoi"] = quyet("Final payment", "duyet")
    r = goi("get", "/bang-so-sanh.xlsx?tieng=en")
    kq["so_sanh"] = [h[0] for h in load_workbook(io.BytesIO(r)).active.iter_rows(values_only=True)]
    kq["tong"] = [[x["ho_so"], x["viec"]] for x in doc("/api/tong")]
    print(json.dumps(kq, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    {"mo": mo, "chay": chay}[sys.argv[1]]()
