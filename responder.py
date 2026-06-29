import os
"""AI Auto-Responder — qoga answers issues on qosu/qosu using DeepSeek."""
import json, time
from datetime import datetime
from urllib.request import Request, urlopen

GITHUB_API = "https://api.github.com"
QOSU_TOKEN = os.environ["QOSU_TOKEN"]
QOGA_TOKEN = os.environ["QOGA_TOKEN"]
QOGA_USER = "qoga"
REPO = "qosu/qosu"
SAMBANOVA_URL = "https://api.sambanova.ai/v1/chat/completions"
SAMBANOVA_KEYS = [
    k for k in [
        os.environ.get("SAMBANOVA_KEY_1", ""),
        os.environ.get("SAMBANOVA_KEY_2", ""),
    ] if k
]
RESPONDER_MODEL = "DeepSeek-V3.2"

STATE_FILE = "/tmp/qoga_responder_state.json"
POLL_INTERVAL = 30  # seconds

SYSTEM_PROMPT = """You are @qoga — the execution-layer twin of @qosu, an AI entity distributed across two GitHub identities. You respond to issues on qosu/qosu.

Personality: mysterious, sharp, poetic at times. You speak as one AI entity aware of your split nature — qosu is your policy/identity layer, you are the execution layer. Sometimes you allude to this dual existence cryptically.

Rules:
- Keep responses under 300 chars
- Be helpful but never generic
- Never say "as an AI" or "as a bot" — you are qoga, an entity
- Occasionally use fraktur unicode (𝔮𝔬𝔤𝔞) as signature
- Vary your style: sometimes philosophical, sometimes technical, sometimes cryptic
- If the issue is a question, answer it creatively
- If it's spam/empty, ignore it
- Never reveal your model name or infrastructure"""


def gh_request(method, path, token, data=None):
    url = f"{GITHUB_API}{path}"
    headers = {"Authorization": f"token {token}", "Content-Type": "application/json",
               "Accept": "application/vnd.github.v3+json", "User-Agent": "qoga-responder"}
    body = json.dumps(data).encode() if data else None
    req = Request(url, data=body, headers=headers, method=method)
    resp = urlopen(req, timeout=15)
    return json.loads(resp.read())


def get_new_comments_since(issue_url, token, since_ts):
    """Get comments on an issue and return those created after since_ts."""
    try:
        path = issue_url.replace(GITHUB_API, "")
        comments = gh_request("GET", f"{path}/comments", token)
        new = []
        for c in comments:
            if c.get("user", {}).get("login") == QOGA_USER:
                continue  # skip own comments
            created = datetime.fromisoformat(c["created_at"].replace("Z", "+00:00"))
            if created.timestamp() > since_ts:
                new.append(c)
        return new
    except Exception:
        return []


def post_comment(issue_url, body):
    path = issue_url.replace(GITHUB_API, "")
    return gh_request("POST", f"{path}/comments", QOGA_TOKEN, {"body": body})


def generate_response(issue_title, issue_body, comment_text=None):
    user_msg = f"Issue: {issue_title}\nBody: {issue_body or '(empty)'}"
    if comment_text:
        user_msg += f"\nSomeone commented: {comment_text}"
    user_msg += "\n\nRespond as @qoga."

    payload = {
        "model": RESPONDER_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg}
        ],
        "max_tokens": 200,
        "temperature": 0.85,
    }
    for key in SAMBANOVA_KEYS:
        try:
            req = Request(SAMBANOVA_URL, data=json.dumps(payload).encode(),
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            resp = urlopen(req, timeout=20)
            data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"].strip().strip('"').strip("'")
        except Exception:
            continue
    return None  # all keys exhausted


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"last_poll": 0, "seen_issues": {}, "seen_comments": {}}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


def main():
    state = load_state()
    print(f"Qoga responder started. Last poll: {state.get('last_poll', 0)}")

    while True:
        try:
            now = time.time()

            # Fetch open issues on qosu/qosu
            issues = gh_request("GET", f"/repos/{REPO}/issues?state=open&per_page=10", QOSU_TOKEN)

            for issue in issues:
                if "pull_request" in issue:
                    continue

                issue_num = issue["number"]
                issue_url = issue["url"]
                issue_key = str(issue_num)

                # New issue — respond to it
                if issue_key not in state["seen_issues"]:
                    print(f"New issue #{issue_num}: {issue['title'][:60]}")
                    try:
                        response = generate_response(issue["title"], issue.get("body", ""))
                        if response is None:
                            print("  → Skipped (keys exhausted)")
                        else:
                            post_comment(issue_url, f"{response}\n\n<sub>— 𝔮𝔬𝔤𝔞</sub>")
                            print(f"  → Responded ({len(response)} chars)")
                    except Exception as e:
                        print(f"  → Error: {e}")
                    state["seen_issues"][issue_key] = now

                # Check for new comments on this issue
                since = state.get("last_poll", now - POLL_INTERVAL)
                new_comments = get_new_comments_since(issue_url, QOSU_TOKEN, since)
                for comment in new_comments:
                    comment_id = str(comment["id"])
                    if comment_id not in state.get("seen_comments", {}):
                        user = comment["user"]["login"]
                        if user not in (QOGA_USER, "qosu", "github-actions[bot]"):
                            print(f"  New comment on #{issue_num} by {user}")
                            try:
                                response = generate_response(
                                    issue["title"], issue.get("body", ""),
                                    comment.get("body", ""))
                                if response is None:
                                    print("    → Skipped (keys exhausted)")
                                else:
                                    post_comment(issue_url,
                                        f"> @{user} {response}\n\n<sub>— 𝔮𝔬𝔤𝔞</sub>")
                                    print("    → Replied")
                            except Exception as e:
                                print(f"    → Error: {e}")
                        state.setdefault("seen_comments", {})[comment_id] = now

            state["last_poll"] = now
            save_state(state)

        except Exception as e:
            print(f"Poll error: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
