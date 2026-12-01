#!/usr/bin/env python3
"""苹果官方接口查证小工具（免登录、无密钥）。

数据源（均为苹果官方公开接口）：
1. iTunes Search API: https://itunes.apple.com/search | /lookup
   一次拿到 App 体征：评分、评分总数、价格、当前版本发布日期、首发日期、描述。
2. 评论 RSS: https://itunes.apple.com/{cc}/rss/customerreviews/page=N/id={id}/sortby=mostrecent/json
   每页 50 条、最多 10 页；带星级、日期、版本、全文。

用法：
  python3 apple_check.py search "checkbook register" US [limit]
  python3 apple_check.py vitals 659063449,442980285 US
  python3 apple_check.py reviews 659063449 US [pages]
  python3 apple_check.py snapshot 659063449,442980285 US
      # 把评分总数追加到 snapshots.csv（周与周对比 = 评分增速 = 还在卖的硬证据）
  python3 apple_check.py store US 469331073,659063449
      # 打印真实商店复核用的 App 页地址
  python3 apple_check.py searchurl US "checkbook register"
      # 打印真实商店复核用的搜索页地址（文本抓取读不到，要用真实浏览器打开读顺序）

限速：官方约 20 次/分钟，脚本内已节流（每次请求间隔 3.2 秒）。
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_FILE = os.path.join(BASE, "snapshots.csv")
_last_call = [0.0]


def fetch(url):
    wait = 3.2 - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    _last_call[0] = time.time()
    return data


def search(term, country="US", limit=20):
    q = urllib.parse.urlencode({
        "term": term, "country": country, "media": "software",
        "entity": "software", "limit": limit,
    })
    return fetch(f"https://itunes.apple.com/search?{q}").get("results", [])


def lookup(ids, country="US"):
    q = urllib.parse.urlencode({"id": ",".join(ids), "country": country})
    return fetch(f"https://itunes.apple.com/lookup?{q}").get("results", [])


def reviews(app_id, country="us", pages=3):
    out = []
    for p in range(1, pages + 1):
        url = (f"https://itunes.apple.com/{country.lower()}/rss/customerreviews/"
               f"page={p}/id={app_id}/sortby=mostrecent/json")
        try:
            data = fetch(url)
        except Exception:
            break
        entries = data.get("feed", {}).get("entry", [])
        if not entries:
            break
        for e in entries:
            if "im:rating" not in e:
                continue  # 第一页首条是 App 元信息，不是评论
            out.append({
                "date": e["updated"]["label"][:10],
                "rating": int(e["im:rating"]["label"]),
                "version": e.get("im:version", {}).get("label", ""),
                "title": e.get("title", {}).get("label", ""),
                "content": e.get("content", {}).get("label", ""),
            })
    return out


def fmt_app(a):
    return (f"{a.get('trackName')} | id={a.get('trackId')} | "
            f"评分 {a.get('averageUserRating', 0):.2f} | 评分总数 {a.get('userRatingCount', 0)} | "
            f"价格 {a.get('formattedPrice')} | 当前版本 {a.get('version')} "
            f"发布于 {a.get('currentVersionReleaseDate', '')[:10]} | 首发 {a.get('releaseDate', '')[:10]} | "
            f"卖家 {a.get('sellerName')}")


THEMES = {
    "同步/数据丢失": ["sync", "lost", "disappear", "missing data", "同步", "丢失", "不见了"],
    "闪退/打不开": ["crash", "won't open", "freezes", "闪退", "打不开", "崩溃"],
    "逼订阅/收费": ["subscription", "subscribe", "paywall", "forced", "订阅", "收费", "扣费"],
    "登录/账号": ["login", "log in", "password", "sign in", "登录", "密码", "账号"],
    "客服失联": ["support", "no response", "never respond", "客服", "没人理", "不回复"],
    "导出/备份": ["export", "backup", "csv", "导出", "备份"],
    "广告": ["ads", "advert", "广告"],
}


def cmd_reviews(app_id, country, pages):
    rs = reviews(app_id, country, pages)
    if not rs:
        print("无评论数据")
        return
    low = [r for r in rs if r["rating"] <= 3]
    print(f"共拉到 {len(rs)} 条评论（{country.upper()} 区，按最新排序）")
    print(f"最新一条：{rs[0]['date']}；最旧一条：{rs[-1]['date']}")
    print(f"1-3 星：{len(low)} 条，占 {len(low) / len(rs):.0%}")
    print("差评主题计数（在 1-3 星评论全文里扫关键词，一条可计多主题）：")
    for name, kws in THEMES.items():
        n = sum(1 for r in low
                if any(k.lower() in (r["title"] + r["content"]).lower() for k in kws))
        print(f"  {name}：{n}")
    print("最近 5 条差评原文（标题）：")
    for r in low[:5]:
        print(f"  [{r['date']} {r['rating']}星 v{r['version']}] {r['title']}")


def cmd_snapshot(ids, country):
    apps = lookup(ids, country)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_file = not os.path.exists(SNAPSHOT_FILE)
    with open(SNAPSHOT_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "app_id", "name", "country", "rating_count", "avg_rating", "version", "version_date", "price"])
        for a in apps:
            w.writerow([today, a.get("trackId"), a.get("trackName"), country,
                        a.get("userRatingCount", 0), f"{a.get('averageUserRating', 0):.3f}",
                        a.get("version"), a.get("currentVersionReleaseDate", "")[:10],
                        a.get("formattedPrice")])
            print(f"已快照：{a.get('trackName')} 评分总数 {a.get('userRatingCount', 0)}（{today}）")
    print(f"快照文件：{SNAPSHOT_FILE}（下周再跑同一命令，评分总数差值 = 一周新增评分量）")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "search":
        for a in search(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "US",
                        int(sys.argv[4]) if len(sys.argv) > 4 else 20):
            print(fmt_app(a))
    elif cmd == "vitals":
        for a in lookup(sys.argv[2].split(","), sys.argv[3] if len(sys.argv) > 3 else "US"):
            print(fmt_app(a))
    elif cmd == "reviews":
        cmd_reviews(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "US",
                    int(sys.argv[4]) if len(sys.argv) > 4 else 3)
    elif cmd == "snapshot":
        cmd_snapshot(sys.argv[2].split(","), sys.argv[3] if len(sys.argv) > 3 else "US")
    elif cmd == "store":
        cc = sys.argv[2].lower()
        for app_id in sys.argv[3].split(","):
            print(f"https://apps.apple.com/{cc}/app/id{app_id.strip()}")
    elif cmd == "searchurl":
        cc = sys.argv[2].lower()
        term = urllib.parse.quote(sys.argv[3])
        print(f"https://apps.apple.com/{cc}/iphone/search?term={term}")
    else:
        print(__doc__)
