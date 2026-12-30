"""Đọc hồ sơ tiếng Trung. Từ ngữ nằm ở config/chinese-terms.json.

Phần lõi trong loi/ đã khóa và viết cho tiếng Việt, tiếng Anh: nó tìm số bằng khoảng trắng quanh số, mà chữ Trung viết liền ("共有4人").
Tệp này nối thêm vào các hàm đó lúc nạp, không sửa loi/. Câu không có chữ Trung thì đi đúng đường cũ, kết quả không đổi.
Tệp nào lấy hàm hay mẫu chữ từ loi/ về dùng thì nạp tệp này trước.
"""
import copy
import io
import json
import re
import sys
import threading
import time
import unicodedata
import zlib
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[2]))
from cryptography.exceptions import UnsupportedAlgorithm  # noqa: E402
from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4  # noqa: E402
from cryptography.hazmat.primitives.ciphers import Cipher  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
from openpyxl.cell.read_only import ReadOnlyCell  # noqa: E402
from openpyxl.worksheet._reader import WorkSheetParser  # noqa: E402
from pdfminer import pdfdocument, pdftypes  # noqa: E402
from pdfminer.arcfour import Arcfour  # noqa: E402
from pdfminer.cmapdb import FileUnicodeMap  # noqa: E402
from pdfminer.converter import PDFLayoutAnalyzer  # noqa: E402
from pdfminer.lzw import LZWDecoder  # noqa: E402
from pdfminer.psparser import PSStackParser  # noqa: E402

import paths as duong_dan  # noqa: E402
import ai_doc  # noqa: E402
import api  # noqa: E402
import doc_tep  # noqa: E402
import kiem  # noqa: E402
import nhanh  # noqa: E402
import so  # noqa: E402
from so_cai import LoiSo  # noqa: E402

TU = json.loads((duong_dan.CAU_HINH / "chinese-terms.json").read_text(encoding="utf-8-sig"))
_H = "\u3005\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
HAN = re.compile(f"[{_H}]")
LIEN = re.compile(f"[{_H}\u3000-\u303f\uff00-\uffef]")   # chữ Trung và dấu câu của nó: hai chữ này đứng cạnh nhau thì không có khoảng trắng
_CHU = rf"[^\W{_H}]"   # chữ hoặc số không phải chữ Trung

# --- Chữ: tệp PDF in từ Chrome, Edge hay ghi "月" bằng mã của bộ thủ, nhìn giống hệt nhưng máy coi là chữ khác
_BO_THU = dict(zip("⺠⻄⻆⻑⻘⻝⻣⻤⻩⻓⻔⻉⻋⻅⻚⻛⻜⻢⻥⻦⻨⻬⻮⻰⻳", "民西角長青食骨鬼黄长门贝车见页风飞马鱼鸟麦齐齿龙龟"))
_LA = re.compile("[\u2e80-\u2fdf]")


def chuan(s):
    return _LA.sub(lambda m: _BO_THU.get(m[0]) or unicodedata.normalize("NFKC", m[0]), s)


_GIAN = {c[0]: c for c in TU["gian_the"].split()}


def _mau(ten):
    """Các từ của một mục thành mẫu tìm chữ, nhận cả phồn thể và giản thể."""
    return "|".join("".join(f"[{_GIAN[c]}]" if c in _GIAN else re.escape(c) for c in tu) for tu in sorted(ten, key=len, reverse=True))


# --- Số và ngày
_SO_HAN = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "兩": 2, "两": 2}
_HANG = {"十": 10, "百": 100, "千": 1000}
_LON = {"萬": 10**4, "万": 10**4, "億": 10**8, "亿": 10**8}
_SO_VIET = "[零〇一二兩两三四五六七八九十百千萬万億亿]+"
_NAM_HAN = "二[零〇][一二三四五六七八九零〇]{2}"


