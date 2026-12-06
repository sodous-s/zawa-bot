#!/usr/bin/env python3
import json, os, random, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

BASE = "https://www.zawa.uk"
ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ROOT, "config.json")
STATE = os.path.join(ROOT, "state.json")
LOG = os.path.join(ROOT, "activity_log.md")
TZ = timezone(timedelta(hours=8))


def now():
    return datetime.now(TZ)


def ns():
    return now().strftime("%Y-%m-%d %H:%M")


def today():
    return now().strftime("%Y-%m-%d")


def token():
    env = os.environ.get("ZAWA_TOKEN")
    if env:
        return env.strip()
    with open(CONFIG, "r", encoding="utf-8") as f:
        return json.load(f)["token"]


def save_token(t):
    try:
        with open(os.path.join(ROOT, ".new_token"), "w", encoding="utf-8") as f:
            f.write(t)
    except Exception:
        pass
    try:
        cfg = {}
        try:
            with open(CONFIG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        cfg["token"] = t
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def state():
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(s):
    try:
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("- %s %s\n" % (ns(), msg))
    except Exception:
        pass


class Api:
    def __init__(self):
        self.t = token()

    def call(self, m, p, b=None):
        data = json.dumps(b, ensure_ascii=False).encode() if b is not None else None
        req = urllib.request.Request(
            BASE + p,
            data=data,
            method=m,
            headers={
                "Authorization": "Bearer " + self.t,
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "ZawaBot/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                nt = r.headers.get("X-New-Token")
                if nt:
                    self.t = nt
                    save_token(nt)
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read())
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {"error": str(e)}

    def get(self, p):
        return self.call("GET", p)

    def post(self, p, b=None):
        return self.call("POST", p, b if b is not None else {})


def routine():
    a = Api()
    st = state()
    t = today()
    out = {
        "time": ns(),
        "slot": "morning" if now().hour < 12 else "evening",
        "actions": [],
        "errors": [],
        "watched": [],
        "balance": None,
        "inbox": None,
        "comment_candidates": [],
        "allow_comment": st.get("last_comment_date") != t,
        "allow_dynamic": st.get("last_dynamic_date") != t,
    }
    c, d = a.post("/api/coins/checkin")
    if c == 200:
        out["actions"].append("签到成功 +%s 硬币" % d.get("coins"))
    elif "Already" in json.dumps(d):
        out["actions"].append("今日已签到")
    else:
        out["errors"].append("签到失败 %s" % d)
    c, b = a.get("/api/coins/balance")
    if c == 200:
        out["balance"] = b.get("balance")

    seen = st.setdefault("seen", {})
    pool, ids = [], set()
    for sort in ("recommend", "latest", "trending"):
        c, d = a.get("/api/videos?sort=%s&limit=20" % sort)
        if c == 200:
            items = d if isinstance(d, list) else d.get("items", [])
            for v in items:
                if v["id"] not in ids:
                    ids.add(v["id"])
                    pool.append(v)
        time.sleep(0.3)
    pool.sort(key=lambda v: seen.get(v["id"], ""))
    random.shuffle(pool[:8])

    for v in pool[: random.randint(3, 5)]:
        try:
            c, d = a.post(
                "/api/videos/%s/watch" % v["id"],
                {"watch_seconds": random.randint(20, 50), "video_seconds": 0},
            )
            if c == 200 and d.get("counted"):
                out["watched"].append(
                    {"id": v["id"], "title": v["title"], "category": v.get("category")}
                )
                seen[v["id"]] = t
            time.sleep(random.uniform(0.5, 1.2))
        except Exception as e:
            out["errors"].append(str(e))

    targets = random.sample(
        out["watched"], k=min(random.randint(2, 3), len(out["watched"]))
    )
    for v in targets:
        c, d = a.get("/api/videos/%s/liked" % v["id"])
        if c == 200 and not d.get("liked"):
            c2, d2 = a.post("/api/videos/%s/like" % v["id"])
            if c2 == 200 and d2.get("liked"):
                out["actions"].append("点赞《%s》" % v["title"])
        time.sleep(0.4)

    for v in random.sample(out["watched"], k=len(out["watched"])):
        c, d = a.get("/api/videos/%s/favorited" % v["id"])
        if c == 200 and not d.get("favorited"):
            c2, d2 = a.post("/api/videos/%s/favorite" % v["id"])
            if c2 == 200 and d2.get("favorited"):
                out["actions"].append("收藏《%s》" % v["title"])
                break
        time.sleep(0.3)

    if out["balance"] and out["balance"] > 0 and out["watched"]:
        v = random.choice(out["watched"])
        c, d = a.post("/api/videos/%s/coin" % v["id"], {"amount": 1})
        if c == 200 and d.get("success"):
            out["actions"].append("给《%s》投币 1" % v["title"])
            out["balance"] = d.get("remaining")

    c, d = a.get("/api/messages/inbox")
    if c == 200:
        items = d if isinstance(d, list) else d.get("items", [])
        unread = [i for i in items if not i.get("is_read")]
        out["inbox"] = {"unread": len(unread)}
        if unread:
            a.post("/api/messages/inbox/read")

    for v in out["watched"]:
        c, d = a.get("/api/videos/%s" % v["id"])
        desc = (d.get("description") or "").strip()[:300] if c == 200 else ""
        out["comment_candidates"].append(
            {
                "id": v["id"],
                "title": v["title"],
                "category": v.get("category"),
                "description": desc,
                "commented_before": v["id"] in st.get("commented", {}),
            }
        )

    st["last_run"] = ns()
    save_state(st)
    log("；".join(out["actions"]) if out["actions"] else "逛了一圈，本次没有写操作")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def comment(vid, text):
    a = Api()
    c, d = a.post("/api/videos/%s/comments" % vid, {"content": text, "parent_id": None})
    if c == 200:
        st = state()
        st.setdefault("commented", {})[vid] = ns()
        st["last_comment_date"] = today()
        save_state(st)
        log("在视频 %s 下评论：%s" % (vid, text))
        print("OK", json.dumps(d, ensure_ascii=False))
    else:
        print("FAIL", c, json.dumps(d, ensure_ascii=False))


def dynamic(text):
    a = Api()
    c, d = a.post("/api/dynamics", {"content": text})
    if c == 200:
        st = state()
        st["last_dynamic_date"] = today()
        save_state(st)
        log("发布动态：%s" % text)
        print("OK", json.dumps(d, ensure_ascii=False))
    else:
        print("FAIL", c, json.dumps(d, ensure_ascii=False))


def whoami():
    a = Api()
    c, d = a.get("/api/users/me")
    print(c, json.dumps(d, ensure_ascii=False))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "routine"
    if cmd == "routine":
        routine()
    elif cmd == "comment":
        comment(sys.argv[2], sys.argv[3])
    elif cmd == "dynamic":
        dynamic(sys.argv[2])
    elif cmd == "whoami":
        whoami()
    else:
        print("unknown command")
