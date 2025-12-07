#!/usr/bin/env python
"""
Migration Script - Set up production database with workflow template and history data.

Tasks:
1. Create workflow_prod_db database
2. Add workflow_v3.json to workflow_templates table
3. Migrate option_usage.json to option_usage collection
4. Migrate keyword_history.json to keyword_history collection

Usage:
    python migrate_to_prod.py --mongo mongodb://localhost:27017 --db workflow_prod_db
"""

import argparse
import json
import os
import sys
from datetime import datetime

# Add paths
sys.path.insert(0, os.path.dirname(__file__))


def validate_mongo_uri(uri: str) -> bool:
    """Validate MongoDB URI format"""
    return uri.startswith("mongodb://") or uri.startswith("mongodb+srv://")


def validate_args(args):
    """Validate required arguments with helpful error messages"""
    errors = []

    if not args.mongo:
        errors.append("--mongo is required. Format: mongodb://host:port or mongodb+srv://...")
    elif not validate_mongo_uri(args.mongo):
        errors.append(f"Invalid --mongo format: '{args.mongo}'. Expected: mongodb://host:port or mongodb+srv://...")

    if not args.db:
        errors.append("--db is required. Format: database_name (e.g., workflow_prod_db)")
    elif ' ' in args.db or not args.db.replace('_', '').isalnum():
        errors.append(f"Invalid --db format: '{args.db}'. Use alphanumeric characters and underscores only.")

    if errors:
        for err in errors:
            print(f"Error: {err}")
        sys.exit(1)


def get_step_id_and_module_from_option(option_name: str) -> tuple:
    """
    Map option names from option_usage.json to (step_id, module_name).

    Based on workflow_v3.json step configurations, the options are from step 1 (user_input).
    The old file had "unknown_step" / "user.select_from_list".

    Looking at the option values:
    - Duration: "15 seconds", "30 seconds", "60 seconds" -> select_duration
    - Tones: "Self-Compassion", "Inner Warmth", etc. -> select_tone
    - Themes: "Mindfulness / Meditation", "Healing / Letting Go", etc. -> select_theme
    - Brightness: "Bright Morning", "Soft Dim", etc. -> select_brightness
    - Visual Style: "Realistic Grounded", "Stylized Ethereal", etc. -> select_visual_style
    - Motion: "Barely Moving", "Moderate", "Pronounced", etc. -> (probably part of select_* after visual)
    """
    step_id = "user_input"

    # Duration options
    if "seconds" in option_name.lower():
        return step_id, "select_duration"

    # Brightness options (specific keywords)
    brightness_options = [
        "Bright Morning", "Soft Dim", "Balanced Neutral", "Moody Atmospheric"
    ]
    if option_name in brightness_options:
        return step_id, "select_brightness"

    # Visual style options (specific keywords)
    visual_style_options = [
        "Realistic Grounded", "Stylized Ethereal", "Warm Cinematic",
        "Soft Painterly", "Minimal Clean", "Moody Atmospheric"
    ]
    if option_name in visual_style_options:
        return step_id, "select_visual_style"

    # Motion options
    motion_options = ["Barely Moving", "Subtle", "Moderate", "Pronounced", "Soft Flow"]
    if option_name in motion_options:
        return step_id, "user.select_from_list"  # Motion doesn't have track_usage in step.json

    # Theme options (contain " / ")
    if " / " in option_name:
        return step_id, "select_theme"

    # Everything else is likely a tone (emotional states)
    return step_id, "select_tone"


