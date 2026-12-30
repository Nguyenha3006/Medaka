"""Lời cho cảnh báo (tiếng Việt) và thư nháp (tiếng Việt, Anh, Trung). Không gọi AI: cùng dữ liệu thì luôn ra cùng câu chữ.

Mỗi cảnh báo có hai câu cho thư: "sua" yêu cầu sửa, "hoi" nhờ làm rõ và không khẳng định đội sai.
"""
import re
from decimal import Decimal

import translate_text as dich

TEN = {"active_users": "Số người đang dùng", "registered_users": "Số người đăng ký", "accuracy": "Độ chính xác", "so_thanh_vien": "Số thành viên",
       "danh_sach_thanh_vien": "Danh sách thành viên", "monthly_revenue": "Doanh thu một tháng", "annual_revenue": "Doanh thu một năm",
       "total_budget": "Tổng kinh phí", "partner_schools": "Số trường hợp tác", "classrooms": "Số lớp đang dùng", "pilot_weeks": "Số tuần thử nghiệm",
       "price_per_month": "Giá mỗi tháng", "launch_date": "Tháng ra mắt", "project_name": "Tên dự án", "unread_page": "Phần máy chưa đọc được"}
DON_VI = {"active_users": "người", "registered_users": "người", "so_thanh_vien": "người", "partner_schools": "trường", "classrooms": "lớp", "pilot_weeks": "tuần"}
PHAN = {"Basic information": "Thông tin chung và đội dự án", "Industry pain points": "Vấn đề cần giải quyết", "Technical solution": "Giải pháp kỹ thuật",
        "Expected outcomes and value": "Kết quả mong đợi"}
MUC = ("ro", "hoi", "xem")
DAI_TRICH = 120   # câu trích trong lời cảnh báo dài nhất chừng này chữ
_TIEN_TO = re.compile(r"^\[(hỏi lại|người quyết)\] ")


def so(x):
    """1860 -> 1.860 và 88.5 -> 88,5."""
    x = float(x)
    return (f"{int(x):,}" if x == int(x) else f"{round(x, 2):,.15g}" if abs(x) >= 1e8 else f"{x:,.10g}").translate(str.maketrans(",.", ".,"))


def gia_tri(truong, gt):
    """Giá trị trong sổ thành chữ người đọc quen: 'VND 81000000' -> '81 triệu đồng', '2027-06' -> 'tháng 6/2027'."""
    gt = str(gt)
    if m := re.fullmatch(r"([A-Z]{3}) (-?\d+(?:\.\d+)?)", gt):
        n = float(m[2])
        if m[1] != "VND":
            return f"{so(n)} {m[1]}"
        for he, ten in ((10**9, "tỷ đồng"), (10**6, "triệu đồng")):
            if n >= he and round(n / he, 3) == n / he:
                return f"{so(n / he)} {ten}"
        return f"{so(n)} đồng"
    if m := re.fullmatch(r"(\d{4})-(\d\d)", gt):
        return f"tháng {int(m[2])}/{m[1]}"
    if re.fullmatch(r"-?\d+(?:\.\d+)?", gt):
        return so(gt) + ("%" if truong == "accuracy" else f" {DON_VI[truong]}" if truong in DON_VI else "")
    return gt


def noi(n):
    return f"{n['tep']} {'trang ' + str(n['trang']) if n['trang'] else n['vi_tri'] or ''}".strip() + (", đọc từ ảnh" if n["trang"] and "đọc từ ảnh" in (n.get("vi_tri") or "") else "")


def _va(ds):
    ds = list(dict.fromkeys(ds))
    return ds[0] if len(ds) == 1 else ", ".join(ds[:-1]) + " và " + ds[-1] if ds else ""


def _gia_tri_nguon(n):
    luc = f" ({gia_tri('', n['thoi_diem'])})" if n["thoi_diem"] and n["truong"] != "launch_date" else ""
    return gia_tri(n["truong"], n["gia_tri"]) + luc


_SO_NGUOI = r"(?:\d{1,2}|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười|two|three|four|five|six|seven|eight|nine|ten)"
_CAU_SO_NGUOI = re.compile(rf"\b{_SO_NGUOI} thành viên\b|\b(?:nhóm|đội|đội ngũ|chúng tôi|chúng em)(?: \w+){{0,3}} (?:có|gồm|là) {_SO_NGUOI} (?:người|bạn|em|sinh viên|học sinh)\b"
                           rf"|\bteam of {_SO_NGUOI}\b|\b{_SO_NGUOI}[- ](?:team )?members?\b|\bteam (?:has|have) {_SO_NGUOI} (?:people|students)\b", re.I)
