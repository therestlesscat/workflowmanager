#!/usr/bin/env python3
"""
Cleanup script: Delete workflow versions created today and related data.

Run with: python scripts/2026_01_09_cleanup_today_versions.py [--dry-run] [--mongo-uri mongodb://...]

This is needed after changing the _group_origin format to be inside _metadata.
"""

import argparse
from datetime import datetime
from pymongo import MongoClient


def main():
    parser = argparse.ArgumentParser(description="Delete workflow versions created today")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be deleted without deleting")
    parser.add_argument("--mongo-uri", default="mongodb://localhost:27017", help="MongoDB connection URI")
    parser.add_argument("--db-name", default="workflow_db", help="Database name")
    args = parser.parse_args()

    client = MongoClient(args.mongo_uri)
    db = client[args.db_name]

    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    print(f"Looking for documents created since: {today_start}")
    print(f"Dry run: {args.dry_run}")
    print()

    # 1. Find workflow versions created today
    versions = list(db.workflow_versions.find(
        {"created_at": {"$gte": today_start}},
        {"workflow_version_id": 1, "version_type": 1, "workflow_template_id": 1}
    ))
    version_ids = [v["workflow_version_id"] for v in versions]
    template_ids = list(set(v.get("workflow_template_id") for v in versions if v.get("workflow_template_id")))

    print(f"=== Workflow Versions to delete: {len(versions)} ===")
    for v in versions[:10]:
        print(f"  {v['workflow_version_id']} ({v.get('version_type', '?')})")
    if len(versions) > 10:
        print(f"  ... and {len(versions) - 10} more")
    print()

    # 2. Find workflow runs using these versions
    runs = list(db.workflow_runs.find(
        {"$or": [
            {"current_workflow_version_id": {"$in": version_ids}},
            {"created_at": {"$gte": today_start}}
        ]},
        {"workflow_run_id": 1, "project_name": 1}
    ))
    run_ids = [r["workflow_run_id"] for r in runs]

    print(f"=== Workflow Runs to delete: {len(runs)} ===")
    for r in runs[:10]:
        print(f"  {r['workflow_run_id']} ({r.get('project_name', '?')})")
    if len(runs) > 10:
        print(f"  ... and {len(runs) - 10} more")
    print()

    # 3. Find related data
    events_count = db.events.count_documents({"workflow_run_id": {"$in": run_ids}})
    branches_count = db.branches.count_documents({"workflow_run_id": {"$in": run_ids}})
    history_count = db.workflow_run_version_history.count_documents({"workflow_run_id": {"$in": run_ids}})

    print(f"=== Related data to delete ===")
    print(f"  Events: {events_count}")
    print(f"  Branches: {branches_count}")
    print(f"  Version history: {history_count}")
    print()

    # 4. Check for orphaned templates (templates with no versions after deletion)
    print(f"=== Templates that may become orphaned: {len(template_ids)} ===")
    for tid in template_ids[:5]:
        remaining = db.workflow_versions.count_documents({
            "workflow_template_id": tid,
            "workflow_version_id": {"$nin": version_ids}
        })
        print(f"  {tid}: {remaining} versions will remain")
    print()

    if args.dry_run:
        print("DRY RUN - No changes made")
        return

    # Confirm before deleting
    confirm = input("Type 'DELETE' to confirm deletion: ")
    if confirm != "DELETE":
        print("Aborted")
        return

    # Delete in order (dependencies first)
    print("\nDeleting...")

    result = db.events.delete_many({"workflow_run_id": {"$in": run_ids}})
    print(f"  Deleted {result.deleted_count} events")

    result = db.branches.delete_many({"workflow_run_id": {"$in": run_ids}})
    print(f"  Deleted {result.deleted_count} branches")

    result = db.workflow_run_version_history.delete_many({"workflow_run_id": {"$in": run_ids}})
    print(f"  Deleted {result.deleted_count} version history entries")

    result = db.workflow_runs.delete_many({"workflow_run_id": {"$in": run_ids}})
    print(f"  Deleted {result.deleted_count} workflow runs")

    result = db.workflow_versions.delete_many({"workflow_version_id": {"$in": version_ids}})
    print(f"  Deleted {result.deleted_count} workflow versions")

    # Delete orphaned templates
    for tid in template_ids:
        remaining = db.workflow_versions.count_documents({"workflow_template_id": tid})
        if remaining == 0:
            db.workflow_templates.delete_one({"workflow_template_id": tid})
            print(f"  Deleted orphaned template: {tid}")

    print("\nCleanup complete!")


if __name__ == "__main__":
    main()
