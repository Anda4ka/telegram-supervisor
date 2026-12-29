# Changelog

Release notes moved here from the README. Newest first.

## Moderation and review hardening

- **Escalation race condition fixed** — admin resolution and timeout handling now use atomic guarded updates, so only one path can finalize an escalation
- **Review/publish workflow hardened** — safer approve/reject/publish flow with better slot reservation, publish failure handling, and scheduled-post rejection behavior
- **Source toggle fixed** — assistant source on/off actions now target source IDs instead of URL prefixes
- **Moderation prompt sanitization improved** — reported messages and recent context are sanitized before entering LLM prompts
- **/report and /spam throttling added** — duplicate reports are deduplicated and repeated spam-report abuse is rate-limited
- **Type-check and callback safety cleanup** — several Optional/callback/Telethon typing edges were fixed
- **CI and local setup tightened** — pinned `uv sync` flow for Python 3.12, Alembic smoke verification in CI, and safer cleanup behavior
- **Integration tests behave correctly without Docker** — Docker-backed PostgreSQL tests are now skipped cleanly when no Docker daemon is available instead of failing during setup
