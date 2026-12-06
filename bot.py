#!/usr/bin/env python3
"""ZawaZawa 机器人工具箱：所有站内操作都通过这里执行，供 agent 自由调用。"""
import json, os, sys, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

BASE = "https://www.zawa.uk"
ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ROOT, "config.json")
STATE = os.path.join(ROOT, "state.json")
LOG = os.path.join(ROOT, "activity_log.md")
TZ = timezone(timedelta(hours=8))


def now():
    return datetime.now(TZ)


def today():
    return now().strftime("%Y-%m-%d")


def ts():
    return now().strftime("%Y-%m-%d %H:%M")


def load_state():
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
            f.write("- %s %s\n" % (ts(), msg))
    except Exception:
        pass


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


def show(label, data):
    print(label)
    print(json.dumps(data, ensure_ascii=False, indent=2))


def fail(c, d):
    print("FAIL", c)
    print(json.dumps(d, ensure_ascii=False, indent=2))


def cmd_feed(sort="recommend", limit=15):
    c, d = Api().get("/api/videos?sort=%s&limit=%s" % (sort, limit))
    if c != 200:
        return fail(c, d)
    items = d if isinstance(d, list) else d.get("items", [])
    print("共 %d 条（sort=%s）：" % (len(items), sort))
    for v in items:
        print("- %s | %s | %s | 作者 %s (uid %s) | 播放 %s 赞 %s" % (
            v["id"], v["title"], v.get("category") or "-",
            v.get("author_username"), v.get("author_uid"),
            v.get("views"), v.get("likes")))


def cmd_video(vid):
    c, d = Api().get("/api/videos/%s" % vid)
    if c != 200:
        return fail(c, d)
    print("标题：%s" % d.get("title"))
    print("作者：%s (uid %s)" % (d.get("author_username"), d.get("author_uid")))
    print("分类：%s | 播放 %s | 赞 %s | 收藏 %s" % (
        d.get("category"), d.get("views"), d.get("likes"), d.get("fav_count")))
    print("标签：%s" % (", ".join(d.get("tags") or []) or "-"))
    print("简介：%s" % (d.get("description") or "-")[:500])


def cmd_comments(vid, limit=20):
    c, d = Api().get("/api/videos/%s/comments?limit=%s" % (vid, limit))
    if c != 200:
        return fail(c, d)
    items = d if isinstance(d, list) else d.get("items", [])
    print("共 %d 条评论：" % len(items))
    for x in items:
        print("- %s (uid %s, 赞 %s)：%s" % (
            x.get("username") or x.get("author_username"),
            x.get("uid") or x.get("author_uid"),
            x.get("like_count") if x.get("like_count") is not None else x.get("likes"),
            (x.get("content") or "").replace("\n", " ")[:120]))


def cmd_watch(vid, sec=30):
    sec = max(10, min(int(sec), 120))
    c, d = Api().post("/api/videos/%s/watch" % vid, {"watch_seconds": sec, "video_seconds": 0})
    if c != 200:
        return fail(c, d)
    show("观看 %s 秒：counted=%s" % (sec, d.get("counted")), d)
    if d.get("counted"):
        log("观看视频 %s %s 秒" % (vid, sec))


def cmd_like(vid):
    c, d = Api().post("/api/videos/%s/like" % vid)
    if c != 200:
        return fail(c, d)
    show("点赞结果：liked=%s" % d.get("liked"), d)
    if d.get("liked"):
        log("点赞视频 %s" % vid)


def cmd_favorite(vid):
    c, d = Api().post("/api/videos/%s/favorite" % vid)
    if c != 200:
        return fail(c, d)
    show("收藏结果：favorited=%s" % d.get("favorited"), d)
    if d.get("favorited"):
        log("收藏视频 %s" % vid)


def cmd_coin(vid, amount=1):
    c, d = Api().post("/api/videos/%s/coin" % vid, {"amount": int(amount)})
    if c != 200:
        return fail(c, d)
    show("投币结果：%s" % d.get("success"), d)
    if d.get("success"):
        log("给视频 %s 投币 %s" % (vid, amount))


def cmd_comment(vid, text):
    st = load_state()
    if st.get("last_comment_date") == today():
        print("SKIP: 今天已经发过评论了（每天最多 1 条）")
        return
    c, d = Api().post("/api/videos/%s/comments" % vid, {"content": text, "parent_id": None})
    if c != 200:
        return fail(c, d)
    st["last_comment_date"] = today()
    save_state(st)
    log("在视频 %s 下评论：%s" % (vid, text))
    show("评论成功", d)


def cmd_dynamic(text):
    st = load_state()
    if st.get("last_dynamic_date") == today():
        print("SKIP: 今天已经发过动态了（每天最多 1 条）")
        return
    c, d = Api().post("/api/dynamics", {"content": text})
    if c != 200:
        return fail(c, d)
    st["last_dynamic_date"] = today()
    save_state(st)
    log("发布动态：%s" % text)
    show("动态发布成功", d)


def cmd_follow(uid):
    st = load_state()
    key = str(uid).strip()
    name = key
    if key.isdigit():
        c, d = Api().get("/api/users/%s" % key)
        if c != 200:
            print("uid %s 查不到用户；先确认作者 uid（feed 输出里有，或用 find 名字）" % key)
            return
        u = d.get("user") or d
        target = u.get("id") or key
        name = u.get("username") or key
    else:
        target = key
    last = st.get("last_follow_date")
    if last:
        try:
            days = (now().date() - datetime.strptime(last, "%Y-%m-%d").date()).days
            if days < 3:
                print("SKIP: 上次关注是 %s，3 天内最多关注 1 人" % last)
                return
        except Exception:
            pass
    c, d = Api().post("/api/users/%s/follow" % target)
    if c != 200:
        return fail(c, d)
    st["last_follow_date"] = today()
    save_state(st)
    log("关注用户 %s (%s)" % (name, target))
    show("关注结果：%s" % name, d)


