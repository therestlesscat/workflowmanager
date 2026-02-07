#!/usr/bin/env python3
"""
Insert invitation codes into the database.

Usage:
    python scripts/insert_invitation_codes.py --db workflow_db --codes "CODE1
    CODE2
    CODE3"

    # Or with max uses:
    python scripts/insert_invitation_codes.py --db workflow_prod_db --codes "ABC123" --max-uses 10
"""

import argparse
from datetime import datetime

from pymongo import MongoClient


def main():
    parser = argparse.ArgumentParser(description="Insert invitation codes into MongoDB")
    parser.add_argument(
        "--db",
        required=True,
        help="Database name (e.g., workflow_db, workflow_prod_db)",
    )
    parser.add_argument(
        "--codes",
        required=True,
        help="Newline-separated invitation codes",
    )
    parser.add_argument(
        "--max-uses",
        type=int,
        default=5,
        help="Maximum uses per code (default: 5)",
    )
    parser.add_argument(
        "--host",
        default="localhost",
        help="MongoDB host (default: localhost)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=27017,
        help="MongoDB port (default: 27017)",
    )
    args = parser.parse_args()

    # Parse newline-separated codes, trim whitespace, filter empty
    codes = [code.strip() for code in args.codes.split("\n")]
    codes = [code for code in codes if code]

    if not codes:
        print("No invitation codes provided.")
        return

    print(f"Database: {args.db}")
    print(f"Max uses: {args.max_uses}")
    print(f"Codes to insert: {len(codes)}")
    print()

    client = MongoClient(args.host, args.port)
    db = client[args.db]
    collection = db.invitation_codes

    now = datetime.utcnow()
    inserted = 0
    skipped = 0

    for code in codes:
        # Check if code already exists
        if collection.find_one({"code": code}):
            print(f"  SKIP: {code} (already exists)")
            skipped += 1
            continue

        doc = {
            "code": code,
            "is_active": True,
            "max_uses": args.max_uses,
            "used_count": 0,
            "usage_history": [],
            "created_at": now,
            "updated_at": now,
        }

        collection.insert_one(doc)
        print(f"  INSERT: {code} (max_uses={args.max_uses})")
        inserted += 1

    print()
    print(f"Done. Inserted: {inserted}, Skipped: {skipped}")

    client.close()


if __name__ == "__main__":
    main()