def so_han(s):
    """'三十二' -> 32, '一萬二千' -> 12000, '二零二六' -> 2026."""
    if len(s) > 1 and all(c in _SO_HAN for c in s):
        return int("".join(str(_SO_HAN[c]) for c in s))
    tong = phan = so_ = 0
    for c in s:
        if c in _SO_HAN:
            so_ = _SO_HAN[c]
        elif c in _HANG:
            phan, so_ = phan + (so_ or 1) * _HANG[c], 0
        else:
            tong, phan, so_ = (tong + phan + so_ or 1) * _LON[c], 0, 0
    return tong + phan + so_


def doi_so(s):
    """Câu tiếng Trung viết lại cho phần lõi tìm được số: '現有1.2萬名學生' -> '現有 12000 名學生', '九成' -> '90 %', '百分之八十八' -> '88 %'. Chỉ dùng để so số, không ghi vào sổ."""
    s = re.sub("[０-９．，％]", lambda m: unicodedata.normalize("NFKC", m[0]), s)
    s = re.sub(r"(\d+(?:[.,]\d+)*)\s*([千萬万億亿])", lambda m: m[0] if (n := so.ra_so(m[1])) is None else f" {round(n * ({**_HANG, **_LON}[m[2]]), 6):.15g} ", s)
    s = re.sub(rf"百分之({_SO_VIET})", lambda m: f" {so_han(m[1])} % ", s)
    s = re.sub(r"([一二三四五六七八九])成(?:(半)|([一二三四五六七八九]))?(?![果員员立本功績绩熟長长])", lambda m: f" {_SO_HAN[m[1]] * 10 + (5 if m[2] else _SO_HAN.get(m[3], 0))} % ", s)
    s = re.sub(_SO_VIET, lambda m: f" {so_han(m[0])} ", s)
    return re.sub(rf"(?<=\d)(?=[{_H}])|(?<=[{_H}])(?=\d)", " ", s)


def ngay(cau):
    """Tháng ghi kiểu '2026年11月', '二零二六年十一月', '2026/11'."""
    if not HAN.search(cau):
        return []
    ra = [(m[1], m[2]) for m in re.finditer(rf"(20\d\d|{_NAM_HAN})\s*年\s*(\d{{1,2}}|[一二三四五六七八九十]{{1,3}})\s*月", cau)]
    ra += [(m[1], m[2]) for m in re.finditer(r"(?<![\d/.-])(20\d\d)[/.-](\d{1,2})(?:[/.-]\d{1,2})?(?![\d/])", cau)]
    so_ = lambda x: int(x) if x.isdecimal() and x.isascii() else so_han(x)  # noqa: E731
    return [f"{so_(n)}-{so_(t):02d}" for n, t in ra if 1 <= so_(t) <= 12]


# --- Câu trích
def nguyen_van(cau, trang):
    """Câu có đúng từng chữ trên trang. Đầu hay cuối câu là chữ Trung thì không cần khoảng trắng; là số hay chữ Latinh thì vẫn không được cắt giữa số."""
    cau = so.gon(cau)
    return bool(cau) and bool(re.search((rf"(?<!{_CHU})(?<![.,])" if not LIEN.match(cau[0]) else "") + re.escape(cau) + (rf"(?!{_CHU})" if not LIEN.match(cau[-1]) else ""), so.gon(trang)))


def tim_cau(cau, trang):
    """Đoạn thật trên trang chỉ khác câu AI chép ở khoảng trắng và kiểu dấu câu. None nếu không có, hoặc có ở hai chỗ viết khác nhau."""
    trang, chu, vt = so.gon(trang), [], []
    for i, c in enumerate(trang):
        for x in unicodedata.normalize("NFKC", c):
            if not x.isspace():
                chu.append(x)
                vt.append(i)
    lien, can = "".join(chu), "".join(unicodedata.normalize("NFKC", so.gon(cau)).split())
    tot = {trang[vt[m.start()]:vt[m.start() + len(can) - 1] + 1] for m in re.finditer(f"(?={re.escape(can)})", lien)} if can else set()
    tot = {x for x in tot if nguyen_van(x, trang)}
    return tot.pop() if len(tot) == 1 else None


