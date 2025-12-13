"""
Analyze database corruption in keyword_history and workflow_templates collections.

This script identifies mismatched workflow_template_id values and provides
information needed for the fix migration.

Usage:
    python scripts/2025_12_13_analyze_db_corruption.py
"""

from pymongo import MongoClient


def analyze_corruption(db_name: str = 'workflow_db'):
    """Analyze database for corruption issues."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    print(f"=== Analyzing {db_name} ===")
    print()

    # 1. Show workflow_templates
    print("=== workflow_templates ===")
    templates = list(db.workflow_templates.find())
    for doc in templates:
        print(f"  _id (ObjectId): {doc['_id']}")
        print(f"  workflow_template_id: {doc.get('workflow_template_id')}")
        print(f"  workflow_template_name: {doc.get('workflow_template_name')}")
        print()

    # 2. Check keyword_history workflow_template_id values
    print("=== keyword_history workflow_template_id distribution ===")
    unique_ids = db.keyword_history.distinct('workflow_template_id')
    for uid in unique_ids:
        count = db.keyword_history.count_documents({'workflow_template_id': uid})
        # Check if this matches a template's actual ID or ObjectId
        matches_id = any(t.get('workflow_template_id') == uid for t in templates)
        matches_objectid = any(str(t['_id']) == uid for t in templates)
        status = "CORRECT" if matches_id else ("WRONG (ObjectId)" if matches_objectid else "ORPHAN")
        print(f"  {uid}: {count} documents [{status}]")

    print()

    # 3. Check option_usage workflow_template_id values
    print("=== option_usage workflow_template_id distribution ===")
    unique_ids = db.option_usage.distinct('workflow_template_id')
    for uid in unique_ids:
        count = db.option_usage.count_documents({'workflow_template_id': uid})
        matches_id = any(t.get('workflow_template_id') == uid for t in templates)
        matches_objectid = any(str(t['_id']) == uid for t in templates)
        status = "CORRECT" if matches_id else ("WRONG (ObjectId)" if matches_objectid else "ORPHAN")
        print(f"  {uid}: {count} documents [{status}]")

    print()

    # 4. Check for old-style fields
    print("=== Check for old-style fields ===")
    old_style_kh = db.keyword_history.count_documents({'workflow_template_name': {'$exists': True}})
    print(f"keyword_history with 'workflow_template_name' field: {old_style_kh}")

    old_style_ou = db.option_usage.count_documents({'workflow_template_name': {'$exists': True}})
    print(f"option_usage with 'workflow_template_name' field: {old_style_ou}")

    if old_style_kh > 0:
        print()
        print("Sample old-style keyword_history doc:")
        sample = db.keyword_history.find_one({'workflow_template_name': {'$exists': True}})
        for k, v in sample.items():
            print(f"  {k}: {v}")

    print()

    # 5. Summary
    print("=== Summary ===")
    total_kh = db.keyword_history.count_documents({})
    total_ou = db.option_usage.count_documents({})
    print(f"Total keyword_history documents: {total_kh}")
    print(f"Total option_usage documents: {total_ou}")
    print(f"Total workflow_templates: {len(templates)}")


if __name__ == '__main__':
    analyze_corruption('workflow_db')
