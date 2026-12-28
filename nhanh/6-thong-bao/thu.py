"""Nhánh 6, phần chữ: soạn thư nháp theo mẫu và soát thư. Không gửi.

Tệp này không gọi AI. Phần giữa thư có thể là lời AI viết lại (nhanh/ai/viet.py); câu báo kết quả, hạn trả lời và lời chào luôn theo mẫu.

Thư chỉ dùng phần hội đồng viết cho đội và những điểm người xem đã xác nhận. Lý do nội bộ, điểm và tên giám khảo không vào thư.
"""
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402
from lien_quan import HAN, _dau, cac_ten, cho_nhac, gon, tim_nguoi  # noqa: E402

KET_QUA = {"duoc_chon": "Được chọn", "khong_duoc_chon": "Không được chọn", "khong_dat": "Không đạt điều kiện", "qua_han": "Quá hạn nộp"}
MO = {
    "duoc_chon": "Chúng tôi vui mừng báo hồ sơ {ma} của đội đã được chọn trong {ct}.",
    "khong_duoc_chon": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hội đồng đã xem xét và chưa chọn hồ sơ của đội ở vòng này.",
    "khong_dat": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hồ sơ của đội chưa đạt điều kiện tham gia nên không vào vòng chấm.",
    "qua_han": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hồ sơ của đội được ghi nhận là nộp quá hạn nên không vào vòng chấm."}


PHAN_HOI, LAM_RO = "Phản hồi của hội đồng:", "Trước khi chốt kế hoạch, nhờ đội làm rõ:"


def ngay_vn(d):
    return f"{d.day}/{d.month}/{d.year}"


def soan(ket_qua, ma, ten, chuong_trinh, phan_hoi, lam_ro, han):
    """phan_hoi: lời hội đồng viết cho đội, có thể trống. lam_ro: các điểm người xem đã xác nhận. han: ngày đội cần trả lời."""
    doan = [f"Kính gửi đội {ten},", MO[ket_qua].format(ma=ma, ct=chuong_trinh)]
    if phan_hoi:
        doan.append(PHAN_HOI + "\n" + phan_hoi)
    if ket_qua == "duoc_chon":
        doan.append(f"Nhờ đội trả lời thư này để xác nhận tham gia, hạn {ngay_vn(han)}.")
        if lam_ro:
            doan.append(LAM_RO + "\n" + "\n".join(f"- {x}" for x in lam_ro))
        doan.append("Thư này chỉ báo kết quả xét chọn. Cột mốc và lịch giải ngân sẽ được trao đổi riêng.")
    else:
        doan.append(f"Nếu cần hỏi lại, đội trả lời thư này trước ngày {ngay_vn(han)}.")
    return "\n\n".join([*doan, "Trân trọng,\nBan tổ chức"])


def _mau(s):
    """Chữ có dấu trong mẫu khớp cả khi người viết gõ không dấu; "dùng thử" vẫn không bị nhầm thành "đứng thứ"."""
    return re.compile(re.sub(r"\\.|[^\W\d_]+", lambda m: m[0] if m[0].isascii() else f"(?:{m[0]}|{gon(m[0])})", s), re.I)


# "điểm" không phải lúc nào cũng là điểm chấm: "11 điểm trường", "tăng 9 điểm phần trăm".
KHAC_DIEM = r"\s*(?:trường|thử|dùng|bán|cần|đến|mạnh|yếu|phần trăm|lấy|mẫu|khảo sát|triển khai|chung|mới|giao|phát|đón|dừng|truy cập|tiếp nhận)\b"
DON_VI = r"\s*(?:%|phần trăm|học sinh|sinh viên|giáo viên|thành viên|người|em|bạn|thầy|cô|phụ huynh|lớp|trường|nhóm|đội|hồ sơ|phiếu|câu|bài|tiết|buổi|giờ|phút|ngày|tuần|tháng|năm|lượt|mẫu|máy|thiết bị|hộ|xã|huyện|tỉnh|quận|phòng|khoản|mục|trang|slide|địa|đồng|nghìn|ngàn|triệu|tỷ|tỉ|k|đô|vnd|hkd|usd)(?!\w)"
CAU = re.compile(r"[!?;\n]+|\.(?!\d)")
SO = re.compile(r"(?<![\w/.,])\d+(?:[.,]\d+)*(?:(?=\s?đ(?![\w]))|(?![\w/]|[.,]\d))")
SAU_DIEM = _mau(rf"\s*điểm\b(?!{KHAC_DIEM})")
SAU_DON_VI = _mau(DON_VI)
SAU_D = re.compile(r"\s?đ(?!\w)")
# Sau "N điểm" mà hết câu hoặc là từ nối thì N là điểm số. Còn "15 điểm đo không khí" thì chưa chắc.
HET_Y = _mau(r"\s*(?:$|[^\w\s]|(?:và|nhưng|nên|trên|ở|nữa|là|so|khi|trong|vì|thấp|cao|tổng|cộng|cho|của|từ|hoặc|hay|với|còn|ít|nhiều|hơn|kém|thiếu|được|đạt|tuyệt đối|tối đa|do|bởi|nhờ|thì|mà|để|out)\b)")
KHUNG = _mau(r"(?<![\w/.,])(\d+(?:[.,]\d+)?)\s*(?:/|trên(?: tổng(?: số)?)?|out of)\s*(5|10|20|25|30|50|100)(?![\w/]|[.,]\d)")
TRUOC_DIEM = _mau(rf"\bđiểm\b(?!{KHAC_DIEM})(?:(?:\s+[^\W\d_]+){{0,6}}\s*(?:\b(?:là|đạt|được|chỉ|có)|[:=])\s*(?:[^\W\d_]+\s+){{0,2}}|\s*)$")
# Số nhỏ hơn 10 đứng trước "điểm" thường là "3 điểm cần sửa", nên chỉ tính khi đi sau những chữ này.
SAT_DIEM = _mau(r"\b(?:được|đạt|chấm|trừ|thiếu|lệch)\s+(?:[^\W\d_]+\s+)?$|\b(?:kém|thua)\b.*$")
SAT_TONG = _mau(r"\btổng(?: cộng| điểm| số)?\b[^\d]{0,40}$|\b(?:được|đạt|là|có)\s+(?:[^\W\d_]+\s+)?$|[:=]\s*$")
LIET_KE = _mau(r"\s*điểm\s+(?:sau|này|dưới|nêu|trên|về|còn|chưa|chính|quan trọng|nữa)\b")
THIEU_DIEM = _mau(r"\b(?:thiếu|kém|cách|còn|thua|hơn|chỉ)\s+(?:[^\W\d_]+\s+)?\d+(?:[.,]\d+)?\s*(?:điểm|đ)\s+(?:nữa|là|để|so|thì)\b")
NOI_CHAM = _mau(rf"\bđiểm\b(?!{KHAC_DIEM})|\bchấm\b|\btiêu chí\b")
SO_THU_TU = _mau(r"\b(?:tiêu chí|mục|phần|phiên bản|bản|trang|slide|bước|vòng|ngày|tháng|năm|quý|câu|bảng|giai đoạn|đợt|lần|khoản|điều|số|hạn|tệp|hình|chương)\s+$")
DIEM_CHU = _mau(rf"\b(?:mươi|mười|trăm)(?:\s+[^\W\d_]+)?\s+điểm\b(?!{KHAC_DIEM})|\b(?:hai|ba|bốn|năm|sáu|bảy|tám|chín) (?:mốt|lăm|rưỡi|hai|ba|bốn|sáu|bảy|tám|chín) điểm\b(?!{KHAC_DIEM}|\s*(?:sau|này|dưới|nêu|còn|chưa|chính)\b)|\bđiểm (?:số|tổng|trung bình|gộp)\b|\b(?:scored|ranked)\b")
NGUONG = _mau(rf"\b(?:mức|ngưỡng|điểm)\s+(?:được\s+)?(?:chọn|đỗ|đậu|sàn|chuẩn)\b[^.\d]{{0,15}}\d+(?:[.,]\d+)?(?!\d|{DON_VI})")
HANG = _mau(r"\b(?:thứ|xếp) hạng\b|\bhạng\s*(?:\d|(?:nhất|nhì|ba|tư|năm|đầu|cuối|chót)\b)|\b(?:top|tốp)\s*(?:\d+|(?:đầu|cuối|giữa|trên|dưới)\b)|\b(?:đứng|xếp|vị trí)\s+(?:ở\s+)?(?:vị trí\s+)?(?:thứ|số)\s*(?:\d|(?:nhất|nhì|hai|ba|tư|bốn|năm|sáu|bảy|tám|chín|mười)\b)"
            r"|\bthứ\s*\d+\s+(?:trong|trên|của)\s+(?:\d|(?:vòng|bảng|số|tổng|danh sách|các đội)\b)|(?<!người )\b(?:đứng|xếp)\s+(?:đầu|cuối|chót|nhất|nhì|trên|dưới|sau|trước)\s*(?:$|[.,;!\n]|(?:bảng|vòng|danh sách|lượt|các đội|nhiều đội|\d+ đội)\b)"
            r"|\b(?:xếp|đứng|hạng|vị trí)\s+(?:[^\W\d_]+\s+){0,2}\d+\s*(?:/|trên|trong(?: số)?)\s*\d+(?:\s*(?:hồ sơ|đội|nhóm)\b|(?!\s*[^\W\d_]|\d|[/.,]\d))"
            r"|\b(?:nhóm|nửa)\s+(?:giữa|trên|dưới|đầu|cuối|chót)\s*(?:$|[.,;!\n]|(?:của |trong )?(?:bảng|danh sách|vòng này|các đội|các hồ sơ)\b)")
# So với đội khác, dù không nêu tên.
_MAY = r"(?:\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|nhiều|vài|một số|phần lớn|đa số|hầu hết|các|những|mọi)"
SO_DOI = _mau(rf"\b{_MAY}\s+(?:hồ sơ|đội)\b(?:\s+[^\W\d_]+){{0,7}}?\s+hơn\b(?:\s+(?:hồ sơ của đội|đội|hồ sơ này))?|\b(?:hơn|kém|thua|sau|trước|dưới|trên)\s+{_MAY}\s+(?:hồ sơ|đội)\b")
HUA = _mau(r"sẽ được (?:chọn|giải ngân|cấp|nhận tiền)|chắc chắn (?:được|đạt|sẽ)|(?:cam kết|bảo đảm|đảm bảo) (?:chọn|giải ngân|cấp|sẽ)")
MOT_GK = _mau(r"\b\d+\s*(?:/|trên)\s*\d+\s+(?:vị )?giám khảo|\b(?:đa số|phần lớn|hầu hết|nhiều|vài|một số|bốn|năm|sáu|bảy|\d+) (?:vị )?giám khảo|(?:\b(?:một|hai|ba|có|vị|số|thứ) )?\bgiám khảo (?:số |thứ )?(?:\d|[A-Z]\b)|\b(?:một|hai|ba|có) (?:vị )?giám khảo"
              rf"|\b(?:\d+\s*(?:/|trên)\s*\d+|{_MAY[3:-1]}|có)\s+(?:thành viên|người|vị|thầy cô|chuyên gia)\s+(?:(?:của|trong|ở)\s+)?(?:hội đồng|ban giám khảo|chấm)\b")
# Câu đang nói về lớp học và sản phẩm thì "điểm", "hạng" có thể là của học sinh.
NOI_DUNG = _mau(r"\b(?:học sinh|sinh viên|học trò|trẻ|lớp|môn|bài kiểm tra|bài thi|bài tập|câu hỏi|người dùng|người học|trò chơi|giáo viên|phụ huynh)\b")
DOI_CO = _mau(r"\b(?:đội|hồ sơ|các bạn)\s+(?:[^\W\d_]+\s+){0,2}(?:được|đạt|có)\s+$")
DOI_NAY = _mau(r"\b(?:đội|hồ sơ|các bạn)(?:\s+[^\W\d_]+){0,3}\s*$")
DANH_TU = _mau(r"\b(?:cột|hàng|dòng|ô|mục|phần|trang|slide|câu|buổi|ngày|tuần|tháng|lần|đợt|bước|giai đoạn|khoản|bảng|hình|tiết|bài)\s+$")
DONG_SO = re.compile(r"^\W*[^\d\n]{2,80}?\s*[:=–-]\s*(\d+(?:[.,]\d+)?)\s*(?:đ|điểm)?\s*\.?$", re.M | re.I)
# Chưa đủ chắc để chặn. Người duyệt phải đọc lại từng câu này và xác nhận.
NGHI = _mau(r"\bgiám khảo\b|\b(?:người|ban) chấm\b|\bnhóm được chọn\b|\b(?:hồ sơ|đội)\s+(?:khác|còn lại|dẫn đầu|được chọn|trúng tuyển|mạnh nhất|tốt nhất|yếu nhất)\b|\bmặt bằng (?:chung|vòng|hồ sơ|các)\b|\bsuýt\b|\bsát nút\b|\bgần được chọn\b|\b(?:mức|ngưỡng) (?:được )?(?:chọn|đỗ|đậu)\b"
            r"|\bđiểm (?:chuẩn|sàn)\b|\bthứ bậc\b|\bxếp loại\b|\bso với (?:các|những|nhiều) (?:đội|hồ sơ)\b|\b(?:tốt|cao|thấp|yếu|kém|mạnh) nhất (?:vòng|trong (?:vòng|số)|các (?:đội|hồ sơ))\b|\b(?:giữa|cuối|đầu|đáy) (?:bảng|danh sách)(?!\s*(?:kinh phí|chi|tính|số liệu|dữ liệu|này))\b"
            r"|\b(?:nhóm|nửa) (?:trên|dưới|giữa|cuối)\b(?!\s*(?:của\s+)?(?:năm|tháng|quý|kỳ|học kỳ|buổi|tiết|giờ|trang|slide|video|bài))|\b(?:nằm|ở)\s+(?:[^\W\d_]+\s+){0,2}\d+/\d+\s*(?:hồ sơ|đội)\b|\b(?:judges?|ranking|out of)\b")


def _so(s):
    """'71,33' là 71.33 còn '39.000' là 39000."""
    return float(s.replace(".", "") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s) else re.sub(r"[.,]", ".", s, count=1) if re.fullmatch(r"\d+[.,]\d+", s) else re.sub(r"\D", "", s))


