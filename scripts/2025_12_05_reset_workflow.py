from pymongo import MongoClient
c = MongoClient('mongodb://localhost:27017')
db = c.workflow_db

workflow_run_id = 'wf_b2d06abe9d95'

# Delete events for music_generation step only
result = db.events.delete_many({
    'workflow_run_id': workflow_run_id,
    'step_id': {'$in': ['music_generation']}
})
print(f'Deleted {result.deleted_count} events')

# Update workflow to end of text_colors step
db.workflow_runs.update_one(
    {'workflow_run_id': workflow_run_id},
    {'$set': {'current_step': 'text_colors', 'status': 'processing'}}
)
print('Reset workflow to text_colors step (will proceed to music_generation on resume)')
