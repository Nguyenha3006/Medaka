"""Nhánh 7: đọc chữ trong từng chứng từ rồi so với dòng đội ghi trong bảng theo dõi. Không gọi AI.

So ba thứ: số tiền, ngày, và chứng từ dùng hai lần (cùng một tệp, hoặc cùng người bán và cùng số hóa đơn trong hai tệp khác nhau), kể cả giữa hai dự án.
Chỉ nói "không thấy số này trong chứng từ" kèm câu trích, không kết luận đội khai sai. Chứng từ chỉ có ảnh thì máy không đọc và để người mở xem.
"""
import re
import sys
import tempfile
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
import hidden_text as chu_an  # noqa: E402  nạp trước loi/
from doc_tep import DOC, doc_tep  # noqa: E402
import tracking_checks as tinh  # noqa: E402
from conflict_check import gon  # noqa: E402
from letters import _mau  # noqa: E402  chữ có dấu trong mẫu khớp cả khi máy in hóa đơn bỏ dấu
from chinese_text import so_han  # noqa: E402
from tracking_checks import _LOAI_TIEN, _bao, _ten, ngay, tien  # noqa: E402

GAN = 31   # hóa đơn và ngày ghi sổ cách nhau vài ngày là chuyện thường, quá một tháng mới nhắc
_HE = {"nghìn": 1e3, "ngàn": 1e3, "nghin": 1e3, "k": 1e3, "triệu": 1e6, "trieu": 1e6, "tr": 1e6, "million": 1e6, "m": 1e6, "tỷ": 1e9, "tỉ": 1e9, "ty": 1e9, "billion": 1e9, "thousand": 1e3, "萬": 1e4, "万": 1e4, "億": 1e8, "亿": 1e8}
_TE = {"HK$": "HKD", "HKD": "HKD", "港幣": "HKD", "港币": "HKD", "港元": "HKD", "US$": "USD", "USD": "USD", "VND": "VND", "VNĐ": "VND", "ĐỒNG": "VND", "Đ": "VND", "₫": "VND", "RMB": "CNY", "CNY": "CNY", "¥": "CNY", "人民幣": "CNY", "人民币": "CNY",
       "€": "EUR", "EUR": "EUR", "£": "GBP", "GBP": "GBP", "$": "$", "元": "元"}
_CHUA_RO_TE = {"$": {"HKD", "USD", "SGD", "AUD", "CAD", "TWD", "MOP"}, "元": {"HKD", "CNY", "TWD", "MOP"}}   # "$" và "元" là của nhiều nước
_KY_HIEU = r"HK\$|HKD|US\$|USD|VND|VNĐ|RMB|CNY|EUR|GBP|港幣|港币|人民幣|人民币|¥|€|£|₫|\$"
_SAU_SO = rf"{_KY_HIEU}|港元|đồng(?!\w)|đ(?!\w)|元"
_SO_TRAN = r"\d{1,3}(?:[.,' \u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?"
_HET_SO = r"(?!\d|[.,]\d|[/-]\d)"
_SO = re.compile(rf"(?<![\w.,/-])(-)?(?:({_KY_HIEU})\s*)?(-)?({_SO_TRAN})(?:\s*(nghìn|ngàn|nghin|triệu|trieu|tr|tỷ|tỉ|ty|million|billion|thousand|萬|万|億|亿|k|m)(?![a-zà-ỹ\d]))?{_HET_SO}(?:\s*({_SAU_SO}))?", re.I)
_SO_GHEP = re.compile(r"(?<![\w.,/-])(\d+)\s*(tỷ|tỉ|ty|triệu|trieu|tr)\s*(\d{1,3})(?:\s*(triệu|trieu|tr|nghìn|ngàn|nghin|k))?(?![\w.,/-]*\d|\w)", re.I)   # "1tr2", "1 triệu 200 nghìn"
# Con số không phải tiền: điện thoại, mã số thuế, tài khoản, số lượng, số thứ tự.
_KHONG_TIEN = re.compile(r"(?:\b(?:SĐT|ĐT|điện thoại|tổng đài|CSKH|tel(?:ephone)?|phone|hotline|mobile|fax|whatsapp|zalo)\b|電話|电话|總機)[\s.:()]*\+?\d[\d ().-]{5,17}\d|"
                         r"(?:\b(?:MST|mã số thuế|tax (?:code|id|no)|BRN?|BR no|business reg\w*(?: no)?|STK|số tài khoản|tài khoản|account(?: no| number)?|a/c(?: no)?|CCCD|CMND)\b|商業登記|商业登记|帳號|账号)[\s.:#()a-z]{0,12}\d[\d -]{4,20}|"
                         r"(?:\b(?:SL|số lượng|qty|quantity|pcs|STT)\b|數量|数量)[\s.:]*\d{1,5}(?![\d.,])|\bno\.?\s?:?\s?\d+(?![.,]\d)|"
                         r"(?<![\d.,/$€£¥₫-])(?<![$€£¥₫] )\d{1,3}(?:[.,]\d{1,2})?\s*(?:%|(?:phần trăm|percent|ngày|tháng|tuần|năm|giờ|days?|months?|weeks?|hours?|món|sản phẩm|sp|items?|pcs|cái|chiếc|người|khách|km|kg|đường|phố|street|road)(?!\w)|件|天|個月|人|號|号)", re.I)
