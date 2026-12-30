"""Nhánh 6, phần chữ: soạn thư nháp theo mẫu và soát thư. Không gửi.

Tệp này không gọi AI. Phần giữa thư có thể là lời AI viết lại (branches/ai/write_drafts.py); câu báo kết quả, hạn trả lời và lời chào luôn theo mẫu.

Thư chỉ dùng phần hội đồng viết cho đội và những điểm người xem đã xác nhận. Lý do nội bộ, điểm và tên giám khảo không vào thư.
"""
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import translate_text as dich  # noqa: E402
from conflict_check import HAN, _dau, cac_ten, cho_nhac, gon, tim_nguoi  # noqa: E402

KET_QUA = {"duoc_chon": "Được chọn", "khong_duoc_chon": "Không được chọn", "khong_dat": "Không đạt điều kiện", "qua_han": "Quá hạn nộp"}
MO = {"vi": {
    "duoc_chon": "Chúng tôi vui mừng báo hồ sơ {ma} của đội đã được chọn trong {ct}.",
    "khong_duoc_chon": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hội đồng đã xem xét và chưa chọn hồ sơ của đội ở vòng này.",
    "khong_dat": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hồ sơ của đội chưa đạt điều kiện tham gia nên không vào vòng chấm.",
    "qua_han": "Cảm ơn đội đã gửi hồ sơ {ma} tới {ct}. Hồ sơ của đội được ghi nhận là nộp quá hạn nên không vào vòng chấm."},
    "en": {
    "duoc_chon": "We are pleased to let you know that application {ma} has been selected in {ct}.",
    "khong_duoc_chon": "Thank you for submitting application {ma} to {ct}. The panel has reviewed it and has not selected it in this round.",
    "khong_dat": "Thank you for submitting application {ma} to {ct}. The application does not meet the entry requirements, so it did not go on to scoring.",
    "qua_han": "Thank you for submitting application {ma} to {ct}. The application was recorded as received after the deadline, so it did not go on to scoring."},
    "zh": {
    "duoc_chon": "我們很高興通知你們，申請 {ma} 已在 {ct} 中獲選。",
    "khong_duoc_chon": "感謝你們向 {ct} 提交申請 {ma}。評審委員會已審閱你們的申請，本輪未有選取。",
    "khong_dat": "感謝你們向 {ct} 提交申請 {ma}。由於申請未符合參加條件，因此沒有進入評分階段。",
    "qua_han": "感謝你們向 {ct} 提交申請 {ma}。由於申請記錄為逾期提交，因此沒有進入評分階段。"}}
TIEU_DE = {"vi": "{ct}: kết quả hồ sơ {ma}", "en": "{ct}: result of application {ma}", "zh": "{ct}：申請 {ma} 的結果"}   # tiêu đề không nói đậu hay trượt
LOI_THU = {
    "vi": {"chao": "Kính gửi đội {ten},", "phan_hoi": "Phản hồi của hội đồng:", "lam_ro": "Trước khi chốt kế hoạch, nhờ đội làm rõ:", "xac_nhan": "Nhờ đội trả lời thư này để xác nhận tham gia, hạn {han}.",
           "chi_bao": "Thư này chỉ báo kết quả xét chọn. Cột mốc và lịch giải ngân sẽ được trao đổi riêng.", "hoi_lai": "Nếu cần hỏi lại, đội trả lời thư này trước ngày {han}.", "ket": "Trân trọng,\nBan tổ chức"},
    "en": {"chao": "Dear {ten} team,", "phan_hoi": "Feedback from the panel:", "lam_ro": "Before the plan is finalised, please clarify:", "xac_nhan": "Please reply to this letter by {han} to confirm that you are taking part.",
           "chi_bao": "This letter only gives the selection result. Milestones and the payment schedule will be discussed separately.", "hoi_lai": "If you have any questions, please reply to this letter before {han}.", "ket": "Yours sincerely,\nThe organisers"},
    "zh": {"chao": "致 {ten} 團隊：", "phan_hoi": "評審委員會的意見：", "lam_ro": "在落實計劃之前，請說明以下各點：", "xac_nhan": "請於 {han}或之前回覆本函，確認參加。",
           "chi_bao": "本函只通知甄選結果。里程碑和撥款時間表將另行商議。", "hoi_lai": "如有查詢，請於 {han}之前回覆本函。", "ket": "主辦機構謹啟"}}