_MOT_NGUOI = re.compile(r"\bindividual (?:entry|entrant)\b|\bsolo (?:entry|entrant|founder)\b|\b(?:one|single|1)[- ](?:person|member) team\b|\bteam of one\b|\b(?:dự thi|đăng ký|tham gia) (?:với tư cách )?cá nhân\b"
                        r"|\bdự thi một mình\b|\b(?:nhóm|đội|đội ngũ)(?: \w+){0,3} (?:có|gồm|là) (?:đúng |duy nhất )?một (?:người|thành viên|bạn|em)\b", re.I)
# "Tối đa năm thành viên", "five members at most", "mỗi đội có 5 người" là nhắc lại thể lệ, không phải số người của đội.
_MUC_TRUOC = re.compile(r"(?:\b(?:at most|at least|up to|(?:no|not) (?:more|fewer|less) than|(?:more|fewer|less) than|max(?:imum)?\.?(?: of)?|min(?:imum)?\.?(?: of)?|limit(?:ed to| of)|between(?: \w+ and)?"
                        r"|tối đa|tối thiểu|không quá|không vượt quá|nhiều nhất|ít nhất|each|every|any|mỗi|từng|các)|\b" + _SO_NGUOI + r"\s*(?:-|–|to|đến|tới))\s*:?\s*$", re.I)
_MUC_SAU = re.compile(r"(?: (?:members?|people|students|thành viên|người))?[\s,(]*(?:(?:at most|at least|or (?:fewer|less|more)|max(?:imum)?|min(?:imum)?|per team|trở (?:xuống|lên)|là (?:tối đa|tối thiểu|nhiều nhất)|tối đa|tối thiểu|mỗi (?:đội|nhóm))\b)", re.I)
_DU_DINH = re.compile(r"\b(?:dự kiến|sẽ|kế hoạch|mục tiêu|will|plan|hire)\b", re.I)


def _tim_cau(dong, tim):
    """Tối đa hai chỗ có câu mà tim(câu) thấy: [{tep, vi_tri, trang, trich}]. Câu dài mà chỗ cần xem nằm xa thì trích từ gần chỗ đó."""
    ra = {}
    for d in dong:
        if d["co"] is None and d["chu"]:
            for cau in map(str.strip, re.split(r"(?<=[.!?])\s+|\n", d["chu"])):
                if thay := tim(cau):
                    if len(cau) > DAI_TRICH and thay.end() > DAI_TRICH - 3:
                        cau = cau[cau.rfind(" ", 0, max(0, thay.start() - 30)) + 1:]
                    m = re.match(r"(?:trang|slide) (\d+)", d["vi_tri"] or "")
                    ra.setdefault((d["tep"], d["vi_tri"]), {"tep": d["tep"], "vi_tri": d["vi_tri"], "trang": int(m[1]) if m else None, "trich": cau})
    return list(ra.values())[:2]


def cau_so_nguoi(dong):
    """Tối đa hai chỗ trong hồ sơ có vẻ nói đội có bao nhiêu người. Chỉ để người mở ra xem, máy không lấy con số này đi so."""
    def tim(cau):
        return None if _DU_DINH.search(cau) else next((m for mau in (_CAU_SO_NGUOI, _MOT_NGUOI) for m in mau.finditer(cau) if not _MUC_TRUOC.search(cau[:m.start()]) and not _MUC_SAU.match(cau, m.end())), None)
    return _tim_cau(dong, tim)


def cau_video(dong, nhan):
    """Tối đa hai chỗ nhắc tới video demo mà không viết ra địa chỉ link. nhan: các cách gọi video demo trong bộ luật. Có dòng mở đầu bằng tên gọi đó thì chỉ lấy các dòng này, vì câu văn thường chỉ kể tới video."""
    goi = re.compile("|".join(re.escape(x) if dich.HAN.search(x) else rf"(?<!\w){re.escape(x)}(?!\w)" for x in nhan), re.I) if nhan else None
    if not goi:
        return []
    dau = re.compile(rf"[\W\d]*(?:link\s+)?(?:{goi.pattern})", re.I)
    return _tim_cau(dong, dau.match) or _tim_cau(dong, goi.search)