_CHO_TIEN = re.compile(rf"số tiền|thành tiền|tổng|thanh toán|total|amount|paid|\bsum\b|金額|金额|總額|总额|合計|合计|總計|总计|đồng|\bđ\b|元|{_KY_HIEU}", re.I)
_TAM_TINH = _mau(r"tạm tính|sub-?\s?total|trước thuế|chưa (?:gồm |có |bao gồm )?(?:thuế|VAT)|before tax|excl|tiền hàng|tổng (?:số |cộng |tiền )*(?:lượng|giờ|thuế|giảm|chiết khấu)|小計|小计|未稅|稅前")
# "Tổng", "total" chỉ là nhãn số tổng khi sau nó là số, dấu câu hoặc chữ về tiền. "Tổng công ty", "Tổng đài", "Tổng kho", "Total Energies" thì không phải. Chữ lạ thì không nhận: khi đó máy so với mọi số trên chứng từ, không báo oan.
_TONG = _mau(r"\btổng(?:\s*(?=$|[^\w\s]|\d)|\s+(?=(?:cộng(?! ty\b)|tiền|số(?=\s*(?:$|[^\w\s]|\d)|\s+(?:tiền|phải|cần|đã|còn|thanh toán|nợ|thu|chi|trả)\b)|giá trị|trị giá|giá|chi phí|chi(?! (?:nhánh|tiết))|phí|cước|kinh phí|học phí|lệ phí|phải|cần(?! nặng)|thanh toán|thành tiền|thu(?! ngân)|trả|"
             r"nợ|công nợ|hóa đơn|hoá đơn|đơn hàng|hợp đồng|bill|doanh thu|thực (?:trả|thu|chi|nhận)|còn|đã|là|bằng|sau|gồm|bao gồm|khoản|ngân sách|tạm ứng|mức|tất cả|toàn bộ|dịch vụ(?=\s*:)|vnd|vnđ|hkd|usd)\b))"
             r"|\btotal(?:\s*(?=$|[^\w\s]|\d)|\s+(?=(?:hk|us)\$|(?:amount|due|payable|paid|payment|price|cost|sum|charges?|value|invoice|bill|fare|fees?|incl\w*|in|is|to pay|for|of|net|gross|balance (?:due|payable)|before|after|with|order|received|purchase|expenses?|expenditure|outstanding|hkd|usd|vnd|rmb)\b))"
             r"|(?:số tiền|tiền) (?:phải |đã |cần )?(?:thanh toán|trả|chuyển)|khách (?:cần|phải) (?:trả|thanh toán)|bằng chữ|amount (?:due|paid|payable|received|in words)|balance due|net (?:payable|total|amount|due|pay|price)|amount to (?:pay|be paid)|\bsum of\b"
             r"|(?:合計|合计|總計|总计)(?!人|數量|数量|時數|时数|件)|總額|总额|總金額|总金额|總價|总价|總共|总共|共計|共计|合共|總數(?!量|目)|总数(?!量|目)|(?:應付|应付|應收|应收)(?!賬|帳|账)|應繳|实付|實付|實收|实收|淨額|净额|折後|折后|折實|大寫|大写")
# Số đã trả thật mà không phải số tổng: tiền cọc, phần còn lại, một đợt. Khai bằng số này là đúng. Chỉ dùng để nhận thêm, không dùng để nói số khác là sai.
_TRA = _mau(r"đặt cọc|tiền cọc|đã cọc|cọc trước|(?:trả|ứng|thu) trước|tạm ứng|còn (?:lại|phải|cần|nợ)|phải (?:trả|thanh toán|nộp|thu)|đã (?:thanh toán|trả|nhận|thu|chuyển|nộp)|thanh toán|thực (?:trả|thu|nhận|chi)|\bđợt \d|\bdeposit|down ?payment|prepa(?:id|yment)|\badvance\b|\bpaid\b|\breceived\b|"
            r"\bpayment\b|\bpayable\b|remaining|outstanding|balance (?:due|payable|of)|instal?ment|訂金|订金|定金|按金|首期|尾數|尾款|餘款|余款|已付|已收|預付|预付|尚欠|支付|付款|收到|收訖")
_THOI = _mau(r"khách (?:đưa|trả|thanh toán|gửi)|tiền (?:thừa|thối)|(?:trả|thối|hoàn) (?:lại|tiền)|tendered|cash received|\bchange\b|refund|找贖|找续|找續|找零|退款")   # tiền khách đưa và tiền thối, không phải số đã chi
_GIAM = _mau(r"giảm giá|giảm trừ|chiết khấu|khuyến mãi|khuyến mại|ưu đãi|voucher|coupon|discount|rebate|折扣|優惠|优惠|減免")
_DON_VI = _mau(r"(?:đơn vị(?: tính| tiền)?|đvt)\W{0,4}(nghìn|ngàn|triệu)\s*(?:đồng|vnd)|(?:單位|单位)\W{0,3}(千|萬|万|百萬|百万)\s*(?:港|元)")
_THANG = {t: i for i, t in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_TEN_THANG = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_HAN_SO = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "十": 10}
_HAN_KEP = str.maketrans("壹貳贰叁參叄参肆伍陸陆柒捌玖拾佰仟", "一二二三三三三四五六六七八九十百千")   # chữ số viết kép trên biên lai
_CHU_SO = dict(khong=0, mot=1, hai=2, ba=3, bon=4, tu=4, nam=5, lam=5, sau=6, bay=7, tam=8, chin=9)
_CHU_HE = dict(nghin=1e3, ngan=1e3, trieu=1e6, ty=1e9, ti=1e9)
_TU_SO = "|".join([*_CHU_SO, *_CHU_HE, "muoi", "tram", "linh", "le", "ruoi"])
_BANG_CHU = re.compile(rf"(?<!\w)((?:{'|'.join(_CHU_SO)}|muoi)(?:[\s,-]+(?:{_TU_SO}))+)(?!\w)(?:\s+(dong(?! (?:nghiep|hanh|bo|ho)\b)|vnd|(?:do la|do) (?:my|hong ?kong)|usd|hkd))?")
_NAM = lambda n: int(n) + 2000 if len(n) == 2 else int(n)  # noqa: E731