def migrate_option_usage(db, template_id: str, option_usage_path: str):
    """Migrate option_usage.json to option_usage collection"""
    print(f"\nMigrating option usage from: {option_usage_path}")

    if not os.path.exists(option_usage_path):
        print(f"  Warning: File not found: {option_usage_path}")
        return 0

    with open(option_usage_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Old format: {"unknown_step": {"user.select_from_list": {"option_name": "timestamp"}}}
    migrated = 0
    for step_key, step_data in data.items():
        for module_key, options in step_data.items():
            for option_name, timestamp in options.items():
                # Determine actual step_id and module_name based on option content
                step_id, module_name = get_step_id_and_module_from_option(option_name)

                # Parse timestamp
                if isinstance(timestamp, str):
                    try:
                        ts = datetime.fromisoformat(timestamp)
                    except ValueError:
                        ts = datetime.now()
                else:
                    ts = datetime.now()

                # Upsert to option_usage
                db.option_usage.update_one(
                    {
                        "workflow_template_id": template_id,
                        "step_id": step_id,
                        "module_name": module_name,
                        "option": option_name
                    },
                    {
                        "$set": {
                            "updated_at": ts
                        }
                    },
                    upsert=True
                )
                migrated += 1

    print(f"  Migrated {migrated} option usage records")
    return migrated


def migrate_keyword_history(db, template_id: str, keyword_history_path: str):
    """Migrate keyword_history.json to keyword_history collection"""
    print(f"\nMigrating keyword history from: {keyword_history_path}")

    if not os.path.exists(keyword_history_path):
        print(f"  Warning: File not found: {keyword_history_path}")
        return 0

    with open(keyword_history_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Format: {"keyword_usage": {"keyword": {total_weight, last_used, expires, source, category}}}
    keyword_usage = data.get("keyword_usage", {})

    # Fixed values for keyword history
    step_id = "user_input"
    module_name = "history.keyword_history"

    migrated = 0
    for keyword, info in keyword_usage.items():
        # Parse timestamps
        last_used = info.get("last_used")
        expires = info.get("expires")

        if isinstance(last_used, str):
            try:
                last_used = datetime.fromisoformat(last_used)
            except ValueError:
                last_used = datetime.now()

        if isinstance(expires, str):
            try:
                expires = datetime.fromisoformat(expires)
            except ValueError:
                expires = None

        # Upsert to keyword_history
        db.keyword_history.update_one(
            {
                "workflow_template_id": template_id,
                "step_id": step_id,
                "module_name": module_name,
                "keyword": keyword
            },
            {
                "$set": {
                    "total_weight": info.get("total_weight", 0),
                    "last_used": last_used,
                    "expires": expires,
                    "source": info.get("source", "generated"),
                    "category": info.get("category")
                }
            },
            upsert=True
        )
        migrated += 1

    print(f"  Migrated {migrated} keyword history records")
    return migrated


def main():
    parser = argparse.ArgumentParser(description="Migrate to production database")

    parser.add_argument(
        "--mongo",
        required=True,
        help="MongoDB connection URI (format: mongodb://host:port or mongodb+srv://...)"
    )
    parser.add_argument(
        "--db",
        required=True,
        help="MongoDB database name (format: alphanumeric with underscores, e.g., workflow_prod_db)"
    )
    parser.add_argument(
        "--workflow-template",
        default=r"D:\openai\mod_vnext\modular\workflows\oms\workflow_v3.json",
        help="Path to workflow template JSON"
    )
    parser.add_argument(
        "--option-usage",
        default=r"D:\openai\mod_v1.4\modular\history\option_usage.json",
        help="Path to option_usage.json to migrate"
    )
    parser.add_argument(
        "--keyword-history",
        default=r"D:\openai\mod_v1.4\modular\workflows\oms\history\keyword_history.json",
        help="Path to keyword_history.json to migrate"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes"
    )

    args = parser.parse_args()

    # Validate arguments
    validate_args(args)

    print("=" * 60)
    print("Production Database Migration")
    print("=" * 60)
    print(f"MongoDB URI: {args.mongo}")
    print(f"Database: {args.db}")
    print(f"Workflow Template: {args.workflow_template}")
    print(f"Option Usage: {args.option_usage}")
    print(f"Keyword History: {args.keyword_history}")
    print(f"Dry Run: {args.dry_run}")
    print()

    if args.dry_run:
        print("DRY RUN - No changes will be made")
        print()

    # Connect to MongoDB
    from pymongo import MongoClient

    print("Connecting to MongoDB...")
    client = MongoClient(args.mongo)
    db = client[args.db]

    # Test connection
    try:
        client.admin.command('ping')
        print("  Connected successfully!")
    except Exception as e:
        print(f"  Connection failed: {e}")
        sys.exit(1)

    if args.dry_run:
        print("\nDry run complete. Run without --dry-run to execute migration.")
        return

    # 1. Add workflow template
    print(f"\nAdding workflow template: {args.workflow_template}")

    if not os.path.exists(args.workflow_template):
        print(f"  Error: File not found: {args.workflow_template}")
        sys.exit(1)

    # Normalize path
    workflow_path = os.path.abspath(args.workflow_template)

    # Check if already exists
    existing = db.workflow_templates.find_one({"workflow_path": workflow_path})
    if existing:
        template_id = existing["workflow_template_id"]
        print(f"  Template already exists: {template_id}")
    else:
        # Create new template entry
        import uuid
        template_id = f"tmpl_{uuid.uuid7().hex}"

        # Load workflow to get name
        with open(workflow_path, 'r', encoding='utf-8') as f:
            workflow = json.load(f)

        db.workflow_templates.insert_one({
            "workflow_template_id": template_id,
            "workflow_path": workflow_path,
            "name": workflow.get("name", "Unknown"),
            "version": workflow.get("version", "1.0"),
            "created_at": datetime.now()
        })
        print(f"  Created template: {template_id}")

    # 2. Migrate option usage
    option_count = migrate_option_usage(db, template_id, args.option_usage)

    # 3. Migrate keyword history
    keyword_count = migrate_keyword_history(db, template_id, args.keyword_history)

    # Summary
    print("\n" + "=" * 60)
    print("Migration Complete!")
    print("=" * 60)
    print(f"  Database: {args.db}")
    print(f"  Template ID: {template_id}")
    print(f"  Option Usage Records: {option_count}")
    print(f"  Keyword History Records: {keyword_count}")
    print()

    # Create indexes
    print("Creating indexes...")

    # workflow_templates
    db.workflow_templates.create_index("workflow_template_id", unique=True)
    db.workflow_templates.create_index("workflow_path", unique=True)

    # option_usage
    db.option_usage.create_index([
        ("workflow_template_id", 1),
        ("step_id", 1),
        ("module_name", 1),
        ("option", 1)
    ], unique=True)

    # keyword_history
    db.keyword_history.create_index([
        ("workflow_template_id", 1),
        ("step_id", 1),
        ("module_name", 1),
        ("keyword", 1)
    ], unique=True)
    db.keyword_history.create_index("expires")

    print("  Indexes created")
    print("\nMigration complete!")

    client.close()


if __name__ == "__main__":
    main()
