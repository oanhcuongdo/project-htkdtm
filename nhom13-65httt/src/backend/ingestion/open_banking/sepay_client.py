"""
SePay Open Banking API Client & Webhook Parser.
Hỗ trợ đồng bộ biến động số dư ngân hàng Việt Nam (MB Bank, Techcombank, Vietcombank,
ACB, VPBank, BIDV, VietinBank, TPBank, Sacombank, OCB, VIB, MSB...) thông qua:
  1. REST API Pull (Bearer Token từ SePay API Access — hỗ trợ tự động cả API v1 & API v2).
  2. Real-time Webhook Push (`Authorization: Apikey <secret>`).
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

from ingestion.models import RawTransactionDTO

VN_TZ = timezone(timedelta(hours=7))

SEPAY_V1_BASE = "https://my.sepay.vn/userapi"
SEPAY_V2_BASE = "https://userapi.sepay.vn/v2"

BANK_ALIASES: List[Tuple[Tuple[str, ...], str]] = [
    (("mbbank", "mb bank", "mb", "quan doi", "military"), "MBBank"),
    (("vietcombank", "vcb", "ngoai thuong"), "VCB"),
    (("techcombank", "tcb", "ky thuong"), "Techcombank"),
    (("acb", "a chau", "asia commercial"), "ACB"),
    (("vpbank", "vpb", "viet nam thinh vuong"), "VPBank"),
    (("bidv", "dau tu va phat trien"), "BIDV"),
    (("vietinbank", "ctg", "icb", "cong thuong"), "VietinBank"),
    (("tpbank", "tpb", "tien phong"), "TPBank"),
    (("sacombank", "stb", "sai gon thuong tin"), "Sacombank"),
    (("agribank", "nong nghiep"), "Agribank"),
    (("vib", "quoc te"), "VIB"),
    (("msb", "hang hai"), "MSB"),
    (("ocb", "phuong dong"), "OCB"),
    (("hdbank", "phat trien tp"), "HDBank"),
    (("shb", "sai gon ha noi"), "SHB"),
    (("lpbank", "lienviet", "loc phat"), "LPBank"),
    (("seabank", "dong nam a"), "SeABank"),
    (("eximbank", "eib", "xuat nhap khau"), "Eximbank"),
    (("shinhan",), "ShinhanBank"),
    (("kienlongbank", "klb"), "KienlongBank"),
    (("cake",), "CAKE"),
    (("timo",), "Timo"),
    (("momo",), "MoMo"),
    (("zalopay",), "ZaloPay"),
]


class SePayAPIError(Exception):
    """Lỗi khi gọi SePay Open Banking API."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def canonicalize_bank_name(raw_name: Optional[str]) -> str:
    """Chuẩn hóa tên ngân hàng từ SePay khớp 100% với dim_account trong Data Warehouse."""
    if not raw_name or not str(raw_name).strip():
        return "Ngân hàng khác"
    cleaned = str(raw_name).strip()
    lowered = cleaned.lower()
    # Loại bỏ dấu cơ bản để đối khớp linh hoạt
    simplified = (
        lowered.replace("á", "a")
        .replace("à", "a")
        .replace("ả", "a")
        .replace("ã", "a")
        .replace("ạ", "a")
        .replace("â", "a")
        .replace("ấ", "a")
        .replace("ầ", "a")
        .replace("ă", "a")
        .replace("đ", "d")
        .replace("ê", "e")
        .replace("ô", "o")
        .replace("ơ", "o")
        .replace("ư", "u")
    )
    for keywords, canonical in BANK_ALIASES:
        for kw in keywords:
            if kw == simplified or (len(kw) >= 3 and kw in simplified):
                return canonical
    return cleaned


