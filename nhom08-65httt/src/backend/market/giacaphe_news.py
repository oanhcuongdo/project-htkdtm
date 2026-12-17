"""Parse the publisher-provided Giacaphe RSS feed without fetching article bodies."""

from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


FEED_URL = "https://feeds.feedburner.com/giacaphe"
SOURCE_CODE = "giacaphe"
MAX_FEED_BYTES = 5 * 1024 * 1024
MAX_TITLE_CHARS = 500
MAX_RSS_DESCRIPTION_CHARS = 1200
MAX_URL_CHARS = 500
ALLOWED_ARTICLE_HOST = "giacaphe.com"


@dataclass(frozen=True)
class ParsedNewsItem:
    original_url: str
    title: str
    published_at: datetime | None
    topic: str
    content_excerpt: str
    content_hash: str
    quality_status: str


class _PlainText(HTMLParser):
    def __init__(self, block_separator=" "):
        super().__init__(convert_charrefs=True)
        self.block_separator = block_separator
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip_depth += 1
        elif not self.skip_depth and tag in {"br", "p", "div", "li"}:
            self.parts.append(self.block_separator)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in {"p", "div", "li"}:
            self.parts.append(self.block_separator)

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def parse_feed(payload, *, include_description=False):
    """Return normalized items and rejected-row issues from an RSS/Atom feed.

    Read metadata and optionally the publisher-provided description or summary.
    Article bodies are ignored.
    """
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError("Giacaphe RSS feed exceeds the collection size limit")
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", payload, re.IGNORECASE):
        raise ValueError("Giacaphe RSS feed contains a prohibited document type declaration")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as error:
        raise ValueError(f"Giacaphe RSS feed is not valid XML: {error}") from error

    entries = [element for element in root.iter() if _local_name(element.tag) in {"item", "entry"}]
    if not entries:
        raise ValueError("Giacaphe RSS feed contains no items")

    parsed = []
    issues = []
    seen_urls = set()
    for entry in entries:
        title = _child_text(entry, {"title"})
        original_url = _item_url(entry)
        if not title:
            issues.append((original_url or "(missing URL)", "RSS item has no title"))
            continue
        if not _valid_article_url(original_url):
            issues.append((title, "RSS item has a missing or non-Giacaphe article URL"))
            continue
        if len(original_url) > MAX_URL_CHARS:
            issues.append((title, "RSS item URL exceeds the storage limit"))
            continue
        if original_url in seen_urls:
            issues.append((original_url, "Duplicate article URL in the RSS feed"))
            continue
        seen_urls.add(original_url)

        published_at = _publication_time(entry)
        topic = _child_text(entry, {"category"})[:100]
        clipped_title = title[:MAX_TITLE_CHARS]
        quality_status = "valid" if published_at is not None and len(title) <= MAX_TITLE_CHARS else "partial"
        identity = json.dumps(
            [original_url, clipped_title, published_at.isoformat() if published_at else None, topic],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        parsed.append(ParsedNewsItem(
            original_url=original_url,
            title=clipped_title,
            published_at=published_at,
            topic=topic,
            content_excerpt=(
                _rss_description(entry, title)
                if include_description else ""
            ),
            content_hash=sha256(identity).hexdigest(),
            quality_status=quality_status,
        ))
    return parsed, issues


def _local_name(tag):
    return tag.rsplit("}", 1)[-1].casefold() if isinstance(tag, str) else ""


def _child_text(element, names):
    for child in list(element):
        if _local_name(child.tag) not in names:
            continue
        value = " ".join(child.itertext())
        return _plain_text(value)
    return ""


def _rss_description(entry, title):
    footer = r"(?:^|\s)the post\b.+?\bappeared first on\b"
    title_prefix = rf"^{re.escape(title)}(?:$|\s*[:.!?–—-]\s*|\s+)"
    seen = set()
    for field in ("description", "summary"):
        for child in entry:
            if _local_name(child.tag) != field:
                continue
            parser = _PlainText(block_separator="\n")
            parser.feed(" ".join(child.itertext()))
            parser.close()
            text = re.split(footer, " ".join(parser.parts), maxsplit=1, flags=re.I | re.S)[0]
            paragraphs = []
            for block in text.splitlines():
                paragraph = " ".join(block.split())
                paragraph = re.sub(title_prefix, "", paragraph, count=1, flags=re.I).strip()
                if paragraph and paragraph.casefold() not in seen:
                    seen.add(paragraph.casefold())
                    paragraphs.append(paragraph)
            description = "\n\n".join(paragraphs)
            if description:
                if len(description) > MAX_RSS_DESCRIPTION_CHARS:
                    return description[:MAX_RSS_DESCRIPTION_CHARS].rstrip()
                return description
    return ""


def _item_url(element):
    for child in list(element):
        if _local_name(child.tag) != "link":
            continue
        relation = child.attrib.get("rel", "alternate").casefold()
        if relation in {"alternate", ""}:
            href = child.attrib.get("href", "").strip()
            return href or _plain_text(" ".join(child.itertext()))
    return ""


def _publication_time(element):
    value = _child_text(element, {"pubdate", "published", "updated", "date"})
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc)


def _plain_text(value):
    parser = _PlainText()
    parser.feed(value)
    parser.close()
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _valid_article_url(value):
    if not value:
        return False
    parsed = urlsplit(value)
    hostname = (parsed.hostname or "").casefold()
    return (
        parsed.scheme.casefold() == "https"
        and (hostname == ALLOWED_ARTICLE_HOST or hostname.endswith(f".{ALLOWED_ARTICLE_HOST}"))
        and bool(parsed.path)
    )
