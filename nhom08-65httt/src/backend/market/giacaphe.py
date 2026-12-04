"""Parser for Giacaphe.com daily coffee-price pages.

The daily page contains both a Vietnam domestic benchmark and futures values
republished from the London and New York exchanges.  They are deliberately
emitted as different ``PriceType`` values so downstream consumers never have
to infer the market from a series name.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import re
import unicodedata


BASE_URL = "https://giacaphe.com"
LATEST_URL = f"{BASE_URL}/gia-ca-phe-noi-dia/"
ARCHIVE_URL = f"{BASE_URL}/gia-ca-phe-noi-dia-ngay-{{date}}/"
REGIONAL_URLS = {
    "dak-lak": f"{BASE_URL}/gia-ca-phe-dak-lak/",
    "lam-dong": f"{BASE_URL}/gia-ca-phe-lam-dong/",
    "gia-lai": f"{BASE_URL}/gia-ca-phe-gia-lai/",
    "dak-nong": f"{BASE_URL}/gia-ca-phe-dak-nong/",
}

_REGIONS = {
    "dak lak": ("dak-lak", "Đắk Lắk"),
    "dak nong": ("dak-nong", "Đắk Nông"),
    "lam dong": ("lam-dong", "Lâm Đồng"),
    "gia lai": ("gia-lai", "Gia Lai"),
    "kon tum": ("kon-tum", "Kon Tum"),
    "dong nai": ("dong-nai", "Đồng Nai"),
    "binh phuoc": ("binh-phuoc", "Bình Phước"),
}


@dataclass(frozen=True)
class ParsedPrice:
    code: str
    name: str
    commodity: str
    price_type: str
    market: str
    contract_code: str
    currency: str
    unit: str
    effective_date: date
    value: Decimal


@dataclass
class _Table:
    heading: str
    rows: list


class _PageParser(HTMLParser):
    """Small standard-library HTML parser for headings, text, and data tables."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.text_parts = []
        self.tables = []
        self.heading_tag = None
        self.heading_parts = []
        self.current_heading = ""
        self.table = None
        self.row = None
        self.cell_tag = None
        self.cell_parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag in {"h1", "h2", "h3", "h4"}:
            self.heading_tag = tag
            self.heading_parts = []
        elif tag == "table":
            self.table = _Table(heading=self.current_heading, rows=[])
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in {"th", "td"} and self.row is not None:
            self.cell_tag = tag
            self.cell_parts = []
        elif tag in {"br", "p", "div"}:
            self._space()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        if tag == self.cell_tag and self.row is not None:
            self.row.append(_clean(" ".join(self.cell_parts)))
            self.cell_tag = None
            self.cell_parts = []
        elif tag == "tr" and self.table is not None and self.row is not None:
            if any(self.row):
                self.table.rows.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None
        elif tag == self.heading_tag:
            heading = _clean(" ".join(self.heading_parts))
            if heading:
                self.headings.append(heading)
                self.current_heading = heading
            self.heading_tag = None
            self.heading_parts = []
        elif tag in {"br", "p", "div"}:
            self._space()

    def handle_data(self, data):
        if self.skip_depth:
            return
        self.text_parts.append(data)
        if self.heading_tag:
            self.heading_parts.append(data)
        if self.cell_tag:
            self.cell_parts.append(data)

    def _space(self):
        if self.cell_tag:
            self.cell_parts.append(" ")
        if self.heading_tag:
            self.heading_parts.append(" ")
        self.text_parts.append(" ")


def archive_url_for_day(day):
    return ARCHIVE_URL.format(date=day.isoformat())


