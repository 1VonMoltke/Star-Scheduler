"""CLI dashboard: rich terminal UI for the MARO orchestrator."""

from __future__ import annotations

import time

from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.layout import Layout

from maro.master.monitor import Monitor


def _format_time(ts: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(ts))


def _temp_style(temp: float) -> str:
    if temp >= 95:
        return "bold red"
    if temp >= 85:
        return "yellow"
    if temp >= 70:
        return "bright_yellow"
    return "green"


def _status_display(status: str) -> Text:
    labels = {
        "idle": ("idle", "green"),
        "running": ("running", "cyan"),
        "hot": ("hot⚠", "yellow"),
        "danger": ("DANGER", "bold red"),
    }
    text, style = labels.get(status, (status, "white"))
    return Text(text, style=style)


def build_dashboard(monitor: Monitor) -> Panel:
    """Build the dashboard panel for the current cluster state."""
    workers = monitor.workers
    events = monitor.recent_events(5)
    online = monitor.online_count

    # Header
    header = Text()
    header.append("MARO - Multi-Agent Resource Orchestrator", style="bold white")
    header.append(f"    [{online} workers online]", style="dim")

    # Worker table
    table = Table(show_header=True, header_style="bold", expand=True, box=None)
    table.add_column("Worker", style="bold", width=14)
    table.add_column("Status", width=10)
    table.add_column("CPU", justify="right", width=6)
    table.add_column("Temp", justify="right", width=8)
    table.add_column("Token", justify="right", width=8)
    table.add_column("Current Task", width=24)

    for name in sorted(workers):
        w = workers[name]
        cpu_str = f"{w.cpu_percent:.0f}%"
        temp_str = f"{w.temperature:.0f}°C"
        token_str = f"{w.token_balance:.1f}"
        task_str = w.current_task if w.current_task else "—"

        table.add_row(
            w.name,
            _status_display(w.status),
            Text(cpu_str, style="cyan" if w.cpu_percent > 70 else "white"),
            Text(temp_str, style=_temp_style(w.temperature)),
            Text(token_str, style="green" if w.token_balance > 50 else "red"),
            Text(task_str, style="dim"),
        )

    if not workers:
        table.add_row(Text("No workers connected", style="dim italic"), "", "", "", "", "")

    # Events
    event_lines = []
    if events:
        for ev in reversed(events):
            ts = _format_time(ev.timestamp)
            event_lines.append(f"[dim]{ts}[/dim]  {ev.message}")
    else:
        event_lines.append("[dim]Waiting for events...[/dim]")

    events_text = "\n".join(event_lines)

    # Compose panel
    content = Table.grid(padding=1, expand=True)
    content.add_row(header)
    content.add_row(table)
    content.add_row(Text("Recent Events", style="bold"))
    content.add_row(Text.from_markup(events_text))

    return Panel(
        content,
        style="blue",
        padding=(1, 2),
    )


def run_dashboard(monitor: Monitor, refresh_rate: float = 1.0) -> Live:
    """Create a Live display for the dashboard."""
    console = Console()
    live = Live(
        console=console,
        refresh_per_second=1.0 / refresh_rate,
        transient=False,
    )

    def _update() -> Panel:
        return build_dashboard(monitor)

    # We return the Live object; the caller manages starting/stopping it
    live._renderable = _update()  # type: ignore
    return live
