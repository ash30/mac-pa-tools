import json
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import typer

app = typer.Typer(
    help="iMessage CLI. All output is JSON for agent consumption.",
    no_args_is_help=True,
)

# Mac Absolute Time epoch = Unix epoch + this many seconds
_MAC_EPOCH = 978307200

DB_PATH = Path.home() / "Library" / "Messages" / "chat.db"


def _mac_to_dt(mac_ts: int) -> datetime:
    """Convert Mac Absolute Time (ns on modern macOS, s on older) to UTC datetime."""
    unix = (mac_ts / 1e9 if mac_ts > 1_000_000_000_000 else mac_ts) + _MAC_EPOCH
    return datetime.fromtimestamp(unix, tz=timezone.utc)


def _dt_to_mac_ns(dt: datetime) -> int:
    """Convert a datetime to Mac Absolute Time nanoseconds."""
    return int((dt.timestamp() - _MAC_EPOCH) * 1e9)


def _out(data: object) -> None:
    print(json.dumps(data, indent=2, default=str))


def _connect() -> sqlite3.Connection:
    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.OperationalError as exc:
        _out({
            "error": str(exc),
            "hint": "Grant Full Disk Access to your terminal in System Settings → Privacy & Security.",
        })
        raise typer.Exit(1)


# ── List ───────────────────────────────────────────────────────────────────

@app.command("list")
def messages_list(
    contact: Optional[str] = typer.Option(None, "--contact", "-c",
        help="Filter by phone number or email (exact match on handle.id)"),
    since: Optional[str] = typer.Option(None, "--since",
        help="Only messages after this date (ISO 8601, e.g. 2026-05-01)"),
    until: Optional[str] = typer.Option(None, "--until",
        help="Only messages before this date (ISO 8601)"),
    limit: int = typer.Option(50, "--limit", "-n",
        help="Max messages to return (default 50)"),
    sent: Optional[bool] = typer.Option(None, "--sent/--received",
        help="Restrict to sent or received messages"),
):
    """List iMessages, newest first."""
    conn = _connect()
    where: list[str] = ["m.text IS NOT NULL", "LENGTH(TRIM(m.text)) > 0", "m.item_type = 0"]
    params: list = []

    if contact:
        where.append("h.id = ?")
        params.append(contact)
    if since:
        where.append("m.date >= ?")
        params.append(_dt_to_mac_ns(datetime.fromisoformat(since).replace(tzinfo=timezone.utc)))
    if until:
        where.append("m.date <= ?")
        params.append(_dt_to_mac_ns(datetime.fromisoformat(until).replace(tzinfo=timezone.utc)))
    if sent is True:
        where.append("m.is_from_me = 1")
    elif sent is False:
        where.append("m.is_from_me = 0")

    sql = f"""
        SELECT
            m.ROWID          AS id,
            m.text           AS text,
            m.date           AS mac_date,
            m.is_from_me     AS sent,
            h.id             AS contact,
            c.display_name   AS chat_name,
            c.chat_identifier
        FROM message m
        LEFT JOIN handle h             ON m.handle_id    = h.ROWID
        LEFT JOIN chat_message_join cmj ON m.ROWID        = cmj.message_id
        LEFT JOIN chat c               ON cmj.chat_id    = c.ROWID
        WHERE {' AND '.join(where)}
        ORDER BY m.date DESC
        LIMIT ?
    """
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    _out([
        {
            "id": r["id"],
            "text": r["text"],
            "date": _mac_to_dt(r["mac_date"]).isoformat(),
            "sent": bool(r["sent"]),
            "contact": r["contact"],
            "chat_name": r["chat_name"],
            "chat_identifier": r["chat_identifier"],
        }
        for r in rows
    ])


# ── Chats ──────────────────────────────────────────────────────────────────

@app.command("chats")
def messages_chats(
    limit: int = typer.Option(20, "--limit", "-n", help="Max chats to return"),
):
    """List recent chats with their last message."""
    conn = _connect()
    sql = """
        SELECT
            c.ROWID           AS id,
            c.chat_identifier,
            c.display_name,
            c.service_name    AS service,
            MAX(m.date)       AS last_mac_date,
            (
                SELECT text FROM message
                WHERE ROWID = (
                    SELECT message_id FROM chat_message_join
                    WHERE chat_id = c.ROWID
                    ORDER BY message_id DESC LIMIT 1
                )
            )                 AS last_message
        FROM chat c
        JOIN chat_message_join cmj ON c.ROWID   = cmj.chat_id
        JOIN message m             ON cmj.message_id = m.ROWID
        GROUP BY c.ROWID
        ORDER BY last_mac_date DESC
        LIMIT ?
    """
    rows = conn.execute(sql, [limit]).fetchall()
    _out([
        {
            "id": r["id"],
            "chat_identifier": r["chat_identifier"],
            "display_name": r["display_name"],
            "service": r["service"],
            "last_date": _mac_to_dt(r["last_mac_date"]).isoformat() if r["last_mac_date"] else None,
            "last_message": r["last_message"],
        }
        for r in rows
    ])


# ── Send ───────────────────────────────────────────────────────────────────

_SEND_SCRIPT = """\
on run argv
    set phoneNumber to item 1 of argv
    set messageText to item 2 of argv
    tell application "Messages"
        if not running then
            launch
            delay 1
        end if
        set targetService to first service whose service type = iMessage
        set targetBuddy to buddy phoneNumber of targetService
        try
            send messageText to targetBuddy
            return "ok"
        on error errMsg
            return "error: " & errMsg
        end try
    end tell
end run
"""


def _osascript_send(recipient: str, message: str) -> str:
    result = subprocess.run(
        ["osascript", "-e", _SEND_SCRIPT, recipient, message],
        capture_output=True, text=True,
    )
    return (result.stdout.strip() or result.stderr.strip())


@app.command("send")
def messages_send(
    recipient: str = typer.Argument(..., help="Phone number (+15551234567) or email"),
    message: str = typer.Argument(..., help="Message text"),
):
    """Send an iMessage to a single recipient via osascript."""
    outcome = _osascript_send(recipient, message)
    if outcome.startswith("error"):
        _out({"sent": False, "recipient": recipient, "error": outcome})
        raise typer.Exit(1)
    _out({"sent": True, "recipient": recipient, "message": message})


@app.command("send-bulk")
def messages_send_bulk(
    message: str = typer.Argument(..., help="Message text"),
    to: List[str] = typer.Option(..., "--to", "-t",
        help="Recipient phone/email (repeat for multiple: --to A --to B)"),
):
    """Send an iMessage to multiple recipients."""
    successful, failed = [], []
    for recipient in to:
        outcome = _osascript_send(recipient, message)
        (failed if outcome.startswith("error") else successful).append(recipient)
    _out({"successful": successful, "failed": failed})


if __name__ == "__main__":
    app()