def parse_daily_page(html, expected_date=None):
    """Return ``(prices, issues)`` from a daily Giacaphe publication page."""
    page = _parse_html(html)
    effective_date = _publication_date(page)
    if expected_date and effective_date != expected_date:
        raise ValueError(
            f"Giacaphe page date {effective_date.isoformat()} does not match "
            f"requested date {expected_date.isoformat()}"
        )

    prices = []
    issues = []
    all_text = _clean(" ".join(page.text_parts))

    average_match = re.search(
        r"\bTrung bình\s+([\d., ]+)\s*(?:đ|₫)\s*/\s*kg\b",
        all_text,
        re.IGNORECASE,
    )
    if average_match:
        value = _parse_number(average_match.group(1))
        if value:
            prices.append(_domestic_price(
                code="vietnam-national-average",
                name="Giá cà phê bình quân Việt Nam",
                market="vietnam_national_average",
                effective_date=effective_date,
                value=value,
            ))
    else:
        issues.append(("Trung bình", "Missing Vietnam domestic average price"))

    for table in page.tables:
        header_index, header = _find_header(table.rows, {"thị trường", "trung bình"})
        if header_index is not None:
            market_index = _column_index(header, ("thị trường", "khu vực", "tỉnh"), 0)
            value_index = _column_index(header, ("trung bình", "giá"), 1)
            for row in table.rows[header_index + 1:]:
                label = row[market_index] if market_index < len(row) else ""
                region = _canonical_region(label)
                if not region:
                    continue
                value = _cell_number(row, value_index)
                if value is None:
                    issues.append((" | ".join(row), f"Missing domestic price for {region[1]}"))
                    continue
                prices.append(_domestic_price(
                    code=f"vietnam-{region[0]}",
                    name=f"Giá cà phê {region[1]}",
                    market=region[0],
                    effective_date=effective_date,
                    value=value,
                ))
            continue

        header_index, header = _find_header(table.rows, {"kỳ hạn", "giá khớp"})
        if header_index is None:
            continue
        futures = _futures_market(table.heading)
        if futures is None:
            issues.append((table.heading[:500], "Unrecognized futures exchange table"))
            continue
        contract_index = _column_index(header, ("kỳ hạn",), 0)
        price_index = _column_index(header, ("giá khớp", "giá"), 1)
        for row in table.rows[header_index + 1:]:
            contract = row[contract_index] if contract_index < len(row) else ""
            contract_match = re.fullmatch(r"\s*(\d{1,2})\s*/\s*(\d{2,4})\s*", contract)
            if not contract_match:
                issues.append((" | ".join(row), "Invalid futures contract month"))
                continue
            month = int(contract_match.group(1))
            if not 1 <= month <= 12:
                issues.append((" | ".join(row), "Invalid futures contract month"))
                continue
            year = int(contract_match.group(2))
            year = year + 2000 if year < 100 else year
            value = _cell_number(row, price_index)
            if value is None:
                issues.append((" | ".join(row), "Missing futures settlement/last price"))
                continue
            code, name, commodity, market, currency, unit = futures
            code = f"{code}-{year:04d}-{month:02d}"
            display_contract = f"{month:02d}/{year % 100:02d}"
            prices.append(ParsedPrice(
                code=code,
                name=f"{name} {display_contract}",
                commodity=commodity,
                price_type="futures_republished",
                market=market,
                contract_code=display_contract,
                currency=currency,
                unit=unit,
                effective_date=effective_date,
                value=value,
            ))

    prices = _deduplicate(prices)
    types = {price.price_type for price in prices}
    if "domestic" not in types:
        raise ValueError("Giacaphe page contains no valid domestic coffee price")
    if "futures_republished" not in types:
        raise ValueError("Giacaphe page contains no valid republished futures prices")
    return prices, issues


