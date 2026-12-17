import re
from hashlib import sha256
from html.parser import HTMLParser
from time import monotonic

import requests
from django.db.models import Case, F, Q, When

from market.models import NewsArticle


ARTICLE_URL = re.compile(r"https://(?:www\.)?giacaphe\.com/[0-9]+/[a-z0-9-]+/?")
BATCH_SIZE = 3
MAX_PAGE_BYTES = 1024 * 1024


class ArticleParagraphs(HTMLParser):
    """Extract paragraph text from Giacaphe's entry-content only."""

    def __init__(self):
        super().__init__()
        self.depth = 0
        self.paragraph = None
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            if self.depth or "entry-content" in (dict(attrs).get("class") or "").split():
                self.depth += 1
        if self.depth and tag == "p":
            self._finish_paragraph()
            self.paragraph = []

    def handle_endtag(self, tag):
        if tag == "p":
            self._finish_paragraph()
        if tag == "div" and self.depth:
            self.depth -= 1
            if not self.depth:
                self._finish_paragraph()

    def handle_data(self, data):
        if self.paragraph is not None:
            self.paragraph.append(data)

    def _finish_paragraph(self):
        if self.paragraph is not None:
            self.paragraphs.append(" ".join("".join(self.paragraph).split()))
            self.paragraph = None


def select_highlights(html, title):
    parser = ArticleParagraphs()
    parser.feed(html)
    parser.close()

    title_words = set(re.findall(r"\w+", title.casefold()))
    candidates = []
    for index, paragraph in enumerate(parser.paragraphs):
        terms = set(re.findall(r"\w+", paragraph.casefold()))
        if len(paragraph.split()) < 7 or len(terms - title_words) < 4:
            continue
        candidates.append((bool(re.search(r"\d", paragraph)), index, paragraph, terms))

    candidates.sort(key=lambda item: (not item[0], item[1]))
    selected = []
    seen = set()
    for _, index, paragraph, terms in candidates:
        if seen and len(terms - seen) < 4:
            continue
        seen.update(terms)
        selected.append((index, paragraph))
        if len(selected) == 3:
            break

    return "\n\n".join(paragraph for _, paragraph in sorted(selected))


def fetch_highlights(url, title):
    """Return None for a retryable fetch failure, or text (possibly empty) after inspection."""
    if not ARTICLE_URL.fullmatch(url):
        return ""
    deadline = monotonic() + 8
    try:
        with requests.get(
            url,
            headers={"User-Agent": "CafeFlowMarketNewsCollector/1.0", "Accept": "text/html"},
            allow_redirects=False,
            stream=True,
            timeout=(3, 5),
        ) as response:
            if response.status_code != 200 or not response.headers.get("Content-Type", "").startswith("text/html"):
                return None
            body = bytearray()
            for chunk in response.iter_content(chunk_size=32 * 1024):
                body.extend(chunk)
                if len(body) > MAX_PAGE_BYTES or monotonic() > deadline:
                    return None
    except requests.RequestException:
        return None
    return select_highlights(body.decode("utf-8", errors="replace"), title)


def build_run_highlights(run):
    # Older automatic excerpts stored the RSS content hash without a format prefix.
    legacy = Q(highlights_checked_hash=F("content_hash"))
    unchecked = Q(article_highlights="", highlights_checked_hash="")
    articles = NewsArticle.objects.filter(
        legacy | unchecked, source_id=run.source_id, collected_at=run.collected_at,
    ).order_by(
        Case(When(legacy, then=0), default=1), F("published_at").desc(nulls_last=True), "pk",
    ).values_list(
        "pk", "original_url", "title", "content_hash", "article_highlights", "highlights_checked_hash",
    )[:BATCH_SIZE]

    counts = {"checked": 0, "saved": 0, "fetch_failed": 0}
    for pk, url, title, content_hash, old_highlights, old_checked_hash in articles:
        counts["checked"] += 1
        highlights = fetch_highlights(url, title)
        if highlights is None:
            counts["fetch_failed"] += 1
            continue
        checked_hash = sha256(f"paragraph-v2:{content_hash}".encode()).hexdigest()
        updated = NewsArticle.objects.filter(
            pk=pk, content_hash=content_hash, article_highlights=old_highlights, highlights_checked_hash=old_checked_hash,
        ).update(article_highlights=highlights, highlights_checked_hash=checked_hash)
        if highlights:
            counts["saved"] += updated
    return counts