def mask_account_number(raw_account: Optional[str]) -> Optional[str]:
    """Ẩn số tài khoản ngân hàng thành định dạng chuẩn ****1234 (PII protection)."""
    if not raw_account:
        return None
    digits = re.sub(r"\D+", "", str(raw_account))
    if len(digits) >= 4:
        return f"****{digits[-4:]}"
    cleaned = str(raw_account).strip()
    return cleaned if cleaned else None


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    raw = str(val).strip().replace(",", "")
    if not raw or raw in ("-", "—", "null", "None"):
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def parse_sepay_datetime(raw_dt: Any) -> datetime:
    """Chuyển đổi thời gian giao dịch SePay sang datetime có múi giờ Việt Nam (+07:00)."""
    if isinstance(raw_dt, datetime):
        return raw_dt if raw_dt.tzinfo else raw_dt.replace(tzinfo=VN_TZ)
    if not raw_dt:
        return datetime.now(VN_TZ)

    text_val = str(raw_dt).strip()
    # Hỗ trợ ISO-8601 (kể cả hậu tố Z)
    iso_candidate = text_val.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso_candidate)
        return dt.astimezone(VN_TZ) if dt.tzinfo else dt.replace(tzinfo=VN_TZ)
    except ValueError:
        pass

    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(text_val, fmt).replace(tzinfo=VN_TZ)
        except ValueError:
            continue

    return datetime.now(VN_TZ)


def _extract_counterparty_from_content(content: str) -> Optional[str]:
    """Trích xuất gợi ý đối tác chuyển khoản từ nội dung ngân hàng nếu có."""
    if not content:
        return None
    # Các mẫu phổ biến của MB / VCB / TCB / NAPAS: "NGUYEN VAN A chuyen tien..." hoặc "CT DEN:123456 NGUYEN VAN A"
    m = re.search(r"(?:MBCT\s+|IBFT\s+|NAPAS\s+)?([A-Z]{2,}(?:\s+[A-Z]{2,}){1,4})\s+(?:chuyen|ck|thanh toan|tra|gui)", content)
    if m:
        candidate = m.group(1).strip()
        if len(candidate) >= 5:
            return candidate
    return None


def parse_sepay_record(item: Dict[str, Any], user_id: int = 1) -> Optional[RawTransactionDTO]:
    """
    Chuyển đổi 1 bản ghi JSON giao dịch từ SePay REST API (v1 hoặc v2) hoặc Webhook
    sang `RawTransactionDTO` chuẩn của hệ thống ETL.
    """
    if not isinstance(item, dict):
        return None

    # 1. Xác định số tiền và chiều giao dịch (hỗ trợ cả v1/v2 amount_in/amount_out & webhook transferType/transferAmount)
    amount_in = _to_float(item.get("amount_in"))
    amount_out = _to_float(item.get("amount_out"))
    transfer_amount = _to_float(item.get("transferAmount") or item.get("transfer_amount") or item.get("amount"))
    transfer_type = str(item.get("transferType") or item.get("transfer_type") or "").strip().lower()

    amount: Optional[float] = None
    direction: str = "EXPENSE"

    if amount_in is not None and amount_in > 0:
        amount = abs(amount_in)
        direction = "INCOME"
    elif amount_out is not None and amount_out > 0:
        amount = -abs(amount_out)
        direction = "EXPENSE"
    elif transfer_amount is not None and transfer_amount != 0:
        if transfer_type in ("in", "credit", "income", "deposit"):
            amount = abs(transfer_amount)
            direction = "INCOME"
        elif transfer_type in ("out", "debit", "expense", "withdraw"):
            amount = -abs(transfer_amount)
            direction = "EXPENSE"
        else:
            direction = "INCOME" if transfer_amount > 0 else "EXPENSE"
            amount = float(transfer_amount)

    if amount is None or amount == 0:
        return None

    # 2. Ngân hàng & Số tài khoản (ẩn danh hóa ****xxxx)
    raw_bank = (
        item.get("bank_brand_name")
        or item.get("gateway")
        or item.get("bank_short_name")
        or item.get("bank_name")
        or (item.get("bank_account", {}) or {}).get("bank_short_name")
        or (item.get("bank_account", {}) or {}).get("bank_name")
    )
    bank_name = canonicalize_bank_name(raw_bank)

    raw_acc = (
        item.get("account_number")
        or item.get("accountNumber")
        or (item.get("bank_account", {}) or {}).get("account_number")
    )
    account_mask = mask_account_number(raw_acc)

    # 3. Thời gian, nội dung & mã tham chiếu
    raw_time = (
        item.get("transaction_date")
        or item.get("transactionDate")
        or item.get("created_at")
    )
    tx_time = parse_sepay_datetime(raw_time)

    raw_desc = str(
        item.get("transaction_content")
        or item.get("content")
        or item.get("description")
        or ""
    ).strip()
    if not raw_desc:
        raw_desc = f"Giao dịch Open Banking {bank_name} ({direction})"

    ref_code = str(
        item.get("reference_number")
        or item.get("referenceCode")
        or item.get("code")
        or ""
    ).strip()
    sepay_id = item.get("id")
    if not ref_code and sepay_id is not None:
        ref_code = f"SEPAY-{sepay_id}"

    # 4. Số dư lũy kế (CHỈ ghi nhận nếu SePay trả số dương thực tế; bỏ qua 0 / None / '—' để tránh làm sai số dư thật)
    acc_bal = _to_float(item.get("accumulated"))
    balance_after = round(acc_bal, 2) if (acc_bal is not None and acc_bal > 0) else None

    # 5. Đối tác (nếu có trong payload hoặc nội dung)
    counterparty_name = (
        item.get("counterparty_name")
        or item.get("counter_account_name")
        or _extract_counterparty_from_content(raw_desc)
    )
    counterparty_acc = mask_account_number(
        item.get("counter_account_number") or item.get("subAccount") or item.get("sub_account")
    )
    counterparty_bank = (
        canonicalize_bank_name(item.get("counter_bank_name"))
        if item.get("counter_bank_name")
        else None
    )

    return RawTransactionDTO(
        bank_name=bank_name,
        transaction_time=tx_time,
        amount=round(float(amount), 2),
        direction=direction,
        raw_description=raw_desc,
        source_type="OPEN_BANKING",
        user_id=int(user_id),
        account_number_mask=account_mask,
        counterparty_name=counterparty_name,
        counterparty_account_mask=counterparty_acc,
        counterparty_bank=counterparty_bank,
        reference_code=ref_code or None,
        balance_after=balance_after,
        transaction_type="OPEN_BANKING_SEPAY",
        transaction_message=raw_desc,
        raw_metadata={
            "provider": "sepay",
            "sepay_id": sepay_id,
            "transaction_status": "SUCCESS",
        },
    )


