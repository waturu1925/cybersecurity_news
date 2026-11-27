# CATHEDRA（自作アプリのハブ）との連携。要約 JSON の中身と、毎朝の重要ニュースの通知を作る
# 形は hub_app/CATHEDRA 要件定義書.md の 7章。送れなくてもサイトの公開と LINE 通知には影響させない
import hashlib
import logging
import os
from datetime import datetime, timedelta, timezone

import requests

log = logging.getLogger("cathedra")
JST = timezone(timedelta(hours=9))
INGEST_URL = "https://ngrdbywinikqmscffspf.supabase.co/functions/v1/ingest-notification"
SUMMARY_FILE = "cathedra-summary.json"
# サイトのニュースの重要度（css クラス）→ CATHEDRA の通知の重さ
LEVELS = {"critical": "critical", "high": "warning"}
MAX_DEDUPE_KEY = 300


def _shorten(text, limit):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _title(item):
    return item.get("title_ja") or item["title_orig"]


def _next_event(events):
    candidates = events["nearby"] + events["major"] + events["community_nearby"]
    return min(candidates, key=lambda e: e["days_left"], default=None)


def build_summary(news, events, last_collected, now):
    """news は重要度順のニュース、events は events.load_events() の戻り値"""
    top = news[0] if news else None
    event = _next_event(events)
    updated = last_collected or now
    rows = [
        {"label": "重要ニュースの1位", "value": _shorten(f"［{top['level']}］{_title(top)}", 90) if top else "なし"},
        {"label": "直近のイベント", "value": _shorten(f"{event['date_label']} {event['name']}", 90) if event else "なし"},
        {"label": "最終更新", "value": updated.astimezone(JST).strftime("%m/%d %H:%M")},
    ]
    return {
        "headline": _shorten(f"重要ニュース1位：{_title(top)}", 60) if top else "重要ニュースはありません",
        "rows": rows,
        "metrics": {"critical_news": sum(1 for i in news if i["level_class"] == "critical")},
        "updated_at": updated.astimezone(timezone.utc).isoformat(),
    }


def dedupe_key(item):
    # 記事 ID は DB のキャッシュが消えると振り直されるため、CVE 番号か記事の URL で見分ける
    if item["cves"]:
        return f"aegis:cve:{item['cves'][0]}"
    key = f"aegis:url:{item['url']}"
    if len(key) > MAX_DEDUPE_KEY:
        key = f"aegis:url-sha256:{hashlib.sha256(item['url'].encode('utf-8')).hexdigest()}"
    return key


def build_notifications(items, site_url, now):
    return [
        {
            "app": "aegis",
            "title": _shorten(f"重要ニュース {rank}位：{_title(item)}", 200),
            "url": f"{site_url}items/{item['id']}.html",
            "level": LEVELS.get(item["level_class"], "info"),
            "occurred_at": now.astimezone(timezone.utc).isoformat(),
            "dedupe_key": dedupe_key(item),
            "pushed": False,
        }
        for rank, item in enumerate(items, 1)
    ]


def send(notifications, secret=None, post=requests.post):
    """送れた件数を返す。合言葉が無いときは内容を表示するだけ"""
    secret = secret if secret is not None else os.environ.get("CATHEDRA_SECRET")
    if not secret:
        print("CATHEDRA_SECRET が無いため CATHEDRA へは送りません。送信予定:")
        for n in notifications:
            print(f"  {n['level']:8} {n['title']}  ({n['dedupe_key']})")
        return 0
    sent = 0
    for n in notifications:
        try:
            resp = post(INGEST_URL, headers={"Authorization": f"Bearer {secret}"}, json=n, timeout=20)
        except requests.RequestException as exc:
            log.warning("CATHEDRA への送信に失敗しました: %s", exc)
            continue
        if resp.status_code in (200, 201):
            sent += 1
        else:
            log.warning("CATHEDRA への送信に失敗しました: %s %s", resp.status_code, resp.text[:200])
    log.info("CATHEDRA に通知を送りました（%d/%d 件）", sent, len(notifications))
    return sent


def main():
    import build

    site_url = os.environ.get("SITE_URL", "http://127.0.0.1:8000/").rstrip("/") + "/"
    send(build_notifications(build.top_news(), site_url, datetime.now(timezone.utc)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
