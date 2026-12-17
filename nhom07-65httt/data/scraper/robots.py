"""robots.txt handling that follows RFC 9309 (wildcards ``*`` and ``$``, longest match wins).

``urllib.robotparser`` treats ``*`` literally, so a rule such as ``Disallow: /*?``
would silently allow every URL with a query string. This module implements the
matching rules itself and can be fed a saved snapshot for offline audits.
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


@dataclass
class RobotsGroup:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[bool, str]] = field(default_factory=list)  # (allow, pattern)
    crawl_delay: float | None = None


def parse_robots(text: str) -> tuple[list[RobotsGroup], list[str]]:
    """Parse robots.txt into user-agent groups and sitemap URLs."""
    groups: list[RobotsGroup] = []
    sitemaps: list[str] = []
    current: RobotsGroup | None = None
    last_was_agent = False
    for raw_line in (text or "").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.casefold()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = RobotsGroup()
                groups.append(current)
            current.agents.append(value.casefold())
            last_was_agent = True
            continue
        last_was_agent = False
        if key == "sitemap":
            sitemaps.append(value)
        elif current is not None and key in {"allow", "disallow"}:
            if value:  # an empty Disallow means "allow everything"
                current.rules.append((key == "allow", value))
        elif current is not None and key == "crawl-delay":
            try:
                current.crawl_delay = float(value)
            except ValueError:
                pass
    return groups, sitemaps


def _pattern_regex(pattern: str):
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = ".*".join(re.escape(part) for part in body.split("*"))
    return re.compile(regex + ("$" if anchored else ""))


def _product_token(user_agent: str) -> str:
    return re.split(r"[/\s]", (user_agent or "").strip(), maxsplit=1)[0].casefold() or "*"


def select_group(groups: list[RobotsGroup], user_agent: str) -> RobotsGroup | None:
    token = _product_token(user_agent)
    specific = [group for group in groups if token in group.agents]
    if specific:
        merged = RobotsGroup(agents=[token])
        for group in specific:
            merged.rules.extend(group.rules)
            merged.crawl_delay = merged.crawl_delay or group.crawl_delay
        return merged
    wildcard = [group for group in groups if "*" in group.agents]
    if not wildcard:
        return None
    merged = RobotsGroup(agents=["*"])
    for group in wildcard:
        merged.rules.extend(group.rules)
        merged.crawl_delay = merged.crawl_delay or group.crawl_delay
    return merged


def evaluate(group: RobotsGroup | None, url: str) -> tuple[bool, str | None]:
    """Return (allowed, matching rule). Longest pattern wins; Allow wins a tie."""
    if group is None:
        return True, None
    parts = urlsplit(url)
    target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best: tuple[int, bool, str] | None = None
    for allow, pattern in group.rules:
        if _pattern_regex(pattern).match(target):
            candidate = (len(pattern), allow, pattern)
            if best is None or candidate[0] > best[0] or (candidate[0] == best[0] and allow and not best[1]):
                best = candidate
    if best is None:
        return True, None
    return best[1], f"{'Allow' if best[1] else 'Disallow'}: {best[2]}"


class RobotsGuard:
    def __init__(self, start_url: str, user_agent: str, enabled: bool = True):
        self.enabled = enabled
        self.user_agent = user_agent
        parts = urlsplit(start_url)
        self.url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        self.loaded = False
        self.group: RobotsGroup | None = None
        self.sitemaps: list[str] = []
        self.crawl_delay: float | None = None

    def load_text(self, content: str):
        groups, self.sitemaps = parse_robots(content)
        self.group = select_group(groups, self.user_agent)
        self.crawl_delay = self.group.crawl_delay if self.group else None
        self.loaded = True

    def load(self):
        if not self.enabled:
            return
        try:
            request = Request(self.url, headers={"User-Agent": self.user_agent, "Accept": "text/plain,*/*;q=0.8"})
            with urlopen(request, timeout=15) as response:
                content = response.read().decode("utf-8", errors="replace")
            self.load_text(content)
        except Exception:
            self.loaded = False

    def allowed(self, url: str) -> bool:
        if not self.enabled:
            return True
        if not self.loaded:
            self.load()
        if not self.loaded:
            return False  # fail closed when robots.txt cannot be read
        return evaluate(self.group, url)[0]
