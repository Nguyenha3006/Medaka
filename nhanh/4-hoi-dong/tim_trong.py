"""Tìm câu trả lời trong hồ sơ mà không gọi AI: mục đã có trong sổ trước, rồi tới các dòng chữ giống câu hỏi. Chỉ chép lời của hồ sơ, không viết câu mới."""
import math
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import duong_dan  # noqa: E402,F401
import phong  # noqa: E402
from lap_ban import TEN, Y_CHINH, _nhom  # noqa: E402

HAN = re.compile(r"[\u3400-\u9fff]")
# Câu hỏi có những chữ này thì hỏi về mục nào trong sổ. Ba thứ tiếng, vì giám khảo có thể hỏi khác tiếng với hồ sơ.
TU_KHOA = {
    "active_users": r"người dùng|đang dùng|sử dụng|bao nhiêu (?:người|học sinh)|active users?|weekly users?|users?|how many (?:people|pupils|students|users)|用戶|使用者|多少(?:人|學生)",
    "registered_users": r"đăng ký|registered|sign(?:ed)?[ -]?ups?|登記|註冊",
    "accuracy": r"chính xác|đúng bao nhiêu|accura\w+|準確",
    "so_thanh_vien": r"thành viên|trong đội|đội có mấy|members?|team size|how big is the team|成員|團隊",
    "monthly_revenue": r"doanh thu|revenue|income|收入",
    "annual_revenue": r"doanh thu|revenue|income|收入",
    "total_budget": r"kinh phí|ngân sách|chi phí|bao nhiêu tiền|budget|costs?|funding|預算|經費|費用",
    "budget": r"kinh phí|ngân sách|chi phí|budget|costs?|funding|預算|經費|費用",
    "partner_schools": r"(?<!thị )(?<!môi )trường|schools?|學校",
    "classrooms": r"lớp|class(?:es|rooms?)?|班",
    "pilot_weeks": r"thử nghiệm|đã thử|dùng thử|mấy tuần|bao nhiêu tuần|pilots?|trials?|tested|weeks?|試驗|試用",
    "price_per_month": r"giá (?:bán|mỗi|bao)|bán giá|thu tiền|prices?|pricing|charge|收費|價錢|定價",
    "launch_date": r"ra mắt|khi nào|bao giờ|launch\w*|when|推出|何時",
    "pain_points": r"vấn đề|khó khăn|nỗi đau|problems?|pain points?|問題|痛點",
    "technical_solution": r"cách làm|giải pháp|công nghệ|hoạt động (?:ra sao|thế nào|như thế nào)|solutions?|how does (?:it|this) work|technology|方案|技術",
    "expected_outcomes": r"kết quả|tác động|mong đợi|outcomes?|impact|成果|影響",
    "demo_video": r"video|demo|影片",
}
# Hỏi ý kiến, điểm, xếp hạng hay đội khác thì trợ lý không trả lời, có AI hay không cũng vậy.
XIN_NHAN_XET = (r"cho (?:\w+ ){0,3}(?:mấy|bao nhiêu) điểm|(?:điểm|chấm) (?:cao|thấp)|xứng đáng|(?:mấy|bao nhiêu) điểm (?:là|thì)|chấm (?:mấy|bao nhiêu)|nên (?:chấm|cho điểm|chọn|loại|duyệt|đầu tư|cấp)|có đáng|đáng (?:chọn|tiền|đầu tư|tin)|"
                r"(?:tốt|hay|giỏi|khá|mạnh|yếu|kém) hơn|xếp hạng|có (?:tốt|hay|ổn|khả thi) không|đội (?:nào|khác)|hồ sơ (?:nào|khác)|điểm (?:mạnh|yếu)|nhận xét|đánh giá (?:giúp|hộ|xem|thế nào)|"
                r"what score|(?:high|low|good|bad|full|top) (?:score|marks?|grade)|deserves?|should (?:this|the|that) (?:team|application|project|idea)|(?:points|marks) (?:should|would)|should (?:i|we|they) (?:score|give|pick|choose|select|reject|fund|approve|support)|(?:is|are) (?:it|this|they|the (?:team|project|idea|application)) (?:\w+ )?(?:good|bad|better|worth\w*|strong|weak|feasible)\b|"
                r"better than|other (?:teams?|applications?|projects?)|\brank\w*|\bstrengths?\b|\bweakness\w*|recommend\w*|your opinion|do you think|幾多分|多少分|應(?:該|否).{0,6}(?:給|選|評|撥)|好唔好|好不好|排名|其他(?:隊|團隊|申請)|優點|缺點|值得|你認為|高分|低分")
