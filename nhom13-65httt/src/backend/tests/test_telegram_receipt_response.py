from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from ingestion.models import RawTransactionDTO
from ingestion.telegram_bot.bot import FinanceTelegramBot
from ingestion.telegram_bot import receipt_processor
from ingestion.telegram_bot.receipt_processor import TelegramReceiptProcessor
from ingestion.telegram_bot.receipt_repository import ReceiptStagingRepository
from ingestion.telegram_bot.receipt_result_builder import build_receipt_result
from ingestion.telegram_bot import receipt_repository


def _transaction(status: str) -> RawTransactionDTO:
    return RawTransactionDTO(
        bank_name="CASH",
        transaction_time=datetime(2026, 11, 23, 9, 15, tzinfo=timezone(timedelta(hours=7))),
        amount=-55000,
        direction="EXPENSE",
        raw_description="Highlands Coffee Phin Sua Da",
        source_type="TELEGRAM",
        raw_metadata={"transaction_status": status},
    )


def test_failed_receipt_is_not_sent_to_etl(monkeypatch):
    class OCREngine:
        def process_image(self, image_path, chat_id):
            return "Trạng thái: Thất bại", _transaction("FAILED")

    class ETLRunner:
        def run(self, *args, **kwargs):
            raise AssertionError("Failed receipt must not be loaded into ETL.")

    monkeypatch.setattr(ReceiptStagingRepository, "save_ocr_result", lambda **kwargs: True)
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "claim_for_etl",
        lambda _file_id: (True, _transaction("FAILED").transaction_time),
    )
    updated_statuses = []
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "update_etl_status",
        lambda _file_id, status: updated_statuses.append(status),
    )
    result = TelegramReceiptProcessor(1, OCREngine(), ETLRunner()).handle_image(
        "file-id", 123, "receipt.jpg"
    )

    assert result["status"] == "receipt_failed"
    assert result["extracted"]["date"] == "2026-11-23"
    assert result["extracted"]["time"] == "09:15:00"
    assert updated_statuses == ["RECEIPT_FAILED"]


def test_etl_retries_failures_automatically_without_changing_staged_time(monkeypatch):
    staged_time = datetime(2026, 11, 22, 18, 30, tzinfo=timezone.utc)
    retry_delays = []

    class OCREngine:
        def process_image(self, image_path, chat_id):
            return "recognized receipt", _transaction("SUCCESS")

    class ETLRunner:
        def __init__(self):
            self.transaction_times = []

        def run(self, transactions, **kwargs):
            self.transaction_times.append(transactions[0].transaction_time)
            if len(self.transaction_times) == 1:
                return {
                    "status": "failed",
                    "failed": 1,
                    "inserted": 0,
                    "deduplicated": 0,
                }
            if len(self.transaction_times) == 2:
                raise RuntimeError("temporary ETL failure")
            return {
                "status": "success",
                "failed": 0,
                "inserted": 1,
                "deduplicated": 0,
            }

    monkeypatch.setattr(receipt_processor.time, "sleep", retry_delays.append)
    updated_statuses = []
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "save_ocr_result",
        lambda **kwargs: True,
    )
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "claim_for_etl",
        lambda _file_id: (True, staged_time),
    )
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "update_etl_status",
        lambda _file_id, status: updated_statuses.append(status),
    )
    runner = ETLRunner()
    processor = TelegramReceiptProcessor(1, OCREngine(), runner)

    result = processor.handle_image("file-id", 123, "receipt.jpg")

    assert result["status"] == "success"
    assert runner.transaction_times == [staged_time, staged_time, staged_time]
    assert retry_delays == [1, 2]
    assert updated_statuses == ["PROCESSED"]


def test_etl_stays_failed_after_automatic_retry_limit(monkeypatch):
    retry_delays = []
    runner_calls = []
    updated_statuses = []

    class OCREngine:
        def process_image(self, image_path, chat_id):
            return "recognized receipt", _transaction("SUCCESS")

    class ETLRunner:
        def run(self, *args, **kwargs):
            runner_calls.append(True)
            return {
                "status": "failed",
                "failed": 1,
                "inserted": 0,
                "deduplicated": 0,
            }

    monkeypatch.setattr(receipt_processor.time, "sleep", retry_delays.append)
    monkeypatch.setattr(ReceiptStagingRepository, "save_ocr_result", lambda **kwargs: True)
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "claim_for_etl",
        lambda _file_id: (True, _transaction("SUCCESS").transaction_time),
    )
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "update_etl_status",
        lambda _file_id, status: updated_statuses.append(status),
    )
    processor = TelegramReceiptProcessor(1, OCREngine(), ETLRunner())

    result = processor.handle_image("file-id", 123, "receipt.jpg")

    assert result["status"] == "failed"
    assert len(runner_calls) == 3
    assert retry_delays == [1, 2]
    assert updated_statuses == ["FAILED"]


