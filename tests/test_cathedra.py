import unittest
from datetime import datetime, timezone

import cathedra

NOW = datetime(2026, 11, 27, 3, 0, tzinfo=timezone.utc)


def item(**kw):
    base = {"id": 7, "title_ja": "〇〇の脆弱性が悪用", "title_orig": "Exploited flaw", "level": "緊急",
            "level_class": "critical", "cves": [], "url": "https://example.com/a"}
    return {**base, **kw}


def events(nearby=(), major=(), community=()):
    return {"nearby": list(nearby), "major": list(major), "community_nearby": list(community)}


class SummaryTest(unittest.TestCase):
    def test_headline_rows_and_metrics(self):
        news = [item(), item(id=8, level="高", level_class="high")]
        ev = events(major=[{"name": "遠いイベント", "date_label": "12/9（水）", "days_left": 12}],
                    community=[{"name": "近い勉強会", "date_label": "11/30（月）", "days_left": 3}])
        s = cathedra.build_summary(news, ev, datetime(2026, 11, 27, 2, 10, tzinfo=timezone.utc), NOW)
        self.assertEqual(s["headline"], "重要ニュース1位：〇〇の脆弱性が悪用")
        self.assertEqual([r["label"] for r in s["rows"]], ["重要ニュースの1位", "直近のイベント", "最終更新"])
        self.assertEqual(s["rows"][0]["value"], "［緊急］〇〇の脆弱性が悪用")
        self.assertEqual(s["rows"][1]["value"], "11/30（月） 近い勉強会")
        self.assertEqual(s["rows"][2]["value"], "11/27 11:10")
        self.assertEqual(s["metrics"], {"critical_news": 1})
        self.assertEqual(s["updated_at"], "2026-11-27T02:10:00+00:00")

    def test_empty(self):
        s = cathedra.build_summary([], events(), None, NOW)
        self.assertEqual(s["headline"], "重要ニュースはありません")
        self.assertEqual(s["rows"][1]["value"], "なし")
        self.assertEqual(s["updated_at"], NOW.isoformat())

    def test_falls_back_to_original_title(self):
        s = cathedra.build_summary([item(title_ja=None)], events(), None, NOW)
        self.assertEqual(s["headline"], "重要ニュース1位：Exploited flaw")


class NotificationTest(unittest.TestCase):
    def test_shape(self):
        ns = cathedra.build_notifications(
            [item(cves=["CVE-2026-12345"]), item(id=9, level_class="high"), item(id=10, level_class="medium")],
            "https://waturu1925.github.io/cybersecurity_news/", NOW)
        self.assertEqual(ns[0]["title"], "重要ニュース 1位：〇〇の脆弱性が悪用")
        self.assertEqual(ns[0]["url"], "https://waturu1925.github.io/cybersecurity_news/items/7.html")
        self.assertEqual([n["level"] for n in ns], ["critical", "warning", "info"])
        self.assertEqual(ns[0]["dedupe_key"], "aegis:cve:CVE-2026-12345")
        self.assertEqual(ns[1]["dedupe_key"], "aegis:url:https://example.com/a")
        self.assertTrue(all(n["app"] == "aegis" and n["pushed"] is False for n in ns))

    def test_long_url_is_hashed(self):
        key = cathedra.dedupe_key(item(url="https://example.com/" + "x" * 400))
        self.assertTrue(key.startswith("aegis:url-sha256:"))
        self.assertLessEqual(len(key), cathedra.MAX_DEDUPE_KEY)


class SendTest(unittest.TestCase):
    def test_without_secret_does_not_post(self):
        def post(*a, **kw):
            raise AssertionError("must not post")
        self.assertEqual(cathedra.send([{"level": "info", "title": "t", "dedupe_key": "k"}], secret="", post=post), 0)

    def test_counts_only_successes(self):
        calls = []

        class Resp:
            def __init__(self, code):
                self.status_code, self.text = code, ""

        def post(url, headers, json, timeout):
            calls.append(headers["Authorization"])
            return Resp(201 if len(calls) == 1 else 500)

        sent = cathedra.send([{"n": 1}, {"n": 2}], secret="s3cret", post=post)
        self.assertEqual(sent, 1)
        self.assertEqual(calls, ["Bearer s3cret", "Bearer s3cret"])


if __name__ == "__main__":
    unittest.main()
