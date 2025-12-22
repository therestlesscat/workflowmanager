"""
Diagnostic script to analyze token records for a specific workflow.
Shows token usage by step and model to identify missing or low counts.

Usage:
    python scripts/2025_12_19_diagnose_token_records.py "D:\OMS\2025-12-21\oms3"
    python scripts/2025_12_19_diagnose_token_records.py --workflow-id <workflow_run_id>
"""

import argparse
from pymongo import MongoClient


def diagnose_tokens(project_path: str = None, workflow_run_id: str = None, db_name: str = "workflow_db"):
    client = MongoClient('mongodb://localhost:27017/')
    db = client[db_name]

    # Find workflow
    if workflow_run_id:
        workflow = db.workflow_runs.find_one({'workflow_run_id': workflow_run_id})
    elif project_path:
        # Try both slash formats
        workflow = db.workflow_runs.find_one({'project_path': project_path})
        if not workflow:
            workflow = db.workflow_runs.find_one({'project_path': project_path.replace('\\', '/')})
        if not workflow:
            workflow = db.workflow_runs.find_one({'project_path': project_path.replace('/', '\\')})
    else:
        print("ERROR: Must provide either --project-path or --workflow-id")
        return

    if not workflow:
        print(f"Workflow not found for: {project_path or workflow_run_id}")
        print("\nRecent workflows:")
        for w in db.workflow_runs.find().sort('created_at', -1).limit(10):
            print(f"  {w.get('project_path')} - {w.get('workflow_run_id')}")
        return

    wf_id = workflow['workflow_run_id']
    print(f"Workflow ID: {wf_id}")
    print(f"Project Path: {workflow.get('project_path')}")
    print(f"Status: {workflow.get('status')}")
    print()

    # Get all token records
    tokens = list(db.tokens.find({'workflow_run_id': wf_id}).sort('timestamp', 1))
    print(f"Total token records in database: {len(tokens)}")
    print()

    if not tokens:
        print("No token records found!")
        return

    # Show individual records
    print("Individual token records (chronological):")
    print("-" * 120)
    print(f"{'Step':<25} | {'Module':<25} | {'Model':<15} | {'Prompt':>10} | {'Completion':>10} | {'Cached':>10} | {'Total':>10}")
    print("-" * 120)
    for t in tokens:
        print(f"{t.get('step_id', 'unknown'):<25} | {t.get('module_name', 'unknown'):<25} | {t.get('model', 'unknown'):<15} | {t.get('prompt_tokens', 0):>10,} | {t.get('completion_tokens', 0):>10,} | {t.get('cached_tokens', 0):>10,} | {t.get('total_tokens', 0):>10,}")

    print()

    # Group by step and model
    by_step_model = {}
    for t in tokens:
        key = (t.get('step_id', 'unknown'), t.get('model', 'unknown'))
        if key not in by_step_model:
            by_step_model[key] = {'count': 0, 'prompt': 0, 'completion': 0, 'cached': 0, 'total': 0}
        by_step_model[key]['count'] += 1
        by_step_model[key]['prompt'] += t.get('prompt_tokens', 0)
        by_step_model[key]['completion'] += t.get('completion_tokens', 0)
        by_step_model[key]['cached'] += t.get('cached_tokens', 0)
        by_step_model[key]['total'] += t.get('total_tokens', 0)

    print("Summary by step and model:")
    print("-" * 100)
    print(f"{'Step':<30} | {'Model':<15} | {'Calls':>5} | {'Prompt':>10} | {'Completion':>10} | {'Cached':>10} | {'Total':>10}")
    print("-" * 100)
    for (step, model), data in sorted(by_step_model.items()):
        print(f"{step:<30} | {model:<15} | {data['count']:>5} | {data['prompt']:>10,} | {data['completion']:>10,} | {data['cached']:>10,} | {data['total']:>10,}")

    print()
    print("Grand totals by model:")
    print("-" * 80)
    by_model = {}
    for (step, model), data in by_step_model.items():
        if model not in by_model:
            by_model[model] = {'calls': 0, 'prompt': 0, 'completion': 0, 'cached': 0, 'total': 0}
        by_model[model]['calls'] += data['count']
        by_model[model]['prompt'] += data['prompt']
        by_model[model]['completion'] += data['completion']
        by_model[model]['cached'] += data['cached']
        by_model[model]['total'] += data['total']

    print(f"{'Model':<15} | {'Calls':>5} | {'Prompt':>10} | {'Completion':>10} | {'Cached':>10} | {'Total':>10}")
    print("-" * 80)
    for model, data in sorted(by_model.items()):
        print(f"{model:<15} | {data['calls']:>5} | {data['prompt']:>10,} | {data['completion']:>10,} | {data['cached']:>10,} | {data['total']:>10,}")

    # Calculate grand total
    grand_total = sum(d['total'] for d in by_model.values())
    print("-" * 80)
    print(f"{'GRAND TOTAL':<15} | {sum(d['calls'] for d in by_model.values()):>5} | {sum(d['prompt'] for d in by_model.values()):>10,} | {sum(d['completion'] for d in by_model.values()):>10,} | {sum(d['cached'] for d in by_model.values()):>10,} | {grand_total:>10,}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Diagnose token records for a workflow")
    parser.add_argument("project_path", nargs="?", help="Project folder path")
    parser.add_argument("--workflow-id", help="Workflow ID (alternative to project path)")
    parser.add_argument("--db", default="workflow_db", help="Database name (default: workflow_db)")

    args = parser.parse_args()

    diagnose_tokens(
        project_path=args.project_path,
        workflow_run_id=args.workflow_run_id,
        db_name=args.db
    )
