"""Gọi các hãng AI nói chung một kiểu "chat/completions": ChatGPT, DeepSeek, Qwen, Kimi, GLM, Grok, OpenRouter, SCNet, Ollama và nơi tự khai.

Thêm một hãng là thêm một dòng vào HANG. Tên mô hình của từng hãng để ở config/ai-models.json, khóa để ở .env.
Mỗi hãng chỉ được gọi tới đúng máy của hãng đó. Địa chỉ trong .env gõ sai hoặc bị ai sửa thì dừng, vì gửi nhầm là lộ cả khóa lẫn hồ sơ.
Không hãng nào được tin là trả đúng khuôn: mã kiểm từng câu trả lời theo khuôn trước khi giao cho nơi gọi.
"""
import base64
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402,F401
from ai_doc import LoiAI  # noqa: E402

TREN_MAY = ("localhost", "127.0.0.1", "::1", "host.docker.internal")   # máy đang chạy Medaka, nhìn từ ngoài hoặc từ trong Docker
IT_NGHI = {"reasoning_effort": "low"}   # việc của Medaka là chép và đối chiếu, nghĩ nhiều chỉ chậm và tốn hơn

# ten: tên ghi trên màn hình. goc: địa chỉ mặc định. may: các máy được phép gọi, bắt đầu bằng dấu chấm là mọi tên con.
# khuon: hãng ép được đúng khuôn (json_schema) hay chỉ hứa trả về JSON (json_object). them: các tham số riêng của hãng.
HANG = {
    "openai": {"ten": "OpenAI (ChatGPT)", "goc": "https://api.openai.com/v1", "may": ("api.openai.com",), "khuon": "json_schema", "dai": "max_completion_tokens", "them": {**IT_NGHI, "store": False}},
    "deepseek": {"ten": "DeepSeek", "goc": "https://api.deepseek.com", "may": ("api.deepseek.com",), "them": {"thinking": {"type": "disabled"}}},
    "qwen": {"ten": "Alibaba Cloud (Qwen)", "goc": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "may": ("dashscope-intl.aliyuncs.com", "dashscope.aliyuncs.com", ".maas.aliyuncs.com"), "them": {"enable_thinking": False}},
    "kimi": {"ten": "Moonshot (Kimi)", "goc": "https://api.moonshot.ai/v1", "may": ("api.moonshot.ai", "api.moonshot.cn"), "them": IT_NGHI},
    "glm": {"ten": "Z.ai (GLM)", "goc": "https://api.z.ai/api/paas/v4", "may": ("api.z.ai", "open.bigmodel.cn"), "them": IT_NGHI},
    "grok": {"ten": "xAI (Grok)", "goc": "https://api.grok.com/v1", "may": ("api.grok.com", "api.x.ai"), "khuon": "json_schema", "them": IT_NGHI},
    # OpenRouter chuyển tiếp cho hãng khác: chỉ cho chuyển tới nơi không giữ nội dung để dùng lại.
    "openrouter": {"ten": "OpenRouter", "goc": "https://openrouter.ai/api/v1", "may": ("openrouter.ai", "eu.openrouter.ai"), "khuon": "json_schema",
                   "them": {"provider": {"data_collection": "deny", "require_parameters": True}, "reasoning": {"effort": "low"}}},
    "scnet": {"ten": "SCNet", "goc": "https://api.scnet.ai/api/llm/v1", "may": ("api.scnet.ai", "api.scnet.cn"),
              "loi": {430: "tài khoản {ten} chưa được dùng mô hình {mo}", 431: "tài khoản {ten} đang bị khóa", 433: "tài khoản {ten} đã chạm mức chi tối đa", 434: "{ten} đã hết lượt miễn phí"}},
    "ollama": {"ten": "Ollama", "goc": "http://localhost:11434/v1", "may": TREN_MAY, "khong_khoa": True, "cho": 600},   # máy cá nhân chạy mô hình chậm hơn máy của hãng nhiều
    "rieng": {"ten": None, "goc": None, "may": None},   # nơi khác cùng kiểu gọi; tên trên màn hình là tên máy ghi trong RIENG_BASE_URL
}
LOI = {401: "khóa {ten} sai, đã bị xóa hoặc chưa được phép gọi", 402: "tài khoản {ten} hết tiền", 403: "tài khoản {ten} chưa được dùng mô hình {mo}", 404: "{ten} không có mô hình {mo}",
       429: "{ten} báo hết lượt gọi hoặc hết tiền"}
KHUON = "\n\nReturn one JSON object and nothing else. It must match this JSON Schema exactly, with every required key present:\n"


def bien(o):
    """Tên ba biến trong .env: (khóa, địa chỉ, mô hình)."""
    return f"{o.upper()}_API_KEY", f"{o.upper()}_BASE_URL", f"{o.upper()}_MODEL"


def _may(d):
    """Tên máy trong một địa chỉ. Địa chỉ có kèm tên đăng nhập, hoặc không đọc được, thì trả None."""
    try:
        x = urlsplit(d)
        x.port   # cổng không phải số thì báo lỗi ở đây
    except ValueError:
        return None
    return x.hostname if x.scheme in ("http", "https") and x.hostname and not (x.username or x.password) and not (x.query or x.fragment) else None


