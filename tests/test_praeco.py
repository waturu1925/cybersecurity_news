import json
import unittest
from datetime import datetime, timedelta, timezone

import praeco

NOW = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)


def item(**kw):
    base = {
        "id": 7, "url": "https://example.com/a", "source": "BleepingComputer", "kind": "news", "category": "脆弱性",
        "title_ja": "〇〇の脆弱性が悪用", "title_orig": "Exploited flaw", "summary_ja": "要約", "summary_orig": "Summary",
        "body_ja": "本文の翻訳", "published": NOW - timedelta(hours=3), "score": 88, "level": "緊急",
        "level_class": "critical", "reasons": ["悪用が確認されている"], "cves": ["CVE-2026-0001"], "extra": {"x": 1},
    }
    return {**base, **kw}


class FeedTest(unittest.TestCase):
    def test_fields_and_order(self):
        feed = praeco.build_feed([item(), item(url="https://example.com/b", score=60)],
                                 datetime(2026, 11, 29, 17, 30, tzinfo=timezone.utc), NOW)
        self.assertEqual(feed["version"], 1)
        self.assertEqual(feed["generated_at"], "2026-11-29T18:00:00+00:00")
        self.assertEqual(feed["last_collected"], "2026-11-29T17:30:00+00:00")
        self.assertEqual([i["url"] for i in feed["items"]], ["https://example.com/a", "https://example.com/b"])
        first = feed["items"][0]
        self.assertEqual(first["title"], "〇〇の脆弱性が悪用")
        self.assertEqual(first["summary"], "要約")
        self.assertEqual(first["published"], "2026-11-29T15:00:00+00:00")
        self.assertEqual(first["cves"], ["CVE-2026-0001"])

    def test_does_not_include_body_or_internal_fields(self):
        first = praeco.build_feed([item()], None, NOW)["items"][0]
        self.assertNotIn("body_ja", first)
        self.assertNotIn("extra", first)
        self.assertNotIn("id", first)

    def test_falls_back_to_original_text_when_not_translated(self):
        first = praeco.build_feed([item(title_ja=None, summary_ja="")], None, NOW)["items"][0]
        self.assertEqual(first["title"], "Exploited flaw")
        self.assertEqual(first["summary"], "Summary")

    def test_keeps_only_recent_items_and_caps_count(self):
        old = item(url="https://example.com/old", published=NOW - timedelta(days=3))
        many = [item(url=f"https://example.com/{n}") for n in range(40)]
        feed = praeco.build_feed([old] + many, None, NOW)
        self.assertEqual(len(feed["items"]), praeco.MAX_ITEMS)
        self.assertNotIn("https://example.com/old", [i["url"] for i in feed["items"]])

    def test_serializable(self):
        json.dumps(praeco.build_feed([item()], NOW, NOW), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
