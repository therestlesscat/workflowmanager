"""
Database Migration Script: Workflow Files Branch Isolation

This script migrates the database to support branch-based file isolation:
0. Renames 'workflows' collection to 'workflow_runs' (CRITICAL - fixes broken queries)
0.5. Renames workflow_id to workflow_run_id in workflow_runs collection
0.6. Renames workflow_id to workflow_run_id in other collections (branches, events, tokens, workflow_files)
1. Populates missing current_branch_id from branches collection
2. Adds branch_id to existing workflow_files documents
3. Creates new indexes for branch_id queries
4. Checks workflow_versions for resolved_workflow field
5. Migrates project_path to project_name in workflow_runs (handles duplicates)
6. Handles duplicate project_names
7. Creates unique index on workflow_runs

Usage:
    python scripts/2025_12_20_migrate_workflow_files_branch.py [--dry-run] [--db workflow_db]

Options:
    --dry-run   Show what would be done without making changes
    --db        Database name (default: workflow_db)

This script is resumable - it will skip steps that have already completed.
"""

import os
import sys
import argparse
from datetime import datetime, timezone

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError


def index_exists(collection, index_name: str) -> bool:
    """Check if an index exists on a collection."""
    existing_indexes = collection.index_information()
    return index_name in existing_indexes


