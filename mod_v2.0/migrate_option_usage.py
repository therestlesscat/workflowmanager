"""
Migrate option usage data from JSON files to MongoDB.

Usage:
    python migrate_option_usage.py
"""

import json
import os
from datetime import datetime

from pymongo import MongoClient


def migrate_option_usage():
    """Migrate option usage from JSON files to MongoDB."""

    # Connect to MongoDB
    client = MongoClient("mongodb://localhost:27017")
    db = client["workflow_db"]
    collection = db["option_usage"]

    # Map of JSON files to workflow paths
    migrations = [
        {
            "json_file": r"D:\openai\mod_vnext\modular\workflows\oms\history\option_usage.json",
            "workflow_path": r"D:\openai\mod_vnext\modular\workflows\oms\workflow_v2.json"
        },
        {
            "json_file": r"D:\openai\mod_vnext\modular\workflows\oms\history\option_usage.json",
            "workflow_path": r"D:\openai\mod_vnext\modular\workflows\oms\workflow_v3.json"
        },
    ]

    total_migrated = 0

    for migration in migrations:
        json_file = migration["json_file"]
        workflow_path = migration["workflow_path"]

        if not os.path.exists(json_file):
            print(f"Skipping {json_file} - file not found")
            continue

        print(f"\nMigrating from: {json_file}")
        print(f"To workflow path: {workflow_path}")

        with open(json_file, 'r') as f:
            usage_data = json.load(f)

        # Structure: {step_id: {module_name: {option_key: timestamp}}}
        for step_id, modules in usage_data.items():
            for module_name, options in modules.items():
                # Check if document already exists
                existing = collection.find_one({
                    "workflow_path": workflow_path,
                    "step_id": step_id,
                    "module_name": module_name
                })

                if existing:
                    # Merge with existing data
                    existing_usage = existing.get("usage", {})
                    merged_usage = {**existing_usage, **options}
                    collection.update_one(
                        {"_id": existing["_id"]},
                        {"$set": {"usage": merged_usage, "updated_at": datetime.utcnow()}}
                    )
                    print(f"  Updated: {step_id}/{module_name} ({len(options)} options)")
                else:
                    # Insert new document
                    collection.insert_one({
                        "workflow_path": workflow_path,
                        "step_id": step_id,
                        "module_name": module_name,
                        "usage": options,
                        "created_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    })
                    print(f"  Inserted: {step_id}/{module_name} ({len(options)} options)")

                total_migrated += len(options)

    print(f"\nMigration complete. Total options migrated: {total_migrated}")

    # Show what's in the database now
    print("\nCurrent option_usage documents in MongoDB:")
    for doc in collection.find():
        print(f"  - {doc['workflow_path']}")
        print(f"    Step: {doc['step_id']}, Module: {doc['module_name']}")
        print(f"    Options: {len(doc.get('usage', {}))} entries")

    client.close()


if __name__ == "__main__":
    migrate_option_usage()