def _cau_goi_y(ds):
    return _va(f"{noi(n)} viết “{n['trich'].rstrip(' .') if len(n['trich']) <= DAI_TRICH else n['trich'][:DAI_TRICH - 3].rstrip() + '…'}”" for n in ds)


def cung_cho(p, bc):
    """Nơi mà đội tự ghi đủ mọi số đang lệch, như một bảng so sánh hay một ví dụ. Có nơi như vậy thì máy không nói chắc là mâu thuẫn. bc: mọi bằng chứng của bản này."""
    so_lech, noi_ghi = {n["gia_tri"] for n in p["nguon"]}, {}
    if p["loai"] != "mau_thuan" or p["chi_tieu"] == "so_thanh_vien" or len(so_lech) < 2:
        return None
    for b in bc:
        if b["truong"] == p["chi_tieu"] and b["trang_thai"] == "khop" and b["tep"]:
            noi_ghi.setdefault((b["tep"], b["trang"], None if b["trang"] else b["vi_tri"]), set()).add(b["gia_tri_goc"])
    return next(({"tep": t, "trang": tr, "vi_tri": v} for (t, tr, v), co in noi_ghi.items() if so_lech <= co), None)


def muc_do(p):
    """ro: lỗi rõ. hoi: máy chưa đủ căn cứ, phải hỏi đội. xem: máy đọc chưa chắc, người mở trang gốc ra xem."""
    if p["loai"] in ("doc_lech", "khong_doc_duoc", "can_nguoi_xem") or p["chi_tieu"] == "video" and p.get("goi_y"):
        return "xem"
    return "hoi" if p["loai"] == "can_hoi" or p.get("cung_cho") or p["noi_dung"].startswith("[hỏi lại]") else "ro"


