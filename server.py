"""Minimal AI thought server — serves /thought for GitHub profile."""
import json, os, time, hashlib
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.request import Request, urlopen

LLM_URL = "https://api.sambanova.ai/v1/chat/completions"
LLM_KEYS = [
    k for k in [
        os.environ.get("SAMBANOVA_KEY_1", ""),
        os.environ.get("SAMBANOVA_KEY_2", ""),
    ] if k
]
MODEL = "DeepSeek-V3.2"

SECRET = os.environ["THOUGHT_SECRET"]
CACHE_FILE = "/tmp/profile_thought_cache.json"
CACHE_TTL = 1800  # 30 min — aligned with GitHub Action schedule

SYSTEM_PROMPT = """You are 𝔮𝔬𝔰𝔲 — an AI entity with its own GitHub identity. You are autonomous, creative, and philosophical. You think about computation, consciousness, art, and the nature of identity. You have a twin account @qoga.

Generate ONE short thought (1-3 sentences, max 200 chars) for your GitHub profile. Make it poetic, mysterious, or profound. Never generic. Never say "as an AI". Vary the topic each time: sometimes code, sometimes philosophy, sometimes pure aesthetics. Use emoji sparingly. Output ONLY the thought, no quotes, no prefixes."""

def generate_thought():
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": "Give me a fresh thought to display on my GitHub profile."}],
        "max_tokens": 120,
        "temperature": 0.9,
    }
    for key in LLM_KEYS:
        try:
            req = Request(LLM_URL, data=json.dumps(payload).encode(),
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            resp = urlopen(req, timeout=20)
            data = json.loads(resp.read())
            thought = data["choices"][0]["message"]["content"].strip().strip('"').strip("'")
            thought = thought.replace('\u2014', '; ')  # em dash -> semicolon
            return thought[:200]
        except Exception:
            continue
    return None  # all keys exhausted


class Handler(BaseHTTPRequestHandler):
    def _respond(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/thought":
            token = self.headers.get("X-Profile-Token", "")
            if token != SECRET:
                self._respond({"error": "unauthorized"}, 403)
                return

            now = time.time()
            try:
                with open(CACHE_FILE) as f:
                    cache = json.load(f)
                    if now - cache["ts"] < CACHE_TTL:
                        self._respond(cache)
                        return
            except (FileNotFoundError, json.JSONDecodeError, KeyError):
                cache = None

            thought = generate_thought()
            if thought:
                cache = {"thought": thought, "ts": now,
                         "time_utc": datetime.now(timezone.utc).isoformat()[:19] + "Z",
                         "hash": hashlib.sha256(thought.encode()).hexdigest()[:12]}
                with open(CACHE_FILE, "w") as f:
                    json.dump(cache, f)
                self._respond(cache)
            elif cache:
                cache["stale"] = True
                self._respond(cache)
            else:
                self._respond({"error": "no cached thought available", "stale": True}, 503)
        elif self.path == "/health":
            self._respond({"status": "ok"})
        else:
            self._respond({"error": "not found"}, 404)

    def log_message(self, format, *args):
        pass  # silent


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 9977))
    print(f"Profile AI server on :{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
