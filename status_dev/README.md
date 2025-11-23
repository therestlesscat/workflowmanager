# Centralized Status Server

A standalone status monitoring server that displays real-time status of multiple workflow processes in a single terminal window.

## Overview

The centralized status server allows you to monitor multiple workflow executions from a single status panel. Each workflow registers with the server and sends status updates, which are displayed in organized panels with automatic crash detection.

```
┌─────────────────────────────────────────────────────────┐
│  Status Server (Terminal 1)                             │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ● ACTIVE | ID: abc123                             │  │
│  │ OMS Video Generator                                │  │
│  │ Folder: D:\project1                                │  │
│  │ Duration: 60s | Theme: Courage / Action            │  │
│  │ Current: Step 3: Video Prompt Generation           │  │
│  ├───────────────────────────────────────────────────┤  │
│  │ ● ACTIVE | ID: def456                             │  │
│  │ CC Workflow                                        │  │
│  │ Folder: D:\project2                                │  │
│  │ Duration: 15s | Theme: Love / Connection           │  │
│  │ Current: Step 5: Image Generation                  │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  Workflow Terminals (Terminal 2, 3, ...)                │
│  $ python modular/run_workflow.py \                     │
│      --workflow-template workflow_v2.json \              │
│      --project-folder D:\project1 \                      │
│      --status-port 9876                                  │
│                                                          │
│  [Workflow logs and execution...]                       │
└─────────────────────────────────────────────────────────┘
```

## Features

✅ **Multi-Project Monitoring** - Monitor multiple workflows in one place
✅ **Automatic Crash Detection** - Detects when workflows hang or crash
✅ **Real-Time Updates** - See progress as it happens
✅ **Optional** - Workflows work fine without the server
✅ **Graceful Degradation** - If server is down, workflows continue normally
✅ **Heartbeat Monitoring** - Automatic ping/pong for liveness detection

## Quick Start

### 1. Start the Status Server

```bash
# Terminal 1: Start status server
cd D:\openai
python status/run_status_server.py
```

Output:
```
Status server started on port 9876
Ping interval: 10s, Timeout after 3 missed pings
Type 'help' for available commands

> _
```

The server is now running and waiting for commands and workflow connections.

### 2. Run Workflows with Status Port

```bash
# Terminal 2: Run first workflow
python modular/run_workflow.py \
    --workflow-template modular/workflows/oms/workflow_v2.json \
    --project-folder D:\project1 \
    --status-port 9876

# Terminal 3: Run second workflow
python modular/run_workflow.py \
    --workflow-template modular/workflows/cc/workflow_cc_v2.json \
    --project-folder D:\project2 \
    --status-port 9876
```

Both workflows will appear in the status server window!

### 3. Run Without Status Server (Optional)

Workflows work fine without the status server:

```bash
# Server not needed - workflow runs normally
python modular/run_workflow.py \
    --workflow-template modular/workflows/oms/workflow_v2.json \
    --project-folder D:\project1
```

If `--status-port` is provided but server is not running, workflow logs:
```
Status server not available on port 9876, continuing without status display
```

## Configuration

Edit `status/status_config.json`:

```json
{
  "port": 9876,
  "ping_interval_seconds": 10,
  "ping_timeout_count": 3,
  "max_projects": 50
}
```

- **port**: TCP port for server to listen on
- **ping_interval_seconds**: How often workflows ping the server (seconds)
- **ping_timeout_count**: Number of missed pings before marking as crashed
- **max_projects**: Maximum number of concurrent project connections

**Crash Detection:**
Timeout = `ping_interval_seconds × ping_timeout_count`
Default: 10s × 3 = 30 seconds of no response → marked as crashed

## Protocol

Communication uses JSON messages over TCP socket, newline-delimited.

### Registration

**Client → Server:**
```json
{"type": "register", "project_folder": "D:\\project1", "workflow_name": "OMS Video Generator"}
```

**Server → Client:**
```json
{"type": "registered", "project_id": "abc123", "ping_interval_seconds": 10, "ping_timeout_count": 3}
```

### Status Update

**Client → Server:**
```json
{"type": "update", "project_id": "abc123", "updates": {"duration": 60, "theme": "Courage / Action", "current_step_name": "Step 3"}}
```

### Heartbeat

**Client → Server (every 10s):**
```json
{"type": "ping", "project_id": "abc123"}
```

**Server → Client:**
```json
{"type": "pong"}
```

### Disconnect

**Client → Server:**
```json
{"type": "disconnect", "project_id": "abc123", "reason": "completed"}
```

Reasons: `"completed"`, `"failed"`, `"cancelled"`

