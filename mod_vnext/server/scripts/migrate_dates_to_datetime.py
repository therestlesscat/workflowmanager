"""
Migrate ISO string dates to MongoDB Date objects in keyword_history collection.

This enables native MongoDB date operations like $dateSubtract with $$NOW.

Usage:
    python scripts/migrate_dates_to_datetime.py --dry-run  # Preview changes
    python scripts/migrate_dates_to_datetime.py            # Execute migration
"""

import argparse
from datetime import datetime
from pymongo import MongoClient


def migrate_dates(db_name: str, dry_run: bool = True):
    """Migrate ISO string dates to datetime objects."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]
    collection = db.keyword_history

    print(f"{'[DRY RUN] ' if dry_run else ''}Migrating dates in {db_name}.keyword_history...")

    # Find documents with string dates
    total = collection.count_documents({})
    string_dates = collection.count_documents({
        "$or": [
            {"last_used": {"$type": "string"}},
            {"expires": {"$type": "string"}}
        ]
    })

    print(f"Total documents: {total}")
    print(f"Documents with string dates: {string_dates}")

    if string_dates == 0:
        print("No string dates to migrate.")
        return

    # Process in batches
    updated = 0
    errors = 0

    cursor = collection.find({
        "$or": [
            {"last_used": {"$type": "string"}},
            {"expires": {"$type": "string"}}
        ]
    })

    for doc in cursor:
        try:
            update = {}

            # Convert last_used
            last_used = doc.get('last_used')
            if isinstance(last_used, str):
                try:
                    update['last_used'] = datetime.fromisoformat(last_used)
                except ValueError:
                    print(f"  Warning: Invalid last_used format: {last_used}")

            # Convert expires
            expires = doc.get('expires')
            if isinstance(expires, str):
                try:
                    update['expires'] = datetime.fromisoformat(expires)
                except ValueError:
                    print(f"  Warning: Invalid expires format: {expires}")

            if update:
                if not dry_run:
                    collection.update_one(
                        {'_id': doc['_id']},
                        {'$set': update}
                    )
                updated += 1

        except Exception as e:
            print(f"  Error processing doc {doc.get('_id')}: {e}")
            errors += 1

    print()
    print("=" * 50)
    print(f"{'[DRY RUN] ' if dry_run else ''}Migration Summary")
    print("=" * 50)
    print(f"Documents updated: {updated}")
    print(f"Errors: {errors}")

    # Verify
    if not dry_run:
        remaining = collection.count_documents({
            "$or": [
                {"last_used": {"$type": "string"}},
                {"expires": {"$type": "string"}}
            ]
        })
        print(f"Remaining string dates: {remaining}")


def main():
    parser = argparse.ArgumentParser(description='Migrate ISO string dates to datetime objects')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without saving')
    parser.add_argument('--db', default='all', help='Database name (workflow_db, workflow_prod_db, or all)')
    args = parser.parse_args()

    databases = ['workflow_db', 'workflow_prod_db'] if args.db == 'all' else [args.db]

    for db_name in databases:
        migrate_dates(db_name, args.dry_run)
        print()


if __name__ == '__main__':
    main()
