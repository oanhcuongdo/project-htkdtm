"""Resolve a bounded, read-only selection from a CF-012 question."""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from unicodedata import normalize


class SelectionError(ValueError):
    """The question needs more detail or asks for an unsupported selection."""


_SOURCES = {
    "ico": r"\bico\b|international coffee organization",
    "vietcombank": r"\b(?:vietcombank|vcb)\b",
    "frankfurter": r"\bfrankfurter\b",
    "giacaphe": r"\bgiacaphe(?:\.com)?\b",
}
_SERIES = {
    "robustas": r"\brobustas?\b",
    "colombian-milds": r"\bcolombian[ -]milds\b",
    "other-milds": r"\bother[ -]milds\b",
    "brazilian-naturals": r"\bbrazilian[ -]naturals\b",
    "i-cip": r"\bi[ -]cip\b|composite indicator|chi bao tong hop",
}
_RATES = {
    "cash_buy": r"\b(?:cash buy|cash buying|buy(?:ing)? cash|mua tien mat)\b",
    "transfer_buy": r"\b(?:transfer buy|transfer buying|buy(?:ing)? transfer|mua chuyen khoan|chuyen khoan)\b",
    "sell": r"\b(?:sell|selling|ban|gia ban)\b",
    "reference": r"\b(?:reference|tham chieu)\b",
}
_CURRENCIES = frozenset("AUD CAD CHF CNY DKK EUR GBP HKD INR JPY KRW KWD MYR NOK RUB SAR SEK SGD THB USD".split())
_CURRENCY_ALIASES = {
    "USD": r"\b(?:us dollars?|do la my|do my)\b",
    "EUR": r"\b(?:euros?|dong euro)\b",
    "JPY": r"\b(?:japanese yen|yen nhat)\b",
    "GBP": r"\b(?:british pounds?|pounds? sterling|bang anh)\b",
    "CNY": r"\b(?:chinese yuan|renminbi|nhan dan te)\b",
    "KRW": r"\b(?:korean won|won han quoc)\b",
}
_OTHER_SOURCES = r"\b(?:ecb|reuters|bloomberg|bidv|techcombank|vietinbank|acb|ice|vietnamese central bank)\b|ngan hang nha nuoc"


@dataclass(frozen=True)
class Selection:
    source: str | None = None
    series: str | None = None
    price_type: str | None = None
    currencies: tuple[str, ...] = ()
    rate_type: str | None = None
    start: date | None = None
    end: date | None = None


def _normalized(question):
    return "".join(char for char in normalize("NFD", question.casefold()) if not "\u0300" <= char <= "\u036f").replace("đ", "d")


def _single(text, patterns):
    matches = [key for key, pattern in patterns.items() if re.search(pattern, text)]
    if len(matches) > 1:
        raise SelectionError("ambiguous_selector")
    return next(iter(matches), None)


def _period(text, today):
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)
    relative = _single(text, {
        "yesterday": r"\b(?:yesterday|hom qua)\b",
        "today": r"\b(?:today|hom nay)\b",
        "last_month": r"\b(?:last month|previous month|thang truoc)\b",
        "this_month": r"\b(?:this month|thang nay)\b",
    })
    if len(dates) > 1 or (dates and relative) or re.search(
        r"\b(?:as of|before|after|since|until|between|ke tu|den ngay|truoc ngay|sau ngay)\s+\d", text,
    ):
        raise SelectionError("unsupported_period")
    if dates:
        try:
            day = date.fromisoformat(dates[0])
        except ValueError as exc:
            raise SelectionError("unsupported_period") from exc
        if day > today:
            raise SelectionError("unsupported_period")
        return day, day
    if relative in ("yesterday", "today"):
        day = today - timedelta(days=relative == "yesterday")
        return day, day
    if relative == "last_month":
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    if relative == "this_month":
        return today.replace(day=1), today
    if re.search(
        r"\b(?:historical|history|lich su|week|weeks|month|months|year|years|quarter|quarters|tuan|thang|quy|ago)\b"
        r"|\bnam (?:nay|truoc|\d)|\b\d{4}(?:-\d{2})?\b|\b\d{1,2}[/.-]\d{1,2}\b"
        r"|\b(?:january|february|march|april|june|july|august|september|october|november|december)\b"
        r"|\b(?:on|ngay|as of|before|after|truoc ngay|sau ngay)\s+\d"
        r"|\b(?:in|on|\d{1,2}) may\b|\b(?:hom kia|chu nhat|thu [2-7]|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        text,
    ):
        raise SelectionError("unsupported_period")
    return None, None


