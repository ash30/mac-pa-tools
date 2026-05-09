# mac-pa-tools

Monorepo of macOS agent tools. Each tool is a standalone Python CLI under `tools/` that outputs JSON, making every command directly parseable by an agent.

## Repo structure

```
flake.nix               — Nix build + devShell for all tools
pyproject.toml          — uv workspace root (members = tools/*)
tools/
  reminders/            — Apple Reminders CLI (pyremindkit + PyObjC)
  messages/             — iMessage CLI (sqlite3 reads, osascript sends)
```

## Development

```bash
nix develop             # enter shell with uv + python312
uv sync                 # install all tool deps into .venv
```

## Building

```bash
nix build               # builds result/bin/{reminders,messages}
nix build .#reminders   # build only reminders
nix build .#messages    # build only messages
```

---

## Tools

### `reminders` — Apple Reminders

Source: `tools/reminders/src/reminders_tool/cli.py`
Backed by: `pyremindkit` (PyObjC/EventKit bridge, macOS only)

| Command | What it does |
|---|---|
| `reminders calendars list` | List all reminder lists with id, name, color |
| `reminders list` | List reminders (newest first) |
| `reminders list -c NAME` | Filter by calendar name |
| `reminders list --due-before DATE` | Due before ISO date |
| `reminders list --due-after DATE` | Due after ISO date |
| `reminders list --completed` / `--pending` | Filter by completion status |
| `reminders create TITLE` | Create a reminder |
| `reminders create TITLE --due DATE --priority high --calendar NAME --notes TEXT --url URL --flagged` | Create with full options |
| `reminders complete ID` | Mark a reminder completed |
| `reminders update ID --title TEXT --due DATE --notes TEXT --priority LEVEL --url URL` | Update fields |
| `reminders delete ID` | Delete a reminder |
| `reminders search QUERY` | Search by title or notes text |

Priority values: `none`, `low`, `medium`, `high`

Reminder JSON fields: `id`, `title`, `notes`, `due_date`, `completed`, `priority`, `list_id`, `url`, `flagged`, `created_date`, `modified_date`

---

### `messages` — iMessage

Source: `tools/messages/src/messages_tool/cli.py`
Reading: queries `~/Library/Messages/chat.db` via `sqlite3` (read-only)
Sending: drives Messages.app via `osascript`

| Command | What it does |
|---|---|
| `messages chats` | List recent conversations with last message preview |
| `messages chats -n 50` | Return up to 50 chats |
| `messages list` | List messages (newest first, default 50) |
| `messages list -c +15551234567` | Filter by contact phone or email |
| `messages list --since 2026-05-01` | Messages after date |
| `messages list --until 2026-05-09` | Messages before date |
| `messages list --sent` / `--received` | Filter direction |
| `messages list -n 100` | Return up to N messages |
| `messages send RECIPIENT "text"` | Send iMessage to phone/email |
| `messages send-bulk "text" --to A --to B` | Send to multiple recipients |

Message JSON fields: `id`, `text`, `date` (UTC ISO 8601), `sent` (bool), `contact`, `chat_name`, `chat_identifier`

Chat JSON fields: `id`, `chat_identifier`, `display_name`, `service`, `last_date`, `last_message`

**Permission required for `list` and `chats`:** Full Disk Access for your terminal app — System Settings → Privacy & Security → Full Disk Access.
`send` and `send-bulk` require no special permissions.

---

## Adding a new tool

1. Create `tools/<name>/pyproject.toml` with entry point `<name> = "<name>_tool.cli:app"`
2. Add source under `tools/<name>/src/<name>_tool/cli.py` — use `typer`, output JSON via `print(json.dumps(...))`
3. Add a `<name>-tool` derivation to `flake.nix` and include it in `all-tools`
4. Run `uv sync` to update `uv.lock`
