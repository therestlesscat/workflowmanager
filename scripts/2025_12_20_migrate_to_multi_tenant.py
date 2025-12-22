"""
Database Migration Script: Multi-tenant Support

This script migrates the database to support multi-tenant architecture:
1. Creates the TUI user with access key (in access_keys table)
2. Updates workflow_templates with user_id
3. Updates workflow_runs (workflows) with user_id and version tracking fields
4. Updates events with workflow_version_id

Usage:
    python scripts/2025_12_20_migrate_to_multi_tenant.py [--dry-run] [--db workflow_db]

Options:
    --dry-run   Show what would be done without making changes
    --db        Database name (default: workflow_db)
"""

import os
import sys
import uuid
import secrets
import argparse
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient


def generate_access_key() -> str:
    """Generate a secure access key for API authentication."""
    return f"wfk_{secrets.token_urlsafe(32)}"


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

    # Step 1: Create TUI user and access key
    print("\n1. Creating TUI user and access key...")
    tui_user = db.users.find_one({"username": "tui"})
    tui_access_key = None

    if tui_user:
        print(f"   TUI user already exists: {tui_user['user_id']}")
        tui_user_id = tui_user["user_id"]

        # Check if user has an access key in the new table
        existing_key = db.access_keys.find_one({"user_id": tui_user_id, "is_active": True})
        if existing_key:
            print(f"   Access key already exists: {existing_key['access_key_id']}")
            # For display, we need to get the actual key (only shown during migration)
            tui_access_key = existing_key["access_key"]
        else:
            # Create new access key
            tui_access_key = generate_access_key()
            access_key_doc = {
                "access_key_id": f"key_{uuid.uuid4().hex[:12]}",
                "user_id": tui_user_id,
                "access_key": tui_access_key,
                "name": "TUI Default Key",
                "is_active": True,
                "created_at": datetime.utcnow(),
                "last_used_at": None,
                "expires_at": None
            }
            if not dry_run:
                db.access_keys.insert_one(access_key_doc)
            print(f"   Created access key: {access_key_doc['access_key_id']}")
    else:
        tui_user_id = f"usr_{uuid.uuid4().hex[:12]}"
        tui_access_key = generate_access_key()

        # Create user
        tui_user_doc = {
            "user_id": tui_user_id,
            "username": "tui",
            "email": None,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        if not dry_run:
            db.users.insert_one(tui_user_doc)
        print(f"   Created TUI user: {tui_user_id}")

        # Create access key
        access_key_doc = {
            "access_key_id": f"key_{uuid.uuid4().hex[:12]}",
            "user_id": tui_user_id,
            "access_key": tui_access_key,
            "name": "TUI Default Key",
            "is_active": True,
            "created_at": datetime.utcnow(),
            "last_used_at": None,
            "expires_at": None
        }
        if not dry_run:
            db.access_keys.insert_one(access_key_doc)
        print(f"   Created access key: {access_key_doc['access_key_id']}")

    # Step 2: Update workflow_templates with user_id
    print("\n2. Updating workflow_templates with user_id...")
    templates_without_user = list(db.workflow_templates.find({"user_id": {"$exists": False}}))
    print(f"   Found {len(templates_without_user)} templates without user_id")
    for template in templates_without_user:
        if not dry_run:
            db.workflow_templates.update_one(
                {"workflow_template_id": template["workflow_template_id"]},
                {"$set": {"user_id": tui_user_id, "updated_at": datetime.utcnow()}}
            )
        print(f"   Updated template: {template['workflow_template_name']}")

    # Step 3: Update workflow_runs (workflows) with user_id and version fields
    print("\n3. Updating workflow_runs with user_id and version fields...")

    # Check both workflows and workflow_runs collections
    workflows_collection = db.workflows if "workflows" in db.list_collection_names() else db.workflow_runs

    workflows_without_user = list(workflows_collection.find({"user_id": {"$exists": False}}))
    print(f"   Found {len(workflows_without_user)} workflows without user_id")
    for workflow in workflows_without_user:
        update_fields = {
            "user_id": tui_user_id,
            "updated_at": datetime.utcnow()
        }

        # Add version fields if missing
        if "initial_version_id" not in workflow:
            # Use existing workflow_version_id if present
            version_id = workflow.get("workflow_version_id")
            update_fields["initial_version_id"] = version_id
            update_fields["current_version_id"] = version_id

        if not dry_run:
            workflows_collection.update_one(
                {"workflow_run_id": workflow["workflow_run_id"]},
                {"$set": update_fields}
            )
        print(f"   Updated workflow: {workflow['workflow_run_id'][:16]}...")

    # Step 4: Update events with workflow_version_id
    print("\n4. Updating events with workflow_version_id...")
    events_without_version = db.events.count_documents({"workflow_version_id": {"$exists": False}})
    print(f"   Found {events_without_version} events without workflow_version_id")

    if events_without_version > 0:
        # Get version mapping from workflows
        version_map = {}
        for workflow in workflows_collection.find({}, {"workflow_run_id": 1, "current_version_id": 1}):
            version_map[workflow["workflow_run_id"]] = workflow.get("current_version_id")

        # Update events in batches
        if not dry_run:
            for workflow_run_id, version_id in version_map.items():
                if version_id:
                    result = db.events.update_many(
                        {
                            "workflow_run_id": workflow_run_id,
                            "workflow_version_id": {"$exists": False}
                        },
                        {"$set": {"workflow_version_id": version_id}}
                    )
                    if result.modified_count > 0:
                        print(f"   Updated {result.modified_count} events for workflow {workflow_run_id[:16]}...")

    # Step 5: Fix null content_hash in workflow_versions
    print("\n5. Fixing null content_hash in workflow_versions...")
    null_hash_versions = list(db.workflow_versions.find({"content_hash": None}))
    print(f"   Found {len(null_hash_versions)} versions with null content_hash")
    for version in null_hash_versions:
        # Generate a placeholder hash that will be updated on next API call
        placeholder_hash = f"placeholder_{uuid.uuid4().hex}"
        if not dry_run:
            db.workflow_versions.update_one(
                {"workflow_version_id": version["workflow_version_id"]},
                {"$set": {"content_hash": placeholder_hash}}
            )
        print(f"   Updated version: {version['workflow_version_id']} with placeholder hash")

    # Step 6: Create indexes (if needed)
    print("\n6. Ensuring indexes...")
    if not dry_run:
        # Users indexes
        db.users.create_index("user_id", unique=True)
        db.users.create_index("username", unique=True)
        db.users.create_index("email", unique=True, sparse=True)

        # Access keys indexes (1-to-many with users)
        db.access_keys.create_index("access_key_id", unique=True)
        db.access_keys.create_index("access_key", unique=True)
        db.access_keys.create_index("user_id")
        db.access_keys.create_index([
            ("user_id", 1),
            ("is_active", 1)
        ])

        # Workflow templates - unique per user
        db.workflow_templates.create_index([
            ("user_id", 1),
            ("workflow_template_name", 1)
        ], unique=True)

        # Workflow versions - unique per template
        db.workflow_versions.create_index([
            ("workflow_template_id", 1),
            ("content_hash", 1)
        ], unique=True)

        print("   Indexes created/verified")
    else:
        print("   [DRY RUN] Would create indexes")

    print("\n" + "=" * 60)
    print(f"{'[DRY RUN] ' if dry_run else ''}Migration completed!")

    if not dry_run:
        print(f"\nIMPORTANT: Save this TUI access key for API calls:")
        print(f"  {tui_access_key}")
        print("\nUse it in API requests with header: X-Access-Key: <key>")


def main():
    parser = argparse.ArgumentParser(description="Migrate database to multi-tenant architecture")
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
