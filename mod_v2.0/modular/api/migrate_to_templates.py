"""
Migration script: Migrate option_usage and keyword_history to new normalized format.

New structure:
- workflow_templates: {workflow_template_id (random), workflow_path, created_at}
- option_usage: {workflow_template_id, step_id, module_name, option, created_at, updated_at}
- keyword_history: {workflow_template_id, step_id, module_name, keyword, total_weight, last_used, expires, source, category}

Run this script once to migrate existing data.
"""

import uuid
from datetime import datetime
from pymongo import MongoClient


def generate_template_id() -> str:
    """Generate a random template ID."""
    return f"tpl_{uuid.uuid4().hex[:12]}"


def migrate(connection_string: str = "mongodb://localhost:27017", database_name: str = "workflow_db"):
    """Run the migration."""
    client = MongoClient(connection_string)
    db = client[database_name]

    print("=" * 60)
    print("Starting migration to normalized template structure")
    print("=" * 60)

    # 1. Create workflow_templates from existing workflow paths
    path_to_id = migrate_workflow_templates(db)

    # 2. Migrate option_usage
    migrate_option_usage(db, path_to_id)

    # 3. Migrate keyword_history
    migrate_keyword_history(db, path_to_id)

    print("=" * 60)
    print("Migration complete!")
    print("=" * 60)


def migrate_workflow_templates(db) -> dict:
    """Create workflow_templates collection from existing data.

    Returns:
        Dict mapping workflow_path -> workflow_template_id
    """
    print("\n[1/3] Creating workflow_templates collection...")

    old_option_usage = db["option_usage_old"] if "option_usage_old" in db.list_collection_names() else db["option_usage"]
    old_keyword_history = db["keyword_history_old"] if "keyword_history_old" in db.list_collection_names() else db["keyword_history"]
    templates = db["workflow_templates"]

    # Collect unique workflow paths
    workflow_paths = set()

    for doc in old_option_usage.find():
        path = doc.get("workflow_path") or doc.get("workflow_template_id")
        if path:
            workflow_paths.add(path)

    for doc in old_keyword_history.find():
        path = doc.get("workflow_path") or doc.get("workflow_template_id")
        if path:
            workflow_paths.add(path)

    # Also check workflows collection
    for doc in db["workflows"].find():
        if "workflow_path" in doc:
            workflow_paths.add(doc["workflow_path"])

    print(f"   Found {len(workflow_paths)} unique workflow paths")

    # Build mapping and insert templates
    path_to_id = {}
    inserted = 0

    for path in workflow_paths:
        if not path:
            continue

        # Check if template already exists for this path
        existing = templates.find_one({"workflow_path": path})
        if existing:
            path_to_id[path] = existing["workflow_template_id"]
        else:
            template_id = generate_template_id()
            templates.insert_one({
                "workflow_template_id": template_id,
                "workflow_path": path,
                "created_at": datetime.utcnow()
            })
            path_to_id[path] = template_id
            inserted += 1

    print(f"   Inserted {inserted} workflow templates")
    print(f"   Path to ID mapping: {path_to_id}")

    # Create indexes
    templates.create_index("workflow_template_id", unique=True)
    templates.create_index("workflow_path", unique=True)
    print("   Created indexes on workflow_template_id and workflow_path")

    return path_to_id


def migrate_option_usage(db, path_to_id: dict):
    """Migrate option_usage to normalized format."""
    print("\n[2/3] Migrating option_usage...")

    # Use old collection if it exists from previous migration
    old_collection = db["option_usage_old"] if "option_usage_old" in db.list_collection_names() else db["option_usage"]
    new_collection = db["option_usage_new"]

    # Drop new collection if exists (from previous failed migration)
    new_collection.drop()

    migrated_count = 0
    skipped_count = 0

    for doc in old_collection.find():
        # Handle both old format (workflow_path) and partially migrated (workflow_template_id as path)
        workflow_path = doc.get("workflow_path") or doc.get("workflow_template_id")
        step_id = doc.get("step_id")
        module_name = doc.get("module_name") or doc.get("step_name")

        if not workflow_path:
            skipped_count += 1
            continue

        # Get template ID from mapping
        template_id = path_to_id.get(workflow_path)
        if not template_id:
            print(f"   WARNING: No template ID for path: {workflow_path}")
            skipped_count += 1
            continue

        # Handle old nested format vs new flat format
        usage = doc.get("usage", {})
        if usage:
            # Old nested format: {option: timestamp}
            for option_key, timestamp in usage.items():
                if isinstance(timestamp, str):
                    try:
                        updated_at = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    except:
                        updated_at = datetime.utcnow()
                else:
                    updated_at = timestamp if isinstance(timestamp, datetime) else datetime.utcnow()

                new_collection.insert_one({
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "option": option_key,
                    "created_at": updated_at,
                    "updated_at": updated_at
                })
                migrated_count += 1
        else:
            # Already flat format from previous migration
            option = doc.get("option")
            if option:
                new_collection.insert_one({
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "option": option,
                    "created_at": doc.get("created_at", datetime.utcnow()),
                    "updated_at": doc.get("updated_at", datetime.utcnow())
                })
                migrated_count += 1

    print(f"   Migrated {migrated_count} option records, skipped {skipped_count}")

    # Create indexes (unique to match database_provider)
    new_collection.create_index([
        ("workflow_template_id", 1),
        ("step_id", 1),
        ("module_name", 1),
        ("option", 1)
    ], unique=True)
    print("   Created indexes")

    # Rename collections
    old_count = old_collection.count_documents({})
    print(f"   Old collection had {old_count} documents")

    # Backup old and swap (only if not already backed up)
    if "option_usage_old" not in db.list_collection_names():
        old_collection.rename("option_usage_old")
    else:
        # Drop the current option_usage (which has path as ID)
        db["option_usage"].drop()

    new_collection.rename("option_usage")
    print("   Renamed collections")