# --- Tiêu đề, bảng tiền
_DAU_SO = re.compile(r"^(?:第?[一二三四五六七八九十\d]+(?:部分|部份|章|節|节)?\s*[、.．:：)）]?|[（(][一二三四五六七八九十\d]+[）)])\s*")
_PHAN = [({so.gon(x).casefold() for x in p["ung_voi"]}, [(re.compile(_mau([t])), len(t) >= 4) for t in p["cach_goi"]]) for p in TU["phan"]]


def goi_la(tua, cach_goi):
    ten = {so.gon(x).casefold() for x in cach_goi}
    can = [m[0] for t in (tua, _DAU_SO.sub("", tua)) if (m := re.search(f"[{_H}]+", t))]   # tiêu đề hai thứ tiếng thì lấy phần chữ Trung
    return any(mau.match(t) if dai else mau.fullmatch(t) for ung_voi, ds in _PHAN if ung_voi & ten for mau, dai in ds for t in can)


_TIEN = re.compile(r"(百萬|百万|千萬|千万|萬|万|千)?\s*(?:(港元|港幣|港币)|(美元|美金)|(越南盾))")


def _don_vi(chu):
    return {(next(t for t, x in zip(("HKD", "USD", "VND"), m.groups()[1:]) if x), so_han(m[1]) if m[1] else 1) for m in _TIEN.finditer(chu)}


def _don_vi_bang(goc):
    def ham(dong, d):
        if (ra := goc(dong, d)) or not d.get("bang"):
            return ra
        tieu_de, tren = so.dau_bang(dong, d)
        thay = _don_vi(tieu_de) or _don_vi(tren if re.search("單位|单位", tren) else "")
        return thay.pop() if len(thay) == 1 else None
    return ham


def _so_tien_o(goc):
    def ham(o):
        if (ra := goc(o)) is not None or not (HAN.search(o) or re.search("[０-９]", o)):
            return ra
        return goc(re.sub(r"\s*(?:港元|港幣|港币|美元|元|圓|圆)\s*$", "", doi_so(o)).strip())
    return ham


# --- Tệp chữ không ghi bảng mã
_HAY_GAP = set("".join(re.findall(f"[{_H}]", json.dumps(TU, ensure_ascii=False))) + "的一是在不了有和人這这中大為为上個个國国我以要他時时來来用們们生到作地於于出就分對对成會会可主發发年動动同工也能下過过子說说產产種种面而方後后多定行學学法所民得經经十三之進进著着等部度家電电力裡里如水化高自二理起小物現现實实加量都兩两體体制機机當当使點点從从業业去把性好應应開开它合還还因由其些然前外天政四日社義义事平形相全表間间樣样與与關关各重新線线內内數数正心反你明看原又利比或但質质氣气第向道此變变條条只沒没結结解問问意建月公無无系很情者最立代想已通並并提直題题程展五果料象員员位入常文總总次品式活設设及管特件長长求老頭头基資资邊边流路級级少圖图山統统接知較较將将組组見见計计別别手期根論论農农指幾几九區区強强放決决西做必先回則则任取處处給给色光門门即保治北造百規规熱热領领七海口東东導导器志世金增爭争階阶術术極极交受聯联認认六共權权收證证改清己美再轉转更單单風风切打白教速花帶带安場场身車车例真務务具萬万每目至達达走積积示議议聲声報报完類类八離离名確确科張张信馬马節节話话米整空元況况今集溫温傳传土許许步群廣广石記记需段研界拉林律且究觀观越織织裝装影算低持音眾众書书布復复容兒儿須须際际商非驗验連连斷断深難难近千週周委素技備备半辦办青省列習习響响約约般史感勞劳便團团往歷历市何除消構构府稱称太準准精值號号率族維维劃划選选標标寫写存候親亲快效院查眼按格易置派層层片始卻却專专狀状育廠厂京識识適适屬属圓圆包火住調调滿满縣县局照參参細细引聽听該该價价嚴严費费預预額额項项軟软支付款軍军課课師师校")


