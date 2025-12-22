"""
Migration Script: Workflow Templates to Workflow Versions

This script migrates the database schema from:
- workflow_templates (path-based, loses history on path change)

To:
- workflow_templates (stable, by workflow_id from JSON)
- workflow_versions (path-based, links to templates)

Migration steps:
1. Backup entire database
2. Read all existing workflow_templates
3. For each template, read workflow JSON and extract workflow_id
4. Create new workflow_templates entries (by workflow_id)
5. Create workflow_versions entries (by path, linked to templates)
6. Update keyword_history: old template_id -> new template_id
7. Update option_usage: old template_id -> new template_id
8. Update workflows: workflow_template_id -> workflow_version_id
9. Drop old workflow_templates collection
10. Rename collections

Usage:
    python -m server.api.migrate_workflow_templates --db-name workflow_db_dev --dry-run
    python -m server.api.migrate_workflow_templates --db-name workflow_db_dev --execute
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
import uuid

from pymongo import MongoClient
from pymongo.database import Database


def uuid7_str() -> str:
    """Generate a UUID v7 string (time-sortable UUID)."""
    return uuid.uuid7().hex


def backup_database(client: MongoClient, db_name: str, backup_suffix: str = None) -> str:
    """
    Create a backup of the database by copying all collections.

    Returns the backup database name.
    """
    if backup_suffix is None:
        backup_suffix = datetime.now().strftime("%Y%m%d_%H%M%S")

    backup_db_name = f"{db_name}_backup_{backup_suffix}"

    source_db = client[db_name]
    backup_db = client[backup_db_name]

    # Get all collection names
    collections = source_db.list_collection_names()

    print(f"Backing up {len(collections)} collections to {backup_db_name}...")

    for coll_name in collections:
        # Copy all documents
        docs = list(source_db[coll_name].find())
        if docs:
            backup_db[coll_name].insert_many(docs)
        print(f"  - {coll_name}: {len(docs)} documents")

    print(f"Backup complete: {backup_db_name}")
    return backup_db_name


def read_workflow_json(workflow_path: str) -> Optional[Dict[str, Any]]:
    """Read workflow JSON file and return parsed content."""
    if not os.path.exists(workflow_path):
        return None

    try:
        with open(workflow_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"  WARNING: Failed to read {workflow_path}: {e}")
        return None


def extract_workflow_id(workflow_json: Dict[str, Any]) -> Optional[str]:
    """Extract workflow_id from workflow JSON."""
    return workflow_json.get('workflow_id')


def validate_all_templates(db: Database) -> Tuple[List[Dict], List[Dict]]:
    """
    Validate all workflow templates can be read.

    Returns:
        (valid_templates, invalid_templates)
    """
    templates = list(db.workflow_templates.find())

    valid = []
    invalid = []

    for template in templates:
        workflow_path = template.get('workflow_path')
        template_id = template.get('workflow_template_id')

        if not workflow_path:
            invalid.append({**template, 'error': 'Missing workflow_path'})
            continue

        # Try to read the JSON
        workflow_json = read_workflow_json(workflow_path)
        if workflow_json is None:
            invalid.append({**template, 'error': f'Cannot read file: {workflow_path}'})
            continue

        workflow_id = extract_workflow_id(workflow_json)
        if not workflow_id:
            invalid.append({**template, 'error': 'Missing workflow_id in JSON'})
            continue

        valid.append({
            **template,
            'workflow_json': workflow_json,
            'workflow_id_from_json': workflow_id
        })

    return valid, invalid


def migrate(db: Database, dry_run: bool = True) -> bool:
    """
    Perform the migration.

    Args:
        db: MongoDB database
        dry_run: If True, only print what would be done

    Returns:
        True if successful, False if failed
    """
    print("\n" + "="*60)
    print("MIGRATION: workflow_templates -> workflow_templates + workflow_versions")
    print("="*60)

    # Step 1: Validate all templates
    print("\n[Step 1] Validating all workflow templates...")
    valid_templates, invalid_templates = validate_all_templates(db)

    print(f"  Valid templates: {len(valid_templates)}")
    print(f"  Invalid templates: {len(invalid_templates)}")

    if invalid_templates:
        print("\n  INVALID TEMPLATES:")
        for t in invalid_templates:
            print(f"    - {t.get('workflow_template_id')}: {t.get('error')}")
        print("\n  ERROR: Cannot proceed with invalid templates. Fix or remove them first.")
        return False

    if not valid_templates:
        print("\n  No templates to migrate.")
        return True

    # Step 2: Group templates by workflow_run_id
    print("\n[Step 2] Grouping templates by workflow_run_id...")
    workflow_id_to_templates: Dict[str, List[Dict]] = {}

    for template in valid_templates:
        wf_id = template['workflow_id_from_json']
        if wf_id not in workflow_id_to_templates:
            workflow_id_to_templates[wf_id] = []
        workflow_id_to_templates[wf_id].append(template)

    print(f"  Found {len(workflow_id_to_templates)} unique workflow_ids:")
    for wf_id, templates in workflow_id_to_templates.items():
        print(f"    - {wf_id}: {len(templates)} versions")
        for t in templates:
            print(f"        {t.get('workflow_path')}")

    # Step 3: Create mapping from old template_id to new template_id
    print("\n[Step 3] Creating ID mappings...")

    # New template IDs (one per workflow_run_id)
    new_template_ids: Dict[str, str] = {}  # workflow_run_id -> new template_id
    for wf_id in workflow_id_to_templates:
        new_template_ids[wf_id] = f"tpl_{uuid7_str()[:12]}"

    # Version IDs (one per old template)
    version_ids: Dict[str, str] = {}  # old template_id -> version_id
    for template in valid_templates:
        old_id = template['workflow_template_id']
        version_ids[old_id] = f"ver_{uuid7_str()[:12]}"

    # Old template_id -> new template_id mapping
    old_to_new_template: Dict[str, str] = {}  # old template_id -> new template_id
    for template in valid_templates:
        old_id = template['workflow_template_id']
        wf_id = template['workflow_id_from_json']
        old_to_new_template[old_id] = new_template_ids[wf_id]

    print(f"  New template IDs: {len(new_template_ids)}")
    print(f"  Version IDs: {len(version_ids)}")
    print(f"  Mappings: {len(old_to_new_template)}")

    for old_id, new_id in old_to_new_template.items():
        print(f"    {old_id} -> {new_id}")

    if dry_run:
        print("\n[DRY RUN] Would perform the following operations:")

    # Step 4: Create new workflow_templates entries
    print("\n[Step 4] Creating new workflow_templates entries...")
    new_templates_to_insert = []
    for wf_id, new_tpl_id in new_template_ids.items():
        doc = {
            "workflow_template_id": new_tpl_id,
            "workflow_template_name": wf_id,
            "created_at": datetime.now(timezone.utc)
        }
        new_templates_to_insert.append(doc)
        print(f"  + {new_tpl_id} ({wf_id})")

    if not dry_run:
        # Use a temporary collection name to avoid conflicts
        db.workflow_templates_new.insert_many(new_templates_to_insert)

    # Step 5: Create workflow_versions entries
    print("\n[Step 5] Creating workflow_versions entries...")
    versions_to_insert = []
    for template in valid_templates:
        old_id = template['workflow_template_id']
        wf_id = template['workflow_id_from_json']
        doc = {
            "workflow_version_id": version_ids[old_id],
            "workflow_template_id": new_template_ids[wf_id],
            "workflow_path": template['workflow_path'],
            "created_at": template.get('created_at', datetime.now(timezone.utc))
        }
        versions_to_insert.append(doc)
        print(f"  + {version_ids[old_id]} -> template {new_template_ids[wf_id]}")
        print(f"      path: {template['workflow_path']}")

    if not dry_run:
        db.workflow_versions.insert_many(versions_to_insert)

    # Step 6: Update keyword_history
    print("\n[Step 6] Updating keyword_history...")
    keyword_count = db.keyword_history.count_documents({})
    print(f"  Total documents: {keyword_count}")

    for old_id, new_id in old_to_new_template.items():
        count = db.keyword_history.count_documents({"workflow_template_id": old_id})
        if count > 0:
            print(f"  Updating {count} documents: {old_id} -> {new_id}")
            if not dry_run:
                db.keyword_history.update_many(
                    {"workflow_template_id": old_id},
                    {"$set": {"workflow_template_id": new_id}}
                )

    # Step 7: Update option_usage
    print("\n[Step 7] Updating option_usage...")
    option_count = db.option_usage.count_documents({})
    print(f"  Total documents: {option_count}")

    for old_id, new_id in old_to_new_template.items():
        count = db.option_usage.count_documents({"workflow_template_id": old_id})
        if count > 0:
            print(f"  Updating {count} documents: {old_id} -> {new_id}")
            if not dry_run:
                db.option_usage.update_many(
                    {"workflow_template_id": old_id},
                    {"$set": {"workflow_template_id": new_id}}
                )

    # Step 8: Update workflows - change workflow_template_id to workflow_version_id
    print("\n[Step 8] Updating workflows...")
    workflow_count = db.workflow_runs.count_documents({})
    print(f"  Total documents: {workflow_count}")

    for old_tpl_id, ver_id in version_ids.items():
        # Find workflows that have this old template_id
        # and update to use workflow_version_id instead
        count = db.workflow_runs.count_documents({"workflow_template_id": old_tpl_id})
        if count > 0:
            print(f"  Updating {count} workflows: template {old_tpl_id} -> version {ver_id}")
            if not dry_run:
                db.workflow_runs.update_many(
                    {"workflow_template_id": old_tpl_id},
                    {
                        "$set": {"workflow_version_id": ver_id},
                        "$unset": {"workflow_template_id": ""}
                    }
                )

    # Step 9: Drop old workflow_templates and rename new one
    print("\n[Step 9] Finalizing collections...")
    if not dry_run:
        # Drop old collection
        db.workflow_templates.drop()
        print("  Dropped old workflow_templates")

        # Rename new collection
        db.workflow_templates_new.rename("workflow_templates")
        print("  Renamed workflow_templates_new -> workflow_templates")
    else:
        print("  Would drop old workflow_templates")
        print("  Would rename workflow_templates_new -> workflow_templates")

    # Step 10: Create indexes
    print("\n[Step 10] Creating indexes...")
    if not dry_run:
        # workflow_templates indexes
        db.workflow_templates.create_index("workflow_template_id", unique=True)
        db.workflow_templates.create_index("workflow_template_name", unique=True)

        # workflow_versions indexes
        db.workflow_versions.create_index("workflow_version_id", unique=True)
        db.workflow_versions.create_index([("workflow_template_id", 1), ("content_hash", 1)], unique=True)
        db.workflow_versions.create_index("workflow_template_id")

        print("  Created indexes for workflow_templates and workflow_versions")
    else:
        print("  Would create indexes for workflow_templates and workflow_versions")

    print("\n" + "="*60)
    if dry_run:
        print("DRY RUN COMPLETE - No changes made")
        print("Run with --execute to perform migration")
    else:
        print("MIGRATION COMPLETE")
    print("="*60)

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Migrate workflow_templates to workflow_templates + workflow_versions schema"
    )
    parser.add_argument(
        "--connection-string",
        default="mongodb://localhost:27017",
        help="MongoDB connection string"
    )
    parser.add_argument(
        "--db-name",
        required=True,
        help="Database name (e.g., workflow_db_dev)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print what would be done, don't make changes"
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually perform the migration"
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="Skip database backup (not recommended)"
    )

    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        print("ERROR: Must specify either --dry-run or --execute")
        sys.exit(1)

    if args.dry_run and args.execute:
        print("ERROR: Cannot specify both --dry-run and --execute")
        sys.exit(1)

    # Connect to MongoDB
    print(f"Connecting to {args.connection_string}...")
    client = MongoClient(args.connection_string)
    db = client[args.db_name]

    # Verify database exists and has data
    collections = db.list_collection_names()
    print(f"Database: {args.db_name}")
    print(f"Collections: {collections}")

    if "workflow_templates" not in collections:
        print("ERROR: workflow_templates collection not found")
        sys.exit(1)

    # Check if already migrated
    if "workflow_versions" in collections:
        print("WARNING: workflow_versions collection already exists!")
        print("This database may have already been migrated.")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            sys.exit(0)

    # Backup database
    if args.execute and not args.skip_backup:
        print("\nCreating database backup...")
        backup_name = backup_database(client, args.db_name)
        print(f"Backup created: {backup_name}")
        print("If migration fails, restore from this backup.")

    # Run migration
    success = migrate(db, dry_run=args.dry_run)

    if not success:
        print("\nMigration failed!")
        sys.exit(1)

    print("\nDone!")


if __name__ == "__main__":
    main()
