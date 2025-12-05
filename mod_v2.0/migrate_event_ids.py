"""
Migrate old event IDs to UUID v7 format for proper chronological sorting.

Old format: evt_xxxxxxxxxxxx (12 hex chars)
New format: evt_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx (32 hex chars, UUID v7)
"""
from modular.api.database_provider import DatabaseProvider
from datetime import datetime
import time
import os

def migrate_event_ids():
    db = DatabaseProvider()

    # Get all events sorted by timestamp
    events = list(db.events.find({}).sort('timestamp', 1))
    print(f'Found {len(events)} total events to migrate')

    # Build old_id -> new_id mapping
    base_time = time.time() - (len(events) * 0.01)
    id_mapping = {}

    for i, evt in enumerate(events):
        old_id = evt['event_id']

        # Skip if already UUID v7 format (32 hex chars after evt_)
        if len(old_id) > 20:  # evt_ + 32 chars = 36
            id_mapping[old_id] = old_id  # Keep same
            continue

        # Generate UUID v7 based on position
        event_time_ms = int((base_time + i * 0.01) * 1000)
        rand_a = int.from_bytes(os.urandom(2), 'big') & 0x0FFF
        rand_b = int.from_bytes(os.urandom(8), 'big') & 0x3FFFFFFFFFFFFFFF
        uuid_int = (event_time_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0x2 << 62) | rand_b
        new_id = f'evt_{format(uuid_int, "032x")}'

        id_mapping[old_id] = new_id

    # Count how many need updating
    needs_update = sum(1 for old, new in id_mapping.items() if old != new)
    print(f'Events needing new IDs: {needs_update}')

    # Update events
    updated_events = 0
    for old_id, new_id in id_mapping.items():
        if old_id != new_id:
            result = db.events.update_one(
                {'event_id': old_id},
                {'$set': {'event_id': new_id}}
            )
            if result.modified_count > 0:
                updated_events += 1

    print(f'Updated {updated_events} events')

    # Update branch parent_event_id references
    branches = list(db.branches.find({'parent_event_id': {'$ne': None}}))
    print(f'\nFound {len(branches)} branches with parent_event_id')

    updated_branches = 0
    for branch in branches:
        old_parent_id = branch.get('parent_event_id')
        if old_parent_id and old_parent_id in id_mapping:
            new_parent_id = id_mapping[old_parent_id]
            if old_parent_id != new_parent_id:
                result = db.branches.update_one(
                    {'branch_id': branch['branch_id']},
                    {'$set': {'parent_event_id': new_parent_id}}
                )
                if result.modified_count > 0:
                    updated_branches += 1
                    print(f'  Updated branch {branch["branch_id"]}: {old_parent_id} -> {new_parent_id}')

    print(f'\nUpdated {updated_branches} branches')
    print('\nMigration complete!')

    db.close()

if __name__ == '__main__':
    migrate_event_ids()