def doan_ma(nd):
    """Bảng mã của một tệp chữ Trung không phải UTF-8: "big5hkscs", "gb18030", hoặc None khi không phải chữ Trung.

    Phần lớn tệp GB18030 cũng mở được bằng Big5, ra toàn chữ Hán hiếm. Bản nào nhiều chữ hay gặp hơn hẳn thì là bản đúng; không hơn hẳn thì giữ Big5."""
    diem = {}
    for ma in ("big5hkscs", "gb18030"):
        try:
            chu = nd.decode(ma)
        except UnicodeError:
            continue
        lien = sum(len(x) for x in re.findall(r"[\u3400-\u9fff\u3000-\u303f\uff00-\uffef]{2,}", chu))
        if lien >= 0.6 * sum(c > "\x7f" for c in chu):   # chữ Trung thật đi liền nhau; tiếng Việt mở nhầm thì chữ Hán nằm lẻ giữa chữ cái
            han = re.findall(r"[\u3400-\u9fff\ue000-\uf8ff]", chu)   # mở nhầm bảng mã thì hay lẫn chữ thuộc vùng dành riêng
            diem[ma] = sum(c in _HAY_GAP for c in han) / max(1, len(han))
    if diem.get("gb18030", 0) >= max(0.35, diem.get("big5hkscs", 0) + 0.2):
        return "gb18030"
    return "big5hkscs" if "big5hkscs" in diem else None


# --- Hạn cho một tệp: tệp nhỏ có thể nở ra hàng GB, hoặc bắt máy vẽ đi vẽ lại một hình hàng triệu lần
TOI_DA_LUONG = 64 * 2**20   # một phần nén trong PDF
NHIEU_NET = 150_000   # số chữ và nét vẽ trên một trang PDF; một trang A4 kín chữ có chừng 5.000 chữ
HAN_DOC, HAN_NOP = 12, 40   # giây máy thật sự làm việc: cho một lượt đọc một tệp, và cho mọi tệp của một lần nộp. 60 trang chữ dày mất chừng 4 giây một lượt. Tính theo đồng hồ thì được gấp đôi, vì máy còn làm việc khác
_han = threading.local()


class QuaLon(Exception):
    """Tệp này đọc quá lâu hoặc nở ra quá lớn. Câu lỗi để người nộp đọc."""


NO_LON = "phần nén trong tệp nở ra quá lớn. Xuất lại PDF từ phần mềm soạn thảo rồi nộp lại"


def qua_lon(e):
    """Lỗi QuaLon nằm trong e, dưới các lớp lỗi mà lõi và pdfplumber bọc thêm. Không có thì None."""
    for _ in range(9):
        if e is None or isinstance(e, QuaLon):
            return e
        e = e.__cause__ or e.__context__


def _dong_ho():
    """Đồng hồ của riêng luồng này, không chạy trong lúc đứng đợi khóa."""
    return time.monotonic() - getattr(_han, "cho", 0)


@contextmanager
def giu(khoa):
    """Giữ một khóa dùng chung. Lúc đợi nơi khác nhả khóa không tính vào hạn đọc tệp, kẻo nhiều người xem trang thì tệp thường cũng bị báo đọc quá lâu."""
    dau = time.monotonic()
    with khoa:
        _han.cho = getattr(_han, "cho", 0) + time.monotonic() - dau
        yield


def con_gio():
    if (toi := getattr(_han, "toi", None)) is not None and (time.thread_time() > toi[0] or _dong_ho() > toi[1]):
        raise QuaLon("máy đọc quá lâu mà chưa xong. Chia tệp thành nhiều phần nhỏ hơn, hoặc bỏ bớt hình vẽ và trang phụ rồi nộp lại")


@contextmanager
def han(giay, nop=None):
    """Việc làm bên trong phải xong trong số giây này; con_gio() ở các vòng lặp dài sẽ dừng nó. nop: phần còn lại của cả lần nộp, trừ dần."""
    cu, dau, dong_ho = getattr(_han, "toi", None), time.thread_time(), _dong_ho()
    giay = min(giay, nop["con"]) if nop else giay
    _han.toi = (dau + giay, dong_ho + 2 * giay) if cu is None else (min(cu[0], dau + giay), min(cu[1], dong_ho + 2 * giay))
    try:
        yield
    finally:
        _han.toi = cu
        if nop:
            nop["con"] -= max(time.thread_time() - dau, (_dong_ho() - dong_ho) / 2)


