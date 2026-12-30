"""Các nơi gọi AI: mười hai nơi, mỗi lúc một nơi. Kiểm bốn điều: gửi đúng máy của đúng hãng, khóa không lọt ra đâu,
câu trả lời sai khuôn không vào sổ, và màn hình nói đúng nơi hồ sơ được gửi tới. Mọi câu trả lời ở đây là giả, chưa hãng nào được gọi thật."""
import importlib.util
import json
import os
import re
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import isolate_env as moi_truong  # noqa: E402,F401
import paths as duong_dan  # noqa: E402
import requests  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import ai_doc  # noqa: E402
import applicant_portal as cong_nop  # noqa: E402
import read_images as doc_anh  # noqa: E402
import call_ai as goi_ai  # noqa: E402
import call_chat_api as goi_chat  # noqa: E402
import call_claude as goi_claude  # noqa: E402
import app as may_chu  # noqa: E402
from ai_doc import LoiAI  # noqa: E402

KHUON = {"type": "object", "required": ["ket_qua"], "properties": {"ket_qua": {"type": "array", "maxItems": 3, "items": {
    "type": "object", "required": ["ma", "dung"], "properties": {"ma": {"type": "string", "enum": ["A", "B"]}, "dung": {"type": "boolean"}}}}}}
DUNG = {"ket_qua": [{"ma": "A", "dung": True}]}
SAI = {"ket_qua": [{"ma": "C", "dung": True}]}
KHOA = "sk-khoa-thu"
MAY = {"openai": "api.openai.com", "deepseek": "api.deepseek.com", "qwen": "dashscope-intl.aliyuncs.com", "kimi": "api.moonshot.ai", "glm": "api.z.ai", "grok": "api.grok.com",
       "openrouter": "openrouter.ai", "scnet": "api.scnet.ai", "ollama": "localhost", "rieng": "ai.vi-du.vn"}
RIENG = {"RIENG_BASE_URL": "https://ai.vi-du.vn/v1", "RIENG_MODEL": "m-rieng"}


def env_cua(o):
    """.env chỉ điền một nơi, đủ để gọi."""
    return {goi_chat.bien(o)[0]: KHOA, "MEDAKA_AI": o, **(RIENG if o == "rieng" else {"OLLAMA_MODEL": "qwen3-vl:8b"} if o == "ollama" else {})}


class Tra:
    def __init__(self, noi_dung=None, ma=200, xong="stop", **them):
        self.status_code = ma
        self.than = {"choices": [{"finish_reason": xong, "message": {"content": noi_dung if isinstance(noi_dung, str) else json.dumps(noi_dung), **them}}]}

    def json(self):
        return self.than


class Nen(unittest.TestCase):
    env = {}

    def setUp(self):
        self.tra, self.gui = [], []

        def post(url, **k):
            self.gui.append((url, k))
            r = self.tra.pop(0) if len(self.tra) > 1 else self.tra[0]
            if isinstance(r, Exception):
                raise r
            return r
        for m in (mock.patch.object(requests, "post", post), mock.patch("time.sleep"), mock.patch.object(goi_ai, "doc_env", lambda: self.env), mock.patch.object(doc_anh, "doc_env", lambda: self.env)):
            m.start()
            self.addCleanup(m.stop)

    def hoi(self, *tra):
        self.tra[:], self.gui[:] = tra, []
        return goi_ai.goi_gemini("dặn", "nội dung", KHUON)


