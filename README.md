# mac-pa-tools

A monorepo of AI-generated CLI tools for macOS automation. Each tool is designed for agent use — every command outputs clean JSON so results can be parsed and acted on without screen-scraping.

Built with [Claude Code](https://claude.ai/code). Fork freely, adapt as you like.

> **No warranty is offered.** These tools are provided as-is. Use at your own risk.

---

## Tools

### `reminders` — Apple Reminders

Manage tasks and reminder lists via the native EventKit bridge.

```bash
reminders calendars list
reminders list --calendar Todo --pending
reminders create "Buy milk" --due 2026-05-11 --priority high
reminders complete <id>
reminders update <id> --title "New title"
reminders delete <id>
reminders search "boiler"
```

### `messages` — iMessage

Read conversation history and send messages via the native Messages app.

```bash
messages chats
messages list --contact +15551234567 --since 2026-05-01
messages send "+15551234567" "Hello"
messages send-bulk "Hello everyone" --to +15551234567 --to user@example.com
```

> Reading messages requires **Full Disk Access** for your terminal app (System Settings → Privacy & Security). Sending requires no special permissions.

---

## Requirements

- macOS (Sonoma or later recommended)
- [Nix](https://nixos.org/download) with flakes enabled

## Usage

```bash
# Build all tools
nix build
./result/bin/reminders --help
./result/bin/messages --help

# Or enter a dev shell
nix develop
uv sync
uv run reminders --help
uv run messages --help
```

## Adding a tool

Each tool lives in `tools/<name>/` as a standalone Python package with a `typer` CLI. See `CLAUDE.md` for the full pattern.

---

MIT-like — do what you want, no warranty expressed or implied.