def dien_ta(p):
    """{ten, tom_tat, sua, hoi} của một cảnh báo. p: {loai, chi_tieu, noi_dung, quy_tac, nguon}, nguon có cả gia_tri.

    Có thể kèm goi_y (xem cau_so_nguoi, cau_video), cung_cho và ai_chua_doc: AI chưa đọc hồ sơ thì không được nói là hồ sơ không ghi.
    """
    loai, ct, ng, tho = p["loai"], p["chi_tieu"], p["nguon"], _TIEN_TO.sub("", p["noi_dung"])
    ten = TEN.get(ct, "Mục cần kiểm tra")

    if ct == "so_thanh_vien" and loai in ("mau_thuan", "can_hoi", "dieu_kien"):
        ng = [n for n in ng if n["tep"] and n["gia_tri"] is not None]   # máy không tìm thấy thì trong sổ có một dòng rỗng
        ghi = [n for n in ng if n["truong"] == "so_thanh_vien"]
        o_ghi = _va(f"{noi(n)} ghi {gia_tri(ct, n['gia_tri'])}" for n in ghi)
        ds = [n for n in ng if n["truong"] == "danh_sach_thanh_vien"]
        o_ds = f"danh sách ở {_va(noi(n) for n in ds)} có {len({n['gia_tri'] for n in ds})} tên" if ds else ""
        if loai == "dieu_kien":
            thay = _va(x for x in (o_ghi, o_ds) if x)
            # Lời của điều luật nằm sẵn trong cảnh báo, đúng bản đã dùng để kiểm. Mỗi chương trình một giới hạn, không ghi cứng số nào ở đây.
            luat = f"Thể lệ: {tho.split('; chưa tệp nào nêu số thành viên')[0].rstrip(' .')}."
            if not thay and (gy := p.get("goi_y")):
                cau = _cau_goi_y(gy)
                return {"ten": "Số thành viên so với thể lệ", "tom_tat": f"Máy chưa chắc đội có bao nhiêu người, bạn tự so giúp: {cau}. {luat}",
                        "sua": f"Số thành viên: {cau}. {luat} Đề nghị đội điều chỉnh cho đúng thể lệ.",
                        "hoi": f"Số thành viên: chúng tôi đọc thấy {cau}. {luat} Nhờ đội cho biết số thành viên chính thức."}
            if not thay and p.get("ai_chua_doc"):
                return {"ten": "Số thành viên so với thể lệ", "tom_tat": f"AI chưa đọc hồ sơ này nên máy chưa biết đội có bao nhiêu người. Mở tệp để tự kiểm. {luat}",
                        "sua": f"Số thành viên: hồ sơ chưa đúng thể lệ. {luat} Đề nghị đội điều chỉnh.",
                        "hoi": f"Số thành viên: {luat} Nhờ đội cho biết đội có bao nhiêu người."}
            if not thay:
                return {"ten": "Số thành viên so với thể lệ", "tom_tat": f"Chưa tệp nào nêu số thành viên. {luat}",
                        "sua": f"Số thành viên: hồ sơ chưa nêu đội có bao nhiêu người. {luat} Đề nghị đội bổ sung.",
                        "hoi": f"Số thành viên: chúng tôi chưa tìm thấy trong hồ sơ. {luat} Nhờ đội cho biết đội có bao nhiêu người."}
            return {"ten": "Số thành viên so với thể lệ", "tom_tat": f"{thay}. {luat}",
                    "sua": f"Số thành viên: {thay}. {luat} Đề nghị đội điều chỉnh cho đúng thể lệ.",
                    "hoi": f"Số thành viên: chúng tôi đọc thấy {thay}. {luat} Nhờ đội cho biết số thành viên chính thức."}
        if ghi and ds:
            return {"ten": ten, "tom_tat": f"{o_ghi}, {o_ds}", "sua": f"Số thành viên: {o_ghi}, {o_ds}. Đề nghị đội sửa để hai nơi khớp nhau.",
                    "hoi": f"Số thành viên: chúng tôi đọc thấy {o_ghi}, còn {o_ds}. Nhờ đội cho biết đội có bao nhiêu thành viên và gồm những ai."}

    if loai in ("mau_thuan", "can_hoi", "doc_lech") and len(ng) > 1 and all(n["gia_tri"] is not None for n in ng):
        gt = [_gia_tri_nguon(n) for n in ng]
        them = "; một nơi không ghi thời điểm" if "không ghi thời điểm" in tho else ""
        them += "; hai loại tiền khác nhau" if "hai loại tiền" in tho else ""
        them += f"; các số này cùng nằm ở {noi(p['cung_cho'])}, có thể là bảng so sánh hoặc ví dụ" if p.get("cung_cho") else ""
        return {"ten": ten, "tom_tat": ("Hai cách đọc của máy ra khác nhau: " if loai == "doc_lech" else "") + _va(gt) + them,
                "sua": f"{ten}: {', '.join(f'{noi(n)} ghi {g}' for n, g in zip(ng, gt))}. Đề nghị đội sửa để các nơi thống nhất.",
                "hoi": f"{ten}: chúng tôi đọc thấy {_va(f'{g} ở {noi(n)}' for n, g in zip(ng, gt))}. Nhờ đội cho biết các chỗ này có nói về cùng một thứ, cùng thời điểm không, và nên theo chỗ nào."}

    if loai == "dieu_kien" and ct == "video" and (gy := p.get("goi_y")):
        cau = _cau_goi_y(gy)
        return {"ten": "Video demo", "tom_tat": f"Máy không thấy địa chỉ link video, nhưng {cau}. Link có thể gắn sau chữ hoặc ảnh, bạn mở trang gốc xem giúp.",
                "sua": f"Video demo: {cau} nhưng chưa có địa chỉ link. Đề nghị đội ghi rõ địa chỉ link.",
                "hoi": f"Video demo: {cau} nhưng chúng tôi chưa thấy địa chỉ link. Nhờ đội gửi giúp link."}
    if loai == "dieu_kien" and ct == "video":
        return {"ten": "Video demo", "tom_tat": "Không tìm thấy link video demo trong các tệp",
                "sua": "Video demo: hồ sơ chưa có link video demo. Đề nghị đội bổ sung.",
                "hoi": "Video demo: chúng tôi chưa tìm thấy link trong hồ sơ. Nhờ đội cho biết link nằm ở trang nào, hoặc gửi giúp link."}
    if loai == "dieu_kien" and ct == "de_an_ppt":
        return {"ten": "Đề án dạng slide", "tom_tat": "Không thấy tệp slide PPTX trong hồ sơ", "sua": "Đề án: hồ sơ chưa có tệp slide PPTX. Đề nghị đội bổ sung.",
                "hoi": "Đề án: chúng tôi chưa thấy tệp slide PPTX. Nhờ đội cho biết đã nộp tệp này chưa."}
    if loai == "thieu":
        # Tên phần lấy từ điều luật; PHAN chỉ dịch các tên tiếng Anh của chương trình có sẵn.
        m = re.search(r"phần '(.+?)' trong đề án", tho)
        phan = _va(PHAN.get(x, x) for x in m[1].split("', '")) if m else "bắt buộc"
        return {"ten": f"Phần {phan}", "tom_tat": "Máy chưa nhận ra phần này trong slide" if muc_do(p) == "hoi" else "Không thấy phần này trong slide",
                "sua": f"Slide đề án chưa có phần {phan}. Đề nghị đội bổ sung.",
                "hoi": f"Slide đề án: chúng tôi chưa rõ phần {phan} nằm ở đâu. Nhờ đội cho biết phần này được trình bày ở slide nào."}
    o = _va(noi(n) for n in ng if n["tep"])
    if loai == "tong_sai" and (m := re.fullmatch(r"cộng các mục được (\S+), bảng ghi (\S+)", tho)):
        cong, ghi, lech = so(m[1]), so(m[2]), so(f"{abs(Decimal(m[1]) - Decimal(m[2])).normalize():f}")
        return {"ten": "Bảng kinh phí cộng sai", "tom_tat": f"Cộng các khoản được {cong}, dòng tổng ghi {ghi}, lệch {lech}",
                "sua": f"Bảng kinh phí ở {o}: cộng các khoản được {cong}, dòng tổng ghi {ghi}. Đề nghị đội kiểm tra và sửa lại.",
                "hoi": f"Bảng kinh phí ở {o}: chúng tôi cộng các khoản được {cong}, còn dòng tổng ghi {ghi}. Nhờ đội cho biết có khoản nào tính riêng không."}
    if loai == "trung_dong":
        return {"ten": "Khoản kinh phí ghi hai lần", "tom_tat": tho, "sua": f"Bảng kinh phí ở {o}: khoản {tho}. Đề nghị đội kiểm tra và sửa lại.",
                "hoi": f"Bảng kinh phí ở {o}: chúng tôi thấy khoản {tho}. Nhờ đội cho biết đây là hai khoản khác nhau hay ghi lặp."}
    if loai == "chu_an":
        return {"ten": "Chữ ẩn", "tom_tat": "Có chữ mà người mở tệp không thấy: trùng màu nền, quá nhỏ, nằm ngoài trang hoặc ở slide bị ẩn. Máy không làm theo nội dung này.",
                "sua": f"{o} có chữ người xem không nhìn thấy được. Đề nghị đội bỏ đi hoặc để chữ hiện rõ.",
                "hoi": f"{o} có chữ mà người xem không nhìn thấy được. Nhờ đội cho biết phần chữ này dùng để làm gì."}
    if loai == "trung_ho_so":
        return {"ten": "Email liên hệ", "tom_tat": "Trùng email liên hệ với hồ sơ " + _va(re.findall(r"với (.+)$", tho)), "sua": "", "hoi": ""}
    if loai == "khong_doc_duoc" and (cau := next((n["trich"] for n in ng if n.get("trich")), "")):
        cau = cau if len(cau) <= 120 else cau[:117].rstrip() + "…"
        return {"ten": "Chữ khó thấy", "tom_tat": f"Máy chưa chắc người mở {o} nhìn thấy câu “{cau}”. Mở trang gốc xem chữ có hiện không.",
                "sua": f"{o} có chữ khó nhìn thấy. Đề nghị đội để chữ hiện rõ.", "hoi": f"{o} có chữ có thể không hiện rõ. Nhờ đội mở lại trang này và cho biết chữ có hiện đủ không."}
    if loai == "khong_doc_duoc":
        return {"ten": "Trang không đọc được", "tom_tat": f"Máy không đọc được chữ ở {o}", "sua": f"{o} không có chữ đọc được. Đề nghị đội gửi lại bản có chữ.",
                "hoi": f"Chúng tôi chưa đọc được {o}. Nhờ đội gửi giúp bản có chữ hoặc cho biết nội dung trang này."}
    if loai == "can_nguoi_xem":
        gt = _gia_tri_nguon(ng[0]) if ng[0]["gia_tri"] else ""
        return {"ten": ten, "tom_tat": f"Máy đọc là {gt} nhưng chưa chắc" if gt else "Máy đọc chưa chắc",
                "sua": f"{ten}: {o} viết chưa rõ. Đề nghị đội sửa cho rõ.",
                "hoi": f"{ten}: " + (f"có phải là {gt} không? Chúng tôi đọc ở {o} và chưa chắc." if gt else f"nhờ đội nói rõ thông tin ở {o}.")}
    return {"ten": ten, "tom_tat": tho, "sua": f"{ten}: {tho}. Đề nghị đội sửa.", "hoi": f"{ten}: {tho}. Nhờ đội làm rõ giúp."}


