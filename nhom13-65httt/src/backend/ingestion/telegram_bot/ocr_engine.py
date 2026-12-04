from datetime import datetime
from typing import Optional, Tuple

from PIL import Image, ImageOps
import pytesseract

from ingestion.models import RawTransactionDTO

from .receipt_text_parser import AMOUNT_PATTERN, VN_TZ, ReceiptTextParser


class ReceiptOCREngine:
    """Trích xuất số tiền, ngày giao dịch và đơn vị bán hàng từ ảnh chụp hóa đơn / biên lai."""

    KNOWN_MERCHANTS = ReceiptTextParser.KNOWN_MERCHANTS

    def __init__(self):
        self.text_parser = ReceiptTextParser()

    def extract_text_from_image(self, image_path: str) -> str:
        """Tiền xử lý ảnh (grayscale, tăng tương phản) và chạy Tesseract OCR tiếng Việt."""
        with Image.open(image_path) as img:
            gray = ImageOps.grayscale(img)
            enhanced = ImageOps.autocontrast(gray)
            return pytesseract.image_to_string(enhanced, lang="vie+eng").strip()

    @staticmethod
    def _parse_amount(raw_amount: str) -> Optional[float]:
        return ReceiptTextParser._parse_amount(raw_amount)

    @staticmethod
    def _parse_transaction_time(ocr_text: str) -> Tuple[Optional[datetime], bool]:
        return ReceiptTextParser._parse_transaction_time(ocr_text)

    def parse_receipt_text(self, ocr_text: str, chat_id: int = 0) -> Optional[RawTransactionDTO]:
        return self.text_parser.parse_receipt_text(ocr_text, chat_id=chat_id)

    def process_image(self, image_path: str, chat_id: int = 0) -> Tuple[str, Optional[RawTransactionDTO]]:
        ocr_text = self.extract_text_from_image(image_path)
        dto = self.parse_receipt_text(ocr_text, chat_id=chat_id)
        return ocr_text, dto
