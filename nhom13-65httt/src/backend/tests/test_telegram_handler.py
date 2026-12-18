import asyncio
from pathlib import Path
from types import SimpleNamespace

from ingestion.telegram_bot import telegram_handlers


def _update(chat_id, telegram_file):
    replies = []

    async def reply_text(message):
        replies.append(message)

    message = SimpleNamespace(
        photo=[telegram_file],
        document=None,
        message_id=42,
        reply_text=reply_text,
    )
    return (
        SimpleNamespace(
            effective_chat=SimpleNamespace(id=chat_id),
            effective_user=SimpleNamespace(id=123),
            effective_message=message,
        ),
        replies,
    )


def test_photo_handler_checks_downloaded_size_when_metadata_is_missing(monkeypatch):
    monkeypatch.setattr(telegram_handlers, "MAX_RECEIPT_IMAGE_BYTES", 4)
    downloaded_paths = []
    processed = []

    async def download_file(_telegram_file, image_path):
        downloaded_paths.append(image_path)
        Path(image_path).write_bytes(b"12345")

    monkeypatch.setattr(telegram_handlers, "_download_telegram_file", download_file)
    telegram_file = SimpleNamespace(file_id="file-id", file_size=None)
    update, replies = _update(123, telegram_file)
    handler = telegram_handlers.create_photo_handler(
        123,
        123,
        lambda *args: processed.append(args),
        lambda *_args: "processed",
    )

    asyncio.run(handler(update, None))

    assert processed == []
    assert replies == ["Ảnh quá lớn; vui lòng gửi ảnh nhỏ hơn 10 MB."]
    assert len(downloaded_paths) == 1
    assert not Path(downloaded_paths[0]).exists()


def test_photo_handler_rejects_oversized_file_from_telegram_metadata(monkeypatch):
    monkeypatch.setattr(telegram_handlers, "MAX_RECEIPT_IMAGE_BYTES", 4)
    downloads = []
    telegram_file = SimpleNamespace(file_id="file-id", file_size=5)

    async def download_file(*_args):
        downloads.append(True)

    monkeypatch.setattr(telegram_handlers, "_download_telegram_file", download_file)
    update, replies = _update(123, telegram_file)
    handler = telegram_handlers.create_photo_handler(
        123,
        123,
        lambda *_args: None,
        lambda *_args: "processed",
    )

    asyncio.run(handler(update, None))

    assert downloads == []
    assert replies == ["Ảnh quá lớn; vui lòng gửi ảnh nhỏ hơn 10 MB."]


def test_photo_handler_ignores_other_users_in_allowed_group(monkeypatch):
    downloaded = []
    telegram_file = SimpleNamespace(file_id="file-id", file_size=3)
    update, replies = _update(-123, telegram_file)
    update.effective_user = SimpleNamespace(id=456)

    async def download_file(*_args):
        downloaded.append(True)

    monkeypatch.setattr(telegram_handlers, "_download_telegram_file", download_file)
    handler = telegram_handlers.create_photo_handler(
        -123,
        123,
        lambda *_args: None,
        lambda *_args: "processed",
    )

    asyncio.run(handler(update, None))

    assert downloaded == []
    assert replies == []


def test_start_handler_ignores_other_users_in_allowed_group():
    update, replies = _update(-123, None)
    update.effective_user = SimpleNamespace(id=456)
    handler = telegram_handlers.create_start_handler(-123, 123)

    asyncio.run(handler(update, None))

    assert replies == []
