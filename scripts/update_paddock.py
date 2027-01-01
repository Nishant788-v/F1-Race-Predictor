"""Publish a small, non-commercial reading list beside reviewed Paddock briefs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import tempfile
import time
import threading
from concurrent.futures import Future
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/paddock"
FEED = "https://www.formula1.com/en/latest/all.xml"
LINKS = {
    "Formula 1": r"https://www\.formula1\.com/en/latest/article/[\w.-]+\.[A-Za-z0-9]+",
    "Mercedes": r"https://www\.mercedesamgf1\.com/(?:news|reports)/[\w-]+",
    "Verstappen.com": r"https://news\.verstappen\.com/en/article/\d+",
}
MAX_BYTES = 1_500_000
MAX_LINKS = 6
CATEGORIES = {"Drivers", "Teams", "Technical", "Driver Market", "FIA and Regulations",
              "Race Weekend", "Interviews", "Rumours"}


def check_url(url, source="Formula 1"):
    if source not in LINKS or not re.fullmatch(LINKS[source], url, re.ASCII):
        raise ValueError("Unapproved story address")
    return url


def article_key(url):
    # A publisher can change the slug while keeping its content identifier.
    if url.startswith("https://www.formula1.com/"):
        return url.rsplit(".", 1)[-1]
    return url


def link_id(url):
    return "f1-" + hashlib.sha256(article_key(url).encode()).hexdigest()[:16]


def clean(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 400
            or re.search(r"[<>\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", value)):
        raise ValueError("Missing or unsafe text")
    return value


def normal_date(value):
    """Keep date-only sources at day precision. Never invent a time zone."""
    clean(value)
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        stamp = parsedate_to_datetime(value)
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return stamp.date().isoformat()
    if stamp.tzinfo is None:
        raise ValueError("Missing publication timezone")
    return stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url, *, opener=None, sleep=time.sleep):
    if url != FEED:
        check_url(url)
    client = opener or build_opener(NoRedirect())
    request = Request(url, headers={"User-Agent": "PodiumPredict/1.0 (non-commercial F1 reading list)"})
    for attempt in range(3):
        delay = 2 ** attempt
        try:
            with client.open(request, timeout=10) as response:
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise ValueError("Oversize source response")
                return body
        except HTTPError as exc:
            exc.close()
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            after = exc.headers.get("Retry-After")
            if after:
                seconds = (int(after) if after.isdigit() else
                           parsedate_to_datetime(after).timestamp() - time.time())
                if seconds > 30:
                    raise
                delay = max(delay, seconds)
            elif exc.code == 429:
                raise
        except (OSError, HTTPException):
            if attempt == 2:
                raise
        sleep(delay)


def parse_feed(data):
    """Read only headline, direct permalink and optional publication date."""
    xml = data.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY", xml, re.I) or "\x00" in xml:
        raise ValueError("Unsafe feed")
    root = ET.fromstring(xml)
    if root.tag == "rss":
        items = root.findall("./channel/item")
    elif root.tag == "{http://www.w3.org/2005/Atom}feed":
        items = root.findall("{*}entry")
    else:
        raise ValueError("Unknown feed")
    seen = set()
    for item in items:
        title = item.find("{*}title")
        link = next((n for n in item.findall("{*}link") if n.get("rel", "alternate") == "alternate"), None)
        if title is None or len(title) or link is None:
            continue
        url = link.get("href") or link.text or ""
        try:
            check_url(url)
            text = clean(title.text)
        except ValueError:
            continue
        if article_key(url) not in seen:
            seen.add(article_key(url))
            yield text, url, item.findtext("{*}pubDate") or item.findtext("{*}published")


@lru_cache(maxsize=1)
def driver_names():
    current = json.loads((ROOT / "frontend/src/data/driverProfiles.json").read_text("utf8"))
    with (ROOT / "data/historical/driver_race_results.csv").open(encoding="utf8", newline="") as file:
        return {r["driver_id"]: r["driver_name"] for r in csv.DictReader(file) if r["driver_id"] in current}


def subjects(title):
    # Match explicit names only. A bare surname, sponsor or country is ambiguous.
    teams = {"Red Bull": "red_bull", "Racing Bulls": "rb", "McLaren": "mclaren",
             "Mercedes": "mercedes", "Ferrari": "ferrari", "Aston Martin": "aston_martin",
             "Cadillac": "cadillac", "Haas": "haas", "Alpine": "alpine",
             "Williams": "williams", "Audi": "audi"}

    def named(name):
        return re.search(r"\b" + re.escape(name) + r"\b", title, re.I)
    people = [key for key, name in driver_names().items() if " " in name and named(name)]
    constructors = [key for name, key in teams.items() if named(name) and
                    not (name == "Red Bull" and named("Red Bull Racing Bulls"))]
    return people, constructors


def headlines(get=fetch, pause=time.sleep):
    links = []
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for index, (title, url, published) in enumerate(parse_feed(get(FEED))):
        if index >= 10:
            break
        # No summaries or publisher photos. Avoid auto-publishing speculative items.
        if re.search(r"\?|rumou?r|speculat|unconfirmed|exclusive talks|could |might |odds|betting", title, re.I):
            continue
        pause(1)
        try:
            page = get(url).decode("utf8")
        except HTTPError as error:
            if error.code in (404, 410):
                continue
            raise
        match = re.search(r'"datePublished"\s*:\s*"([^"]+)"', page)
        if not match:
            continue
        try:
            date = normal_date(match[1])
            if len(date) != 20 or date > now:
                continue
            if published and normal_date(published)[:10] != date[:10]:
                continue
        except (ValueError, OverflowError):
            continue
        people, teams = subjects(title)
        links.append(dict(id=link_id(url),
                          source="Formula 1", title=title, url=url, date=date, external=True,
                          category="Teams" if teams else "Drivers" if people or "drivers" in title.lower() else "News",
                          drivers=people, teams=teams))
        if len(links) == 3:
            break
    if not links:
        raise ValueError("No dated, eligible headlines")
    return links


def editorial(path):
    rows = json.loads(path.read_text("utf8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing editorial selection")
    data = ROOT / "frontend/src/data"
    teams = json.loads((data / "teamProfiles.json").read_text("utf8"))
    venues = json.loads((data / "venues.json").read_text("utf8"))
    with (ROOT / "data/historical/driver_race_results.csv").open(encoding="utf8", newline="") as file:
        events = {r["season"] + "/" + r["round"]: r["circuit_id"] for r in csv.DictReader(file)}
    for row in rows:
        check_url(row["url"], row["source"])
        if (not isinstance(row["drivers"], list) or not isinstance(row["teams"], list)
                or any(driver not in driver_names() for driver in row["drivers"])
                or any(team not in teams for team in row["teams"])
                or ("circuit" in row and row["circuit"] not in venues)
                or ("event" in row and events[row["event"]] != row.get("circuit"))):
            raise ValueError("Unknown or mismatched subject")
        if (not re.fullmatch(r"[a-z0-9-]+", row["id"]) or row["category"] not in CATEGORIES
                or not isinstance(row["takeaways"], list) or not row["takeaways"]
                or row.get("external") or not re.fullmatch(r"[\w:]+", row["image"])):
            raise ValueError("Invalid brief")
        row["date"] = normal_date(row["date"])
        for value in [row["title"], row["summary"], *row["takeaways"]]:
            clean(value)
    return rows


def combine(rows):
    seen, urls, result = set(), set(), []
    for row in rows:
        key = article_key(row["url"])
        if key in urls:
            continue
        if row["id"] in seen:
            raise ValueError("Conflicting Paddock ID")
        result.append(row)
        seen.add(row["id"])
        urls.add(key)
    return sorted(result, key=lambda row: (row["date"], row["id"]), reverse=True)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def recent_links(fresh, saved):
    """Prefer corrections from the publisher, retain older links during partial refreshes."""
    items = [dict(r, id=link_id(check_url(r["url"]))) for r in [*fresh, *saved]]
    return combine(items)[:MAX_LINKS]


def bounded_headlines(read=headlines, timeout=360):
    """Also bound DNS and sequential attempts across multiple resolved addresses."""
    result = Future()

    def collect():
        try:
            result.set_result(read())
        except Exception as exc:
            result.set_exception(exc)

    # Only this read-only task runs in the background. Publication is synchronous.
    threading.Thread(target=collect, daemon=True).start()
    return result.result(timeout=timeout)


def deliver(output, rss=bounded_headlines, now=None):
    """Build the public RSS-only file. Unchanged runs leave every byte in place."""
    old = json.loads(output.read_bytes()) if output.exists() else None
    if old and old["schema"] != 1:
        raise ValueError("Unknown feed schema")
    saved = old["headlines"] if old else [
        r for r in json.loads((DATA / "news.json").read_bytes()) if r.get("external")]
    fresh = rss()
    checked = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not fresh:
        raise ValueError("Empty source")
    items = recent_links(fresh, saved)
    for item in items:
        clean(item["title"])
        if (item.get("source") != "Formula 1" or item.get("external") is not True
                or len(item["date"]) != 20 or normal_date(item["date"]) != item["date"]
                or item["date"] > checked):
            raise ValueError("Invalid RSS metadata")
    if old and old["headlines"] == items:
        return False
    publish(output.parent, {output.name: encode(dict(schema=1, updated=checked, headlines=items))})
    return True


def publish(directory, files):
    """Stage on the same volume. Replace metadata last, rolling back on failure."""
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        stage = Path(temp)
        replaced = []
        for name, data in files.items():
            (stage / name).write_bytes(data)
            target = directory / name
            if target.is_file():
                (stage / (name + ".bak")).write_bytes(target.read_bytes())
        try:
            for name in files:
                target = directory / name
                os.replace(stage / name, target)
                replaced.append(target)
        except OSError:
            for target in reversed(replaced):
                backup = stage / (target.name + ".bak")
                if backup.exists():
                    os.replace(backup, target)
                else:
                    target.unlink()
            raise


def update(directory=DATA, rss=bounded_headlines):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    news, meta = directory / "news.json", directory / "metadata.json"
    previous = json.loads(meta.read_bytes()) if meta.exists() else {}
    old = news.read_bytes() if news.exists() else b""
    if old and hashlib.sha256(old).hexdigest() != previous.get("sha256"):
        raise ValueError("Stored news checksum mismatch")
    cached = json.loads(old) if old else []
    sources, combined, failed = {}, [], []
    for name, read in [("editorial", lambda: editorial(directory / "editorial.json")), ("formula1", rss)]:
        remote = name == "formula1"
        last = previous.get("sources", {}).get(name, {}).get("lastSuccess")
        try:
            rows = combine(read())
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if not rows or any(row["date"] > now for row in rows):
                raise ValueError("Empty or future-dated source")
            if remote:
                rows = recent_links(rows, [r for r in cached if r.get("external")])
            last = now
        except (OSError, HTTPException, ValueError, TypeError, KeyError, ET.ParseError, OverflowError) as exc:
            rows = [row for row in cached if bool(row.get("external")) == remote]
            failed.append(name)
            print(f"{name} unavailable ({type(exc).__name__}). Keeping {len(rows)} cached items.")
        sources[name] = dict(available=name not in failed, lastSuccess=last, count=len(rows))
        combined.extend(rows)
    records = combine(combined)
    payload = encode(records)
    metadata = dict(schema=1, lastAttempt=now, lastSuccess=previous.get("lastSuccess") if failed else now,
                    sources=sources, failed=failed, count=len(records), newest=records[0]["date"] if records else None,
                    sha256=hashlib.sha256(payload).hexdigest())
    files = {"metadata.json": encode(metadata)}
    if old != payload:
        files = {"news.json": payload, **files}
    publish(directory, files)
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery", type=Path, help="Directory for the public RSS-only feed")
    args = parser.parse_args()
    if args.delivery:
        args.delivery.mkdir(parents=True, exist_ok=True)
        changed = deliver(args.delivery / "headlines.json")
        print("Refreshed Paddock links" if changed else "No headline changes")
        raise SystemExit(0)
    result = update()
    print(f"{result['count']} stories | Newest {result['newest']} | Last full refresh {result['lastSuccess']}")
    raise SystemExit(int(bool(result["failed"])))