def _tron(ds):
    """71.33 trong thư có thể viết là 71 hay 71,3."""
    return {y for d in ds for y in (d, float(int(d)), float(round(d)), round(d, 1))}


def _diem(chu, tong, phu, tieu_chi=()):
    """Chỗ nói về điểm của đội: (chắc chắn, còn ngờ). tong, phu: điểm tổng và điểm từng tiêu chí đã có trong sổ, để bắt cả số tròn như 77."""
    chac, ngo, tron = [], [], _tron(tong)
    biet = {*tong, *phu, *(round(d, 1) for d in phu)}
    ten_tc = [t for t in map(gon, tieu_chi) if len(t) > 3]
    # Bảng điểm viết thành từng dòng "tên tiêu chí: số".
    dong = [m for m in DONG_SO.finditer(chu) if _so(m[1]) in biet | tron]
    (chac if len(dong) > 1 else ngo).extend(" ".join(m[0].split()) for m in dong)
    for cau in CAU.split(chu):
        ngoai = bool(NOI_DUNG.search(cau))
        them = lambda s, nhe=False: (ngo if nhe else chac).append(" ".join(s.split()))  # noqa: E731
        for m in KHUNG.finditer(cau):
            n, khung, sau = _so(m[1]), int(m[2]), cau[m.end():]
            if n > khung or SAU_DON_VI.match(sau) or SO_THU_TU.search(cau[:m.start()]):
                continue
            le, nho = n != int(n), khung in (5, 10, 50)
            if n in tron or le and not ngoai or not nho and HET_Y.match(sau) and not ngoai:
                them(m[0])
            elif not nho or le or SAT_TONG.search(cau[:m.start()]) or NOI_CHAM.search(cau):
                them(m[0], True)
        for m in DIEM_CHU.finditer(cau):
            them(m[0], ngoai and not DOI_CO.search(cau[:m.start()]))
        for m in [*NGUONG.finditer(cau), *THIEU_DIEM.finditer(cau)]:
            them(m[0], ngoai)
        for m in SO.finditer(cau):
            truoc, sau, n = cau[:m.start()], cau[m.end():], _so(m[0])
            lon = n >= 10 or n != int(n)
            if d := SAU_DIEM.match(sau):
                if n in tron and n >= 10:
                    them(m[0] + d[0])
                elif lon:
                    them(m[0] + d[0], ngoai or not HET_Y.match(sau[d.end():]))
                elif not LIET_KE.match(sau) and (SAT_DIEM.search(truoc) or n in biet and NOI_CHAM.search(truoc)):
                    them(m[0] + d[0], ngoai)
            elif d := SAU_D.match(sau):
                if n <= 100:
                    them(m[0] + d[0], not (n in tron or SAT_TONG.search(truoc) and not ngoai))
            elif SAU_DON_VI.match(sau) or SO_THU_TU.search(truoc):
                if n in tron and sau.lstrip()[:1] == "%" and re.search(r"(?:đội|hồ sơ)\s+(?:[^\W\d_]+\s+){0,2}(?:được|đạt)\s+$", truoc, re.I):
                    them(m[0] + "%", True)
            elif any(re.search(rf"(?<!\w){re.escape(t)}\W{{1,6}}(?:(?:la|duoc|dat|co)\W+)?$", gon(truoc) + " ") for t in ten_tc) and n in biet:
                them(m[0])
            elif lon and TRUOC_DIEM.search(truoc):
                them(m[0], ngoai and n not in biet)
            elif n in biet and (NOI_CHAM.search(truoc) or n in tong and SAT_DIEM.search(truoc)):
                them(m[0], ngoai and n not in tong)
            elif n in tron and n >= 10:
                them(m[0], not SAT_TONG.search(truoc) or ngoai)
            elif n != int(n) and n in biet:
                them(m[0], round(n, 1) == n)
    return chac, ngo