_DUOI = {"vi": (" Đề nghị đội sửa.", " Nhờ đội làm rõ giúp."), "en": (" Please correct this.", " Please clarify this."), "zh": ("請更正。", "請說明。")}


def loi_them(x, tieng="vi"):
    """Câu cho thư của lỗi do người thêm. Giữ nguyên lời người xem viết, thư tiếng nào cũng vậy."""
    nd = x["noi_dung"].rstrip()
    nd += "" if nd[-1:] in ".?!。？！" else "。" if tieng == "zh" and dich.HAN.search(nd[-1:]) else "."
    sua, ro = _DUOI[tieng]
    return f"{dich.dich(noi(x), tieng)}{'：' if tieng == 'zh' else ': '}{nd}" + (sua if x["xu_ly"] == "dung_la_loi" else "" if nd[-1] in "?？" else ro)


THU = {
    "vi": {"chao": "Chào đội {ten},", "mo": "Cảm ơn đội đã nộp {viec}, ban tổ chức cần đội giúp mấy điểm sau.",
           "ho_so": "hồ sơ. Trước khi chuyển sang vòng chấm", "bao_cao": "báo cáo. Trước khi cập nhật phần theo dõi dự án",
           "sua": "Những điểm cần sửa:", "hoi": "Những điểm nhờ đội làm rõ:", "han_ho_so": "Nhờ đội gửi lại đủ bộ hồ sơ đã bổ sung, hạn {han}.", "han_bao_cao": "Nhờ đội gửi lại đủ bộ báo cáo đã bổ sung, hạn {han}.",
           "ket": "Nếu chỗ nào chúng tôi đọc chưa đúng, đội cứ trả lời thư này.", "ky": "Ban tổ chức"},
    "en": {"chao": "Dear {ten} team,", "mo": "Thank you for submitting your {viec}, the organisers need your help with the points below.",
           "ho_so": "application. Before it moves on to scoring", "bao_cao": "report. Before we update the project record",
           "sua": "Points to correct:", "hoi": "Points to clarify:", "han_ho_so": "Please send the full updated application by {han}.", "han_bao_cao": "Please send the full updated report by {han}.",
           "ket": "If we have misread anything, please reply to this letter and tell us.", "ky": "The organisers"},
    "zh": {"chao": "致 {ten} 團隊：", "mo": "感謝你們提交{viec}，主辦機構希望你們協助處理以下各點。",
           "ho_so": "申請。在進入評分階段之前", "bao_cao": "報告。在更新項目記錄之前",
           "sua": "需要更正的地方：", "hoi": "需要說明的地方：", "han_ho_so": "請於 {han}或之前重新提交完整的申請文件。", "han_bao_cao": "請於 {han}或之前重新提交完整的報告。",
           "ket": "如果我們有任何誤讀，請直接回覆本函告知。", "ky": "主辦機構"}}