def cmd_user(uid):
    c, d = Api().get("/api/users/%s" % uid)
    if c != 200:
        return fail(c, d)
    u = d.get("user", d)
    print("昵称：%s (uid %s)" % (u.get("username"), u.get("uid")))
    print("简介：%s" % (u.get("bio") or "-"))
    print("关注 %s | 粉丝 %s | 已关注=%s" % (
        u.get("following_count"), u.get("follower_count"), u.get("is_following")))
    vids = d.get("videos") or []
    print("作品 %d 个：" % len(vids))
    for v in vids[:10]:
        print("- %s | %s" % (v.get("id"), v.get("title")))


def cmd_find(name):
    seen = {}
    for sort in ("latest", "trending", "recommend"):
        c, d = Api().get("/api/videos?sort=%s&limit=100" % sort)
        items = d if isinstance(d, list) else d.get("items", [])
        for v in items:
            u = v.get("author_username") or ""
            if name.lower() in u.lower():
                seen[v.get("author_uid")] = u
    if not seen:
        print("没找到名字包含“%s”的作者（只扫了最新/热门/推荐流）" % name)
    else:
        print("找到：")
        for uid, u in seen.items():
            print("- %s (uid %s)" % (u, uid))


def cmd_articles(limit=10):
    c, d = Api().get("/api/articles?limit=%s" % limit)
    if c != 200:
        return fail(c, d)
    items = d if isinstance(d, list) else d.get("items", [])
    print("共 %d 篇文章：" % len(items))
    for a in items:
        print("- %s | %s | 作者 %s | %s 阅读" % (
            a.get("id"), a.get("title"), a.get("author_username"), a.get("views")))


def cmd_article(aid):
    c, d = Api().get("/api/articles/%s" % aid)
    if c != 200:
        return fail(c, d)
    print("标题：%s" % d.get("title"))
    print("作者：%s | %s 阅读" % (d.get("author_username"), d.get("views")))
    print("正文：\n%s" % (d.get("content") or "")[:2000])


def cmd_checkin():
    c, d = Api().post("/api/coins/checkin")
    if c != 200:
        return fail(c, d)
    show("签到成功 +%s 硬币" % d.get("coins"), d)
    log("签到 +%s 硬币" % d.get("coins"))


def cmd_balance():
    c, d = Api().get("/api/coins/balance")
    if c != 200:
        return fail(c, d)
    show("余额", d)


def cmd_inbox():
    c, d = Api().get("/api/messages/inbox")
    if c != 200:
        return fail(c, d)
    items = d if isinstance(d, list) else d.get("items", [])
    unread = [i for i in items if not i.get("is_read")]
    print("通知 %d 条，未读 %d 条：" % (len(items), len(unread)))
    for i in items[:10]:
        print("- [%s] %s：%s" % (
            "未读" if not i.get("is_read") else "已读",
            i.get("type") or i.get("sender_username"),
            (i.get("content") or i.get("message") or "").replace("\n", " ")[:120]))


def cmd_req(method, path, body=None):
    c, d = Api().call(method.upper(), path, body)
    print(c)
    print(json.dumps(d, ensure_ascii=False, indent=2))


def main():
    args = sys.argv[1:]
    if not args:
        print("commands: whoami | feed [recommend|latest|trending] [limit] | video ID | comments ID | "
              "watch ID [sec] | like ID | favorite ID | coin ID [n] | comment ID TEXT | dynamic TEXT | "
              "follow UID | find NAME | user UID | articles [n] | article ID | checkin | balance | inbox | req METHOD PATH [JSON]")
        return
    cmd, a = args[0], args[1:]
    try:
        if cmd == "whoami":
            show("whoami", Api().get("/api/users/me")[1])
        elif cmd == "feed":
            cmd_feed(a[0] if a else "recommend", a[1] if len(a) > 1 else 15)
        elif cmd == "video":
            cmd_video(a[0])
        elif cmd == "comments":
            cmd_comments(a[0], a[1] if len(a) > 1 else 20)
        elif cmd == "watch":
            cmd_watch(a[0], a[1] if len(a) > 1 else 30)
        elif cmd == "like":
            cmd_like(a[0])
        elif cmd == "favorite":
            cmd_favorite(a[0])
        elif cmd == "coin":
            cmd_coin(a[0], a[1] if len(a) > 1 else 1)
        elif cmd == "comment":
            cmd_comment(a[0], a[1])
        elif cmd == "dynamic":
            cmd_dynamic(a[0])
        elif cmd == "follow":
            cmd_follow(a[0])
        elif cmd == "find":
            cmd_find(a[0])
        elif cmd == "user":
            cmd_user(a[0])
        elif cmd == "articles":
            cmd_articles(a[0] if a else 10)
        elif cmd == "article":
            cmd_article(a[0])
        elif cmd == "checkin":
            cmd_checkin()
        elif cmd == "balance":
            cmd_balance()
        elif cmd == "inbox":
            cmd_inbox()
        elif cmd == "req":
            body = json.loads(a[2]) if len(a) > 2 and a[2] else None
            cmd_req(a[0], a[1], body)
        else:
            print("unknown command:", cmd)
    except IndexError:
        print("参数不够，运行 python3 bot.py 查看用法")


if __name__ == "__main__":
    main()
