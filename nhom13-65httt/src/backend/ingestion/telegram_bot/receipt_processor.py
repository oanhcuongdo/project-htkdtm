import logging
import time
from typing import Any

from etl_pipeline.pipeline_runner import ETLPipelineRunner
from ingestion.models import RawTransactionDTO

from .ocr_engine import ReceiptOCREngine
from .receipt_repository import ReceiptStagingRepository
from .receipt_result_builder import build_receipt_result

logger = logging.getLogger(__name__)
ETL_RETRY_DELAYS_SECONDS = (1, 2)


class TelegramReceiptProcessor:
    """Điều phối OCR, lưu staging và nạp giao dịch mới từ Telegram vào ETL."""

    def __init__(
        self,
        user_id: int,
        ocr_engine: ReceiptOCREngine,
        etl_runner: ETLPipelineRunner,
    ):
        self.user_id = user_id
        self.ocr_engine = ocr_engine
        self.etl_runner = etl_runner

    def handle_image(self, file_id: str, chat_id: int, local_image_path: str) -> dict[str, Any]:
        ocr_text, transaction = self.ocr_engine.process_image(local_image_path, chat_id=chat_id)
        if transaction:
            transaction.user_id = self.user_id

        inserted = ReceiptStagingRepository.save_ocr_result(
            file_id=file_id,
            chat_id=chat_id,
            ocr_text=ocr_text,
            transaction=transaction,
        )
        if not transaction:
            if not inserted:
                return {
                    "status": "duplicate",
                    "message": "Ảnh này đã được tiếp nhận trước đó; không nạp lại giao dịch.",
                }
            return {
                "status": "failed",
                "message": "Không nhận diện được số tiền hoặc ngày giao dịch hợp lệ từ ảnh biên lai.",
            }

        claimed, staged_time = ReceiptStagingRepository.claim_for_etl(file_id)
        if not claimed:
            return {
                "status": "duplicate",
                "message": "Ảnh này đang được xử lý hoặc đã được nạp trước đó; không nạp lại giao dịch.",
            }
        if staged_time:
            transaction.transaction_time = staged_time

        transaction_status = transaction.raw_metadata.get("transaction_status", "UNKNOWN")
        if transaction_status == "FAILED":
            ReceiptStagingRepository.update_etl_status(file_id, "RECEIPT_FAILED")
            return build_receipt_result(
                transaction,
                {
                    "status": "receipt_failed",
                    "message": "Ảnh thể hiện giao dịch thất bại; không nạp giao dịch này vào PostgreSQL.",
                },
            )

        summary = self._run_etl_with_retry(file_id, transaction)
        return build_receipt_result(transaction, summary)

    def _run_etl_with_retry(
        self,
        file_id: str,
        transaction: RawTransactionDTO,
    ) -> dict[str, Any]:
        max_attempts = len(ETL_RETRY_DELAYS_SECONDS) + 1
        for attempt in range(1, max_attempts + 1):
            try:
                summary = self._run_etl(transaction)
            except Exception:
                if attempt == max_attempts:
                    ReceiptStagingRepository.update_etl_status(file_id, "FAILED")
                    raise
                delay = ETL_RETRY_DELAYS_SECONDS[attempt - 1]
                logger.exception(
                    "ETL attempt %d/%d failed for Telegram file %s; retrying in %d seconds.",
                    attempt,
                    max_attempts,
                    file_id,
                    delay,
                )
                time.sleep(delay)
                continue

            if not self._has_etl_failure(summary):
                ReceiptStagingRepository.update_etl_status(file_id, "PROCESSED")
                return summary

            if attempt == max_attempts:
                ReceiptStagingRepository.update_etl_status(file_id, "FAILED")
                return summary

            delay = ETL_RETRY_DELAYS_SECONDS[attempt - 1]
            logger.warning(
                "ETL attempt %d/%d reported failure for Telegram file %s; retrying in %d seconds.",
                attempt,
                max_attempts,
                file_id,
                delay,
            )
            time.sleep(delay)

        raise RuntimeError("ETL retry loop ended without a result.")

    @staticmethod
    def _has_etl_failure(summary: dict[str, Any]) -> bool:
        return bool(summary["failed"]) or not bool(
            summary["inserted"] or summary["deduplicated"]
        )

    def _run_etl(self, transaction: RawTransactionDTO) -> dict[str, Any]:
        return self.etl_runner.run(
            [transaction],
            pipeline_name=f"Ingestion_Telegram_U{self.user_id}",
            user_id=self.user_id,
        )
