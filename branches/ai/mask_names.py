"""Che tên người trước khi nội dung rời khỏi máy. Không gọi AI.

Mỗi người thành một nhãn như [person_1], giống nhau ở mọi trang trong cùng một lần gửi. Câu trả lời về tới máy thì nhãn được đổi lại thành đúng chữ cũ,
nên câu trích vẫn khớp nguyên văn với tệp gốc. Email và số điện thoại đã được che từ trước ở loi/ai_doc.py.
Số giấy tờ, ngày sinh có nhãn và địa chỉ nhà thành nhãn [id_1].

Máy nhận tên bằng họ thường gặp (Việt, Hoa, Anh), bằng chữ đứng cạnh như "Trưởng nhóm" hay "負責", bằng cách gọi như "Uncle", "阿", "Sir", bằng danh sách và bảng thành viên, bằng lời chào và chữ ký trong thư. Hai chữ viết hoa liền nhau không phải chữ thường gặp cũng coi là tên. Tên thấy ở một trang thì che ở mọi trang của
cả bộ hồ sơ, kể cả khi viết hoa, bỏ dấu hay dính liền trong địa chỉ web và tay cầm mạng xã hội. Biết tên đầy đủ thì che cả tên gọi riêng của người đó. Cách này không bắt được mọi tên:
tên viết thường giữa câu, tên gọi một chữ hiếm gặp không có chữ gọi đứng cạnh, biệt danh, và chữ nằm trong ảnh thì không che được. Phân vân thì che, vì che nhầm vẫn được đổi lại, còn sót tên thì không lấy lại được.

Xem một tệp sẽ được gửi đi thế nào: python branches/ai/mask_names.py <tệp .pdf hoặc .pptx>
"""
import json
import re
import sys
import threading
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote_plus

sys.path.insert(0, str(Path(__file__).parent))
from name_words import (AM_HOA, AM_TEN_BINH_AM, AM_TEN_HK, CAP, CHU_ANH, AM_KHONG_TEN, CAP_VIET, DAT_NUOC, DIA_DANH_HK, DUOI_HO, GHEP, GOI_HAN, HAT_TEN, HO_HAN_BA, HO_HAN_HIEM, HO_HIEM, HO_TAY_NGUYEN, KHONG_HAT, TEN_DEM, TRUOC_TO_CHUC, HO_BINH_AM, HO_CHAC, HO_HAN, HO_HAN_KEP, HO_HAN_NHAN, HO_HOA_KEP, HO_HOA_NGHI, HO_HOA_RO, HO_KHONG_DAU, HO_NGHI, HO_VIET_CUOI, HO_VIET_LIEN,  # noqa: E402
                    KHONG, KHONG_GOI_HAN, KHONG_GOI_HAN2, KHONG_HAN, KHONG_SAU_HAN, KHONG_TEN_HAN, NOI_VIET, NOI_VIET_GIUA, SAU_HAN, SAU_NOI, TEN_ANH, TEN_ANH_HAI_NGHIA, TEN_HAN_CHU, TEN_KHONG_DAU, TEN_VIET_MOT, TRUOC_KHONG_TEN, THUONG_ANH, THUONG_GON, TO_CHUC, TRUNG_ANH, TRUOC_NOI, VAI_HAN, VIEC, VIEC_PHU)

_THUONG = "a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
_HOA = _THUONG.upper()
_TU = rf"(?:[{_HOA}][{_THUONG}]+|[{_HOA}]{{2,}}|[{_HOA}](?![{_THUONG}{_HOA}.]))"   # một chữ viết hoa đầu, hoặc viết hoa cả chữ, hoặc một chữ cái ("Trần Thị Y")
_DAU, _CUOI = r"(?<!\w)", r"(?!\w)"
HAN = r"[\u3400-\u9fff]"
_THE_HTML = re.compile(r"</?(?:b|i|u|a|p|em|br|td|tr|th|li|ul|ol|div|span|font|small|strong|h[1-6])(?: [^<>\n]{0,80})? ?/?>", re.I)
_VO_HINH = re.compile("[\u00ad\u200b-\u200f\u2060\ufeff]")


