from pymongo import MongoClient
from datetime import datetime

client = MongoClient()
db = client['workflow_db']

now = datetime.now().isoformat()
print(f"Current time: {now}")

# Count non-expired
non_expired = list(db.keyword_history.find({'expires': {'$gt': now}}))
print(f"Non-expired keywords: {len(non_expired)}")

if non_expired:
    print("\nSample non-expired:")
    for k in non_expired[:5]:
        print(f"  {k['keyword']}: expires {k['expires']}")
else:
    # Show most recent expires dates
    recent = list(db.keyword_history.find().sort('expires', -1).limit(5))
    print("\nMost recent (all expired):")
    for k in recent:
        print(f"  {k['keyword']}: expires {k['expires']}")
