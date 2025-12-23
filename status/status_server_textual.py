"""
Status Server - Multi-project status monitoring (HTTP API polling version)

Polls the workflow API server for workflow status and displays them
in a unified terminal UI using Textual.

Uses the optimized API format:
- GET /workflows/all?updated_since_hours=48 - Full workflow data with display fields and tokens

Usage:
    python status_server_textual.py [--server-url http://localhost:8000]
"""

import time
import json
import os
import sys
import threading
from typing import Dict, Optional, Any, List
from dataclasses import dataclass, field
from datetime import datetime

import requests

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Input, Label
from textual.containers import VerticalScroll
from textual.reactive import reactive


@dataclass
class ProjectState:
    """State for a single project - uses dynamic display fields"""
    workflow_id: str
    project_folder: str
    workflow_name: str

    # Status data
    status: str = "created"
    current_step: Optional[str] = None

    # Dynamic display fields from workflow config
    display_fields: List[Dict[str, str]] = field(default_factory=list)
    layout: List[List[str]] = field(default_factory=list)

    # Token tracking - list of per-call usage
    token_records: List[Dict[str, Any]] = field(default_factory=list)

    # Timestamps
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ProjectWidget(Static):
    """Widget to display a single project"""

    DEFAULT_CSS = """
    ProjectWidget {
        border: solid;
        margin: 1;
        padding: 1;
    }

    ProjectWidget.active {
        border: solid green;
    }

    ProjectWidget.completed {
        border: solid blue;
    }

    ProjectWidget.error {
        border: solid red;
    }
    """

    def __init__(self, project: ProjectState, position: int, **kwargs):
        super().__init__(**kwargs)
        self.project = project
        self.position = position
        self._token_costs = None
        self.update_content()

    def _load_token_costs(self) -> list:
        """Load token cost configuration (cached)"""
        if self._token_costs is not None:
            return self._token_costs

        config_path = os.path.join(os.path.dirname(__file__), 'status_config.json')
        try:
            with open(config_path, 'r') as f:
                self._token_costs = json.load(f).get('token_cost', [])
        except:
            self._token_costs = []
        return self._token_costs

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:
        """Calculate cost for given model and tokens"""
        token_costs = self._load_token_costs()

        for entry in token_costs:
            if entry['model'] == model:
                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                cached_cost_per_token = prompt_cost_per_token * 0.1
                if 'cached' in entry:
                    cached_cost_per_token = entry['cached']['cost'] / entry['cached']['token_count']

                return {
                    'prompt_cost': prompt_tokens * prompt_cost_per_token,
                    'completion_cost': completion_tokens * completion_cost_per_token,
                    'cached_cost': cached_tokens * cached_cost_per_token,
                    'total_cost': (prompt_tokens * prompt_cost_per_token +
                                   completion_tokens * completion_cost_per_token +
                                   cached_tokens * cached_cost_per_token)
                }

        return {'prompt_cost': 0, 'completion_cost': 0, 'cached_cost': 0, 'total_cost': 0}

    @staticmethod
    def _format_elapsed_time(seconds: int) -> str:
        """Format elapsed time as hh:mm:ss"""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def _aggregate_tokens(self) -> Dict[str, Dict[str, int]]:
        """
        Aggregate token records by model.

        Returns:
            {model: {prompt: int, completion: int, cached: int, total: int}}
        """
        by_model = {}
        for record in self.project.token_records:
            model = record.get("model", "unknown")
            if model not in by_model:
                by_model[model] = {"prompt": 0, "completion": 0, "cached": 0, "total": 0}
            by_model[model]["prompt"] += record.get("prompt_tokens", 0)
            by_model[model]["completion"] += record.get("completion_tokens", 0)
            by_model[model]["cached"] += record.get("cached_tokens", 0)
            by_model[model]["total"] += record.get("total_tokens", 0)
        return by_model

    def update_content(self):
        """Update the widget content"""
        project = self.project
        lines = []

        # Status indicator
        status = project.status
        if status in ("created", "processing", "awaiting_input"):
            status_display = "[green]● ACTIVE[/green]"
            self.remove_class("completed", "error")
            self.add_class("active")
        elif status == "completed":
            status_display = "[blue]✓ COMPLETED[/blue]"
            self.remove_class("active", "error")
            self.add_class("completed")
        elif status == "error":
            status_display = "[red]✗ ERROR[/red]"
            self.remove_class("active", "completed")
            self.add_class("error")
        else:
            status_display = f"[yellow]● {status.upper()}[/yellow]"

        lines.append(f"{status_display} | [cyan]ID:[/cyan] {project.workflow_id}")

        # Title
        self.border_title = f"#{self.position} {project.workflow_name} ({project.workflow_id[:8]})"

        # Project info
        lines.append(f"[dim]Folder:[/dim] {project.project_folder}")

        # Dynamic display fields from workflow config
        if project.display_fields and project.layout:
            # Render fields according to layout
            field_map = {f['id']: f for f in project.display_fields}

            for row in project.layout:
                row_parts = []
                for field_id in row:
                    if field_id in field_map:
                        f = field_map[field_id]
                        row_parts.append(f"[cyan]{f['label']}:[/cyan] {f['value']}")
                if row_parts:
                    lines.append(" | ".join(row_parts))
        elif project.display_fields:
            # No layout - just show fields in order
            for f in project.display_fields:
                lines.append(f"[cyan]{f['label']}:[/cyan] {f['value']}")

        # Token display - last request + aggregated totals
        if project.token_records:
            # Last request
            last = project.token_records[-1]
            last_model = last.get("model", "unknown")
            last_cost = self._calculate_cost(
                last_model,
                last.get("prompt_tokens", 0),
                last.get("completion_tokens", 0),
                last.get("cached_tokens", 0)
            )
            lines.append(
                f"[cyan]Last ({last_model}):[/cyan] "
                f"prompt={last.get('prompt_tokens', 0):,} (${last_cost['prompt_cost']:.4f}) | "
                f"completion={last.get('completion_tokens', 0):,} (${last_cost['completion_cost']:.4f}) | "
                f"cached={last.get('cached_tokens', 0):,} (${last_cost['cached_cost']:.4f}) | "
                f"total={last.get('total_tokens', 0):,} (${last_cost['total_cost']:.4f})"
            )

            # Aggregated totals by model
            by_model = self._aggregate_tokens()
            total_cost = 0
            for model, tokens in by_model.items():
                cost = self._calculate_cost(
                    model,
                    tokens["prompt"],
                    tokens["completion"],
                    tokens["cached"]
                )
                total_cost += cost['total_cost']
                lines.append(
                    f"[cyan]Total ({model}):[/cyan] "
                    f"prompt={tokens['prompt']:,} (${cost['prompt_cost']:.4f}) | "
                    f"completion={tokens['completion']:,} (${cost['completion_cost']:.4f}) | "
                    f"cached={tokens['cached']:,} (${cost['cached_cost']:.4f}) | "
                    f"total={tokens['total']:,} (${cost['total_cost']:.4f})"
                )

            if len(by_model) > 1:
                lines.append(f"[cyan]Total Cost:[/cyan] ${total_cost:.4f}")

        # Time display - show duration for completed, elapsed for active
        if project.status == "completed" and project.completed_at and project.created_at:
            try:
                from datetime import timezone
                if isinstance(project.created_at, str):
                    created = datetime.fromisoformat(project.created_at.replace('Z', '+00:00'))
                else:
                    created = project.created_at
                if isinstance(project.completed_at, str):
                    completed = datetime.fromisoformat(project.completed_at.replace('Z', '+00:00'))
                else:
                    completed = project.completed_at
                # Ensure both have timezone info, assume UTC if naive
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if completed.tzinfo is None:
                    completed = completed.replace(tzinfo=timezone.utc)
                duration = int((completed - created).total_seconds())
                duration_str = self._format_elapsed_time(duration)
                lines.append(f"[dim]Completed in {duration_str}[/dim]")
            except:
                pass
        elif project.created_at:
            try:
                from datetime import timezone
                if isinstance(project.created_at, str):
                    created = datetime.fromisoformat(project.created_at.replace('Z', '+00:00'))
                else:
                    created = project.created_at
                # Ensure created has timezone info, assume UTC if naive
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                # Use UTC now for comparison
                now_utc = datetime.now(timezone.utc)
                elapsed = int((now_utc - created).total_seconds())
                elapsed_str = self._format_elapsed_time(elapsed)
                lines.append(f"[dim]Running for {elapsed_str}[/dim]")
            except:
                pass

        self.update("\n".join(lines))


