"""
Fix event ordering in existing workflow by regenerating event_ids.

Events are re-assigned new UUID v7 IDs based on their logical execution order.
For events with the same timestamp, ordering is determined by:
1. Workflow step/module order
2. Logical constraints (MODULE_STARTED before MODULE_COMPLETED for same module)
3. Sequential module execution (module N completes before module N+1 starts)
"""
from server.api.database_provider import DatabaseProvider, uuid7_str, EventType
import json
import os


def load_workflow_module_order(workflow_path: str) -> dict:
    """
    Load workflow definition and build module order mapping.

    Returns dict: {step_id: [module_names in order]}
    """
    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    workflow_dir = os.path.dirname(os.path.abspath(workflow_path))

    module_order = {}
    for step in workflow.get('steps', []):
        # Handle $ref for step files
        if '$ref' in step:
            step_path = os.path.join(workflow_dir, step['$ref'])
            with open(step_path, 'r', encoding='utf-8') as f:
                step = json.load(f)

        step_id = step.get('step_id')
        if not step_id:
            continue

        modules = []
        for mod in step.get('modules', []):
            # Module name is either explicit 'name' or derived from 'module_id'
            name = mod.get('name') or mod.get('module_id', '').split('.')[-1]
            modules.append(name)

        module_order[step_id] = modules

    return module_order


def get_event_sort_key(event: dict, module_order: dict) -> tuple:
    """
    Generate a sort key for an event based on logical execution order.

    Returns tuple: (timestamp, step_order, module_order, event_type_order)
    """
    timestamp = event.get('timestamp')
    step_id = event.get('step_id', '')
    module_name = event.get('module_name', '')
    event_type = event.get('event_type', '')

    # Step order (workflow steps are executed in order)
    # For now, use step_id alphabetically - could be improved with workflow definition
    step_order = step_id

    # Module order within step
    if step_id in module_order:
        try:
            mod_idx = module_order[step_id].index(module_name)
        except ValueError:
            # Module not found - could be api.llm or other generic name
            # Try matching module_id suffix
            mod_idx = 999
            for i, m in enumerate(module_order[step_id]):
                if m in module_name or module_name in m:
                    mod_idx = i
                    break
    else:
        mod_idx = 0

    # Event type order within a module:
    # MODULE_STARTED (0) < INTERACTION_REQUESTED (1) < INTERACTION_RESPONSE (2) < MODULE_COMPLETED (3) < MODULE_ERROR (4)
    # STEP_STARTED (-1) < modules < STEP_COMPLETED (999)
    event_type_order = {
        EventType.STEP_STARTED.value: -1,
        EventType.MODULE_STARTED.value: 0,
        EventType.INTERACTION_REQUESTED.value: 1,
        EventType.INTERACTION_RESPONSE.value: 2,
        EventType.MODULE_COMPLETED.value: 3,
        EventType.MODULE_ERROR.value: 4,
        EventType.STEP_COMPLETED.value: 999,
        # Other events
        EventType.WORKFLOW_CREATED.value: -10,
        EventType.WORKFLOW_RESUMED.value: -9,
        EventType.JUMP_REQUESTED.value: -2,
        EventType.RETRY_REQUESTED.value: -2,
        EventType.WORKFLOW_COMPLETED.value: 1000,
        EventType.WORKFLOW_ERROR.value: 1001,
    }.get(event_type, 500)

    return (timestamp, step_order, mod_idx, event_type_order)


