"""
Download existing media from generated_content collection.

One-time migration script to:
1. Find all generated_content records without local_path
2. Download the files from provider_url
3. Update local_path and extension fields

Usage:
    python scripts/2026_01_19_download_existing_media.py

Configure the IMAGES_PATH below before running.
"""

import os
import sys
import requests
from datetime import datetime
from urllib.parse import urlparse
from pymongo import MongoClient

# =============================================================================
# Configuration - UPDATE THESE BEFORE RUNNING
# =============================================================================

# Hardcoded path for downloaded images
IMAGES_PATH = "/mnt/g/wm/images"  # UPDATE THIS

# MongoDB connection
MONGODB_URI = "mongodb://172.18.48.1:27017"
MONGODB_DATABASE = "workflow_db"

# =============================================================================
# Content-Type and Extension Mapping
# =============================================================================

CONTENT_TYPE_EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/quicktime": "mov",
}

URL_EXTENSIONS = {
    ".png": "png",
    ".jpg": "jpg",
    ".jpeg": "jpg",
    ".webp": "webp",
    ".gif": "gif",
    ".mp4": "mp4",
    ".webm": "webm",
    ".mov": "mov",
}


def get_extension_from_content_type(content_type: str) -> str | None:
    """Get file extension from Content-Type header."""
    mime_type = content_type.split(";")[0].strip().lower()
    return CONTENT_TYPE_EXTENSIONS.get(mime_type)


def get_extension_from_url(url: str) -> str | None:
    """Get file extension from URL path."""
    parsed = urlparse(url)
    path = parsed.path.lower()
    for ext, normalized in URL_EXTENSIONS.items():
        if path.endswith(ext):
            return normalized
    return None


def download_file(url: str, metadata_id: str, content_id: str, index: int, content_type: str) -> tuple[str, str] | None:
    """
    Download a file from URL and save to local storage.

    Returns:
        Tuple of (local_path, extension) or None if download fails
    """
    print(f"  Downloading from {url[:80]}...")

    try:
        response = requests.get(url, timeout=60, stream=True)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"  ERROR: Failed to download: {e}")
        return None

    # Determine extension
    extension = None
    content_type_header = response.headers.get("Content-Type", "")
    if content_type_header:
        extension = get_extension_from_content_type(content_type_header)

    if not extension:
        extension = get_extension_from_url(url)

    if not extension:
        extension = "mp4" if content_type == "video" else "png"
        print(f"  WARNING: Could not determine extension, defaulting to {extension}")

    # Build filename and path
    filename = f"{metadata_id}_{content_id}_{index}.{extension}"
    local_path = os.path.join(IMAGES_PATH, filename)

    # Save file
    try:
        with open(local_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
    except IOError as e:
        print(f"  ERROR: Failed to save file: {e}")
        return None

    print(f"  Saved to {local_path}")
    return local_path, extension


def main():
    # Validate configuration
    if IMAGES_PATH == "/path/to/your/images":
        print("ERROR: Please update IMAGES_PATH in the script before running.")
        sys.exit(1)

    # Create images directory if it doesn't exist
    os.makedirs(IMAGES_PATH, exist_ok=True)
    print(f"Images will be saved to: {IMAGES_PATH}")

    # Connect to MongoDB
    print(f"Connecting to MongoDB: {MONGODB_URI}")
    client = MongoClient(MONGODB_URI)
    db = client[MONGODB_DATABASE]

    # Find all content without local_path
    content_collection = db.generated_content
    query = {"local_path": None}

    total = content_collection.count_documents(query)
    print(f"Found {total} content records to download")

    if total == 0:
        print("Nothing to download. Exiting.")
        return

    # Process each record
    success_count = 0
    error_count = 0
    skip_count = 0

    cursor = content_collection.find(query)
    for i, doc in enumerate(cursor, 1):
        content_id = doc["generated_content_id"]
        metadata_id = doc["content_generation_metadata_id"]
        provider_url = doc.get("provider_url")
        content_type = doc.get("content_type", "image")
        index = doc.get("index", 0)

        print(f"\n[{i}/{total}] Processing {content_id}")

        if not provider_url:
            print("  SKIP: No provider_url")
            skip_count += 1
            continue

        # Download the file
        result = download_file(provider_url, metadata_id, content_id, index, content_type)

        if result is None:
            error_count += 1
            continue

        local_path, extension = result

        # Update the database record
        content_collection.update_one(
            {"generated_content_id": content_id},
            {"$set": {
                "local_path": local_path,
                "extension": extension,
                "downloaded_at": datetime.utcnow(),
            }}
        )
        print(f"  Updated database record")
        success_count += 1

    # Summary
    print(f"\n{'='*50}")
    print(f"Migration complete!")
    print(f"  Success: {success_count}")
    print(f"  Errors:  {error_count}")
    print(f"  Skipped: {skip_count}")
    print(f"  Total:   {total}")

    client.close()


if __name__ == "__main__":
    main()