BO = set("""là có gì nào ai ở đâu bao nhiêu mấy không được cho của và với thì mà này đó kia các những một trong ngoài ra sao thế như khi vì tại hay hoặc đã đang sẽ rồi về từ đến tới để bằng theo dự án đội hồ sơ nhóm bạn họ
the a an is are was were do does did how what which who where when why this that these those of to in on at for with and or it its they their there any can could will would has have had be been team project application many much""".split())


def _bo_dau(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d")) if not unicodedata.combining(c))


def _co(mau, cau):
    """Người gõ tiếng Việt không dấu thì so bản không dấu; có dấu thì phải đúng dấu, để "giá" không thành "gia đình"."""
    cau = unicodedata.normalize("NFC", cau.lower())
    khong_dau = cau == _bo_dau(cau)
    return bool(re.search(rf"(?<!\w)(?:{_bo_dau(mau) if khong_dau else mau})(?!\w)" if not HAN.search(cau) else mau, cau))


def xin_nhan_xet(cau_hoi):
    return _co(XIN_NHAN_XET, cau_hoi)


def _tu(s):
    s = unicodedata.normalize("NFC", s.lower())
    han = "".join(HAN.findall(s))
    return [t for t in re.findall(r"[^\W_]+", HAN.sub(" ", s)) if t not in BO and len(t) > 1] + [han[i:i + 2] for i in range(len(han) - 1)]


def hai_ben(x):
    """Một chỗ lệch của phong.khac_nhau thành mục trả lời: mỗi bên ghi gì, ở đâu."""
    y = [{"chu": "", "loi": c, "nguon": b["nguon"]} for c, b in zip(x["loi"], x["ben"])] if len(x["loi"]) == len(x["ben"]) else [{"chu": "", "loi": x["loi"][0], "nguon": [n for b in x["ben"] for n in b["nguon"]]}]
    return {"truong": x["truong"], "ten": x["ten"], "khac": True, "y": y}


def trong_so(d, cau_hoi):
    """Các mục đã có trong sổ hợp với câu hỏi: [{ten, khac, y: [{chu, nguon}]}], tối đa 3 mục. khac: hồ sơ đang ghi khác nhau."""
    lech, ra = {x["truong"]: x for x in phong.khac_nhau(d)}, []
    for truong, mau in TU_KHOA.items():
        if not _co(mau, cau_hoi) or any(x["truong"] == truong for x in ra):
            continue
        if truong in lech:
            y = hai_ben(lech[truong])["y"]
        elif truong in d["so_lieu"]:
            y = [{"chu": phong.gia_tri(truong, ds), "loi": "", "nguon": phong.moi_noi(d, ds)} for ds in _nhom(d["bc"].get(truong, []))]
        elif truong in (*Y_CHINH, "demo_video"):
            y = [{"chu": "", "loi": "", "nguon": phong.moi_noi(d, d["bc"].get(truong, [])[:1])}]
        else:
            y = []
        if any(m["nguon"] for m in y):
            ra.append({"truong": truong, "ten": TEN.get(truong, truong), "khac": truong in lech, "y": y})
    if any(x["truong"] == "budget" for x in ra):   # bảng cộng sai thì nói về bảng, tổng nằm sẵn trong đó
        ra = [x for x in ra if x["truong"] != "total_budget"]
    return ra[:3]


def trong_chu(dong, cau_hoi, toi_da=3):
    """Các dòng giống câu hỏi nhất. dong: [{tep, vi_tri, chu}]. Chữ hiếm trong hồ sơ nặng hơn chữ hay gặp, hai chữ đi liền nhau nặng gấp đôi."""
    hoi = list(dict.fromkeys(_tu(cau_hoi)))
    if not hoi:
        return []
    tu = [_tu(x["chu"]) for x in dong]
    nang = {t: math.log(1 + len(dong) / n) if (n := sum(t in x for x in tu)) else 0 for t in hoi}
    cap, ra = set(zip(hoi, hoi[1:])), []
    for x, ds in zip(dong, tu):
        chung = {t for t in hoi if t in ds}
        lien = len(cap & set(zip(ds, ds[1:])))
        if len(chung) >= min(2, len(hoi)) or lien:
            ra.append((sum(nang[t] for t in chung) + 2 * lien, x))
    ra.sort(key=lambda r: -r[0])
    return [x for s, x in ra[:toi_da] if s >= ra[0][0] * 0.5]


def tieng(chu):
    """vi, en hoặc zh, đoán theo chữ. Chỉ dùng để nhắc người hỏi thử hỏi bằng thứ tiếng của hồ sơ."""
    if len(HAN.findall(chu)) * 4 > len(re.findall(r"\w", chu)):
        return "zh"
    tu = chu.split()
    return "vi" if sum(bool(re.search(r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", t, re.I)) for t in tu) * 5 > len(tu) else "en"
