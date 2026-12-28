"""Phân biệt một khoản thật với dòng cộng trong bảng theo dõi. Không AI.

Nhìn ba thứ: chữ ở ô tên, con số có bằng tổng các dòng khác không, và dấu hiệu của khoản thật (ngày, chứng từ, mốc, tên có trong ngân sách).
Vẫn không chắc thì đánh dấu "nghi" để nơi cộng tiền ghi cả hai số. Không tự chọn.
"""
import re
import unicodedata

# Chỉ nhận dòng tổng khi cả ô là chữ của dòng tổng. "Tổng đài", "Cộng đồng", "Cộng tác viên" là khoản thật.
_DAU = "tổng|cộng dồn|cộng mang sang|mang sang|cộng|tạm tính|tạm cộng|lũy kế|luỹ kế|totals?|grand total|sub[ -]?total|sum|σ|∑"
_SAU = ("cộng|số tiền|số|tiền|thực chi|đã chi tiêu|đã chi|chi tiêu|chi phí|chi|kinh phí|ngân sách|giải ngân|kế hoạch|dự toán|dự kiến|dự án|thực tế|thực nhận|đã chuyển|đã nhận|đã giải ngân|toàn bộ|tất cả|hạng mục|"
        "đã thanh toán|thanh toán|được duyệt|đã duyệt|được cấp|tài trợ|giá trị|mức|đầu tư|phát sinh|trong kỳ|lũy kế|luỹ kế|còn lại|bằng số|hợp|phụ|khác|trước thuế|sau thuế|"
        "total|cost|budget|amount|expenses?|expenditures?|spending|spent|to date|các|cả|của|và|đến nay|tới nay|từ|đầu|cuối|đến|tới|ngày|trang|khoản|đợt|mục|nhóm|phần|năm|quý|tháng|kỳ|này|trên|chung|vnd|vnđ|"
        "\\d{1,2}/\\d{1,2}(?:/\\d{4})?|\\d{1,4}(?:/\\d{4})?|[ivx]{1,4}|[a-d]")
_CA_O = re.compile(r"toàn bộ|tất cả|thành tiền|số tổng cộng|overall total|[合總总小][計计]|總額|总额")
_VIET_TAT = re.compile(r"t[./\s]{0,2}c(?:ộng)?[.:]*|ttl")
_GHI_THEM = re.compile(r"(?:đã chi|còn lại|còn dư|số dư|chênh lệch|remaining|balance)(?:\s.{0,25})?")   # dòng ghi thêm dưới dòng tổng
_CUOI = re.compile(r"(.+?)\s*[-–:]\s*(?:tổng cộng|cộng|tổng|subtotal|total)")
bo_dau = lambda s: "".join(x for x in unicodedata.normalize("NFD", s) if not unicodedata.combining(x)).replace("đ", "d")  # noqa: E731
_khuon = lambda dau, sau: re.compile(rf"(?:{dau})\s*:?(?:\s*(?:(?<!\w)(?:{sau})(?!\w)|[-+=&,–]))*(?:\s*\([^)]*\))?\s*[:.…=]*")  # noqa: E731
_TONG, _TONG_KHONG_DAU = _khuon(_DAU, _SAU), _khuon("tong|tam tinh|luy ke|cong don|mang sang", bo_dau(_SAU))
_GIONG = re.compile(r"(?:tổng|tong|cộng|total)\s|cong$")
gon = lambda v: " ".join(unicodedata.normalize("NFC", str(v)).split()).casefold()  # noqa: E731


def _chuan(ten):
    """Bỏ dấu đầu dòng và số thứ tự, viết đủ chữ viết tắt: “I. Tổng”, “* Tổng cộng”, “T.Cộng”."""
    s = re.sub(r"^(?:[ivx]{1,4}|[a-h]|\d{1,2})[.)]\s*(?=\D)", "", re.sub(r"^[=+*•#–—\s-]+", "", gon(ten)))
    return "tổng cộng" if _VIET_TAT.fullmatch(s) else s.replace("-cộng", " cộng")


def la_tong(ten):
    """Cả ô chỉ gồm chữ của dòng tổng."""
    s = _chuan(ten)
    return bool(_TONG.fullmatch(s) or _CA_O.fullmatch(s) or s.isascii() and _TONG_KHONG_DAU.fullmatch(s) or bo_dau(s) == "tong cong")