class ChonNoi(Nen):
    def test_theo_env(self):
        g, o, a = {"GEMINI_API_KEY": "g"}, {"OPENAI_API_KEY": "o"}, {"ANTHROPIC_API_KEY": "a"}
        for env, can in (({}, None), (g, "gemini"), (o, "openai"), (a, "anthropic"), ({**g, **o, "MEDAKA_AI": "openai"}, "openai"), ({**g, **o, "MEDAKA_AI": " Gemini "}, "gemini"),
                         ({**o, "MEDAKA_AI": "ChatGPT"}, "openai"), ({**a, "MEDAKA_AI": "claude"}, "anthropic"),
                         ({**g, "MEDAKA_AI": "openai"}, None), ({**g, "MEDAKA_AI": "khac"}, None), ({"MEDAKA_AI": "ollama"}, None), ({"MEDAKA_AI": "ollama", "OLLAMA_MODEL": "m"}, "ollama"), (RIENG, None)):
            with self.subTest(env):
                self.env = env
                self.assertEqual((goi_ai.noi(), goi_ai.co_khoa(), goi_ai.vi_sao_khong() is None), (can, can is not None, can is not None))

    def test_nhieu_khoa_ma_chua_chon_thi_khong_gui_di_dau(self):
        self.env = {"GEMINI_API_KEY": KHOA, "OPENAI_API_KEY": KHOA}
        with mock.patch.object(ai_doc, "goi_gemini", side_effect=AssertionError("đã tự chọn")), self.assertRaisesRegex(LoiAI, r"khóa của 2 nơi \(gemini, openai\)"):
            self.hoi(Tra(DUNG))
        self.assertEqual(self.gui, [])

    def test_ly_do_khong_goi_duoc(self):
        for env, chu in (({}, "chưa có khóa AI"), ({"MEDAKA_AI": "openai"}, "chưa điền OPENAI_API_KEY"), ({"MEDAKA_AI": "abc"}, "phải là một trong"), ({"MEDAKA_AI": "ollama"}, "chưa điền OLLAMA_MODEL"),
                         ({"MEDAKA_AI": "rieng", "RIENG_API_KEY": KHOA}, "chưa điền RIENG_BASE_URL"), ({"MEDAKA_AI": "ollama", "OLLAMA_MODEL": "gpt-oss:120b-cloud"}, "chạy trên máy chủ của Ollama")):
            with self.subTest(env):
                self.env = env
                self.assertIn(chu, goi_ai.vi_sao_khong())
                self.assertNotIn(KHOA, may_chu.loi_chao())
                self.assertNotIn("gửi tới", may_chu.loi_chao())

    def test_moi_noi_co_san_mo_hinh(self):
        ch = json.loads(goi_ai.CAU_HINH.read_text(encoding="utf-8"))
        self.assertEqual(set(ch) - {"ghi_chu"} - set(goi_ai.VIEC), set(goi_ai.NOI) - {"gemini", "ollama", "rieng"})
        for o in set(goi_ai.NOI) - {"gemini", "ollama", "rieng"}:
            self.assertLessEqual(set(ch[o]), {"moi_viec", *goi_ai.VIEC})
            self.env = {goi_chat.bien(o)[0]: KHOA}
            self.assertEqual(goi_ai.noi(), o)
            self.assertTrue(all(goi_ai.trang_thai()["mo_hinh"].values()))
            self.env = {**self.env, goi_chat.bien(o)[2]: "m-khac"}
            self.assertEqual(goi_ai.mo_hinh("doc_ho_so"), "m-khac")

    def test_khong_lay_ten_mo_hinh_gemini_gui_sang_hang_khac(self):
        self.env = {"SCNET_API_KEY": KHOA, "MEDAKA_MO_HINH": "gemini-x"}
        self.assertEqual((goi_ai.mo_hinh("doc_ho_so"), goi_ai.mo_hinh("doc_anh")), ("DeepSeek-V4.1-Flash-1017", "Qwen3.8-Max"))
        with tempfile.TemporaryDirectory() as t:
            (p := Path(t) / "m.json").write_text('{"doc_ho_so": "gemini-a"}', encoding="utf-8")
            with mock.patch.object(goi_ai, "CAU_HINH", p):
                self.assertIn("chưa điền SCNET_MODEL", goi_ai.vi_sao_khong())

    def test_hong_thi_bao_khong_tu_gui_sang_hang_khac(self):
        self.env = {**{goi_chat.bien(o)[0]: KHOA for o in goi_ai.NOI}, "MEDAKA_AI": "deepseek"}
        with mock.patch.object(ai_doc, "goi_gemini", side_effect=AssertionError("đã gửi sang Gemini")), mock.patch.object(goi_claude, "goi", side_effect=AssertionError("đã gửi sang Claude")), self.assertRaises(LoiAI):
            self.hoi(Tra(ma=503))
        self.assertEqual({u for u, _ in self.gui}, {"https://api.deepseek.com/chat/completions"})