def test_processed_receipt_cannot_be_claimed_again(monkeypatch):
    staged_time = _transaction("SUCCESS").transaction_time
    runner_calls = []

    class OCREngine:
        def process_image(self, image_path, chat_id):
            return "recognized receipt", _transaction("SUCCESS")

    class ETLRunner:
        def run(self, *args, **kwargs):
            runner_calls.append(True)
            return {
                "status": "success",
                "failed": 0,
                "inserted": 1,
                "deduplicated": 0,
            }

    save_results = iter((True, False))
    claim_results = iter(((True, staged_time), (False, None)))
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "save_ocr_result",
        lambda **kwargs: next(save_results),
    )
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "claim_for_etl",
        lambda _file_id: next(claim_results),
    )
    monkeypatch.setattr(
        ReceiptStagingRepository,
        "update_etl_status",
        lambda *_args: None,
    )
    processor = TelegramReceiptProcessor(1, OCREngine(), ETLRunner())

    processor.handle_image("file-id", 123, "receipt.jpg")
    duplicate_result = processor.handle_image("file-id", 123, "receipt.jpg")

    assert duplicate_result["status"] == "duplicate"
    assert runner_calls == [True]


def test_success_response_shows_image_date_time_and_payment_status():
    response = FinanceTelegramBot.format_receipt_response(
        {
            "status": "success",
            "extracted": {
                "amount": 55000,
                "date": "2026-11-23",
                "time": "09:15:00",
                "transaction_status": "SUCCESS",
                "field_statuses": {
                    "reference_code": "RECOGNIZED",
                    "sender_account_number": "RECOGNIZED",
                    "transaction_message": "RECOGNIZED",
                },
                "reference_code": "TX-123",
                "sender_account_number": "0123456789",
                "receiver_account_number": "9876543210",
                "sender_bank_name": "Vietcombank",
                "receiver_bank_name": "Techcombank",
                "transaction_type": "Chuyển tiền",
                "transaction_message": "Thanh toán tiền nhà",
            },
        },
        message_id=42,
    )

    assert "tin nhắn #42" in response
    assert "Trạng thái trên ảnh: Thành công" in response
    assert "Ngày: 2026-11-23" in response
    assert "Giờ: 09:15:00" in response
    assert "Mã giao dịch: TX-123" in response
    assert "Mã giao dịch: TX-123 (Đã nhận diện)" in response
    assert "Tài khoản người gửi: 0123456789" in response
    assert "Tài khoản người gửi: 0123456789 (Đã nhận diện)" in response
    assert "Tài khoản người nhận: 9876543210" in response
    assert "Ngân hàng gửi: Vietcombank" in response
    assert "Ngân hàng nhận: Techcombank" in response
    assert "Loại giao dịch: Chuyển tiền" in response
    assert "Nội dung/lời nhắn: Thanh toán tiền nhà" in response
    assert "Nội dung/lời nhắn: Thanh toán tiền nhà (Đã nhận diện)" in response
    assert "Thanh toán: Thanh toán:" not in response


def test_receipt_response_labels_missing_details_instead_of_leaving_them_blank():
    response = FinanceTelegramBot.format_receipt_response(
        {
            "status": "success",
            "extracted": {
                "amount": 20000,
                "date": "2026-11-23",
                "time": "09:15:00",
                "transaction_status": "UNKNOWN",
                "field_statuses": {
                    "reference_code": "LABEL_NOT_FOUND",
                    "sender_account_number": "UNCLEAR",
                    "transaction_message": "LABEL_NOT_FOUND",
                },
            },
        },
        message_id=45,
    )

    assert "Mã giao dịch: Chưa rõ" in response
    assert "Đơn vị/cửa hàng: Chưa rõ" in response
    assert "Tài khoản người gửi: Chưa rõ" in response
    assert "Tài khoản người nhận: Chưa rõ" in response
    assert "Ngân hàng gửi: Chưa rõ" in response
    assert "Ngân hàng nhận: Chưa rõ" in response
    assert "Loại giao dịch: Chưa rõ" in response
    assert "Nội dung/lời nhắn: Không có/không nhận diện được" in response
    assert "Mã giao dịch: Chưa rõ (Không thấy nhãn trong văn bản OCR)" in response
    assert "Tài khoản người gửi: Chưa rõ (Có nhãn nhưng chưa đọc rõ giá trị)" in response
    assert "Nội dung/lời nhắn: Không có/không nhận diện được (Không thấy nhãn trong văn bản OCR)" in response


