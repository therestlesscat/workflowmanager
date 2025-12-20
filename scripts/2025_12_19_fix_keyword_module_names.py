"""
Fix keyword_history documents with wrong module_name.

Issue: The save_selected mode was creating NEW records with module_name='update_selected_keywords'
instead of UPDATING existing records with module_name='save_keywords'.

This script:
1. Finds all documents with module_name='update_selected_keywords'
2. For each, checks if a duplicate exists with module_name='save_keywords'
3. If duplicate exists: merges them (sums total_weight, keeps most recent dates, sets source='selected')
4. If no duplicate: updates the module_name to 'save_keywords'
5. Deletes the old 'update_selected_keywords' record

Usage:
    python scripts/2025_12_19_fix_keyword_module_names.py --dry-run  # Preview changes
    python scripts/2025_12_19_fix_keyword_module_names.py            # Execute fix
"""

import argparse
from datetime import datetime
from pymongo import MongoClient


def fix_keyword_module_names(db_name: str = 'workflow_prod_db', dry_run: bool = True):
    """Fix keyword_history documents with wrong module_name."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    print(f"{'[DRY RUN] ' if dry_run else ''}Fixing keyword_history module_names in {db_name}...")
    print(f"Current time: {datetime.now().isoformat()}")
    print()

    # 1. Create backup if not dry run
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

    # 2. Find all documents with wrong module_name
    wrong_module_docs = list(db.keyword_history.find({'module_name': 'update_selected_keywords'}))
    print(f"=== Found {len(wrong_module_docs)} documents with module_name='update_selected_keywords' ===")
    print()

    if not wrong_module_docs:
        print("Nothing to fix!")
        return

    # 3. Process each document
    stats = {
        'merged': 0,
        'updated': 0,
        'deleted': 0,
        'total_weight_added': 0
    }

    for doc in wrong_module_docs:
        keyword = doc.get('keyword')
        step_id = doc.get('step_id')
        workflow_template_id = doc.get('workflow_template_id')

        # Check if duplicate exists with correct module_name
        existing = db.keyword_history.find_one({
            'workflow_template_id': workflow_template_id,
            'step_id': step_id,
            'module_name': 'save_keywords',
            'keyword': keyword
        })

        if existing:
            # Merge documents - sum total_weight
            merged = merge_docs(existing, doc)

            if dry_run:
                print(f"  MERGE: '{keyword}' - total_weight: {existing.get('total_weight', 0)} + {doc.get('total_weight', 0)} = {merged['total_weight']}")
            else:
                # Update existing with merged data
                db.keyword_history.update_one(
                    {'_id': existing['_id']},
                    {'$set': merged}
                )
                # Delete the wrong one
                db.keyword_history.delete_one({'_id': doc['_id']})

            stats['merged'] += 1
            stats['deleted'] += 1
            stats['total_weight_added'] += doc.get('total_weight', 0)
        else:
            # No duplicate - just update module_name
            if dry_run:
                print(f"  UPDATE: '{keyword}' - change module_name to 'save_keywords'")
            else:
                db.keyword_history.update_one(
                    {'_id': doc['_id']},
                    {'$set': {'module_name': 'save_keywords'}}
                )
            stats['updated'] += 1

    print()
    print("=== Summary ===")
    print(f"  Merged (duplicates found): {stats['merged']}")
    print(f"  Updated (no duplicate): {stats['updated']}")
    print(f"  Deleted: {stats['deleted']}")
    print(f"  Total weight added from merges: {stats['total_weight_added']}")
    print()

    # 4. Verify
    if not dry_run:
        print("=== Verification ===")
        remaining = db.keyword_history.count_documents({'module_name': 'update_selected_keywords'})
        print(f"  Remaining 'update_selected_keywords' docs: {remaining}")

        save_keywords_count = db.keyword_history.count_documents({'module_name': 'save_keywords'})
        print(f"  Total 'save_keywords' docs: {save_keywords_count}")

        selected_count = db.keyword_history.count_documents({
            'module_name': 'save_keywords',
            'source': 'selected'
        })
        print(f"  'save_keywords' with source='selected': {selected_count}")
        print()

    print("=" * 50)
    print(f"{'[DRY RUN] ' if dry_run else ''}Fix complete!")
    print("=" * 50)


def merge_docs(existing: dict, new_doc: dict) -> dict:
    """Merge two keyword documents, summing total_weight."""
    merged = {}

    # Sum total_weight
    merged['total_weight'] = existing.get('total_weight', 0) + new_doc.get('total_weight', 0)

    # Keep most recent last_used
    existing_last = existing.get('last_used')
    new_last = new_doc.get('last_used')
    if existing_last and new_last:
        # Handle both datetime and string formats
        if isinstance(existing_last, str):
            try:
                existing_last = datetime.fromisoformat(existing_last.replace('Z', '+00:00'))
            except:
                existing_last = None
        if isinstance(new_last, str):
            try:
                new_last = datetime.fromisoformat(new_last.replace('Z', '+00:00'))
            except:
                new_last = None

        if existing_last and new_last:
            merged['last_used'] = max(existing_last, new_last)
        else:
            merged['last_used'] = existing_last or new_last
    else:
        merged['last_used'] = existing_last or new_last or existing.get('last_used') or new_doc.get('last_used')

    # Keep furthest expires date
    existing_exp = existing.get('expires')
    new_exp = new_doc.get('expires')
    if existing_exp and new_exp:
        if isinstance(existing_exp, str):
            try:
                existing_exp = datetime.fromisoformat(existing_exp.replace('Z', '+00:00'))
            except:
                existing_exp = None
        if isinstance(new_exp, str):
            try:
                new_exp = datetime.fromisoformat(new_exp.replace('Z', '+00:00'))
            except:
                new_exp = None

        if existing_exp and new_exp:
            merged['expires'] = max(existing_exp, new_exp)
        else:
            merged['expires'] = existing_exp or new_exp
    else:
        merged['expires'] = existing_exp or new_exp or existing.get('expires') or new_doc.get('expires')

    # Always set source to 'selected' (since we're merging with a selected doc)
    merged['source'] = 'selected'

    # Keep category if present
    merged['category'] = new_doc.get('category') or existing.get('category')

    return merged


def main():
    parser = argparse.ArgumentParser(description='Fix keyword_history module_name values')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without saving')
    parser.add_argument('--db', default='workflow_prod_db', help='Database name')
    args = parser.parse_args()

    fix_keyword_module_names(args.db, args.dry_run)


if __name__ == '__main__':
    main()