def _chep(ly_do, chu):
    """Đoạn dài nhất từ 6 chữ liền trở lên của lý do nội bộ có trong thư (lý do ngắn hơn thì phải trùng cả câu, từ 4 chữ). Không có thì trả chuỗi rỗng."""
    goc, kin = re.findall(r"\w+", ly_do or ""), " ".join(["", *re.findall(r"\w+", gon(chu)), ""])
    co_doan = lambda i, j: f" {gon(' '.join(goc[i:j]))} " in kin  # noqa: E731
    ngan, dai = min(len(goc), 6), []
    for i in range(len(goc) - ngan + 1 if ngan >= 4 else 0):
        j = i + ngan
        while j <= len(goc) and co_doan(i, j):
            dai, j = max(dai, goc[i:j], key=len), j + 1
    return " ".join(dai)


def _hang(chu):
    """Chỗ nói về thứ hạng và so với đội khác: (chắc chắn, còn ngờ)."""
    chac, ngo = [], []
    for cau in CAU.split(chu):
        ngoai = bool(NOI_DUNG.search(cau))
        for m in HANG.finditer(cau):
            truoc = cau[:m.start()]
            if gon(m[0]).startswith("thu") and DANH_TU.search(truoc):
                continue
            (ngo if ngoai and not DOI_NAY.search(truoc) else chac).append(m[0].strip())
        chac += [m[0].strip() for m in SO_DOI.finditer(cau)]
    return chac, ngo


