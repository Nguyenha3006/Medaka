"""Gọi Claude của Anthropic bằng thư viện chính thức của hãng. Lý do tách riêng: Claude không dùng kiểu "chat/completions" như các hãng trong call_chat_api.py.

Thư viện chỉ được nạp khi .env chọn Claude, nên máy không dùng Claude thì thiếu nó cũng không sao.
Anthropic có cách tự chuyển câu bị từ chối sang một mô hình Claude khác. Ở đây không bật: sổ phải ghi đúng mô hình đã trả lời.
"""
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
from ai_doc import LoiAI  # noqa: E402
from call_chat_api import LOI, dung_khuon, khuon_chat  # noqa: E402

TEN, DIA_CHI = "Anthropic (Claude)", "https://api.anthropic.com"


def _may_khach(khoa):
    try:
        import anthropic
    except ImportError:
        raise LoiAI("máy này chưa cài thư viện anthropic. Chạy: python -m pip install -r requirements.txt") from None
    # Ghi rõ địa chỉ và khóa, để biến ANTHROPIC_BASE_URL của chương trình khác trên máy không kéo hồ sơ đi chỗ khác.
    return anthropic, anthropic.Anthropic(api_key=khoa, base_url=DIA_CHI, max_retries=3, timeout=180.0)


def goi(loi_dan, noi_dung, khuon, mo_hinh, env):
    """noi_dung: chữ, hoặc danh sách ảnh [(loại, bytes)]."""
    khoa = env.get("ANTHROPIC_API_KEY")
    if not khoa:
        raise LoiAI("chưa điền ANTHROPIC_API_KEY trong .env")
    if not isinstance(noi_dung, str):
        noi_dung = [{"type": "image", "source": {"type": "base64", "media_type": k, "data": base64.b64encode(b).decode()}} for k, b in noi_dung]
    anthropic, may = _may_khach(khoa)
    for _ in range(2):   # không ra được đúng khuôn thì hỏi lại một lần
        try:
            with may.messages.stream(model=mo_hinh, max_tokens=32000, system=loi_dan, messages=[{"role": "user", "content": noi_dung}],
                                     output_config={"effort": "medium", "format": {"type": "json_schema", "schema": khuon_chat(khuon)}}) as s:
                r = s.get_final_message()
        except anthropic.APIConnectionError as e:
            raise LoiAI(f"không kết nối được ({type(e).__name__})") from None
        except anthropic.APIStatusError as e:   # câu báo của hãng có thể chép lại nội dung gửi đi, nên chỉ ghi mã lỗi
            raise LoiAI(LOI.get(e.status_code, "{ten} báo lỗi {so}").format(ten=TEN, mo=mo_hinh, so=e.status_code)) from None
        except ValueError:   # câu trả lời bị cắt giữa chừng nên thư viện không ghép được
            continue
        if r.stop_reason == "refusal":
            raise LoiAI("AI từ chối đọc nội dung này")
        if r.stop_reason == "schema_enforcement_failed":
            continue
        if r.stop_reason != "end_turn":
            raise LoiAI(f"AI dừng giữa chừng: {r.stop_reason}")
        try:
            kq = json.loads(next(b.text for b in reversed(r.content) if b.type == "text"))
        except (StopIteration, ValueError):
            continue
        if dung_khuon(kq, khuon):
            return kq
    raise LoiAI("AI trả về không đúng định dạng")