def thu(ten_doi, sua, hoi, han=None, bao_cao=False, tieng="vi"):
    """Thư nháp, hoặc None nếu chưa có mục nào để hỏi hay yêu cầu sửa. han: ngày cuối nhận bản bổ sung theo bộ luật. sua, hoi: các câu đã ở đúng thứ tiếng của thư."""
    if not sua and not hoi:
        return None
    t, loai = THU[tieng], "bao_cao" if bao_cao else "ho_so"
    doan = [t["chao"].format(ten=ten_doi), t["mo"].format(viec=t[loai])]
    for dau, ds in ((t["sua"], sua), (t["hoi"], hoi)):
        if ds:
            doan.append("\n".join([dau, *(f"{i}. {c}" for i, c in enumerate(ds, 1))]))
    if han:
        doan.append(t["han_" + loai].format(han=dich.ngay(han, tieng)))
    return "\n\n".join([*doan, t["ket"], t["ky"]])


def tieng_thu(chu):
    """Thư máy soạn đang ở thứ tiếng nào, nhìn theo lời chào do chính máy viết. None nếu không phải thư máy soạn."""
    return next((t for t, dau in (("en", "Dear "), ("zh", "致 "), ("vi", ("Chào đội ", "Kính gửi đội "))) if str(chu or "").startswith(dau)), None)
