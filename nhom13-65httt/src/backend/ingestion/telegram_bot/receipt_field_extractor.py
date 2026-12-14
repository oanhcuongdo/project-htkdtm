import re
from typing import Optional, Tuple

from .receipt_text_normalizer import ReceiptTextNormalizer


class ReceiptFieldExtractor(ReceiptTextNormalizer):
    """Trích xuất các trường có nhãn từ văn bản OCR."""

    RECEIPT_FIELD_LABELS = (
        r"Mã\s*(?:giao\s*dịch|GD)|Transaction\s*(?:ID|code)|"
        r"Mã\s*tham\s*chiếu|Reference(?:\s*(?:No\.?|number))?|"
        r"Số\s*tài\s*khoản|Tài\s*khoản|Account(?:\s*(?:number|no\.?))?|"
        r"Tên\s*người\s*nhận|Người\s*nhận|Recipient|Ngân\s*hàng|Bank|"
        r"Loại\s*giao\s*dịch|Transaction\s*type|Type\s*of\s*transaction|"
        r"Nội\s*dung(?:\s*giao\s*dịch)?|Lời\s*nhắn(?:\s*giao\s*dịch)?|"
        r"Message|Description|Details|"
        r"Trạng\s*thái(?:\s*giao\s*dịch)?|Status|"
        r"Tổng\s*tiền|Tổng\s*cộng|Thành\s*tiền|Total|Grand\s*total|"
        r"Số\s*tiền|Amount|Ngày(?:\s*(?:giao\s*dịch|thực\s*hiện))?|Date|Giờ|Time|"
        r"Phí(?:\s*(?:giao\s*dịch|dịch\s*vụ|chuyển\s*tiền))?|Fee|"
        r"Hình\s*thức(?:\s*chuyển)?"
    )
    SENDER_ACCOUNT_LABELS = (
        r"Số\s*tài\s*khoản\s*(?:người\s*gửi|gửi|chuyển)|"
        r"Tài\s*khoản\s*(?:người\s*gửi|gửi|chuyển)|"
        r"From\s*account|Sender\s*account|Từ\s*tài\s*khoản"
    )
    RECEIVER_ACCOUNT_LABELS = (
        r"Số\s*tài\s*khoản\s*(?:người\s*nhận|nhận)|"
        r"Tài\s*khoản\s*(?:người\s*nhận|nhận)|"
        r"To\s*account|Receiver\s*account|Đến\s*tài\s*khoản"
    )
    SENDER_BANK_LABELS = (
        r"Ngân\s*hàng\s*(?:người\s*gửi|gửi|chuyển)|"
        r"From\s*bank|Sender\s*bank|Ngân\s*hàng\s*chuyển"
    )
    RECEIVER_BANK_LABELS = (
        r"Ngân\s*hàng\s*(?:người\s*nhận|nhận)|"
        r"To\s*bank|Receiver\s*bank"
    )

    @classmethod
    def _extract_labeled_value(
        cls,
        normalized_text: str,
        label_pattern: str,
        excluded_label_patterns: Tuple[str, ...] = (),
        include_continuation: bool = False,
    ) -> Optional[str]:
        fold_diacritics = cls._fold_diacritics
        label_re = re.compile(
            rf"^\s*(?:{fold_diacritics(label_pattern)})(?:\s*[:：\-–]\s*|\s+|$)(.*?)\s*$",
            re.IGNORECASE,
        )
        excluded_res = tuple(
            re.compile(
                rf"^\s*(?:{fold_diacritics(pattern)})(?:\s*[:：\-–]|\s|$)",
                re.IGNORECASE,
            )
            for pattern in excluded_label_patterns
        )
        known_label_re = re.compile(
            rf"^\s*(?:{fold_diacritics(cls.RECEIPT_FIELD_LABELS)})(?:\s*[:：\-–]|\s|$)",
            re.IGNORECASE,
        )
        lines = normalized_text.splitlines()

        for index, line in enumerate(lines):
            folded_line = fold_diacritics(line)
            if any(pattern.match(folded_line) for pattern in excluded_res):
                continue
            match = label_re.match(folded_line)
            if not match:
                continue
            value = line[match.start(1):match.end(1)].strip(" \t:：-–")
            if value and not include_continuation:
                return value

            values = [value] if value else []
            for next_line in lines[index + 1:]:
                candidate = next_line.strip()
                if not candidate:
                    continue
                if known_label_re.match(fold_diacritics(candidate)):
                    break
                values.append(candidate)
                if not include_continuation:
                    break
            if values:
                return " ".join(values)
        return None

    @classmethod
    def _has_labeled_field(
        cls,
        normalized_text: str,
        label_pattern: str,
        excluded_label_patterns: Tuple[str, ...] = (),
    ) -> bool:
        label_re = re.compile(
            rf"^\s*(?:{cls._fold_diacritics(label_pattern)})"
            r"(?:\s*[:：\-–]\s*|\s+|$)",
            re.IGNORECASE,
        )
        excluded_res = tuple(
            re.compile(
                rf"^\s*(?:{cls._fold_diacritics(pattern)})"
                r"(?:\s*[:：\-–]|\s|$)",
                re.IGNORECASE,
            )
            for pattern in excluded_label_patterns
        )
        for line in normalized_text.splitlines():
            folded_line = cls._fold_diacritics(line)
            if any(pattern.match(folded_line) for pattern in excluded_res):
                continue
            if label_re.match(folded_line):
                return True
        return False

    @classmethod
    def _field_recognition_status(
        cls,
        normalized_text: str,
        value: Optional[str],
        label_pattern: str,
        excluded_label_patterns: Tuple[str, ...] = (),
    ) -> str:
        if value and value.strip():
            return "RECOGNIZED"
        if cls._has_labeled_field(
            normalized_text, label_pattern, excluded_label_patterns
        ):
            return "UNCLEAR"
        return "LABEL_NOT_FOUND"

    @staticmethod
    def _extract_account_number(value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        match = re.search(r"(?<!\w)[\d*Xx][\d*Xx\s.-]*[\d*Xx](?!\w)", value)
        if not match:
            return None
        return re.sub(r"\s+", "", match.group(0))

    @classmethod
    def _extract_receipt_details(cls, normalized_text: str) -> dict[str, Optional[str]]:
        sender_account = cls._extract_labeled_value(
            normalized_text, cls.SENDER_ACCOUNT_LABELS
        )
        receiver_account = cls._extract_labeled_value(
            normalized_text, cls.RECEIVER_ACCOUNT_LABELS
        )
        sender_bank = cls._extract_labeled_value(normalized_text, cls.SENDER_BANK_LABELS)
        receiver_bank = cls._extract_labeled_value(normalized_text, cls.RECEIVER_BANK_LABELS)

        fields = {
            "reference_code": cls._extract_labeled_value(
                normalized_text,
                r"Mã\s*(?:giao\s*dịch|GD)|Transaction\s*(?:ID|code)|"
                r"Reference(?:\s*(?:No\.?|number))?",
            ),
            "sender_account_number": cls._extract_account_number(sender_account),
            "receiver_account_number": cls._extract_account_number(receiver_account),
            "unassigned_account_number": cls._extract_account_number(
                cls._extract_labeled_value(
                    normalized_text,
                    r"Số\s*tài\s*khoản|Tài\s*khoản|Account(?:\s*(?:number|no\.?))?",
                    (cls.SENDER_ACCOUNT_LABELS, cls.RECEIVER_ACCOUNT_LABELS),
                )
            ),
            "sender_bank_name": sender_bank,
            "receiver_bank_name": receiver_bank,
            "unassigned_bank_name": cls._extract_labeled_value(
                normalized_text,
                r"Ngân\s*hàng|Bank",
                (cls.SENDER_BANK_LABELS, cls.RECEIVER_BANK_LABELS),
            ),
            "transaction_type": cls._extract_labeled_value(
                normalized_text,
                r"Loại\s*giao\s*dịch|Transaction\s*type|Type\s*of\s*transaction",
            ),
            "transaction_message": cls._extract_labeled_value(
                normalized_text,
                r"Nội\s*dung(?:\s*giao\s*dịch)?|Lời\s*nhắn(?:\s*giao\s*dịch)?|"
                r"Message|Description|Details",
                include_continuation=True,
            ),
        }
        return fields

    @classmethod
    def _extract_receipt_field_statuses(
        cls, normalized_text: str, fields: dict[str, Optional[str]]
    ) -> dict[str, str]:
        return {
            "reference_code": cls._field_recognition_status(
                normalized_text,
                fields["reference_code"],
                r"Mã\s*(?:giao\s*dịch|GD)|Transaction\s*(?:ID|code)|"
                r"Reference(?:\s*(?:No\.?|number))?",
            ),
            "sender_account_number": cls._field_recognition_status(
                normalized_text, fields["sender_account_number"], cls.SENDER_ACCOUNT_LABELS
            ),
            "receiver_account_number": cls._field_recognition_status(
                normalized_text, fields["receiver_account_number"], cls.RECEIVER_ACCOUNT_LABELS
            ),
            "unassigned_account_number": cls._field_recognition_status(
                normalized_text,
                fields["unassigned_account_number"],
                r"Số\s*tài\s*khoản|Tài\s*khoản|Account(?:\s*(?:number|no\.?))?",
                (cls.SENDER_ACCOUNT_LABELS, cls.RECEIVER_ACCOUNT_LABELS),
            ),
            "sender_bank_name": cls._field_recognition_status(
                normalized_text, fields["sender_bank_name"], cls.SENDER_BANK_LABELS
            ),
            "receiver_bank_name": cls._field_recognition_status(
                normalized_text, fields["receiver_bank_name"], cls.RECEIVER_BANK_LABELS
            ),
            "unassigned_bank_name": cls._field_recognition_status(
                normalized_text,
                fields["unassigned_bank_name"],
                r"Ngân\s*hàng|Bank",
                (cls.SENDER_BANK_LABELS, cls.RECEIVER_BANK_LABELS),
            ),
            "transaction_type": cls._field_recognition_status(
                normalized_text,
                fields["transaction_type"],
                r"Loại\s*giao\s*dịch|Transaction\s*type|Type\s*of\s*transaction",
            ),
            "transaction_message": cls._field_recognition_status(
                normalized_text,
                fields["transaction_message"],
                r"Nội\s*dung(?:\s*giao\s*dịch)?|Lời\s*nhắn(?:\s*giao\s*dịch)?|"
                r"Message|Description|Details",
            ),
        }