def soan(ket_qua, ma, ten, chuong_trinh, phan_hoi, lam_ro, han, tieng="vi"):
    """phan_hoi: lời hội đồng viết cho đội, có thể trống. lam_ro: các điểm người xem đã xác nhận, đã ở đúng thứ tiếng của thư. han: ngày đội cần trả lời."""
    k, han = LOI_THU[tieng], dich.ngay(han, tieng)
    doan = [k["chao"].format(ten=ten), MO[tieng][ket_qua].format(ma=ma, ct=chuong_trinh)]
    if phan_hoi:
        doan.append(k["phan_hoi"] + "\n" + phan_hoi)
    if ket_qua == "duoc_chon":
        doan.append(k["xac_nhan"].format(han=han))
        if lam_ro:
            doan.append(k["lam_ro"] + "\n" + "\n".join(f"- {x}" for x in lam_ro))
        doan.append(k["chi_bao"])
    else:
        doan.append(k["hoi_lai"].format(han=han))
    return "\n\n".join([*doan, k["ket"]])


def _mau(s):
    """Chữ có dấu trong mẫu khớp cả khi người viết gõ không dấu; "dùng thử" vẫn không bị nhầm thành "đứng thứ"."""
    return re.compile(re.sub(r"\\.|[^\W\d_]+", lambda m: m[0] if m[0].isascii() else f"(?:{m[0]}|{gon(m[0])})", s), re.I)


# "điểm" không phải lúc nào cũng là điểm chấm: "11 điểm trường", "tăng 9 điểm phần trăm".
KHAC_DIEM = r"\s*(?:trường|thử|dùng|bán|cần|đến|mạnh|yếu|phần trăm|lấy|mẫu|khảo sát|triển khai|chung|mới|giao|phát|đón|dừng|truy cập|tiếp nhận)\b"
DON_VI = r"\s*(?:%|phần trăm|học sinh|sinh viên|giáo viên|thành viên|người|em|bạn|thầy|cô|phụ huynh|lớp|trường|nhóm|đội|hồ sơ|phiếu|câu|bài|tiết|buổi|giờ|phút|ngày|tuần|tháng|năm|lượt|mẫu|máy|thiết bị|hộ|xã|huyện|tỉnh|quận|phòng|khoản|mục|trang|slide|địa|đồng|nghìn|ngàn|triệu|tỷ|tỉ|k|đô|vnd|hkd|usd)(?!\w)"
CAU = re.compile(r"[!?;\n。！？；]+|\.(?!\d)")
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


# Cùng những điều cấm ấy trong tiếng Anh và tiếng Trung. Chạy với mọi thư, vì người viết có thể trộn tiếng.
_i = lambda s: re.compile(s, re.I)  # noqa: E731
_NHIEU = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|some|several|most|many|all|a few|a|another|half|\d+)"
_GK_EN = r"(?:judges?|jurors?|panell?ists?|assessors?|examiners?|panel members?|members? of the (?:panel|jury))"
_DOI_EN = r"(?:teams?|applications?|applicants?|entries|entrants?|submissions?)"
_SO_HAN = r"(?:\d+|[一二兩两三四五六七八九十百]+)"
_DOI_HAN = r"(?:團隊|团队|隊伍|队伍|申請|申请|參賽者|参赛者|參賽隊|作品)"
_GK_HAN = r"(?:評審委員|评审委员|評審|评审|評判|評委|评委|裁判)(?!委員會|委员会|會|会|團|团)"
DIEM_KHAC = _i(r"\b(?:scored?|scoring|marks?|marked|graded?|rated?)\b(?:\s+[a-z]+){0,4}\s*[:=]?\s*\d+(?:\.\d+)?(?!\d|\s*(?:%|percent|students?|users?|teams?|schools?|classes|weeks?|months?|days?|minutes?))|(?<![\w.,/])\d+(?:\.\d+)?\s*(?:points?|marks?)\b(?!\s+(?:below|above|to|that|of)\s+(?:clarify|correct))"
               rf"|(?:總分|总分|平均分|得分|評分|评分|分數|分数|合格線|及格線|及格线)[^。\n\d]{{0,12}}\d|(?<![\w.,/])\d+(?:\.\d+)?\s*分(?!鐘|钟|析|之|類|类|別|别|享|行|店|校|支|配|工|組|组|階|阶|期|段|部|佈|布)")
