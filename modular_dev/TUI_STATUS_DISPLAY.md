# TUI Status Display Architecture

## Overview

The status display now uses a **separate TUI process** that maintains a sticky header at the top of the terminal while the workflow continues to run normally in the main process.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  TUI Server Process (status_display_tui.py)        │
│  - Owns the terminal with Rich Live display        │
│  - Maintains sticky header at top                  │
│  - Listens for updates via socket                  │
│  - Never blocks workflow execution                 │
└─────────────────────────────────────────────────────┘
                        ▲
                        │ Socket (localhost:9876)
                        │ JSON messages
                        │
┌─────────────────────────────────────────────────────┐
│  Main Workflow Process (run_workflow.py)           │
│  ┌───────────────────────────────────────────────┐ │
│  │ StatusDisplay (status_display.py)            │ │
│  │ - IPC client                                 │ │
│  │ - Sends updates to TUI server                │ │
│  │ - Non-blocking                               │ │
│  └───────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────┐ │
│  │ WorkflowManager                              │ │
│  │ - Executes steps                             │ │
│  │ - Updates status via StatusDisplay           │ │
│  └───────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────┐ │
│  │ Modules (openai_call, select_from_list, etc)│ │
│  │ - Update status via StatusDisplay            │ │
│  └───────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────┘
```

## Communication Protocol

### Message Format
Messages are JSON objects sent over socket, newline-delimited:

```json
{"type": "duration", "value": 60}\n
{"type": "tones", "value": ["Energetic", "Confident"]}\n
{"type": "current_step", "step_id": "step1", "step_name": "Step 1: User Input"}\n
```

### Message Types

| Type | Fields | Description |
|------|--------|-------------|
| `duration` | `value` (int) | Set video duration |
| `tones` | `value` (list) | Set selected tones |
| `theme` | `value` (str) | Set theme |
| `brightness` | `value` (str) | Set brightness level |
| `visual_style` | `value` (str) | Set visual style |
| `motion_strength` | `value` (str) | Set motion strength |
| `aesthetic` | `title` (str), `description` (str) | Set aesthetic concept |
| `idea` | `title` (str), `visual` (str) | Set idea |
| `current_step` | `step_id` (str), `step_name` (str) | Set current step |
| `add_tokens` | `prompt_tokens` (int), `completion_tokens` (int), `total_tokens` (int) | Add token usage |
| `load_state` | `state` (dict) | Bulk load from resume |
| `shutdown` | - | Signal TUI to terminate |

## Startup Sequence

1. **Workflow starts** → `workflow_manager.py` calls `display.start()`
2. **IPC client launches TUI server** → `subprocess.Popen(['python', 'status_display_tui.py', '9876'])`
3. **TUI server starts** → Binds to `localhost:9876` and prints `TUI_READY:9876`
4. **IPC client waits for ready signal** → Reads stdout until `TUI_READY:` appears
5. **IPC client connects** → `socket.connect(('localhost', 9876))`
6. **TUI starts Live display** → Accepts connection and starts Rich Live display
7. **Workflow proceeds** → Updates sent via `_send_update()`

## Shutdown Sequence

1. **Workflow completes or fails** → `workflow_manager.py` calls `stop_status_display()`
2. **IPC client sends shutdown** → `{"type": "shutdown"}`
3. **TUI server exits** → Stops Live display and terminates
4. **IPC client closes socket** → `socket.close()`
5. **IPC client terminates subprocess** → `process.terminate()` (or `kill()` if needed)

## Benefits

✅ **True sticky header** - TUI owns the terminal, header stays at top
✅ **Non-blocking** - Workflow never waits for display updates
✅ **Clean separation** - Display logic isolated from workflow logic
✅ **Fail-safe** - If TUI fails, workflow continues without display
✅ **Extensible** - Easy to add more UI features (progress bars, logs, etc.)

## Error Handling

- **TUI fails to start**: Workflow continues without status display
- **Socket connection fails**: Updates silently ignored, workflow continues
- **TUI crashes**: Workflow continues, broken pipe handled gracefully
- **Workflow crashes**: TUI process auto-terminates when socket closes

## Files

- `engine/status_display_tui.py` - TUI server process
- `engine/status_display.py` - IPC client (rewired to use sockets)
- `engine/workflow_manager.py` - Starts/stops TUI lifecycle
- `modules/api/openai_call.py` - Sends token updates
- `modules/display/status_header.py` - Sends user selection updates

## Configuration

Default port: `9876`

To use a different port, modify `StatusDisplay.__init__()`:
```python
self.port = 9999  # Custom port
```

## Troubleshooting

**TUI not appearing:**
- Check if port 9876 is available
- Look for errors in stderr: `python run_workflow.py 2>errors.log`
- Verify `rich` library is installed: `pip install rich`

**Stuck at "Starting workflow":**
- TUI server may have failed to send `TUI_READY` signal
- Check timeout (5 seconds) in `status_display.py:start()`

**Display not updating:**
- Socket may be disconnected
- Check if TUI process is still running
- Verify JSON messages are valid (check logs)

## Future Enhancements

Possible additions:
- **Progress bars** for long-running steps
- **Log viewer** section below header
- **Interactive controls** (pause/resume workflow)
- **Multiple terminal support** (workflow in one terminal, TUI in another)
- **Web UI** (replace socket with HTTP/WebSocket)