@lru_cache(maxsize=1 << 16)
def gon(s):
    s = unicodedata.normalize("NFD", s.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


_HAN_CACH = re.compile(rf"(?<!{HAN}){HAN}(?: {HAN}(?!{HAN})){{1,3}}|(?<!{HAN})(?:{HO_HAN_KEP}|[{HO_HAN}{HO_HAN_BA}]) [{TEN_HAN_CHU}]{{2}}(?!{HAN})")   # 陳 大 文, 陳 大文


def _sach(s):
    """Để dò tên: dấu tiếng Việt gộp vào chữ, dấu cách lạ và dấu cách đôi thành một dấu cách, bỏ ký tự không nhìn thấy."""
    return _HAN_CACH.sub(lambda m: m[0].replace(" ", ""), re.sub(r"[^\S\n]+|_+", " ", _VO_HINH.sub("", unicodedata.normalize("NFC", s))))


_CHAC, _NOI, _HO_VIET = set(HO_CHAC), tuple(gon(x) for x in NOI_VIET), {*HO_CHAC, *HO_NGHI, *HO_KHONG_DAU, *HO_HIEM}
_O_NOI = re.compile(rf"(?:{'|'.join(map(re.escape, _NOI))})(?!\w)")
_GHEP_CAP = GHEP | CAP
_KHONG_NGUOI, _GHEP_VIET = TO_CHUC | _GHEP_CAP, _GHEP_CAP | CAP_VIET
_NOI_HK = re.compile(rf"(?<!\w)(?:{'|'.join(sorted(DIA_DANH_HK, key=len, reverse=True))}|{NOI_VIET_GIUA})(?!\w)", re.I)
_CHUC_VI = ("trưởng nhóm|đội trưởng|nhóm trưởng|trưởng dự án|chủ nhiệm(?: dự án| đề tài)?|người (?:đại diện|liên hệ|phụ trách|hướng dẫn|lập|viết|ký|duyệt)|đại diện(?: đội| nhóm)?|liên hệ|đầu mối|họ (?:và )?tên|họ tên|tên (?:người|thành viên|sinh viên|học sinh|giáo viên)|thành viên(?: \\d+)?|cố vấn|"
            "giáo viên(?: hướng dẫn)?|giảng viên(?: hướng dẫn)?|gvhd|sinh viên|học sinh|tác giả|nhóm tác giả|người thực hiện|giám đốc|hiệu trưởng|kế toán|thủ quỹ|ký tên|"
            "team lead(?:er)?|project lead(?:er)?|leader|lead|captain|contact(?: person| name)?|member(?: \\d+|s)?|team members?|name|full name|author|authors|advis[oe]r|mentor|supervisor|instructor|teacher|founder|co-?founder|ceo|cto|coo|cfo|principal|director|developer|designer|engineer|"
            "signed|signature|(?:signed|prepared|written|submitted|reviewed|approved|presented) by|" + VAI_HAN)
_CHUC_VI_KD = gon(_CHUC_VI.split("team lead")[0]) + "truong ban|pho nhom|phu huynh|bac si|ky su"   # "nhom truong: doan quynh anh"
_NHAN = re.compile(rf"(?:^|(?<=[\s(\[•\-–|,;，；]))(?:{_CHUC_VI}|{_CHUC_VI_KD}) ?(?:\([^()\n]{{0,40}}\))? ?[:：\-–|] ?", re.I | re.M)
# Nhãn chỉ đứng trước tên người. "Giáo viên:", "Student:", "Name:" thì hay đứng trước một việc hay tên dự án nên không có ở đây.
_NHAN_NGUOI = re.compile(r"(?:trưởng nhóm|đội trưởng|nhóm trưởng|trưởng dự án|người (?:đại diện|liên hệ|phụ trách|hướng dẫn|lập|viết|ký|duyệt)|họ (?:và )?tên|họ tên|tên (?:người|thành viên|sinh viên|học sinh|giáo viên)|thành viên(?: \d+)?|cố vấn|giáo viên hướng dẫn|gvhd|tác giả|"
                         r"team lead(?:er)?|project lead(?:er)?|leader|captain|contact(?: person| name)?|member(?: \d+|s)?|team members?|full name|authors?|advis[oe]r|mentor|supervisor|(?:co-?)?founder|ceo|cto|coo|cfo|signed|signature|(?:signed|prepared|written|submitted|presented) by|"
                         r"(?:truong nhom|doi truong|nhom truong|truong du an|nguoi (?:dai dien|lien he|phu trach|huong dan|lap|viet|ky|duyet)|ho (?:va )?ten|ten (?:nguoi|thanh vien|sinh vien|hoc sinh|giao vien)|thanh vien(?: \d+)?|co van|giao vien huong dan|tac gia)(?!\w))", re.I)
_GOI = re.compile(rf"{_DAU}(?:[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|[Tt]hầy|[Cc]ô|[Bb]ạn|[Ee]m|(?:[Cc]hú|[Bb]ác|[Dd]ì|[Cc]ậu|[Mm]ợ|[Tt]hím|[Cc]ụ|[Cc]háu)(?! (?:Ý|Giải|Thích|Trọng|Thể|Bé|Sĩ|Bỏ|Học|Thuật)(?!\w))|TS\.?|ThS\.?|PGS\.?|GS\.?|KS\.?|CN\.?|Mr\.?|Ms\.?|Mrs\.?|Miss|Dr\.?|Prof\.?|Professor) (?=({_TU}(?: {_TU}){{0,3}}))")
_VIET = re.compile(rf"{_DAU}(?:{'|'.join(sorted({x for h in HO_CHAC + HO_NGHI for x in (h, h.upper())}, key=len, reverse=True))})(?: {_TU}){{1,4}}{_CUOI}")
_KHONG_DAU = re.compile(rf"{_DAU}(?:{'|'.join(sorted({x for h in HO_KHONG_DAU for x in (h, h.upper())}, key=len, reverse=True))})(?: (?:[A-Z][a-z]*|[A-Z]+)){{2,4}}{_CUOI}")
_TRUOC_NOI, _TRUOC_CHO = re.compile(rf"(?:^|\W)(?:{TRUOC_NOI}) $", re.I), re.compile(rf"(?:^|\W)(?:{TRUOC_TO_CHUC}) $", re.I)
_CUM = re.compile(r"(?<![\w\-])[A-Z][A-Za-z]*(?:-[A-Za-z]+)*(?: (?:[A-Z]\.(?= )|[A-Z][A-Za-z]*(?:-[A-Za-z]+)*))*(?!\w)")   # một loạt chữ viết hoa đầu đứng liền nhau
_AM, _AM_GHEP = re.compile(AM_HOA), re.compile(rf"(?:{AM_HOA}){{2,3}}")
_TEN_NHAN = re.compile(rf"{_TU}(?: {_TU}|-[A-Za-z][a-z]+){{0,4}}{_CUOI}")
_CHU_TEN = rf"(?<![\w\-'’])[^\W\d_{_THUONG}][\w'’]*(?:-[\w'’]+)*"
_UNG_VIEN = rf"{_CHU_TEN}(?: {_CHU_TEN}){{1,3}}"   # hai tới bốn chữ viết hoa đầu, chữ nước nào cũng được
_VAI_SAU = (r"(?:(?:team|project|product|tech(?:nical)?|design|lead|senior|software|ai|co-?) ?)?(?:lead(?:er)?|captain|founder|ceo|cto|coo|cfo|developer|designer|engineer|programmer|tester|coder|mentor|advis[oe]r|teacher|student|member|coordinator|secretary|treasurer|researcher|"
            r"trưởng nhóm|nhóm trưởng|đội trưởng|thành viên|lập trình|thiết kế|phụ trách|cố vấn|kế toán|giáo viên|sinh viên|học sinh|âm thanh|nội dung|kỹ thuật)")
_VAI_VIEC = r"(?:back-?end|front-?end|full-?stack|hardware|software|firmware|data|design|testing|qa|ui|ux|video|audio|sound|research|marketing|content|finance|outreach|operations|documentation|art|illustration|editing|writing|pitch|presenter|volunteer|parent|librarian|social worker|(?:form|year|grade|class|secondary|lớp|khối) ?\d|s\d(?!\d)|aged? \d)"
_VIET_HIEM = re.compile(rf"(?<![\w\-'’])(?:{'|'.join(sorted(HO_HIEM, key=len, reverse=True))}|{'|'.join(HO_NGHI)})(?: {_TU}){{2,3}}(?!\w| [{_HOA}])")
_HIEM_KD = "|".join(sorted({gon(x).capitalize() for x in HO_HIEM} - set("An The Long Man Mang Sa Ca Co Bo Ong Ban Bay Cat Song Son Sin Tin Tao".split()), key=len, reverse=True))
_VIET_HIEM_KD = re.compile(rf"(?<![\w\-'’])(?:{_HIEM_KD})(?: [A-Z][a-z]+){{2,3}}(?!\w| [A-Z])")
_CHU_LOT = re.compile(rf"(?<![\w\-])(?:(?!Đô|Siêu|Biểu|Hiển|Cận|Thành|Thiên|Chỉ|Kiến)[{_HOA}][{_THUONG}]+ Thị|[A-Z][a-z]+ Thi(?= [A-Z][a-z]+)|(?:Ma|Lý|Ly|Vàng|Hạng|Cứ|Lầu|Tráng|Mùa|Hầu|Hảng|Phàng|Sồng|Giàng|Thào|Sùng|Vừ|Cư|Lù|Ly|Hờ) (?:A|Seo|Mí)) {_TU}(?: {_TU})?(?!\w)")   # chữ lót chỉ có trong tên người: Lù Thị Mây, Lý A Páo
_DAN_TOC = re.compile(rf"(?<!\w)(?:[HK]['’ʼ](?!(?i:m[ôoơ]ng|ho|re|rê)(?!\w))[^\W\d_]+|Y (?!Tế|Dược|Khoa|Học|Viện|Tá|Sĩ|Đức|Sinh)[^\W\d_a-z][^\W\d_]+(?= [^\W\d_a-z]))(?: {_CHU_TEN}){{0,3}}|(?<![\w\-])(?:{_CHU_TEN} ){{0,2}}(?:{HO_TAY_NGUYEN})(?: {_CHU_TEN}){{1,2}}|(?<![\w\-]){_CHU_TEN} (?:{_CHU_TEN} )?(?:{HO_TAY_NGUYEN})(?!\w)")
_CO_HAT = re.compile(rf"(?<![\w\-])((?:{_CHU_TEN} ){{1,3}})({HAT_TEN}|Bin|Binti|Van|Von|De|Da|Al|El) ({_CHU_TEN}(?: {_CHU_TEN}){{0,2}})")
_TEN_ROI_VAI = re.compile(rf"(?<!\w)({_UNG_VIEN}) ?[-–|:,(（] ?(?i:{_VAI_SAU})(?!\w)")
_TEN_KEM_VIEC = re.compile(rf"(?<!\w)({_UNG_VIEN}) ?[-–|:,(（] ?(?i:{_VAI_VIEC})(?!\w)")   # Tendai Moyo (backend)
_TEN_ROI_VIEC = re.compile(rf"(?<!\w)({_UNG_VIEN}) (?:(?:co-?)?founded|leads|led|teaches|taught|joined|said|says|told|wrote|writes|codes|coded|built|designed|tested|trained|presented|explained|signed|filmed|interviewed|volunteers|mentors|mentored|studies|studied|graduated|is our|takes care of|took care of|handles|handled|looks after|looked after|grew up|speaks|spoke|oversees|oversaw|coordinates|coordinated|drew|draws|drafted|soldered|assembled|translated|recorded|researched|organi[sz]ed|volunteered|managed|manages|edited|edits|lives in|was born|majors in|majored|is in charge|is responsible|is a (?:student|teacher|form|year|secondary|senior|junior|retired|nurse|parent|final-year|first-year|second-year|third-year)|has (?:taught|worked|led|been teaching|spent)|will (?:present|lead|speak|demo)|ran the|owns the|helped|supports the|proposed|suggested|agreed|asked|noted|recalls|remembers|trình bày|chia sẻ|góp ý|cho biết|phụ trách|đảm nhận|chịu trách nhiệm|dạy|làm|lo phần|viết|thiết kế|lập trình|quay|dựng|là trưởng nhóm|là thành viên)(?!\w)")
_VAI_TRUOC = (r"(?:ceo|cto|coo|cfo|(?:co-?)?founders?|captain|(?:team |project |tech )?lead(?:er)?|mentor|coach|advis[oe]r|supervisor|teacher|professor|student|classmate|teammate|colleague|friend|volunteer|parent|librarian|researcher|developer|designer|engineer|programmer|director|principal|author|contact|members?|"
              r"trưởng nhóm|nhóm trưởng|đội trưởng|giám đốc|hiệu trưởng|giáo viên|giảng viên|cố vấn|thành viên|kỹ sư|sinh viên|học sinh|tác giả|liên hệ|chủ nhiệm|(?:người|nhà) sáng lập|lập trình viên|phụ huynh|bác sĩ|luật sư)")
_TEN_SAU_VAI = re.compile(rf"(?<![\w\-])(?i:{_VAI_TRUOC}) ({_UNG_VIEN})")   # Our CEO Kwabena Osei
_GOI_SAU_VAI = re.compile(rf"(?<![\w\-]){_VAI_TRUOC} ({_CHU_TEN})(?= (?:{VIEC})(?![\w\-]))")   # our mentor Kwabena said
_TEN_DOI = re.compile(rf"(?<![\w.])({_CHU_TEN}) (?:và|cùng|với) ({_CHU_TEN}) (?:cùng|phụ trách|làm|viết|thiết kế|lập trình|đảm nhận|quay|dựng|lo phần|chịu trách nhiệm)(?!\w)")   # Thảo và Bảo cùng làm
_LIEN_HOA = re.compile(rf"(?<!\w)({'|'.join(h for h in HO_CHAC if h.isascii())})((?:[A-Z][a-z]+){{1,3}})(?![A-Za-z])")   # NguyenVanAn
_HO_CUOI_DONG = re.compile(rf"(?m)^({'|'.join(HO_CHAC)})\n(?={_TU}(?: |$))")   # họ một dòng, tên dòng dưới
_BOI = re.compile(rf"(?i:(?<!\w)(?:written|signed|prepared|presented|created|developed|designed|authored|led|taught|founded|submitted|reviewed|approved|mentored|tested|built|made|coded|drawn|filmed|edited|reported) by:?) ({_UNG_VIEN}|{_CHU_TEN})")
_DAU_DE = re.compile(r"\W*(?:meet )?(?:(?:our|the|project|core) )?(?:team(?: members?)?|members?|people|nhóm(?: dự án| tác giả)?|đội ngũ|(?:danh sách )?thành viên(?: nhóm| đội)?|團隊(?:成員|介紹)?|团队(?:成员|介绍)?|成員(?:名單)?|成员(?:名单)?|隊員(?:名單)?|队员(?:名单)?|組員(?:名單)?|组员(?:名单)?)\W*", re.I)
_DONG_TEN = re.compile(rf"\W*(?:\d+\W+)?({_UNG_VIEN})(?= ?(?:$|[-–|:,(（]))")
_COT_TEN = re.compile(r"(?:họ (?:và )?tên|họ tên|full name|student name|member(?: name)?|thành viên|giám khảo|judge|姓名|成員|成员|隊員|队员)", re.I)
_COT_TEN_NGHI = re.compile(r"(?:tên|name)", re.I)
_COT_NGUOI = re.compile(r"(?<!\w)(?:lớp|vai trò|chức vụ|nhiệm vụ|sđt|điện thoại|mssv|class|role|position|email|phone|school|student id|duty|duties)(?!\w)", re.I)
_BANG_TRON = re.compile(r"(?:(?:no\.?|stt|#) )?(?:(?:full )?name|họ (?:và )?tên) (?:class|role|position|school|email|student|lớp|vai trò|chức vụ|trường)", re.I)
_HANG_TRON = re.compile(rf"\W*(?:\d+\W+)?({_CHU_TEN}(?: {_CHU_TEN}){{1,3}}?)(?= \d| (?i:{_VAI_SAU})(?!\w)|$)")

_TEN_HAN = re.compile(rf"(?:{HO_HAN_KEP}){HAN}{{1,2}}|[{HO_HAN}]{HAN}{{1,2}}")
_G = f"[{TEN_HAN_CHU}]"
_TEN_HAN_NHAN = re.compile(rf"{_TEN_HAN.pattern}|[{HO_HAN_NHAN}]{HAN}{{1,2}}|[{HO_HAN_BA}{HO_HAN_HIEM}]{_G}{{1,2}}(?!{HAN})|[{HO_HAN_BA}{HO_HAN_HIEM}]{_G}{{2}}(?={SAU_HAN})")
_HAN_GOI = re.compile(rf"((?:{HO_HAN_KEP}){HAN}{{1,2}}?|[{HO_HAN}]{HAN}{{1,2}}?)(?= ?(?:先生|女士|小姐|同學|同学|老師|老师|教授|博士|校長|校长|主任))")
_HO_GOI = re.compile(rf"((?:{HO_HAN_KEP})|[{HO_HAN}{re.sub(chr(91) + '常歷向查成任路池史' + chr(93), '', HO_HAN_NHAN)}]) ?({GOI_HAN})", re.I)   # 陳老師, 潘Sir, 蔣太
_VAI_TRUOC_HAN = re.compile(rf"(?:{VAI_HAN}) ?[:：|]? ?|(?:由|感謝|感谢) ?")
_NGAN_HAN = re.compile(r" ?[、,，/和與与及跟&;；] ?| +")
_SAU_HAN = re.compile(rf"[ |:：,，()（）\-–]{{0,4}}(?:{SAU_HAN})")
_NOI_HAN = re.compile(rf"(?:{SAU_HAN}|[和與与及跟是在的為为有曾將将於于])")

# Số giấy tờ. Dò trên chữ đã gập (chữ thường, không dấu, ngoặc rộng thành ngoặc thường).
_HKID = re.compile(r"(?<![a-z0-9])[a-z]{1,2} ?\d{6} ?\( ?[0-9a] ?\)|(?<![\d.,])0\d{11}(?![\d.,]\d|\d)")
_GIAY_TO = re.compile(r"(?:hkid|hk id|id card|identity card|identity no|identity number|id no|cccd|cmnd|cmt|can cuoc|cong dan|nhan dan|chung minh thu|passport|ho chieu|student id|mssv|ma so sinh vien|身份證|身分證|身份证|護照|护照|學生證|学生证)"
                      r"[^0-9a-z\n]{0,3}(?:no|number|so|號碼|号码|號)?[^0-9a-z\n]{0,4}([a-z]{0,2} ?\d(?:[ .\-]?\d){5,13}(?:[a-z]| ?\([0-9a]\))?)(?![a-z0-9])")
_THANG = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_NGAY = rf"(?:\d{{1,2}} ?[/.\-] ?\d{{1,2}} ?[/.\-] ?\d{{2,4}}|\d{{4}} ?[/.\-] ?\d{{1,2}} ?[/.\-] ?\d{{1,2}}|\d{{1,2}}(?:st|nd|rd|th)?[ \-](?:of )?{_THANG}\.?,?[ \-]\d{{2,4}}|{_THANG}\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}|(?:ngay )?\d{{1,2}} thang \d{{1,2}},? (?:nam )?\d{{4}}|\d{{4}} ?年 ?\d{{1,2}} ?月(?: ?\d{{1,2}} ?[日號号])?)"
_NHAN_SINH = r"(?:(?:date|day) of birth|d\.?o\.?b\.?|birth ?da(?:te|y)|ngay(?:,? thang,? nam)? sinh|sinh nhat|出生(?:日期|年月日|年月)?|生日)"
_NGAY_SINH = re.compile(rf"(?<![a-z0-9])(?:{_NHAN_SINH}(?: ?\([^()\n]{{0,20}}\))?(?: is| was| la|是|為|为)?|(?:was |were |am )?born(?: on)?|sinh(?: vao)?(?: ngay)?|生於|生于|n\.?s\.?) ?[:|\-–]? ?({_NGAY})(?!\d)|(?<![a-z0-9])(?:nam sinh|sinh nam|year of birth|birth year|出生年份) ?[:|]? ?((?:19|20)\d{{2}})(?!\d)")
_NGAY_ROI, _O_SINH = re.compile(rf"(?<![\d/.\-])(?:{_NGAY}|(?:19|20)\d{{2}})(?![\d/\-])"), re.compile(rf"(?:{_NHAN_SINH}|dob|nam sinh|ngay sinh|year of birth)(?: ?\([^()|]*\))?")
_O_NHA = re.compile(r"(?:(?:home |residential |mailing |correspondence )?address|dia chi(?: nha| lien he| thuong tru| tam tru| hien tai)?|noi o|cho o|(?:居住|住宅|家庭|聯絡|通訊)?地址|住址)")
_DIA_CHI = re.compile(rf"(?:(?<![a-z0-9])(?<!ip )(?<!email )(?<!mail )(?<!web )(?<!mac )(?<!wallet )(?:{_O_NHA.pattern}|thuong tru(?: tai)?|tam tru(?: tai)?|nha rieng) ?(?:[:|\-–]| is | la |在|是) ?|(?<![a-z0-9])(?:lives? (?:at|in) (?=(?:flat|room|rm|unit|no\.?|\d))|i live at |nha (?:em |toi |minh )?o (?=so |\d)|(?:現|现)?居於|家住|住在))([^\n|;。]{{4,140}})")
_LA_DIA_CHI = re.compile(r"\d|(?<![a-z])(?:flat|room|floor|block|road|street|estate|court|house|garden|village|tower|mansion|building|ngo|ngach|hem|duong|pho|phuong|quan|xa|thon|ap|huyen|to dan pho)(?![a-z])|[室樓楼座街道邨苑號号村]")
_HET_DIA_CHI = re.compile(r" ?(?:(?<![a-z])(?:phone|tel|mobile|email|e-mail|sdt|dien thoai|dt|date of birth|dob|ngay sinh|mssv|student id)(?![a-z])|電話|电话|電郵|电邮|出生)|[.!?](?= |$)(?<!no\.)(?<!st\.)(?<!rd\.)(?<!q\.)(?<!p\.)(?<!tp\.)")
# Địa chỉ căn hộ thì không cần nhãn: Flat 12B, Block 3, Kwai Fong Estate; 12 ngõ 45 Trần Phú; 葵芳邨葵泰樓12樓1203室
_CAN_HO = re.compile(r"(?<![a-z0-9])(?:flat|rm\.?|room|unit) ?[a-z]?\d{0,4}[a-z]?,? ?(?:(?:\d{1,2}/?f|\d{1,2}(?:st|nd|rd|th) floor|floor \d{1,2}),? ?)?(?:(?:block|tower|blk) ?[a-z0-9]{1,3},? ?)?(?:[a-z']+ ){1,4}(?:estate|court|mansions?|gardens?|villas?|house)(?![a-z])(?:,? (?:[a-z']+ ){1,3}(?:estate|court|road|street))?|"
                     r"(?<![a-z0-9])(?:so (?:nha )?)?\d{1,4}[a-z]?(?:/\d{1,4}[a-z]?){0,3},? (?:ngo|ngach|hem|kiet) \d{1,4}(?:/\d{1,4})*(?:,? (?:duong |pho )?[a-z]+(?: [a-z]+){1,2})?(?=[,.;\n]|$)|"
                     r"[\u3400-\u9fff]{2,8}(?:邨|苑|花園|花园|大廈|大厦)[\u3400-\u9fff]{0,6}(?:\d{1,2}座)? ?\d{1,2} ?[樓楼] ?[a-z]?\d{0,4}[a-z]? ?室")
# Email viết lách: chan [at] hku.hk, chan (at) hku (dot) hk, chan＠hku．hk, "mai lan"@hku.hk. Tìm chữ "at" trước rồi mới nhìn hai bên, để chuỗi dài không làm máy chậm.
_A_CONG = re.compile(r"(?P<ro> ?[\[({<] ?(?:at|a cong|@) ?[\])}>] ?|(?<=[a-z0-9\"'“”‘’_])@ ?| @ )| (?:at|a cong) ")
_CHAM = r"(?: ?[\[({<] ?(?:dot|cham|\.) ?[\])}>] ?| (?:dot|cham) |[.。])"
_TRUOC_A_CONG = re.compile(rf"(?:[\"'“”‘’][^\"'“”‘’\n]{{1,40}}[\"'“”‘’]|(?<![a-z0-9._+\-])[a-z0-9][a-z0-9_+\-]{{0,40}}(?:{_CHAM}[a-z0-9_+\-]{{1,40}}){{0,4}})$")
_SAU_A_CONG = re.compile(rf"[a-z0-9\-]{{1,40}}(?:{_CHAM}[a-z0-9\-]{{1,40}}){{1,4}}(?![a-z0-9])")
_HOP_THU = re.compile(r"(?:gmail|googlemail|yahoo|ymail|hotmail|outlook|live|icloud|proton|protonmail)\b")

# Chỗ của tên người dùng trong địa chỉ mạng: github.com/<tên>, <tên>.github.io, @<tên>, "Facebook: <tên>"
_CHO_MANG = [re.compile(x, re.I) for x in (
    r"linkedin\.com/in/(?P<nguoi>[a-z0-9][a-z0-9._\-]{2,60})",
    r"(?<![a-z0-9\-])(?:github|gitlab|bitbucket|huggingface|kaggle|medium|dribbble|behance|facebook|fb|instagram|twitter|x|threads|tiktok|youtube|t|zalo|m|line)\.(?:com|net|org|co|me|io)/(?:@|users?/|c/|u/)?(?P<ten>[a-z0-9][a-z0-9._\-]{2,60})",
    r"(?<![a-z0-9.\-])(?P<ten>[a-z0-9][a-z0-9\-]{2,60})\.(?:(?:github|gitlab|itch)\.io|(?:vercel|netlify|web)\.app|pages\.dev|(?:herokuapp|wordpress|blogspot|wixsite|substack)\.com|notion\.site|carrd\.co)(?![a-z0-9])",
    r"(?:https?://(?:www\.)?|www\.)(?P<ten>[a-z0-9][a-z0-9\-]{4,60})\.[a-z]{2,8}(?![a-z0-9.])",
    r"(?<![\w.%+\-/@])@(?P<ten>[a-z0-9][a-z0-9._\-]{2,40})",
    r"(?<!\w)(?:facebook|fb|ig|instagram|telegram|wechat|line|github|twitter|linkedin|tiktok|snapchat|skype|discord|threads|zalo)(?: id)? ?[:：] ?@?(?P<ten>[a-z0-9][a-z0-9._\-]{2,40})")]
_THUA_DAU, _THUA_CUOI = re.compile(r"(?:iam|itsme|its|im|real|the|hello|mr|ms|miss|dr)(?=[a-z]{5})"), re.compile(r"(?<=[a-z]{4})(?:official|codes|code|design|dev|tech|cv|hk|vn)$")
_ho_viet = "|".join(sorted({gon(h) for h in HO_CHAC + HO_NGHI + HO_KHONG_DAU if len(h) > 1}, key=len, reverse=True))
_ten_viet, _ho_hoa, _am_hk = "|".join(sorted(TEN_KHONG_DAU, key=len, reverse=True)), "|".join(x.lower() for x in HO_HOA_RO + HO_HOA_NGHI), "|".join(sorted(AM_TEN_HK, key=len, reverse=True))
_ho_ro, _am_ba, _anh = "|".join(x.lower() for x in HO_HOA_RO if len(x) > 2), "|".join(sorted(AM_TEN_BINH_AM, key=len, reverse=True)), "|".join(x.lower() for x in TEN_ANH if len(x) > 3)
_LIEN = [re.compile(x) for x in (   # tên viết liền, tách lại thành từng chữ
    rf"({_ho_viet})({_ten_viet})({_ten_viet})({_ten_viet})?", rf"({'|'.join(HO_VIET_LIEN)})({_ten_viet})", rf"({_ten_viet})({_ten_viet})?({_ten_viet})?({'|'.join(HO_VIET_LIEN)})",
    rf"({_ho_hoa})({_am_hk})({_am_hk})", rf"({_am_hk})({_am_hk})({_ho_ro})", rf"({'|'.join(HO_BINH_AM)})({_am_ba})({_am_ba})",
    rf"({_anh})({_ho_ro}|lee|lam|fung|law|{'|'.join(HO_VIET_LIEN)}|pham|phan|hoang)", rf"({_ho_ro}|lee|lam)({_anh})")]
NHAN = re.compile(r"\[?\b(person|id)_(\d+[a-z]?)\b\]?", re.I)
DAN = ("\n\nPersonal names were replaced by tokens such as [person_1] before sending. Each token is one person; [person_1] and [person_1b] are the same person written in two ways. "
       "Copy tokens exactly as they appear, in quotes and in values, and never guess the real name.")


_khoa_tim = threading.Lock()


# --- Tìm tên

@lru_cache(maxsize=1 << 14)
def _dung(ten):
    """Bỏ phần đuôi không phải tên ("Nguyễn Văn An Trưởng Nhóm"), trả chuỗi rỗng nếu không giống tên người."""
    tu = ten.split()
    if any(gon(" ".join(tu[:n])) in DIA_DANH_HK for n in (2, 3, 4)) or tu[0].lower() == "đường" and len(tu) > 1 and tu[1].capitalize() in _CHAC:
        return ""
    for i, t in enumerate(tu[1:], 1):
        if t.lower() in KHONG or t.lower() in THUONG_ANH and len(t) > 3 or " ".join(tu[i:i + 2]).lower() in CAP or " ".join(tu[i - 1:i + 1]).lower() in CAP:
            tu = tu[:i]
            break
    ten = " ".join(tu)
    return "" if len(tu) < 2 or _O_NOI.match(gon(ten)) else ten


@lru_cache(maxsize=1 << 14)
def _giong_ten(x):
    """Cụm chữ viết hoa đứng ở chỗ của tên người thì có giống tên không: không chữ nào là chữ thường gặp."""
    tu = [t.casefold() for t in x.split()]
    return not any(t in THUONG_ANH or t in KHONG for t in tu) and " ".join(tu) not in CAP and not gon(x).startswith(_NOI) and gon(x) not in DIA_DANH_HK and bool(re.search(r"[^\W\d_]{2}", x))


def _dau_ten(x):
    """Phần đầu giống tên người của một cụm chữ viết hoa: "Kwabena Osei Google" còn "Kwabena Osei". Chuỗi rỗng nếu không đủ hai chữ."""
    tu = x.split()
    n = next((i for i, t in enumerate(tu) if not _la_ten(t) or not t.isascii() and not _chu_ten(t) and not (i == 0 and t.capitalize() in _HO_VIET)), len(tu))
    x = " ".join(tu[:n])
    return x if n > 1 and x.casefold() not in TO_CHUC and _giong_ten(x) else ""


def _la_ten(t):
    t = t.casefold()
    return t not in THUONG_ANH and t not in THUONG_GON and t not in KHONG


_HET_TEN_THUONG = re.compile(rf" ?[(（:.。!?]| [\-–] | (?:phụ trách|đảm nhận|chịu trách nhiệm|lập trình|thiết kế|quản lý|học lớp|lớp|là|làm|lo|viết|quay|dựng|cùng|{VIEC_PHU})(?!\w)")


def _ten_thuong(x, chac):
    """Tên viết thường ngay sau nhãn vai trò, như "trưởng nhóm: nguyễn hoài an". chac: nhãn chỉ dùng cho người, nên tên lạ như "kwabena osei" cũng nhận."""
    x = _HET_TEN_THUONG.split(x, maxsplit=1)[0].strip()
    tu = x.split()
    if not 2 <= len(tu) <= 5 or not re.fullmatch(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*(?: [^\W\d_]+(?:['’\-][^\W\d_]+)*)+", x):
        return ""
    hoa = " ".join(t.capitalize() for t in tu)
    if (tu[0].capitalize() in _CHAC or tu[0].capitalize() in HO_NGHI and (chac or len(tu) > 2) or len(tu) > 2 and (tu[0].capitalize() in HO_HIEM or tu[0].capitalize() in HO_KHONG_DAU and chac)) and all(gon(t) in TEN_KHONG_DAU for t in tu[1:]) and _dung(hoa) == hoa:
        return x
    if not x.isascii():
        return ""
    if next(iter(_latin(hoa)), "") == hoa:
        return x
    la_viec = lambda t: len(t) > 5 and t.capitalize() not in TEN_ANH and re.search(r"(?:ing|[^m]ed|ly|tion|ment|ness|able|ible|ful|less|ive|ous|ical|ers|ies)$", t)  # noqa: E731
    return x if chac and len(tu) < 5 and all(len(t) > 1 and _la_ten(t) and not la_viec(t) for t in tu) and any(len(t) > 3 and t not in TEN_KHONG_DAU for t in tu) else ""


_VAI_THUONG = rf"(?:{_VAI_TRUOC}|coder|tester|presenter|secretary|treasurer|writer|editor|artist|illustrator|tutor|driver|nurse|coordinator|project manager|manager|nhom truong|truong nhom|doi truong|co van|giao vien|giang vien|thanh vien|hoc sinh|sinh vien|lap trinh|thiet ke)"
_LA_NGUOI = re.compile(rf"(?<![\w\-])(?:(?i:{_VAI_THUONG}) (?:is|was|are|were|named|called|là|la|tên là|ten la)|(?i:my name is|i am|i['’]m|tên (?:em|tôi|mình) là|ten (?:em|toi|minh) la)) (?:(?i:also|bạn|ban|anh|chị|em|cô|thầy|mr|ms|mrs|miss|dr)\.? )?(?=[{_THUONG}])")
_GOI_THUONG = re.compile(rf"(?<![\w\-])(?i:(?:written|signed|prepared|presented|created|developed|designed|taught|submitted|reviewed|built|made|coded|drawn|filmed|edited|tested|led) by|contact|dear|hi|hello|meet|liên hệ|lien he|cảm ơn|cam on|gặp|do|bởi|bạn|ban|anh|chị|thầy|thay|cô) (?=[{_THUONG}])")
_VAI_SAU_THUONG = re.compile(rf"(?<![\w\-])((?:[{_THUONG}]+ ){{1,3}}[{_THUONG}]+) ?[-–|(（:,] ?(?i:{_VAI_SAU}|{_VAI_THUONG})(?!\w)")
_HET_THUONG = re.compile(r"[,;.!?()（）\n:|/&]| (?:and|or|who|with|from|in|at|he|she|is|was|has|will|for|on|to|but|then|và|va|cùng|cung|còn|sẽ|ở|lớp|lop|học|hoc|phụ trách|phu trach) ")


def _quen(tu):
    """Tên hai chữ viết thường thì phải có họ Hoa rõ, họ Việt chắc hay tên tiếng Anh quen: "nghe tin" không phải tên."""
    return tu[0].capitalize() in _CHAC or any(t in _RIENG or t in _TAP_HO[0] for t in tu) or tu[0] in _TAP_HO[3] and tu[-1] in _TAP_HO[1]


def _thuong_canh_vai(chu):
    """Tên viết thường cả chữ nhưng đứng cạnh một vai trò hay lời gọi: "our coder is matthew lai", "matthew lai (coder)", "written by chan tai man"."""
    for m in _LA_NGUOI.finditer(chu):
        for x in re.split(r",| and | & | và | va ", re.split(r"[.!?;\n]", chu[m.end():m.end() + 120], maxsplit=1)[0] + " ")[:4]:
            x = _HET_THUONG.split(x.strip() + " ", maxsplit=1)[0].strip()
            ten = _ten_thuong(x, False) or (_ten_thuong(x, True) if not any(_la_thuong(t) for t in x.split()) else "")
            if not ten:
                break
            yield ten
    for m in _GOI_THUONG.finditer(chu):
        tu = _HET_THUONG.split(chu[m.end():m.end() + 60] + " ", maxsplit=1)[0].split()
        for n in range(min(4, len(tu)), 1, -1):
            if (ten := _ten_thuong(" ".join(tu[:n]), False)) and (n > 2 or _quen(tu[:n])):
                yield ten
                break
    for m in _VAI_SAU_THUONG.finditer(chu):
        tu = m[1].split()
        for i in range(len(tu) - 1):
            if (ten := _ten_thuong(" ".join(tu[i:]), False)) and (len(tu) - i > 2 or _quen(tu[i:])):
                yield ten
                break


# Tên trong đường dẫn: ?name=chan+siu+ming, /u/le%20thu%20ha, %E9%99%B3%E5%A4%A7%E6%96%87
_KHUC_URL = re.compile(r"(?<![\w%.+\-])(?=[\w.\-]{0,80}(?:%[0-9A-Fa-f]{2}|\+[^\W\d_]))[\w.%+\-]{3,160}(?![\w%+\-])")
_KHOA_NGUOI = re.compile(r"(?:name|user|author|student|leader|member|contact|teacher|mentor|by|ten|hoten|owner|from|to)=$", re.I)


def _ten_url(chu):
    for m in _KHUC_URL.finditer(chu):
        x = " ".join(re.sub(r"[_.\-]+", " ", unquote_plus(m[0])).split())
        tu = x.split()
        if x and _mot_ten_han(x, 0) == x:
            yield x
        elif 1 < len(tu) < 6 and re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+)+", x):
            hoa = " ".join(t.capitalize() for t in tu)
            if ten := _ten_thuong(x.lower(), bool(_KHOA_NGUOI.search(chu[max(0, m.start() - 12):m.start()]))):
                yield " ".join(t.capitalize() for t in ten.split())
            elif tu[0].capitalize() in _HO_VIET and len(tu) > 2 and all(gon(t) in TEN_KHONG_DAU for t in tu[1:]):
                yield hoa


def _tach_lien(chu):
    """Các chữ của một tên viết liền: chantaiman là chan, tai, man. Không giống tên người thì trả danh sách rỗng."""
    chu = _THUA_CUOI.sub("", _THUA_DAU.sub("", chu, count=1))
    if len(chu) > 30:
        return []
    for mau in _LIEN:
        if (m := mau.fullmatch(chu)) and (tu := [t for t in m.groups() if t]) and " ".join(tu) not in DIA_DANH_HK and not " ".join(tu).startswith(_NOI):
            return tu
    return []


def _ten_mang(chu):
    """Tên người nằm trong địa chỉ mạng và tay cầm. Tên tổ chức, tên dự án (github.com/vuonchu) không tách ra được thành họ và tên thì để nguyên."""
    for mau in _CHO_MANG:
        for m in mau.finditer(chu):
            nguoi = "nguoi" in mau.groupindex
            o = m["nguoi" if nguoi else "ten"]
            tu = [t for t in re.findall(r"[a-z]+", o.lower()) if len(t) > 1]
            while len(tu) > 1 and (not _la_ten(tu[-1]) or tu[-1] in ("hk", "vn", "dev", "cv", "official")):
                tu.pop()
            if len(tu) == 1:
                if ten := _tach_lien(tu[0]):
                    yield " ".join(t.capitalize() for t in ten)
                elif nguoi and _la_ten(tu[0]):
                    yield re.match(r"[A-Za-z]+", o)[0]
            elif 1 < len(tu) < 5:
                hoa = " ".join(t.capitalize() for t in tu)
                viet = all(t in TEN_KHONG_DAU for t in tu[1:]) and (tu[0] in HO_VIET_LIEN or len(tu) > 2 and tu[0].capitalize() in _HO_VIET) or tu[-1] in HO_VIET_LIEN and all(t in TEN_KHONG_DAU for t in tu[:-1])
                if nguoi or viet and gon(hoa) not in _NOI or next(iter(_latin(hoa)), "") == hoa:
                    yield hoa


@lru_cache(maxsize=1 << 14)
def _so_am(t):
    """Số âm tiết của một chữ trong tên Hoa viết bằng chữ Latin. 0 là không giống."""
    manh = t.casefold().split("-")
    if len(manh) == 1 and (manh[0] in THUONG_ANH or manh[0] in SAU_NOI) or len(t) > 15:
        return 0
    so = [1 if _AM.fullmatch(m) else 2 if _AM_GHEP.fullmatch(m) else 0 for m in manh]
    return 0 if 0 in so else sum(so)


def _latin(chu):
    """Tên Hoa viết bằng chữ Latin (Chan Tai Man, WONG Siu-ming, Tai Man Chan, Peter Chan) và tên Anh."""
    ro, nghi, kep, anh = _TAP_HO
    ca_hai = ro | nghi
    for m in _CUM.finditer(chu):
        tu = m[0].split()
        i = 0
        truoc_noi = bool(_TRUOC_NOI.search(chu[max(0, m.start() - 25):m.start()]))
        while i < len(tu):
            t = tu[i].casefold()
            k = 2 if i + 1 < len(tu) and f"{t} {tu[i + 1].casefold()}" in kep else 1
            la_ro, la_nghi = k == 2 or t in kep or t in ro, t in nghi
            j, am = i + k, 0
            if la_ro or la_nghi:
                while j < len(tu) and j < i + k + 2 and (n := _so_am(tu[j])) and am + n <= 3:
                    am, j = am + n, j + 1
                dau = i - 1 if i and tu[i - 1].casefold() in anh else i
                cuoi = j + 1 if j < len(tu) and tu[j].casefold() in anh and (am or dau == i) else j
                noi = any(gon(" ".join(tu[a:b])).replace("-", " ") in DIA_DANH_HK for a in (i, max(0, i - 1)) for b in range(i + 2, min(len(tu), i + 4) + 1)) or cuoi < len(tu) and tu[cuoi].casefold() in SAU_NOI or truoc_noi
                if not noi and (am > 1 or am == 1 and la_ro or dau < i or cuoi > j):
                    ten = " ".join(tu[dau:cuoi])
                    yield ten
                    if cuoi == len(tu) and (d := re.match(r" ?, ?([A-Z][a-z]+)(?!\w)", chu[m.end():m.end() + 24])) and d[1].casefold() in anh:   # Chan Tai Man, Peter
                        yield ten + d[0]
                    i = cuoi
                    continue
                if la_ro and not noi and i and am == 0 and len(t) > 2 and _chu_ten(tu[i - 1]) and tu[i - 1].casefold() not in ca_hai:   # Saoirse Kwong
                    yield " ".join(tu[i - 1:j])
            if i and t in HO_VIET_CUOI and i == len(tu) - 1 and _chu_ten(tu[i - 1]) and not truoc_noi and tu[i].istitle() and f"{tu[i - 1].casefold()} {t}" not in _GHEP_KD:   # Priya Nguyen
                yield " ".join(tu[i - 1:i + 1])
            if t in anh or t in _ANH_HAI:
                j = i + 1
                while j < len(tu) and j < i + 4 and (tu[j].rstrip(".").casefold() not in THUONG_ANH and tu[j].casefold() not in KHONG and tu[j].casefold() not in SAU_NOI and tu[j].casefold() not in _SO_CHU):
                    j += 1
                sau = tu[j].casefold() if j < len(tu) else ""
                if j > i + 1 and not (t in _ANH_HAI and sau):
                    yield " ".join(tu[i:j]).rstrip(".")
                    i = j
                    continue
                if t in _RIENG and sau not in SAU_NOI and not (i and tu[i - 1].casefold() in ("st", "saint", "san", "king", "prince", "queen", "princess")) and not re.search(r"(?:St\.|Saint) $", chu[max(0, m.start() - 7):m.start()]):
                    yield tu[i]
            elif i + 1 < len(tu) and (am := _so_am(tu[i])):   # họ đứng cuối: Tai Man Chan, Siu-ming Wong
                j = i + 1
                if am == 1 and j + 1 < len(tu) and _so_am(tu[j]) == 1:
                    am, j = 2, j + 1
                if am > 1 and j < len(tu) and tu[j].casefold() in ca_hai and gon(" ".join(tu[i:j + 1])).replace("-", " ") not in DIA_DANH_HK and not (j + 1 < len(tu) and tu[j + 1].casefold() in SAU_NOI) and not truoc_noi:
                    yield " ".join(tu[i:j + 1])
                    i = j + 1
                    continue
            i += 1


_SO_CHU = set("one two three four five six seven eight nine ten beta lite plus pro".split())   # "Mark Two" là đời máy
_ANH_HAI, _RIENG = {x.casefold() for x in TEN_ANH_HAI_NGHIA}, {x.casefold() for x in TEN_ANH}
_TAP_HO = {x.casefold() for x in HO_HOA_RO}, {x.casefold() for x in HO_HOA_NGHI}, {x.casefold() for x in HO_HOA_KEP}, _RIENG | _ANH_HAI


def _la_han(c):
    return "\u3400" <= c <= "\u9fff"


def _mot_ten_han(chu, i, chac=True):
    """Tên chữ Hán bắt đầu ở vị trí i. Tên có hai hay ba chữ, nên nhìn chữ đứng sau để cắt đúng. chac=False thì sau tên phải là dấu ngắt hoặc chữ nối."""
    m = (_TEN_HAN_NHAN if chac else _TEN_HAN).match(chu, i)
    if not m or chu.startswith(KHONG_HAN, i):
        return None
    ngat = lambda j: j >= len(chu) or not _la_han(chu[j]) or bool(_NOI_HAN.match(chu, j))  # noqa: E731
    dai = m.end()
    if ngat(dai):
        return chu[i:dai]
    if dai - i > 2 and ngat(dai - 1):
        return chu[i:dai - 1]
    return chu[i:dai] if chac else None


_NGOAC = re.compile(r" ?[(（][^()（）\n]{0,20}[)）]")


def _day_han(chu, i, chac):
    """Các tên chữ Hán nối nhau bằng dấu phẩy, dấu cách hay 和, bắt đầu từ vị trí i. Trả (tên, vị trí hết)."""
    ra = []
    while ten := _mot_ten_han(chu, i, chac and not ra) or ra and (m := _TEN_HAN_NHAN.match(chu, i)) and _mot_ten_han(m[0], 0) == m[0] and (m.end() >= len(chu) or not _la_han(chu[m.end()]) or _NOI_HAN.match(chu, m.end())) and m[0]:
        ra.append(ten)
        i += len(ten)
        if n := _NGOAC.match(chu, i):
            i = n.end()
        if not (n := _NGAN_HAN.match(chu, i)):
            break
        i = n.end()
    return ra, i


def _han(chu):
    for m in _HAN_GOI.finditer(chu):
        if not m[1].startswith(KHONG_HAN):
            yield m[1]
    for m in _VAI_TRUOC_HAN.finditer(chu):
        yeu = m[0][0] in "由感"
        ds, het = _day_han(chu, m.end(), not yeu and m[0][-1] in " :：|")
        if not yeu or len(ds) > 1 or _SAU_HAN.match(chu, het):
            yield from ds
    for m in _TEN_HAN.finditer(chu):   # 陳大文負責開發
        if (m.start() == 0 or not _la_han(chu[m.start() - 1])) and (ten := _mot_ten_han(chu, m.start(), False)) and _SAU_HAN.match(chu, m.start() + len(ten)):
            yield ten


_O_TEN, _DONG_HAN = re.compile(rf"{_CHU_TEN}(?: {_CHU_TEN}){{0,4}}"), re.compile(rf"\W*(?:\d+\W+)?({HAN}{{2,4}})(?!{HAN})")


def _khoi_dong(chu):
    """Danh sách mỗi dòng một tên, đứng dưới một đầu đề như "Our team" hay 團隊成員, và cột tên trong bảng."""
    dong = chu.split("\n")
    dang, cot, tron, han_lien = False, None, 0, []
    for d in dong:
        o = [x.strip() for x in d.split("|")]
        if len(o) > 1 and any(_COT_TEN.fullmatch(x) or _COT_TEN_NGHI.fullmatch(x) and _COT_NGUOI.search(d) for x in o):
            cot, dang, tron = next(i for i, x in enumerate(o) if _COT_TEN.fullmatch(x) or _COT_TEN_NGHI.fullmatch(x)), False, 0
            continue
        if cot is not None:
            if len(o) < 2:
                cot = None
            elif cot < len(o):
                x = o[cot]
                if (k := _mot_ten_han(x, 0)) and k == x or _O_TEN.fullmatch(x) and _giong_ten(x):
                    yield x
        if _BANG_TRON.match(d.strip()):
            tron = 15
            continue
        if tron:
            tron -= 1
            if (m := _HANG_TRON.match(d)) and _giong_ten(m[1]):
                yield m[1]
        h = _DONG_HAN.match(d)
        ten_han = h[1] if h and _mot_ten_han(h[1], 0) == h[1] else None
        if _DAU_DE.fullmatch(d):
            dang = True
            continue
        if dang:
            if ten_han:
                yield ten_han
            elif (m := _DONG_TEN.match(d)) and _giong_ten(m[1]):
                yield m[1]
            elif d.strip():
                dang = False
        han_lien = [*han_lien, ten_han] if ten_han and len(ten_han) > 2 and not re.search(r"\w", d[h.end():]) else []
        if len(han_lien) > 2:
            yield from han_lien


def _la_tieu_de(chu, i):
    """Dòng chứa vị trí i viết hoa từng chữ, từ bốn chữ trở lên."""
    dau, cuoi = chu.rfind("\n", max(0, i - 160), i) + 1 or max(0, i - 160), chu.find("\n", i, i + 160)
    tu = re.findall(r"[^\W\d_]+", chu[dau:cuoi if cuoi > 0 else i + 160])
    return len(tu) > 3 and all(t[0].isupper() for t in tu)


_SAU_LA_TEN, _TU_TRUOC, _UNG_VIEN_DAU = re.compile(rf" {_TU}"), re.compile(rf"{_TU} $"), re.compile(rf"{_UNG_VIEN}{_CUOI}")
_TRONG_NGOAC = re.compile(rf"([A-Za-z][A-Za-z\-, ]{{1,40}}?) ?[(（] ?({HAN}{{2,4}}) ?[)）]"), re.compile(rf"(?<!{HAN})({HAN}{{2,4}}) ?[(（] ?([A-Za-z][A-Za-z\-, ]{{1,40}})[)）]")


# Cụm viết hoa có dáng tên người mà không bao giờ là người. Quận ở Hong Kong viết theo âm Hán Việt thì chỉ tính khi không có chữ hoa nào nối thêm.
_KHONG_LA_NGUOI = re.compile(rf"(?<!\w)(?:Trường Đại(?= [Hh]ọc)|Quý(?= (?:\d|[IVX]+(?!\w)))|Liên (?:Hợp|Hiệp) Quốc|(?:Quan Đường|Sa Điền|Loan Tử|Tây Cống|Vượng Giác|Trung Hoàn|Đồng La Loan|Hoàng Đại Tiên|Du Ma Địa|Tiêm Sa Chủy|Quỳ Dũng|Thuyên Loan|Tương Quân Áo|Thạch Hạp Vĩ)(?! [{_HOA}]))(?!\w)")


def tim(chu):
    """Các tên người thấy trong chữ, viết như trong tệp sau khi dọn dấu cách."""
    goc_chu = chu
    ra = {t for t in _ten_mang(_VO_HINH.sub("", unicodedata.normalize("NFKC", chu)))}
    chu = _KHONG_LA_NGUOI.sub(lambda m: m[0].lower(), _HO_CUOI_DONG.sub(r"\1 ", _sach(_THE_HTML.sub("", chu))))
    dat = bytearray(len(chu))   # 1 là chữ thuộc một địa danh: "Ma Tei" trong "Yau Ma Tei" không phải người họ Ma
    for m in _NOI_HK.finditer(chu):
        if not (m[0][:2].casefold() in ("bà", "ôn") and _SAU_LA_TEN.match(chu, m.end())):   # "Bà Triệu Thị Mỹ" là người
            dat[m.start():m.end()] = b"\1" * (m.end() - m.start())
    for m in _LIEN_HOA.finditer(chu):
        tu = re.findall("[A-Z][a-z]+", m[2])
        if all(t.casefold() in TEN_KHONG_DAU for t in tu):
            ra.add(" ".join([m[1], *tu]))
    for m in _VIET.finditer(chu):
        truoc = re.search(r"([^\W\d_]+) $", chu[max(0, m.start() - 12):m.start()])
        ten = "" if dat[m.start()] or truoc and f"{truoc[1]} {m[0].split()[0]}".casefold() in DUOI_HO and truoc[1][0].isupper() and _la_tieu_de(chu, m.start()) else _dung(m[0])
        # Họ còn là chữ thường gặp thì phải có ít nhất ba chữ, hoặc chữ sau không nằm trong nhóm hay đi kèm.
        if ten and not ten.isascii() and ten.split()[0].capitalize() not in _CHAC and not any(gon(t) in TEN_KHONG_DAU for t in ten.split()[1:]) and (len(ten.split()) == 2 or _la_tieu_de(chu, m.start())):   # "Trang Giải thưởng"
            continue
        if ten and (ten.split()[0].capitalize() in _CHAC or len(ten.split()) > 2 or not ten.isupper()) and not _TRUOC_NOI.search(chu[max(0, m.start() - 25):m.start()]):
            ra.add(ten)
    for mau in (_VIET_HIEM, _VIET_HIEM_KD):
        for m in mau.finditer(chu):
            tu = m[0].split()
            if (k := _TU_TRUOC.search(chu[max(0, m.start() - 12):m.start()])) and k[0].strip().capitalize() in _HO_VIET:   # đã nằm trong một tên dài hơn
                continue
            if not dat[m.start()] and all(gon(t) in TEN_KHONG_DAU or gon(t) in TEN_DEM and i < len(tu) - 1 for i, t in enumerate(tu[1:], 1)) and _dung(m[0]) == m[0] and gon(m[0]) not in _NOI and not _TRUOC_CHO.search(chu[max(0, m.start() - 25):m.start()]) and not _la_tieu_de(chu, m.start()):
                ra.add(m[0])
    for m in _CHU_LOT.finditer(chu):
        if not dat[m.start()] and (ten := _dung(m[0])) and len(tu := ten.split()) > 2 and (tu[1] != "Thi" or all(gon(t) in TEN_KHONG_DAU for t in tu[2:])):
            ra.add(ten)
    for m in _DAN_TOC.finditer(chu):
        tu = m[0].split()
        n = next((i for i, t in enumerate(tu) if i and (t.casefold() in KHONG or t.isascii() and _la_thuong(t.casefold()))), len(tu))
        if not dat[m.start()] and (n > 1 or m[0][1] in "'’ʼ"):
            ra.add(" ".join(tu[:n]))
    for m in _CO_HAT.finditer(chu):   # Nur Aisyah binti Rahman, Ludwig van Dijk
        truoc, sau = m[1].split(), m[3].split()
        truoc = truoc[next((i for i in range(len(truoc), 0, -1) if truoc[i - 1].casefold() in _THUONG_HET), 0):]
        sau = sau[:next((i for i, t in enumerate(sau) if t.casefold() in _THUONG_HET), len(sau))]
        if truoc and sau and not dat[m.start()] and truoc[-1].casefold() not in KHONG_HAT and not _TRUOC_CHO.search(chu[max(0, m.start() - 25):m.start()]):
            ra.add(" ".join([*truoc, m[2], *sau]))
    ra.update(_thuong_canh_vai(chu))
    ra.update(_ten_url(goc_chu))
    for m in _KHONG_DAU.finditer(chu):
        tu = m[0].split()
        n = next((i for i, t in enumerate(tu[1:], 1) if t.casefold() not in TEN_KHONG_DAU), len(tu))
        if n > 2 and (ten := _dung(" ".join(tu[:n]))):
            ra.add(ten)
    ra |= {t for t in _latin(chu) if gon(t).replace("-", " ") not in DIA_DANH_HK}
    ra.update(_han(chu))
    ra.update(_khoi_dong(chu))
    for mau in (_TEN_ROI_VAI, _TEN_ROI_VIEC, _BOI):
        ra |= {x for m in mau.finditer(chu) if (x := _BO_XUNG.sub("", m[1])) and _giong_ten(x) and x.casefold() not in TO_CHUC and not _NOI_HK.match(x)}
    ra |= {ten for m in _TEN_SAU_VAI.finditer(chu) if (ten := _dau_ten(m[1]))}
    ra |= {m[1] for m in _GOI_SAU_VAI.finditer(chu) if _giong_ten(m[1]) and _la_ten(m[1])}
    for m in _GOI.finditer(chu):
        if dat[m.start()] or m[0][0].isupper() and _TRUOC_CHO.search(chu[max(0, m.start() - 25):m.start()]):   # chợ Bà Chiểu
            continue
        tu = m[1].split()
        while tu and tu[-1].lower() in KHONG and not (len(tu) == 1 and tu[0].capitalize() in _CHAC):   # "chú Lâm" là tên, "Lâm nghiệp" thì không
            tu.pop()
        if tu and (tu[0].lower() not in KHONG or tu[0].capitalize() in _CHAC) and not _TU_TRUOC.search(chu[max(0, m.start() - 30):m.start()]) and not gon(" ".join(tu)).startswith(_NOI):
            ra.add(" ".join(tu))
    for m in _NHAN.finditer(chu):
        if re.search(r"(?:project|product|team|app|school|company|file|user|brand|domain|event|course|tên|dự án|sản phẩm) $", chu[max(0, m.start() - 12):m.start()], re.I) and m[0].lower().startswith("name"):
            continue   # "Project name:" là tên dự án
        chac = bool(_NHAN_NGUOI.match(m[0].strip()))
        # sau nhãn là một tên, hoặc một danh sách tên cách nhau bằng dấu phẩy
        for x in re.split(r"[,;，；、/&|]| and | và ", chu[m.end():m.end() + 400].split("\n", 1)[0]):
            x = re.sub(r"^\W+", "", x.strip())
            if k := _mot_ten_han(x, 0):
                ra.add(k)
            if (k := _TEN_NHAN.match(x)) and (ten := _dung(k[0]) or (k[0] if "-" in k[0] else "")):
                ra.add(ten)
            elif (k := _UNG_VIEN_DAU.match(x)) and _giong_ten(k[0]):
                ra.add(k[0])
            elif ten := _ten_thuong(x, chac):
                ra.add(ten)
    ra.update(_han_them(chu))
    ra |= {m[2] for m in _HAN_KE.finditer(chu) if (m[1] in ra or m[1][:-1] in ra) and not re.match(KHONG_GOI_HAN2, m[2]) and not m[2].startswith(KHONG_HAN)}
    ra |= _cung_danh_sach(chu, ra)
    ra |= {t for t in _ngu_canh(chu, dat) if not _ten_don_viet(t) or t in TEN_VIET_MOT}
    dong = [m[1] if (m := _NHAN_TEN.match(d.strip())) else None for d in chu.split("\n")]
    cau = [x for d in _HET_CAU.split(chu) if d and (x := d.rsplit(": ", 1)[-1]) and _TACH.search(x)]
    for _ in range(2):   # tên mới nhận ra lại cho biết thêm mục bên cạnh
        ra |= {t for t in _lan(dong, cau, ra) if not _ten_don_viet(t) or t in TEN_VIET_MOT}
    cau_sp = {" ".join(tu[:n]) for m in _SAN_PHAM.finditer(chu) for tu in [m[1].split(" ")] for n in range(1, len(tu) + 1)}
    ra = {t for t in ra if _co_ho(t) or t not in cau_sp and not _la_san_pham(t, chu)}
    # Chan Tai Man (陳大文), 陳大文 (Chan Tai Man)
    for m in _TRONG_NGOAC[0].finditer(chu):
        if any(m[1].endswith(" ".join(m[1].split()[-n:])) and " ".join(m[1].split()[-n:]) in ra for n in range(1, 6)):
            ra.add(m[2])
    for m in _TRONG_NGOAC[1].finditer(chu):
        if m[2].strip() in ra:
            ra.add(m[1])
    return {t for t in ra if len(t) > 1}


def _co_ho(t):
    """Tên có họ Việt, họ Hoa hay tên gọi tiếng Anh quen thì vẫn là tên người dù đứng sau chữ "dự án"."""
    tu = t.split()
    return bool(re.search(HAN, t)) or not t.isascii() or len(tu) < 2 and gon(t) in TEN_KHONG_DAU or tu[0].capitalize() in _HO_VIET or tu[-1].casefold() in HO_VIET_CUOI or any(x.casefold() in _TAP_HO[0] or x.casefold() in _RIENG for x in tu)


_SP_TRUOC = re.compile(r"(?i)(?<!\w)(?:the|a|an|open|using|use|install|run|launch|download|dùng|mở|chạy|cài|cài đặt|bản|app|ứng dụng|máy chủ|cửa sổ|dự án|sản phẩm|phần mềm|nền tảng) $")
_SP_SAU = re.compile(r" (?i:app|server|window|project|platform|website|prototype|kit|device|v?\d|lets|allows|turns|reads aloud|helps (?:children|students|teachers|users|people|parents|families|schools|them|you|learners|patients|kids|the)|giúp|là một|là ứng dụng|cho phép)(?!\w)|"
                     r" is (?:an?|the) (?!(?:[a-z\-]+ ){0,3}(?:student|teacher|member|year|form|senior|junior|parent|nurse|volunteer|leader|lead|captain|founder|designer|developer|engineer|mentor|artist|coder|programmer|coach|doctor|friend|tutor|mother|father|person|one)(?!\w))")


def _la_san_pham(t, chu):
    """Tên lạ mà cả hồ sơ dùng như tên một sản phẩm: "open Medaka", "the Medaka server"."""
    i = chu.find(t)
    while i >= 0:
        het = i + len(t)
        if not chu[het:het + 1].isalnum() and _SP_TRUOC.search(chu[max(0, i - 12):i]) or not chu[i - 1:i].isalnum() and _SP_SAU.match(chu, het):
            return True
        i = chu.find(t, het)
    return False


_MUC_TEN = re.compile(rf"[\W\d]*({_TU}(?: {_TU}|-[A-Za-z][a-z]+){{1,3}})(?= ?(?:[-–|:(（,;]|$))")


def _cung_danh_sach(chu, da_co):
    """Một dòng hay một mục đã là tên người thì các dòng, các mục nằm sát bên có dáng tên người cũng là tên người."""
    dau = lambda x: (m := _MUC_TEN.match(x)) and m[1]  # noqa: E731
    ra, nhom = set(), [[*re.split(r"[,;，；、|]| and | và |&", d.split(":", 1)[-1])] for d in chu.split("\n")] + [chu.split("\n")]
    for ds in nhom:
        ten = [dau(x.strip()) for x in ds]
        la = [bool(t) and t in da_co for t in ten]
        for chieu in (range(len(ds)), range(len(ds) - 1, -1, -1)):   # lan từ tên đã biết ra hai phía, gặp mục không giống tên thì dừng
            dang = False
            for i in chieu:
                if la[i]:
                    dang = True
                elif dang and ten[i] and _dung(ten[i]) == ten[i] and _giong_ten(ten[i]):
                    ra.add(ten[i])
                else:
                    dang = False
    return ra


# --- Danh sách người, cách gọi, chào và ký thư

_THUONG_HET = THUONG_ANH | THUONG_GON | CHU_ANH | DAT_NUOC | set(KHONG)
_DUOI_THUONG = re.compile(r"(?:tion|sion|[^e]ment|ness|able|ible|ful|less|tive|ous|ical|ology|ware|board|book|[a-z]{4}ing|[a-z]{4}ted)$")
_BO_XUNG = re.compile(r"^(?:Anh|Chị|Thầy|Cô|Bạn|Em|Ông|Bà|Chú|Bác|Dì|Cậu|Mr|Ms|Mrs|Miss|Dr|Prof) (?=\S)")   # "Anh An trình bày": chỉ An là tên
_CUM_TEN = rf"{_CHU_TEN}(?: {_CHU_TEN}){{0,3}}"
_XUNG = r"(?:(?:our|the|my|and|both|students?|teachers?|mentors?|volunteers?|mr|ms|mrs|miss|dr|prof|professor|anh|chị|em|bạn|các bạn|hai bạn|ba bạn|thầy|cô|chú|bác|ông|bà)\.? )*"
_VIEC_LAM = r"(?:written|signed|prepared|presented|created|developed|designed|authored|led|taught|founded|co-founded|submitted|reviewed|approved|mentored|tested|built|made|coded|drawn|filmed|edited|reported|soldered|translated|narrated|illustrated|photographed|recorded|supervised|assembled|researched|run|voiced|proofread|compiled|introduced|recommended|coached|advised|guided|joined|supported|assisted|colou?red|inked|painted|composed|performed|sung|played|modelled|chaired|organi[sz]ed|managed|handled|checked|audited|verified|witnessed|nominated|sewn|maintained|scripted|animated|directed|produced|shot|taken|captured|debugged|programmed|invented|started|proposed|suggested|explained|given)"
_NGUOI_DS = r"(?:team ?mates?|(?:team|core|committee|crew|student|founding|club) members?|members?|(?:co-?)?founders?|authors?|developers?|designers?|volunteers?|mentors?|judges?|classmates?|friends|colleagues|advis[eo]rs?|teachers|students|organi[sz]ers?|contributors?|speakers?|presenters?|interviewees|helpers|participants|credits)"
_MO_DS = re.compile(rf"(?<![\w\-])(?i:{_VIEC_LAM} by:?|{_NGUOI_DS} ?(?:(?:today )?(?:are|were|include[sd]?|including|consists? of|such as|namely) ?[:：]?|[:：\-–])|(?:team|group|squad|crew|committee|we) (?:(?:is|are|was|were) made up of|consists? of|comprises|includes?|is|are|members? are) ?:?|"
                    r"(?:special |many |sincere |our )?(?:thanks|gratitude|credit|kudos) (?:also )?(?:go(?:es)? )?to|we (?:would like to |also |sincerely )*thank|(?:on behalf of|guidance of|supervision of|together with|along with|joined by|work(?:ed|ing)? with|recommend|nominate|congratulate|interviewed|supervised|have known|has known) ?|my name is|i am|i['’]m|"
                    r"(?:thành viên|nhóm tác giả|tác giả|ban tổ chức|đội ngũ|đội thi|đội|nhóm|tổ|cộng sự|nhân sự)(?: [^\s:,.;]+){0,3}?(?: ?(?:bao gồm|gồm(?: có)?|gồm \S+ (?:bạn|người|thành viên))| (?:là|có)| ?:) ?:?|(?:cảm ơn|cám ơn|tri ân|cùng với|phối hợp với|hướng dẫn của|do|bởi|nhờ)(?: (?:hai|ba|các|bốn))?(?: bạn)?|(?:tôi|em|mình|tên (?:em|tôi|mình)|con|cháu) (?:tên )?là|(?:chúng (?:em|tôi|mình|ta)) (?:là|gồm)(?: [^\W\d]+ (?:bạn|người|thành viên))?:?|(?:i|we|she|he|have|has|had|who) (?:also |first |have |had )?(?:taught|coached|mentored|met|known|supervised|nominated|recommended|thank)|(?:youngest|oldest|newest|third|fourth|fifth|founding|team|class|our|my|his|her) (?:member|teacher|mentor|founder|leader|captain|adviser|advisor|student|friend|colleague|classmate|son|daughter|mother|father|mum|dad|sister|brother|grandmother|grandfather|neighbour|principal),)[ \n](?=[^\W\d_a-z])")
_CHAO = re.compile(rf"(?m)(?:^|(?<=[.!?\"“:] )|(?<=[\"“]))(?i:dear|hi|hello|hey|good (?:morning|afternoon|evening),?|from ?:|to ?:|cc ?:|attn ?:?|chào|xin chào|thân gửi|kính gửi|thân chào|gửi|thưa|chúc mừng|congratulations,?|thanks,?|thank you,?|cheers,?|regards,|trân trọng,|thân mến,)(?: (?i:both|mr|ms|mrs|miss|dr|prof|professor|anh|chị|em|bạn|thầy|cô|chú|bác|ông|bà)\.?)* (?={_CUM_TEN} ?(?:[,，!:;.\n&/(（<]| and | và |$))")
_KY = re.compile(r"(?im)^\W*(?:(?:with )?(?:(?:best|kind|kindest|warm|warmest|many)(?: (?:regards|wishes|thanks))?|regards|yours (?:sincerely|faithfully|truly)|sincerely(?: yours)?|cheers|thank you(?: very much| so much)?|thanks(?: so much| again)?|respectfully|warmly)|trân trọng(?: kính chào| cảm ơn)?|thân mến|thân ái|kính thư|thân|cảm ơn|此致|敬禮|敬礼|祝好|謝謝|谢谢|謹啟|敬上)[^\w\n]*\n\s*(?:\W*敬[禮礼]\W*\n\s*)?")
_TACH = re.compile(r" ?(?:[,，、;；/|&+•·]|(?<!\w)(?:and|và|cùng|với|with|plus|as well as|along with|or)(?!\w)|[和與与及跟]) ?")
_HET_CAU = re.compile(r"(?<=\w\w\w)(?<!Prof)[.!?](?= |$)|[。！？\n]|(?<=[)）])\.")
_GOI_THAN = re.compile(rf"(?<![\w\-])(?:(?:Uncle|Auntie|Aunty|Aunt|Granny|Grandma|Grandpa|Sifu|Coach|Brother|Sister|Madam) ({_CHU_TEN}(?: {_CHU_TEN})?)|Ah[ \-]([A-Z][a-z]+)|({_CHU_TEN}) (?:Sir|sir|Sifu)(?!\w))(?!\w)")
_SAN_PHAM = re.compile(rf"(?i:project|app|product|called|named|website|platform|tool|system|prototype|introducing|brand|dự án|sản phẩm|ứng dụng|phần mềm|trang web|tên là|mang tên|có tên|gọi là|nền tảng|công cụ|project name|title|app name) ?[:：\-–]? ?[\"“'‘]?({_CUM_TEN})")
_TEN_LOP = re.compile(rf"(?<!\w)({_CUM_TEN}) ?[,(（\-–|] ?(?i:(?:from |a )?(?:form|year|grade|class|secondary|primary|lớp|khối|s|f)\.? ?(?:\d|one|two|three|four|five|six))(?![a-z])")
_NHAN_VIEC = re.compile(rf"(?m)(?:^|(?<=[\s(\[•|,;]))(?i:(?:phụ trách|thiết kế|lập trình|nội dung|âm thanh|hình ảnh|quay phim|dựng phim|kịch bản|thuyết trình|kiểm thử|biên tập|biên dịch|vẽ|minh họa|viết bài|giám khảo|khách mời|diễn giả|mc|người dẫn|hậu cần|tài chính|truyền thông|đối ngoại)(?: [^\W\d_]+){{0,3}}|(?:design|video|photos?|slides?|research|script|testing|editing|art|artwork|music|voice(?:-?over)?|narration|illustrations?|translation|coding|programming|outreach|finance|writing|presenter|speaker|guest|host|interviewer|interviewee|reporter|prepared for|nominee|applicant|student|teacher|parent|tutor|coach)s?) ?[:：\-–|] ?({_CUM_TEN})(?= ?(?:$|[,，;(（|.]))")
_VAI_DONG = re.compile(rf"\W*(?:[\w&/\-]+ ){{0,4}}(?i:{_VAI_SAU}|manager|officer|director|principal|professor|lecturer|analyst|editor|artist|producer|specialist|assistant|consultant|scientist|writer|intern)(?i:s)?(?: ?(?:[,|(（/&\-–:•]| of | at | and ).*)?$|\W*(?:{VAI_HAN})[^。，]{{0,12}}$")
_VIET_MOT = re.compile(rf"(?:(?<=^)|(?<=[.!?:;,\n] )|(?<=\n)|(?<= và )|(?<= còn )|(?<= rồi ))({'|'.join(sorted(TEN_VIET_MOT, key=len, reverse=True))}) (?=(?:phụ trách|đảm nhận|lo |trình bày|chia sẻ|cho biết|lập trình|thiết kế|viết|dạy|vẽ|quay|dựng|soạn|kiểm thử|nói|kể|hướng dẫn|chịu trách nhiệm|học lớp|là (?:trưởng|thành viên|người|bạn|học sinh|sinh viên)|sẽ|đã|đang|làm|quản lý|phỏng vấn|thu âm|gửi|nhận))")
_AM_VIET = re.compile(r"(?:ngh?|nh|kh|gh?|th|tr|ch|ph|gi|qu|[bcdhklmnrstvx])?[aeiouy]{1,3}(?:ch|ng|nh|[cmnpt])?")   # một âm tiết tiếng Việt bỏ dấu: "Vuon Chu" là tên dự án
_SAU_HANG = set("centre center club team award awards festival conference programme program bank app robot machine model method test scale index theorem effect syndrome algorithm framework protocol library api sdk pro plus foods restaurant cafe shop store airlines motors group system platform network media press news games studio studios labs technologies solutions software engine edition series prize cup challenge competition fellowship scholarship lecture hall wing house court".split())
_VIET_TAT = re.compile(r"(?<![\w.])(?:[A-Z]\. ?){1,3}([A-Z][a-z]{2,})(?!\w)")
_RIENG_NGUOI = re.compile(rf"(?<!\w)({_CUM_TEN})(?:['’]s (?:mother|father|mum|dad|parents?|son|daughter|sister|brother|grand\w+|family|teacher|class(?:mates?)?|idea|story|drawings?|essay|design|work|code|speech|team|notes?|help|voice|patience|kindness|curiosity)|,? (?:and (?:I|her|his) |who (?:is|was|has|joined|leads|teaches|studies|handles)|will (?:call|email|send|meet|join|present|lead|help|speak|bring|attend|be (?:there|joining|presenting|our))|kindly |volunteers |is (?:our|my|his|her) |was (?:my|our) |(?:said|told|smiled|laughed|recalled|admitted|added)(?!\w)))")
_VIET_GIUA = re.compile(rf"(?<!\w)([{_THUONG}]+) ({'|'.join(sorted(TEN_VIET_MOT, key=len, reverse=True))})(?!\w)")
_SAU_TEN_VIET = re.compile(rf"(?:{VIEC}|{VIEC_PHU}|thi|cung|khong|vi|khi|de|o|tai|tu|trong|bi|vua|van|nay|cho|nen|ma|nhu|hay|chua|moi|tuoi|lop|lam)")
_VIET_HAI = re.compile(rf"(?<!\w)[{_THUONG}]+,? ([{_HOA}][{_THUONG}]+ [{_HOA}][{_THUONG}]+)(?! ?[{_HOA}])(?!\w)")   # giữa câu: "ý tưởng của Hải Yến"
_HOC_VI = re.compile(rf"(?<!\w)({_UNG_VIEN}),? \(?(?:Ph\.?D|M\.?D|MBE|JP|BBS|MEd|M\.?Sc|B\.?Sc|BA|MA|EdD|MPhil|DPhil|RN|FRSA)(?!\w)")
_NHO_THUONG = re.compile(r"(?<!\w)(?:nguyễn|huỳnh|nguyen)((?: [^\W\d_]+){1,3})")
_HAN_BA = re.compile(rf"(?:{HO_HAN_KEP}){_G}{{1,2}}|[{HO_HAN}{HO_HAN_BA}]{_G}{_G}")
_HAN_THAN = re.compile(rf"(?!{KHONG_TEN_HAN})阿{_G}|(?:(?<!{HAN})|(?<=[由和與与及跟問请請叫的員员工師长長]))(?![{KHONG_GOI_HAN}]){_G}(?:姐|哥|嫂|仔|姨|叔|伯)(?!{HAN}?[姐哥])|(?<!{HAN})小(?!心|康|月|一|雪){_G}(?=同學|同学|老師|负责|負責|表示|說)")
_HAN_HAI = re.compile(rf"(?:(?<!{HAN})|(?<=[由和與与及跟])){_G}{{2}}(?=負責|负责|擔任|担任|表示|認為|认为|主理|建議|覺得|設計|繪畫|拍攝|編寫|錄音|剪接|撰寫|同學|同学|說|自小|從小|喜歡|喜欢|熱愛|擅長|媽媽|妈妈|爸爸|父親|母親|的(?:媽媽|爸爸|父母|母親|父親|家長|老師|同學)|告訴|笑說|補充|和我|提議|獨力|今年\d|現年|就讀)")
_HAN_HIEM = re.compile(rf"[{HO_HAN_HIEM}]{_G}{_G}(?={SAU_HAN})")   # 主任簡, 護士長畢: họ trùng chữ thường thì sau tên phải là chức danh hay việc làm
_HAN_KE = re.compile(rf"(?=((?:{HO_HAN_KEP}){_G}{{1,2}}|{HAN}{_G}{{1,2}}) ?(?:同埋|仲有|以及|還有|还有|[、和與与及跟同]) ?({_G}{{2}})(?=[上下今昨明去一都也就會会在將将曾每輪轮最先後后來来到幫帮教用做想話话講讲寫写拍畫画]|(?!{HAN})))")   # 梁家輝同埋嘉欣
_HAN_BA_NHAN = re.compile(rf"(?:(?<!{HAN})|(?<=[是由和與与及為为]))[{HO_HAN_NHAN}]{_G}{_G}(?={SAU_HAN}|(?!{HAN}))")
_MO_HAN = re.compile(rf"(?:(?:{VAI_HAN}|團隊|团队|小組|小组|隊伍|队伍|本隊|我們|我们|名單|名单)(?:們|们)?(?:名單|名单|介紹|介绍)?(?:共?有(?:[一二三四五六七八九十兩两\d]+[人名位]?)?|包括了?|包含|分別[是為]|分别[是为]|[為为是由])|由|感謝|感谢|鳴謝|鸣谢|多謝|邀請了?|邀请了?|推薦|推荐|提名|恭喜|祝賀|訪問了?|聯同|联同|連同|成員|[:：]) ?[:：，,]? ?")
_CHAO_HAN = re.compile(rf"(?m)(?:親愛的|亲爱的|(?<!{HAN})嗨|你好|Dear|Hi|Hello|致|我叫|我是|名叫|本人) ?({HAN}{{2,3}})(?= ?(?:[,，:：!！。、（(\n]|同學|同学|，|$))")


@lru_cache(maxsize=1 << 14)
def _la_thuong(x):
    """Chữ thường gặp, kể cả dạng thêm đuôi hay tiền tố: plans, reopen, planned, making."""
    if x in _THUONG_HET or len(x) < 5:
        return x in _THUONG_HET
    goc = [x[:-1] if x[-1] == "s" else "", x[2:] if x[:2] in ("re", "un") and len(x) > 5 else "", *((x[:-n], x[:-n] + "e", x[:-n - 1]) for n, duoi in ((2, ("er", "or", "ed", "ly", "es")), (3, ("ing",))) if x.endswith(duoi))]
    return any(g in _THUONG_HET for y in goc for g in (y if isinstance(y, tuple) else (y,)) if len(g) > 2) or x.endswith("ies") and x[:-3] + "y" in _THUONG_HET


@lru_cache(maxsize=1 << 14)
def _chu_ten(t):
    """Một chữ viết hoa đầu có thể là một phần tên người: không phải chữ thường gặp, tên nước, tên hãng, chữ Việt thường."""
    k, g = t.casefold(), gon(t)
    if k in _TAP_HO[3] and len(k) > 2:
        return True
    if len(t) < 2 or re.search(r"\d", t) or re.search(r"[^\W\d_A-ZĐ][A-Z]", t) and not re.match(r"(?:Mc|Mac|De|Di|La|Le|O['’])[A-Z]", t):
        return False
    if not t.isascii() and len(re.findall(r"[aeiouy]+", g)) < 2:   # một âm tiết có dấu là chữ Việt
        return g in TEN_KHONG_DAU
    return not any(_la_thuong(x) for x in re.split(r"['’\-]", k) + [k]) and not (len(k) > 5 and _DUOI_THUONG.search(k))


@lru_cache(maxsize=1 << 14)
def _cum_ten(x):
    """Phần đầu giống tên người của một cụm viết hoa, một chữ cũng được. Chuỗi rỗng nếu không giống."""
    if _NOI_HK.match(x):
        return ""
    tu = x.split()
    tu = tu[:next((i for i, t in enumerate(tu) if not (_chu_ten(t) or re.fullmatch(r"[A-Z]\.?", t) and i)), len(tu))]
    x = " ".join(tu)
    if not tu or x.casefold() in _KHONG_NGUOI or _O_NOI.match(gon(x)) or gon(x).replace("-", " ") in DIA_DANH_HK or x.isupper() and (len(tu) < 2 or not (tu[0].capitalize() in _HO_VIET or any(t.casefold() in _TAP_HO[0] | _RIENG for t in tu))):
        return ""
    return x


_MUC_DAU, _MUC_CUOI = re.compile(rf"\W*(?i:{_XUNG})({_CUM_TEN})"), re.compile(rf"({_CUM_TEN}) ?(?:[(（][^()（）]*[)）])?\W*$")


def _muc_ten(doan, chac, da_co):
    """Các tên trong một đoạn liệt kê. chac: đoạn đứng sau chữ chỉ dùng cho người ("Built by", "thành viên gồm"). Không chắc thì chỉ lan từ tên đã biết, và chỉ sang mục cùng dạng."""
    muc = _TACH.split(doan)
    ten = []
    for i, x in enumerate(muc):
        dau = _MUC_DAU.match(x)
        cuoi = None if chac or i else _MUC_CUOI.search(x)
        m = cuoi or dau
        t = _cum_ten(m[1]) if m else ""
        kin = bool(t) and (bool(cuoi) or not re.match(r" ?\w", x[m.end(1) - len(m[1]) + len(t):]))   # sau tên không còn chữ nào
        ten.append((t, kin))
    if chac:
        for i, (t, kin) in enumerate(ten):
            if " " in t or t and (kin or i == len(ten) - 1):
                yield t
        return
    la = [t in da_co or any(" ".join(tu[:n]) in da_co for tu in [t.split(" ")] for n in range(2, len(tu))) for t, _ in ten]
    for chieu in (range(len(ten)), range(len(ten) - 1, -1, -1)):
        dang = ""
        for i in chieu:
            t, kin = ten[i]
            if la[i]:
                dang = dang or "nhieu" if " " in t else "mot" if kin else ""
            elif t and dang and (" " in t or dang == "mot" and kin):
                yield t
            else:
                dang = ""


def _ten_don_viet(t):
    return " " not in t and gon(t) in TEN_KHONG_DAU and t.casefold() not in _TAP_HO[3]


_KY_LA, _KY_HAN, _HAI_CHU = re.compile(rf"\W*({_CUM_TEN})(?= ?(?:$|[,，(（|\-–/]))"), re.compile(rf"\W*({HAN}{{2,4}})(?!{HAN})"), re.compile(rf"{_G}{{2}}")
_CUOI_THU, _SAU_NOI, _CAP_AM = re.compile(rf"[.!?…,~)]\W*\n+\W*({_CUM_TEN})\W*$"), re.compile(rf" ?(?:{'|'.join(SAU_NOI)})(?!\w)", re.I), DIA_DANH_HK | AM_KHONG_TEN
_UNG, _VAI_HAN = re.compile(_UNG_VIEN), re.compile(rf"(?:{VAI_HAN})")
_NHAN_TEN = re.compile(rf"\W*[^:：\n]{{2,30}}[:：\-–|] ?({_UNG_VIEN})\W*$")


def _ngu_canh(chu, dat):
    """Tên người nhận ra nhờ câu chữ xung quanh. Tên Việt một âm tiết ("An, Bình và Cường") không trả ở đây, xem _ten_don."""
    for m in _GOI_THAN.finditer(chu):
        x = m[1] or m[2] or m[3]
        if m[3]:
            if x.casefold() in _TAP_HO[0] | _TAP_HO[1]:
                yield x
        elif x.casefold() not in THUONG_GON and (m[2] or _chu_ten(x.split()[0]) or x.casefold() in _TAP_HO[0] | _TAP_HO[1]):
            yield x if len(x.split()) < 2 or _chu_ten(x.split()[1]) else x.split()[0]
    for m in [*_MO_DS.finditer(chu), *_CHAO.finditer(chu)]:
        yield from _muc_ten(_HET_CAU.split(chu[m.end():m.end() + 400], maxsplit=1)[0], True, ())
    for m in _KY.finditer(chu):
        d = chu[m.end():m.end() + 80].split("\n", 1)[0]
        if (k := _KY_LA.match(d)) and _cum_ten(k[1]) == k[1]:
            yield k[1]
        elif (k := _KY_HAN.match(d)) and (_mot_ten_han(k[1], 0) == k[1] or _HAI_CHU.fullmatch(k[1])):
            yield k[1]
    for m in [*_TEN_KEM_VIEC.finditer(chu), *_NHAN_VIEC.finditer(chu)]:
        x = _BO_XUNG.sub("", m[1])
        if _cum_ten(x) == x and (" " in x or x in TEN_VIET_MOT) and (x.isascii() or all(gon(t) in TEN_KHONG_DAU for t in x.split()) or not re.search("[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệịỉĩọỏốồổỗộớờởỡợụủũứừửữựỵỷỹ]", x.lower())):
            yield x
    for m in _HOC_VI.finditer(chu):
        if x := _cum_ten(m[1]):
            yield x
    for m in _CUM.finditer(chu):   # hai, ba chữ viết hoa lạ đứng liền nhau: Rohan Mehta
        tu = m[0].split()
        i = 0
        while i < len(tu):
            j = i
            while j < len(tu) and tu[j].istitle() and _chu_ten(tu[j]):
                j += 1
            x, sau = " ".join(tu[i:j]), tu[j].casefold() if j < len(tu) else (k[1].casefold() if (k := re.match(r" ([A-Za-z]+)", chu[m.end():m.end() + 20])) else "")
            if 1 < j - i < 4 and not all(_AM_VIET.fullmatch(t.casefold()) for t in tu[i:j]) and sau not in SAU_NOI and sau not in _SAU_HANG and x.casefold() not in AM_KHONG_TEN and _cum_ten(x) == x and not _TRUOC_NOI.search(chu[max(0, m.start() - 25):m.start()]) and 1 not in dat[m.start():m.end()]:
                yield x
            i = max(j, i + 1)
    for m in _VIET_TAT.finditer(chu):   # P. Venkataraman
        if _chu_ten(m[1]):
            yield m[0]
    for m in _RIENG_NGUOI.finditer(chu):
        if (x := _BO_XUNG.sub("", m[1])) and _cum_ten(x) == x:
            yield x
    for m in _VIET_GIUA.finditer(chu):   # của Hưng
        if m[1].casefold() not in TRUOC_KHONG_TEN and f"{m[1]} {m[2]}".casefold() not in GHEP and (not (k := re.match(r" ([^\W\d_]+)", chu[m.end():m.end() + 12])) or f"{m[2]} {k[1]}".casefold() not in _GHEP_VIET and k[1].islower() and _SAU_TEN_VIET.fullmatch(gon(k[1]))) and not _la_tieu_de(chu, m.start()):
            yield m[2]
    if _CHAO.search(chu) and (k := _CUOI_THU.search(chu[-200:])) and _cum_ten(k[1]) == k[1]:   # tên ở dòng cuối thư
        yield k[1]
    for m in _CUM.finditer(chu):   # Cheuk Lam, Hoi Yan: hai chữ hay dùng đặt tên ở Hong Kong, không kèm họ
        tu = m[0].casefold().split()
        if len(tu) == 2 and all(x in AM_TEN_HK and x not in THUONG_GON for x in tu) and m[0].istitle() and " ".join(tu) not in _CAP_AM and not _SAU_NOI.match(chu, m.end()):
            yield m[0]
    for m in _VIET_HAI.finditer(chu):
        x = m[1]
        if all(gon(t) in TEN_KHONG_DAU for t in x.split()) and not x.isascii() and x.casefold() not in _GHEP_VIET and gon(x) not in _NOI and not dat[m.start(1)] and not _TRUOC_CHO.search(chu[max(0, m.start(1) - 25):m.start(1)]) and not _la_tieu_de(chu, m.start()):
            yield x
    for m in _TEN_LOP.finditer(chu):
        if _cum_ten(m[1]) == m[1]:
            yield m[1]
    dong = [d.strip() for d in chu.split("\n")]
    for d, sau in zip(dong, dong[1:]):   # tên một dòng, vai trò dòng dưới
        if _VAI_DONG.match(sau) and not re.search(r"[:：]", sau):
            if _UNG.fullmatch(d) and _cum_ten(d) == d and not _VAI_DONG.match(d):
                yield d
            elif _HAI_CHU.fullmatch(d) and _VAI_HAN.match(sau) and not _VAI_HAN.fullmatch(d):
                yield d
    for m in _VIET_MOT.finditer(chu):
        yield m[1]
    for m in _NHO_THUONG.finditer(chu):   # theo lời nguyễn thu trang
        tu = m[1].split()
        n = next((i for i, t in enumerate(tu) if gon(t) not in TEN_KHONG_DAU or t in ("thì", "và", "cùng", "đang", "sẽ")), len(tu))
        n = min(n, 3 if gon(tu[0]) in ("thi", "van") else 2)
        if n > 1 or n and not m[0].isascii():
            yield " ".join([m[0].split()[0], *tu[:n]])


def _lan(dong, cau, da_co):
    """Mục đứng cùng danh sách với một tên đã biết. dong: tên ở các dòng "nhãn: tên" nằm sát nhau; cau: các đoạn liệt kê."""
    for x in cau:
        yield from _muc_ten(x, False, da_co)
    for i, x in enumerate(dong):
        if x and x not in da_co and _cum_ten(x) == x and any(0 <= j < len(dong) and dong[j] and dong[j] in da_co for j in (i - 1, i + 1)):
            yield x


def _ten_don(chu):
    """Tên gọi riêng tiếng Việt trong một danh sách người: "gồm An, Bình và Cường". Chỉ che khi đứng cạnh nhau hay cạnh một việc, vì trùng chữ thường."""
    for m in [*_MO_DS.finditer(chu), *_CHAO.finditer(chu)]:
        for t in _muc_ten(_HET_CAU.split(chu[m.end():m.end() + 400], maxsplit=1)[0], True, ()):
            if _ten_don_viet(t):
                yield t


_VAI_HAN_CUOI, _HAI_CHU_GON = re.compile(rf"(?:{VAI_HAN})$"), re.compile(rf"{_G}{{2}}(?:(?!{HAN})|(?={SAU_HAN}))")
_NGOAC_BO, _HET_CAU_HAN = re.compile(r"[(（][^()（）]*[)）]"), re.compile(r"[。！？\n；;]")


def _het_tu(chu, a):
    """Trước vị trí a là hết một từ: đầu đoạn, dấu câu, chữ nối hay chức danh. Trong 四季美文 thì 季 thuộc từ đứng trước."""
    return a == 0 or not _la_han(chu[a - 1]) or chu[a - 1] in "由和與与及跟同是為为有請请對对給给向叫" or bool(_VAI_HAN_CUOI.search(chu[max(0, a - 5):a]))


def _han_them(chu):
    """Tên chữ Hán: họ quen và hai chữ hay dùng đặt tên; 阿俊, 玲姐; danh sách sau 組員包括."""
    for m in _HAN_BA.finditer(chu):
        a, x = m.start(), m[0]
        if chu.startswith(KHONG_HAN, a) and not _SAU_HAN.match(chu, a + len(x)) or re.match(KHONG_TEN_HAN, x) or chu[max(0, a - 1):a + 1] in KHONG_SAU_HAN or _VAI_HAN_CUOI.search(x) or _NOI_HAN_SAU.match(chu, a + len(x)):
            continue
        if x[0] not in HO_HAN_BA or _het_tu(chu, a):
            yield x
    for m in _HAN_HIEM.finditer(chu):
        if _het_tu(chu, m.start()) and not chu.startswith(KHONG_HAN, m.start()) and not re.match(KHONG_TEN_HAN, m[0]):
            yield m[0]
    for m in _HAN_THAN.finditer(chu):
        yield m[0]
    for m in _HAN_BA_NHAN.finditer(chu):   # 副隊長是苗詩雅
        if not chu.startswith(KHONG_HAN, m.start()) and not re.match(KHONG_TEN_HAN, m[0]):
            yield m[0]
    for m in _HAN_HAI.finditer(chu):   # 雅雯負責旁白
        if not re.match(KHONG_GOI_HAN2, m[0]) and not chu.startswith(KHONG_HAN, m.start()):
            yield m[0]
    for m in _CHAO_HAN.finditer(chu):
        if _mot_ten_han(m[1], 0) == m[1] or _HAI_CHU.fullmatch(m[1]):
            yield m[1]
    for m in _MO_HAN.finditer(chu):
        if not _la_han(chu[m.end():m.end() + 1] or " ") and chu[m.end():m.end() + 1] not in tuple("(（"):   # "http://", "10:30"
            continue
        muc = [_NGOAC_BO.sub("", x).strip() for x in _TACH.split(_HET_CAU_HAN.split(chu[m.end():m.end() + 120], maxsplit=1)[0])]
        co_ho = [_mot_ten_han(x, 0) or "" if i == 0 or _TEN_HAN_NHAN.match(x) else "" for i, x in enumerate(muc)]
        co_ho = [t if t and (x == t or _SAU_HAN.match(x, len(t))) else "" for t, x in zip(co_ho, muc)]
        n = next((i for i, x in enumerate(muc) if not (co_ho[i] or _HAI_CHU_GON.match(x))), len(muc))
        if n > 1 and any(co_ho[:n]):   # đã có một tên đủ họ thì mục cùng danh sách cũng là tên
            for i in range(n):
                yield co_ho[i] or muc[i][:2]


_NOI_HAN_SAU = re.compile(r"[莊界廣场場路街道村邨苑閣大廈中學小站區]")   # tên đường, trường, tòa nhà


_GOI_HO = re.compile(rf"(?<![a-z])(?:miss|mr|mrs|ms|dr)\.? ?([{HO_HAN}{HO_HAN_NHAN}])(?!{HAN})")   # Miss 高


def _ho_goi(g):
    """Họ đứng trước cách gọi: 陳老師, 潘sir, 蔣太. Bỏ qua khi họ là đuôi của một từ thường: 任何老師, 課程主任."""
    for m in _GOI_HO.finditer(g):
        yield m
    for m in _HO_GOI.finditer(g):
        a, sau = m.start(), m[2]
        truoc = g[a - 1:a] if a else ""
        la_han = bool(truoc) and _la_han(truoc)
        ngan = sau in ("太", "生", "伯", "叔", "姨", "嬸")
        if la_han and (g[a - 1:a + 1] in KHONG_SAU_HAN or m[1] in HO_HAN_NHAN and truoc not in "由和與与及向跟請请對对給给是的位有同訪访見见"):
            continue
        if ngan and (la_han and truoc not in "由和與与及向跟請请對对給给問找是的位謝谢了員员工師长長有同兼訪访陪帶带見见" and sau in "太生" and not _VAI_HAN_CUOI.search(g[max(0, a - 4):a]) or m[1] + sau in ("余生", "畢生", "花生", "石生", "方太", "康生")):
            continue
        yield m


@lru_cache(maxsize=16)
def _tim_nho(chu):
    return frozenset(tim(chu))


def _tim_ca_bo(chu):
    """Các lần gọi AI cho một hồ sơ chạy cùng lúc và cùng một bộ chữ: lần đầu tìm, các lần sau đợi rồi dùng lại."""
    with _khoa_tim:
        return _tim_nho(chu)


# --- Che

# Tên gọi riêng chỉ một âm tiết ("An", "Man", "Chan") dễ trùng chữ thường, nên phải nhìn chữ hai bên.
_VIEC_SAU, _VIEC_SAU_PHU = re.compile(rf" (?:{VIEC})(?![a-z\-])|['’]s(?![a-z])"), re.compile(rf" (?:{VIEC_PHU})(?![a-z\-])| ?\(| ?: ?(?=[a-z])")
_GOI_TRUOC = re.compile(r"(?:^|[^a-z0-9])(?:anh|chi|em|ban|co|thay|ong|ba|chu|bac|di|cau|mo|thim|cu|chau|uncle|auntie|aunty|aunt|ah|hi|hello|chao|mr|ms|mrs|miss|dr|prof|sir|ts|ths|truong nhom|nhom truong|doi truong|theo|nho|cam on|gui|by|with|from|thanks to|according to|ask|dear) ?[.:]? $")
_GIUA_CAU = re.compile(rf"(?<![\w'’])(?!(?:in|at|near|the|a|this|each|every|tại|ở|số|tháng) )[{_THUONG}]+,? [\"“(]?$")
_GHEP_KD = {gon(x) for x in GHEP}


@lru_cache(maxsize=1 << 16)
def _gap_chu(c):
    if c == "\n":
        return c
    if c.isspace():
        return " "
    if _VO_HINH.match(c):
        return ""
    return "".join(x for x in unicodedata.normalize("NFKD", c.replace("đ", "d").replace("Đ", "d")).casefold() if not unicodedata.combining(x))


def _gap(s):
    """Chữ thường không dấu để so, kèm vị trí của từng chữ trong chuỗi gốc."""
    g, vt = [], []
    for i, c in enumerate(s):
        for x in _gap_chu(c):
            g.append(x)
            vt.append(i)
    return "".join(g), vt


def _manh(ten):
    return re.findall(r"[a-z]+|\d+", _gap(ten)[0])


class Kho:
    """Nhãn và tên thật của một lần gửi. Chỉ nằm trong bộ nhớ, không ghi ra đâu. ca_bo: chữ của cả bộ hồ sơ, để tên chỉ nhận ra được ở trang khác cũng được che."""

    def __init__(self, chu, ca_bo=""):
        self.nguoc, self._nhan, self._nguoi = {}, {}, {}
        # Trong hồ sơ có sẵn chữ "[person_1]" thì đánh số từ sau đó, để lúc đổi lại không đụng vào chữ của đội.
        self._tu = max((int(m[1]) for m in re.finditer(r"(?:person|id)_(\d{1,6})(?!\d)", chu, re.I)), default=0)
        self._latin, self._han, self._dau, self._tat, self._mang, self._url = {}, set(), set(), {}, {}, {}
        self._goc = _tim_ca_bo(chu) | (_tim_ca_bo(ca_bo) if ca_bo else frozenset())
        for t in sorted(self._goc, key=lambda t: (-len(t.split()), t)):   # tên đầy đủ trước, để tên gọi riêng về đúng người
            if re.search(HAN, t):
                self._han.add(t)
                continue
            m, tu = _manh(t), _sach(t).replace(",", " ").split()
            nguoi = " ".join(sorted(m))
            if len(tu) == 1:
                nguoi = self._tat.get(m[0], self._latin.get(m[0], (t, nguoi)))[1] if m else nguoi
                if t.casefold() in TRUNG_ANH:
                    self._tat.setdefault(m[0], (t, nguoi))
                    continue
            else:
                nguoi = self._latin.get("".join(m), (t, nguoi))[1]   # "Tai Man" đã biết là của Chan Tai Man
            for x in ([m] if len(m) < 3 else [m, m[1:] + m[:1], m[-1:] + m[:-1]]):   # họ đứng trước hay đứng sau
                self._nho("".join(x), t, nguoi)
            if len(tu) > 1:
                self._phan_rieng(tu, m, nguoi)

        for w in [*(w for m in _TEN_DOI.finditer(_sach(chu)) for w in m.groups() if _giong_ten(w)), *_ten_don(_sach(chu))]:
            self._tat.setdefault("".join(_manh(w)), (w, gon(w)))

    def _nho(self, lien, ten, nguoi):
        if lien not in self._latin:
            self._latin[lien] = (ten, nguoi)
            self._dau |= {lien[:k] for k in range(1, len(lien) + 1)}

    def _phan_rieng(self, tu, m, nguoi):
        """Biết chắc một tên đầy đủ thì các phần đủ riêng của nó cũng là người đó: Tai Man, Hoài An, Kwabena, và tay cầm như tmchan."""
        ho = lambda t: t.capitalize() in _HO_VIET or t.casefold() in _TAP_HO[0] | _TAP_HO[1]  # noqa: E731
        k = 2 if " ".join(tu[:2]).casefold() in _TAP_HO[2] and len(tu) > 2 else 1
        dau = ho(tu[0]) or k == 2
        goi = [t for t in (tu[k:] if dau else tu[:-1] if ho(tu[-1]) else []) if t.casefold() not in _TAP_HO[3] and _la_ten(t)]
        rieng = set()
        if len(goi) > 1 and (cap := " ".join(goi[-2:])) and gon(cap) not in DIA_DANH_HK and gon(cap) not in _NOI and cap.casefold() not in _GHEP_CAP:
            rieng.add(cap)
        elif len(goi) == 1 and "-" in goi[0]:   # Siu-ming
            rieng.add(goi[0])
        for w in tu:   # "Priya" đứng một mình ở trang khác
            g = gon(w)
            if len(w) > 3 and _la_ten(w) and w.casefold() not in _ANH_HAI and g not in TEN_KHONG_DAU and not ho(w) and not _AM.fullmatch(g):
                rieng.add(w)
        for w in rieng:
            lien = "".join(_manh(w))
            self._nho(lien, w, nguoi if self._latin.get(lien, ("", nguoi))[1] == nguoi else gon(w))
        # Tên gọi tiếng Việt là chữ cuối, họ Hoa hay đứng một mình ("Chan presented"), họ và tên nước khác thì chữ nào cũng đứng một mình được.
        mot = goi[-1:] if dau and (not tu[-1].isascii() or tu[0].capitalize() in _CHAC) else [*goi, *([tu[0]] if dau else [])] if len(goi) < 2 or not dau else [tu[0]]
        for w in {*mot, *(tu if not goi else ()), *(t for t in tu if t.casefold() in _ANH_HAI)} - rieng:
            lien = "".join(_manh(w))
            if len(lien) > 1:
                self._tat[lien] = (w, nguoi if self._tat.get(lien, ("", nguoi))[1] == nguoi else gon(w))   # hai người cùng tên gọi thì thành một nhãn riêng, không đoán là ai
        if len(m) > 1:
            dau_chu = lambda ds: "".join(x[0] for x in ds)  # noqa: E731
            for x in (m[-1] + m[0], m[0] + m[-1], dau_chu(m[1:]) + m[0], m[0] + dau_chu(m[1:]), dau_chu(m[:-1]) + m[-1], m[-1] + dau_chu(m[:-1]), "".join(m[1:]), "".join(m[-2:]), "".join(m)):
                if len(x) > 3 and _la_ten(x):
                    self._mang.setdefault(x, nguoi)

    def _hop(self, goc, ten):
        """Chỗ giống tên sau khi bỏ dấu có đúng là tên không: "độ đạt 90%" không phải bạn Đỗ Đạt."""
        s = _sach(goc)
        if s in self._goc and ten in self._goc:   # đúng từng chữ, kể cả tên viết thường
            return True
        cach = [t for t in re.split(r"[\W_]+", s) if t]
        khong_dau = gon(s) == " ".join(s.casefold().split())
        if not s[0].isupper():
            return len(cach) > 2 and s.casefold() == ten.casefold() or khong_dau and len(re.sub(r"\W", "", s)) > 6 and (len(cach) == 1 or len(cach) > 2 or "_" in s or "-" in s or "." in s) and len(ten.split()) > 1
        if ten not in self._goc and len(cach) > 1 and "-" not in s and not all(t[0].isupper() for t in cach):   # phần riêng "Kin Hei" thì chữ nào cũng phải viết hoa
            return False
        if khong_dau:
            return True
        ro = sorted(re.split(r"[\W_]+", ten.casefold())) == sorted(t.casefold() for t in cach)
        return ro or gon(ten) == ten.casefold() and len(cach) > 2

    def _trong_cum(self, s, a, b):
        """"An" trong "An toàn", "Nam" trong "Việt Nam" là chữ của một từ khác, không phải tên gọi."""
        goi, truoc, sau = _sach(s[a:b]).casefold(), re.search(r"([^\W\d_]+)[ \-]$", _sach(s[max(0, a - 24):a])), re.match(r"[ \-]([^\W\d_]+)", _sach(s[b:b + 24]))
        return any(x in GHEP or x.isascii() and x in _GHEP_KD for x in (f"{goi} {sau[1].casefold()}" if sau else "", f"{truoc[1].casefold()} {goi}" if truoc else ""))

    def _goi_rieng(self, s, g, vt, a, b):
        """Người của tên gọi riêng một âm tiết ở g[a:b], None nếu chữ hai bên không cho thấy đó là tên."""
        k, dau, cuoi = self._tat.get(g[a:b]), vt[a], vt[b - 1] + 1
        if not k or (chu := _sach(s[dau:cuoi])) != k[0] and not (chu[0].isupper() and chu.casefold() == k[0]) or self._trong_cum(s, dau, cuoi):
            return None
        trung, truoc, sau = g[a:b] in TRUNG_ANH and chu.isascii(), _sach(s[max(0, dau - 24):dau]), _sach(s[cuoi:cuoi + 24])
        noi = (m := re.match(r"(?: ?, ?| va | and | & )([a-z]+)", g[b:b + 30])) and m[1] != g[a:b] and (m[1] in self._tat or m[1] in self._latin)
        noi = noi or (m := re.search(r"([a-z]+)(?: ?, ?| va | and | & | cung | voi )$", g[max(0, a - 30):a])) and m[1] != g[a:b] and (m[1] in self._tat or m[1] in self._latin)
        noi = noi or (a == 0 or g[a - 1] == "\n") and g[b:b + 1] in ("", "\n")   # đứng riêng một dòng, như chữ ký cuối thư
        het_cum = not re.match(rf" [{_HOA}]", sau)   # "Chan Road", "An Giang": chữ sau cũng viết hoa thì là tên khác
        if _VIEC_SAU.match(g, b) or noi or _GOI_TRUOC.search(g[max(0, a - 24):a]) and het_cum or not trung and _VIEC_SAU_PHU.match(g, b) or het_cum and _GIUA_CAU.search(truoc):
            return k[1]

    def _mang_xa_hoi(self, s, them_goc):
        """Tên đã biết nằm trong tay cầm hay địa chỉ mạng, kể cả có số và chữ thêm vào: @chantaiman_hk, github.com/tmchan99."""
        for mau in _CHO_MANG:
            for m in mau.finditer(s):
                ten = "nguoi" if "nguoi" in mau.groupindex else "ten"
                o, dau = m[ten].lower(), m.start(ten)
                manh = [*re.finditer(r"[a-z]+", o)]
                for i in range(len(manh)):
                    for j in range(len(manh), i, -1):
                        chu = "".join(x[0] for x in manh[i:j])
                        a = (x := _THUA_DAU.match(chu)) and x.end() if j == i + 1 else 0
                        for bo in (0, a or 0):
                            goi = chu[bo:] if chu[bo:] in self._mang else _THUA_CUOI.sub("", chu[bo:]) if j == i + 1 else ""
                            if goi in self._mang:
                                them_goc(dau + manh[i].start() + bo, dau + (manh[i].start() + bo + len(goi) if j == i + 1 else manh[j - 1].end()), self._mang[goi])
                                break
                        else:
                            continue
                        break

    def _cho(self, s):
        """[(đầu, cuối, người)] các chỗ phải che trong s, không chồng lên nhau."""
        g, vt = _gap(s)
        if not g:
            return []
        ra = []

        def them(a, b, nguoi, ten=None):
            dau, cuoi = vt[a], vt[b - 1] + 1
            while cuoi < len(s) and not _gap_chu(s[cuoi]):
                cuoi += 1
            if ten is None or self._hop(s[dau:cuoi], ten):
                ra.append((dau, cuoi, nguoi))
                return True

        for m in _HKID.finditer(g):
            them(m.start(), m.end(), None)
        for m in _A_CONG.finditer(g):
            if (sau := _SAU_A_CONG.match(g, m.end())) and (truoc := _TRUOC_A_CONG.search(g[max(0, m.start() - 90):m.start()])):
                # "chan at hku.hk" không có ngoặc thì phải chắc là email: "see us at hku.hk" là lời mời vào trang web
                if m["ro"] or re.search(r" (?:dot|cham) ", sau[0]) or _HOP_THU.match(sau[0]) or re.search(r"[a-z]{2}[._][a-z]{2}", truoc[0]):
                    them(m.start() - len(truoc[0]), sau.end(), None)
        if self._mang:
            self._mang_xa_hoi(s, lambda a, b, nguoi: ra.append((a, b, nguoi)))
        for m in _GIAY_TO.finditer(g):
            them(m.start(1), m.end(1), None)
        for m in _NGAY_SINH.finditer(g):
            k = 1 if m[1] else 2
            them(m.start(k), m.end(k), None)
        for m in _DIA_CHI.finditer(g):
            x = _HET_DIA_CHI.split(m[1], maxsplit=1)[0].rstrip(" ,")
            if len(x) > 3 and _LA_DIA_CHI.search(x) and "://" not in x and "www." not in x and "@" not in x:
                them(m.start(1), m.start(1) + len(x), None)
        for m in _CAN_HO.finditer(g):
            them(m.start(), m.end(), None)
        if "|" in g:
            self._cot_rieng(g, them)
        if "%" in s or "+" in s:
            for m in _KHUC_URL.finditer(s):   # đoạn đường dẫn mã hóa thì che cả đoạn, đổi lại cũng nguyên đoạn
                if m[0] not in self._url:
                    x = re.sub(r"[_.\-]+", " ", unquote_plus(m[0])).strip()
                    self._url[m[0]] = next((n for *_, n in self._cho(x if re.search(HAN, x) else x.title()) if n), None) if x and "%" not in x and "+" not in x else None
                if self._url[m[0]]:
                    ra.append((m.start(), m.end(), self._url[m[0]]))
        tu = [(m.start(), m.end()) for m in re.finditer(r"[a-z]+|\d+", g)] if self._latin or self._tat else []
        i = 0
        while i < len(tu):
            lien, trung = "", None
            for j in range(i, min(i + 7, len(tu))):
                if j > i and (tu[j][0] - tu[j - 1][1] > 3 or re.search(r"[^ ._,\-\n'’]", g[tu[j - 1][1]:tu[j][0]])):
                    break
                lien += g[tu[j][0]:tu[j][1]]
                if lien not in self._dau:
                    break
                if lien in self._latin:
                    trung = j, *self._latin[lien]
            a, b = tu[i]
            if trung:
                het = tu[trung[0]][1]
                roi = trung[0] > i or not (g[a - 1:a].isalnum() or g[het:het + 1].isalnum()) and not self._trong_cum(s, vt[a], vt[het - 1] + 1)   # tên một chữ thì không nhận trong "Nam2", "Việt Nam"
                if roi and them(a, het, trung[2], trung[1]):
                    i = trung[0] + 1
                    continue
            if self._tat and (n := self._goi_rieng(s, g, vt, a, b)):
                them(a, b, n)
            i += 1
        if self._han:
            h, v = [], []   # bỏ dấu cách giữa hai chữ Hán để nhận cả 陳 大 文
            for k, x in enumerate(g):
                if x != " " or not (h and _la_han(h[-1]) and _la_han(g[k + 1:k + 2] or " ")):
                    h.append(x)
                    v.append(k)
            h, i = "".join(h), 0
            rieng = {}   # 大文表示: chỉ gọi tên, và ngay sau là một việc hay cách gọi
            for t in sorted(self._han):
                if len(t) == 3 and not re.match(HO_HAN_KEP, t):
                    rieng[t[1:]] = t[1:] if t[1:] in rieng else t
            while i < len(h):
                n = next((n for n in (4, 3, 2) if i + n <= len(h) and h[i:i + n] in self._han), 0) if _la_han(h[i]) else 0
                if n and them(v[i], v[i + n - 1] + 1, h[i:i + n]):
                    i += n
                elif (t := rieng.get(h[i:i + 2])) and _SAU_HAN.match(h, i + 2) and them(v[i], v[i + 1] + 1, t):
                    i += 2
                else:
                    i += 1
        for m in _ho_goi(g):
            cung = [t for t in sorted(self._han) if t.startswith(m[1])]
            them(m.start(1), m.end(1), cung[0] if len(cung) == 1 else m[1])
        ra.sort(key=lambda x: (x[0], -x[1]))
        het, sach = 0, []
        for a, b, n in ra:
            if a >= het:
                sach.append((a, b, n))
                het = b
        return sach

    def _cot_rieng(self, g, them):
        """Cột ngày sinh và địa chỉ trong bảng."""
        cot, dau = {}, 0
        for d in g.split("\n"):
            o = d.split("|")
            moi = {i: ("sinh" if _O_SINH.fullmatch(x.strip()) else "nha") for i, x in enumerate(o) if len(o) > 2 and (_O_SINH.fullmatch(x.strip()) or _O_NHA.fullmatch(x.strip()))}
            if moi or len(o) < 2:
                cot = moi
            else:
                i = dau
                for k, x in enumerate(o):
                    if cot.get(k) == "sinh" and (m := _NGAY_ROI.search(x)):
                        them(i + m.start(), i + m.end(), None)
                    elif cot.get(k) == "nha" and _LA_DIA_CHI.search(x) and "@" not in x and "://" not in x:
                        them(i + len(x) - len(x.lstrip()), i + len(x.rstrip()), None)
                    i += len(x) + 1
            dau += len(d) + 1

    def _nhan_cua(self, goc, nguoi):
        if goc in self._nhan:
            return self._nhan[goc]
        if nguoi is None:
            nhan = f"[id_{self._tu + 1 + sum(k.startswith('[id_') for k in self.nguoc)}]"
        else:
            so, cach = self._nguoi.setdefault(nguoi, (self._tu + len(self._nguoi) + 1, []))
            cach.append(goc)
            n, duoi = len(cach) - 1, ""
            while n:   # cách viết thứ hai là b, thứ 27 là ba
                duoi, n = chr(97 + n % 26) + duoi, n // 26
            nhan = f"[person_{so}{duoi}]"
        self._nhan[goc], self.nguoc[nhan] = nhan, goc
        return nhan

    def che(self, s):
        ra, het = [], 0
        for a, b, nguoi in self._cho(s):
            ra += [s[het:a], self._nhan_cua(s[a:b], nguoi)]
            het = b
        return "".join(ra) + s[het:] if ra else s

    def tra(self, x):
        if isinstance(x, str):
            return NHAN.sub(lambda m: self.nguoc.get(f"[{m[1].lower()}_{m[2].lower()}]", m[0]), x)
        if isinstance(x, list):
            return [self.tra(y) for y in x]
        return {k: self.tra(v) for k, v in x.items()} if isinstance(x, dict) else x


def _di(x, lam):
    if isinstance(x, str):
        return lam(x)
    if isinstance(x, list):
        return [_di(y, lam) for y in x]
    return {k: _di(v, lam) for k, v in x.items()} if isinstance(x, dict) else x


def che(loi_dan, noi_dung, ca_bo=""):
    """(lời dặn, nội dung, kho) để gửi. Nội dung là JSON thì chỉ che trong phần chữ, không đụng tới cấu trúc."""
    try:
        goc, la_json = json.loads(noi_dung), True
    except ValueError:
        goc, la_json = noi_dung, False
    chu = []
    _di(goc, lambda s: chu.append(s) or s)
    kho = Kho("\n".join(chu), ca_bo)
    ra, dan = _di(goc, kho.che), kho.che(loi_dan)
    if not kho.nguoc:
        return loi_dan, noi_dung, kho
    return dan + DAN, json.dumps(ra, ensure_ascii=False) if la_json else ra, kho


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).parents[2]))
    import paths as duong_dan  # noqa: E402,F401
    import chinese_text as tieng_trung  # noqa: E402,F401
    from ai_doc import _che, tach_trang
    from doc_tep import doc_tep
    trang = tach_trang(doc_tep(sys.argv[1]))
    lien_he = {}
    _, gui, k = che("", json.dumps([_che(t["chu"], lien_he) for t in trang], ensure_ascii=False))
    for t, s in zip(trang, json.loads(gui)):
        print(f"--- trang {t['trang']}\n{s}")
    print(f"\nĐã che {len(k.nguoc)} cách viết tên và {len(lien_he)} email, số điện thoại.")