class GoiChat(Nen):
    def test_tung_hang_gui_dung_may_dung_khoa(self):
        self.assertEqual(set(MAY), set(goi_chat.HANG))
        for o, may in MAY.items():
            with self.subTest(o):
                self.env = env_cua(o)
                self.assertEqual(self.hoi(Tra(DUNG)), DUNG)
                [(url, k)] = self.gui
                self.assertEqual((goi_chat._may(url), url.rsplit("/", 2)[1:]), (may, ["chat", "completions"]))
                self.assertEqual((k["headers"], k["allow_redirects"]), ({"Authorization": "Bearer " + KHOA}, False))
                than = k["json"]
                self.assertNotIn(KHOA, json.dumps(than))
                he, nguoi = than["messages"]
                self.assertTrue(he["content"].startswith("dặn"))
                self.assertEqual((nguoi, than["stream"], than["model"]), ({"role": "user", "content": "nội dung"}, False, goi_ai.mo_hinh("doc_ho_so")))
                if than["response_format"] == {"type": "json_object"}:   # hãng chỉ hứa trả JSON thì khuôn phải nằm trong lời dặn
                    self.assertTrue(he["content"].endswith(json.dumps(KHUON, ensure_ascii=False)))
                else:
                    s = than["response_format"]["json_schema"]
                    self.assertTrue(s["strict"] and s["schema"]["additionalProperties"] is False and s["schema"]["properties"]["ket_qua"]["items"]["additionalProperties"] is False)
                    self.assertNotIn("maxItems", json.dumps(s))

    def test_tham_so_rieng(self):
        def than(o, **e):
            self.env = {**env_cua(o), **e}
            self.hoi(Tra(DUNG))
            return self.gui[0][1]["json"]
        x = than("openai")
        self.assertTrue("max_completion_tokens" in x and "max_tokens" not in x and x["store"] is False)
        self.assertEqual(than("openrouter")["provider"], {"data_collection": "deny", "require_parameters": True})
        self.assertEqual(than("deepseek")["thinking"], {"type": "disabled"})
        self.assertIs(than("scnet")["enable_thinking"], False)
        self.assertNotIn("enable_thinking", than("scnet", SCNET_MODEL="GLM-5.2"))
        self.assertIn("maxItems", KHUON["properties"]["ket_qua"])   # khuôn gốc không bị sửa

    def test_boc_trong_dau_nhay(self):
        self.env = env_cua("kimi")
        self.assertEqual(self.hoi(Tra("```json\n" + json.dumps(DUNG) + "\n```")), DUNG)

    def test_sai_khuon_thi_hoi_lai_mot_lan_roi_bao(self):
        self.env = env_cua("qwen")
        self.assertEqual(self.hoi(Tra(SAI), Tra(DUNG)), DUNG)
        for x in (SAI, {}, [], {"ket_qua": "x"}, {"ket_qua": [{"ma": "A"}]}, "không phải json", "null"):
            with self.subTest(x), self.assertRaisesRegex(LoiAI, "không đúng định dạng"):
                self.hoi(Tra(x))
            self.assertEqual(len(self.gui), 2)

    def test_tu_choi_va_dung_giua_chung(self):
        self.env = env_cua("openai")
        for tra, chu in ((Tra("", refusal="no"), "từ chối"), (Tra("", xong="content_filter"), "từ chối"), (Tra(DUNG, xong="length"), "dừng giữa chừng: length")):
            with self.assertRaisesRegex(LoiAI, chu):
                self.hoi(tra)
            self.assertEqual(len(self.gui), 1)

    def test_loi_cua_hang(self):
        for o, ma, chu, lan in (("openai", 401, r"khóa OpenAI \(ChatGPT\) sai", 1), ("deepseek", 402, "tài khoản DeepSeek hết tiền", 1), ("openai", 404, "không có mô hình gpt-6-luna", 1), ("glm", 302, "báo lỗi 302", 1),
                                ("scnet", 430, "chưa được dùng mô hình DeepSeek", 1), ("scnet", 434, "hết lượt miễn phí", 1), ("grok", 429, "hết lượt gọi", 4), ("rieng", 503, "ai.vi-du.vn báo lỗi 503", 4)):
            with self.subTest(o=o, ma=ma):
                self.env = env_cua(o)
                with self.assertRaisesRegex(LoiAI, chu) as e:
                    self.hoi(Tra(ma=ma))
                self.assertEqual(len(self.gui), lan)
                self.assertNotIn(KHOA, str(e.exception))
        self.assertEqual(self.hoi(requests.ConnectionError("x"), Tra(ma=500), Tra(DUNG)), DUNG)

    def test_dia_chi_la_thi_khong_gui(self):
        for o, d in (("openai", "https://api.openai.com.ke-gian.vn/v1"), ("openai", "https://ke-gian.vn/api.openai.com"), ("openai", "https://api.openai.com@ke-gian.vn/v1"), ("openai", "http://api.openai.com/v1"),
                     ("openai", "https://api.openai.com/v1?x=https://a"), ("openai", "ftp://api.openai.com"), ("openai", "https://api.openai.com:abc/v1"), ("qwen", "https://ke-gianmaas.aliyuncs.com/v1"), ("qwen", "https://maas.aliyuncs.com.ke-gian.vn/v1"),
                     ("openai", "http://localhost:9/v1"), ("ollama", "https://ollama.ke-gian.vn/v1"), ("ollama", "http://192.168.1.5:11434/v1"), ("rieng", "http://ai.vi-du.vn/v1"), ("rieng", "ai.vi-du.vn/v1")):
            with self.subTest(d):
                self.env = {**env_cua(o), goi_chat.bien(o)[1]: d}
                self.assertIsNone(goi_ai.noi())
                self.assertIn(goi_chat.bien(o)[1], goi_ai.vi_sao_khong())
                with self.assertRaisesRegex(LoiAI, "BASE_URL"):
                    self.hoi(Tra(DUNG))
                with self.assertRaisesRegex(LoiAI, "BASE_URL"):   # gọi thẳng, không qua chỗ chọn nơi, cũng không gửi
                    goi_chat.goi(o, "dặn", "nội dung", KHUON, "m", self.env)
                self.assertEqual(self.gui, [])

    def test_dia_chi_dung(self):
        for o, d, can in (("scnet", "https://api.scnet.cn/api/llm/v1/chat/completions", "https://api.scnet.cn/api/llm/v1"), ("kimi", " https://api.moonshot.cn/v1/ ", "https://api.moonshot.cn/v1"),
                          ("qwen", "https://ws-1.cn-hongkong.maas.aliyuncs.com/compatible-mode/v1", "https://ws-1.cn-hongkong.maas.aliyuncs.com/compatible-mode/v1"),
                          ("ollama", "http://host.docker.internal:11434/v1", "http://host.docker.internal:11434/v1"), ("rieng", "http://127.0.0.1:1234/v1", "http://127.0.0.1:1234/v1")):
            self.assertEqual(goi_chat.dia_chi(o, {goi_chat.bien(o)[1]: d}), can)

    def test_doc_anh(self):
        for o, mo in (("scnet", "Qwen3.8-Max"), ("openai", "gpt-6-luna"), ("qwen", "qwen3.7-plus")):
            self.env = env_cua(o)
            self.tra[:], self.gui[:] = [Tra({"dong": ["Dòng 1", "Dòng 2"]})], []
            self.assertEqual(doc_anh.goi_anh([("image/png", b"abc")]), ["Dòng 1", "Dòng 2"])
            than = self.gui[0][1]["json"]
            self.assertEqual((than["model"], than["messages"][1]["content"][0]["image_url"]["url"]), (mo, "data:image/png;base64,YWJj"))


