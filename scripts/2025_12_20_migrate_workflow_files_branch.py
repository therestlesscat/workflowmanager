"""
Database Migration Script: Workflow Files Branch Isolation

This script migrates the database to support branch-based file isolation:
1. Adds branch_id to existing workflow_files documents
2. Creates new indexes for branch_id queries
3. Adds resolved_workflow field to workflow_versions (if missing)
4. Migrates project_path to project_name in workflows

Usage:
    python scripts/2025_12_20_migrate_workflow_files_branch.py [--dry-run] [--db workflow_db]

Options:
    --dry-run   Show what would be done without making changes
    --db        Database name (default: workflow_db)
"""

import os
import sys
import argparse
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING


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

    # Step 1: Add branch_id to workflow_files
    print("\n1. Adding branch_id to workflow_files...")

    # Find all workflow_files without branch_id
    files_without_branch = db.workflow_files.count_documents({"branch_id": {"$exists": False}})
    print(f"   Found {files_without_branch} files without branch_id")

    if files_without_branch > 0:
        # Get branch mapping from workflows
        workflow_branches = {}
        for workflow in db.workflows.find({}, {"workflow_id": 1, "current_branch_id": 1}):
            workflow_branches[workflow["workflow_id"]] = workflow.get("current_branch_id")

        if not dry_run:
            # Update files by workflow_run_id
            updated_count = 0
            for workflow_id, branch_id in workflow_branches.items():
                if branch_id:
                    result = db.workflow_files.update_many(
                        {
                            "workflow_run_id": workflow_id,
                            "branch_id": {"$exists": False}
                        },
                        {"$set": {"branch_id": branch_id}}
                    )
                    updated_count += result.modified_count

            # For files with null branch_id, also update
            for workflow_id, branch_id in workflow_branches.items():
                if branch_id:
                    result = db.workflow_files.update_many(
                        {
                            "workflow_run_id": workflow_id,
                            "branch_id": None
                        },
                        {"$set": {"branch_id": branch_id}}
                    )
                    updated_count += result.modified_count

            print(f"   Updated {updated_count} files with branch_id")
        else:
            print(f"   [DRY RUN] Would update files with branch_id from workflows")

    # Step 2: Create workflow_files indexes
    print("\n2. Creating workflow_files indexes...")
    if not dry_run:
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

    # Step 3: Ensure resolved_workflow field in workflow_versions
    print("\n3. Checking workflow_versions for resolved_workflow field...")
    versions_without_resolved = db.workflow_versions.count_documents({
        "resolved_workflow": {"$exists": False}
    })
    print(f"   Found {versions_without_resolved} versions without resolved_workflow")

    if versions_without_resolved > 0:
        print("   NOTE: resolved_workflow will be populated on next workflow upload")
        print("   Existing versions will work but may need re-upload to populate this field")

    # Step 4: Migrate project_path to project_name
    print("\n4. Migrating project_path to project_name in workflows...")

    # Find workflows with project_path but no project_name
    workflows_to_migrate = list(db.workflows.find({
        "project_path": {"$exists": True},
        "project_name": {"$exists": False}
    }))
    print(f"   Found {len(workflows_to_migrate)} workflows to migrate")

    for workflow in workflows_to_migrate:
        project_path = workflow.get("project_path", "")
        # Extract project name from path (last component)
        project_name = os.path.basename(os.path.normpath(project_path)) if project_path else "unknown"

        if not dry_run:
            db.workflows.update_one(
                {"workflow_id": workflow["workflow_id"]},
                {"$set": {
                    "project_name": project_name,
                    "updated_at": datetime.utcnow()
                }}
            )
        print(f"   Migrated: {workflow['workflow_id'][:16]}... -> project_name={project_name}")

    # Step 5: Update workflows unique index for project_name
    print("\n5. Updating workflows indexes for project_name...")
    if not dry_run:
        # Drop old index if exists (project_path based)
        try:
            db.workflows.drop_index("user_id_1_workflow_template_name_1_project_path_1")
            print("   Dropped old project_path index")
        except Exception:
            pass  # Index may not exist

        # Create new index with project_name
        db.workflows.create_index([
            ("user_id", ASCENDING),
            ("workflow_template_name", ASCENDING),
            ("project_name", ASCENDING)
        ], unique=True)
        print("   Created new project_name index")
    else:
        print("   [DRY RUN] Would update workflows indexes")

    # Step 6: Summary stats
    print("\n" + "=" * 60)
    print("Migration Summary:")
    print(f"  - workflow_files: {db.workflow_files.count_documents({})} documents")
    print(f"  - workflow_files with branch_id: {db.workflow_files.count_documents({'branch_id': {'$exists': True, '$ne': None}})}")
    print(f"  - workflow_versions: {db.workflow_versions.count_documents({})} documents")
    print(f"  - workflows with project_name: {db.workflows.count_documents({'project_name': {'$exists': True}})}")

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