def cua_nop(ten, nd):
    """Hạn chung của lần nộp có tệp này, nếu lõi vừa đọc nó. Mỗi tệp hỏi một lần, để nơi khác đọc lại đúng tệp đó thì có hạn riêng."""
    nop = getattr(_han, "nop", None)
    if nop and (ten, len(nd)) in nop["tep"]:
        nop["tep"].remove((ten, len(nd)))
        return nop
    return None


def _co_han_doc(loi):
    def ham(p):
        ra = []
        with han(HAN_DOC, getattr(_han, "dang_nop", None)):
            for x in loi(p):
                ra.append(x)
                con_gio()
        return ra
    return ham


def _noi_ro(tach):
    """Lõi báo mọi lỗi là "không mở được tệp". Tệp bị dừng vì quá lâu hay quá lớn thì nói đúng lý do."""
    def ham(cac):
        _han.nop = _han.dang_nop = {"con": HAN_NOP, "tep": []}
        try:
            ra = tach(cac)
            _han.nop["tep"] = [(ten, len(nd)) for ten, nd, *_ in ra]
            return ra
        except Exception as e:
            if q := qua_lon(e):
                raise LoiSo(f"{str(e.detail).rsplit(': ', 1)[0]}: {q}.") from e
            raise
        finally:
            _han.dang_nop = None
    return ham


# pdfminer giải nén và tính mọi thứ bằng Python, không có giới hạn nào. Các hàm dưới đây thay hoặc bọc đúng những chỗ có thể chạy mãi.
# Chặn ở đây được cả tệp có mật khẩu, thứ mà lúc nhận tệp intake_channels.py chưa nhìn vào được.
class _Zlib:
    error = zlib.error

    class decompressobj:
        def __init__(self):
            self.x, self.n = zlib.decompressobj(), 0

        def decompress(self, nd):
            ra = self.x.decompress(nd, TOI_DA_LUONG + 1 - self.n)
            self.n += len(ra)
            if self.n > TOI_DA_LUONG:
                raise QuaLon(NO_LON)
            return ra

    @classmethod
    def decompress(cls, nd):
        x = cls.decompressobj()
        ra = x.decompress(nd)
        if not x.x.eof:
            raise zlib.error("incomplete or truncated stream")
        return ra


def _gop(cac):
    """Nối các đoạn đang giải nén, dừng khi quá lớn hoặc quá lâu."""
    ra = bytearray()
    for x in cac:
        ra += x
        if len(ra) > TOI_DA_LUONG:
            raise QuaLon(NO_LON)
        con_gio()
    return bytes(ra)


def _doan_lap(nd):
    """RunLengthDecode: byte dưới 128 là số byte chép nguyên, trên 128 là số lần lặp byte kế tiếp."""
    i = 0
    while i < len(nd) and nd[i] != 128:
        n = nd[i]
        yield nd[i + 1:i + n + 2] if n < 128 else nd[i + 1:i + 2] * (257 - n)
        i += n + 2 if n < 128 else 2


def _khong_qua(goc, muc):
    def ham(*a):
        if len(a[-1]) > muc:
            raise QuaLon(NO_LON)
        return goc(*a)
    return ham


def _nho_nhin_gio(goc):
    def ham(*a):
        con_gio()
        return goc(*a)
    return ham


def _dem_ma(goc):
    def ham(self, *a):
        if len(self.cid2unichr) > 200_000:   # phông chữ nhiều nét nhất có 65.536 hình chữ
            raise QuaLon(NO_LON)
        return goc(self, *a)
    return ham


def _dem_net(goc):
    def ham(self, *a, **k):   # pdfplumber tạo một máy vẽ mới cho mỗi trang
        self.so_net = getattr(self, "so_net", 0) + 1
        if self.so_net > NHIEU_NET:
            raise QuaLon("một trang có hơn 150.000 chữ và nét vẽ, máy không đọc được. Đổi hình vẽ đó thành ảnh rồi nộp lại")
        return goc(self, *a, **k)
    return ham


