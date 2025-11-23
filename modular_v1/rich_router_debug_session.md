# Rich Router Status Panel Issue - Debug Session

## Problem
Rich router (`--rich` flag) status panel shows only timestamp and "No selections yet" instead of showing resumed workflow data (duration, tones, theme, brightness, etc.) that was properly saved in workflow_state.json.

## What We Know (Confirmed)
1. ✅ Workflow state IS being saved correctly in workflow_state.json with all the selection data
2. ✅ workflow_manager IS calling `display.load_state(extracted_state)` on resume
3. ✅ After load_state, the StatusDisplay instance HAS the correct values (duration=15, tones=['Gratitude'])
4. ✅ The StatusDisplay singleton instance IDs MATCH between RichRouter and workflow_manager (in pairs)
5. ✅ `display.load_state()` IS calling `_notify_change()`
6. ✅ `_notify_change()` IS calling the registered callback
7. ❌ BUT: `_on_status_change()` in RichRouter is NOT receiving the callback

## Root Cause Found
**Multiple RichRouter instances are being created with DIFFERENT StatusDisplay instances!**

From logs:
```
[DEBUG] RichRouter.__init__: status_display instance ID = 1472631047568
[DEBUG] Loading state into display instance ID = 1472631047568
[DEBUG] RichRouter.__init__: status_display instance ID = 2493464151440
[DEBUG] Loading state into display instance ID = 2493464151440
[DEBUG] RichRouter.__init__: status_display instance ID = 1999810172240
[DEBUG] Loading state into display instance ID = 1999810172240
```

Within a SINGLE run, RichRouter.__init__ is being called 3 times with 3 different StatusDisplay instances.

## Where get_rich_router() is Called
1. run_workflow.py:187 - router = get_rich_router()
2. execution_context.py:94 - self.router = get_rich_router() (called for EVERY module execution)

## Debug Added (Current State)
Added extensive debug logging:
- rich_router.py:__init__ - logs status_display instance ID
- rich_router.py:get_rich_router() - logs whether creating new or returning existing
- rich_router.py:_on_status_change() - logs when callback triggered
- rich_router.py:_build_status_lines() - logs status_display values
- status_display.py:_notify_change() - logs callback execution
- workflow_manager.py:load_state() - logs instance ID and values

## Next Steps
Run workflow with latest debug to see if singleton is being reset or module reloaded.

## Test Command
python run_workflow.py --workflow-template <path> --project-folder D:\openai\test5 --rich

Then check:
grep -E "get_rich_router called|Creating new|Returning existing" D:\openai\test5\ws\workflow_log.txt | tail -50