def cac_cau(chu):
    """Từng câu của thư, bỏ dấu đầu dòng. Số thứ tự đứng riêng được gộp vào câu sau nó."""
    ra, cho = [], ""
    for d in unicodedata.normalize("NFC", chu).split("\n"):
        for c in re.split(r"(?<=[!?;])|(?<=\.)(?=\s)", re.sub(r"^\s*[-*•–]\s+", "", d)):
            c = " ".join(f"{cho} {c}".split())
            cho = c if re.fullmatch(r"\d{1,2}[.)]", c) else ""
            if not cho and re.search(r"\w", c):
                ra.append(c)
        if cho:
            ra.append(cho)
            cho = ""
    return ra


def ngoai_mau(chu, mau):
    """Các câu của thư không có trong mau (các câu máy tự soạn theo mẫu). Đánh lại số thứ tự thì vẫn là câu đó."""
    bo_so = lambda c: re.sub(r"^(?:\d|1\d|20)[.)] ", "", c)  # noqa: E731
    co = {bo_so(c) for c in cac_cau(mau)}
    return [c for c in dict.fromkeys(cac_cau(chu)) if bo_so(c) not in co]


def _chuoi(s):
    return " ".join(["", *re.findall(r"\w+", gon(s)), ""])


GOI_DOI = r"(?:đội|hồ sơ|dự án|nhóm|sản phẩm|bài)\s+(?:của\s+)?[\"“'‘]?\s*$"
GOI_NGUOI = r"(?:thầy|cô|ông|bà|anh|chị|ts|pgs|gs|ths|tiến sĩ|thạc sĩ|giáo sư|giám khảo|mr|ms|mrs|dr|prof)\.?\s+$"