## Status Indicators

- **[green]● ACTIVE[/green]** - Workflow running normally
- **[red]⚠ CRASHED[/red]** - No ping received for 30+ seconds
- **[blue]✓ COMPLETED[/blue]** - Workflow finished successfully

Crashed and completed projects remain visible in the status panel until manually cleared using commands.

## Files

- `status_server.py` - Main server process
- `status_client.py` - Client library used by workflows
- `status_protocol.py` - Message definitions
- `status_config.json` - Server configuration
- `run_status_server.py` - Launcher script

## Architecture

```
┌─────────────────────────────────────┐
│  Status Server (status_server.py)  │
│  - Listens on port 9876             │
│  - Accepts multiple connections     │
│  - Displays status panels           │
│  - Monitors heartbeats              │
└─────────────────────────────────────┘
            ▲
            │ Socket (localhost:9876)
            │ JSON messages
            ├──────────┬──────────┐
            │          │          │
┌───────────┴───┐  ┌───┴────┐  ┌─┴────────┐
│  Workflow 1   │  │ Flow 2 │  │ Flow 3  │
│  (client.py)  │  │        │  │         │
└───────────────┘  └────────┘  └─────────┘
```

Each workflow:
1. Connects to server on startup (if `--status-port` provided)
2. Registers and receives project ID
3. Sends status updates as workflow progresses
4. Sends heartbeat pings every 10s
5. Disconnects on completion/failure

Server:
1. Accepts connections and assigns project IDs
2. Displays all projects in real-time UI
3. Monitors for missed pings
4. Marks projects as crashed after timeout

## Troubleshooting

**Server won't start:**
```
Error: Address already in use
```
→ Port 9876 is in use. Change port in `status_config.json` or kill process using port.

**Workflow not appearing in status server:**
```
Status server not available on port 9876
```
→ Ensure status server is running first, or check port number matches.

**Workflow marked as CRASHED but still running:**
→ Network latency or server overload causing ping timeouts. Increase `ping_interval_seconds` in config.

**Server shows old completed projects:**
→ Use commands to clear: `clear completed`, `clear crashed`, or `clear all`

## Commands

The status server includes a command interface for managing displayed projects:

### Available Commands

Type commands at the `>` prompt while the status server is running:

- **`help`** - Display all available commands
- **`clear completed`** - Remove all completed projects from display
- **`clear crashed`** - Remove all crashed projects from display
- **`clear all`** - Remove all completed AND crashed projects
- **`remove <id|#>`** - Remove project by ID (first 8 chars) OR position number
- **`list`** - Show table of all projects with IDs and states

### Examples

```bash
# Clear all completed projects
> clear completed
✓ Cleared 3 completed project(s)

# Remove specific project by ID
> remove 68b274a9
✓ Removed project 68b274a9

# Remove project by position number (shown as #1, #2, etc. in panel titles)
> remove 1
✓ Removed project #1 (abc12345)

# List all projects with their IDs
> list
┌──────────┬─────────────┬──────────┐
│ ID       │ Folder      │ State    │
├──────────┼─────────────┼──────────┤
│ 68b274a9 │ D:\test7    │ active   │
│ abc12345 │ D:\project2 │ completed│
└──────────┴─────────────┴──────────┘

# See all available commands
> help
```

**Note:**
- Each project panel shows a position number (`#1`, `#2`, etc.) and ID prefix for easy reference
- You can remove by either: `remove 1` (position) or `remove 68b274a9` (ID prefix)
- The `>` prompt appears below the status display - type commands there

## Planned Enhancements

- [ ] Scrollable view for 50+ projects
- [ ] Per-project log tail viewer
- [ ] Filter by status (active/crashed/completed)
- [ ] Export status snapshot to JSON
- [ ] Web UI version (HTTP instead of terminal)

## Example Session

```bash
# Terminal 1: Start server
$ python status/run_status_server.py
Status server started on port 9876
Ping interval: 10s, Timeout after 3 missed pings
Press Ctrl+C to stop

# Terminal 2: Run workflow 1
$ python modular/run_workflow.py --workflow-template workflow_v2.json --project-folder D:\p1 --status-port 9876
Connected to status server on port 9876
Starting workflow: OMS Video Generator
...

# Terminal 3: Run workflow 2
$ python modular/run_workflow.py --workflow-template workflow_cc_v2.json --project-folder D:\p2 --status-port 9876
Connected to status server on port 9876
Starting workflow: CC Workflow
...

# Status server now shows both projects updating in real-time!
```

## Credits

Built for the OpenAI workflow engine to enable better monitoring of parallel workflow execution.
