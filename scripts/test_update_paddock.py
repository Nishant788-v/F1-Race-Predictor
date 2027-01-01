"""Offline tests. No publisher connection or write to the real snapshot."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import update_paddock as news


LINK = "https://www.formula1.com/en/latest/article/test.123"
ITEM = f"<item><title>Max Verstappen at Red Bull</title><link>{LINK}</link></item>"
DATE = "2024-03-01T11:00:00Z"


def rss(items):
    return f"<rss><channel>{items}</channel></rss>".encode()


def feed():
    return news.headlines(lambda url: rss(ITEM) if url == news.FEED else
                          json.dumps({"datePublished": DATE}).encode(), lambda _: None)


class Sources(unittest.TestCase):
    def test_total_timeout_and_worker_failure(self):
        from threading import Event
        blocked = Event()
        try:
            with self.assertRaises(TimeoutError):
                news.bounded_headlines(blocked.wait, timeout=0.02)
        finally:
            blocked.set()
        with self.assertRaises(ValueError):
            news.bounded_headlines(Mock(side_effect=ValueError("Bad response")))

    def test_reads_only_public_fields_and_resolves_missing_feed_date(self):
        item, = feed()
        self.assertEqual(item["date"], DATE)
        self.assertEqual(item["drivers"], ["max_verstappen"])
        self.assertEqual(item["teams"], ["red_bull"])
        self.assertNotIn("summary", item)
        self.assertEqual(feed()[0]["id"], item["id"])

    def test_atom_dates_and_links(self):
        data = f'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Weekend</title>' \
               f'<link rel="self" href="x"/><link href="{LINK}"/><published>{DATE}</published></entry></feed>'
        self.assertEqual(list(news.parse_feed(data.encode())), [("Weekend", LINK, DATE)])

    def test_duplicate_and_missing_fields(self):
        bad = "<item><title>Missing link</title></item><item/>"
        self.assertEqual(len(list(news.parse_feed(rss(bad + ITEM * 2)))), 1)
        row, = feed()
        self.assertEqual(news.combine([row, row]), [row])
        with self.assertRaises(ValueError):
            news.combine([row, dict(row, url=LINK+"2")])

    def test_invalid_feed(self):
        for data in [b"<bad", b"<html/>", b"<!DOCTYPE rss><rss/>", b"\x00<rss/>"]:
            with self.subTest(data=data), self.assertRaises((news.ET.ParseError, ValueError)):
                list(news.parse_feed(data))

    def test_no_invented_publication_date(self):
        for data in [rss(""), rss(ITEM), rss(ITEM.replace("Max", "Rumour about Max"))]:
            with self.assertRaises(ValueError):
                news.headlines(lambda _: data, lambda _: None)

    def test_unsafe_text_and_addresses(self):
        for value in ["<script/>", "&lt;script&gt;", "a&#x202e;b"]:
            self.assertEqual(list(news.parse_feed(rss(ITEM.replace("Max", value)))), [])
        for url in ["http://localhost", "javascript:alert(1)", LINK + "?next=x",
                    LINK.replace(".com/", ".com.evil/"), LINK.replace("www.", "name@www.")]:
            with self.assertRaises(ValueError):
                news.check_url(url)
        self.assertIsNone(news.NoRedirect().redirect_request(None))

    def test_publication_precision(self):
        self.assertEqual(news.normal_date("Fri, 01 Mar 2024 12:00:00 +0100"), DATE)
        self.assertEqual(news.normal_date("2024-03-01"), "2024-03-01")
        for stamp in ["2024-03-01T11:00:00", "invalid", ""]:
            with self.assertRaises(ValueError):
                news.normal_date(stamp)

    def test_no_ambiguous_associations(self):
        self.assertEqual(news.subjects("Max at the bull ring"), ([], []))
        self.assertEqual(news.subjects("Racing Bulls"), ([], ["rb"]))

    def test_retry_and_timeout(self):
        opener = Mock()
        opener.open.side_effect = [TimeoutError(), io.BytesIO(b"ok")]
        wait = Mock()
        self.assertEqual(news.fetch(news.FEED, opener=opener, sleep=wait), b"ok")
        wait.assert_called_once_with(1)
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 10)

    def test_rate_limit(self):
        opener = Mock()
        opener.open.side_effect = HTTPError(news.FEED, 429, "Limit", {"Retry-After":"90"}, None)
        with self.assertRaises(HTTPError):
            news.fetch(news.FEED, opener=opener)
        self.assertEqual(opener.open.call_count, 1)


class Snapshot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.file = self.directory / "news.json"
        self.source = self.directory / "editorial.json"
        self.original = (news.DATA / self.source.name).read_bytes()
        self.source.write_bytes(self.original)

    def test_repeatable_and_read_only(self):
        info = news.update(self.directory, feed)
        first = self.file.read_bytes()
        self.assertEqual(info["count"], len(json.loads(self.original)) + 1)
        self.assertEqual(news.update(self.directory, feed)["sha256"], info["sha256"])
        self.assertEqual(self.file.read_bytes(), first)
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_outage_keeps_valid_snapshot(self):
        good = news.update(self.directory, feed)
        first = self.file.read_bytes()
        info = news.update(self.directory, Mock(side_effect=TimeoutError()))
        self.assertEqual(info["failed"], ["formula1"])
        self.assertEqual(info["lastSuccess"], good["lastSuccess"])
        self.assertEqual(self.file.read_bytes(), first)

    def test_source_isolation(self):
        self.source.write_text("[]")
        self.assertEqual(news.update(self.directory, feed)["failed"], ["editorial"])
        self.assertEqual(json.loads(self.file.read_bytes()), feed())

    def test_empty_first_run(self):
        self.source.write_text("{}")
        info = news.update(self.directory, lambda: [])
        self.assertIsNone(info["lastSuccess"])
        self.assertEqual(json.loads(self.file.read_bytes()), [])

    def test_wrong_event_is_rejected(self):
        rows = json.loads(self.original)
        rows[0].update(circuit="monaco", event="2026/23")
        self.source.write_text(json.dumps(rows))
        with self.assertRaises(ValueError):
            news.editorial(self.source)

    def test_checksum_blocks_overwrite(self):
        news.update(self.directory, feed)
        self.file.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            news.update(self.directory, feed)
        self.assertEqual(self.file.read_bytes(), b"wrong")

    def test_publication_rollback(self):
        news.update(self.directory, feed)
        original = {p: p.read_bytes() for p in self.directory.iterdir()}
        replace = os.replace

        def fail_metadata(src, dst):
            if dst.name == "metadata.json":
                raise OSError("Simulated failure")
            replace(src, dst)

        with patch.object(news.os, "replace", fail_metadata), self.assertRaises(OSError):
            news.publish(self.directory, {"news.json": b"new", "metadata.json": b"new"})
        self.assertEqual(original, {p: p.read_bytes() for p in self.directory.iterdir()})

    def test_delivery_skips_unchanged_and_keeps_existing(self):
        target = self.directory / "headlines.json"
        with patch.object(news, "DATA", self.directory):
            self.file.write_bytes(b"[]")
            self.assertTrue(news.deliver(target, feed))
        original = target.read_bytes()
        with patch.object(news, "publish") as publish:
            self.assertFalse(news.deliver(target, feed))
            publish.assert_not_called()
        self.assertEqual(target.read_bytes(), original)
        old, = feed()
        new = dict(old, date="2024-03-02T11:00:00Z", url=LINK+"2", title="Second report")
        self.assertTrue(news.deliver(target, lambda: [new, new]))
        records = json.loads(target.read_bytes())["headlines"]
        self.assertEqual([r["title"] for r in records if r["url"].startswith(LINK)],
                         ["Second report", old["title"]])
        self.assertEqual(records, news.combine(records))
        self.assertTrue(all(r["external"] for r in records))

    def test_slug_change_updates_same_article(self):
        old, = feed()
        change = dict(old, url=LINK.replace("test.", "changed."))
        rows = news.recent_links([change], [old])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], old["id"])
        self.assertEqual(rows[0]["url"], change["url"])

    def test_retains_latest_six_in_recency_order(self):
        rows = [dict(feed()[0], url=LINK + str(i), date=f"2024-03-0{i}T08:00:00Z") for i in range(1, 9)]
        self.assertEqual([r["url"] for r in news.recent_links(rows[:2], rows[2:])],
                         [row["url"] for row in rows[::-1][:6]])

    def test_delivery_recovers_from_outage_bad_dates_and_failed_write(self):
        target = self.directory / "headlines.json"
        with patch.object(news, "DATA", self.directory):
            self.file.write_bytes(b"[]")
            news.deliver(target, feed)
        original = target.read_bytes()
        for failure in [Mock(side_effect=TimeoutError()), lambda: [],
                        lambda: [dict(feed()[0], date="2999-01-01T11:00:00Z")]]:
            with self.assertRaises((ValueError, TimeoutError)):
                news.deliver(target, failure)
            self.assertEqual(target.read_bytes(), original)
        with patch.object(news.os, "replace", side_effect=OSError()), self.assertRaises(OSError):
            news.deliver(target, lambda: [dict(feed()[0], title="Updated")])
        self.assertEqual(target.read_bytes(), original)

    def test_conflicting_or_future_timestamps_are_ignored(self):
        for date in ("2099-05-04T00:00:00Z", "2024-03-03", "undated", "2024-03-03T02:00:00Z"):
            data = rss(ITEM.replace("</item>", "<pubDate>" + DATE + "</pubDate></item>"))
            with self.assertRaises(ValueError):
                news.headlines(lambda url: data if url == news.FEED else
                               json.dumps({"datePublished": date}).encode(), lambda _: None)
