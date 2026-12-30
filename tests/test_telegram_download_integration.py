from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.core.config import get_settings
from app.services.telegram_download import download_telegram_file


@pytest.mark.asyncio
async def test_download_uses_http_when_local_api_configured(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("TELEGRAM_API_BASE_URL", "http://telegram-bot-api:8081")

    bot = MagicMock()
    bot.token = "999:TEST"
    bot.get_file = AsyncMock(
        return_value=MagicMock(
            file_path="/var/lib/telegram-bot-api/999/documents/file_0.mp4",
            file_size=1024,
        )
    )
    bot.download = AsyncMock(side_effect=AssertionError("must not read filesystem"))

    destination = tmp_path / "in.mp4"
    chunks = [b"mp4data"]

    class FakeStream:
        def __init__(self, response: httpx.Response) -> None:
            self._response = response

        async def __aenter__(self) -> httpx.Response:
            return self._response

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, method: str, url: str) -> FakeStream:
            assert method == "GET"
            assert "/file/bot999:TEST/var/lib/" in url
            request = httpx.Request("GET", url)

            async def aiter_bytes(chunk_size: int = 0) -> object:
                for c in chunks:
                    yield c

            response = httpx.Response(200, request=request)
            response.aiter_bytes = aiter_bytes  # type: ignore[method-assign]
            return FakeStream(response)

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    await download_telegram_file(bot, "file_id_1", destination)
    assert destination.read_bytes() == b"mp4data"
    bot.download.assert_not_called()