def parse_regional_page(html, region_code):
    """Parse the six most recent daily values from a Giacaphe province page."""
    if region_code not in {value[0] for value in _REGIONS.values()}:
        raise ValueError(f"Unsupported Giacaphe region code: {region_code}")
    region_name = next(name for code, name in _REGIONS.values() if code == region_code)
    page = _parse_html(html)
    prices = []
    issues = []
    found_table = False
    for table in page.tables:
        header_index, header = _find_header(table.rows, {"ngày", "giá"})
        if header_index is None:
            continue
        found_table = True
        date_index = _column_index(header, ("ngày",), 0)
        value_index = _column_index(header, ("giá", "trung bình"), 1)
        for row in table.rows[header_index + 1:]:
            day_text = row[date_index] if date_index < len(row) else ""
            value = _cell_number(row, value_index)
            try:
                effective_date = datetime.strptime(day_text.strip(), "%d/%m/%Y").date()
            except ValueError:
                issues.append((" | ".join(row), "Invalid regional price date"))
                continue
            if value is None:
                issues.append((" | ".join(row), f"Missing domestic price for {region_name}"))
                continue
            prices.append(_domestic_price(
                code=f"vietnam-{region_code}",
                name=f"Giá cà phê {region_name}",
                market=region_code,
                effective_date=effective_date,
                value=value,
            ))
    if not found_table:
        raise ValueError(f"Giacaphe page has no daily price table for {region_name}")
    prices = _deduplicate(prices)
    return prices, issues


def _parse_html(html):
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    return parser


def _publication_date(page):
    for heading in page.headings:
        match = re.search(r"(?:ngày\s*)?(\d{1,2}/\d{1,2}/\d{4})", heading, re.IGNORECASE)
        if match:
            return datetime.strptime(match.group(1), "%d/%m/%Y").date()
    text = _clean(" ".join(page.text_parts))
    for pattern in (r"Cập nhật\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", r"Ngày\s+(\d{1,2}/\d{1,2}/\d{4})"):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return datetime.strptime(match.group(1), "%d/%m/%Y").date()
    raise ValueError("Cannot determine the publication date from the Giacaphe page")


def _find_header(rows, required_labels):
    required = {_normalize(label) for label in required_labels}
    for index, row in enumerate(rows):
        values = {_normalize(value) for value in row}
        if required.issubset(values):
            return index, row
    return None, None


def _column_index(header, candidates, default):
    normalized = [_normalize(cell) for cell in header]
    for candidate in candidates:
        candidate = _normalize(candidate)
        for index, cell in enumerate(normalized):
            if candidate == cell or candidate in cell:
                return index
    return default


def _canonical_region(label):
    normalized = _normalize(label)
    for alias, canonical in _REGIONS.items():
        if normalized == alias or alias in normalized:
            return canonical
    return None


def _futures_market(heading):
    text = _normalize(heading)
    if "robusta" in text and "london" in text:
        return ("ice-london-robusta", "Robusta London", "robusta", "ice_london", "USD", "usd_per_tonne")
    if "arabica" in text and "new york" in text:
        return ("ice-new-york-arabica", "Arabica New York", "arabica", "ice_new_york", "USD", "usd_cent_per_lb_futures")
    return None


def _domestic_price(code, name, market, effective_date, value):
    return ParsedPrice(
        code=code,
        name=name,
        commodity="coffee",
        price_type="domestic",
        market=market,
        contract_code="",
        currency="VND",
        unit="vnd_per_kg",
        effective_date=effective_date,
        value=value,
    )


def _cell_number(row, index):
    if index >= len(row):
        return None
    return _parse_number(row[index])


def _parse_number(value):
    match = re.search(r"[-+]?\d[\d.,\s\u00a0]*", _clean(value))
    if not match:
        return None
    number = match.group(0).replace("\u00a0", "").replace(" ", "")
    if "," in number and "." in number:
        number = number.replace(",", "")
    elif "," in number:
        tail = number.rsplit(",", 1)[-1]
        if len(tail) == 3:
            number = number.replace(",", "")
        else:
            number = number.replace(",", ".")
    try:
        parsed = Decimal(number)
    except InvalidOperation:
        return None
    return parsed if parsed > 0 else None


def _deduplicate(prices):
    unique = {}
    for price in prices:
        unique[(price.code, price.effective_date)] = price
    return list(unique.values())


def _normalize(value):
    ascii_text = unicodedata.normalize("NFKD", _clean(value))
    without_marks = "".join(char for char in ascii_text if not unicodedata.combining(char))
    without_marks = without_marks.replace("Đ", "D").replace("đ", "d")
    return re.sub(r"\s+", " ", without_marks.casefold()).strip()


def _clean(value):
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()