HANG_KHAC = _i(rf"\brank(?:ed|ing|ings|s)?\b|\b(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|last)\s+(?:place|position|overall)\b|\b\d+(?:st|nd|rd|th)\s+(?:out\s+)?of\b|\b(?:top|bottom)\s+(?:\d+|three|five|ten|half|quarter|third)\b|\bplaced?\s+\d|\b(?:ahead|behind)\s+(?:of\s+)?(?:{_NHIEU}|the)\s+(?:other\s+)?{_DOI_EN}\b"
               rf"|\b(?:higher|lower|better|worse|stronger|weaker)\s+than\s+(?:[a-z]+\s+){{0,3}}{_DOI_EN}\b|\b{_DOI_EN}\s+(?:scored|ranked|performed|did)\s+(?:higher|lower|better|worse)\b|\b(?:runner-?up|shortlist(?:ed)? above)\b"
               rf"|排名|排行|名次|第\s*{_SO_HAN}\s*名|(?:前|後|后|首|末|頭)\s*{_SO_HAN}\s*名|倒數|倒数|末位|(?:比|較|较|優於|优于|高於|高于|低於|低于|落後|落后)[^。\n]{{0,6}}{_DOI_HAN}")
GK_KHAC = _i(rf"\b{_NHIEU}\s+(?:of\s+(?:the|our)\s+)?(?:[a-z]+\s+)?{_GK_EN}\b|\bjudge\s+(?:no\.?\s*)?(?:\d|[A-Z]\b)|(?:{_SO_HAN}|多|幾|几|某|有|部分|大部分|大多數|半數)\s*(?:位|名|個|个)?\s*{_GK_HAN}")
HUA_KHAC = _i(r"\b(?:will|shall)\s+(?:[a-z]+\s+)?(?:be\s+(?:selected|chosen|funded|awarded|paid|accepted)|(?:receive|get)\s+(?:the\s+|your\s+)?(?:funding|funds|grant|money|award|payment))\b|\b(?:we\s+)?(?:guarantee|promise)\b|\b(?:certain|sure|guaranteed)\s+to\s+(?:be|win|receive)\b"
              r"|(?:保證|保证|承諾|承诺|確保|确保)[^。\n]{0,8}(?:獲選|获选|入選|入选|撥款|拨款|資助|资助)|(?:必定|一定|肯定)(?:會|会)?(?:獲|获|入選|入选|得到)|(?:將|将)(?:會|会)?(?:獲得?|获得?)(?:撥款|拨款|資助|资助|選|选)")
NGHI_KHAC = _i(rf"\b{_GK_EN}\b|\b(?:other|another|the remaining|the winning|the strongest|the weakest)\s+{_DOI_EN}\b|\b(?:scores?|marks|cut-?off|pass mark|threshold)\b|\bcompared\s+(?:with|to)\b|\b(?:nearly|almost|narrowly)\b"
               rf"|{_GK_HAN}|(?:其他|其它|別的|别的|獲選的|获选的)\s*{_DOI_HAN}|總分|总分|得分|評分|评分|分數|分数|差一點|差一点|險些")
NOI_DUNG_KHAC = _i(r"\b(?:students?|pupils?|learners?|classes|classroom|quiz(?:zes)?|exams?|tests?|homework|lessons?|users?|teachers?|parents?|essays?)\b|學生|学生|班|測驗|测验|考試|考试|功課|作業|作业|課|课|老師|老师|家長|家长|用戶|用户")


def _khac(chu):
    """Điểm, thứ hạng, giám khảo và lời hứa viết bằng tiếng Anh hay tiếng Trung: (chắc chắn, còn ngờ), mỗi phần là [(loại, chữ)]."""
    chac, ngo = [], []
    for cau in CAU.split(chu):
        ngoai = bool(NOI_DUNG_KHAC.search(cau))
        for loai, mau in (("diem", DIEM_KHAC), ("diem", HANG_KHAC), ("gk", GK_KHAC), ("hua", HUA_KHAC)):
            (ngo if ngoai and loai != "gk" else chac).extend((loai, " ".join(m[0].split())) for m in mau.finditer(cau))
        ngo += [("nghi", " ".join(m[0].split())) for m in NGHI_KHAC.finditer(cau)]
    return chac, ngo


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
    """Từng câu của thư, bỏ dấu đầu dòng. Số thứ tự đứng riêng được gộp vào câu sau nó. Tên tệp và tên trang tính như "1. Dự toán" không bị cắt đôi."""
    ra, cho, giu = [], "", []
    for d in dich.che_cho(unicodedata.normalize("NFC", chu), giu).split("\n"):
        for c in re.split(r"(?<=[!?;。！？；])|(?<=\.)(?=\s)", re.sub(r"^\s*[-*•–]\s+", "", d)):
            c = " ".join(f"{cho} {dich.mo_cho(c, giu)}".split())
            cho = c if re.fullmatch(r"\d{1,2}[.)]", c) else ""
            if not cho and re.search(r"\w", c):
                ra.append(c)
        if cho:
            ra.append(cho)
            cho = ""
    return ra