def dia_chi(o, env):
    """Địa chỉ gọi, bỏ đuôi /chat/completions nếu người dùng chép cả dòng từ tài liệu."""
    h, ten_bien = HANG[o], bien(o)[1]
    d = re.sub(r"/chat/completions/?$", "", (env.get(ten_bien) or h["goc"] or "").strip()).rstrip("/")
    may = _may(d)
    if not d:
        raise LoiAI(f"chưa điền {ten_bien} trong .env")
    if not may or not d.startswith("https://") and may not in TREN_MAY:   # đường không mã hóa chỉ dùng được trong chính máy này
        raise LoiAI(f"{ten_bien} trong .env phải là một địa chỉ bắt đầu bằng https://")
    if h["may"] and not any(may == x or x.startswith(".") and may.endswith(x) for x in h["may"]):
        raise LoiAI(f"{ten_bien} trong .env không phải địa chỉ của {h['ten']}. Muốn gọi nơi khác thì dùng MEDAKA_AI=rieng")
    return d


def kiem_mo_hinh(o, mo_hinh):
    if not mo_hinh:
        raise LoiAI(f"chưa điền {bien(o)[2]} trong .env")
    if o == "ollama" and mo_hinh.endswith("cloud"):   # Ollama có loại mô hình chạy trên máy chủ của họ, trong khi màn hình nói hồ sơ không rời máy này
        raise LoiAI(f"mô hình {mo_hinh} chạy trên máy chủ của Ollama, không phải máy này. Chọn mô hình khác")


def ten(o, env, mo_hinh=()):
    """Tên nơi nhận để ghi lên màn hình. mo_hinh: các mô hình đang dùng, để nói rõ OpenRouter chuyển tiếp cho ai."""
    if o == "rieng":
        try:
            return _may(dia_chi(o, env))
        except LoiAI:
            return "RIENG_BASE_URL"
    hang = sorted({m.strip("~").split("/")[0] for m in mo_hinh if "/" in m}) if o == "openrouter" else []
    return HANG[o]["ten"] + (f" ({', '.join(hang)})" if hang else "")


def khuon_chat(k):
    """Khuôn viết lại theo luật của các hãng ép đúng khuôn: mọi object cấm khóa lạ, và bỏ maxItems vì có hãng không nhận (nơi gọi tự cắt danh sách dài)."""
    if k["type"] == "object":
        return {**k, "additionalProperties": False, "properties": {t: khuon_chat(v) for t, v in k["properties"].items()}}
    return {"type": "array", "items": khuon_chat(k["items"])} if k["type"] == "array" else k


def dung_khuon(x, k):
    """Kiểm x theo phần JSON Schema mà Medaka dùng. Danh sách dài quá thì để nơi gọi tự cắt."""
    if "enum" in k and x not in k["enum"]:
        return False
    if k["type"] == "object":
        return isinstance(x, dict) and all(n in x for n in k.get("required", ())) and all(dung_khuon(x[n], c) for n, c in k.get("properties", {}).items() if n in x)
    if k["type"] == "array":
        return isinstance(x, list) and all(dung_khuon(y, k["items"]) for y in x)
    return isinstance(x, {"string": str, "boolean": bool}[k["type"]])


def _doc(r, khuon):
    try:
        u = r.json()["choices"][0]
        if u["message"].get("refusal") or u.get("finish_reason") == "content_filter":
            raise LoiAI("AI từ chối đọc nội dung này")
        if u.get("finish_reason") not in ("stop", None):
            raise LoiAI(f"AI dừng giữa chừng: {u['finish_reason']}")
        kq = json.loads(re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", u["message"]["content"]))
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        return None
    return kq if dung_khuon(kq, khuon) else None


def goi(o, loi_dan, noi_dung, khuon, mo_hinh, env):
    """noi_dung: chữ, hoặc danh sách ảnh [(loại, bytes)]."""
    h, khoa, t = HANG[o], env.get(bien(o)[0]), ten(o, env)
    dich = dia_chi(o, env) + "/chat/completions"
    if not khoa and not h.get("khong_khoa"):
        raise LoiAI(f"chưa điền {bien(o)[0]} trong .env")
    kiem_mo_hinh(o, mo_hinh)
    if not isinstance(noi_dung, str):
        noi_dung = [{"type": "image_url", "image_url": {"url": f"data:{k};base64,{base64.b64encode(b).decode()}", "detail": "high"}} for k, b in noi_dung]
    ep = h.get("khuon") == "json_schema"
    than = {"model": mo_hinh, "stream": False, h.get("dai", "max_tokens"): 32000 if h.get("them") else 16000, **h.get("them", {}),
            "response_format": {"type": "json_schema", "json_schema": {"name": "tra_loi", "strict": True, "schema": khuon_chat(khuon)}} if ep else {"type": "json_object"},
            "messages": [{"role": "system", "content": loi_dan if ep else loi_dan + KHUON + json.dumps(khuon, ensure_ascii=False)}, {"role": "user", "content": noi_dung}]}
    if o == "scnet" and re.match(r"qwen3|deepseek-v4", mo_hinh, re.I):
        than["enable_thinking"] = False
    loi = ""
    for lan in range(4):
        try:
            r = requests.post(dich, headers={"Authorization": f"Bearer {khoa}"} if khoa else {}, json=than, timeout=h.get("cho", 180), allow_redirects=False)
        except requests.RequestException as e:
            loi = f"không kết nối được ({type(e).__name__})"
        else:
            if r.status_code == 200:
                if (kq := _doc(r, khuon)) is not None:
                    return kq
                loi = "AI trả về không đúng định dạng"
                if lan:   # sai khuôn hai lần thì hỏi nữa cũng vậy
                    break
                continue
            loi = {**LOI, **h.get("loi", {})}.get(r.status_code, "{ten} báo lỗi {so}").format(ten=t, mo=mo_hinh, so=r.status_code)
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        if lan < 3:
            time.sleep(2 ** (lan + 1))
    raise LoiAI(loi)
