"""Phòng hồ sơ: ba trợ lý dẫn giám khảo qua từng trang của một hồ sơ, dừng ở chỗ số không khớp.

Tệp này không gọi AI. Mọi cảnh dựng từ đúng dữ liệu của bản 1 trang (lap_ban.lay), nên chuyện đội khác, số không phải của đội và tên người
cũng bị giữ lại y như ở bản đó. Trợ lý chỉ nói hồ sơ ghi gì, ở đâu; không khen chê, không gợi ý điểm.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import programmes as chuong_trinh  # noqa: E402
import wording as loi_van  # noqa: E402
from kiem import khuon  # noqa: E402
from build_pack import CUNG_TRANG, TEN, Y_CHINH, _nhom  # noqa: E402

MO_Y = {"pain_points": "Đội nêu vấn đề ở đây.", "technical_solution": "Đây là cách làm của đội.", "expected_outcomes": "Đây là kết quả đội mong đợi.", "demo_video": "Đội để video demo ở đây."}


SO = re.compile(r"\d+(?:[.,]\d+)*")
LA_NGAY = re.compile(r"\b\d{1,2}\s*/\s*(?:\d{1,2}\s*/\s*)?20\d\d|(?:tháng|ngày)\s+\d{1,2}|(?<![\d.,])20\d\d(?![\d.,]\d)", re.I)


def _rut(x):
    """Bỏ dấu ngăn và số 0 ở đuôi, để '3 triệu' khớp 3000000 và '88,5' khớp 88.5."""
    return re.sub(r"[.,]", "", x).rstrip("0")


def con_so(gia_tri, chu):
    """(con số viết đúng như trên trang, nó là lần xuất hiện thứ mấy trong câu), None nếu câu không có số đó. Ngày tháng chỉ được chọn khi không còn số nào khác."""
    if m := re.fullmatch(r"(20\d\d)-(\d\d)", str(gia_tri or "")):
        thang = re.search(rf"0?{int(m[2])}\s*/\s*{m[1]}", chu) or re.search(m[1], chu)
        return thang and (thang[0], 0)
    can = SO.search(str(gia_tri or ""))
    ngay = [m.span() for m in LA_NGAY.finditer(chu)]
    hop = [m for m in SO.finditer(chu) if can and _rut(m[0]) == _rut(can[0])]
    chon = next((m for m in hop if not any(a <= m.start() < b for a, b in ngay)), hop[0] if hop else None)
    return chon and (chon[0], sum(m[0] == chon[0] for m in SO.finditer(chu[:chon.start()])))


def nguon(d, b):
    """Một chỗ trong hồ sơ. trich: câu đã che tên người. goc: câu nguyên văn, so: con số đang nói tới; hai mục này chỉ để tìm chỗ trên ảnh trang, máy chủ bỏ đi trước khi gửi ra màn hình."""
    bam = {t["ten"]: t["bam"] for t in d["h"]["tep"]}
    goc = d["goc"].get(b["id"], b["trich"])
    return {"id": b["id"], "tep": b["tep"], "trang": b["trang"], "vi_tri": b["vi_tri"], "noi": loi_van.noi(b), "trich": d["che"](b["trich"]), "goc": goc, "so": con_so(b.get("gia_tri_goc") or b.get("gia_tri"), goc), "bam": bam.get(b["tep"])}


def moi_noi(d, ds):
    """Các chỗ khác nhau, bỏ chỗ lặp. AI và mã có khi cùng đọc ra một dòng."""
    ra = {}
    for b in ds:
        if b["tep"]:
            ra.setdefault((b["tep"], b["trang"], b["vi_tri"], b["trich"]), nguon(d, b))
    return list(ra.values())


def gia_tri(truong, ds):
    """'1.240 người (tháng 11/2026)'. Có nơi không ghi thời điểm thì không gán thời điểm chung."""
    luc = ds[0]["thoi_diem"] if all(b["thoi_diem"] for b in ds) else None
    them = ([loi_van.gia_tri("", luc)] if luc and truong != "launch_date" else []) + (["kế hoạch"] if all(b["loai"] == "kế hoạch" for b in ds) else [])
    return loi_van.gia_tri(truong, ds[0]["gia_tri_goc"]) + (f" ({', '.join(them)})" if them else "")


def khac_nhau(d):
    """Mỗi chỗ hồ sơ ghi khác nhau: [{truong, ten, loi, ben: [{chu, nguon}]}]. Hai tệp cùng một bảng cộng sai thì gộp làm một."""
    ra = {}
    for truong, ds in d["khac"].items():
        for c in ds:
            ma = {(n["tep"], n["trang"], n["gia_tri"]) for n in c["nguon"]}
            nhom = list(_nhom([b for b in d["bc"].get(truong, []) if (b["tep"], b["trang"], b["gia_tri_goc"]) in ma]))
            if c["loai"] in ("mau_thuan", "can_hoi") and truong != "so_thanh_vien" and len(nhom) > 1:
                ben = [{"chu": gia_tri(truong, x), "nguon": moi_noi(d, x)} for x in nhom]
                loi = [f"{b['nguon'][0]['noi']} ghi {b['chu']}." for b in ben]
                if c["cung_cho"]:
                    loi.append(CUNG_TRANG)
                    if len({(n["tep"], n["trang"]) for b in ben for n in b["nguon"]}) == 1:   # một trang thì mở một lần, đánh dấu đủ các số
                        ben = [{"chu": loi_van._va(b["chu"] for b in ben), "nguon": [n for b in ben for n in b["nguon"]]}]
            else:
                ben = [{"chu": "", "nguon": [n]} for n in moi_noi(d, c["nguon"])]
                if truong == "so_thanh_vien":   # danh sách 5 tên là 5 dòng trong sổ, nhưng chỉ là một chỗ để mở
                    ben = list({(b["nguon"][0]["tep"], b["nguon"][0]["trang"]): b for b in reversed(ben)}.values())[::-1]
                loi = [c["tom_tat"].rstrip(".") + "."]
            cu = ra.setdefault((truong, tuple(loi)), {"truong": truong, "ten": TEN.get(truong, c["ten"]), "loi": loi, "ben": []})
            cu["ben"] += ben
    return list(ra.values())


def can_xem(d):
    """Mục chưa thấy, chỗ máy đọc chưa chắc, và lỗi người xem ghi thêm: đúng những dòng ở cuối bản 1 trang."""
    ra = [{"ten": c["ten"], "chu": "có nhắc tới nhưng chưa thấy địa chỉ link, cần mở trang gốc" if c["goi_y"] else "chưa tìm thấy trong hồ sơ", "nguon": moi_noi(d, c["goi_y"])} for c in d["chua_thay"]]
    ra += [{"ten": c["ten"], "chu": "máy đọc chưa chắc, cần mở trang gốc", "nguon": moi_noi(d, c["nguon"])} for c in d["chua_chac"]]
    ra += [{"ten": "Chữ máy chưa đọc", "chu": "có chữ máy chưa đọc được, cần mở trang gốc", "nguon": moi_noi(d, c["nguon"])} for c in d["chua_doc"]]
    ra += [{"ten": "Người xem ghi thêm", "chu": "", "loi_nguoi": d["che"](x["noi_dung"]), "nguon": [{**nguon(d, {**x, "trich": ""}), "bam": x["bam"]}]} for x in d["h"]["nguoi_them"]]
    return ra


def theo_tieu_chi(d):
    """Mỗi tiêu chí nằm ở những trang nào. Cách xếp lấy từ cấu hình của chương trình, giống bộ tài liệu chấm."""
    ra = []
    for t, x in zip(khuon.nap(d["khuon"])["tieu_chi"], chuong_trinh.muc("tieu-chi", d["khuon"])):
        muc = []
        for truong in x["truong"]:
            ds = [n for c in d["khac"][truong] for n in c["nguon"]] if truong in d["khac"] else d["bc"].get(truong, []) if truong in d["so_lieu"] or truong in (*Y_CHINH, "demo_video") else []
            if noi := moi_noi(d, ds[:1] if truong in Y_CHINH else ds):
                trang = {}
                for n in noi:
                    trang.setdefault((n["tep"], n["trang"]), n)
                muc.append({"ten": TEN.get(truong, truong), "khac": truong in d["khac"], "nguon": list(trang.values())})
        ra.append({"ten": t["ten"], "toi_da": t["diem"], "y": x["y"], "muc": muc})
    return ra


def kich_ban(d):
    """Các cảnh theo thứ tự trang. Mỗi cảnh: {id, loai, vai, ten, loi: [câu trợ lý nói], ...}. vai: dan, soat, tieu_chi."""
    thu_tu = {t["ten"]: i for i, t in enumerate(d["h"]["tep"])}
    cho = lambda n: (thu_tu.get(n["tep"], 99), n["trang"] or 10**6)  # noqa: E731
    trang, khac = {}, khac_nhau(d)

    def vao(n, **muc):
        trang.setdefault(cho(n), []).append((muc, n))

    for t in (*Y_CHINH, "demo_video"):
        for b in d["bc"].get(t, [])[:1]:
            if b["trich"]:
                vao(nguon(d, b), y=True, ten=TEN[t], loi=MO_Y[t], trich=d["che"](b["trich"]))
    for t in d["so_lieu"]:
        for ds in _nhom(d["bc"].get(t, [])):
            noi = sorted(moi_noi(d, ds), key=cho)
            khac_cho = list(dict.fromkeys(n["noi"] for n in noi if cho(n) != cho(noi[0])))
            vao(noi[0], y=False, ten=TEN[t], loi=f"{TEN[t]}: {gia_tri(t, ds)}", chu=gia_tri(t, ds), cung=khac_cho)
    for ds in trang.values():
        ds.sort(key=lambda x: not x[0]["y"])   # nguồn thứ i luôn là chỗ của mục thứ i

    ra = [{"loai": "mo", "vai": "dan", "ten": d["h"]["ten"], "nguon": _bia(d),
           "loi": [f"Đây là hồ sơ {d['h']['ho_so']}, gồm {len(d['h']['tep'])} tệp.", "Chúng tôi dẫn bạn qua từng trang, và chỉ nói điều hồ sơ có ghi.",
                   f"Có {len(khac)} chỗ hồ sơ ghi khác nhau, chúng tôi sẽ dừng lại ở đó." if khac else "Máy chưa thấy chỗ nào hồ sơ ghi khác nhau."]}]
    if d.get("tom_tat"):
        theo = {b["id"]: b for ds in d["bc"].values() for b in ds}
        ra.append({"loai": "tom_tat", "vai": "dan", "ten": "Tóm tắt", "loi": [], "cau": [{**{k: v for k, v in c.items() if k.startswith("chu")}, "nguon": moi_noi(d, [theo[n] for n in c["nguon"]])} for c in d["tom_tat"]["ket_qua"]["cau"]]})
    dau = [(min((cho(n) for b in x["ben"] for n in b["nguon"]), default=(99, 0)), x) for x in khac]
    for k in sorted({*trang, *(k for k, _ in dau)}):
        if t := trang.get(k):
            ra.append({"loai": "trang", "vai": "dan", "ten": " · ".join(m["ten"] for m, _ in t if m["y"]) or "Số liệu đội nêu", "nguon": [n for _, n in t], "muc": [m for m, _ in t], "loi": [m["loi"] for m, _ in t]})
        ra += [{"loai": "khac", "vai": "soat", "truong": x["truong"], "ten": x["ten"], "ben": x["ben"],
                "loi": [f"Dừng ở đây một chút: {x['ten'][0].lower() + x['ten'][1:]} chưa khớp.", *x["loi"], "Chưa rõ chỗ nào đúng. Bạn mở trang gốc rồi tự xem."]} for kk, x in dau if kk == k]
    if ds := can_xem(d):
        ra.append({"loai": "can_xem", "vai": "soat", "ten": "Chưa thấy hoặc cần xem lại", "muc": ds,
                   "loi": [f"Còn {len(ds)} mục máy chưa thấy hoặc chưa chắc.", *(f"{x['ten']}: {x['chu']}" for x in ds if x["chu"])]})
    ra.append({"loai": "tieu_chi", "vai": "tieu_chi", "ten": "Tiêu chí nào, mở trang nào", "tieu_chi": theo_tieu_chi(d),
               "loi": ["Tôi xếp các trang vừa xem theo từng tiêu chí.", "Bạn mở trang cần xem rồi tự chấm. Chúng tôi không gợi ý điểm."]})
    return [{"id": f"c{i}", **x} for i, x in enumerate(ra)]


def _bia(d):
    """Trang đầu của tệp đầu tiên, để cảnh mở đầu có hình."""
    t = d["h"]["tep"][0]
    if not t["ten"].lower().endswith((".pdf", ".pptx")):
        return []
    return [{"id": "bia", "tep": t["ten"], "trang": 1, "vi_tri": None, "noi": f"{t['ten']} trang 1", "trich": "", "goc": "", "bam": t["bam"]}]
