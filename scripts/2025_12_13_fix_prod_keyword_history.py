"""
Fix orphan keyword_history documents in workflow_prod_db.

Issue: 355 documents have workflow_template_id='693502def31fee1451de65a2' which
is an ObjectId from workflow_db (dev), not from prod. These need to be migrated
to the correct prod template.

Also cleans up the orphan template with no name.

Usage:
    python scripts/2025_12_13_fix_prod_keyword_history.py --dry-run
    python scripts/2025_12_13_fix_prod_keyword_history.py
"""

import argparse
from datetime import datetime
from pymongo import MongoClient


def fix_prod_db(dry_run: bool = True):
    """Fix orphan documents in workflow_prod_db."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client['workflow_prod_db']

    print(f"{'[DRY RUN] ' if dry_run else ''}Fixing workflow_prod_db...")
    print()

    # The orphan ID from dev database
    ORPHAN_ID = '693502def31fee1451de65a2'
    # The correct prod template ID
    CORRECT_ID = 'tpl_019afb0cf14777f0a15063293ede7662'

    # 1. Backup if not dry run
    if not dry_run:
        existing_backups = [name for name in db.list_collection_names()
                          if name.startswith('keyword_history_backup_')]
        if existing_backups:
            print(f"=== Using existing backup: {existing_backups[-1]} ===")
        else:
            backup_name = f"keyword_history_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            print(f"=== Creating backup: {backup_name} ===")
            db.keyword_history.aggregate([{"$out": backup_name}])
            print(f"  Backed up {db[backup_name].count_documents({})} documents")
        print()

    # 2. Count orphan documents
    orphan_count = db.keyword_history.count_documents({'workflow_template_id': ORPHAN_ID})
    print(f"=== Found {orphan_count} orphan documents ===")
    print(f"  Orphan ID: {ORPHAN_ID}")
    print(f"  Target ID: {CORRECT_ID}")
    print()

    # 3. Process orphan documents - handle duplicates
    stats = {'merged': 0, 'updated': 0, 'deleted': 0}

    orphan_docs = list(db.keyword_history.find({'workflow_template_id': ORPHAN_ID}))
    print(f"=== Processing {len(orphan_docs)} orphan documents ===")

    for doc in orphan_docs:
        # Check if duplicate exists with correct ID
        existing = db.keyword_history.find_one({
            'workflow_template_id': CORRECT_ID,
            'step_id': doc.get('step_id'),
            'module_name': doc.get('module_name'),
            'keyword': doc.get('keyword')
        })

        if existing:
            # Merge and delete orphan
            merged = merge_docs(existing, doc)
            if not dry_run:
                db.keyword_history.update_one({'_id': existing['_id']}, {'$set': merged})
                db.keyword_history.delete_one({'_id': doc['_id']})
            stats['merged'] += 1
            stats['deleted'] += 1
        else:
            # Just update the ID
            if not dry_run:
                db.keyword_history.update_one(
                    {'_id': doc['_id']},
                    {'$set': {'workflow_template_id': CORRECT_ID}}
                )
            stats['updated'] += 1

    print(f"  Merged: {stats['merged']}")
    print(f"  Updated: {stats['updated']}")
    print(f"  Deleted: {stats['deleted']}")
    print()

    # 4. Clean up orphan template
    print("=== Cleaning up orphan template ===")
    orphan_template = db.workflow_templates.find_one({'workflow_template_name': None})
    if orphan_template:
        template_id = orphan_template.get('workflow_template_id')
        # Check if it's used anywhere
        kh_usage = db.keyword_history.count_documents({'workflow_template_id': template_id})
        ou_usage = db.option_usage.count_documents({'workflow_template_id': template_id})

        print(f"  Template: {template_id}")
        print(f"  Usage: keyword_history={kh_usage}, option_usage={ou_usage}")

        if kh_usage == 0 and ou_usage == 0:
            if dry_run:
                print(f"  Would delete orphan template: {template_id}")
            else:
                db.workflow_templates.delete_one({'_id': orphan_template['_id']})
                print(f"  Deleted orphan template: {template_id}")
        else:
            print(f"  Template is in use, not deleting")
    else:
        print("  No orphan template found")
    print()

    # 5. Verify
    if not dry_run:
        print("=== Verification ===")
        remaining = db.keyword_history.count_documents({'workflow_template_id': ORPHAN_ID})
        print(f"  Remaining orphan docs: {remaining}")

        total = db.keyword_history.count_documents({})
        print(f"  Total keyword_history: {total}")

        templates = db.workflow_templates.count_documents({})
        print(f"  Total templates: {templates}")

    print()
    print("=" * 50)
    print(f"{'[DRY RUN] ' if dry_run else ''}Fix complete!")
    print("=" * 50)


def merge_docs(existing: dict, orphan: dict) -> dict:
    """Merge two keyword documents, keeping best values."""
    merged = {}

    merged['total_weight'] = max(
        existing.get('total_weight', 0),
        orphan.get('total_weight', 0)
    )

    existing_last = existing.get('last_used')
    orphan_last = orphan.get('last_used')
    if existing_last and orphan_last:
        merged['last_used'] = max(existing_last, orphan_last)
    else:
        merged['last_used'] = existing_last or orphan_last

    existing_exp = existing.get('expires')
    orphan_exp = orphan.get('expires')
    if existing_exp and orphan_exp:
        merged['expires'] = max(existing_exp, orphan_exp)
    else:
        merged['expires'] = existing_exp or orphan_exp

    if orphan.get('source') == 'selected' or existing.get('source') == 'selected':
        merged['source'] = 'selected'
    else:
        merged['source'] = existing.get('source', 'generated')

    merged['category'] = existing.get('category') or orphan.get('category')

    return merged


def main():
    parser = argparse.ArgumentParser(description='Fix orphan keyword_history in workflow_prod_db')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without saving')
    args = parser.parse_args()

    fix_prod_db(args.dry_run)


if __name__ == '__main__':
    main()
