"""
Create User Script

Manually create a user with email/password for web UI login.
Also creates an API access key for CLI usage.

Usage:
    .venv/bin/python scripts/2025_12_30_create_user.py <db_name> --email <email> --password <password> [--username <username>]

Examples:
    # Create user in dev database
    .venv/bin/python scripts/2025_12_30_create_user.py workflow_db --email admin@example.com --password mysecretpassword

    # Create user with custom username
    .venv/bin/python scripts/2025_12_30_create_user.py workflow_db --email admin@example.com --password mysecretpassword --username admin

    # Create user in production database
    .venv/bin/python scripts/2025_12_30_create_user.py workflow_prod_db --email user@example.com --password strongpassword123

    # Connect to remote MongoDB
    .venv/bin/python scripts/2025_12_30_create_user.py workflow_db --email admin@example.com --password mysecretpassword --mongo-uri mongodb://192.168.1.181:27017
"""

import sys
import os
import argparse
import uuid
from datetime import datetime
from getpass import getpass

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient

# Import auth utilities for password hashing
from backend.server.api.auth import hash_password


def create_user(
    db,
    email: str,
    password: str,
    username: str = None
) -> dict:
    """
    Create a new user with password.

    Args:
        db: MongoDB database instance
        email: User's email (must be unique)
        password: Plain text password (will be hashed)
        username: Optional username (defaults to email)

    Returns:
        Created user document (without password_hash)

    Raises:
        ValueError: If email already exists
    """
    # Check if email already exists
    existing = db.users.find_one({"email": email})
    if existing:
        raise ValueError(f"User with email '{email}' already exists")

    # Generate user_id
    user_id = f"user_{uuid.uuid4().hex[:12]}"

    # Use email as username if not provided
    if not username:
        username = email.split("@")[0]

    # Check if username already exists
    existing_username = db.users.find_one({"username": username})
    if existing_username:
        # Append random suffix
        username = f"{username}_{uuid.uuid4().hex[:4]}"

    # Hash password
    password_hash = hash_password(password)

    # Create user document
    user_doc = {
        "user_id": user_id,
        "email": email,
        "username": username,
        "password_hash": password_hash,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "auth_providers": []  # Empty for now, for future OAuth support
    }

    db.users.insert_one(user_doc)

    # Return without password_hash
    return {
        "user_id": user_id,
        "email": email,
        "username": username,
        "is_active": True,
        "created_at": user_doc["created_at"]
    }


def create_access_key(db, user_id: str, name: str = "default") -> dict:
    """
    Create an API access key for CLI usage.

    Args:
        db: MongoDB database instance
        user_id: User's ID
        name: Name for the access key

    Returns:
        Created access key document (includes the actual key - only shown once!)
    """
    import secrets

    access_key_id = f"key_{uuid.uuid4().hex[:12]}"
    access_key = f"wfk_{secrets.token_urlsafe(32)}"

    doc = {
        "access_key_id": access_key_id,
        "user_id": user_id,
        "access_key": access_key,
        "name": name,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "last_used_at": None,
        "expires_at": None  # No expiration
    }

    db.access_keys.insert_one(doc)

    return doc


def main():
    parser = argparse.ArgumentParser(
        description="Create a user with email/password for web UI login"
    )
    parser.add_argument(
        "db_name",
        help="Database name (e.g., workflow_db, workflow_prod_db)"
    )
    parser.add_argument(
        "--email",
        required=True,
        help="User's email address"
    )
    parser.add_argument(
        "--password",
        help="User's password (will prompt if not provided)"
    )
    parser.add_argument(
        "--username",
        help="Optional username (defaults to email prefix)"
    )
    parser.add_argument(
        "--no-access-key",
        action="store_true",
        help="Don't create an API access key"
    )
    parser.add_argument(
        "--mongo-uri",
        default="mongodb://localhost:27017",
        help="MongoDB connection URI"
    )

    args = parser.parse_args()

    # Get password if not provided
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

    # Connect to database
    print(f"\nConnecting to {args.db_name}...")
    client = MongoClient(args.mongo_uri)
    db = client[args.db_name]

    try:
        # Create user
        print(f"Creating user with email: {args.email}")
        user = create_user(db, args.email, password, args.username)

        print("\n" + "=" * 60)
        print("USER CREATED SUCCESSFULLY")
        print("=" * 60)
        print(f"  User ID:  {user['user_id']}")
        print(f"  Email:    {user['email']}")
        print(f"  Username: {user['username']}")

        # Create access key unless --no-access-key
        if not args.no_access_key:
            print("\nCreating API access key...")
            access_key = create_access_key(db, user["user_id"], "CLI Access")

            print("\n" + "=" * 60)
            print("API ACCESS KEY (save this - shown only once!)")
            print("=" * 60)
            print(f"  Key ID:     {access_key['access_key_id']}")
            print(f"  Access Key: {access_key['access_key']}")
            print("\n  Use this in CLI with: X-Access-Key header")

        print("\n" + "=" * 60)
        print("LOGIN CREDENTIALS")
        print("=" * 60)
        print(f"  Email:    {args.email}")
        print(f"  Password: (the one you entered)")
        print("\n  Use these to login at the web UI")

    except ValueError as e:
        print(f"\nError: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nError creating user: {e}")
        sys.exit(1)
    finally:
        client.close()


if __name__ == "__main__":
    main()
