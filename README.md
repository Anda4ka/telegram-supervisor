<img src="docs/assets/banner.svg" width="100%" alt="telegram-supervisor: Telegram community platform with moderation, an admin assistant and post review. Status: alpha.">

A self-hosted platform for running Telegram communities. It combines rule-based moderation commands, an LLM assistant that admins talk to in plain language, and a pipeline that drafts channel posts and waits for a human to approve them.

> **Alpha.** The core flows run in production, but configuration, database schema and APIs can still change between commits.

<img src="docs/assets/assistant-session.svg" width="100%" alt="Illustrated assistant session: an admin starts the content pipeline and blacklists a spammer, and the assistant lists the tools it called.">

<sub>Illustration of an assistant session with placeholder names and IDs, not a live capture.</sub>

## Three Telegram identities

| Identity | What it does | Needs an LLM |
| :--- | :--- | :---: |
| **Moderator bot** | Runs the mechanical commands: `/mute`, `/unmute`, `/ban`, `/unban`, `/black`, `/blacklist`, `/welcome`, `/report`, `/spam`. Records chat history, applies the global blacklist in every managed chat, and posts drafts to the review group. | No |
| **Assistant bot** | A private chat where super admins manage channels, sources, schedules and moderation in plain language. Built on PydanticAI with 30+ tools, plus `/stats`, `/sources`, `/settings`, `/calendar`, `/setup` and `/healthcheck`. | Yes |
| **Telethon userbot** | A regular Telegram account used for what the Bot API cannot do: reading chat history, search, member lists and native scheduled messages. | No |

Only the moderator bot is required. The assistant, the moderation agent, the content pipeline and the userbot are each switched on with their own flag in `.env`.

## How moderation and post approval work

```mermaid
flowchart LR
    subgraph Moderation
        R["/report or /spam<br/>from a member"] --> ADM["Summary in<br/>admin chat"]
        ADM -->|admin acts by command| ACT
        ADM -->|admin asks the assistant| MA["Moderation agent<br/>history, risk profile,<br/>past admin corrections"]
        MA -->|confident| ACT["mute · ban · delete · warn<br/>blacklist · ignore"]
        MA -->|uncertain| ESC["Escalate to admins"]
        ESC -->|admin decides| ACT
        ESC -->|timeout| DEF["Default action"]
    end

    subgraph Content["Content approval"]
        SRC["RSS · Brave Search<br/>Telegram · Reddit"] --> SCR["Dedup and<br/>relevance screening"]
        SCR --> GEN["Draft post"]
        GEN --> REV{"Review group"}
        REV -->|approve| PUB["Publish to channel"]
        REV -->|schedule| SCH["Scheduled message<br/>via userbot"]
        REV -->|edit| EDIT["Review agent"] --> REV
        REV -->|regenerate| GEN
        REV -->|reject| FB["Stored as feedback"]
    end
```

**Moderation.** `/report` and `/spam` use no LLM: the moderator bot forwards a summary with a link to the message to the admin chat. An admin can act with a command, or a super admin can ask the assistant to analyze the message. The moderation agent then reads the user's moderation history, a cross-chat risk profile and recent admin corrections, then returns one of seven actions. When it is unsure it escalates to admins with buttons. An unanswered escalation falls back to a default action after a timeout (30 minutes and `ignore` unless you change them).

