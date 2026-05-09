import json
import sys
from datetime import datetime
from typing import Optional

import typer
from pyremindkit import Priority, RemindKit

app = typer.Typer(
    help="Apple Reminders CLI. All output is JSON for agent consumption.",
    no_args_is_help=True,
)

calendars_app = typer.Typer(help="Manage reminder lists (calendars).")
app.add_typer(calendars_app, name="calendars")

_remind: Optional[RemindKit] = None


def _client() -> RemindKit:
    global _remind
    if _remind is None:
        _remind = RemindKit()
    return _remind


def _out(data: object) -> None:
    print(json.dumps(data, indent=2, default=str))


def _serialize(r) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "notes": r.notes,
        "due_date": r.due_date.isoformat() if r.due_date else None,
        "completed": r.completed,
        "priority": Priority(r.priority).name if r.priority is not None else "NONE",
        "list_id": r.list_id,
        "url": r.url,
        "flagged": r.flagged,
        "created_date": r.created_date.isoformat() if r.created_date else None,
        "modified_date": r.modified_date.isoformat() if r.modified_date else None,
    }


# ── Calendars ──────────────────────────────────────────────────────────────

@calendars_app.command("list")
def calendars_list():
    """List all reminder lists."""
    result = [
        {"id": c.id, "name": c.name, "is_default": c.is_default, "color": c.color}
        for c in _client().calendars.list()
    ]
    _out(result)


# ── Reminders ─────────────────────────────────────────────────────────────

@app.command("list")
def reminders_list(
    calendar: Optional[str] = typer.Option(None, "--calendar", "-c", help="Filter by calendar name"),
    due_before: Optional[str] = typer.Option(None, "--due-before", help="Only reminders due before this date (ISO 8601)"),
    due_after: Optional[str] = typer.Option(None, "--due-after", help="Only reminders due after this date (ISO 8601)"),
    completed: Optional[bool] = typer.Option(None, "--completed/--pending", help="Filter by completion status"),
):
    """List reminders, optionally filtered."""
    client = _client()
    kwargs: dict = {}

    if due_before:
        kwargs["due_before"] = datetime.fromisoformat(due_before)
    if due_after:
        kwargs["due_after"] = datetime.fromisoformat(due_after)
    if completed is not None:
        kwargs["is_completed"] = completed

    if calendar:
        cal = client.calendars.get(calendar)
        if not cal:
            _out({"error": f"Calendar '{calendar}' not found"})
            raise typer.Exit(1)
        kwargs["calendar_id"] = cal.id

    _out([_serialize(r) for r in client.get_reminders(**kwargs)])


@app.command("create")
def reminders_create(
    title: str = typer.Argument(..., help="Reminder title"),
    due: Optional[str] = typer.Option(None, "--due", "-d", help="Due date/time (ISO 8601)"),
    notes: Optional[str] = typer.Option(None, "--notes", "-n", help="Additional notes"),
    priority: Optional[str] = typer.Option(None, "--priority", "-p", help="none|low|medium|high"),
    calendar: Optional[str] = typer.Option(None, "--calendar", "-c", help="Target calendar name"),
    url: Optional[str] = typer.Option(None, "--url", help="URL to attach"),
    flagged: bool = typer.Option(False, "--flagged", help="Mark as flagged"),
):
    """Create a new reminder."""
    client = _client()
    kwargs: dict = {}

    if due:
        kwargs["due_date"] = datetime.fromisoformat(due)
    if notes:
        kwargs["notes"] = notes
    if url:
        kwargs["url"] = url
    if flagged:
        kwargs["flagged"] = True
    if priority:
        try:
            kwargs["priority"] = Priority[priority.upper()]
        except KeyError:
            _out({"error": f"Invalid priority '{priority}'. Choose: none, low, medium, high"})
            raise typer.Exit(1)
    if calendar:
        cal = client.calendars.get(calendar)
        if not cal:
            _out({"error": f"Calendar '{calendar}' not found"})
            raise typer.Exit(1)
        kwargs["calendar_id"] = cal.id

    reminder = client.create_reminder(title=title, **kwargs)
    _out(_serialize(reminder))


@app.command("complete")
def reminders_complete(
    reminder_id: str = typer.Argument(..., help="Reminder ID"),
):
    """Mark a reminder as completed."""
    reminder = _client().update_reminder(reminder_id, is_completed=True)
    _out(_serialize(reminder))


@app.command("update")
def reminders_update(
    reminder_id: str = typer.Argument(..., help="Reminder ID"),
    title: Optional[str] = typer.Option(None, "--title", "-t"),
    due: Optional[str] = typer.Option(None, "--due", "-d", help="New due date (ISO 8601)"),
    notes: Optional[str] = typer.Option(None, "--notes", "-n"),
    priority: Optional[str] = typer.Option(None, "--priority", "-p", help="none|low|medium|high"),
    url: Optional[str] = typer.Option(None, "--url"),
):
    """Update fields on an existing reminder."""
    kwargs: dict = {}
    if title:
        kwargs["title"] = title
    if due:
        kwargs["due_date"] = datetime.fromisoformat(due)
    if notes:
        kwargs["notes"] = notes
    if url:
        kwargs["url"] = url
    if priority:
        try:
            kwargs["priority"] = Priority[priority.upper()]
        except KeyError:
            _out({"error": f"Invalid priority '{priority}'. Choose: none, low, medium, high"})
            raise typer.Exit(1)

    reminder = _client().update_reminder(reminder_id, **kwargs)
    _out(_serialize(reminder))


@app.command("delete")
def reminders_delete(
    reminder_id: str = typer.Argument(..., help="Reminder ID"),
):
    """Delete a reminder by ID."""
    _client().delete_reminder(reminder_id)
    _out({"deleted": reminder_id})


@app.command("search")
def reminders_search(
    query: str = typer.Argument(..., help="Text to search in title and notes"),
):
    """Search reminders by title or notes content."""
    _out([_serialize(r) for r in _client().search_reminders(query)])


if __name__ == "__main__":
    app()
