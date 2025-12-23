"""
Fix updated_at timestamps after multi-tenant migration.

The multi-tenant migration script set updated_at to the migration time for all workflows,
which broke the time-based filtering in the status display.

This script restores updated_at = created_at for workflows where created_at is older than 48 hours.

Usage:
    python scripts/2025_12_23_fix_updated_at_timestamps.py --db workflow_db --dry-run
    python scripts/2025_12_23_fix_updated_at_timestamps.py --db workflow_prod_db
"""

import argparse
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient


def fix_updated_at(db_name: str, dry_run: bool = True):
    """
    Fix updated_at timestamps for workflows where created_at < 48 hours ago.

    Args:
        db_name: Database name
        dry_run: If True, only show what would be done
    """
    client = MongoClient("mongodb://localhost:27017")
    db = client[db_name]

    print(f"{'[DRY RUN] ' if dry_run else ''}Fixing updated_at timestamps in {db_name}")
    print("=" * 60)

    # Calculate 48 hours ago
    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    # For naive datetime comparison (MongoDB stores naive datetimes)
    cutoff_naive = datetime.utcnow() - timedelta(hours=48)

    print(f"Cutoff time (48h ago): {cutoff_naive}")
    print()

    # Find workflows where created_at is older than 48 hours
    # These are the ones that were incorrectly updated by the migration
    query = {"created_at": {"$lt": cutoff_naive}}

    workflows = list(db.workflow_runs.find(query))
    print(f"Found {len(workflows)} workflows with created_at older than 48 hours")
    print()

    updated_count = 0
    skipped_count = 0

    for wf in workflows:
        wf_id = wf.get("workflow_run_id", wf.get("workflow_id", "unknown"))
        created_at = wf.get("created_at")
        updated_at = wf.get("updated_at")

        if not created_at:
            print(f"  SKIP {wf_id[:16]}: no created_at")
            skipped_count += 1
            continue

        # Check if updated_at is different from created_at (was modified by migration)
        if updated_at and updated_at != created_at:
            print(f"  FIX  {wf_id[:16]}: created={created_at}, updated={updated_at} -> {created_at}")

            if not dry_run:
                db.workflow_runs.update_one(
                    {"_id": wf["_id"]},
                    {"$set": {"updated_at": created_at}}
                )
            updated_count += 1
        else:
            print(f"  OK   {wf_id[:16]}: already correct")
            skipped_count += 1

    print()
    print("=" * 60)
    print(f"{'[DRY RUN] ' if dry_run else ''}Summary:")
    print(f"  Fixed: {updated_count}")
    print(f"  Skipped: {skipped_count}")

    if dry_run:
        print()
        print("Run without --dry-run to apply changes.")


def main():
    parser = argparse.ArgumentParser(description="Fix updated_at timestamps after migration")
    parser.add_argument("--db", default="workflow_db", help="Database name (default: workflow_db)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    args = parser.parse_args()

    fix_updated_at(args.db, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