def _rc4(khoa):
    """Tệp đặt mật khẩu kiểu cũ: pdfminer giải mã bằng Python, 1 MB mất cả chục giây."""
    try:
        ham = Cipher(ARC4(khoa), None).encryptor().update
    except (ValueError, UnsupportedAlgorithm):   # khóa dài lỡ cỡ, hiếm
        cham = _nho_nhin_gio(Arcfour(khoa).process)
        ham = lambda nd: b"".join(cham(nd[i:i + 65536]) for i in range(0, len(nd), 65536))  # noqa: E731
    return SimpleNamespace(encrypt=ham, decrypt=ham)


def _chan_pdfminer():
    pdftypes.zlib = _Zlib
    pdftypes.lzwdecode = lambda nd: _gop(LZWDecoder(io.BytesIO(nd)).run())
    pdftypes.rldecode = lambda nd: _gop(_doan_lap(nd))
    pdftypes.ccittfaxdecode = lambda nd, _: b""   # ảnh fax: không nơi nào ở đây lấy điểm ảnh qua pdfminer, và trong đó không có chữ
    pdftypes.apply_png_predictor, pdftypes.apply_tiff_predictor = (_khong_qua(f, 2**24) for f in (pdftypes.apply_png_predictor, pdftypes.apply_tiff_predictor))
    pdfdocument.Arcfour = _rc4
    PSStackParser.nextobject = _nho_nhin_gio(PSStackParser.nextobject)
    FileUnicodeMap.add_cid2unichr = _dem_ma(_nho_nhin_gio(FileUnicodeMap.add_cid2unichr))
    PDFLayoutAnalyzer.render_char, PDFLayoutAnalyzer.paint_path = _dem_net(PDFLayoutAnalyzer.render_char), _dem_net(PDFLayoutAnalyzer.paint_path)


# --- Excel: chỉ duyệt ô có thật
class _BoDoc(WorkSheetParser):
    """Bộ đọc của openpyxl, giữ lại thêm phần mở rộng của trang (định dạng có điều kiện kiểu mới nằm ở đó)."""
    mo_rong = None

    def parse_extensions(self, e):
        self.mo_rong = copy.deepcopy(e)


def hang_that(ws, chu_nhieu_mau=False):
    """(số hàng, [ô]) của từng hàng có ô ghi trong tệp; ws mở bằng read_only. Đọc hết thì ws.bo_doc có thêm cột, hàng, ô gộp và định dạng của trang.

    Không dùng iter_rows: nó dựng cả những ô trống ở giữa, nên một ô ở XFD1048576 thành 17 tỷ ô và làm máy đứng."""
    wb, cuoi = ws.parent, 0
    with ws._get_source() as nguon:
        ws.bo_doc = _BoDoc(nguon, ws._shared_strings, data_only=wb.data_only, epoch=wb.epoch, date_formats=wb._date_formats, timedelta_formats=wb._timedelta_formats, rich_text=chu_nhieu_mau)
        for i, hang in ws.bo_doc.parse():
            if i > cuoi:
                cuoi = i
                yield i, [ReadOnlyCell(ws, **o) for _, o in sorted({o["column"]: o for o in hang}.items())]


def _xlsx(p):
    """Như doc_tep._xlsx, ra đúng các dòng đó."""
    wb = load_workbook(p, data_only=True, read_only=True)
    try:
        for ws in wb:
            for i, hang in hang_that(ws):
                if o := [str(x.value) for x in hang if x.value is not None]:
                    yield f"{ws.title}, hàng {i}", " | ".join(o), None
    finally:
        wb.close()


# --- Nối vào phần lõi
def _them(goc, ham):
    """Đường cũ trước. Không thấy mà câu có chữ Trung thì mới dùng thêm phần ở đây."""
    return lambda *a: goc(*a) or (any(isinstance(x, str) and HAN.search(x) for x in a) and ham(*a))