class ProjectsContainer(VerticalScroll):
    """Container for all project widgets"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.projects: Dict[str, ProjectState] = {}
        self.hidden_projects: set = set()

    def refresh_projects(self, projects_dict: Dict[str, ProjectState], hidden_set: set = None):
        """Rebuild project widgets"""
        if not self.is_attached:
            return

        hidden = hidden_set or self.hidden_projects
        self.projects = projects_dict
        self.hidden_projects = hidden

        # Get visible projects
        visible_projects = [
            p for p in projects_dict.values()
            if p.workflow_id not in hidden
        ]

        # Get existing widgets
        existing_widgets = list(self.query(ProjectWidget))
        widget_map = {w.project.workflow_id: w for w in existing_widgets}

        if not visible_projects:
            self.remove_children()
            self.mount(Label("[dim]No workflows found\n\nWaiting for workflow data...[/dim]"))
        else:
            visible_ids = {p.workflow_id for p in visible_projects}
            existing_ids = set(widget_map.keys())

            # Remove widgets for projects no longer visible
            for wf_id in existing_ids - visible_ids:
                widget_map[wf_id].remove()

            # Remove placeholder
            for label in self.query(Label):
                label.remove()

            # Update or create widgets
            for idx, project in enumerate(visible_projects, 1):
                if project.workflow_id in widget_map:
                    widget = widget_map[project.workflow_id]
                    widget.project = project
                    widget.position = idx
                    widget.update_content()
                else:
                    widget = ProjectWidget(project, idx)
                    self.mount(widget)


class StatusServerApp(App):
    """Textual app for status display"""

    CSS = """
    Screen {
        layout: grid;
        grid-size: 1;
        grid-rows: 1fr auto;
    }

    #projects-container {
        height: 1fr;
        border: solid cyan;
        padding: 1;
    }

    #command-input {
        dock: bottom;
        height: 3;
        margin: 1;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("ctrl+c", "quit", "Quit"),
    ]

    def __init__(self, server_url: str = "http://localhost:8000", poll_interval: float = 2.0, hours_filter: int = 48):
        super().__init__()
        self.server_url = server_url
        self.poll_interval = poll_interval
        self.hours_filter = hours_filter
        self.projects: Dict[str, ProjectState] = {}
        self.hidden_projects: set = set()
        self.running = False

    def compose(self) -> ComposeResult:
        """Create child widgets"""
        yield Header(show_clock=True)
        yield ProjectsContainer(id="projects-container")
        yield Input(
            placeholder="Type 'help' for commands",
            id="command-input"
        )
        yield Footer()

    def on_mount(self) -> None:
        """Called when app starts"""
        container = self.query_one("#projects-container", ProjectsContainer)
        container.border_title = f"Workflows (polling {self.server_url}, last {self.hours_filter}h)"

        self.running = True

        # Start polling thread
        poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        poll_thread.start()

        # Start UI update thread
        update_thread = threading.Thread(target=self._update_ui_loop, daemon=True)
        update_thread.start()

        self.query_one("#command-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle command input"""
        command = event.value.strip()
        if command:
            self._handle_command(command)
        event.input.value = ""

    def _handle_command(self, command: str):
        """Handle user command"""
        parts = command.lower().split()
        cmd = parts[0] if parts else ""

        if cmd == "help":
            self.notify("Commands: help | clear [completed|error|all] | remove <#> | list", timeout=8)
        elif cmd == "clear":
            if len(parts) < 2:
                self.notify("Usage: clear [completed|error|all]", severity="warning")
            else:
                self._command_clear(parts[1])
        elif cmd == "remove":
            if len(parts) < 2:
                self.notify("Usage: remove <#>", severity="warning")
            else:
                self._command_remove(parts[1])
        elif cmd == "list":
            self._command_list()
        else:
            self.notify(f"Unknown command: {cmd}", severity="error")

    def _command_clear(self, target: str):
        """Clear projects by status"""
        removed = 0
        for wf_id, project in list(self.projects.items()):
            if target == "completed" and project.status == "completed":
                self.hidden_projects.add(wf_id)
                removed += 1
            elif target == "error" and project.status == "error":
                self.hidden_projects.add(wf_id)
                removed += 1
            elif target == "all" and project.status in ("completed", "error"):
                self.hidden_projects.add(wf_id)
                removed += 1
        self.notify(f"Cleared {removed} project(s)")

    def _command_remove(self, identifier: str):
        """Remove specific project by position"""
        visible = [p for p in self.projects.values() if p.workflow_id not in self.hidden_projects]

        if identifier.isdigit():
            pos = int(identifier)
            if 1 <= pos <= len(visible):
                project = visible[pos - 1]
                self.hidden_projects.add(project.workflow_id)
                self.notify(f"Removed #{pos}")
            else:
                self.notify(f"Invalid position: {pos}", severity="error")
        else:
            self.notify("Use position number (e.g., remove 1)", severity="warning")

    def _command_list(self):
        """List projects"""
        if not self.projects:
            self.notify("No projects")
            return

        lines = [f"{p.workflow_id[:8]} - {p.project_folder} ({p.status})"
                 for p in self.projects.values()]
        self.notify("\n".join(lines[:10]), timeout=10)

    def _poll_loop(self):
        """Background thread that polls the API - single optimized endpoint"""
        while self.running:
            try:
                # Single API call with all data
                response = requests.get(
                    f"{self.server_url}/workflows/all",
                    params={"updated_since_hours": self.hours_filter},
                    timeout=30
                )
                if response.status_code == 200:
                    data = response.json()
                    workflows = data.get("workflows", [])

                    new_projects = {}
                    for wf in workflows:
                        wf_id = wf.get("workflow_run_id")
                        if not wf_id:
                            continue

                        project = ProjectState(
                            workflow_id=wf_id,
                            project_folder=wf.get("project_path", ""),
                            workflow_name=wf.get("workflow_name", "default"),
                            status=wf.get("status", "created"),
                            current_step=wf.get("current_step"),
                            display_fields=wf.get("display_fields", []),
                            layout=wf.get("layout", []),
                            token_records=wf.get("tokens", []),
                            created_at=wf.get("created_at"),
                            updated_at=wf.get("updated_at"),
                            completed_at=wf.get("completed_at")
                        )
                        new_projects[wf_id] = project

                    # Replace projects with fresh data
                    self.projects = new_projects
                    # Clean up hidden_projects to only include IDs that still exist
                    self.hidden_projects = self.hidden_projects & set(new_projects.keys())

            except requests.exceptions.ConnectionError:
                pass  # Server not available
            except Exception as e:
                pass  # Ignore errors

            time.sleep(self.poll_interval)

    def _update_ui_loop(self):
        """Background thread to update UI periodically"""
        while self.running:
            time.sleep(1.0)
            try:
                container = self.query_one("#projects-container", ProjectsContainer)
                projects_snapshot = dict(self.projects)
                hidden_snapshot = set(self.hidden_projects)
                self.call_from_thread(container.refresh_projects, projects_snapshot, hidden_snapshot)
            except:
                pass


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Status display (polls HTTP API)")
    parser.add_argument(
        "--server-url",
        default="http://localhost:8000",
        help="Workflow API server URL (default: http://localhost:8000)"
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="Polling interval in seconds (default: 2.0)"
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=48,
        help="Show workflows updated in last N hours (default: 48)"
    )

    args = parser.parse_args()

    app = StatusServerApp(
        server_url=args.server_url,
        poll_interval=args.poll_interval,
        hours_filter=args.hours
    )
    app.run()


if __name__ == '__main__':
    main()