def fix_workflow_event_order(workflow_run_id: str, workflow_path: str = None):
    """
    Fix event ordering for a workflow by regenerating event_ids.

    Args:
        workflow_run_id: Workflow ID to fix
        workflow_path: Path to workflow JSON (for module order). If None, uses workflow's stored path.
    """
    db = DatabaseProvider()

    # Get workflow path if not provided
    if workflow_path is None:
        workflow = db.get_workflow(workflow_run_id)
        workflow_path = workflow.get('workflow_path')
        if not workflow_path:
            print("ERROR: No workflow_path found. Please provide it as argument.")
            return

    print(f"Loading module order from: {workflow_path}")
    module_order = load_workflow_module_order(workflow_path)
    print(f"Found {len(module_order)} steps with module orders")
    for step_id, modules in module_order.items():
        print(f"  {step_id}: {len(modules)} modules")

    # Get all events
    events = list(db.events.find({'workflow_run_id': workflow_run_id}))
    print(f'\nTotal events to fix: {len(events)}')

    # Sort events by logical execution order
    events.sort(key=lambda e: get_event_sort_key(e, module_order))

    # Build old_id -> new_id mapping
    id_mapping = {}

    print("\nGenerating new event IDs in logical order...")
    for i, evt in enumerate(events):
        old_id = evt['event_id']
        new_id = f'evt_{uuid7_str()}'
        id_mapping[old_id] = new_id

        if i < 5 or i >= len(events) - 3:
            step = evt.get('step_id', '?')[:15]
            module = evt.get('module_name', '?')[:20]
            etype = evt.get('event_type', '?')[:20]
            print(f'{i+1}. {step:15} | {module:20} | {etype:20}')
        elif i == 5:
            print('...')

    # Update events with new IDs
    print(f'\nUpdating {len(events)} events...')
    updated = 0
    for old_id, new_id in id_mapping.items():
        result = db.events.update_one(
            {'event_id': old_id},
            {'$set': {'event_id': new_id}}
        )
        if result.modified_count > 0:
            updated += 1

    print(f'Updated {updated} events')

    # Update branch lineage cutoff references
    branches = list(db.branches.find({'workflow_run_id': workflow_run_id}))
    print(f'\nUpdating {len(branches)} branches...')

    branch_updates = 0
    for branch in branches:
        lineage = branch.get('lineage', [])
        updated_lineage = []
        needs_update = False

        for entry in lineage:
            old_cutoff = entry.get('cutoff_event_id')
            if old_cutoff and old_cutoff in id_mapping:
                new_cutoff = id_mapping[old_cutoff]
                updated_lineage.append({
                    'branch_id': entry['branch_id'],
                    'cutoff_event_id': new_cutoff
                })
                needs_update = True
                print(f'  Branch {branch["branch_id"][:20]}...: cutoff {old_cutoff[:20]}... -> {new_cutoff[:20]}...')
            else:
                updated_lineage.append(entry)

        if needs_update:
            db.branches.update_one(
                {'branch_id': branch['branch_id']},
                {'$set': {'lineage': updated_lineage}}
            )
            branch_updates += 1

    print(f'Updated {branch_updates} branches')

    # Verify ordering is now correct
    print('\nVerifying new ordering...')
    new_events = list(db.events.find({'workflow_run_id': workflow_run_id}).sort('event_id', 1))

    # Check music_generation step specifically
    music_events = [e for e in new_events if e.get('step_id') == 'music_generation']
    print(f'\nMusic generation events in new order ({len(music_events)} total):')
    for evt in music_events[:20]:
        print(f'  {evt["event_id"][:25]}... | {evt.get("event_type"):25} | {evt.get("module_name", "?")}')

    # Verify transform.concat_arrays completes before select_music_option starts
    concat_completed = None
    select_started = None
    for evt in music_events:
        if evt.get('module_name') == 'transform.concat_arrays' and evt.get('event_type') == 'module_completed':
            concat_completed = evt['event_id']
        if evt.get('module_name') == 'select_music_option' and evt.get('event_type') == 'module_started':
            if select_started is None:
                select_started = evt['event_id']

    print(f'\nVerification:')
    print(f'  transform.concat_arrays MODULE_COMPLETED: {concat_completed[:30] if concat_completed else "NOT FOUND"}')
    print(f'  select_music_option MODULE_STARTED: {select_started[:30] if select_started else "NOT FOUND"}')

    if concat_completed and select_started:
        if concat_completed < select_started:
            print('  [OK] Correct order: concat_arrays completes BEFORE select_music_option starts')
        else:
            print('  [ERROR] Wrong order: select_music_option starts BEFORE concat_arrays completes!')

    db.close()
    print('\nDone!')


if __name__ == '__main__':
    import sys
    workflow_run_id = sys.argv[1] if len(sys.argv) > 1 else 'wf_0768dfd01473'
    workflow_path = sys.argv[2] if len(sys.argv) > 2 else None
    fix_workflow_event_order(workflow_run_id, workflow_path)
