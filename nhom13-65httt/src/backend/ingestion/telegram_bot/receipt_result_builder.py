from typing import Any

from ingestion.models import RawTransactionDTO


def _build_extracted_data(transaction: RawTransactionDTO) -> dict[str, Any]:
    metadata = transaction.raw_metadata
    return {
        "amount": abs(transaction.amount),
        "date": (
            None
            if metadata.get("transaction_date_inferred", False)
            else transaction.transaction_time.strftime("%Y-%m-%d")
        ),
        "time": (
            None
            if metadata.get("transaction_clock_inferred", False)
            else transaction.transaction_time.strftime("%H:%M:%S")
        ),
        "transaction_status": metadata.get("transaction_status", "UNKNOWN"),
        "merchant": transaction.counterparty_name,
        "description": transaction.raw_description,
        "reference_code": transaction.reference_code,
        "sender_account_number": transaction.sender_account_number,
        "receiver_account_number": transaction.receiver_account_number,
        "unassigned_account_number": transaction.unassigned_account_number,
        "sender_bank_name": transaction.sender_bank_name,
        "receiver_bank_name": transaction.receiver_bank_name,
        "unassigned_bank_name": transaction.unassigned_bank_name,
        "transaction_type": transaction.transaction_type,
        "transaction_message": transaction.transaction_message,
        "field_statuses": metadata.get("receipt_field_statuses", {}),
    }


def _build_receipt_failed_result(
    extracted: dict[str, Any],
    summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "receipt_failed",
        "message": summary["message"],
        "extracted": extracted,
    }


def _build_etl_failed_result(
    extracted: dict[str, Any],
    summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "failed",
        "message": "Đã đọc ảnh nhưng không thể nạp giao dịch vào PostgreSQL.",
        "extracted": extracted,
        "etl_summary": summary,
    }


def _build_duplicate_result(
    extracted: dict[str, Any],
    summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "duplicate",
        "message": "Giao dịch đã tồn tại; hệ thống đã ghi nhận là trùng và không nạp lại.",
        "extracted": extracted,
        "etl_summary": summary,
    }


def _build_success_result(
    extracted: dict[str, Any],
    summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "success",
        "extracted": extracted,
        "etl_summary": summary,
    }


def build_receipt_result(
    transaction: RawTransactionDTO,
    summary: dict[str, Any],
) -> dict[str, Any]:
    extracted = _build_extracted_data(transaction)
    if summary["status"] == "receipt_failed":
        return _build_receipt_failed_result(extracted, summary)
    if summary["failed"]:
        return _build_etl_failed_result(extracted, summary)
    if summary["inserted"] == 0 and summary["deduplicated"] > 0:
        return _build_duplicate_result(extracted, summary)
    return _build_success_result(extracted, summary)
