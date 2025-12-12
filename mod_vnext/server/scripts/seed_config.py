#!/usr/bin/env python
"""
Seed Config Script - Initialize database configuration for db.query module.

Usage:
    python -m server.scripts.seed_config [--db-name workflow_db] [--force]

Options:
    --db-name    Database name (default: workflow_db)
    --force      Overwrite existing config values
"""

import argparse
import sys
import os

# Add parent directory to path for imports
script_dir = os.path.dirname(os.path.abspath(__file__))
server_dir = os.path.dirname(script_dir)
root_dir = os.path.dirname(server_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from server.api.database_provider import DatabaseProvider


# =============================================================================
# Config Definitions
# =============================================================================

QUERY_SCHEMA = {
    "type": "db.query",
    "name": "query_schema",
    "value": {
        "allowed_operators": [
            # Comparison
            "$eq", "$ne",
            "$gt", "$gte", "$lt", "$lte",
            "$in", "$nin",
            "$exists",
            # Logical
            "$and", "$or", "$not",
            # Expression (for date operations)
            "$expr",
            # Date operators
            "$dateSubtract", "$dateAdd", "$dateDiff"
        ],
        "blocked_operators": [
            "$where",
            "$function",
            "$accumulator"
        ],
        "max_limit": 1000,
        "default_limit": 100
    }
}

KEYWORD_HISTORY_SCHEMA = {
    "type": "db.table_schema",
    "name": "keyword_history",
    "value": {
        "collection": "keyword_history",
        "description": "Tracks keyword usage to prevent repetition",
        "context_filters": {
            "workflow_template_id": "$context.workflow_template_id"
        },
        "queryable_fields": [
            "keyword",
            "total_weight",
            "source",
            "category",
            "last_used",
            "expires"
        ],
        "filterable_fields": [
            "step_id",
            "module_name",
            "keyword",
            "source",
            "category",
            "last_used",
            "expires",
            "total_weight"
        ]
    }
}

OPTION_USAGE_SCHEMA = {
    "type": "db.table_schema",
    "name": "option_usage",
    "value": {
        "collection": "option_usage",
        "description": "Tracks which options users select",
        "context_filters": {
            "workflow_template_id": "$context.workflow_template_id"
        },
        "queryable_fields": [
            "option_value",
            "use_count",
            "last_used",
            "field_name",
            "step_id"
        ],
        "filterable_fields": [
            "step_id",
            "module_name",
            "field_name",
            "option_value",
            "use_count"
        ]
    }
}

ALL_CONFIGS = [
    QUERY_SCHEMA,
    KEYWORD_HISTORY_SCHEMA,
    OPTION_USAGE_SCHEMA
]


# =============================================================================
# Main
# =============================================================================

def seed_config(db: DatabaseProvider, force: bool = False) -> dict:
    """
    Seed configuration values into the database.

    Args:
        db: DatabaseProvider instance
        force: If True, overwrite existing values

    Returns:
        Dict with counts: {created: N, skipped: N, updated: N}
    """
    stats = {"created": 0, "skipped": 0, "updated": 0}

    for config in ALL_CONFIGS:
        config_type = config["type"]
        name = config["name"]
        value = config["value"]

        existing = db.get_config(config_type, name)

        if existing:
            if force:
                db.set_config(config_type, name, value)
                print(f"  Updated: {config_type}/{name}")
                stats["updated"] += 1
            else:
                print(f"  Skipped: {config_type}/{name} (already exists, use --force to overwrite)")
                stats["skipped"] += 1
        else:
            db.set_config(config_type, name, value)
            print(f"  Created: {config_type}/{name}")
            stats["created"] += 1

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Seed database configuration for db.query module"
    )
    parser.add_argument(
        "--db-name",
        default="workflow_db",
        help="MongoDB database name (default: workflow_db)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing config values"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        dest="list_configs",
        help="List current config values instead of seeding"
    )

    args = parser.parse_args()

    print(f"Connecting to database: {args.db_name}")
    db = DatabaseProvider(database_name=args.db_name)

    if args.list_configs:
        print("\nCurrent configuration:")
        print("=" * 60)

        configs = db.list_configs()
        if not configs:
            print("  (no configs found)")
        else:
            for config in configs:
                print(f"\n  [{config['type']}] {config['name']}")
                print(f"    Updated: {config.get('updated_at', 'N/A')}")
                import json
                value_str = json.dumps(config.get('value', {}), indent=6)
                for line in value_str.split('\n'):
                    print(f"    {line}")
        return

    print("\nSeeding configuration...")
    print("-" * 40)

    stats = seed_config(db, force=args.force)

    print("-" * 40)
    print(f"\nDone: {stats['created']} created, {stats['updated']} updated, {stats['skipped']} skipped")


if __name__ == "__main__":
    main()