def _nhac(ten, cau):
    """Chỗ trong câu nhắc tới một tên riêng: [(chữ đã viết, số chữ viết hoa không tính chữ đầu câu, có chữ gọi đội đứng trước, có chữ gọi người đứng trước)]."""
    ra, tu = [], ten.split()
    if len(tu) == 1 and not HAN.search(ten):   # tên một chữ mà bỏ dấu thì trùng chữ thường ("An" với "ăn"), nên chỉ so khi viết đúng dấu
        chu = [m[0] for m in re.finditer(rf"(?<!\w){re.escape(unicodedata.normalize('NFC', ten))}(?!\w)", cau, re.I)]
    else:
        chu = [x for x in cho_nhac(ten, cau) if any(map(_dau, tu)) or not any(map(_dau, x.split())) or all(w[:1].isupper() for w in x.split())]   # "Trân trọng" không phải là "Tran Trong"
    vt = 0
    for x in chu:
        m = re.compile(r"\s+".join(map(re.escape, x.split()))).search(cau, vt)
        if m:
            vt, truoc = m.end(), cau[:m.start()]
            hoa = [bool(w := re.search(r"[^\W_]", k)) and w[0].isupper() for k in x.split()]
            ra.append((x, sum(hoa) - (hoa[0] and not re.search(r"\w", truoc)), bool(re.search(GOI_DOI, truoc, re.I)), bool(re.search(GOI_NGUOI, truoc, re.I))))
    return ra


