"""
Status Server - Centralized multi-project status monitoring (Textual version)

Listens for connections from workflow processes and displays their status
in a unified terminal UI using Textual.
"""

import socket
import threading
import time
import uuid
import json
import os
import sys
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Input, Label
from textual.containers import Container, Vertical, ScrollableContainer, VerticalScroll
from textual.reactive import reactive

try:
    # Try absolute import first (when imported as module)
    from status.status_protocol import (
        MESSAGE_REGISTER, MESSAGE_UPDATE, MESSAGE_PING, MESSAGE_DISCONNECT,
        RegisteredMessage, PongMessage, ErrorMessage,
        parse_message, get_message_type
    )
except ImportError:
    # Fall back to relative import (when run from status directory)
    from status_protocol import (
        MESSAGE_REGISTER, MESSAGE_UPDATE, MESSAGE_PING, MESSAGE_DISCONNECT,
        RegisteredMessage, PongMessage, ErrorMessage,
        parse_message, get_message_type
    )


@dataclass
class ProjectState:
    """State for a single project"""
    project_id: str
    project_folder: str
    workflow_name: str
    connection: socket.socket

    # Status data
    duration: Optional[int] = None
    tones: list = field(default_factory=list)
    theme: Optional[str] = None
    brightness: Optional[str] = None
    visual_style: Optional[str] = None
    motion_strength: Optional[str] = None
    aesthetic_title: Optional[str] = None
    aesthetic_description: Optional[str] = None
    aesthetic_emotional_summary: Optional[str] = None
    idea_title: Optional[str] = None
    idea_visual: Optional[str] = None
    idea_emotional_summary: Optional[str] = None
    current_step: Optional[str] = None
    current_step_name: Optional[str] = None

    # Token tracking
    last_call_prompt_tokens: int = 0
    last_call_completion_tokens: int = 0
    last_call_tokens: int = 0
    session_prompt_tokens: int = 0
    session_completion_tokens: int = 0
    session_tokens: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0


    # NEW: Per-model token tracking
    last_call_tokens_detailed: Optional[dict] = None  # {"total": int, "by_model": [...]}
    session_tokens_detailed: Optional[dict] = None
    total_tokens_detailed: Optional[dict] = None
    historical_tokens_detailed: Optional[dict] = None  # Persisted baseline
    tmp_historical_tokens_detailed: Optional[dict] = None  # Continuously updated for persistence
    # Historical tokens (baseline from previous runs)
    historical_prompt_tokens: int = 0
    historical_completion_tokens: int = 0
    historical_total_tokens: int = 0

    # Temporary historical (continuously updated, persisted to file)
    tmp_historical_prompt_tokens: int = 0
    tmp_historical_completion_tokens: int = 0
    tmp_historical_total_tokens: int = 0

    # Heartbeat tracking
    last_ping: float = field(default_factory=time.time)
    state: str = "active"  # "active" | "crashed" | "completed"
    disconnect_reason: Optional[str] = None

    # Metadata
    started_at: float = field(default_factory=time.time)
    ended_at: Optional[float] = None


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

    ProjectWidget.crashed {
        border: solid red;
    }

    ProjectWidget.completed {
        border: solid blue;
    }
    """

    def __init__(self, project: ProjectState, position: int, **kwargs):
        super().__init__(**kwargs)
        self.project = project
        self.position = position
        self.update_content()

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:
        """Calculate cost for given model and tokens, including cached tokens"""
        # Load config
        config_path = os.path.join(os.path.dirname(__file__), 'status_config.json')
        try:
            import json
            with open(config_path, 'r') as f:
                config = json.load(f)
        except:
            return {'prompt_cost': 0, 'completion_cost': 0, 'cached_cost': 0, 'total_cost': 0}
        
        token_costs = config.get('token_cost', [])
        
        # Find model in config
        for entry in token_costs:
            if entry['model'] == model:
                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                # Get cached cost from config, fallback to 10% of prompt cost if not defined
                if 'cached' in entry:
                    cached_cost_per_token = entry['cached']['cost'] / entry['cached']['token_count']
                else:
                    cached_cost_per_token = prompt_cost_per_token * 0.1

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token
                cached_cost = cached_tokens * cached_cost_per_token

                return {
                    'prompt_cost': prompt_cost,
                    'completion_cost': completion_cost,
                    'cached_cost': cached_cost,
                    'total_cost': prompt_cost + completion_cost + cached_cost
                }
        
        # Fallback to unknown model
        for entry in token_costs:
            if entry['model'] == 'unknown':
                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                # Get cached cost from config, fallback to 10% of prompt cost if not defined
                if 'cached' in entry:
                    cached_cost_per_token = entry['cached']['cost'] / entry['cached']['token_count']
                else:
                    cached_cost_per_token = prompt_cost_per_token * 0.1

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token
                cached_cost = cached_tokens * cached_cost_per_token

                return {
                    'prompt_cost': prompt_cost,
                    'completion_cost': completion_cost,
                    'cached_cost': cached_cost,
                    'total_cost': prompt_cost + completion_cost + cached_cost
                }
        
        return {'prompt_cost': 0, 'completion_cost': 0, 'cached_cost': 0, 'total_cost': 0}

    @staticmethod
    def _format_elapsed_time(seconds: int) -> str:
        """Format elapsed time as hh:mm:ss"""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def update_content(self):
        """Update the widget content"""
        project = self.project
        lines = []

        # Status indicator
        if project.state == "active":
            status = "[green]● ACTIVE[/green]"
            self.remove_class("crashed", "completed")
            self.add_class("active")
        elif project.state == "crashed":
            time_since = time.time() - project.last_ping
            status = f"[red]⚠ CRASHED[/red] (last seen {int(time_since)}s ago)"
            self.remove_class("active", "completed")
            self.add_class("crashed")
        elif project.state == "completed":
            status = "[blue]✓ COMPLETED[/blue]"
            self.remove_class("active", "crashed")
            self.add_class("completed")
        else:
            status = f"[yellow]● {project.state.upper()}[/yellow]"

        lines.append(f"{status} | [cyan]ID:[/cyan] {project.project_id}")

        # Title
        self.border_title = f"#{self.position} {project.workflow_name} ({project.project_id[:8]})"

        # Project info
        lines.append(f"[dim]Folder:[/dim] {project.project_folder}")

        # Single line: Duration | Tones | Theme | Brightness | Style | Motion
        config_parts = []
        if project.duration:
            config_parts.append(f"[cyan]Duration:[/cyan] {project.duration}s")
        if project.tones:
            # Handle tones as either strings or dicts with 'label' key
            tones_str = ", ".join(
                t if isinstance(t, str) else t.get('label', str(t)) for t in project.tones
            )
            config_parts.append(f"[cyan]Tones:[/cyan] {tones_str}")
        if project.theme:
            config_parts.append(f"[cyan]Theme:[/cyan] {project.theme}")
        if project.brightness:
            config_parts.append(f"[cyan]Brightness:[/cyan] {project.brightness}")
        if project.visual_style:
            config_parts.append(f"[cyan]Style:[/cyan] {project.visual_style}")
        if project.motion_strength:
            config_parts.append(f"[cyan]Motion:[/cyan] {project.motion_strength}")

        if config_parts:
            lines.append(" | ".join(config_parts))

        # Aesthetic
        if project.aesthetic_title:
            lines.append(f"[cyan]Aesthetic:[/cyan] {project.aesthetic_title}")
            if project.aesthetic_description:
                lines.append(f"  [dim]Description:[/dim] {project.aesthetic_description}")
            if project.aesthetic_emotional_summary:
                lines.append(f"  [dim]Emotional:[/dim] {project.aesthetic_emotional_summary}")

        # Idea
        if project.idea_title:
            lines.append(f"[cyan]Idea:[/cyan] {project.idea_title}")
            if project.idea_visual:
                lines.append(f"  [dim]Visual:[/dim] {project.idea_visual}")
            if project.idea_emotional_summary:
                lines.append(f"  [dim]Emotional:[/dim] {project.idea_emotional_summary}")

        # Current step
        if project.current_step_name:
            lines.append(f"[yellow]Current:[/yellow] {project.current_step_name}")

        # Tokens - check for detailed format first
        if project.total_tokens_detailed and project.total_tokens_detailed.get('by_model'):
            # Per-model format with costs
            if project.last_call_tokens_detailed and project.last_call_tokens_detailed.get('total', 0) > 0:
                parts = []
                for e in project.last_call_tokens_detailed['by_model']:
                    model = e['model']
                    prompt = e.get('prompt', 0)
                    completion = e.get('completion', 0)
                    total = e.get('total', 0)
                    cached = e.get("cached", 0)
                    cost = self._calculate_cost(model, prompt, completion, cached)
                    cached = e.get("cached", 0)
                    cached_str = f", cached={cached:,} (${cost['cached_cost']:.10f})"
                    parts.append(f"{model}: prompt={prompt:,} (${cost['prompt_cost']:.10f}), completion={completion:,} (${cost['completion_cost']:.10f}){cached_str}, total={total:,} (${cost['total_cost']:.10f})")
                lines.append(f"[cyan]Last Call:[/cyan] {' | '.join(parts)}")
            
            if project.session_tokens_detailed and project.session_tokens_detailed.get('total', 0) > 0:
                parts = []
                for e in project.session_tokens_detailed['by_model']:
                    model = e['model']
                    prompt = e.get('prompt', 0)
                    completion = e.get('completion', 0)
                    total = e.get('total', 0)
                    cached = e.get("cached", 0)
                    cost = self._calculate_cost(model, prompt, completion, cached)
                    cached = e.get("cached", 0)
                    cached_str = f", cached={cached:,} (${cost['cached_cost']:.10f})"
                    parts.append(f"{model}: prompt={prompt:,} (${cost['prompt_cost']:.10f}), completion={completion:,} (${cost['completion_cost']:.10f}){cached_str}, total={total:,} (${cost['total_cost']:.10f})")
                lines.append(f"[cyan]Session:[/cyan] {' | '.join(parts)}")
            
            # Total = historical + session (combined)
            if project.total_tokens_detailed.get('total', 0) > 0 or project.historical_tokens_detailed:
                # Combine historical and session by model
                combined = {}
                
                # Add historical tokens
                if project.historical_tokens_detailed and project.historical_tokens_detailed.get('by_model'):
                    for e in project.historical_tokens_detailed['by_model']:
                        model = e['model']
                        combined[model] = {
                            'prompt': e.get('prompt', 0),
                            'completion': e.get('completion', 0),
                            'total': e.get('total', 0),
                            'cached': e.get('cached', 0)
                        }
                
                # Add session tokens
                if project.session_tokens_detailed and project.session_tokens_detailed.get('by_model'):
                    for e in project.session_tokens_detailed['by_model']:
                        model = e['model']
                        if model in combined:
                            combined[model]['prompt'] += e.get('prompt', 0)
                            combined[model]['completion'] += e.get('completion', 0)
                            combined[model]['total'] += e.get('total', 0)
                            combined[model]['cached'] = combined[model].get('cached', 0) + e.get('cached', 0)
                        else:
                            combined[model] = {
                                'prompt': e.get('prompt', 0),
                                'completion': e.get('completion', 0),
                                'total': e.get('total', 0),
                                'cached': e.get('cached', 0)
                            }

                if combined:
                    parts = []
                    for model, tokens in combined.items():
                        prompt = tokens['prompt']
                        completion = tokens['completion']
                        total = tokens['total']
                        cached = tokens.get('cached', 0)
                        cost = self._calculate_cost(model, prompt, completion, cached)
                        cached_str = f", cached={cached:,} (${cost['cached_cost']:.10f})"
                        parts.append(f"{model}: prompt={prompt:,} (${cost['prompt_cost']:.10f}), completion={completion:,} (${cost['completion_cost']:.10f}){cached_str}, total={total:,} (${cost['total_cost']:.10f})")
                    lines.append(f"[cyan]Total:[/cyan] {' | '.join(parts)}")
        else:
            # OLD format fallback
            display_total = project.historical_total_tokens + project.session_tokens
            if display_total > 0:
                if project.last_call_tokens > 0:
                    lines.append(f"[cyan]Last Call:[/cyan] {project.last_call_prompt_tokens:,} prompt | {project.last_call_completion_tokens:,} completion | {project.last_call_tokens:,} total")
                if project.session_tokens > 0:
                    lines.append(f"[cyan]Session:[/cyan] {project.session_prompt_tokens:,} prompt | {project.session_completion_tokens:,} completion | {project.session_tokens:,} total")
                total_prompt = project.historical_prompt_tokens + project.session_prompt_tokens
                total_completion = project.historical_completion_tokens + project.session_completion_tokens
                lines.append(f"[cyan]Total:[/cyan] {total_prompt:,} prompt | {total_completion:,} completion | [bold]{display_total:,}[/bold] total")

        # Elapsed time
        if project.state == "active":
            elapsed = int(time.time() - project.started_at)
            elapsed_str = self._format_elapsed_time(elapsed)
            lines.append(f"[dim]Running for {elapsed_str}[/dim]")
        elif project.ended_at:
            elapsed = int(project.ended_at - project.started_at)
            elapsed_str = self._format_elapsed_time(elapsed)
            lines.append(f"[dim]Ran for {elapsed_str}[/dim]")

        self.update("\n".join(lines))


class ProjectsContainer(VerticalScroll):
    """Container for all project widgets"""

    projects: reactive[Dict[str, ProjectState]] = reactive({})
    hidden_projects: reactive[set] = reactive(set())

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.projects = {}
        self.hidden_projects = set()

    def watch_projects(self, projects: Dict[str, ProjectState]) -> None:
        """Called when projects change"""
        self.refresh_projects()

    def watch_hidden_projects(self, hidden: set) -> None:
        """Called when hidden projects change"""
        self.refresh_projects()

    def on_mount(self) -> None:
        """Called when container is mounted"""
        self.refresh_projects()

    def refresh_projects(self, projects_dict: Dict[str, ProjectState] = None, hidden_set: set = None):
        """Rebuild project widgets"""
        # Don't try to mount if we're not attached yet
        if not self.is_attached:
            return

        # Use provided data or fall back to reactive properties
        projects = projects_dict if projects_dict is not None else self.projects
        hidden = hidden_set if hidden_set is not None else self.hidden_projects

        # Get visible projects
        visible_projects = [
            p for p in projects.values()
            if p.project_id not in hidden
        ]

        # Debug logging to file
        try:
            with open(os.path.join(os.path.dirname(__file__), 'textual_debug.log'), 'a') as f:
                f.write(f"[DEBUG] refresh_projects called: {len(self.projects)} total, {len(visible_projects)} visible\n")
                f.flush()
        except:
            pass

        # Get existing widgets
        existing_widgets = list(self.query(ProjectWidget))

        # Build a map of existing project IDs to widgets
        widget_map = {w.project.project_id: w for w in existing_widgets}

        # Update existing widgets or create new ones
        if not visible_projects:
            # No projects - show placeholder
            self.remove_children()
            self.mount(Label("[dim]No active projects\n\nWaiting for workflow connections...[/dim]"))
        else:
            # Get current project IDs
            visible_ids = {p.project_id for p in visible_projects}
            existing_ids = set(widget_map.keys())

            # Remove widgets for projects that are no longer visible
            for project_id in existing_ids - visible_ids:
                widget_map[project_id].remove()

            # Remove placeholder label if it exists
            for label in self.query(Label):
                label.remove()

            # Update or create widgets
            for idx, project in enumerate(visible_projects, 1):
                if project.project_id in widget_map:
                    # Update existing widget
                    widget = widget_map[project.project_id]
                    widget.project = project
                    widget.position = idx
                    widget.update_content()
                    # try:
                    #     with open(os.path.join(os.path.dirname(__file__), 'textual_debug.log'), 'a') as f:
                    #         f.write(f"[DEBUG] Updated widget for project {project.project_id}\n")
                    #         f.flush()
                    # except:
                    #     pass
                else:
                    # Create new widget
                    widget = ProjectWidget(project, idx)
                    self.mount(widget)
                    # try:
                    #     with open(os.path.join(os.path.dirname(__file__), 'textual_debug.log'), 'a') as f:
                    #         f.write(f"[DEBUG] Created new widget for project {project.project_id}\n")
                    #         f.flush()
                    # except:
                    #     pass


class StatusServerApp(App):
    """Textual app for status server"""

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

    def __init__(self, config_path: str = None):
        super().__init__()
        self.config = self._load_config(config_path)
        self.port = self.config['port']
        self.ping_interval = self.config['ping_interval_seconds']
        self.ping_timeout_count = self.config['ping_timeout_count']
        self.max_projects = self.config.get('max_projects', 50)

        self.projects: Dict[str, ProjectState] = {}
        self.projects_lock = threading.Lock()

        self.running = False
        self.server_socket: Optional[socket.socket] = None

        self.hidden_projects = set()

        # Persistence
        self.projects_file = os.path.join(os.path.dirname(__file__), 'projects_state.json')
        self.removed_projects_file = os.path.join(os.path.dirname(__file__), 'removed_projects.json')
        self.last_save_time = 0
        self.save_debounce_seconds = 1.0

        # Debug log
        self.debug_log = open(os.path.join(os.path.dirname(__file__), 'status_server_debug.log'), 'w')
        self.debug_log.write(f"=== Status Server Debug Log Started at {datetime.now()} ===\n")
        self.debug_log.flush()

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration from JSON file"""
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), 'status_config.json')

        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            # Default config
            return {
                'port': 9876,
                'ping_interval_seconds': 10,
                'ping_timeout_count': 3,
                'max_projects': 50
            }

    def _load_projects_from_file(self):
        """Load persisted projects from JSON file on startup"""
        if not os.path.exists(self.projects_file):
            return

        try:
            with open(self.projects_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            projects_data = data.get('projects', {})

            for project_id, proj_dict in projects_data.items():
                # Restore saved state, but if it was "active", mark as "crashed" (server restarted)
                saved_state = proj_dict.get('state', 'crashed')
                if saved_state == 'active':
                    saved_state = 'crashed'  # Was running when server stopped

                # Create project state from saved data
                project = ProjectState(
                    project_id=project_id,
                    project_folder=proj_dict.get('project_folder', 'Unknown'),
                    workflow_name=proj_dict.get('workflow_name', 'Unknown Workflow'),
                    connection=None,  # No active connection on startup
                    state=saved_state,  # Restore saved state (completed stays completed)
                    started_at=proj_dict.get('started_at', time.time()),
                    ended_at=proj_dict.get('ended_at')
                )

                # Load status fields
                project.duration = proj_dict.get('duration')
                project.tones = proj_dict.get('tones', [])
                project.theme = proj_dict.get('theme')
                project.brightness = proj_dict.get('brightness')
                project.visual_style = proj_dict.get('visual_style')
                project.motion_strength = proj_dict.get('motion_strength')
                project.aesthetic_title = proj_dict.get('aesthetic_title')
                project.aesthetic_description = proj_dict.get('aesthetic_description')
                project.aesthetic_emotional_summary = proj_dict.get('aesthetic_emotional_summary')
                project.idea_title = proj_dict.get('idea_title')
                project.idea_visual = proj_dict.get('idea_visual')
                project.idea_emotional_summary = proj_dict.get('idea_emotional_summary')
                project.current_step = proj_dict.get('current_step')
                project.current_step_name = proj_dict.get('current_step_name')

                # Promote tmp_historical to historical
                project.historical_prompt_tokens = proj_dict.get('tmp_historical_prompt_tokens', 0)
                project.historical_completion_tokens = proj_dict.get('tmp_historical_completion_tokens', 0)
                project.historical_total_tokens = proj_dict.get('tmp_historical_total_tokens', 0)

                # Keep tmp_historical as-is (will be overwritten on next token update)
                project.tmp_historical_prompt_tokens = proj_dict.get('tmp_historical_prompt_tokens', 0)
                project.tmp_historical_completion_tokens = proj_dict.get('tmp_historical_completion_tokens', 0)
                project.tmp_historical_total_tokens = proj_dict.get('tmp_historical_total_tokens', 0)

                # Promote tmp_historical_tokens_detailed to historical (like old tokens do)
                project.historical_tokens_detailed = proj_dict.get('tmp_historical_tokens_detailed')
                project.tmp_historical_tokens_detailed = proj_dict.get('tmp_historical_tokens_detailed')

                # Set total_tokens_detailed from historical so UI displays it on startup
                if project.historical_tokens_detailed:
                    project.total_tokens_detailed = project.historical_tokens_detailed

                # Reset session tokens (workflow not running)
                project.session_prompt_tokens = 0
                project.session_completion_tokens = 0
                project.session_tokens = 0
                project.session_tokens_detailed = None

                self.projects[project_id] = project

            self.debug_log.write(f"Loaded {len(self.projects)} projects from {self.projects_file}\n")
            self.debug_log.flush()

        except Exception as e:
            self.debug_log.write(f"Error loading projects file: {e}\n")
            self.debug_log.flush()
            # Continue with empty projects dict

    def _save_projects_to_file(self):
        """Save projects to JSON file (debounced)"""
        current_time = time.time()

        # Debounce: only save if enough time has passed
        if current_time - self.last_save_time < self.save_debounce_seconds:
            return

        self.last_save_time = current_time

        try:
            # Build JSON data
            projects_data = {}

            with self.projects_lock:
                for project_id, project in self.projects.items():
                    projects_data[project_id] = {
                        'project_folder': project.project_folder,
                        'workflow_name': project.workflow_name,
                        'duration': project.duration,
                        'tones': project.tones,
                        'theme': project.theme,
                        'brightness': project.brightness,
                        'visual_style': project.visual_style,
                        'motion_strength': project.motion_strength,
                        'aesthetic_title': project.aesthetic_title,
                        'aesthetic_description': project.aesthetic_description,
                        'aesthetic_emotional_summary': project.aesthetic_emotional_summary,
                        'idea_title': project.idea_title,
                        'idea_visual': project.idea_visual,
                        'idea_emotional_summary': project.idea_emotional_summary,
                        'current_step': project.current_step,
                        'current_step_name': project.current_step_name,
                        'tmp_historical_prompt_tokens': project.tmp_historical_prompt_tokens,
                        'tmp_historical_completion_tokens': project.tmp_historical_completion_tokens,
                        'tmp_historical_total_tokens': project.tmp_historical_total_tokens,
                        'tmp_historical_tokens_detailed': project.tmp_historical_tokens_detailed,
                        'state': project.state,
                        'started_at': project.started_at,
                        'ended_at': project.ended_at,
                        'last_updated': current_time
                    }

            data = {'projects': projects_data}

            # Atomic write: write to temp file then rename
            temp_file = self.projects_file + '.tmp'
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            # Rename temp file to actual file (atomic on most systems)
            os.replace(temp_file, self.projects_file)

        except Exception as e:
            self.debug_log.write(f"Error saving projects file: {e}\n")
            self.debug_log.flush()

    def _backup_removed_projects(self, projects_to_backup: list):
        """Backup removed projects to a separate JSON file (always appends, never overwrites)"""
        if not projects_to_backup:
            return

        try:
            # Load existing backup file if it exists - ALWAYS preserve existing data
            existing_backups = []
            if os.path.exists(self.removed_projects_file):
                try:
                    with open(self.removed_projects_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        existing_backups = data.get('removed_projects', [])
                    self.debug_log.write(f"Loaded {len(existing_backups)} existing backups from file\n")
                    self.debug_log.flush()
                except json.JSONDecodeError as e:
                    # File is corrupted - backup the corrupted file and start fresh
                    corrupted_backup = self.removed_projects_file + f'.corrupted.{datetime.now().strftime("%Y%m%d_%H%M%S")}'
                    import shutil
                    shutil.copy2(self.removed_projects_file, corrupted_backup)
                    self.debug_log.write(f"Backup file corrupted, saved to {corrupted_backup}, starting fresh\n")
                    self.debug_log.flush()
                    existing_backups = []
                except Exception as e:
                    self.debug_log.write(f"Error loading existing backups: {e}, starting fresh\n")
                    self.debug_log.flush()
                    existing_backups = []

            # Add new backups with timestamp
            current_time = datetime.now().isoformat()
            for project in projects_to_backup:
                backup_entry = {
                    'removed_at': current_time,
                    'project_id': project.project_id,
                    'project_folder': project.project_folder,
                    'workflow_name': project.workflow_name,
                    'state': project.state,
                    'duration': project.duration,
                    'tones': project.tones,
                    'theme': project.theme,
                    'brightness': project.brightness,
                    'visual_style': project.visual_style,
                    'motion_strength': project.motion_strength,
                    'aesthetic_title': project.aesthetic_title,
                    'aesthetic_description': project.aesthetic_description,
                    'aesthetic_emotional_summary': project.aesthetic_emotional_summary,
                    'idea_title': project.idea_title,
                    'idea_visual': project.idea_visual,
                    'idea_emotional_summary': project.idea_emotional_summary,
                    'current_step': project.current_step,
                    'current_step_name': project.current_step_name,
                    'tmp_historical_prompt_tokens': project.tmp_historical_prompt_tokens,
                    'tmp_historical_completion_tokens': project.tmp_historical_completion_tokens,
                    'tmp_historical_total_tokens': project.tmp_historical_total_tokens,
                    'tmp_historical_tokens_detailed': project.tmp_historical_tokens_detailed,
                    'started_at': project.started_at,
                    'ended_at': project.ended_at
                }
                existing_backups.append(backup_entry)

            # Save backup file atomically (write to temp, then rename)
            temp_file = self.removed_projects_file + '.tmp'
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump({'removed_projects': existing_backups}, f, indent=2)
            os.replace(temp_file, self.removed_projects_file)

            self.debug_log.write(f"Backed up {len(projects_to_backup)} project(s), total now {len(existing_backups)} in {self.removed_projects_file}\n")
            self.debug_log.flush()

        except Exception as e:
            self.debug_log.write(f"Error backing up removed projects: {e}\n")
            self.debug_log.flush()

    def _find_project_by_folder(self, project_folder: str) -> Optional[ProjectState]:
        """Find existing project by folder path"""
        with self.projects_lock:
            for project in self.projects.values():
                if project.project_folder == project_folder:
                    return project
        return None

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
        # Load persisted projects from file
        self._load_projects_from_file()

        # Set container title
        container = self.query_one("#projects-container", ProjectsContainer)
        container.border_title = "Projects"

        # Start server threads
        self.running = True

        # Start heartbeat monitoring thread
        monitor_thread = threading.Thread(target=self._monitor_heartbeats, daemon=True)
        monitor_thread.start()

        # Start server socket
        server_thread = threading.Thread(target=self._run_server, daemon=True)
        server_thread.start()

        # Start UI update thread
        update_thread = threading.Thread(target=self._update_ui_loop, daemon=True)
        update_thread.start()

        # Focus the input
        self.query_one("#command-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle command input"""
        command = event.value.strip()
        if command:
            self._handle_command(command)

        # Clear input
        event.input.value = ""

    def _handle_command(self, command: str):
        """Handle user command"""
        command = command.strip().lower()

        if not command:
            return

        # Parse command
        parts = command.split()
        cmd = parts[0]

        if cmd == "help":
            self.notify(
                "Commands: help | clear [completed|crashed|all] | remove <id|#|#-#> | list\nExamples: remove 1, remove 1-40, clear completed",
                title="Help",
                timeout=8
            )
        elif cmd == "clear":
            if len(parts) < 2:
                self.notify("Usage: clear [completed|crashed|all]", severity="warning")
            else:
                self._command_clear(parts[1])
        elif cmd == "remove":
            if len(parts) < 2:
                self.notify("Usage: remove <project_id|#>", severity="warning")
            else:
                self._command_remove(parts[1])
        elif cmd == "list":
            self._command_list()
        else:
            self.notify(f"Unknown command: {cmd}", severity="error")

    def _command_clear(self, target: str):
        """Clear projects by state"""
        removed_count = 0
        projects_to_backup = []

        with self.projects_lock:
            if target == "completed":
                for project_id, project in list(self.projects.items()):
                    if project.state == "completed":
                        self.hidden_projects.add(project_id)
                        projects_to_backup.append(project)
                        removed_count += 1
                self.notify(f"Cleared {removed_count} completed project(s)")

            elif target == "crashed":
                for project_id, project in list(self.projects.items()):
                    if project.state == "crashed":
                        self.hidden_projects.add(project_id)
                        projects_to_backup.append(project)
                        removed_count += 1
                self.notify(f"Cleared {removed_count} crashed project(s)")

            elif target == "all":
                for project_id, project in list(self.projects.items()):
                    if project.state in ("completed", "crashed"):
                        self.hidden_projects.add(project_id)
                        projects_to_backup.append(project)
                        removed_count += 1
                self.notify(f"Cleared {removed_count} project(s)")

            else:
                self.notify(f"Unknown target: {target}", severity="error")
                return

        # Backup removed projects
        if projects_to_backup:
            self._backup_removed_projects(projects_to_backup)

    def _command_remove(self, identifier: str):
        """Remove specific project by ID prefix, position number, or range (e.g., 1-40)"""
        projects_to_backup = []

        with self.projects_lock:
            visible_projects = [
                p for p in self.projects.values()
                if p.project_id not in self.hidden_projects
            ]

            # Check if identifier is a range (e.g., "1-40")
            if '-' in identifier and all(part.isdigit() for part in identifier.split('-', 1)):
                parts = identifier.split('-', 1)
                start_pos = int(parts[0])
                end_pos = int(parts[1])

                # Validate range
                if start_pos < 1 or end_pos < 1:
                    self.notify("Positions must be >= 1", severity="error")
                    return
                if start_pos > end_pos:
                    self.notify(f"Invalid range: {start_pos} > {end_pos}", severity="error")
                    return
                if start_pos > len(visible_projects):
                    self.notify(f"Start position {start_pos} exceeds {len(visible_projects)} visible projects", severity="error")
                    return

                # Clamp end position to max available
                end_pos = min(end_pos, len(visible_projects))

                # Remove projects in range (1-indexed, inclusive)
                removed_count = 0
                for pos in range(start_pos, end_pos + 1):
                    project = visible_projects[pos - 1]
                    self.hidden_projects.add(project.project_id)
                    projects_to_backup.append(project)
                    removed_count += 1

                self.notify(f"Removed {removed_count} project(s) (#{start_pos}-#{end_pos})")

            # Check if identifier is a single number (position)
            elif identifier.isdigit():
                position = int(identifier)

                if position < 1 or position > len(visible_projects):
                    self.notify(f"Invalid position {position}", severity="error")
                    return

                # Get project at this position (1-indexed)
                project = visible_projects[position - 1]
                self.hidden_projects.add(project.project_id)
                projects_to_backup.append(project)
                self.notify(f"Removed project #{position} ({project.project_id[:8]})")

            else:
                # Find matching project by ID prefix
                matches = [
                    pid for pid in self.projects.keys()
                    if pid.startswith(identifier)
                ]

                if len(matches) == 0:
                    self.notify(f"No project found with ID '{identifier}'", severity="error")
                    return
                elif len(matches) > 1:
                    self.notify(f"Ambiguous ID '{identifier}'", severity="error")
                    return
                else:
                    project_id = matches[0]
                    project = self.projects[project_id]
                    self.hidden_projects.add(project_id)
                    projects_to_backup.append(project)
                    self.notify(f"Removed project {project_id[:8]}")

        # Backup removed projects
        if projects_to_backup:
            self._backup_removed_projects(projects_to_backup)

    def _command_list(self):
        """List all project IDs"""
        with self.projects_lock:
            if not self.projects:
                self.notify("No projects")
                return

            msg = "\n".join([
                f"{p.project_id[:8]} - {p.project_folder} ({p.state})"
                for p in self.projects.values()
            ])
            self.notify(msg, title="Projects", timeout=10)

    def _update_ui_loop(self):
        """Background thread to update UI periodically"""
        while self.running:
            time.sleep(1.0)

            # Update projects display
            try:
                container = self.query_one("#projects-container", ProjectsContainer)

                # Get snapshot of current state
                with self.projects_lock:
                    projects_snapshot = dict(self.projects)
                    hidden_snapshot = set(self.hidden_projects)

                # Schedule refresh on main event loop with data
                # This avoids triggering reactive watchers from background thread
                self.call_from_thread(container.refresh_projects, projects_snapshot, hidden_snapshot)

            except Exception as e:
                import traceback
                try:
                    with open(os.path.join(os.path.dirname(__file__), 'textual_debug.log'), 'a') as f:
                        f.write(f"[DEBUG] Error in _update_ui_loop: {e}\n")
                        traceback.print_exc(file=f)
                        f.flush()
                except:
                    pass

    def _generate_project_id(self) -> str:
        """Generate unique project ID"""
        return str(uuid.uuid4())[:8]

    def _run_server(self):
        """Run the server socket"""
        # Create server socket
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.server_socket.bind(('localhost', self.port))
            self.server_socket.listen(self.max_projects)

            while self.running:
                try:
                    self.server_socket.settimeout(1.0)
                    client_socket, addr = self.server_socket.accept()

                    # Handle client in separate thread
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, addr),
                        daemon=True
                    )
                    client_thread.start()

                except socket.timeout:
                    continue
                except Exception as e:
                    if self.running:
                        self.debug_log.write(f"Error accepting connection: {e}\n")
                        self.debug_log.flush()

        except Exception as e:
            self.debug_log.write(f"Server error: {e}\n")
            self.debug_log.flush()
        finally:
            if self.server_socket:
                self.server_socket.close()

    def _handle_client(self, client_socket: socket.socket, addr):
        """Handle a single client connection"""
        buffer = ""
        project_id = None

        try:
            while self.running:
                data = client_socket.recv(4096)
                if not data:
                    break

                buffer += data.decode('utf-8')

                # Process complete messages
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    if not line.strip():
                        continue

                    try:
                        message = parse_message(line)
                        msg_type = get_message_type(message)

                        if msg_type == MESSAGE_REGISTER:
                            project_id = self._handle_register(client_socket, message)
                        elif msg_type == MESSAGE_UPDATE:
                            self._handle_update(message)
                        elif msg_type == MESSAGE_PING:
                            self._handle_ping(client_socket, message)
                        elif msg_type == MESSAGE_DISCONNECT:
                            self._handle_disconnect(message)
                            break
                        else:
                            self._send_error(client_socket, f"Unknown message type: {msg_type}")

                    except Exception as e:
                        self._send_error(client_socket, f"Error processing message: {e}")

        except Exception as e:
            pass
        finally:
            try:
                client_socket.close()
            except:
                pass

    def _handle_register(self, client_socket: socket.socket, message: Dict[str, Any]) -> str:
        """Handle project registration"""
        project_folder = message.get('project_folder', 'Unknown')
        workflow_name = message.get('workflow_name', 'Unknown Workflow')

        # Check if project already exists (reconnecting after crash)
        existing_project = self._find_project_by_folder(project_folder)

        if existing_project:
            # Reuse existing project (workflow reconnecting)
            project_id = existing_project.project_id
            existing_project.connection = client_socket
            existing_project.state = "active"
            existing_project.started_at = time.time()
            existing_project.ended_at = None

            # Promote tmp_historical to historical (commit previous run)
            # This is safe even after server restart since both will have same value
            existing_project.historical_prompt_tokens = existing_project.tmp_historical_prompt_tokens
            existing_project.historical_completion_tokens = existing_project.tmp_historical_completion_tokens
            existing_project.historical_total_tokens = existing_project.tmp_historical_total_tokens
            
            # Promote detailed tokens too
            existing_project.historical_tokens_detailed = existing_project.tmp_historical_tokens_detailed

            # Don't reset tmp_historical - it will be overwritten on next token update anyway

            # Reset current run tokens (new workflow session)
            existing_project.session_prompt_tokens = 0
            existing_project.session_completion_tokens = 0
            existing_project.session_tokens = 0
            existing_project.last_call_prompt_tokens = 0
            existing_project.last_call_completion_tokens = 0
            existing_project.last_call_tokens = 0
            
            # Reset detailed session tokens too
            existing_project.session_tokens_detailed = None
            existing_project.last_call_tokens_detailed = None
            existing_project.total_tokens_detailed = None

            self.debug_log.write(f"Reconnected existing project {project_id}: {workflow_name} (folder: {project_folder})\n")
            self.debug_log.write(f"Historical tokens: {existing_project.historical_total_tokens}\n")
            self.debug_log.flush()
        else:
            # New project
            project_id = self._generate_project_id()

            project = ProjectState(
                project_id=project_id,
                project_folder=project_folder,
                workflow_name=workflow_name,
                connection=client_socket
            )

            with self.projects_lock:
                self.projects[project_id] = project

            self.debug_log.write(f"Registered new project {project_id}: {workflow_name} (folder: {project_folder})\n")
            self.debug_log.flush()

        response = RegisteredMessage(
            project_id=project_id,
            ping_interval_seconds=self.ping_interval,
            ping_timeout_count=self.ping_timeout_count
        )
        self._send_message(client_socket, response.to_json())

        return project_id

    def _handle_update(self, message: Dict[str, Any]):
        """Handle status update"""
        project_id = message.get('project_id')
        updates = message.get('updates', {})

        if not project_id:
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if not project:
                return

            # Debug logging
            try:
                with open(os.path.join(os.path.dirname(__file__), 'textual_debug.log'), 'a') as f:
                    f.write(f"[DEBUG] _handle_update for {project_id}: {updates}\n")
                    f.flush()
            except:
                pass

            # Track if we received token updates
            token_update = False

            for key, value in updates.items():
                if hasattr(project, key):
                    setattr(project, key, value)

                    # Check if this is a token field update
                    if key in ['total_prompt_tokens', 'total_completion_tokens', 'total_tokens', 
                              'last_call_tokens_detailed', 'session_tokens_detailed', 'total_tokens_detailed']:
                        token_update = True

            # If we received token updates, update session and tmp_historical
            if token_update:
                # Session tokens = what workflow sent as "total" (workflow's cumulative)
                project.session_prompt_tokens = updates.get('total_prompt_tokens', project.session_prompt_tokens)
                project.session_completion_tokens = updates.get('total_completion_tokens', project.session_completion_tokens)
                project.session_tokens = updates.get('total_tokens', project.session_tokens)

                # Continuously update tmp_historical (for persistence)
                project.tmp_historical_prompt_tokens = project.historical_prompt_tokens + project.session_prompt_tokens
                project.tmp_historical_completion_tokens = project.historical_completion_tokens + project.session_completion_tokens
                project.tmp_historical_total_tokens = project.historical_total_tokens + project.session_tokens

                # Update tmp_historical_tokens_detailed (detailed token tracking)
                if updates.get('total_tokens_detailed'):
                    # total_tokens_detailed from client = session cumulative
                    # tmp_historical = historical + session (like old token system)
                    combined = {}

                    # Start with historical
                    if project.historical_tokens_detailed and project.historical_tokens_detailed.get('by_model'):
                        for e in project.historical_tokens_detailed['by_model']:
                            model = e['model']
                            combined[model] = {
                                'prompt': e.get('prompt', 0),
                                'completion': e.get('completion', 0),
                                'total': e.get('total', 0),
                                'cached': e.get('cached', 0)
                            }

                    # Add incoming total_tokens_detailed (which is the session cumulative)
                    incoming = updates.get('total_tokens_detailed')
                    if incoming and incoming.get('by_model'):
                        for e in incoming['by_model']:
                            model = e['model']
                            if model in combined:
                                combined[model]['prompt'] += e.get('prompt', 0)
                                combined[model]['completion'] += e.get('completion', 0)
                                combined[model]['total'] += e.get('total', 0)
                                combined[model]['cached'] = combined[model].get('cached', 0) + e.get('cached', 0)
                            else:
                                combined[model] = {
                                    'prompt': e.get('prompt', 0),
                                    'completion': e.get('completion', 0),
                                    'total': e.get('total', 0),
                                    'cached': e.get('cached', 0)
                                }

                    # Build tmp_historical_tokens_detailed
                    by_model_list = []
                    total_sum = 0
                    for model, tokens in combined.items():
                        by_model_list.append({
                            'model': model,
                            'prompt': tokens['prompt'],
                            'completion': tokens['completion'],
                            'total': tokens['total'],
                            'cached': tokens.get('cached', 0)
                        })
                        total_sum += tokens['total']

                    project.tmp_historical_tokens_detailed = {
                        'total': total_sum,
                        'by_model': by_model_list
                    }

                # Calculate display totals
                project.total_prompt_tokens = project.historical_prompt_tokens + project.session_prompt_tokens
                project.total_completion_tokens = project.historical_completion_tokens + project.session_completion_tokens
                project.total_tokens = project.historical_total_tokens + project.session_tokens

        # Save to file (debounced)
        self._save_projects_to_file()

    def _handle_ping(self, client_socket: socket.socket, message: Dict[str, Any]):
        """Handle heartbeat ping"""
        project_id = message.get('project_id')

        if not project_id:
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if project:
                project.last_ping = time.time()
                if project.state == "crashed":
                    project.state = "active"

        pong = PongMessage()
        self._send_message(client_socket, pong.to_json())

    def _handle_disconnect(self, message: Dict[str, Any]):
        """Handle clean disconnect"""
        project_id = message.get('project_id')
        reason = message.get('reason', 'completed')

        if not project_id:
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if project:
                project.state = "completed" if reason == "completed" else "failed"
                project.disconnect_reason = reason
                project.ended_at = time.time()

    def _send_message(self, client_socket: socket.socket, message: str):
        """Send message to client"""
        try:
            client_socket.sendall((message + '\n').encode('utf-8'))
        except:
            pass

    def _send_error(self, client_socket: socket.socket, error: str):
        """Send error message to client"""
        error_msg = ErrorMessage(error=error)
        self._send_message(client_socket, error_msg.to_json())

    def _monitor_heartbeats(self):
        """Background thread to monitor heartbeats"""
        while self.running:
            current_time = time.time()
            timeout_threshold = self.ping_interval * self.ping_timeout_count

            with self.projects_lock:
                for project in self.projects.values():
                    if project.state == "active":
                        time_since_ping = current_time - project.last_ping
                        if time_since_ping > timeout_threshold:
                            project.state = "crashed"
                            project.ended_at = current_time

            time.sleep(self.ping_interval)


def main():
    """Main entry point"""
    config_path = None
    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    app = StatusServerApp(config_path=config_path)
    app.run()


if __name__ == '__main__':
    main()