def _dien_thoai():
    """Số điện thoại Hong Kong, Việt Nam, Trung Quốc, số có mã vùng, và các dãy số dài khác. Không lấy ngày giờ, năm, số tiền và số lượng, vì AI cần đọc những số đó."""
    khong_truoc = rf"(?<!{_CHU})(?<![,.])" + "".join(rf"(?<!{re.escape(t)})(?<!{re.escape(t)} )" for t in ("$", "HKD", "USD", "VND", "VNĐ", "₫", "¥"))
    don_vi = r"đồng|đ(?!\w)|₫|vn[dđ]|hk[d$]|us[d$]|rmb|元|港元|港幣|美元|nghìn|ngàn|triệu|tỷ|lượt|người|học sinh|học viên|sinh viên|hồ sơ|bản ghi|sản phẩm|thousand|million|users?(?!\w)|views?(?!\w)|downloads?(?!\w)|students?(?!\w)|people|visits?(?!\w)|(?:row|record|item|file|page|word)s?(?!\w)|%|人|次|名|份"
    het = rf"(?!{_CHU}|[.,]\d| ?(?i:{don_vi}))"
    ngay = r"(?!(?:19|20)\d\d[ -]?(?:0[1-9]|1[0-2])[ -]?(?:0[1-9]|[12]\d|3[01])(?!\d))(?!(?:19|20)\d\d[ -](?:19|20)\d\d(?!\d))(?!\d\d?-\d\d?-(?:19|20)\d\d(?!\d))"
    noi = r"[ .\-]?"
    ma_vung = rf"\+\d{{1,3}}{noi}(?:\(\d{{1,4}}\){noi})?\d(?:{noi}\d){{5,11}}|\(\+?\d{{1,3}}\){noi}\d(?:{noi}\d){{6,11}}"
    viet = rf"0[235789](?:{noi}\d){{8,9}}"
    trung = rf"1[3-9]\d{noi}\d{{4}}{noi}\d{{4}}"
    hong_kong = rf"(?:852{noi})?[235679]\d{{3}}{noi}(?!\d000(?!\d))\d{{4}}"
    # Dãy từ 8 chữ số trở lên không thuộc các kiểu trên. Nhóm ba chữ số cách nhau bằng dấu cách và kết thúc bằng 000 là số tiền.
    khac = r"(?!\d{1,3}(?: \d{3})*(?: 000)(?!\d))(?!\d*000(?!\d))\d(?:[ -]?\d){7,13}(?![ -]?\d)"
    return re.compile(rf"{khong_truoc}(?:{ma_vung}|{ngay}(?:{viet}|{trung}|{hong_kong}|{khac})){het}")


def _che_lien_he(chu, kho):
    """Như ai_doc._che, nhưng hồ sơ có sẵn chữ "[phone_1]" thì đánh số khác đi, để lúc đổi lại không thay nhầm chữ của đội."""
    co_san = {m[0] for m in re.finditer(r"\[(?:email|phone)_\d+\]", chu)}

    def thay(loai):
        def f(m):
            nhan = next((k for k, v in kho.items() if v == m[0]), None)
            if not nhan:
                n = len(kho) + 1
                while f"[{loai}_{n}]" in co_san or f"[{loai}_{n}]" in kho:
                    n += 1
                nhan = f"[{loai}_{n}]"
            kho[nhan] = m[0]
            return nhan
        return f
    return ai_doc.DIEN_THOAI.sub(thay("phone"), ai_doc.EMAIL.sub(thay("email"), chu))


def _du_so(cu):
    """Ba tệp ghi ba con số khác nhau thì nêu đủ cả ba, không chỉ hai số gặp trước. Số đo ở thời điểm khác (81% tháng 6, 89% tháng 11) không phải là mâu thuẫn nên không gộp vào."""
    def moi(cac_so):
        cac_so = list(cac_so)
        ra = cu(cac_so)
        for p in ra:
            if p["loai"] not in ("mau_thuan", "can_hoi") or len(p["nguon"]) != 2:
                continue
            dau, them = p["nguon"][0], []
            for m in cac_so:
                co = [*p["nguon"], *them]
                if (m["chi_tieu"], m["loai"]) == (dau["chi_tieu"], dau["loai"]) and all(m["gia_tri"] != x["gia_tri"] and not kiem._cung_cau(m, x) for x in co) \
                        and all(not (m.get("thoi_diem") and x.get("thoi_diem")) or m["thoi_diem"] == x["thoi_diem"] for x in co):
                    them.append(m)
            if them:
                dau, _, ly_do = p["noi_dung"].partition("; ")
                tien = "HKD " if "HKD " in dau else ""
                them_chu = [f"{tien if not isinstance(m['gia_tri'], str) else ''}{m['gia_tri']}" for m in them]
                p["nguon"] += them
                p["noi_dung"] = ", ".join(dau.split(" và ")) + "".join(f", {x}" for x in them_chu[:-1]) + f" và {them_chu[-1]}" + (f"; {ly_do}" if ly_do else "")
        return ra
    return moi


