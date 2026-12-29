from unittest.mock import AsyncMock

import auth_telethon
import pytest


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch):
    for key in ("TELETHON_API_ID", "TELETHON_API_HASH", "TELETHON_SESSION_NAME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(auth_telethon, "load_dotenv", lambda: None)


async def test_auth_reads_environment(monkeypatch, mocker, capsys):
    api_hash = "a" * 32
    monkeypatch.setenv("TELETHON_API_ID", "12345")
    monkeypatch.setenv("TELETHON_API_HASH", api_hash)
    monkeypatch.setenv("TELETHON_SESSION_NAME", "test_userbot")
    factory = mocker.patch.object(auth_telethon, "TelegramClient")
    client = factory.return_value
    client.start = AsyncMock()
    client.get_me = AsyncMock(return_value=mocker.Mock(first_name="Test", username="test"))
    client.disconnect = AsyncMock()

    await auth_telethon.main()

    factory.assert_called_once_with("test_userbot", 12345, api_hash)
    client.start.assert_awaited_once()
    client.get_me.assert_awaited_once()
    client.disconnect.assert_awaited_once()
    assert "test_userbot.session" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("api_id", "api_hash", "expected"),
    [
        (None, None, "TELETHON_API_ID"),
        ("0", None, "TELETHON_API_ID"),
        ("invalid", None, "TELETHON_API_ID"),
        ("12345", None, "TELETHON_API_HASH"),
        ("12345", "invalid", "TELETHON_API_HASH"),
    ],
)
async def test_auth_rejects_missing_or_invalid_credentials(monkeypatch, mocker, api_id, api_hash, expected):
    if api_id is not None:
        monkeypatch.setenv("TELETHON_API_ID", api_id)
    if api_hash is not None:
        monkeypatch.setenv("TELETHON_API_HASH", api_hash)
    factory = mocker.patch.object(auth_telethon, "TelegramClient")

    with pytest.raises(SystemExit, match=expected):
        await auth_telethon.main()

    factory.assert_not_called()
