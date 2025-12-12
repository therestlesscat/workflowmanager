from pymongo import MongoClient
client = MongoClient('mongodb://localhost:27017/')

for db_name in ['workflow_db', 'workflow_prod_db']:
    db = client[db_name]
    coll = db.keyword_history

    print(f'{db_name}:')
    pipeline = [
        {"$group": {"_id": {"module": "$module_name", "source": "$source"}, "count": {"$sum": 1}}}
    ]
    for doc in coll.aggregate(pipeline):
        module = doc['_id']['module']
        source = doc['_id']['source']
        count = doc['count']
        print(f'  {module} / {source}: {count}')
    print()
