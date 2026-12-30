"""Gọi AI. Mỗi việc dùng mô hình ghi trong config/ai-models.json, khóa lấy từ .env.

Có nhiều hãng để chọn (xem .env.example), nhưng mỗi lúc chỉ dùng một. Hãng đó hỏng thì báo lỗi chứ không tự gửi hồ sơ sang hãng khác, vì thí sinh đã được báo hồ sơ gửi đi đâu.
Điền khóa của nhiều hãng mà chưa ghi MEDAKA_AI thì chưa gọi hãng nào: máy không tự chọn thay người.

Máy chưa có khóa thì không gọi ra ngoài: hồ sơ mẫu dùng câu trả lời đã lưu ở mau/demo/ai-answers.json, hồ sơ khác báo là chưa có khóa.
Câu trả lời đã lưu chỉ dùng khi lời dặn và nội dung gửi giống hệt lúc lưu, và vẫn qua đủ các phép kiểm như câu trả lời mới.
Thử khóa: python branches/ai/call_ai.py. Lệnh này gửi một câu "Hello", không gửi hồ sơ.
"""
import hashlib
import json
import sys
from functools import lru_cache, partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
import ai_doc  # noqa: E402
import mask_names as che_ten  # noqa: E402
import call_chat_api as goi_chat  # noqa: E402
import call_claude as goi_claude  # noqa: E402
from ai_doc import MO_HINH_MAC_DINH, LoiAI, doc_env  # noqa: E402

VIEC = ("doc_ho_so", "doc_anh", "hoi_lai", "viet_tom_tat", "viet_thu", "doc_bao_cao", "tra_loi")
CAU_HINH, DA_LUU = duong_dan.CAU_HINH / "ai-models.json", duong_dan.DEMO / "ai-answers.json"
NOI = ("gemini", "anthropic", *goi_chat.HANG)
TEN_KHAC = {"chatgpt": "openai", "claude": "anthropic", "google": "gemini", "moonshot": "kimi", "xai": "grok", "zai": "glm"}   # người dùng hay ghi tên sản phẩm
CHUA_CO_KHOA = "máy này chưa có khóa AI, và không có câu trả lời lưu sẵn cho nội dung này. Điền khóa AI vào tệp .env rồi mở lại Medaka"


def _chon():
    """(nơi sẽ gọi, lý do không gọi được). Một trong hai là None."""
    env, khoa = doc_env(), lambda o: goi_chat.bien(o)[0]
    chon = (env.get("MEDAKA_AI") or "").strip().lower()
    chon = TEN_KHAC.get(chon, chon)
    if not chon:
        co = [o for o in NOI if env.get(khoa(o))]
        if len(co) != 1:
            return None, f".env có khóa của {len(co)} nơi ({', '.join(co)}). Ghi một nơi vào dòng MEDAKA_AI rồi mở lại Medaka" if co else CHUA_CO_KHOA
        chon = co[0]
    if chon not in NOI:
        return None, f"dòng MEDAKA_AI trong .env phải là một trong: {', '.join(NOI)}"
    if not env.get(khoa(chon)) and not goi_chat.HANG.get(chon, {}).get("khong_khoa"):
        return None, f"dòng MEDAKA_AI trong .env chọn {chon} nhưng chưa điền {khoa(chon)}"
    try:
        if chon in goi_chat.HANG:
            goi_chat.dia_chi(chon, env)
        for v in VIEC:
            goi_chat.kiem_mo_hinh(chon, mo_hinh(v, chon))
    except LoiAI as e:
        return None, str(e)
    return chon, None


def noi():
    """Nơi đang gọi AI, một tên trong NOI. None khi chưa có khóa hoặc .env ghi chưa đúng; lý do ở vi_sao_khong()."""
    return _chon()[0]


def vi_sao_khong():
    return _chon()[1]


def co_khoa():
    return noi() is not None


def noi_gui():
    """Hồ sơ được gửi tới đâu, để màn hình và trang nộp nói đúng. tai_cho: mô hình chạy trên máy này, không gửi đi đâu."""
    if not (o := noi()):
        return {"noi_ai": None, "ten_ai": None, "tai_cho": False}
    env = doc_env()
    ten = {"gemini": "Google Gemini", "anthropic": goi_claude.TEN}.get(o) or goi_chat.ten(o, env, [mo_hinh(v, o) for v in VIEC])
    return {"noi_ai": o, "ten_ai": ten, "tai_cho": o == "ollama"}   # nơi tự khai có thể là cổng chuyển tiếp chạy trên máy này, nên không dám nói vậy


