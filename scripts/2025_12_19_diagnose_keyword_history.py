"""
Diagnose keyword_history issues in workflow_prod_db.

Checks:
1. Document distribution by source (generated vs selected)
2. Document distribution by module_name
3. Expiry status (expired vs active)
4. Recent documents (last 7 days)

Usage:
    python scripts/2025_12_19_diagnose_keyword_history.py
"""

import argparse
from datetime import datetime, timedelta
from pymongo import MongoClient


def diagnose(db_name: str = 'workflow_prod_db'):
    """Diagnose keyword_history issues."""
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    print(f"Diagnosing keyword_history in {db_name}...")
    print(f"Current time: {datetime.now().isoformat()}")
    print()

    # 1. Total documents
    total = db.keyword_history.count_documents({})
    print(f"=== Total documents: {total} ===")
    print()

    # 2. Distribution by source
    print("=== Distribution by source ===")
    sources = db.keyword_history.distinct('source')
    for source in sources:
        count = db.keyword_history.count_documents({'source': source})
        print(f"  {source}: {count}")
    print()

    # 3. Distribution by module_name
    print("=== Distribution by module_name ===")
    module_names = db.keyword_history.distinct('module_name')
    for module_name in module_names:
        count = db.keyword_history.count_documents({'module_name': module_name})
        source_breakdown = {}
        for source in sources:
            src_count = db.keyword_history.count_documents({
                'module_name': module_name,
                'source': source
            })
            if src_count > 0:
                source_breakdown[source] = src_count
        print(f"  {module_name}: {count} {source_breakdown}")
    print()

    # 4. Distribution by step_id
    print("=== Distribution by step_id ===")
    step_ids = db.keyword_history.distinct('step_id')
    for step_id in step_ids:
        count = db.keyword_history.count_documents({'step_id': step_id})
        print(f"  {step_id}: {count}")
    print()

    # 5. Expiry status
    print("=== Expiry status ===")
    now = datetime.now()

    # Documents with datetime expires field
    expired_count = 0
    active_count = 0
    no_expires_count = 0

    for doc in db.keyword_history.find():
        expires = doc.get('expires')
        if expires is None:
            no_expires_count += 1
        elif isinstance(expires, datetime):
            if expires < now:
                expired_count += 1
            else:
                active_count += 1
        elif isinstance(expires, str):
            try:
                exp_dt = datetime.fromisoformat(expires.replace('Z', '+00:00'))
                if exp_dt < now:
                    expired_count += 1
                else:
                    active_count += 1
            except:
                no_expires_count += 1
        else:
            no_expires_count += 1

    print(f"  Active (not expired): {active_count}")
    print(f"  Expired: {expired_count}")
    print(f"  No expires field: {no_expires_count}")
    print()

    # 6. Recent documents (last 7 days by last_used)
    print("=== Recent activity (last 7 days) ===")
    seven_days_ago = now - timedelta(days=7)

    recent_count = 0
    recent_selected = 0
    recent_generated = 0

    for doc in db.keyword_history.find():
        last_used = doc.get('last_used')
        if last_used is None:
            continue

        if isinstance(last_used, datetime):
            last_dt = last_used
        elif isinstance(last_used, str):
            try:
                last_dt = datetime.fromisoformat(last_used.replace('Z', '+00:00'))
            except:
                continue
        else:
            continue

        if last_dt > seven_days_ago:
            recent_count += 1
            if doc.get('source') == 'selected':
                recent_selected += 1
            else:
                recent_generated += 1

    print(f"  Total recent: {recent_count}")
    print(f"  Recent selected: {recent_selected}")
    print(f"  Recent generated: {recent_generated}")
    print()

    # 7. Sample documents with source='selected'
    print("=== Sample 'selected' documents ===")
    selected_docs = list(db.keyword_history.find({'source': 'selected'}).limit(5))
    if selected_docs:
        for doc in selected_docs:
            print(f"  keyword: {doc.get('keyword')}")
            print(f"    step_id: {doc.get('step_id')}")
            print(f"    module_name: {doc.get('module_name')}")
            print(f"    last_used: {doc.get('last_used')}")
            print(f"    expires: {doc.get('expires')}")
            print()
    else:
        print("  No documents with source='selected' found!")
        print()

    # 8. Check what the db.query filter would match
    print("=== Simulating db.query filter for 'selected' ===")
    print("Filter: step_id='user_input', module_name='save_keywords', source='selected'")
    matching = db.keyword_history.count_documents({
        'step_id': 'user_input',
        'module_name': 'save_keywords',
        'source': 'selected'
    })
    print(f"  Matching documents: {matching}")
    print()

    # 9. Check what save_keywords module produced
    print("=== Documents from 'save_keywords' module ===")
    save_keywords_docs = list(db.keyword_history.find({'module_name': 'save_keywords'}).limit(10))
    if save_keywords_docs:
        print(f"  Total: {db.keyword_history.count_documents({'module_name': 'save_keywords'})}")
        print("  Sample:")
        for doc in save_keywords_docs[:3]:
            print(f"    {doc.get('keyword')}: source={doc.get('source')}, step={doc.get('step_id')}")
    else:
        print("  No documents with module_name='save_keywords' found!")
    print()

    # 10. Check what update_selected_keywords module produced
    print("=== Documents from 'update_selected_keywords' module ===")
    update_docs = list(db.keyword_history.find({'module_name': 'update_selected_keywords'}).limit(10))
    if update_docs:
        print(f"  Total: {db.keyword_history.count_documents({'module_name': 'update_selected_keywords'})}")
        print("  Sample:")
        for doc in update_docs[:3]:
            print(f"    {doc.get('keyword')}: source={doc.get('source')}, step={doc.get('step_id')}")
    else:
        print("  No documents with module_name='update_selected_keywords' found!")
    print()

    print("=" * 50)
    print("Diagnosis complete!")


def main():
    parser = argparse.ArgumentParser(description='Diagnose keyword_history issues')
    parser.add_argument('--db', default='workflow_prod_db', help='Database name')
    args = parser.parse_args()

    diagnose(args.db)


if __name__ == '__main__':
    main()