**Content approval.** A [Burr](https://github.com/apache/burr) state machine fetches sources, drops topics already covered (pgvector similarity), scores relevance, drafts a post, and halts. Nothing reaches the channel until an admin approves it in the review group. Past approve and reject decisions are summarized into the next generation prompt.

More detail: [`docs/architecture.md`](docs/architecture.md).

## Quick start with Docker

You need Docker with Compose, a bot token from [@BotFather](https://t.me/BotFather) and your Telegram user ID. An [OpenRouter](https://openrouter.ai) key is optional; without it the AI features stay off.

```bash
git clone https://github.com/Anda4ka/telegram-supervisor.git
cd telegram-supervisor
cp .env.example .env   # set MODERATOR_BOT_TOKEN, ADMIN_SUPER_ADMINS, DB_PASSWORD

# bot + PostgreSQL 17 with pgvector
docker compose -f docker-compose.full.yaml up -d
```

Migrations run on startup. To be walked through the same setup interactively:

```bash
curl -fsSL https://raw.githubusercontent.com/Anda4ka/telegram-supervisor/main/install.sh | bash
```

Then turn features on in `.env` as you need them:

| Flag | Enables | Also requires |
| :--- | :--- | :--- |
| `MODERATION_ENABLED` | Moderation agent and escalations | `OPENROUTER_API_KEY` |
| `ASSISTANT_BOT_ENABLED` | Assistant bot | `ASSISTANT_BOT_TOKEN`, `OPENROUTER_API_KEY` |
| `CHANNEL_ENABLED` | Content pipeline and review | `OPENROUTER_API_KEY`; `BRAVE_API_KEY` for web and image search |
| `TELETHON_ENABLED` | Userbot features | `TELETHON_API_ID`, `TELETHON_API_HASH`, a session file |

<details>
<summary>Local development without Docker for the bot</summary>

```bash
cp .env.example .env                  # set DB_HOST=localhost
docker compose up -d db               # or use your own PostgreSQL 17 + pgvector
uv sync --frozen --dev --python 3.12
uv run alembic upgrade head
uv run -m app.presentation.telegram
```

Helper scripts:

```bash
uv run python auth_telethon.py        # first-time Telethon login
uv run python list_channels.py        # channels and groups the userbot can see
uv run python dump_channel_posts.py   # export channel posts for style analysis
```

`make help` lists the remaining shortcuts.

</details>

## Permissions, data and operator notes

**Who can do what**

- Super admins are the user IDs in `ADMIN_SUPER_ADMINS`. Only they can use the assistant bot and grant or revoke admins with `/admin` and `/unadmin`.
- Admins (super admins plus those added with `/admin`) can run the moderation commands.
- Any member can file a `/report`. Duplicate reports are dropped and each reporter has a short cooldown.
- The moderator bot must be a chat administrator with rights to delete messages and ban or restrict members, and must be able to post in the review group and the target channel.

**What is stored**

- PostgreSQL holds user IDs, usernames and names, the text of messages in managed chats, moderation decisions and escalations with the reported message text, drafted and published posts, source lists, voice profiles and LLM usage costs.
- There is no automatic retention or cleanup job. Data stays until you delete it, so set your own retention policy and tell your community what is logged.
- The `pgdata` volume is the only copy of the database. Back it up.

**What leaves your server**

- With AI features on, messages you ask the assistant to analyze, recent chat context, admin conversations with the assistant and source content are sent to the models you configure through OpenRouter. Reported text is sanitized against prompt injection first, not anonymized.
- Search queries go to Brave Search when `BRAVE_API_KEY` is set.

**Operating it**

- The Telethon session file (`moderator_userbot.session`) gives full access to that Telegram account. Use a dedicated account, keep the file out of git and backups you share, and expect the usual account-risk of userbots.
- Models are set per role in `.env` (`MODERATION_MODEL`, `ASSISTANT_BOT_MODEL`, `CHANNEL_*_MODEL`). Cost per operation is logged to the database; ask the assistant for a cost report.
- URLs returned by an LLM or found in feeds pass DNS-level SSRF checks before they are fetched.
- `/healthcheck` in the assistant reports the state of the database, Bot API, OpenRouter and Telethon. The same checks run at startup, and missing optional services disable their feature instead of stopping the bot.
- Earlier security and architecture reviews are in [`docs/reviews/`](docs/reviews/).

## Tests

```bash
uv run pytest -q              # 600+ unit, integration and e2e tests
uv run ruff check app tests
uv run ty check
```

Unit tests use in-memory SQLite, e2e tests use a fake Telegram Bot API server, and integration tests start PostgreSQL through testcontainers. Without a Docker daemon the integration tests are skipped rather than failed. CI runs the suite and applies the Alembic migrations on every push and pull request.

## Changelog

Release notes are in [`CHANGELOG.md`](CHANGELOG.md).

## License

MIT
