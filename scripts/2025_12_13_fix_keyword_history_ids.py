"""
Fix corrupted workflow_template_id values in keyword_history collection.

Issue: 8746 documents have workflow_template_id set to MongoDB ObjectId string
('693502def31fee1451de65a2') instead of the actual template ID ('tpl_019af71334a4').

This script:
1. Creates a backup of keyword_history collection
2. Handles duplicates by merging data (keeps highest weight, most recent dates)
3. Fixes the workflow_template_id values
4. Optionally cleans up unused templates

Usage:
    python scripts/2025_12_13_fix_keyword_history_ids.py --dry-run  # Preview changes
    python scripts/2025_12_13_fix_keyword_history_ids.py            # Execute fix
"""

import argparse
from datetime import datetime
from pymongo import MongoClient


def fix_keyword_history_ids(db_name: str = 'workflow_db', dry_run: bool = True):
    """Fix corrupted workflow_template_id values."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    print(f"{'[DRY RUN] ' if dry_run else ''}Fixing keyword_history in {db_name}...")
    print()

    # 1. Build mapping of ObjectId strings to actual template IDs
    print("=== Building template ID mapping ===")
    id_mapping = {}
    templates = list(db.workflow_templates.find())

    for template in templates:
        object_id_str = str(template['_id'])
        template_id = template.get('workflow_template_id')
        template_name = template.get('workflow_template_name')

        if template_id:
            id_mapping[object_id_str] = template_id
            print(f"  {object_id_str} -> {template_id} ({template_name})")

    print()

    # 2. Backup keyword_history before changes (skip if backup already exists from failed run)
    if not dry_run:
        # Check for existing backup from today
        existing_backups = [name for name in db.list_collection_names()
                          if name.startswith('keyword_history_backup_')]

        if existing_backups:
            print(f"=== Using existing backup: {existing_backups[-1]} ===")
            print(f"  (Found {len(existing_backups)} backup(s) from previous run)")
        else:
            backup_name = f"keyword_history_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            print(f"=== Creating backup: {backup_name} ===")

            pipeline = [{"$out": backup_name}]
            db.keyword_history.aggregate(pipeline)

            backup_count = db[backup_name].count_documents({})
            print(f"  Backed up {backup_count} documents")
        print()

    # 3. Analyze documents - find duplicates and non-duplicates
    print("=== Analyzing documents ===")
    total_docs = db.keyword_history.count_documents({})

    stats = {
        'duplicates': 0,
        'unique': 0,
        'merged': 0,
        'updated': 0,
        'deleted': 0
    }

    for old_id, new_id in id_mapping.items():
        old_docs = list(db.keyword_history.find({'workflow_template_id': old_id}))
        print(f"  Processing {len(old_docs)} docs with old ID: {old_id}")

        for old_doc in old_docs:
            # Check if a document with same key exists with new_id
            existing = db.keyword_history.find_one({
                'workflow_template_id': new_id,
                'step_id': old_doc.get('step_id'),
                'module_name': old_doc.get('module_name'),
                'keyword': old_doc.get('keyword')
            })

            if existing:
                stats['duplicates'] += 1
                # Merge: keep highest total_weight, most recent dates, prefer 'selected' source
                merged_data = merge_keyword_docs(existing, old_doc)

                if dry_run:
                    pass  # Just count
                else:
                    # Update the existing doc with merged data
                    db.keyword_history.update_one(
                        {'_id': existing['_id']},
                        {'$set': merged_data}
                    )
                    # Delete the old doc
                    db.keyword_history.delete_one({'_id': old_doc['_id']})
                    stats['merged'] += 1
                    stats['deleted'] += 1
            else:
                stats['unique'] += 1
                if dry_run:
                    pass  # Just count
                else:
                    # Simply update the workflow_template_id
                    db.keyword_history.update_one(
                        {'_id': old_doc['_id']},
                        {'$set': {'workflow_template_id': new_id}}
                    )
                    stats['updated'] += 1

    print()
    print(f"  Duplicates found: {stats['duplicates']}")
    print(f"  Unique docs to update: {stats['unique']}")

    if not dry_run:
        print(f"  Merged: {stats['merged']}")
        print(f"  Updated: {stats['updated']}")
        print(f"  Deleted: {stats['deleted']}")
    print()

    # 4. Verify fix
    if not dry_run:
        print("=== Verifying fix ===")

        for old_id in id_mapping.keys():
            remaining = db.keyword_history.count_documents({'workflow_template_id': old_id})
            if remaining > 0:
                print(f"  WARNING: {remaining} docs still have old ID {old_id}")
            else:
                print(f"  OK: No docs with old ID {old_id}")

        # Show final distribution
        print()
        print("=== Final distribution ===")
        final_total = db.keyword_history.count_documents({})
        print(f"  Total documents: {final_total} (was {total_docs})")

        unique_ids = db.keyword_history.distinct('workflow_template_id')
        for uid in unique_ids:
            count = db.keyword_history.count_documents({'workflow_template_id': uid})
            matches = any(t.get('workflow_template_id') == uid for t in templates)
            status = "OK" if matches else "ORPHAN"
            print(f"  {uid}: {count} documents [{status}]")

    print()
    print("=" * 50)
    print(f"{'[DRY RUN] ' if dry_run else ''}Fix complete!")
    print("=" * 50)


def merge_keyword_docs(existing: dict, old_doc: dict) -> dict:
    """Merge two keyword documents, keeping best values."""
    merged = {}

    # Keep highest total_weight
    merged['total_weight'] = max(
        existing.get('total_weight', 0),
        old_doc.get('total_weight', 0)
    )

    # Keep most recent last_used
    existing_last = existing.get('last_used')
    old_last = old_doc.get('last_used')
    if existing_last and old_last:
        merged['last_used'] = max(existing_last, old_last)
    else:
        merged['last_used'] = existing_last or old_last

    # Keep furthest expires date
    existing_exp = existing.get('expires')
    old_exp = old_doc.get('expires')
    if existing_exp and old_exp:
        merged['expires'] = max(existing_exp, old_exp)
    else:
        merged['expires'] = existing_exp or old_exp

    # Prefer 'selected' source over 'generated'
    if old_doc.get('source') == 'selected' or existing.get('source') == 'selected':
        merged['source'] = 'selected'
    else:
        merged['source'] = existing.get('source', 'generated')

    # Keep category if present
    merged['category'] = existing.get('category') or old_doc.get('category')

    return merged


def cleanup_unused_templates(db_name: str = 'workflow_db', dry_run: bool = True):
    """Remove templates that are not referenced by any collection."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Cleaning up unused templates in {db_name}...")
    print()

    templates = list(db.workflow_templates.find())
    unused = []

    for template in templates:
        template_id = template.get('workflow_template_id')
        template_name = template.get('workflow_template_name')

        # Check usage across all collections
        kh_count = db.keyword_history.count_documents({'workflow_template_id': template_id})
        ou_count = db.option_usage.count_documents({'workflow_template_id': template_id})
        wf_count = db.workflow_runs.count_documents({'workflow_template_id': template_id})
        wv_count = db.workflow_versions.count_documents({'workflow_template_id': template_id})

        total_usage = kh_count + ou_count + wf_count + wv_count

        print(f"Template: {template_id} ({template_name})")
        print(f"  keyword_history: {kh_count}, option_usage: {ou_count}, workflows: {wf_count}, versions: {wv_count}")

        if total_usage == 0:
            unused.append(template)
            print(f"  -> UNUSED, will delete")
        else:
            print(f"  -> IN USE")
        print()

    if unused:
        print(f"=== Removing {len(unused)} unused templates ===")
        for template in unused:
            template_id = template.get('workflow_template_id')
            if dry_run:
                print(f"  Would delete: {template_id}")
            else:
                db.workflow_templates.delete_one({'_id': template['_id']})
                print(f"  Deleted: {template_id}")
    else:
        print("No unused templates found.")


def main():
    parser = argparse.ArgumentParser(description='Fix keyword_history workflow_template_id values')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without saving')
    parser.add_argument('--db', default='workflow_db', help='Database name')
    parser.add_argument('--cleanup', action='store_true', help='Also cleanup unused templates')
    args = parser.parse_args()

    fix_keyword_history_ids(args.db, args.dry_run)

    if args.cleanup:
        cleanup_unused_templates(args.db, args.dry_run)


if __name__ == '__main__':
    main()
