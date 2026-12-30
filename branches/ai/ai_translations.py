"""Bản tiếng Anh và tiếng Trung kiểu Hong Kong của câu AI viết. AI viết cả ba thứ tiếng trong cùng một lần gọi.

Bản tiếng Việt vẫn là bản chính. Bản dịch lệch số, sai thứ tiếng hay có lời khen chê thì bỏ, màn hình hiện bản tiếng Việt thay vào đó.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
from so import THANG  # noqa: E402

TIENG = ("en", "zh")
LOI_DAN = """
- Also give the same text in English (field ending in _en) and in Traditional Chinese as written in Hong Kong (field ending in _zh). Same meaning, nothing added or dropped. Keep every number in digits with the same unit: "480 triệu đồng" is "480 million VND" and "480 百萬越南盾". Months may be written the usual way of each language."""

SO = re.compile(r"\d+(?:[.,]\d+)*")
TEN_THANG = re.compile(r"\b(" + "|".join(t.capitalize() for t in THANG) + r")\b")
HAN = re.compile(r"[\u3400-\u9fff]")
# AI hay lẫn vài chữ giản thể vào bản phồn thể. Các cặp dưới đây chỉ có một cách đổi trong loại câu này, chữ giản thể nào ngoài bảng thì bỏ cả bản dịch.
DOI_CHU = str.maketrans(dict(zip("们这为国学网东业务实现进过时间对发开关应该项资数据线预测试师与经费认说读课页评审规则档获选总结报请处术决于几张并计画划写录员团队长语达标题类级给统设备动办机构产价质确误错证单没电邮议论问无将还让门户书见视频",
                                 "們這為國學網東業務實現進過時間對發開關應該項資數據線預測試師與經費認說讀課頁評審規則檔獲選總結報請處術決於幾張並計畫劃寫錄員團隊長語達標題類級給統設備動辦機構產價質確誤錯證單沒電郵議論問無將還讓門戶書見視頻")))
GIAN_THE = re.compile(r"[讯听传养关杯这还适选递逻酱针钟铁银锁锐链镜长闭闻阅阶阳阴随险隐难静韩顺须顾领颜风飞饭馆验骤鱼鸟龙]")
# Cách gọi ở Đài Loan đổi sang cách gọi ở Hong Kong.
CACH_GOI = {"專案": "項目", "使用者": "用戶", "計畫": "計劃", "軟體": "軟件", "硬體": "硬件", "網路": "網絡", "每周": "每週", "周數": "週數", "行動電話": "手機", "帳號": "帳戶",
            "視頻": "影片", "鏈接": "連結", "幻燈片": "投影片", "却": "卻"}
TIENG_VIET = re.compile(r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)
KHEN_CHE = re.compile(r"\b(excellent|impressive|outstanding|remarkable|promising|breakthrough|convincing|superior)\b|出色|優秀|卓越|亮眼|突破性|潛力巨大|說服力", re.I)


def _mot_so(n):
    if re.fullmatch(r"[1-9]\d{0,2}(?:[.,]\d{3})+", n):
        return re.sub(r"[.,]", "", n)
    if m := re.fullmatch(r"([1-9]\d{0,2}(?:([.,])\d{3})(?:\2\d{3})*)[.,](\d{1,2})", n):
        return re.sub(r"[.,]", "", m[1]) + "." + m[3]
    return n.replace(",", ".")


def so_chuan(s):
    """Các số trong câu, viết về một kiểu: 1.240, 1,240 và 1240 là một, November là 11."""
    return sorted({_mot_so(n) for n in SO.findall(TEN_THANG.sub(lambda m: f" {THANG[m[1].lower()]} ", s or ""))})


def _hong_kong(ban):
    """Đưa bản tiếng Trung về chữ phồn thể, cách gọi và cách ghi tiền của Hong Kong. 4.2億 thành 420 百萬, để số vẫn so được với bản tiếng Việt."""
    ban = ban.translate(DOI_CHU)
    for cu, moi in CACH_GOI.items():
        ban = ban.replace(cu, moi)
    ban = re.sub(r"(\d+(?:\.\d+)?)\s*億", lambda m: f"{round(float(m[1]) * 100, 4):g} 百萬", ban)
    ban = re.sub(r"(\d\s*)周", r"\1週", ban)
    ban = re.sub(r"(?<=[\u3400-\u9fff])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9%])(?=[\u3400-\u9fff])", " ", ban)
    ban = re.sub(r"“([^”]*)”", r"「\1」", ban)
    ban = re.sub(r"(?<=[\u3400-\u9fff」）]) *([,;:?!]) *", lambda m: "，；：？！"[",;:?!".index(m[1])], ban)
    return re.sub(r"(?<=[\u3400-\u9fff，。：；？！（）「」、]) +(?=[\u3400-\u9fff，。：；？！（）「」、])", "", ban)


def dung_tieng(ban, tieng):
    if tieng == "zh":
        return bool(HAN.search(ban)) and not GIAN_THE.search(ban)
    tu = ban.split()
    return not HAN.search(ban) and sum(bool(TIENG_VIET.search(t)) for t in tu) * 3 < len(tu)


def loc(goc, x, khoa):
    """Các bản dịch dùng được của một câu. x: câu trả lời của AI, bản dịch nằm ở khoa_en và khoa_zh."""
    ra = {}
    for t in TIENG:
        ban = str(x.get(f"{khoa}_{t}") or "").strip()
        ban = ban if "\n" in goc else re.sub(r"\s+", " ", ban)
        ban = _hong_kong(ban) if t == "zh" else ban
        if ban and ban != goc and len(ban) <= 3 * len(goc) + 60 and so_chuan(ban) == so_chuan(goc) and dung_tieng(ban, t) and not KHEN_CHE.search(ban):
            ra[t] = ban
    return ra