CO_NGAY = re.compile(r"\d{1,2}/\d{1,2}/\d{4}|\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}|\d{4} 年 ?\d{1,2} 月 ?\d{1,2} 日")


def cau_chinh(goc):
    """Các câu của thư máy soạn mà thiếu thì đội không biết kết quả hoặc hạn trả lời."""
    bao = [re.escape(m).replace(r"\{ma\}", ".+").replace(r"\{ct\}", ".+") for t in MO.values() for m in t.values()]
    doan = "\n".join(d for d in goc.split("\n") if not re.match(r"\s*(?:-|\d+\.) ", d))
    ket_qua = [c for d in doan.split("\n") if any(re.fullmatch(m, d) for m in bao) for c in cac_cau(d)[-1:]]
    return [*ket_qua, *(c for c in cac_cau(doan) if CO_NGAY.search(c) and c not in ket_qua)]


def _bo_so(c):
    return re.sub(r"^(?:\d|1\d|20)[.)] ", "", c)


def ngoai_mau(chu, mau):
    """Các câu của thư không có trong mau (các câu máy tự soạn theo mẫu). Đánh lại số thứ tự thì vẫn là câu đó."""
    co = {_bo_so(c) for c in cac_cau(mau)}
    return [c for c in dict.fromkeys(cac_cau(chu)) if _bo_so(c) not in co]


def bi_xoa(goc, chu, mau, tieng="vi"):
    """Những gì thư máy soạn có mà bản sắp duyệt không còn: câu báo kết quả, câu có hạn trả lời, từng mục liệt kê (số lệch, phần thiếu) và lời của hội đồng hay người xem.

    Người duyệt được bỏ, nhưng phải thấy mình đang bỏ gì. Mỗi dòng của thư gộp thành một mục để hỏi một lần. Câu chỉ bị sửa thì đã hỏi ở phần câu ngoài mẫu.
    """
    chinh, ngoai, cu, co = cau_chinh(goc), set(ngoai_mau(goc, mau)), {_bo_so(c) for c in cac_cau(goc)}, {_bo_so(c) for c in cac_cau(chu)}
    dong = [[c] for c in chinh]
    for d in goc.split("\n"):
        muc = bool(re.match(r"\s*(?:[-*•–]|\d+[.)])\s", d))
        dong.append([c for c in cac_cau(d) if c not in chinh and (muc or c in ngoai)])
    mat = [[c for c in ds if _bo_so(c) not in co] for ds in dong]
    moi = [c for c in dict.fromkeys(cac_cau(chu)) if _bo_so(c) not in cu]
    for y in moi:   # mỗi câu mới chỉ thay cho một câu cũ, kẻo sửa mục 2 thì việc xóa mục 1 không ai thấy
        gan = max(((SequenceMatcher(None, _bo_so(x), _bo_so(y)).ratio(), i, x) for i, ds in enumerate(mat) for x in ds), default=(0, 0, ""))
        if gan[0] > 0.6:
            mat[gan[1]].remove(gan[2])
    # Lời tiếng Việt trong thư tiếng khác thì máy đã nhắc dịch. Người duyệt viết bản dịch vào thì đó là sửa, không phải xóa.
    dich_roi = moi and tieng != "vi"
    return list(dict.fromkeys(" ".join(ds) for ds in mat if ds and not (dich_roi and all(dich.con_viet(c) for c in ds))))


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
    (k_chac, k_ngo), ten = _khac(rieng), {"diem": "có điểm hoặc thứ hạng", "gk": "nói về từng giám khảo", "hua": "hứa kết quả"}
    ra += [f"{ten[loai]} “{x}”" for loai, x in k_chac]
    ngo += [(x, f"“{x}” có thể nói về thứ hạng, đội khác hoặc ý giám khảo.") for _, x in k_ngo]
    nghi, goc, che = {}, cac_cau(chu), cac_cau(rieng)
    for i, c in enumerate(goc):
        if vs := list(dict.fromkeys(ly for x, ly in ngo if " ".join(x.split()) in (che[i] if len(che) == len(goc) else c) or " ".join(x.split()) in c)):
            nghi[c] = " ".join(vs)
    return list(dict.fromkeys(ra)), nghi


def soat(*a, **k):
    """Những thứ không được có trong thư. Rỗng là không có gì phải chặn, các câu đáng ngờ xem ở xet()."""
    return xet(*a, **k)[0]
