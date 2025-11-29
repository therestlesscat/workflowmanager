"""
Status Display Module - State container for workflow status

Stores workflow status (selections, tokens, current step) and notifies
OutputRouter when state changes.

Clean separation: StatusDisplay holds state, OutputRouter handles display.
"""

from typing import Optional, Dict, Any, Callable
import threading


def _safe_print(msg: str):
    """Print message safely, handling Unicode encoding issues on Windows"""
    try:
        print(msg)
    except UnicodeEncodeError:
        # Fall back to ASCII-safe printing
        print(msg.encode('ascii', errors='replace').decode('ascii'))


class StatusDisplay:
    """
    Status state container with change notification.

    Features:
    - Stores workflow status (duration, tones, aesthetic, etc.)
    - Tracks token usage (session and total)
    - Notifies registered callback on state changes
    - Thread-safe
    """

    def __init__(self):
        self.lock = threading.Lock()

        # Status data
        self.duration = None
        self.tones = []
        self.theme = None
        self.brightness = None
        self.visual_style = None
        self.motion_strength = None
        self.aesthetic_title = None
        self.aesthetic_description = None
        self.aesthetic_emotional_summary = None
        self.idea_title = None
        self.idea_visual = None
        self.idea_emotional_summary = None
        self.current_step = None
        self.current_step_name = None

        # Token tracking - per session
        self.session_prompt_tokens = 0
        self.session_completion_tokens = 0
        self.session_tokens = 0
        self.session_cached_tokens = 0

        # Token tracking - total (across all sessions/resumes)
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0
        self.total_cached_tokens = 0

        # Per-model token tracking (detailed breakdown)
        self.last_call_tokens = {"total": 0, "by_model": []}
        self.session_tokens_by_model = {"total": 0, "by_model": []}
        self.total_tokens_by_model = {"total": 0, "by_model": []}

        # Change notification callback
        self._on_change_callback: Optional[Callable[[], None]] = None

        # Status client forwarder (for centralized status server)
        self._status_client_forwarder = None

    def set_on_change(self, callback: Callable[[], None]):
        """
        Register callback to be called when state changes

        Args:
            callback: Function to call on state change (no arguments)
        """
        with self.lock:
            self._on_change_callback = callback

    def set_status_client_forwarder(self, status_client):
        """
        Register a status client to forward all updates to.
        Used for centralized status server integration.

        Args:
            status_client: StatusClientWrapper instance to forward updates to
        """
        with self.lock:
            self._status_client_forwarder = status_client
            _safe_print(f"StatusDisplay: Registered status client forwarder: {status_client}")

    def _notify_change(self):
        """Notify callback of state change"""
        if self._on_change_callback:
            try:
                self._on_change_callback()
            except Exception:
                # Don't let callback errors break workflow
                pass

    def start(self):
        """Start (compatibility - no-op for this version)"""
        pass

    def stop(self):
        """Stop (compatibility - no-op for this version)"""
        pass

    def update(self, force_print=False):
        """Update (compatibility - no-op for this version)"""
        pass

    def set_duration(self, duration: int):
        """Set video duration"""
        with self.lock:
            self.duration = duration
            if self._status_client_forwarder:
                _safe_print(f"StatusDisplay.set_duration: Forwarding duration={duration} to status client")
                self._status_client_forwarder.set_duration(duration)
            else:
                _safe_print(f"StatusDisplay.set_duration: No forwarder registered, duration={duration}")
        self._notify_change()

    def set_tones(self, tones: list):
        """Set selected emotional tones"""
        with self.lock:
            self.tones = tones if isinstance(tones, list) else [tones]
            if self._status_client_forwarder:
                self._status_client_forwarder.set_tones(self.tones)
        self._notify_change()

    def set_theme(self, theme: str):
        """Set selected theme"""
        with self.lock:
            self.theme = theme
            if self._status_client_forwarder:
                self._status_client_forwarder.set_theme(theme)
        self._notify_change()

    def set_brightness(self, brightness: str):
        """Set brightness level"""
        with self.lock:
            self.brightness = brightness
            if self._status_client_forwarder:
                self._status_client_forwarder.set_brightness(brightness)
        self._notify_change()

    def set_visual_style(self, style: str):
        """Set visual style"""
        with self.lock:
            self.visual_style = style
            if self._status_client_forwarder:
                self._status_client_forwarder.set_visual_style(style)
        self._notify_change()

    def set_motion_strength(self, strength: str):
        """Set motion strength"""
        with self.lock:
            self.motion_strength = strength
            if self._status_client_forwarder:
                self._status_client_forwarder.set_motion_strength(strength)
        self._notify_change()

    def set_aesthetic(self, title: str, description: str = None, emotional_summary: str = None):
        """Set selected aesthetic concept"""
        with self.lock:
            self.aesthetic_title = title
            self.aesthetic_description = description
            self.aesthetic_emotional_summary = emotional_summary
            if self._status_client_forwarder:
                self._status_client_forwarder.set_aesthetic(title, description, emotional_summary)
        self._notify_change()

    def set_idea(self, title: str, visual: str = None, emotional_summary: str = None):
        """Set selected idea"""
        with self.lock:
            self.idea_title = title
            self.idea_visual = visual
            self.idea_emotional_summary = emotional_summary
            if self._status_client_forwarder:
                self._status_client_forwarder.set_idea(title, visual, emotional_summary)
        self._notify_change()

    def set_current_step(self, step_id: str, step_name: str):
        """Set current workflow step"""
        with self.lock:
            self.current_step = step_id
            self.current_step_name = step_name
            if self._status_client_forwarder:
                self._status_client_forwarder.set_current_step(step_id, step_name)
        self._notify_change()

    def add_tokens(self, prompt_tokens: int, completion_tokens: int, total_tokens: int, model: str = "unknown", cached_tokens: int = 0):
        """Add token usage from an API call with per-model tracking"""
        _safe_print(f"add_tokens called: prompt={prompt_tokens}, completion={completion_tokens}, total={total_tokens}, cached={cached_tokens}, model={model}, forwarder={self._status_client_forwarder}")
        with self.lock:
            # Update simple counters
            self.session_prompt_tokens += prompt_tokens
            self.session_completion_tokens += completion_tokens
            self.session_tokens += total_tokens
            self.session_cached_tokens += cached_tokens
            self.total_prompt_tokens += prompt_tokens
            self.total_completion_tokens += completion_tokens
            self.total_tokens += total_tokens
            self.total_cached_tokens += cached_tokens

            # Update last call tokens
            self.last_call_tokens = {
                "total": total_tokens,
                "by_model": [{
                    "model": model,
                    "prompt": prompt_tokens,
                    "completion": completion_tokens,
                    "total": total_tokens,
                    "cached": cached_tokens
                }]
            }

            # NEW: Update session tokens by model
            self._add_to_token_dict(self.session_tokens_by_model, model, prompt_tokens, completion_tokens, total_tokens, cached_tokens)

            # NEW: Update total tokens by model
            self._add_to_token_dict(self.total_tokens_by_model, model, prompt_tokens, completion_tokens, total_tokens, cached_tokens)

            if self._status_client_forwarder:
                # Send new format to status client
                self._status_client_forwarder.add_tokens(
                    self.last_call_tokens,
                    self.session_tokens_by_model,
                    self.total_tokens_by_model
                )
        # Notify to update the display
        self._notify_change()

    def _add_to_token_dict(self, token_dict: dict, model: str, prompt_tokens: int, completion_tokens: int, total_tokens: int, cached_tokens: int = 0):
        """Helper to add tokens to a by-model dictionary"""
        # Find existing model entry or create new
        found = False
        for entry in token_dict["by_model"]:
            if entry["model"] == model:
                entry["prompt"] += prompt_tokens
                entry["completion"] += completion_tokens
                entry["total"] += total_tokens
                entry["cached"] = entry.get("cached", 0) + cached_tokens
                found = True
                break

        if not found:
            token_dict["by_model"].append({
                "model": model,
                "prompt": prompt_tokens,
                "completion": completion_tokens,
                "total": total_tokens,
                "cached": cached_tokens
            })

        # Update total
        token_dict["total"] = sum(e["total"] for e in token_dict["by_model"])

    def reset_session_tokens(self):
        """Reset session token counters (keeps total)"""
        with self.lock:
            self.session_prompt_tokens = 0
            self.session_completion_tokens = 0
            self.session_tokens = 0
            self.session_cached_tokens = 0
        self._notify_change()

    def reset_all_tokens(self):
        """Reset all token counters (session and total)"""
        with self.lock:
            self.session_prompt_tokens = 0
            self.session_completion_tokens = 0
            self.session_tokens = 0
            self.session_cached_tokens = 0
            self.total_prompt_tokens = 0
            self.total_completion_tokens = 0
            self.total_tokens = 0
            self.total_cached_tokens = 0
        self._notify_change()

    def disconnect(self, reason: str = "completed"):
        """Disconnect from status server (if connected)"""
        with self.lock:
            if self._status_client_forwarder:
                try:
                    self._status_client_forwarder.disconnect(reason=reason)
                except Exception as e:
                    _safe_print(f"Error disconnecting status client: {e}")

    def load_state(self, state_data: Dict[str, Any]):
        """Load status display state from workflow resume data"""
        if not isinstance(state_data, dict):
            return

        with self.lock:
            # Update all state fields
            self.duration = state_data.get('duration')
            self.tones = state_data.get('tones', [])
            self.theme = state_data.get('theme')
            self.brightness = state_data.get('brightness')
            self.visual_style = state_data.get('visual_style')
            self.motion_strength = state_data.get('motion_strength')
            self.aesthetic_title = state_data.get('aesthetic_title')
            self.aesthetic_description = state_data.get('aesthetic_description')
            self.aesthetic_emotional_summary = state_data.get('aesthetic_emotional_summary')
            self.idea_title = state_data.get('idea_title')
            self.idea_visual = state_data.get('idea_visual')
            self.idea_emotional_summary = state_data.get('idea_emotional_summary')
            self.total_prompt_tokens = state_data.get('total_prompt_tokens', 0)
            self.total_completion_tokens = state_data.get('total_completion_tokens', 0)
            self.total_tokens = state_data.get('total_tokens', 0)
            self.total_cached_tokens = state_data.get('total_cached_tokens', 0)
            # Restore per-model token tracking
            self.total_tokens_by_model = state_data.get('total_tokens_by_model', {"total": 0, "by_model": []})

        # Notify after loading all fields
        self._notify_change()

    def get_state(self) -> Dict[str, Any]:
        """Get current status display state for saving to workflow resume"""
        with self.lock:
            return {
                'duration': self.duration,
                'tones': self.tones,
                'theme': self.theme,
                'brightness': self.brightness,
                'visual_style': self.visual_style,
                'motion_strength': self.motion_strength,
                'aesthetic_title': self.aesthetic_title,
                'aesthetic_description': self.aesthetic_description,
                'aesthetic_emotional_summary': self.aesthetic_emotional_summary,
                'idea_title': self.idea_title,
                'idea_visual': self.idea_visual,
                'idea_emotional_summary': self.idea_emotional_summary,
                'total_prompt_tokens': self.total_prompt_tokens,
                'total_completion_tokens': self.total_completion_tokens,
                'total_tokens': self.total_tokens,
                'total_cached_tokens': self.total_cached_tokens,
                'total_tokens_by_model': self.total_tokens_by_model
            }


# Global instance
_status_display: Optional[StatusDisplay] = None


def get_status_display() -> StatusDisplay:
    """Get or create the global status display instance"""
    global _status_display
    if _status_display is None:
        _status_display = StatusDisplay()
    return _status_display


def start_status_display():
    """Start the global status display"""
    display = get_status_display()
    display.start()


def stop_status_display():
    """Stop the global status display"""
    display = get_status_display()
    display.stop()