def _doi_khac(cau, ds, chung, cua_minh, cu):
    """(chắc chắn, còn ngờ) của một câu với tên, email và mã của các hồ sơ khác. Tên trùng chữ thường hay trùng chữ trong hồ sơ của chính đội thì chưa chắc là nói về đội khác."""
    chac, ngo = [], []
    for t in ds:
        if len(t) < 2:
            continue
        la_ma, thuong = bool(re.fullmatch(r"\S*[\d_-]\S*", t)) and not t.isdigit(), _chuoi(t) in chung
        for x, hoa, goi, _ in _nhac(t, cau):
            rieng = "@" in t or la_ma or " " in t.strip() and hoa > 1
            if rieng and not thuong and t not in cu and _chuoi(t) not in cua_minh:
                chac.append(t)
            elif goi or not thuong and ("@" in t or la_ma or " " in t.strip() or hoa and x == t or HAN.search(t)):
                ngo.append(x)
    return chac, ngo


def _giam_khao(cau, ds, chung):
    """(chắc chắn, còn ngờ) của một câu với tên giám khảo. Ô tên có thể ghi kèm đơn vị, chức vụ, nên chỉ chắc khi cả ô là đúng một tên người hoặc câu chép nguyên cả ô."""
    chac, ngo = [], []
    for t in ds:
        if len(t) < 2:
            continue
        thuong, mot = _chuoi(t) in chung, len(t.split()) == 1
        for x, hoa, _, goi in _nhac(t, cau):
            if not mot and not thuong and (hoa or len(t.split()) > 2):
                chac.append(t)
            elif goi or not mot and not thuong:
                ngo.append(x)
        if re.search(r"\d", t) or t in chac:
            continue
        if (n := tim_nguoi(t, cau)) and _chuoi(n[1]) not in chung:
            (chac if n[0] == 2 and cac_ten(t)[1] else ngo).append(t if n[0] == 2 and cac_ten(t)[1] else n[1])
        # Gọi bằng tên riêng: "thầy Nam cho rằng", "thầy Minh Đức muốn".
        goi = {c[-1][0] for c in cac_ten(t)[0]}
        ngo += [m[0] for m in re.finditer(GOI_NGUOI[:-1] + r"((?:[^\W\d_]+\s+)?)([^\W\d_]+)", cau, re.I) if gon(m[2]) in goi or gon(m[1]) in goi]
    return chac, ngo


