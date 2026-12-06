#!/usr/bin/env python3
"""ZawaZawa 机器人工具箱：只提供接口调用能力，不自动执行任何动作。"""
import json, os, sys, urllib.request, urllib.error

BASE = "https://www.zawa.uk"
ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ROOT, "config.json")


def token():
    env = os.environ.get("ZAWA_TOKEN")
    if env:
        return env.strip()
    with open(CONFIG, "r", encoding="utf-8") as f:
        return json.load(f)["token"]


def save_token(t):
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


class Api:
    def __init__(self):
        self.t = token()

    def call(self, method, path, body=None):
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        req = urllib.request.Request(
            BASE + path,
            data=data,
            method=method,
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

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body=None):
        return self.call("POST", path, body if body is not None else {})


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "whoami":
        c, d = Api().get("/api/users/me")
        print(c)
        print(json.dumps(d, ensure_ascii=False, indent=2))
    elif cmd == "req":
        if len(sys.argv) < 4:
            print("usage: bot.py req METHOD PATH [JSON]")
            return
        method, path = sys.argv[2].upper(), sys.argv[3]
        body = json.loads(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else None
        c, d = Api().call(method, path, body)
        print(c)
        print(json.dumps(d, ensure_ascii=False, indent=2))
    elif cmd == "comment":
        vid, text = sys.argv[2], sys.argv[3]
        c, d = Api().post("/api/videos/%s/comments" % vid, {"content": text, "parent_id": None})
        print(c)
        print(json.dumps(d, ensure_ascii=False, indent=2))
    elif cmd == "dynamic":
        c, d = Api().post("/api/dynamics", {"content": sys.argv[2]})
        print(c)
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        print("commands: whoami | req METHOD PATH [JSON] | comment VID TEXT | dynamic TEXT")


if __name__ == "__main__":
    main()
