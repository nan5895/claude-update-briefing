"""Collect update items from Anthropic's public sources.

Each item: {key, source, date (YYYY-MM-DD), title, url, text}
`key` is stable across runs, so state/seen.json can tell new items from old.
Standard library only.
"""
import hashlib
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; claude-update-briefing/1.0)"
KST = timezone(timedelta(hours=9))

CHANGELOG_RSS = "https://claude.com/changelog/rss.xml"
API_NOTES_MD = "https://platform.claude.com/docs/en/release-notes/overview.md"
API_NOTES_URL = "https://platform.claude.com/docs/en/release-notes/overview"
CC_CHANGELOG = "https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md"
CC_CHANGELOG_URL = "https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md"
NEWS = "https://www.anthropic.com/news"


def fetch(url, limit=4_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit).decode("utf-8", "replace")


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header"}

    def __init__(self):
        super().__init__()
        self.out, self.depth, self.title = [], 0, ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.depth += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "li", "h1", "h2", "h3", "h4", "br", "div"}:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth:
            self.depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.depth:
            self.out.append(data)


def page_text(url, around=None, size=3500):
    """Visible text of a page, starting near `around` (usually the title)."""
    p = _Text()
    p.feed(fetch(url))
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    if around:
        i = text.find(around)
        if i > 0:
            text = text[i:]
    return p.title.strip(), text[:size]


def changelog():
    root = ET.fromstring(fetch(CHANGELOG_RSS))
    items = []
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        title = (it.findtext("title") or "").strip()
        pub = it.findtext("pubDate")
        d = parsedate_to_datetime(pub).astimezone(timezone.utc).date().isoformat() if pub else today()
        if link:
            items.append({"key": link, "source": "Claude changelog", "date": d,
                          "title": title, "url": link, "text": ""})
    return items


def api_notes(max_sections=12):
    md = fetch(API_NOTES_MD)
    items, date, sections, cur = [], None, 0, None
    for line in md.splitlines():
        m = re.match(r"^### ([A-Z][a-z]+ \d{1,2}, \d{4})\s*$", line)
        if m:
            sections += 1
            if sections > max_sections:
                break
            date = datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
            cur = None
            continue
        if not date:
            continue
        if line.startswith("* "):
            cur = {"source": "Claude Platform release notes", "date": date,
                   "title": "", "url": f"{API_NOTES_URL}#{_anchor(date)}", "text": line[2:].strip()}
            items.append(cur)
        elif cur and line.startswith("  ") and line.strip():
            cur["text"] += " " + line.strip()
    for it in items:
        it["key"] = "api:" + it["date"] + ":" + hashlib.sha1(it["text"].encode()).hexdigest()[:12]
        it["title"] = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", it["text"])[:90]
    return items


def _anchor(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.strftime('%B').lower()}-{d.day}-{d.year}"


def claude_code(max_versions=6):
    md = fetch(CC_CHANGELOG, limit=600_000)
    parts = re.split(r"^## (\d+\.\d+\.\d+)\s*$", md, flags=re.M)
    items = []
    for i in range(1, min(len(parts), 1 + 2 * max_versions), 2):
        ver, body = parts[i], parts[i + 1].strip()
        items.append({"key": "cc:" + ver, "source": "Claude Code CHANGELOG", "date": today(),
                      "title": "Claude Code " + ver, "url": CC_CHANGELOG_URL,
                      "text": body[:8000], "version": ver})
    return items


def news(max_items=15):
    html = fetch(NEWS)
    slugs = []
    for s in re.findall(r'href="/news/([a-z0-9-]+)"', html):
        if "-" in s and s not in slugs:  # one-word slugs are category pages
            slugs.append(s)
    return [{"key": "news:" + s, "source": "Anthropic news", "date": today(), "title": s,
             "url": f"{NEWS}/{s}", "text": ""} for s in slugs[:max_items]]


def today():
    return datetime.now(KST).date().isoformat()


SOURCES = {"changelog": changelog, "api": api_notes, "code": claude_code, "news": news}


def collect():
    items, errors = [], []
    for name, fn in SOURCES.items():
        try:
            items += fn()
        except Exception as e:  # one broken source must not stop the others
            errors.append(f"{name}: {type(e).__name__}: {e}")
    return items, errors


def enrich(item):
    """Fetch the body text for items whose list entry has none."""
    if item["text"]:
        return item
    try:
        title, text = page_text(item["url"], around=item["title"] if item["source"] != "Anthropic news" else None)
        if item["source"] == "Anthropic news" and title:
            item["title"] = title.split("\\")[0].strip()
        item["text"] = text
    except Exception as e:
        item["text"] = f"(본문을 가져오지 못함: {type(e).__name__})"
    return item


if __name__ == "__main__":
    its, errs = collect()
    from collections import Counter
    print(Counter(i["source"] for i in its))
    print("errors:", errs)
