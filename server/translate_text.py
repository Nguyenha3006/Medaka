"""Đổi câu máy soạn từ tiếng Việt sang tiếng Anh hoặc tiếng Trung phồn thể, để lá thư được duyệt đúng là thứ tiếng đội đọc.

Dùng từ điển soạn sẵn trong dictionaries/, cùng bộ với giao diện. Không gọi AI, không gửi gì ra ngoài. Câu nào không có trong từ điển thì giữ nguyên, không đoán.
Cách dò mẫu giống src/dich/dich.ts của giao diện; test/test_letter_languages.py giữ cho hai bên ra cùng một câu.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

DAY = Path(__file__).parent / "dictionaries"
TIENG = {"vi": "tiếng Việt", "en": "tiếng Anh", "zh": "tiếng Trung"}
CO_DAU = re.compile(r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
_L = r"[^\W\d_]"
KHONG_DAU = re.compile(rf"(?:^|(?<!{_L}))(?:[Tt]rang|tr|Xong|Cao|Xem|ghi|Video demo)(?!{_L})")
SO, TEP = r"[\d.,]*\d", r"[^\s,;:]+\.[A-Za-z0-9_]{2,5}"
TACH = [re.compile(x) for x in (r"(\n+)", r"((?<=[.!?:])\s+)", r"(^· | · )", r"(; )", r"( — )", r"(: )", r"(, )", r"( \()", r"( )(?=slide |trang |tr\.)")]
SO_VIET = re.compile(r"(?<![A-Za-z0-9_.,/])([1-9]\d{0,2}(?:\.\d{3})+|\d+)(,\d{1,2})?(?![A-Za-z0-9_,]|[.]\d)")
SO_IT = re.compile(r"(?<![\d.,/])1 (application|confirmed issue|judge|alert|file|page|week|day|hour|minute|second|project|school|class|issue|item|place|name|point|sentence|member|step|quote)(?:es|s)\b")
DUOI = r"(?:pptx?|pptm|pdf|docx?|xlsx?|xlsm|csv|txt|md|png|jpe?g|webp|html?|zip|eml)"
# Chỗ trong bảng tính: "Chi phí!B12" hoặc "Dự toán, đợt 1, hàng 2" (đã dịch: ", row 2", " 第 2 行"). Trang tính cũng có thể tên là "Q1, hàng 3" hay "Tháng 11!B2". Đội đặt tên trang tính tùy ý, Excel chỉ cấm : \\ / ? * [ ], nên lấy hết tới số hàng miễn là không vượt sang tệp kế tiếp.
TRANG_TINH = rf"(?:[^\s:]+\.{DUOI}|(?:(?![^\s,;:“”()]+\.{DUOI}(?!\w)|Zq\d+q\.tep)[^\n:\\/?*\[\]]){{1,40}}?)"
O_TINH = rf"(?: (?!(?:trang|slide) \d+(?!\d|![A-Z]|, (?:hàng|row) \d| 第 \d)){TRANG_TINH}(?:![A-Z]{{1,3}}\d{{1,7}}(?!\w)|(?:, (?:hàng|row)| 第) \d+(?!\d)(?: 行)?)+)"
TEP_O = rf"[^\s,;:“”()]+\.{DUOI}{O_TINH}"
CON_VIET = re.compile(rf"(?<!{_L})(?:trang|ghi|tr\.)\s?\d")   # "Budget.xlsx trang 5 ghi 1.860" không có chữ nào mang dấu nhưng vẫn là tiếng Việt
_TEN_TEP = {}   # tên tệp có dấu cách hay dấu tiếng Việt, để khi dịch không cắt đôi tên
THANG = "January February March April May June July August September October November December".split()


def doan_tieng(chu):
    """vi, en hoặc zh, đoán theo chữ."""
    if len(HAN.findall(chu)) * 4 > len(re.findall(r"\w", chu)):
        return "zh"
    tu = chu.split()
    return "vi" if sum(bool(CO_DAU.search(t)) for t in tu) * 5 > len(tu) else "en"


def con_viet(cau):
    """Câu còn chữ tiếng Việt ngoài phần trích trong ngoặc kép."""
    cau = re.sub(r"“[^”]*”|「[^」]*」|\"[^\"]*\"", " ", cau)
    for t in _ten_trong(cau):
        cau = re.sub(rf"{re.escape(t)}{O_TINH}?", "tệp"[0], cau)
    cau = re.sub(TEP_O, "t", cau)
    return bool(CO_DAU.search(cau) or CON_VIET.search(cau))


def nho_tep(ten):
    """Ghi nhớ tên tệp của hồ sơ. "Pitch deck.pptx trang 5" phải được dịch thành "Pitch deck.pptx page 5", không phải để nguyên cả câu."""
    for t in ten:
        if t and t not in _TEN_TEP and (re.search(r"[\s,;:]", t) or not t.isascii()):
            if len(_TEN_TEP) > 20000:
                _TEN_TEP.clear()
            _TEN_TEP[t] = None


def che_cho(chu, giu):
    """Đổi mỗi tên tệp và chỗ trong bảng tính thành một ký tự riêng, cất chữ gốc vào giu. Nơi tách câu dùng để không cắt đôi trang tính tên "1. Dự toán"."""
    for t in _ten_trong(chu):
        chu = re.sub(rf"{re.escape(t)}{O_TINH}?", lambda m: giu.append(m[0]) or chr(0xE100 + len(giu) - 1), chu)
    return re.sub(TEP_O, lambda m: giu.append(m[0]) or chr(0xE100 + len(giu) - 1), chu)


def mo_cho(chu, giu):
    return re.sub("[\ue100-\uf8ff]", lambda m: giu[i] if (i := ord(m[0]) - 0xE100) < len(giu) else m[0], chu)


def _ten_trong(chu):
    return tuple(sorted((t for t in _TEN_TEP if t in chu), key=len, reverse=True)) if "." in chu else ()


def ngay(d, tieng="vi"):
    return f"{d.day} {THANG[d.month - 1]} {d.year}" if tieng == "en" else f"{d.year} 年 {d.month} 月 {d.day} 日" if tieng == "zh" else f"{d.day}/{d.month}/{d.year}"


def _doi_so(s):
    return SO_VIET.sub(lambda m: m[1].replace(".", ",") + ("." + m[2][1:] if m[2] else ""), s)


def _con_lai(s):
    return sum(bool(CO_DAU.search(t) or KHONG_DAU.search(t)) for t in s.split())


def _sua_en(s):
    return re.sub(r"(?<![\d.,/])1 people\b", "1 person", SO_IT.sub(r"1 \1", s))


_H = r"\u3400-\u9fff\uf900-\ufaff"
_DAU = {",": "，", ":": "：", ";": "；", "?": "？", "!": "！", ".": "。"}


def _sua_zh(s):
    s = re.sub(r"“([^”]*)”", r"「\1」", s)
    s = re.sub(rf"\s*\(([^()]*[{_H}][^()]*)\)", r"（\1）", s)
    s = re.sub(rf"(?<=[{_H}」）\ue001])\s?([,;:?!.])(?=\s|$)\s?", lambda m: _DAU[m[1]], s)
    s = re.sub(rf"(?<=\S)([,;:]) (?=[{_H}「（])", lambda m: _DAU[m[1]], s)
    s = re.sub(r" ?([，。：；？！、（）]) ?", r"\1", s)
    s = re.sub(rf"(?<=[{_H}])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9%])(?=[{_H}])", " ", s)
    return re.sub(rf"(?<=[{_H}，。：；？！（）「」、]) +(?=[{_H}，。：；？！（）「」、])", "", s)


class _Bo:
    def __init__(self, tieng):
        self.dung, self.mau, self.sua = {}, [], _sua_en if tieng == "en" else _sua_zh
        self.hang = r", row \1" if tieng == "en" else r" 第 \1 行"
        for vi, ra in json.loads((DAY / f"{tieng}.json").read_text(encoding="utf-8")).items():
            if not re.search(r"\{\d", vi):
                self.dung[vi] = ra
                continue
            chi_so = bool(re.fullmatch(r"\{0\}%? .{1,10}", vi)) and "{1" not in vi
            manh = re.split(r"\{(\d)(?::(so|tep))?\}", vi)
            thu_tu, mau = [], ""
            for i in range(0, len(manh), 3):
                mau += re.escape(manh[i])
                if i + 1 < len(manh):
                    thu_tu.append(manh[i + 1])
                    mau += f"({SO})" if manh[i + 2] == "so" or chi_so else f"({TEP})" if manh[i + 2] == "tep" else "(.*?)"
            chu = manh[::3]
            self.mau.append((chu[0], chu[-1], re.compile(mau, re.S), thu_tu, re.sub(r"\{(\d):\w+\}", r"{\1}", ra), sum(map(len, chu))))
        self.mau.sort(key=lambda m: -m[5])
        self.muc = {vi: ra for vi, ra in self.dung.items() if " và " in vi and vi[0].isupper() and len(vi) < 60 and vi[-1] not in ".?!:"}
        self.nho = {}

    def _mot(self, s, sau):
        if s in self.dung:
            return self.dung[s]
        if not CO_DAU.search(s) and not KHONG_DAU.search(s):
            return _doi_so(s)
        dau, thuong = s[0], s[0].lower()
        doi = thuong if dau == dau.upper() else dau.upper()
        if (kia := self.dung.get(doi + s[1:])) is not None:
            return (kia[:1].upper() if doi == thuong else kia[:1].lower()) + kia[1:]
        if sau > 6:
            return s
        if s in self.nho:
            return self.nho[s]
        tot, it = s, _con_lai(s)

        def thu(ra):
            nonlocal tot, it
            if (n := _con_lai(ra)) < it:
                tot, it = ra, n

        def theo_mau(c, xong=lambda ra: ra):
            for dau_m, cuoi, mau, thu_tu, ra, _ in self.mau:
                if not it:
                    return
                if c.startswith(dau_m) and c.endswith(cuoi) and (k := mau.fullmatch(c)):
                    gt = {n: self._nho(k[i], sau + 1) for i, n in enumerate(thu_tu, 1)}
                    thu(xong(re.sub(r"\{(\d)\}", lambda m: gt.get(m[1], ""), ra)))
        theo_mau(s)
        if it and doi == thuong and doi != dau:
            theo_mau(doi + s[1:], lambda ra: ra[:1].upper() + ra[1:])
        for t in TACH:
            if not it:
                break
            manh = t.split(s)
            if len(manh) > 1:
                thu("".join(x if i % 2 else self._nho(x, sau + 1) for i, x in enumerate(manh)))
        if len(self.nho) > 5000:
            self.nho.clear()
        self.nho[s] = tot
        return tot

    def _nho(self, s, sau):
        k = re.fullmatch(r"(\s*)(.*?)(\s*)", s, re.S)
        return k[1] + self._mot(k[2], sau) + k[3] if k[2] else s

    def dich(self, s, ten=()):
        if not s.strip():
            return s
        giu, rieng = [], []

        def thay(ra):
            rieng.append(re.sub(r", hàng (\d+)$", self.hang, ra))
            return f"Zq{len(rieng) - 1}q.tep"   # nhìn như một tên tệp gọn, nên khớp mọi mẫu câu có tên tệp

        def cat(m):
            giu.append(self.dung.get(m[1], m[1]))
            return f"“\ue000{len(giu) - 1}\ue001”"
        k = re.fullmatch(r"(\s*(?:[-•]\s+)?)(.*?)(\s*)", re.sub(r"“([^”]*)”", cat, s), re.S)
        ra = self.dung.get(s.strip())
        if ra is None:
            cau = k[2]
            for t in ten:
                cau = re.sub(rf"{re.escape(t)}{O_TINH}?", lambda m: thay(m[0]), cau)
            cau = re.sub(TEP_O, lambda m: thay(m[0]), cau)
            cau = re.sub(r"[ \t\u00a0]+", " ", re.sub(r"[ \t]*\n[ \t]*", "\n", cau))
            ra = self._mot(cau, 0)
            if _con_lai(ra):   # tên phần có chữ "và", như "Thông tin chung và đội dự án", đứng giữa câu thì không được cắt đôi
                che = cau
                for vi in sorted((x for x in self.muc if x in cau), key=len, reverse=True):
                    che = che.replace(vi, f"Zq{len(rieng)}q.tep") if vi in che else che
                    rieng.append(self.muc[vi])
                if che != cau and _con_lai(kia := self._mot(che, 0)) < _con_lai(ra):
                    ra = kia
        ra = re.sub(rf"Zq(\d+)q\.tep( (?=[{_H}]))?", lambda m: (x := rieng[int(m[1])]) + ("" if re.search(r" 第 \d+ 行$", x) else m[2] or ""), self.sua(ra))
        return k[1] + re.sub("\ue000(\\d+)\ue001", lambda m: giu[int(m[1])], ra) + k[3]


@lru_cache(None)
def _bo(tieng):
    return _Bo(tieng)


@lru_cache(4096)
def _dich(chu, tieng, ten):
    return "\n".join(_bo(tieng).dich(d, ten) for d in chu.split("\n"))


def dich(chu, tieng):
    """Từng dòng một. tieng là vi thì trả lại nguyên."""
    return chu if tieng == "vi" or not chu else _dich(chu, tieng, _ten_trong(chu))