def _noi():
    doc_tep.DOC[".xlsx"] = _xlsx
    doc_tep.DOC.update({k: _co_han_doc(f) for k, f in doc_tep.DOC.items()})
    api._tach = _noi_ro(api._tach)
    _chan_pdfminer()
    so.KE_HOACH = ai_doc.KE_HOACH = re.compile(rf"{so.KE_HOACH.pattern}|(?!{_mau(TU['khong_phai_ke_hoach'])})(?:{_mau(TU['ke_hoach'])})", re.I)
    kiem.TONG = re.compile(rf"{kiem.TONG.pattern}|(?:\d+ \| )?(?:{_mau(TU['dong_tong'])})", re.I)
    kiem.BANG_TIEN = re.compile(rf"{kiem.BANG_TIEN.pattern}|{_mau(TU['bang_tien'])}", re.I)
    ai_doc.TIEN_TE.update(HKD=ai_doc.TIEN_TE["HKD"] + "|港元|港幣|港币", USD=ai_doc.TIEN_TE["USD"] + "|美元|美金", VND=ai_doc.TIEN_TE["VND"] + "|越南盾")
    # Chỉ dò từ đầu mỗi cụm chữ: dò từ mọi chữ thì một từ dài 20.000 chữ làm máy đứng cả phút.
    # Email và số điện thoại viết liền sau chữ Trung ("電話91234567") cũng phải che trước khi gửi AI.
    w = f"(?:{_CHU})"
    doc_tep.EMAIL = ai_doc.EMAIL = kiem.EMAIL = nhanh.EMAIL = re.compile(rf"(?<![.+-])(?<!{_CHU})(?:{w}|[.+-])+@(?:{w}|-)+(?:\.(?:{w}|-)+)+")
    ai_doc._che = _che_lien_he
    doc_tep.DIEN_THOAI = ai_doc.DIEN_THOAI = nhanh.DIEN_THOAI = _dien_thoai()

    ngay_cu = so.ngay
    so.ngay = ai_doc.ngay = lambda cau: ngay_cu(cau) + ngay(cau)
    so.don_vi_bang = ai_doc.don_vi_bang = kiem.don_vi_bang = _don_vi_bang(so.don_vi_bang)
    kiem._so_tien_o = _so_tien_o(kiem._so_tien_o)
    kiem.mau_thuan = _du_so(kiem.mau_thuan)
    kiem._goi_la = _them(kiem._goi_la, goi_la)
    ai_doc._nguyen_van = _them(ai_doc._nguyen_van, nguyen_van)
    co_gt, co_cau, truong, lap = so._co_gia_tri, ai_doc._co_trong_cau, ai_doc.nap_truong, nhanh.lap_bang_chung
    so._co_gia_tri = ai_doc._co_gia_tri = _them(co_gt, lambda m, chu: co_gt(m, doi_so(chu)))
    ai_doc._co_trong_cau = _them(co_cau, lambda gt, kieu, cau: co_cau(gt, kieu, doi_so(cau)))
    ai_doc.nap_truong = lambda *a: [{**t, "can_co": f"{t['can_co']}|{_mau(TU['ra_mat'])}"} if t.get("can_co") else t for t in truong(*a)]
    nhanh.lap_bang_chung = lambda dong, k, ai=(): lap(dong, {**k, "nhan_video": [*k["nhan_video"], *TU["nhan_video"]]} if k["nhan_video"] else k, ai)


_noi()