def xet(chu, ten_giam_khao, chuyen_doi_khac, diem, diem_tieu_chi=(), noi_bo=(), cua_doi=(), tieu_chi=(), chung="", cua_minh="", cu=()):
    """(không được có trong thư, {câu người duyệt phải đọc lại: vì sao}). Người viết không dấu, viết hoa hay thừa dấu cách vẫn bắt được.

    ten_giam_khao, chuyen_doi_khac: các chuỗi cấm. diem, diem_tieu_chi: các điểm đã có trong sổ. noi_bo: các lý do chỉ lưu nội bộ. tieu_chi: tên các tiêu chí chấm.
    cua_doi: tên, mã, email của chính đội nhận thư; phần này không tính là chuyện của đội khác dù trùng chữ.
    chung, cua_minh: chữ trong bộ luật và thư mẫu, chữ trong hồ sơ của đội nhận thư. cu: các chuỗi của đội khác chỉ còn ở bản cũ.
    Lời viết tự do thì không mẫu nào bắt hết. Hàm này chỉ nói chỗ nào đáng ngờ; câu nào ngoài thư mẫu cũng phải có người đọc lại (so_bao._soat_het).
    """
    chu, chung, cua_minh = unicodedata.normalize("NFC", chu), _chuoi(chung), _chuoi(cua_minh)
    rieng = chu
    for x in sorted(cua_doi, key=len, reverse=True):
        if len(x) > 1 and _chuoi(x) not in chung:   # đội tên "Đội" thì không xóa hết chữ "đội" trong thư
            rieng = re.sub(rf"(?<!\w){re.escape(unicodedata.normalize('NFC', x))}(?!\w)", "…", rieng, flags=re.I)
    ra, ngo = [], []
    for c in cac_cau(chu):
        chac, x = _giam_khao(c, ten_giam_khao, chung)
        ra += [f"có tên giám khảo “{t}”" for t in chac]
        ngo += [(k, f"“{k}” có thể là một giám khảo.") for k in x]
    for c in cac_cau(rieng):
        chac, x = _doi_khac(c, chuyen_doi_khac, chung, cua_minh, cu)
        ra += [f"có thông tin của đội khác “{t}”" for t in chac]
        ngo += [(k, f"“{k}” trùng với một hồ sơ khác.") for k in x]
    ra += [f"nói về từng giám khảo “{m[0].strip()}”" for m in MOT_GK.finditer(chu)]
    (d_chac, d_ngo), (h_chac, h_ngo) = _diem(rieng, set(diem), set(diem_tieu_chi), tieu_chi), _hang(rieng)
    ra += [f"có điểm hoặc thứ hạng “{x}”" for x in [*d_chac, *h_chac]]
    ra += [f"có điểm “{x}”" for d in diem if d != int(d) for x in (f"{d:g}", f"{d:g}".replace(".", ",")) if re.search(rf"(?<!\w){re.escape(x)}(?!\w)", chu)]
    ra += [f"chép lý do nội bộ “{x}”" for ly_do in noi_bo if (x := _chep(ly_do, chu))]
    hua = [(m, bool(NOI_DUNG.search(chu[max(0, m.start() - 40):m.start()])) or gon(m[0]).endswith(" se")) for m in HUA.finditer(chu)]
    ra += [f"hứa kết quả “{m[0]}”" for m, nhe in hua if not nhe]
    ngo += [*((x, f"“{x}” có thể là điểm.") for x in d_ngo), *((x, f"“{x}” có thể nói về thứ hạng, đội khác hoặc ý giám khảo.") for x in [*h_ngo, *(m[0].strip() for m in NGHI.finditer(rieng))]),
            *((m[0], f"“{m[0]}” nghe như hứa kết quả.") for m, nhe in hua if nhe)]
    nghi, goc, che = {}, cac_cau(chu), cac_cau(rieng)
    for i, c in enumerate(goc):
        if vs := list(dict.fromkeys(ly for x, ly in ngo if " ".join(x.split()) in (che[i] if len(che) == len(goc) else c) or " ".join(x.split()) in c)):
            nghi[c] = " ".join(vs)
    return list(dict.fromkeys(ra)), nghi


def soat(*a, **k):
    """Những thứ không được có trong thư. Rỗng là không có gì phải chặn, các câu đáng ngờ xem ở xet()."""
    return xet(*a, **k)[0]