def _han(s):
    """"二零二七" -> 2027, "十二" -> 12, "二十五" -> 25."""
    if "十" not in s:
        return int("".join(str(_HAN_SO[c]) for c in s))
    a, b = s.split("十", 1)
    return (_HAN_SO[a] if a else 1) * 10 + (_HAN_SO[b] if b else 0)


_NGAY = [(re.compile(r"(?<!\d)(\d{4})\s?[/.-]\s?(\d{1,2})\s?[/.-]\s?(\d{1,2})(?!\d)"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
         (re.compile(r"(?<![\d.,])(\d{1,2})\s?([/.-])\s?(\d{1,2})\s?\2\s?(\d{4})(?![\d.,]\d|\d)"), lambda m: (int(m[4]), int(m[1]), int(m[3])) if int(m[3]) > 12 >= int(m[1]) else (int(m[4]), int(m[3]), int(m[1]))),
         (re.compile(r"(?<![\d./-])(\d{1,2})([/-])(\d{1,2})\2(\d{2})(?![\d/-]|[.,]\d)"), lambda m: (_NAM(m[4]), int(m[3]), int(m[1]))),
         (re.compile(r"(?<!\d)(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
         (re.compile(r"ngày\s*(?:\([a-z]+\)\s*)?(\d{1,2})\s*tháng\s*(?:\([a-z]+\)\s*)?(\d{1,2})\s*năm\s*(?:\([a-z]+\)\s*)?(\d{4})", re.I), lambda m: (int(m[3]), int(m[2]), int(m[1]))),
         (re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
         (re.compile(r"([零〇一二三四五六七八九]{4})年([一二三四五六七八九十]{1,3})月([一二三四五六七八九十]{1,3})日"), lambda m: (_han(m[1]), _han(m[2]), _han(m[3]))),
         (re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[\s/-]*{_TEN_THANG}\.?,?[\s/-]*(\d{{4}}|\d{{2}})(?!\d)", re.I), lambda m: (_NAM(m[3]), _THANG[m[2].lower()], int(m[1]))),
         (re.compile(rf"\b{_TEN_THANG}\.?[\s/-]*(\d{{1,2}})(?:st|nd|rd|th)?,?[\s/-]+(\d{{4}})(?!\d)", re.I), lambda m: (int(m[3]), _THANG[m[1].lower()], int(m[2])))]
_NGAY_LAP = re.compile(r"ngày\s*(?:lập|hóa đơn|hoá đơn|xuất|mua|bán|chứng từ|giao dịch|thanh toán|chuyển|\(|:)|(?:invoice|issue|receipt|transaction|payment|order|paid|billing)\s*date|date\s*(?:of issue|issued)?\s*[:(]|日期|開票|开票", re.I)
_NGAY_HAN = re.compile(r"bảo hành|\bhạn\b|hết hạn|\bdue\b|expir|valid (?:until|to)|warranty|到期|有效期|保養|保修", re.I)
_LA_SO_HD = r"([A-Z0-9][A-Z0-9/_-]*\d[A-Z0-9/_-]*|\d)(?![\w]|[.,]\d)"
_SO_HD = _mau(r"(?:số\s+(?:hóa đơn|hoá đơn|HĐ|chứng từ|phiếu|biên lai)|(?:hóa đơn|hoá đơn|phiếu (?:chi|thu)|biên lai)\s+số|(?:invoice|receipt|voucher|bill|order)\s*(?:no|number|num|ref|id)\b|(?<!total )\b(?:invoice|receipt|voucher)\s*(?=[#:])|"
                    r"đơn hàng\s*(?=[#:])|(?:發票|发票|收據|收据)(?:號碼|編號|号码|编号)?|單號|单号)[\s.:#：()]*" + _LA_SO_HD)
_SO_HD_TRAN = re.compile(r"(?<!total )\b(?:invoice|receipt|bill)\s+((?=[A-Z0-9/_-]*[A-Z])(?=[A-Z0-9/_-]*\d)[A-Z0-9/_-]{4,}|\d{4,})(?![\w]|[.,]\d)", re.I)   # "Tax Invoice 5567"
_SO_HD_VIET = re.compile(r"(?:^|(?<=\s))số\s*(?:\(\s*no\.?\s*\))?\s*[:.]?\s*(\d{1,8})(?=\s*(?:$|[^\s\w.,/]))", re.I)      # hóa đơn điện tử Việt Nam: "Ký hiệu: 1C27TAA  Số: 0001234"
_SO_HD_DAU = _mau(r"^\W*(?:số|no|編號|编号|號碼)\s*(?:\(\s*no\.?\s*\))?\s*[:.]?\s*(\d{1,8})\s*$")   # cả dòng chỉ có "Số: 12"
_KY_HIEU_HD = _mau(r"(?:ký hiệu\s*(?:\([^)]*\))?\s*[:.]?\s*(?=[A-Z0-9/]*\d)|\b(?=\d?[CK]\d\d[A-Z]{3}\b))([A-Z0-9/]{4,10})\b")
_LA_HD = _mau(r"hóa đơn|hoá đơn|phiếu|biên (?:lai|nhận)|receipt|invoice|\bbill\b|收據|收据|發票|发票")
# Người bán. Hóa đơn nào của đội cũng ghi cùng một người mua, nên phần sau chữ "người mua", "khách hàng" không được lấy.
_BEN = r"(?:^\W*(?:(?:họ )?(?:và )?tên )?(?:{0})|(?:{0})\b[^:|]{{0,40}}:)"
_BAN = _mau(_BEN.format(r"(?:người|đơn vị|bên|cửa hàng|công ty) bán(?: hàng)?|nhà cung cấp|(?:người|đơn vị) (?:thụ hưởng|nhận)(?: tiền)?|seller|vendor|supplier|merchant|payee|beneficiary|sold by|issued by|賣方|卖方|銷售方|销售方|商戶|商户|收款(?:人|方|單位)|供應商"))
_MUA = _mau(_BEN.format(r"(?:người|đơn vị|bên) mua(?: hàng)?|khách hàng|người (?:chuyển|nộp|trả)(?: tiền)?|buyer|customer(?! (?:service|care|copy|support))|bill(?:ed)? to|sold to|ship to|client|payer|remitter|買方|买方|購買方|购买方|客戶|客户|付款人"))
_MST = _mau(r"(?:\bMST\b|mã số thuế|tax (?:code|id|no)|\bBRN?\b|business reg\w*|商業登記|商业登记)[^\d]{0,25}(\d[\d -]{6,16}\d)")
_KIEU_BAN = r"cửa hàng|cửa hiệu|siêu thị|nhà hàng|nhà sách|hiệu sách|nhà in|nhà thuốc|khách sạn|quán|tiệm|xưởng|shop|cà phê|cafe|café|trung tâm|đại lý|trạm xăng|ngân hàng|studio|văn phòng phẩm|taxi|xí nghiệp|nhà xe|garage"
_TEN_BAN = [_mau(rf"^\W*((?:(?:tổng )?công ty|cty|doanh nghiệp|dntn|hộ kinh doanh|hợp tác xã|htx|{_KIEU_BAN})(?!\w).*)"), re.compile(r"^\W*(.{2,60}?\b(?:co\.?,? ?ltd|company|limited|ltd|inc|llc|corp(?:oration)?|jsc|plc|store|mart|supermarket|restaurant|cafe|café|coffee|hotel|bookstore|shop|bakery|pharmacy|studio|market)\b)", re.I),
            re.compile(r"^\W*([\w&·'() ]{0,30}(?:公司|商店|餐廳|餐厅|酒店|市場|市场|超市|書局|書店|书店|工作室|中心|藥房|便利店|集團|飯店|酒樓|銀行|分店|店))(?![\u3400-\u9fff])")]
_KHONG_TEN = _mau(r"chúng tôi|\bxin\b|cảm ơn|cám ơn|không|vui lòng|quý khách|thank|please|welcome|\bour\b|\byou\b|本公司|貴公司|多謝|歡迎")
_HET_TEN = _mau(r"\s[-–—]\s|[,;|:(]|\b(?:MST|mã số thuế|địa chỉ|đ/c|số \d|tel|sđt|hotline|điện thoại)\b.*")
_BO_TEN = re.compile(rf"(?<!\w)(?:tong cong ty|cong ty|cty|tnhh|mtv|mot thanh vien|co phan|cp|trach nhiem huu han|doanh nghiep(?: tu nhan)?|dntn|ho kinh doanh|co|company|limited|ltd|inc|llc|corp|corporation|jsc|plc|the|{gon(_KIEU_BAN)}|store|mart)(?!\w)|有限公司|公司")
# Chữ hóa đơn nào cũng có, không cho biết hai tờ có giống nhau không.
_CHU_CHUNG = set("hoa don gia tri tang gtgt ban hang so ngay thang nam tong cong tien thanh toan dong viet vnd hkd usd invoice receipt bill no number date total amount tax vat subtotal sub ky hieu mau don vi tinh luong dia chi dien thoai ma thue khach nguoi mua lai in chup sao phieu thu dich vu chung tu khoan bang chu due paid payment the of and to".split())


def _gon(chu):
    """Chữ số toàn khổ về chữ số thường: "１，２００" là "1,200"."""
    return unicodedata.normalize("NFKC", chu)


def _bo_ngay(chu):
    for mau, _ in _NGAY:
        chu = mau.sub(lambda m: " " * len(m[0]), chu)
    return chu


def _gia(s, te):
    """Giá trị của một con số. "1.234" có thể là 1234 hoặc 1,234 nên giữ cả hai cách hiểu, để không báo lệch oan. "1.200.000" thì chỉ có một cách."""
    s = re.sub(r"[ '\u00a0\u202f]", "", s)
    dau, tran = re.findall(r"[.,]", s), re.sub(r"[.,]", "", s)
    if not dau:
        return {float(s)}
    le = s[max(s.rfind("."), s.rfind(",")) + 1:]
    thap_phan = float(tran[:len(tran) - len(le)] + "." + le)
    if len(dau) > 1:
        return {float(tran)} if len(set(dau)) == 1 else {thap_phan}
    return {thap_phan} if len(le) != 3 else {float(tran)} if le == "000" or te == "VND" else {float(tran), thap_phan}


def _doc_chu(tu):
    """"mot trieu hai tram nghin" -> {1200000}. "một triệu hai" nói miệng là 1.200.000 nên giữ cả hai cách hiểu. Không đọc được thì rỗng."""
    tong = nhom = 0
    so_, he = None, None   # chữ số đang chờ hàng, hàng vừa đọc
    for t in tu:
        if t in _CHU_SO:
            if so_ is not None:
                return set()
            so_ = _CHU_SO[t]
        elif t == "muoi":
            nhom, so_, he = nhom + (so_ or 1) * 10, None, None
        elif t == "tram":
            if so_ is None:
                return set()
            nhom, so_, he = nhom + so_ * 100, None, 100
        elif t == "ruoi":
            if not he:
                return set()
            tong, so_ = tong + he / 2, None
        elif t in _CHU_HE:
            khoi = nhom + (so_ or 0)
            if not khoi and not (tong and t in ("ty", "ti")):
                return set()
            tong, nhom, so_, he = (tong + khoi) * 1e9 if t in ("ty", "ti") else tong + khoi * _CHU_HE[t], 0, None, _CHU_HE[t]
        else:   # linh, lẻ: chữ số sau nó là hàng đơn vị
            he = None
    ra = {tong + nhom + (so_ or 0)}
    if so_ and he:
        ra.add(tong + nhom + so_ * he / 10)
    elif tong and tong % 1e6 == 0 and nhom >= 100 and he == 100 and so_ is None:
        ra.add(tong + nhom * 1e3)
    return ra


def _bang_chu(chu):
    """Số tiền viết bằng chữ tiếng Việt và chữ Trung, cùng dạng với cac_tien. Phải có chữ chỉ tiền đứng cạnh, hoặc dòng ghi rõ "bằng chữ", thì mới tính."""
    ra, g = [], gon(chu)
    for m in _BANG_CHU.finditer(g):
        tu = re.findall(r"\w+", m[1])
        if (m[2] or "bang chu" in g) and set(tu) & {"muoi", "tram", *_CHU_HE} and (gia := _doc_chu(tu)):
            ra.append((gia, None if not m[2] else "HKD" if re.search("hkd|hong", m[2]) else "USD" if re.search("usd|my", m[2]) else "VND"))
    chu = chu.translate(_HAN_KEP)
    for m in re.finditer(r"(港幣|港币|HK\$|人民幣|人民币|美元|美金|大寫|大写)?[\s::(]*([一二兩两三四五六七八九十][零〇一二兩两三四五六七八九十百千萬万億亿]+)\s*(港元|美元|元|圓|圆|蚊)?(?:([一二兩两三四五六七八九])[角毫])?(?:([一二兩两三四五六七八九])分)?", chu):
        s = m[2]
        if re.search("[十百千萬万億亿]", s) and (m[1] or m[3] or re.fullmatch(r"\W*[整正]?\W*", chu.replace(m[0], "", 1))):
            le = sum(so_han(x) * h for x, h in ((m[4], 0.1), (m[5], 0.01)) if x)
            gia = {so_han(s) + le}
            if so_han(s[-1]) in range(1, 10) and (h := {"百": 100, "千": 1000, "萬": 1e4, "万": 1e4}.get(s[-2])):   # "一萬二" là 12.000
                gia.add(so_han(s[:-1]) + so_han(s[-1]) * h / 10)
            te = " ".join(filter(None, (m[1], m[3])))
            ra.append((gia, "HKD" if re.search(r"港|HK|蚊", te) else "CNY" if "人民" in te else "USD" if "美" in te else "元" if m[3] else None))
    return ra


def cac_tien(chu):
    """[(các cách hiểu, loại tiền hoặc None)] của mọi con số có thể là tiền. Bỏ ngày, số điện thoại, mã số thuế, số lượng và số âm (tiền hoàn lại)."""
    bang_chu = _bang_chu(_gon(chu))
    chu = _KHONG_TIEN.sub(" | ", re.sub(r"(?<=\d)\s?[xX×*]\s?(?=\d)", " x ", _bo_ngay(_gon(chu))))
    chu = re.sub(rf"(?<![A-Z])({_KY_HIEU})(?=[\d-])", r" \1 ", chu, flags=re.I)
    ra = []

    def ghep(m):
        he = _HE[m[2].lower()]
        ra.append(({float(m[1]) * he + (float(m[3]) * _HE[m[4].lower()] if m[4] else float("0." + m[3]) * he)}, None))
        return " | "
    for m in _SO.finditer(_SO_GHEP.sub(ghep, chu)):
        te, he = _TE.get((m[2] or m[6] or "").upper()), _HE.get((m[5] or "").lower(), 1)
        gia = _gia(m[4], te)
        if not (m[1] or m[3]):
            ra.append(({x * he for x in gia} | ({x for x in gia if x >= 1000} if he != 1 else set()), te))   # "12000 m" là mét
    return ra + bang_chu


def cac_so(chu):
    """Mọi con số có thể là tiền trong chữ."""
    return {x for gia, _ in cac_tien(chu) for x in gia}


def cac_ngay(chu):
    """Ngày trong chữ. 3/4/2027 đọc là 3 tháng 4 như ở Việt Nam và Hong Kong."""
    ra, chu = set(), _gon(chu)
    for mau, lay in _NGAY:
        for m in mau.finditer(chu):
            try:
                ra.add(date(*lay(m)))
            except ValueError:
                pass
    return ra


def ngay_lap(dong):
    """Ngày lập chứng từ. Có ghi rõ thì chỉ lấy ngày đó, không thì lấy mọi ngày trừ hạn trả và hạn bảo hành."""
    co = [(c, n) for c in dong if (n := cac_ngay(c))]
    return set().union(*(n for c, n in co if _NGAY_LAP.search(c) and not _NGAY_HAN.search(c))) or set().union(*(n for c, n in co if not _NGAY_HAN.search(c))) or set().union(*(n for _, n in co))


def _chi_so(c):
    return bool(cac_tien(c)) and not re.search(r"[^\W\d_]{3}", re.sub(rf"{_SAU_SO}|chẵn|only", "", c, flags=re.I))


def _nhan(dong, la):
    """Các số tiền cùng dòng với một nhãn, hoặc ở dòng ngay sau. Sau nhãn có hai dòng số liền nhau thì tệp được đọc theo cột, không biết số nào của nhãn nào nên bỏ."""
    dong, ra = [_gon(c) for c in dong], []
    for i, c in enumerate(dong):
        if la(c):
            ra += cac_tien(c) or (cac_tien(dong[i + 1]) if i + 1 < len(dong) and _chi_so(dong[i + 1]) and not (i + 2 < len(dong) and _chi_so(dong[i + 2])) else [])
    return ra


def _la_tong(c):
    return bool(_TONG.search(c)) and not _TAM_TINH.search(c) and not _THOI.search(c)


def so_tong(dong):
    """Các số tổng của chứng từ. [(cách hiểu, loại tiền)]. Có giảm giá, và số tổng trừ phần giảm đúng bằng số phải trả, thì số phải trả mới là số tổng."""
    tong, tra = _nhan(dong, _la_tong), so_tra(dong)
    giam = {x for gia, _ in _nhan([re.sub(r"-(?=\s?[\d$A-Z])", " ", _gon(c)) for c in dong], lambda c: _GIAM.search(c) and not _la_tong(c)) for x in gia if x}
    con = {x for gia, _ in tong + tra for x in gia}
    return [(sau, te) if (sau := {x - d for x in gia for d in giam if any(abs(x - d - p) < 0.05 for p in con)}) else (gia, te) for gia, te in tong]


def so_tra(dong):
    """Các số đã trả hoặc còn phải trả mà không phải số tổng: tiền cọc, phần còn lại."""
    return _nhan(dong, lambda c: _TRA.search(c) and not _TAM_TINH.search(c) and not _THOI.search(c))


def _so_hd(dong):
    """{(ký hiệu, số): chữ để hiện}. Ký hiệu như "1C27TAA" là mẫu chung, nhiều người bán cùng dùng, nên giữ riêng khỏi số. Số 0 ở đầu không tính: "0000045" và "45" là một."""
    chu = [_bo_ngay(_gon(c)) for c in dong]
    gon_so = lambda x: re.sub(r"\W|_", "", x).upper()  # noqa: E731
    bo_0 = lambda x: gon_so(x).lstrip("0") or "0"  # noqa: E731
    ky = next((gon_so(m[1]) for c in chu if (m := _KY_HIEU_HD.search(c))), "")
    ra = {(ky if x.isdigit() else "", bo_0(x)): bo_0(x) for c in chu for mau in (_SO_HD, _SO_HD_TRAN) for x in mau.findall(c)}
    if ky or any(_LA_HD.search(c) for c in chu):
        for c in chu:
            for x in [*(x for x in _SO_HD_VIET.findall(c) if ky or len(x) > 4), *_SO_HD_DAU.findall(c)]:
                ra.setdefault((ky, bo_0(x)), ky + gon_so(x) if ky else bo_0(x))
    return ra


def so_hoa_don(dong):
    """Các số hóa đơn, bỏ dấu ngăn: "INV-001" và "INV001" là một."""
    return set(_so_hd(dong).values())


def _nguoi_ban(dong):
    """(mã số thuế, tên) của người bán. Phần nào không đọc được thì None."""
    mst = ten = None
    mua = False
    for c in map(_gon, dong):
        if m := _MUA.search(c):
            c, sau_mua = c[:m.start()], True
        else:
            sau_mua = False
        if b := _BAN.search(c):
            mua = False
            if not ten and (x := re.match(r"[^:]{0,40}:\s*(.+)", c[b.start():])) and not _KHONG_TEN.search(x[1]):
                ten = _goc_ten(x[1])
        if not mua:
            mst = mst or ((m := _MST.search(c)) and re.sub(r"\D", "", m[1])[:10]) or None
            if not ten and not _KHONG_TEN.search(c):
                ten = next((t for mau in _TEN_BAN if (m := mau.search(_HET_TEN.split(c)[0])) and (t := _goc_ten(m[1]))), None)
        mua = mua or sau_mua
    return mst, ten


def _goc_ten(ten):
    """Tên người bán bỏ loại hình và chữ "công ty", "cửa hàng": "CÔNG TY TNHH AN PHÁT" -> ("an", "phat"). Không còn gì thì None."""
    return tuple(re.findall(r"\w+", _BO_TEN.sub(" ", gon(_HET_TEN.split(ten)[0])))[:12]) or None


def _cung_ban(a, b):
    """Hai chứng từ có cùng người bán không; None là không đọc được."""
    if a.mst and b.mst:
        return a.mst == b.mst
    if not a.ten or not b.ten:
        return None
    x, y = sorted(("".join(a.ten), "".join(b.ten)), key=len)
    if x == y or min(len(a.ten), len(b.ten)) > 1 and (set(a.ten) <= set(b.ten) or set(b.ten) <= set(a.ten)) or len(x) >= 3 and re.search(r"[\u3400-\u9fff]{3}", x) and x in y:
        return True
    return len(x) >= 8 and re.findall(r"\d+", x) == re.findall(r"\d+", y) and SequenceMatcher(None, x, y).ratio() >= 0.9   # sai một chữ khi gõ hay quét


@lru_cache(maxsize=256)
def doc(bam, ten, duong):
    """[(trang, dòng chữ)] của một chứng từ đã lưu trong kho. None: máy không đọc được loại tệp này. Chữ ẩn thì bỏ."""
    duoi = Path(ten).suffix.lower()
    if duoi not in DOC:
        return None
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            p = Path(d) / f"chung-tu{duoi}"
            p.write_bytes(nd := Path(duong).read_bytes())
            return tuple((re.sub(r"!.*| \(\)$", "", x["vi_tri"] or ""), " ".join(x["chu"].split())) for x in chu_an.xet(p.name, nd, doc_tep(p)) if x["co"] is None and x["chu"].strip())
    except Exception:   # tệp hỏng hoặc có mật khẩu
        return None


def _trich(dong, ten, hop):
    """Câu nên đưa cho người xem: dòng có số tiền hoặc ngày đang so."""
    v, c = next((x for x in dong if hop(x[1])), (None, None))
    return {"noi": f"{ten} {v}".strip(), "trich": c[:160]} if c else {"noi": ten}


@lru_cache(maxsize=1024)
def _dau_vet(bam, ten, duong):
    """Những gì cần để biết hai chứng từ có phải là một: số hóa đơn, số tổng (không có dòng tổng thì mọi số tiền), ngày, người bán, các chữ riêng và mọi con số."""
    dong = [c for _, c in doc(bam, ten, duong) or ()]
    mst, ban = _nguoi_ban(dong)
    tien_ = so_tong(dong) or [t for c in dong for t in cac_tien(_SO_HD_DAU.sub(" ", _SO_HD.sub(" ", _gon(c))))]
    chu = " ".join(map(_gon, dong))
    return SimpleNamespace(so=_so_hd(dong), tong={round(x, 2) for gia, _ in tien_ for x in gia}, ngay=ngay_lap(dong), mst=mst, ten=ban,
                           chu={x for x in re.findall(r"[^\W\d_]{2,}", gon(chu)) if x not in _CHU_CHUNG}, so_chu=set(re.findall(r"\w*\d[\w:/.,-]*\b", chu)))


def _do_giong(a, b):
    """Phần chữ riêng hai chứng từ có chung, từ 0 tới 1. None là quá ít chữ để so."""
    return len(a.chu & b.chu) / len(a.chu | b.chu) if min(len(a.chu), len(b.chu)) > 1 else None


def _trung(a, b):
    """Số hóa đơn cho thấy hai chứng từ là một, không có thì None.

    Cùng người bán và cùng số thì báo, dù số tiền đã khác. Khác người bán thì cùng số 45 là chuyện thường. Không đọc được người bán thì cần thêm số tiền, ngày hoặc chữ giống nhau."""
    ban, giong = _cung_ban(a, b), _do_giong(a, b)
    tien_, ngay_, khac = a.tong & b.tong, a.ngay & b.ngay, giong is not None and giong < 0.3
    for (ky, x), hien in a.so.items():
        if not any(x == y and (ky == kz or not ky or not kz) for kz, y in b.so):
            continue
        dai = len(x) > 6 or bool(re.search(r"[A-Z]", x))   # "INV2027001" ít khi trùng tình cờ, "12" thì hay trùng
        cung_tien = tien_ or not a.tong or not b.tong
        if ban or dai and tien_ and ngay_ or ban is None and (giong is not None and giong >= 0.7 or tien_ and ngay_ or not khac and (dai or cung_tien or ngay_) or dai and tien_):
            return hien
    return None


def _y_het(a, b):
    """Có tờ không ghi số hóa đơn: cùng ngày, cùng số tiền, chữ gần như một, và mọi con số của tờ này (giờ in, mã giao dịch) đều có trên tờ kia."""
    return bool(not (a.so and b.so) and a.tong & b.tong and a.ngay & b.ngay and _cung_ban(a, b) is not False and (_do_giong(a, b) or 0) >= 0.7 and (a.so_chu <= b.so_chu or b.so_chu <= a.so_chu))


def soat(b, kho, noi_khac=()):
    """b: bảng theo dõi đã đọc. kho: {tên tệp: (bam, đường dẫn)}. noi_khac: [(dự án, tên tệp, bam, đường dẫn)] của các dự án khác.

    Trả (cảnh báo, tóm tắt). Tóm tắt đếm trên các dòng có tiền: đã so được mấy dòng, khớp mấy dòng, tệp nào phải mở tay."""
    ra, theo, can_xem = [], {}, {}
    dem = {"dong": 0, "da_so": 0, "khop": 0}
    for trang, so, luc in (("Chi tiêu", "tien", "ngay"), ("Giải ngân", "da_chuyen", "ngay_chuyen"), ("Cột mốc", None, "xong")):
        for x in b[trang]:
            if x["chung_tu"] in kho and not x.get("nghi") and (x[so] if so else x[luc]):
                theo.setdefault(x["chung_tu"], []).append((x, so, luc, trang))
    for ten, ds in sorted(theo.items()):
        dong, co_tien = doc(kho[ten][0], ten, str(kho[ten][1])), [d for d in ds if d[1]]
        dem["dong"] += len(co_tien)
        nguon = [d[0]["nguon"] for d in ds]
        if not dong:
            can_xem[ten] = "loại tệp máy chưa đọc" if dong is None else "chỉ có ảnh, không có chữ"
            ra.append(_bao("chung_tu_can_xem", f"Chứng từ {ten} {can_xem[ten]}. Cần người mở xem số tiền và ngày.", *nguon, muc="luu_y"))
            continue
        cac_dong, te = [c for _, c in dong], _LOAI_TIEN.get()
        he = next((_HE.get(gon(m[1] or "")) or {"ngan": 1e3, "千": 1e3, "百萬": 1e6, "百万": 1e6}.get(m[2] or gon(m[1] or "")) or _HE.get(m[2], 1) for c in cac_dong if (m := _DON_VI.search(_gon(c)))), 1)   # "Đơn vị: nghìn đồng"
        nhan = lambda cac: [(gia | {x * he for x in gia}, t) for gia, t in cac]  # noqa: B023,E731
        so_co, tong_ct, tra_ct, ngay_co = nhan([t for c in cac_dong for t in cac_tien(c)]), nhan(so_tong(cac_dong)), nhan(so_tra(cac_dong)), ngay_lap(cac_dong)
        duoc = (tong_ct or so_co) + tra_ct   # số khai hợp lệ: số tổng, hoặc số đã trả thật như tiền cọc, phần còn lại
        hop = lambda t: t is None or t == te or te in _CHUA_RO_TE.get(t, ())  # noqa: E731
        co = lambda n, ds=so_co, khac=False: any(abs(abs(n) - s) < (0.5 if abs(n) >= 100 else 0.05) for gia, t in ds if hop(t) != khac for s in gia)  # noqa: E731
        tong = sum(d[0][d[1]] for d in co_tien if d[1] not in d[0]["chua_ro"])
        gop_du = len(co_tien) > 1 and co(tong, duoc)   # một hóa đơn cho nhiều dòng chi
        lon_nhat = max((max(gia) for gia, t in tong_ct if hop(t)), default=None)
        qua = len(co_tien) > 1 and lon_nhat is not None and tong > lon_nhat + 0.5
        for x, so, luc, trang in ds:
            viec = f"Khoản chi {tien(x['tien'])} cho {x['khoan']}" if trang == "Chi tiêu" and x["tien"] is not None else f"{_ten(x, 'Đợt')} đã chuyển {tien(x['da_chuyen'])}" if trang == "Giải ngân" else f"Mốc {_ten(x)}"
            if so and so not in x["chua_ro"] and so not in x.get("gop", ()):
                dem["da_so"] += 1
                cho = _trich(dong, ten, lambda c: _nhan([c], _la_tong))
                if "trich" not in cho:
                    cho = _trich(dong, ten, lambda c: _CHO_TIEN.search(c) and cac_so(c))
                if gop_du or co(x[so], duoc):
                    dem["khop"] += 1
                elif co(x[so]):
                    if not qua:
                        ra.append(_bao("chung_tu_lech", f"{viec} chỉ bằng một dòng của chứng từ {ten}, số tổng trên chứng từ là {tien(lon_nhat)}" if lon_nhat is not None else f"{viec} không bằng số tổng của chứng từ {ten}", x["nguon"], cho, muc="luu_y"))
                elif co(x[so], khac=True):
                    ra.append(_bao("chung_tu_lech", f"{viec}, nhưng chứng từ {ten} ghi số này bằng loại tiền khác", x["nguon"], cho))
                else:
                    ra.append(_bao("chung_tu_lech", f"{viec}, nhưng không thấy số này trong chứng từ {ten}", x["nguon"], cho))
            if x[luc] and luc not in x["chua_ro"] and ngay_co and (gan := min(ngay_co, key=lambda n: abs((n - x[luc]).days))) and abs((gan - x[luc]).days) > GAN:
                ra.append(_bao("chung_tu_lech", f"{viec} ghi ngày {ngay(x[luc])}, chứng từ {ten} ghi ngày {ngay(gan)}", x["nguon"], _trich(dong, ten, lambda c: gan in cac_ngay(c)), muc="luu_y"))
        if len(co_tien) > 1 and not gop_du:
            if all(co(d[0][d[1]]) for d in co_tien) and len({d[0][d[1]] for d in co_tien}) < len(co_tien):
                ra.append(_bao("chung_tu_trung", f"Chứng từ {ten} được dùng cho {len(co_tien)} dòng có cùng số tiền", *nguon))
            elif qua:
                ra.append(_bao("chung_tu_trung", f"Chứng từ {ten} được dùng cho {len(co_tien)} dòng, cộng lại {tien(tong)}, lớn hơn số tổng {tien(lon_nhat)} trên chứng từ", *nguon))
    # Cùng một tệp, hoặc cùng số hóa đơn, xuất hiện hai chỗ.
    dung = {t: kho[t] for t in theo}
    hd = lambda bam, ten, p: _dau_vet(bam, ten, str(p))  # noqa: E731
    so_hd = {t: hd(k[0], t, k[1]) for t, k in dung.items()}
    ten_ds = sorted(dung)
    for i, t in enumerate(ten_ds):
        for u in ten_ds[i + 1:]:
            if dung[t][0] == dung[u][0]:
                ra.append(_bao("chung_tu_trung", f"{t} và {u} là cùng một tệp, nộp hai lần cho hai dòng khác nhau", *[d[0]["nguon"] for d in theo[t] + theo[u]]))
            elif chung := _trung(so_hd[t], so_hd[u]):
                ra.append(_bao("chung_tu_trung", f"{t} và {u} cùng ghi số hóa đơn {chung}", *[d[0]["nguon"] for d in theo[t] + theo[u]]))
            elif _y_het(so_hd[t], so_hd[u]):
                ra.append(_bao("chung_tu_trung", f"{t} và {u} cùng ngày, cùng số tiền và gần như cùng nội dung, có thể là một chứng từ nộp hai lần", *[d[0]["nguon"] for d in theo[t] + theo[u]], muc="luu_y"))
        for da, u, bam, p in noi_khac:
            if bam == dung[t][0]:
                ra.append(_bao("chung_tu_trung", f"Chứng từ {t} cũng đã được nộp ở dự án {da}, tên tệp {u}", *[d[0]["nguon"] for d in theo[t]]))
            elif chung := _trung(so_hd[t], khac := hd(bam, u, p)):
                ra.append(_bao("chung_tu_trung", f"Chứng từ {t} có số hóa đơn {chung}, trùng với {u} của dự án {da}", *[d[0]["nguon"] for d in theo[t]]))
            elif _y_het(so_hd[t], khac):
                ra.append(_bao("chung_tu_trung", f"Chứng từ {t} cùng ngày, cùng số tiền và gần như cùng nội dung với {u} của dự án {da}, có thể là một chứng từ nộp hai lần", *[d[0]["nguon"] for d in theo[t]], muc="luu_y"))
    return ra, {**dem, "can_xem": can_xem}
