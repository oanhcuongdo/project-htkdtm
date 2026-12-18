import asyncio

import pytest
from telegram.error import TimedOut

from ingestion.telegram_bot import bot, telegram_file_downloader


class FakeDownloadedFile:
    def __init__(self, fail_downloads=0):
        self.fail_downloads = fail_downloads
        self.download_calls = []

    async def download_to_drive(self, path, **kwargs):
        self.download_calls.append((path, kwargs))
        if self.fail_downloads:
            self.fail_downloads -= 1
            raise TimedOut()


class FakeTelegramFile:
    def __init__(self, downloaded_file):
        self.downloaded_file = downloaded_file
        self.get_file_calls = []

    async def get_file(self, **kwargs):
        self.get_file_calls.append(kwargs)
        return self.downloaded_file


def test_download_telegram_file_retries_timeout(monkeypatch):
    async def no_wait(_delay):
        return None

    downloaded_file = FakeDownloadedFile(fail_downloads=1)
    telegram_file = FakeTelegramFile(downloaded_file)
    monkeypatch.setattr(telegram_file_downloader.asyncio, "sleep", no_wait)

    asyncio.run(bot._download_telegram_file(telegram_file, "/tmp/receipt.jpg"))

    assert len(telegram_file.get_file_calls) == 2
    assert len(downloaded_file.download_calls) == 2
    assert downloaded_file.download_calls[-1][1]["read_timeout"] == 120


def test_download_telegram_file_raises_after_retry_limit(monkeypatch):
    async def no_wait(_delay):
        return None

    downloaded_file = FakeDownloadedFile(fail_downloads=bot.TELEGRAM_FILE_DOWNLOAD_ATTEMPTS)
    telegram_file = FakeTelegramFile(downloaded_file)
    monkeypatch.setattr(telegram_file_downloader.asyncio, "sleep", no_wait)

    with pytest.raises(TimedOut):
        asyncio.run(bot._download_telegram_file(telegram_file, "/tmp/receipt.jpg"))

    assert len(downloaded_file.download_calls) == bot.TELEGRAM_FILE_DOWNLOAD_ATTEMPTS
