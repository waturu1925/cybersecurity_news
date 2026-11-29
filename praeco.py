# PRAECO（morning リポジトリのセキュリティ朝刊）が読む、重要ニュースの一覧 JSON を作る
# 中身はサイトで公開済みの見出し・要約・採点だけ。本文の翻訳（body_ja）は載せない
from datetime import timedelta, timezone

FEED_FILE = "praeco-feed.json"
FEED_VERSION = 1
MAX_ITEMS = 30
WINDOW = timedelta(days=2)


def _text(item, ja, orig):
    return (item.get(ja) or item.get(orig) or "").strip()


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def build_feed(news, last_collected, now):
    """news は重要度順に並んだ news チャンネルの記事（build.ranked の戻り値）"""
    since = now - WINDOW
    items = [i for i in news if i["published"] >= since][:MAX_ITEMS]
    return {
        "version": FEED_VERSION,
        "generated_at": _iso(now),
        "last_collected": _iso(last_collected) if last_collected else None,
        "items": [
            {
                "url": i["url"],
                "source": i["source"],
                "kind": i["kind"],
                "category": i["category"],
                "title": _text(i, "title_ja", "title_orig"),
                "title_orig": i["title_orig"],
                "summary": _text(i, "summary_ja", "summary_orig"),
                "published": _iso(i["published"]),
                "score": i["score"],
                "level": i["level"],
                "reasons": i["reasons"],
                "cves": i["cves"],
            }
            for i in items
        ],
    }