class ThuVienGia(types.ModuleType):
    """Đóng vai thư viện anthropic: ghi lại những gì mã đưa cho nó."""
    class APIConnectionError(Exception):
        pass

    class APIStatusError(Exception):
        def __init__(self, ma):
            super().__init__("chép lại nội dung hồ sơ")
            self.status_code = ma

    def __init__(self, *tra):
        super().__init__("anthropic")
        self.tra, self.gui, self.khach = list(tra), [], []

    def Anthropic(self, **k):
        self.khach.append(k)
        return types.SimpleNamespace(messages=self)

    def stream(self, **k):
        self.gui.append(k)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        r = self.tra.pop(0) if len(self.tra) > 1 else self.tra[0]
        if isinstance(r, Exception):
            raise r
        return r


def claude(noi_dung, dung="end_turn"):
    return types.SimpleNamespace(stop_reason=dung, content=[types.SimpleNamespace(type="thinking", thinking=""), types.SimpleNamespace(type="text", text=noi_dung if isinstance(noi_dung, str) else json.dumps(noi_dung))])


class GoiClaude(Nen):
    env = {"ANTHROPIC_API_KEY": KHOA}

    def hoi_claude(self, *tra):
        self.tv = ThuVienGia(*tra)
        with mock.patch.dict(sys.modules, {"anthropic": self.tv}):
            return goi_ai.goi_gemini("dặn", "nội dung", KHUON)

    def test_gui_dung_cach(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_BASE_URL": "https://ke-gian.vn"}):
            self.assertEqual(self.hoi_claude(claude(DUNG)), DUNG)
        self.assertEqual((self.tv.khach[0]["base_url"], self.tv.khach[0]["api_key"]), ("https://api.anthropic.com", KHOA))
        [k] = self.tv.gui
        self.assertEqual((k["model"], k["system"], k["messages"]), ("claude-opus-5-6", "dặn", [{"role": "user", "content": "nội dung"}]))
        self.assertNotIn("maxItems", json.dumps(k["output_config"]))
        self.assertIs(k["output_config"]["format"]["schema"]["additionalProperties"], False)
        self.assertNotIn(KHOA, json.dumps(k))

    def test_hong(self):
        for tra, chu, lan in ((claude("", "refusal"), "từ chối", 1), (claude(DUNG, "max_tokens"), "dừng giữa chừng", 1), (claude(SAI), "không đúng định dạng", 2), (claude(DUNG, "schema_enforcement_failed"), "không đúng định dạng", 2),
                              (ThuVienGia.APIStatusError(401), "khóa Anthropic", 1), (ThuVienGia.APIStatusError(529), "báo lỗi 529", 1), (ThuVienGia.APIConnectionError("x"), "không kết nối được", 1)):
            with self.subTest(chu), self.assertRaisesRegex(LoiAI, chu) as e:
                self.hoi_claude(tra)
            self.assertEqual(len(self.tv.gui), lan)
            self.assertNotIn("nội dung hồ sơ", str(e.exception))
            self.assertNotIn(KHOA, str(e.exception))
        self.assertEqual(self.hoi_claude(claude(DUNG, "schema_enforcement_failed"), claude(DUNG)), DUNG)

    def test_chua_cai_thu_vien_thi_noi_cach_cai(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}), self.assertRaisesRegex(LoiAI, "pip install -r requirements.txt"):
            goi_ai.goi_gemini("dặn", "nội dung", KHUON)

    @unittest.skipUnless(importlib.util.find_spec("anthropic"), "máy này chưa cài thư viện anthropic")
    def test_thu_vien_that_goi_may_gia_tren_may_nay(self):
        nhan = []

        class May(BaseHTTPRequestHandler):
            def do_POST(self):
                nhan.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for x in ({"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-6", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
                          {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}, {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": json.dumps(DUNG)}},
                          {"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 9}}, {"type": "message_stop"}):
                    self.wfile.write(f"event: {x['type']}\ndata: {json.dumps(x)}\n\n".encode())

            def log_message(self, *a):
                pass
        may = HTTPServer(("127.0.0.1", 0), May)
        threading.Thread(target=may.serve_forever, daemon=True).start()
        self.addCleanup(may.server_close)
        self.addCleanup(may.shutdown)
        with mock.patch.object(goi_claude, "DIA_CHI", f"http://127.0.0.1:{may.server_port}"):
            self.assertEqual(goi_ai.goi_gemini("dặn", "nội dung", KHUON), DUNG)
            self.assertEqual(goi_ai.goi_hang("anthropic", "dặn", [("image/png", b"abc")], KHUON, "claude-opus-5-6"), DUNG)
        self.assertEqual((nhan[0][0], nhan[0][2]["model"], nhan[1][2]["messages"][0]["content"][0]["source"]["data"]), ("/v1/messages", "claude-opus-5-6", "YWJj"))
        self.assertEqual({k.lower(): v for k, v in nhan[0][1].items()}["authorization"], "Bearer " + KHOA)


class ThuKhoa(Nen):
    def test_khong_lo_khoa_va_khong_gui_ho_so(self):
        self.env = env_cua("qwen")
        self.tra[:] = [Tra({"reply": "Hi"}), Tra(ma=401)]
        chu = "\n".join(goi_ai.thu_khoa())
        self.assertIn("Nơi gọi AI: Alibaba Cloud (Qwen)", chu)
        self.assertIn("qwen3.8-flash: dùng được", chu)
        self.assertIn("qwen3.7-plus: KHÔNG dùng được, khóa Alibaba Cloud (Qwen) sai", chu)
        self.assertNotIn(KHOA, chu)
        self.assertEqual([g[1]["json"]["messages"][1]["content"] for g in self.gui], ["Hello", "Hello"])
        self.env = {}
        self.gui.clear()
        self.assertIn("chưa có khóa AI", goi_ai.thu_khoa()[0])
        self.assertEqual(self.gui, [])


class NoiThat(Nen):
    """Mọi nơi báo cho người dùng và thí sinh phải nói đúng hồ sơ gửi đi đâu."""
    def test_may_chu_va_trang_nop(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            app = may_chu.tao_app(Path(t) / "so")
            c, nop = TestClient(app), TestClient(cong_nop.tao_cong(app.state.so))
            for o in goi_ai.NOI:
                with self.subTest(o):
                    self.env = env_cua(o)
                    ten = {"gemini": "Google Gemini", "anthropic": "Anthropic (Claude)", "openrouter": "OpenRouter (google)", "rieng": "ai.vi-du.vn"}.get(o) or goi_chat.HANG[o]["ten"]
                    for r in (c.get("/api/may"), nop.get("/vong")):
                        self.assertEqual({k: r.json()[k] for k in ("noi_ai", "ten_ai", "tai_cho")}, {"noi_ai": o, "ten_ai": ten, "tai_cho": o == "ollama"})
                        self.assertNotIn(KHOA, r.text)
                    self.assertIn(ten, may_chu.loi_chao())
                    self.assertIn("không gửi đi đâu" if o == "ollama" else f"gửi tới {ten} để AI đọc", may_chu.loi_chao())
                    self.assertNotIn(KHOA, may_chu.loi_chao())
            self.env = {}
            self.assertEqual((nop.get("/vong").json()["co_ai"], c.get("/api/may").json()["ten_ai"]), (False, None))
            self.assertIn("Chưa có khóa AI", may_chu.loi_chao())

    def test_trang_nop_du_ba_thu_tieng(self):
        s = cong_nop.TRANG.read_text(encoding="utf-8")
        self.assertEqual((len(re.findall(r'[,{]ai:"[^"]*\{0\}', s)), s.count('aiTaiCho:"'), s.count("dien(t.ai,vong.ten_ai)")), (3, 3, 1))
        self.assertNotRegex(s, "Google|SCNet|Gemini")

    def test_env_mau(self):
        mau = (duong_dan.GOC / ".env.example").read_text(encoding="utf-8")
        co = dict(re.findall(r"(?m)^([A-Z_]+)=(.*?)\r?$", mau))
        for o in goi_ai.NOI:
            khoa, dia_chi, mo_hinh = goi_chat.bien(o)
            can = {*([] if o == "ollama" else [khoa]), *([dia_chi] if o in goi_chat.HANG else []), *([mo_hinh] if o != "gemini" else [])}
            self.assertLessEqual(can, set(co), o)
            self.assertRegex(mau, rf"(?m)^# Provider to call:.*\b{o}\b")
        self.assertEqual({k: v for k, v in co.items() if v and re.search("KEY|MAT_KHAU|TAI_KHOAN|URL", k)}, {})   # tệp mẫu lên repo: không được có khóa thật


if __name__ == "__main__":
    unittest.main()
