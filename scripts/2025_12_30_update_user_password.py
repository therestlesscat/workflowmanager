"""
Create or update users with email and password.

Usage:
    # Create a new user (fails if email exists)
    python scripts/2025_12_30_update_user_password.py <db_name> --create --email <email> --password <password>

    # Update user by email (creates if not found)
    python scripts/2025_12_30_update_user_password.py <db_name> --update --email <email> --password <password>

Examples:
    # Create new user
    python scripts/2025_12_30_update_user_password.py workflow_db --create --email admin@example.com --password mypassword

    # Update existing user (or create if email not found)
    python scripts/2025_12_30_update_user_password.py workflow_db --update --email admin@example.com --password newpassword
"""

import sys
import os
import argparse
import uuid
from datetime import datetime
from getpass import getpass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient
from server.api.auth import hash_password


def create_user(db, email: str, password: str, username: str = None) -> dict:
    """Create a new user. Fails if email already exists."""
    existing = db.users.find_one({"email": email})
    if existing:
        raise ValueError(f"User with email '{email}' already exists (user_id: {existing['user_id']})")

    user_id = f"usr_{uuid.uuid4().hex[:12]}"

    if not username:
        username = email.split("@")[0]

    # Ensure unique username
    if db.users.find_one({"username": username}):
        username = f"{username}_{uuid.uuid4().hex[:4]}"

    password_hash = hash_password(password)

    user_doc = {
        "user_id": user_id,
        "email": email,
        "username": username,
        "password_hash": password_hash,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "auth_providers": []
    }

    db.users.insert_one(user_doc)
    return user_doc


def update_user(db, email: str, password: str, username: str = None) -> tuple[dict, bool]:
    """
    Update user by email. Creates new user if email not found.

    Returns:
        Tuple of (user_doc, was_created)
    """
    user = db.users.find_one({"email": email})
    password_hash = hash_password(password)

    if user:
        # Update existing user
        db.users.update_one(
            {"email": email},
            {
                "$set": {
                    "password_hash": password_hash,
                    "is_active": True,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        return user, False
    else:
        # Create new user
        user_doc = create_user(db, email, password, username)
        return user_doc, True


def main():
    parser = argparse.ArgumentParser(description="Create or update users with email and password")
    parser.add_argument("db_name", help="Database name (workflow_db or workflow_prod_db)")

    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--create", action="store_true", help="Create new user (fails if email exists)")
    action.add_argument("--update", action="store_true", help="Update by email (creates if not found)")

    parser.add_argument("--email", required=True, help="Email address")
    parser.add_argument("--username", help="Username (defaults to email prefix)")
    parser.add_argument("--password", help="Password (will prompt if not provided)")
    parser.add_argument("--mongo-uri", default="mongodb://localhost:27017", help="MongoDB URI")

    args = parser.parse_args()

    # Get password
    password = args.password
    if not password:
        password = getpass("Enter password: ")
        password_confirm = getpass("Confirm password: ")
        if password != password_confirm:
            print("Error: Passwords do not match")
            sys.exit(1)

    if len(password) < 8:
        print("Error: Password must be at least 8 characters")
        sys.exit(1)

    client = MongoClient(args.mongo_uri)
    db = client[args.db_name]

    try:
        if args.create:
            user = create_user(db, args.email, password, args.username)
            print(f"\n{'='*50}")
            print("USER CREATED")
            print(f"{'='*50}")
            print(f"  Database: {args.db_name}")
            print(f"  User ID:  {user['user_id']}")
            print(f"  Email:    {user['email']}")
            print(f"  Username: {user['username']}")

        elif args.update:
            user, was_created = update_user(db, args.email, password, args.username)
            print(f"\n{'='*50}")
            print("USER CREATED" if was_created else "USER UPDATED")
            print(f"{'='*50}")
            print(f"  Database: {args.db_name}")
            print(f"  User ID:  {user['user_id']}")
            print(f"  Email:    {args.email}")
            print(f"  Username: {user.get('username')}")

        print(f"\nLogin with: {args.email}")

    except ValueError as e:
        print(f"\nError: {e}")
        sys.exit(1)
    finally:
        client.close()


if __name__ == "__main__":
    main()