def migrate_keyword_history(db, path_to_id: dict):
    """Migrate keyword_history to normalized format."""
    print("\n[3/3] Migrating keyword_history...")

    # Use old collection if it exists from previous migration
    old_collection = db["keyword_history_old"] if "keyword_history_old" in db.list_collection_names() else db["keyword_history"]
    new_collection = db["keyword_history_new"]

    # Drop new collection if exists
    new_collection.drop()

    migrated_count = 0
    skipped_count = 0

    # Hardcoded values for legacy keyword data
    # Keywords are managed in step 1 (user_input) by save_keywords_from_aesthetics module
    LEGACY_STEP_ID = "user_input"
    LEGACY_MODULE_NAME = "save_keywords_from_aesthetics"

    for doc in old_collection.find():
        # Handle both old format (workflow_path) and partially migrated (workflow_template_id as path)
        workflow_path = doc.get("workflow_path") or doc.get("workflow_template_id")

        # Skip if it's already a template ID (tpl_xxx)
        if workflow_path and workflow_path.startswith("tpl_"):
            template_id = workflow_path
        elif not workflow_path:
            skipped_count += 1
            continue
        else:
            # Get template ID from mapping
            template_id = path_to_id.get(workflow_path)
            if not template_id:
                print(f"   WARNING: No template ID for path: {workflow_path}")
                skipped_count += 1
                continue

        # Use existing step_id/module_name if present, otherwise use legacy defaults
        step_id = doc.get("step_id", LEGACY_STEP_ID)
        module_name = doc.get("module_name", LEGACY_MODULE_NAME)

        # Handle old nested format vs new flat format
        keyword_usage = doc.get("keyword_usage", {})
        if keyword_usage:
            # Old nested format: {keyword: {data}}
            for keyword, data in keyword_usage.items():
                if not isinstance(data, dict):
                    continue

                new_collection.insert_one({
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "keyword": keyword,
                    "total_weight": data.get("total_weight", 0),
                    "last_used": data.get("last_used"),
                    "expires": data.get("expires"),
                    "source": data.get("source", "generated"),
                    "category": data.get("category")
                })
                migrated_count += 1
        else:
            # Already flat format from previous migration
            keyword = doc.get("keyword")
            if keyword:
                new_collection.insert_one({
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "keyword": keyword,
                    "total_weight": doc.get("total_weight", 0),
                    "last_used": doc.get("last_used"),
                    "expires": doc.get("expires"),
                    "source": doc.get("source", "generated"),
                    "category": doc.get("category")
                })
                migrated_count += 1

    print(f"   Migrated {migrated_count} keyword records, skipped {skipped_count}")

    # Create indexes (unique to match database_provider)
    new_collection.create_index([
        ("workflow_template_id", 1),
        ("step_id", 1),
        ("module_name", 1),
        ("keyword", 1)
    ], unique=True)
    new_collection.create_index("expires")
    print("   Created indexes")

    # Rename collections
    old_count = old_collection.count_documents({})
    print(f"   Old collection had {old_count} documents")

    # Backup old and swap (only if not already backed up)
    if "keyword_history_old" not in db.list_collection_names():
        old_collection.rename("keyword_history_old")
    else:
        # Drop the current keyword_history (which has path as ID)
        db["keyword_history"].drop()

    new_collection.rename("keyword_history")
    print("   Renamed collections")


def cleanup_old_collections(db):
    """Remove old backup collections after verifying migration."""
    print("\nCleaning up old collections...")
    db["option_usage_old"].drop()
    db["keyword_history_old"].drop()
    print("   Dropped option_usage_old and keyword_history_old")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Migrate to normalized template structure")
    parser.add_argument("--connection", default="mongodb://localhost:27017", help="MongoDB connection string")
    parser.add_argument("--database", default="workflow_db", help="Database name")
    parser.add_argument("--cleanup", action="store_true", help="Remove old backup collections")

    args = parser.parse_args()

    if args.cleanup:
        client = MongoClient(args.connection)
        cleanup_old_collections(client[args.database])
    else:
        migrate(args.connection, args.database)
