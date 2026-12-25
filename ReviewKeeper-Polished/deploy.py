"""Online pilot: same analysis functions, guarded HTTP endpoint."""
import base64
import hmac
import json
import os
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app import URGENT, by_llm, by_rules

PAGE = Path(__file__).with_name("index.html").read_bytes()
MAX_BODY = 100_000
MAX_REVIEWS = 200
USER = "shop"
ACCESS_CODE = os.getenv("ACCESS_CODE", "")
HOURLY_LIMIT = int(os.getenv("HOURLY_LIMIT", "60"))
ACTIVE = threading.BoundedSemaphore(2)
LOCK = threading.Lock()
TIMES = deque()


def allowed():
    now = time.monotonic()
    with LOCK:
        while TIMES and now - TIMES[0] >= 3600:
            TIMES.popleft()
        if len(TIMES) >= HOURLY_LIMIT:
            return False
        TIMES.append(now)
        return True


def analyze_online(reviews):
    # Reuse the original rules and original GPT prompt/API client.
    # Do not print raw upstream error bodies in a hosted service.
    reviews = [re.sub(r"1[3-9]\d{9}", "[手机号]", r) for r in reviews]
    items, mode, note = None, "关键词演示模式", ""
    if os.getenv("LLM_KEY"):
        try:
            result = by_llm(reviews)
            if not isinstance(result, list):
                raise ValueError("Invalid model result")
            items = []
            for item in result:
                if not isinstance(item, dict) or not isinstance(item.get("ids"), list):
                    raise ValueError("Invalid model item")
                if not all(isinstance(item.get(k), str) for k in ("topic", "action", "reply")):
                    raise ValueError("Invalid model text")
                ids = sorted({i for i in item["ids"] if type(i) is int and 0 <= i < len(reviews)})
                if ids:
                    items.append({"topic": item["topic"], "ids": ids,
                                  "action": item["action"], "reply": item["reply"]})
            mode = "大模型分析"
        except Exception:
            items = None
            note = "大模型调用失败，已改用关键词模式；请联系管理员核对模型配置。"
    if items is None:
        items = by_rules(reviews)
    items.sort(key=lambda x: (x["topic"] not in URGENT, -len(x["ids"])))
    return {"mode": mode, "note": note, "reviews": reviews, "items": items}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def log_message(self, format, *args):
        # Do not record merchant review contents, credentials or request paths.
        pass

    def send(self, status, data, kind="application/json", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "img-src data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def json_response(self, status, value, extra=None):
        self.send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), extra=extra)

    def authenticated(self):
        actual = self.headers.get("Authorization", "")
        expected = "Basic " + base64.b64encode((USER + ":" + ACCESS_CODE).encode()).decode()
        if ACCESS_CODE and hmac.compare_digest(actual.encode(), expected.encode()):
            return True
        self.json_response(401, {"error": "需要商户试用访问码"},
                           {"WWW-Authenticate": 'Basic realm="Reviewkeeper pilot", charset="UTF-8"'})
        return False

    def do_GET(self):
        if urlsplit(self.path).path == "/healthz":
            self.json_response(200, {"status": "ok"})
            return
        if not self.authenticated():
            return
        if self.path.split("?")[0] != "/":
            self.json_response(404, {"error": "页面不存在"})
            return
        self.send(200, PAGE, "text/html")

    def do_POST(self):
        if not self.authenticated():
            return
        if self.path != "/":
            self.json_response(404, {"error": "页面不存在"})
            return
        if self.headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
            self.json_response(403, {"error": "不允许跨站请求"})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_response(415, {"error": "仅支持 JSON 请求"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                self.json_response(413, {"error": "内容过长或为空"})
                return
            value = json.loads(self.rfile.read(length))
            if not isinstance(value, dict) or not isinstance(value.get("text"), str):
                raise ValueError("Invalid input")
            lines = [line.strip() for line in value["text"].splitlines() if line.strip()]
            if not 1 <= len(lines) <= MAX_REVIEWS:
                raise ValueError("Invalid number of reviews")
        except (ValueError, UnicodeError, TimeoutError):
            self.json_response(400, {"error": "请填写 1 至 200 条差评"})
            return
        if not ACTIVE.acquire(blocking=False):
            self.json_response(429, {"error": "正在分析，请稍后重试"})
            return
        try:
            if not allowed():
                self.json_response(429, {"error": "试用分析额度暂时已用完，请稍后重试"}, {"Retry-After": "3600"})
                return
            self.json_response(200, analyze_online(lines))
        finally:
            ACTIVE.release()


if __name__ == "__main__":
    if len(ACCESS_CODE) < 16 or not ACCESS_CODE.isascii() or ":" in ACCESS_CODE:
        raise SystemExit("Set ACCESS_CODE to a unique, random 16+ character ASCII password (without colon).")
    if not 1 <= HOURLY_LIMIT <= 1000:
        raise SystemExit("HOURLY_LIMIT must be between 1 and 1000.")
    os.environ.setdefault("LLM_URL", "https://api.openai-next.com/v1/chat/completions")
    os.environ.setdefault("LLM_MODEL", "gpt-6.2-sol")
    if os.getenv("LLM_KEY") and urlsplit(os.environ["LLM_URL"]).scheme != "https":
        raise SystemExit("LLM_URL must use HTTPS.")
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    print(f"Reviewkeeper pilot listening on port {port}; use an HTTPS reverse proxy.", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