def mo_hinh(viec, o=None):
    """o: nơi gọi, bỏ trống thì lấy nơi đang dùng. Trong tệp cấu hình, Gemini nằm ở ngoài cùng, mỗi hãng khác một phần.
    Thứ tự: dòng ghi riêng cho việc đó, rồi dòng ..._MODEL trong .env, rồi "moi_viec" của hãng."""
    if viec not in VIEC:
        raise KeyError(viec)
    ch, env, o = json.loads(CAU_HINH.read_text(encoding="utf-8")), doc_env(), o or noi() or "gemini"
    if o == "gemini":
        return ch.get(viec) or env.get("MEDAKA_MO_HINH") or MO_HINH_MAC_DINH
    ch = ch.get(o, {})
    return ch.get(viec) or env.get(goi_chat.bien(o)[2]) or ch.get("moi_viec") or ""


def nhan(viec):
    """Tên mô hình để ghi vào sổ. Câu trả lời đã lưu thì ghi rõ là đã lưu."""
    return mo_hinh(viec) if co_khoa() else f"{_da_luu()['mo_hinh']}, câu trả lời đã lưu"


def trang_thai():
    return {"co_khoa": co_khoa(), "vi_sao_khong": vi_sao_khong(), **noi_gui(), "mo_hinh": {v: mo_hinh(v) for v in VIEC}}


@lru_cache
def _da_luu():
    return json.loads(DA_LUU.read_text(encoding="utf-8")) if DA_LUU.exists() else {"mo_hinh": MO_HINH_MAC_DINH, "tra_loi": {}}


def dau_van(*x):
    """Dấu vân tay của một lần gọi: lời dặn, nội dung gửi, khuôn trả lời."""
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def lay_da_luu(*x):
    if (d := dau_van(*x)) not in (kho := _da_luu()["tra_loi"]):
        raise LoiAI(vi_sao_khong() or CHUA_CO_KHOA)
    return json.loads(json.dumps(kho[d]))   # bản sao, để nơi nhận sửa cũng không hỏng kho


def goi_hang(o, loi_dan, noi_dung, khuon, mo_hinh):
    """Gọi một hãng khác Gemini. noi_dung: chữ, hoặc danh sách ảnh [(loại, bytes)]."""
    if o == "anthropic":
        return goi_claude.goi(loi_dan, noi_dung, khuon, mo_hinh, doc_env())
    return goi_chat.goi(o, loi_dan, noi_dung, khuon, mo_hinh, doc_env())


def _mac_dinh():
    return mo_hinh("doc_ho_so")


def goi_gemini(loi_dan, noi_dung, khuon, mo_hinh=None, ca_bo=""):
    """Tên có từ khi chỉ có Gemini. Giờ gọi nơi đang chọn trong .env. Tên người được đổi thành nhãn trước khi gửi, câu trả lời về thì đổi lại (mask_names.py).
    ca_bo: chữ của cả bộ hồ sơ, xem kem_ten."""
    if not (o := noi()):
        return lay_da_luu(loi_dan, noi_dung, khuon)
    goi = ai_doc.goi_gemini if o == "gemini" else lambda *x: goi_hang(o, *x[:3], x[3] or _mac_dinh())
    if o == "ollama" or not isinstance(noi_dung, str):   # mô hình chạy ngay trên máy này thì tên không đi đâu; ảnh thì không che được
        return goi(loi_dan, noi_dung, khuon, mo_hinh)
    loi_dan, noi_dung, kho = che_ten.che(loi_dan, noi_dung, ca_bo)
    return kho.tra(goi(loi_dan, noi_dung, khuon, mo_hinh))


def cho_viec(goi, viec):
    """Gắn mô hình của việc vào hàm gọi thật. Hàm giả của bài thử thì giữ nguyên."""
    return partial(goi, mo_hinh=mo_hinh(viec)) if goi is goi_gemini or isinstance(goi, partial) and goi.func is goi_gemini else goi


def kem_ten(goi, so, ho_so, phien_ban=None):
    """Mỗi lần gọi thường chỉ gửi vài trang. Đưa kèm chữ của cả bộ hồ sơ cho phần che tên, để người chỉ có chức danh ở trang khác vẫn được che ở những trang này. Chữ này không được gửi đi."""
    if goi is not goi_gemini or not (pb := phien_ban or so.phien_ban_moi_nhat(ho_so)):
        return goi
    return partial(goi, ca_bo="\n".join(d["chu"] for d in so.dong(ho_so, pb)))


def thu_khoa():
    """Gửi một câu chào tới từng mô hình đang dùng, đúng con đường mà hồ sơ sẽ đi. Trả các dòng để in, không có khóa trong đó."""
    if ly_do := vi_sao_khong():
        return [ly_do[0].upper() + ly_do[1:] + "."]
    dong = [f"Nơi gọi AI: {noi_gui()['ten_ai']}"]
    for m in dict.fromkeys(mo_hinh(v) for v in VIEC):
        try:
            goi_gemini("Reply to the greeting.", "Hello", {"type": "object", "required": ["reply"], "properties": {"reply": {"type": "string"}}}, m)
            dong.append(f"{m}: dùng được")
        except LoiAI as e:
            dong.append(f"{m}: KHÔNG dùng được, {e}")
    return dong


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(thu_khoa()))
