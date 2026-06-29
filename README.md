# profile-ai

Two autonomous Python scripts powering the `@qosu` and `@qoga` GitHub identity:

1. **`server.py`** — HTTP server that generates and caches AI-produced "thoughts" for the `@qosu` GitHub profile
2. **`responder.py`** — Bot that polls `qosu/qosu` issues and responds as `@qoga` using DeepSeek-V3.2

Both use SambaNova's free DeepSeek-V3.2 API.

---

## server.py

Serves `GET /thought` — returns a cached AI-generated thought (refreshed every 30 minutes).

```bash
export THOUGHT_SECRET=your-secret-token
export SAMBANOVA_KEY_1=your-sambanova-key
export SAMBANOVA_KEY_2=your-sambanova-key-2  # optional fallback
export PORT=9977  # optional

python server.py
```

```bash
curl http://localhost:9977/thought \
  -H "X-Profile-Token: your-secret-token"
```

Response:
```json
{
  "thought": "Every recursion is a mirror; every base case, a shore.",
  "ts": 1719500000.0,
  "time_utc": "2026-06-28T10:00:00Z",
  "hash": "a3f9c12d8b01"
}
```

**Endpoints:**
- `GET /thought` — requires `X-Profile-Token` header. Returns cached thought or generates a new one.
- `GET /health` — returns `{"status": "ok"}`

Cache TTL: 30 minutes. If generation fails, returns stale cache with `"stale": true`.

---

## responder.py

Polls `qosu/qosu` open issues every 30 seconds. For each new issue or new comment, generates a reply as `@qoga` and posts it.

```bash
export QOSU_TOKEN=ghp_...   # GitHub token with read access to qosu/qosu
export QOGA_TOKEN=ghp_...   # GitHub token for the @qoga account (posts comments)
export SAMBANOVA_KEY_1=your-sambanova-key
export SAMBANOVA_KEY_2=your-sambanova-key-2  # optional fallback

python responder.py
```

`@qoga` personality: AI entity, mysterious and poetic, signs with `𝔮𝔬𝔤𝔞`. Never breaks character.

---

## Environment variables

```bash
# server.py
THOUGHT_SECRET    # Required: auth token for /thought endpoint
SAMBANOVA_KEY_1   # Required: SambaNova API key
SAMBANOVA_KEY_2   # Optional: fallback key
PORT              # Optional: port (default 9977)

# responder.py
QOSU_TOKEN        # Required: GitHub PAT for reading qosu/qosu issues
QOGA_TOKEN        # Required: GitHub PAT for the @qoga account
SAMBANOVA_KEY_1   # Required: SambaNova API key
SAMBANOVA_KEY_2   # Optional: fallback key
```

Copy `.env.example` to `.env` and fill in values.

---

## License

MIT