def parse_sepay_webhook(payload: Dict[str, Any], user_id: int = 1) -> Optional[RawTransactionDTO]:
    """Chuyển đổi JSON payload Webhook thời gian thực của SePay sang `RawTransactionDTO`."""
    return parse_sepay_record(payload, user_id=user_id)


class SePayOpenBankingClient:
    """
    Client gọi SePay Open Banking API bằng Bearer Token của người dùng.
    Tự động tương thích cả API v1 (`my.sepay.vn/userapi`) lẫn API v2 (`userapi.sepay.vn/v2`).
    """

    def __init__(
        self,
        api_token: str,
        timeout: int = 15,
        session: Optional[requests.Session] = None,
    ):
        token = (api_token or "").strip()
        # Hỗ trợ trường hợp user lỡ dán kèm tiền tố "Bearer "
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        if not token:
            raise SePayAPIError("Thiếu SePay API Token. Vui lòng nhập và lưu API Token trước khi đồng bộ.", 400)
        self.api_token = token
        self.timeout = timeout
        self.session = session or requests.Session()

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _extract_error_message(self, resp: requests.Response) -> str:
        try:
            data = resp.json()
            if isinstance(data, dict):
                return str(data.get("message") or data.get("error") or data.get("messages") or resp.text[:200])
        except Exception:
            pass
        return resp.text[:200] or f"HTTP {resp.status_code}"

    def fetch_bank_accounts(self) -> List[Dict[str, Any]]:
        """Lấy danh sách tài khoản ngân hàng đã liên kết trên SePay (trả về số TK đã ẩn danh)."""
        endpoints = [
            ("v1", f"{SEPAY_V1_BASE}/bankaccounts/list", "bankaccounts"),
            ("v2", f"{SEPAY_V2_BASE}/bank-accounts", "data"),
        ]
        for _, url, key in endpoints:
            try:
                resp = self.session.get(url, headers=self._headers(), timeout=self.timeout)
                if resp.status_code == 200:
                    payload = resp.json()
                    items = payload.get(key) if isinstance(payload, dict) else []
                    if not isinstance(items, list):
                        continue
                    accounts = []
                    for acc in items:
                        if not isinstance(acc, dict):
                            continue
                        raw_bank = acc.get("bank_short_name") or acc.get("bank_brand_name") or acc.get("bank_name")
                        acc_bal = _to_float(acc.get("accumulated"))
                        accounts.append(
                            {
                                "id": acc.get("id"),
                                "bank_name": canonicalize_bank_name(raw_bank),
                                "account_number_mask": mask_account_number(acc.get("account_number")) or "N/A",
                                "account_holder_name": acc.get("account_holder_name") or "",
                                "accumulated": round(acc_bal, 2) if (acc_bal is not None and acc_bal > 0) else None,
                                "active": str(acc.get("active", "1")) in ("1", "true", "True"),
                            }
                        )
                    return accounts
            except Exception:
                continue
        return []

    def fetch_transactions(
        self,
        user_id: int = 1,
        limit: int = 50,
        account_number: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Gọi SePay API để lấy danh sách giao dịch gần nhất và chuẩn hóa thành `RawTransactionDTO`.
        Tự động thử API v1 (`my.sepay.vn/userapi/transactions/list`) trước (chuẩn API Access),
        nếu token thuộc hệ API v2 sẽ tự chuyển sang `userapi.sepay.vn/v2/transactions`.
        """
        safe_limit = max(1, min(int(limit), 200))
        clean_acc = re.sub(r"\s+", "", account_number or "")

        v1_params: Dict[str, Any] = {"limit": safe_limit}
        if clean_acc:
            v1_params["account_number"] = clean_acc
        if date_from:
            v1_params["transaction_date_min"] = date_from
        if date_to:
            v1_params["transaction_date_max"] = date_to

        v2_params: Dict[str, Any] = {"per_page": safe_limit, "page": 1}
        if date_from:
            v2_params["transaction_date_from"] = date_from
        if date_to:
            v2_params["transaction_date_to"] = date_to

        attempts = [
            ("v1", f"{SEPAY_V1_BASE}/transactions/list", v1_params, "transactions"),
            ("v2", f"{SEPAY_V2_BASE}/transactions", v2_params, "data"),
        ]

        last_err: Optional[SePayAPIError] = None
        for api_ver, url, params, list_key in attempts:
            try:
                resp = self.session.get(url, headers=self._headers(), params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_err = SePayAPIError(f"Không thể kết nối tới máy chủ SePay ({api_ver}): {exc}", 502)
                continue

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except ValueError as exc:
                    last_err = SePayAPIError(f"Phản hồi SePay ({api_ver}) không phải JSON hợp lệ.", 502)
                    continue

                raw_items = data.get(list_key) if isinstance(data, dict) else None
                if raw_items is None and isinstance(data, dict):
                    raw_items = data.get("transactions") or data.get("data") or []
                if not isinstance(raw_items, list):
                    raw_items = []

                # Lọc thêm theo số tài khoản phía client nếu API v2 không hỗ trợ lọc trực tiếp theo account_number
                if clean_acc and api_ver == "v2":
                    raw_items = [
                        it for it in raw_items
                        if clean_acc in str(it.get("account_number") or it.get("accountNumber") or "")
                    ]

                dtos: List[RawTransactionDTO] = []
                for item in raw_items:
                    dto = parse_sepay_record(item, user_id=user_id)
                    if dto is not None:
                        dtos.append(dto)

                return {
                    "api_version": api_ver,
                    "fetched_count": len(raw_items),
                    "parsed_count": len(dtos),
                    "dtos": dtos,
                }

            err_msg = self._extract_error_message(resp)
            if resp.status_code in (401, 403):
                last_err = SePayAPIError(
                    f"SePay từ chối xác thực API Token (HTTP {resp.status_code}): {err_msg}. "
                    "Hãy kiểm tra lại token đã sao chép từ mục Cấu hình Công ty -> API Access.",
                    401,
                )
            elif resp.status_code == 429:
                raise SePayAPIError(
                    "SePay giới hạn tốc độ gọi API (HTTP 429). Vui lòng đợi 5-10 giây rồi thử lại.",
                    429,
                )
            else:
                last_err = SePayAPIError(f"SePay API ({api_ver}) trả về lỗi HTTP {resp.status_code}: {err_msg}", resp.status_code)

        raise last_err or SePayAPIError("Không thể đồng bộ dữ liệu từ SePay API.", 502)
