import re

import feedparser

FEEDS = {
    "us": [
        ("NPR", "https://feeds.npr.org/1001/rss.xml"),
        ("PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/politics"),
        ("Politico", "https://www.politico.com/rss/politicopicks.xml"),
        ("RealClearPolitics", "https://www.realclearpolitics.com/index.xml"),
    ],
    "world": [
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("DW", "https://rss.dw.com/rdf/rss-en-all"),
        ("Economist", "https://www.economist.com/international/rss.xml"),
        ("Foreign Affairs", "https://www.foreignaffairs.com/rss.xml"),
    ],
    "fed": [
        ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ],
}

CATEGORY_LABELS = {
    "us": "미국 주요 정치 이슈",
    "world": "세계 주요국 정치 뉴스",
    "fed": "미국 연준 관련 뉴스",
}

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text):
    return _TAG_RE.sub("", text or "").strip()


def fetch_category(category, max_items_per_feed=6):
    entries = []
    for outlet, url in FEEDS[category]:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:max_items_per_feed]:
                title = _strip_html(e.get("title", ""))
                if not title:
                    continue
                entries.append({
                    "outlet": outlet,
                    "title": title,
                    "link": e.get("link", ""),
                    "published": e.get("published", e.get("updated", "")),
                    "summary": _strip_html(e.get("summary", ""))[:300],
                })
        except Exception:
            continue
    return entries