def migrate_database(db_name: str, dry_run: bool = False):
    """
    Run the migration.

    Args:
        db_name: Name of the database to migrate
        dry_run: If True, show what would be done without making changes
    """
    client = MongoClient("mongodb://localhost:27017")
    db = client[db_name]

    print(f"{'[DRY RUN] ' if dry_run else ''}Migrating database: {db_name}")
    print("=" * 60)

    # Step 0: Rename 'workflows' collection to 'workflow_runs' if needed
    print("\n0. Checking collection rename (workflows -> workflow_runs)...")
    collection_names = db.list_collection_names()

    if "workflow_runs" in collection_names:
        print("   workflow_runs collection already exists (already done)")
    elif "workflows" in collection_names:
        print("   Found 'workflows' collection, renaming to 'workflow_runs'...")
        if not dry_run:
            db.workflows.rename("workflow_runs")
            print("   Renamed 'workflows' -> 'workflow_runs'")
        else:
            print("   [DRY RUN] Would rename 'workflows' -> 'workflow_runs'")
    else:
        print("   Neither collection exists (will be created on first use)")

    # Step 0.5: Rename workflow_id to workflow_run_id
    print("\n0.5. Renaming workflow_id to workflow_run_id...")

    # First, drop any old workflow_id index that might block the rename
    try:
        existing_indexes = db.workflow_runs.index_information()
        if "workflow_id_1" in existing_indexes:
            if not dry_run:
                db.workflow_runs.drop_index("workflow_id_1")
                print("   Dropped old workflow_id_1 index")
            else:
                print("   [DRY RUN] Would drop old workflow_id_1 index")
    except Exception as e:
        print(f"   Note: Could not check/drop workflow_id index: {e}")

    # Check if any documents still have the old workflow_id field
    docs_with_old_field = db.workflow_runs.count_documents({
        "workflow_id": {"$exists": True}
    })

    if docs_with_old_field == 0:
        print("   (already done - no documents have workflow_id field)")
    else:
        print(f"   Found {docs_with_old_field} documents with workflow_id field")

        if not dry_run:
            # First, copy workflow_id to workflow_run_id where missing
            result1 = db.workflow_runs.update_many(
                {
                    "workflow_id": {"$exists": True},
                    "$or": [
                        {"workflow_run_id": {"$exists": False}},
                        {"workflow_run_id": None}
                    ]
                },
                [{"$set": {"workflow_run_id": "$workflow_id"}}]
            )
            print(f"   Copied workflow_id to workflow_run_id for {result1.modified_count} documents")

            # Then, remove the old workflow_id field
            result2 = db.workflow_runs.update_many(
                {"workflow_id": {"$exists": True}},
                {"$unset": {"workflow_id": ""}}
            )
            print(f"   Removed workflow_id field from {result2.modified_count} documents")
        else:
            print(f"   [DRY RUN] Would rename workflow_id to workflow_run_id for {docs_with_old_field} documents")

    # Step 0.6: Rename workflow_id to workflow_run_id in other collections
    print("\n0.6. Renaming workflow_id to workflow_run_id in other collections...")

    collections_to_migrate = ["branches", "events", "tokens", "workflow_files"]

    for collection_name in collections_to_migrate:
        collection = db[collection_name]
        docs_with_old_field = collection.count_documents({
            "workflow_id": {"$exists": True}
        })

        if docs_with_old_field == 0:
            print(f"   {collection_name}: (already done - no documents have workflow_id field)")
        else:
            print(f"   {collection_name}: Found {docs_with_old_field} documents with workflow_id field")

            if not dry_run:
                # First, copy workflow_id to workflow_run_id where missing
                result1 = collection.update_many(
                    {
                        "workflow_id": {"$exists": True},
                        "$or": [
                            {"workflow_run_id": {"$exists": False}},
                            {"workflow_run_id": None}
                        ]
                    },
                    [{"$set": {"workflow_run_id": "$workflow_id"}}]
                )
                print(f"      Copied workflow_id to workflow_run_id for {result1.modified_count} documents")

                # Then, remove the old workflow_id field
                result2 = collection.update_many(
                    {"workflow_id": {"$exists": True}},
                    {"$unset": {"workflow_id": ""}}
                )
                print(f"      Removed workflow_id field from {result2.modified_count} documents")
            else:
                print(f"      [DRY RUN] Would rename workflow_id to workflow_run_id for {docs_with_old_field} documents")

    # Step 1: Populate missing current_branch_id from branches collection
    print("\n1. Populating missing current_branch_id in workflow_runs...")

    workflows_without_branch = list(db.workflow_runs.find({
        "current_branch_id": {"$exists": False}
    }, {"workflow_run_id": 1}))

    if len(workflows_without_branch) == 0:
        print("   (already done)")
    else:
        print(f"   Found {len(workflows_without_branch)} workflows without current_branch_id")

        updated_count = 0
        for wf in workflows_without_branch:
            wf_id = wf["workflow_run_id"]
            # Find most recent branch for this workflow
            branch = db.branches.find_one(
                {"workflow_run_id": wf_id},
                sort=[("created_at", -1)]
            )

            if branch:
                if not dry_run:
                    db.workflow_runs.update_one(
                        {"workflow_run_id": wf_id},
                        {"$set": {"current_branch_id": branch["branch_id"]}}
                    )
                    updated_count += 1
                print(f"   Set current_branch_id for {wf_id[:16]}... -> {branch['branch_id'][:16]}...")
            else:
                print(f"   WARNING: No branch found for {wf_id[:16]}... (will be created on resume)")

        if not dry_run:
            print(f"   Updated {updated_count} workflows with current_branch_id")

    # Step 2: Add branch_id to workflow_files
    print("\n2. Adding branch_id to workflow_files...")

    # Find all workflow_files without branch_id
    files_without_branch = db.workflow_files.count_documents({"branch_id": {"$exists": False}})
    print(f"   Found {files_without_branch} files without branch_id")

    if files_without_branch > 0:
        # Get branch mapping from workflows
        workflow_branches = {}
        for workflow in db.workflow_runs.find({}, {"workflow_run_id": 1, "current_branch_id": 1}):
            workflow_branches[workflow["workflow_run_id"]] = workflow.get("current_branch_id")

        if not dry_run:
            # Update files by workflow_run_id
            updated_count = 0
            for workflow_run_id, branch_id in workflow_branches.items():
                if branch_id:
                    result = db.workflow_files.update_many(
                        {
                            "workflow_run_id": workflow_run_id,
                            "branch_id": {"$exists": False}
                        },
                        {"$set": {"branch_id": branch_id}}
                    )
                    updated_count += result.modified_count

            # For files with null branch_id, also update
            for workflow_run_id, branch_id in workflow_branches.items():
                if branch_id:
                    result = db.workflow_files.update_many(
                        {
                            "workflow_run_id": workflow_run_id,
                            "branch_id": None
                        },
                        {"$set": {"branch_id": branch_id}}
                    )
                    updated_count += result.modified_count

            print(f"   Updated {updated_count} files with branch_id")
        else:
            print(f"   [DRY RUN] Would update files with branch_id from workflows")
    else:
        print("   (already done)")

    # Step 3: Create workflow_files indexes
    print("\n3. Creating workflow_files indexes...")

    # Check if main composite index already exists
    composite_index_name = "workflow_run_id_1_branch_id_1_category_1_group_id_1"
    if index_exists(db.workflow_files, composite_index_name):
        print("   (already done)")
    elif not dry_run:
        # Primary indexes
        db.workflow_files.create_index("file_id", unique=True)
        db.workflow_files.create_index("workflow_run_id")
        db.workflow_files.create_index("branch_id")

        # Composite indexes for queries
        db.workflow_files.create_index([
            ("workflow_run_id", ASCENDING),
            ("branch_id", ASCENDING),
            ("category", ASCENDING),
            ("group_id", ASCENDING)
        ])
        db.workflow_files.create_index([
            ("workflow_run_id", ASCENDING),
            ("branch_id", ASCENDING),
            ("category", ASCENDING),
            ("filename", ASCENDING)
        ])
        db.workflow_files.create_index([
            ("workflow_run_id", ASCENDING),
            ("metadata.step_id", ASCENDING)
        ])
        print("   Created workflow_files indexes")
    else:
        print("   [DRY RUN] Would create workflow_files indexes")

    # Step 4: Ensure resolved_workflow field in workflow_versions
    print("\n4. Checking workflow_versions for resolved_workflow field...")
    versions_without_resolved = db.workflow_versions.count_documents({
        "resolved_workflow": {"$exists": False}
    })
    print(f"   Found {versions_without_resolved} versions without resolved_workflow")

    if versions_without_resolved > 0:
        print("   NOTE: resolved_workflow will be populated on next workflow upload")
        print("   Existing versions will work but may need re-upload to populate this field")

    # Step 5: Migrate project_path to project_name (with duplicate handling)
    print("\n5. Migrating project_path to project_name in workflow_runs...")

    # Find workflows with project_path but no project_name
    workflows_to_migrate = list(db.workflow_runs.find({
        "project_path": {"$exists": True},
        "project_name": {"$exists": False}
    }))

    if len(workflows_to_migrate) == 0:
        print("   (already done)")
    else:
        print(f"   Found {len(workflows_to_migrate)} workflows to migrate")

        # Track used names to detect duplicates within this batch
        # Also need to check existing names in DB
        existing_names = {}
        for workflow in db.workflow_runs.find({"project_name": {"$exists": True}}, {"user_id": 1, "workflow_template_name": 1, "project_name": 1}):
            key = (workflow.get("user_id"), workflow.get("workflow_template_name"))
            if key not in existing_names:
                existing_names[key] = set()
            existing_names[key].add(workflow.get("project_name"))

        for workflow in workflows_to_migrate:
            project_path = workflow.get("project_path", "")
            base_name = os.path.basename(os.path.normpath(project_path)) if project_path else "unknown"

            user_id = workflow.get("user_id")
            template_name = workflow.get("workflow_template_name")
            key = (user_id, template_name)

            if key not in existing_names:
                existing_names[key] = set()

            # Find unique name
            project_name = base_name
            suffix = 2
            while project_name in existing_names[key]:
                project_name = f"{base_name}_{suffix}"
                suffix += 1

            existing_names[key].add(project_name)

            if not dry_run:
                db.workflow_runs.update_one(
                    {"workflow_run_id": workflow["workflow_run_id"]},
                    {"$set": {
                        "project_name": project_name,
                        "updated_at": datetime.now(timezone.utc)
                    }}
                )

            if project_name != base_name:
                print(f"   Migrated: {workflow['workflow_run_id'][:16]}... -> project_name={project_name} (renamed from {base_name})")
            else:
                print(f"   Migrated: {workflow['workflow_run_id'][:16]}... -> project_name={project_name}")

    # Step 6: Handle any existing duplicates in project_name
    print("\n6. Checking for duplicate project_names...")

    pipeline = [
        {"$match": {"project_name": {"$exists": True}}},
        {"$group": {
            "_id": {"user_id": "$user_id", "workflow_template_name": "$workflow_template_name", "project_name": "$project_name"},
            "count": {"$sum": 1},
            "workflow_ids": {"$push": "$workflow_run_id"}
        }},
        {"$match": {"count": {"$gt": 1}}}
    ]

    duplicates = list(db.workflow_runs.aggregate(pipeline))

    if len(duplicates) == 0:
        print("   No duplicates found")
    else:
        print(f"   Found {len(duplicates)} duplicate groups")

        for dup in duplicates:
            project_name = dup["_id"]["project_name"]
            workflow_ids = dup["workflow_ids"]
            print(f"   Fixing: {project_name} ({len(workflow_ids)} duplicates)")

            # Keep first one, rename others with incrementing suffix
            for i, wf_id in enumerate(workflow_ids[1:], start=2):
                new_name = f"{project_name}_{i}"

                if not dry_run:
                    db.workflow_runs.update_one(
                        {"workflow_run_id": wf_id},
                        {"$set": {"project_name": new_name, "updated_at": datetime.now(timezone.utc)}}
                    )
                print(f"      Renamed {wf_id[:20]}... -> {new_name}")

    # Step 7: Update workflow_runs unique index for project_name
    print("\n7. Updating workflow_runs indexes for project_name...")

    target_index_name = "user_id_1_workflow_template_name_1_project_name_1"
    if index_exists(db.workflow_runs, target_index_name):
        print("   (already done)")
    elif not dry_run:
        # Drop old index if exists (project_path based)
        try:
            db.workflow_runs.drop_index("user_id_1_workflow_template_name_1_project_path_1")
            print("   Dropped old project_path index")
        except Exception:
            pass  # Index may not exist

        # Create new index with project_name
        try:
            db.workflow_runs.create_index([
                ("user_id", ASCENDING),
                ("workflow_template_name", ASCENDING),
                ("project_name", ASCENDING)
            ], unique=True)
            print("   Created new project_name index")
        except DuplicateKeyError as e:
            print(f"   ERROR: Could not create unique index - duplicates still exist")
            print(f"   {e}")
            print("   Please re-run the migration to fix remaining duplicates")
    else:
        print("   [DRY RUN] Would update workflows indexes")

    # Summary stats
    print("\n" + "=" * 60)
    print("Migration Summary:")
    print(f"  - workflow_runs: {db.workflow_runs.count_documents({})} documents")
    print(f"  - workflow_runs with workflow_run_id: {db.workflow_runs.count_documents({'workflow_run_id': {'$exists': True, '$ne': None}})}")
    print(f"  - workflow_runs with current_branch_id: {db.workflow_runs.count_documents({'current_branch_id': {'$exists': True}})}")
    print(f"  - workflow_runs with project_name: {db.workflow_runs.count_documents({'project_name': {'$exists': True}})}")
    print(f"  - workflow_files: {db.workflow_files.count_documents({})} documents")
    print(f"  - workflow_files with branch_id: {db.workflow_files.count_documents({'branch_id': {'$exists': True, '$ne': None}})}")
    print(f"  - workflow_versions: {db.workflow_versions.count_documents({})} documents")

    print("\n" + "=" * 60)
    print(f"{'[DRY RUN] ' if dry_run else ''}Migration completed!")


def main():
    parser = argparse.ArgumentParser(description="Migrate database for workflow files branch isolation")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    parser.add_argument("--db", default="workflow_db", help="Database name (default: workflow_db)")
    args = parser.parse_args()

    # Confirm before running
    if not args.dry_run:
        print(f"This will modify database: {args.db}")
        response = input("Continue? [y/N]: ").strip().lower()
        if response != "y":
            print("Aborted.")
            return

    migrate_database(args.db, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