def select_question(group, question, today):
    text = _normalized(question)
    # The news fixture is deliberately independent of external source data.
    if group == "market_news":
        return Selection()
    if re.search(_OTHER_SOURCES, text):
        raise SelectionError("unsupported_source")
    source = _single(text, _SOURCES)
    start, end = _period(text, today)
    if start is not None and group in {"market_movements", "data_freshness"}:
        raise SelectionError("unsupported_period")

    if group == "exchange_rates" or (group == "data_freshness" and source != "ico"):
        pairs = re.findall(r"\b([a-z]{3})\s*[/–-]\s*([a-z]{3})\b", text)
        if any(base.upper() not in _CURRENCIES or quote != "vnd" for base, quote in pairs):
            raise SelectionError("unsupported_currency_pair")
        currency_codes = set(re.findall(r"\b[A-Z]{3}\b", text.upper())) & _CURRENCIES
        currency_codes.update(code for code, pattern in _CURRENCY_ALIASES.items() if re.search(pattern, text))
        currencies = tuple(sorted(currency_codes))
        explicit_codes = set(re.findall(r"\b[A-Z]{3}\b", question))
        if explicit_codes - _CURRENCIES - {"VND", "VCB", "ICO", "API", "ICT", "UTC"}:
            raise SelectionError("unsupported_currency_pair")
        rate = _single(text, _RATES)
        if not rate and re.search(r"\b(?:buy|buying|mua)\b", text):
            raise SelectionError("ambiguous_rate_type")
        if group == "exchange_rates" or currencies or rate or re.search(r"\b(?:exchange rates?|ty gia|ti gia)\b", text):
            if source not in (None, "vietcombank", "frankfurter"):
                raise SelectionError("unsupported_source")
            if source is None and rate == "reference":
                resolved_source = "frankfurter"
            elif source is None and rate in ("cash_buy", "transfer_buy", "sell"):
                resolved_source = "vietcombank"
            else:
                resolved_source = source
            return Selection(resolved_source, currencies=currencies, rate_type=rate, start=start, end=end)

    series = _single(text, _SERIES)
    arabica = bool(re.search(r"\barabicas?\b", text))
    price_type = _single(text, {
        "indicator": r"\b(?:indicator|chi bao)\b",
        "domestic": r"\b(?:domestic|noi dia)\b",
        "futures_republished": r"\b(?:futures?|ky han)\b",
    })
    if arabica and series in ("robustas", "i-cip"):
        raise SelectionError("ambiguous_selector")
    if group == "data_freshness" and not (series or arabica or price_type):
        return Selection(source)
    if re.search(r"\b(?:london|new york|dak lak|dak nong|gia lai|lam dong|binh phuoc)\b", text):
        raise SelectionError("ambiguous_coffee_series")
    if price_type == "domestic" and source in (None, "giacaphe") and not (series or arabica):
        if re.search(r"\b(?:national average|binh quan viet nam|trung binh viet nam)\b", text):
            return Selection("giacaphe", "vietnam-national-average", "domestic", start=start, end=end)
        raise SelectionError("ambiguous_coffee_series")
    if source not in (None, "ico"):
        raise SelectionError("unsupported_source")
    if price_type not in (None, "indicator"):
        raise SelectionError("unsupported_price_type")
    if re.search(r"\b(?:vnd\s*/\s*kg|usd\s*/\s*(?:tonne|ton|tan))\b", text):
        raise SelectionError("unsupported_price_type")
    if arabica and series is None:
        raise SelectionError("ambiguous_coffee_series")
    return Selection("ico", series or "robustas", "indicator", start=start, end=end)