def _cua_khoan(nhan, ten_khoan):
    """“Cộng Thu âm”, “Tổng chi Thu âm”, “Thu âm - cộng”: dòng cộng của một khoản đã ghi trong bảng."""
    s = _chuan(nhan)
    if m := _CUOI.fullmatch(s):
        return m[1] in ten_khoan or m[1] == "khác"
    m = _TONG.match(s)
    return bool(m) and any(s.endswith(" " + t) and la_tong(s[:-len(t)]) for t in ten_khoan if t)


def _kieu(x, ten):
    d = x["_"]
    if d["cong_thuc"]:
        return "tong"
    if x[ten]:
        s = _chuan(x[ten])
        return ("tong" if la_tong(x[ten]) else "ghi_them" if _GHI_THEM.fullmatch(s) else "giong" if _GIONG.match(s) or _CUOI.fullmatch(s) else "trai" if any(la_tong(v) for v in d["trai"]) else "khoan")
    return "tong" if any(la_tong(v) for v in d["chu"]) else "giong" if ten in x["chua_ro"] else "trong"


def xep(trang, ten, cot_tien, hang, tien):
    """hang[i]["_"]: trai và chu là các ô chữ bên trái và trên cả dòng, cong_thuc là ô tiền dùng SUM của chính cột đó, dau_hieu và co_ngay là dấu hiệu của khoản thật.

    cot_tien: [(khóa, tên cột)]. Trả (các khoản, [(câu, nguồn, mức)], các cột mà dòng tổng ghi nhiều hơn các dòng cộng lại). Dòng chưa chắc vẫn nằm trong các khoản và có "nghi".
    """
    khoa, n = [k for k, _ in cot_tien], len(hang)
    kieu, loai, tin = [_kieu(x, ten) for x in hang], [None] * n, {}
    co_cot_ngay = trang != "Ngân sách"
    if sum(k != "tong" for k in kieu) == 0 and sum(any(x[k] for k in khoa) for x in hang) == 1:   # cả trang chỉ có một dòng tổng: đó là con số duy nhất đội ghi
        return hang, [], set()
    cong = lambda ds, k: sum(hang[j][k] or 0 for j in ds)  # noqa: E731
    dong = lambda i: f"Dòng “{hang[i][ten]}”" if hang[i][ten] else "Dòng không ghi tên"  # noqa: E731
    so = lambda i: next((hang[i][k] for k in khoa if hang[i][k]), 0)  # noqa: E731

    def nhom(i):
        """Các cách cộng mà dòng i có thể là tổng: từ đầu bảng hoặc từ sau một dòng cộng tới dòng i, hoặc các dòng ngay dưới nó."""
        bien = [0] + [j + 1 for j in range(i) if loai[j] == "tong"]
        ra = [[j for j in range(b, i) if loai[j] in tinh_ca] for b in bien for tinh_ca in (("khoan",), ("khoan", "nghi"))]
        if not ra[-1]:   # chưa có khoản nào từ dòng cộng trước: có thể là tổng ghi ở trên
            cac = [j for j in range(i + 1, n) if (loai[j] or ("tong" if kieu[j] == "tong" and not hang[j]["_"]["dau_hieu"] else "khoan")) != "tong"]
            het = [j for j in range(i + 1, n) if kieu[j] == "tong"] + [n]
            ra += [[j for j in cac if j < h and (loai[j] != "nghi" or ca)] for h in het for ca in (0, 1)]
        return [g for i_, g in enumerate(ra) if g and g not in ra[:i_]]

    for i, x in enumerate(hang):
        d, k_, cac = x["_"], kieu[i], nhom(i)
        co = [k for k in khoa if x[k]]
        khop = [g for g in cac if co and all(abs(x[k] - cong(g, k)) <= 0.5 for k in co)]
        lon = any(abs(x[k]) >= max((abs(cong(g, k)) for g in cac), default=float("inf")) / 2 for k in co)
        bao_tong = f"{dong(i)} ở trang {trang} ghi {tien(so(i))}, bằng đúng tổng các dòng {'trên' if khop and khop[0][0] < i else 'dưới'}, nên máy coi là dòng tổng và không cộng vào"
        if k_ == "tong":
            loai[i] = "tong" if not d["dau_hieu"] or khop or d["cong_thuc"] else "nghi" if lon else "khoan"
            if d["dau_hieu"] and khop:
                tin[i] = (bao_tong, "luu_y")
        elif k_ == "khoan":
            loai[i] = "nghi" if co_cot_ngay and not d["dau_hieu"] and not d["co_ngay"] and any(len(g) > 1 for g in khop) else "khoan"
        elif d["dau_hieu"] or not co:
            loai[i] = "khoan"
        elif khop:
            quen = k_ == "trong" or bool(x[ten]) and _cua_khoan(x[ten], {gon(hang[j][ten]) for j in range(n) if j != i and hang[j][ten]})
            chac = not d["co_ngay"] and (quen or co_cot_ngay and any(len(g) > 1 for g in khop))
            loai[i] = "tong" if chac else "nghi"
            if chac:
                tin[i] = (bao_tong, "luu_y")
        else:
            loai[i] = "nghi" if k_ == "ghi_them" or k_ != "trai" and lon and not d["co_ngay"] else "khoan"

    # Dòng tổng chắc chắn chỉ khớp với một cách hiểu thì theo cách đó.
    for i in [i for i in range(n) if loai[i] == "tong" and kieu[i] == "tong"]:
        co = [k for k in khoa if hang[i][k]]
        for vung in (range(i), range(i + 1, n)):
            nghi, chac = [j for j in vung if loai[j] == "nghi"], [j for j in vung if loai[j] == "khoan"]
            if not nghi or not co or vung.start and any(loai[j] == "khoan" for j in range(i)):
                continue
            khop = [all(abs(hang[i][k] - cong(g, k)) <= 0.5 for k in co) for g in (chac, chac + nghi)]
            if khop[0] != khop[1]:
                for j in nghi:
                    loai[j] = "khoan" if khop[1] else "tong"
                    if khop[0]:
                        tin[j] = (f"{dong(j)} ở trang {trang} ghi {tien(so(j))}. Dòng tổng của bảng không tính số này, nên máy cũng không cộng vào", "luu_y")

    # Dưới dòng tổng cuối cùng: chữ ký, “bằng chữ”, “đã chi”, “còn lại” không phải là khoản.
    cuoi = max((i for i in range(n) if loai[i] == "tong" and (tren := [j for j in range(i) if loai[j] == "khoan"]) and any(hang[i][k] for k in khoa)
                and all(abs(hang[i][k] - cong(tren, k)) <= 0.5 for k in khoa if hang[i][k])), default=n)
    for i in range(cuoi + 1, n):
        d, x = hang[i]["_"], hang[i]
        if loai[i] == "tong" or d["dau_hieu"] or d["co_ngay"]:
            continue
        if not any(x[k] for k in khoa):
            if not any(re.search(r"\d", str(d["tho"][k])) for k in khoa if d["tho"][k] is not None):
                loai[i] = "tong"
        elif kieu[i] == "ghi_them":
            loai[i], tin[i] = "tong", (f"{dong(i)} ở trang {trang} ghi {tien(so(i))}, nằm dưới dòng tổng, nên máy coi là dòng ghi thêm và không cộng vào", "luu_y")
        else:
            loai[i] = "nghi"

    tong_hon = set()
    for i in range(n):
        if loai[i] == "nghi":
            hang[i]["nghi"] = True
            tin[i] = (f"{dong(i)} ở trang {trang} ghi {tien(so(i))}. Máy chưa chắc đây là một khoản hay dòng tổng, nên ghi cả hai số", "can_xu_ly")
        elif loai[i] == "tong" and kieu[i] == "tong":
            lech = []
            for k, cot in cot_tien:
                v, cac = hang[i]["_"]["tho"][k], nhom(i)
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not cac or any(k in hang[j]["chua_ro"] for g in cac for j in g):
                    continue
                if all(abs(v - cong(g, k)) > 0.5 for g in cac):
                    gan = min((cong(g, k) for g in cac), key=lambda s: abs(s - v))
                    tong_hon |= {k} if v > gan else set()
                    lech.append(f"Dòng tổng ở trang {trang}, cột {cot}, ghi {tien(v)}, cộng các dòng được {tien(gan)}")
            for cau in lech:
                tin[i, cau] = (cau, "can_xu_ly")
    return [x for i, x in enumerate(hang) if loai[i] != "tong"], [(cau, hang[i[0] if isinstance(i, tuple) else i]["nguon"], muc) for i, (cau, muc) in tin.items()], tong_hon