def test_staging_repository_saves_structured_receipt_fields(monkeypatch):
    class Result:
        def first(self):
            return 1

    class Session:
        def execute(self, query, params):
            self.query = str(query)
            self.params = params
            return Result()

    session = Session()

    @contextmanager
    def fake_session():
        yield session

    monkeypatch.setattr(receipt_repository, "get_db_session", fake_session)
    transaction = _transaction("SUCCESS")
    transaction.reference_code = "TX-123"
    transaction.sender_account_number = "0123456789"
    transaction.receiver_account_number = "9876543210"
    transaction.sender_bank_name = "Vietcombank"
    transaction.receiver_bank_name = "Techcombank"
    transaction.transaction_type = "Chuyển tiền"
    transaction.transaction_message = "Thanh toán tiền nhà"
    transaction.raw_metadata["receipt_field_statuses"] = {
        "reference_code": "RECOGNIZED",
    }

    assert ReceiptStagingRepository.save_ocr_result("file-id", 123, "ocr", transaction)
    assert "extracted_sender_account_number" in session.query
    assert "etl_status" in session.query
    assert session.params["etl_status"] == "PENDING"
    assert session.params["reference_code"] == "TX-123"
    assert session.params["sender_account"] == "0123456789"
    assert session.params["receiver_account"] == "9876543210"
    assert session.params["sender_bank"] == "Vietcombank"
    assert session.params["receiver_bank"] == "Techcombank"
    assert session.params["transaction_type"] == "Chuyển tiền"
    assert session.params["transaction_message"] == "Thanh toán tiền nhà"


def test_staging_repository_claims_pending_receipt_and_returns_persisted_time(monkeypatch):
    staged_time = datetime(2026, 11, 22, 18, 30, tzinfo=timezone.utc)

    class Result:
        def first(self):
            return (staged_time,)

    class Session:
        def execute(self, query, params):
            self.query = str(query)
            self.params = params
            return Result()

    session = Session()

    @contextmanager
    def fake_session():
        yield session

    monkeypatch.setattr(receipt_repository, "get_db_session", fake_session)

    claimed, extracted_time = ReceiptStagingRepository.claim_for_etl("file-id")

    assert claimed
    assert extracted_time == staged_time
    assert "etl_status = 'PROCESSING'" in session.query
    assert "INTERVAL '15 minutes'" in session.query
    assert session.params == {"file_id": "file-id"}


def test_staging_repository_only_accepts_terminal_etl_statuses(monkeypatch):
    calls = []

    @contextmanager
    def fake_session():
        class Session:
            def execute(self, query, params):
                calls.append((str(query), params))

                class Result:
                    rowcount = 1

                return Result()

        yield Session()

    monkeypatch.setattr(receipt_repository, "get_db_session", fake_session)

    ReceiptStagingRepository.update_etl_status("file-id", "PROCESSED")
    assert calls[0][1] == {"file_id": "file-id", "etl_status": "PROCESSED"}

    try:
        ReceiptStagingRepository.update_etl_status("file-id", "PENDING")
    except ValueError:
        pass
    else:
        raise AssertionError("Non-terminal status must not be written through update_etl_status.")

    assert len(calls) == 1


def test_processor_passes_extraction_statuses_to_response():
    transaction = _transaction("SUCCESS")
    transaction.raw_metadata["receipt_field_statuses"] = {
        "reference_code": "LABEL_NOT_FOUND",
        "transaction_message": "UNCLEAR",
    }
    result = build_receipt_result(
        transaction,
        {"status": "success", "failed": False, "inserted": 1, "deduplicated": 0},
    )

    assert result["extracted"]["field_statuses"] == {
        "reference_code": "LABEL_NOT_FOUND",
        "transaction_message": "UNCLEAR",
    }


def test_unknown_payment_status_is_not_reported_as_success():
    response = FinanceTelegramBot.format_receipt_response(
        {
            "status": "success",
            "extracted": {
                "amount": 55000,
                "date": "2026-11-23",
                "time": "09:15:00",
                "transaction_status": "UNKNOWN",
                "description": "Highlands Coffee Phin Sua Da",
            },
        },
        message_id=43,
    )

    assert "TRẠNG THÁI CHƯA XÁC ĐỊNH" in response
    assert "Không xác định được từ ảnh" in response


def test_failed_image_response_says_it_was_not_recorded():
    response = FinanceTelegramBot.format_receipt_response(
        {
            "status": "receipt_failed",
            "extracted": {
                "amount": 55000,
                "date": "2026-11-23",
                "time": "09:15:00",
            },
        },
        message_id=44,
    )

    assert "tin nhắn #44" in response
    assert "GIAO DỊCH THẤT BẠI" in response
    assert "Không ghi giao dịch này vào hệ thống." in response


def test_receipt_response_does_not_show_inferred_clock_as_transaction_time():
    transaction = _transaction("SUCCESS")
    transaction.raw_metadata["transaction_clock_inferred"] = True
    result = build_receipt_result(
        transaction,
        {"status": "success", "failed": False, "inserted": 1, "deduplicated": 0},
    )

    response = FinanceTelegramBot.format_receipt_response(result, message_id=46)

    assert result["extracted"]["time"] is None
    assert "Giờ: Chưa nhận diện được từ ảnh" in response
