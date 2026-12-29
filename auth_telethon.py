"""One-time Telethon auth script. Creates session file interactively."""

import asyncio
import os
import re

from dotenv import load_dotenv
from telethon import TelegramClient


async def main():
    load_dotenv()
    try:
        api_id = int(os.getenv("TELETHON_API_ID", ""))
    except ValueError:
        api_id = 0
    if api_id <= 0:
        raise SystemExit("Set TELETHON_API_ID to a positive integer from https://my.telegram.org.")

    api_hash = os.getenv("TELETHON_API_HASH", "")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
        raise SystemExit("Set TELETHON_API_HASH to the 32-character hexadecimal hash from https://my.telegram.org.")

    session_name = os.getenv("TELETHON_SESSION_NAME") or "moderator_userbot"
    client = TelegramClient(session_name, api_id, api_hash)
    try:
        await client.start()
        me = await client.get_me()
        print(f"\nАвторизация успешна! Аккаунт: {me.first_name} (@{me.username})")
        print(f"Файл сессии создан: {session_name}.session")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
