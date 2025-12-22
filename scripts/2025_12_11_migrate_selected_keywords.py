"""
Migrate selected keywords from aesthetic_concepts.json files to workflow_prod_db.

This script recovers selected keywords that weren't saved due to a bug in the
parameter resolver that couldn't handle dynamic array indexing.

Usage:
    python scripts/migrate_selected_keywords.py --dry-run  # Preview changes
    python scripts/migrate_selected_keywords.py            # Execute migration
"""

import os
import sys
import json
import argparse
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient


class KeywordMigration:
    """Migrate selected keywords from project files to database."""

    def __init__(self, db_name: str = 'workflow_prod_db', dry_run: bool = True):
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client[db_name]
        self.dry_run = dry_run

        # Config
        self.selected_expiry_days = 10  # Days until selected keywords expire
        self.cutoff_date = datetime(2025, 12, 5, 14, 0, 32)  # Last successful save

        # Stats
        self.stats = {
            'events_processed': 0,
            'events_skipped': 0,
            'keywords_inserted': 0,
            'keywords_updated': 0,
            'keywords_skipped': 0,
            'errors': []
        }

    def run(self) -> Dict[str, Any]:
        """Run the migration."""
        print(f"{'[DRY RUN] ' if self.dry_run else ''}Starting keyword migration...")
        print(f"Cutoff date: {self.cutoff_date.isoformat()}")
        print()

        # Get all select_concept completions after cutoff
        events = self._get_selection_events()
        print(f"Found {len(events)} selection events after cutoff")
        print()

        for event in events:
            self._process_event(event)

        self._print_summary()
        return self.stats

    def _get_selection_events(self) -> List[Dict]:
        """Get all select_concept completion events after cutoff date."""
        return list(self.db.events.find({
            'event_type': 'module_completed',
            'module_name': 'select_concept',
            'timestamp': {'$gt': self.cutoff_date}
        }).sort('timestamp', 1))

    def _process_event(self, event: Dict) -> None:
        """Process a single selection event."""
        self.stats['events_processed'] += 1

        workflow_run_id = event.get('workflow_run_id')
        timestamp = event.get('timestamp')
        step_id = event.get('step_id')

        # Get workflow to find project path
        workflow = self.db.workflow_runs.find_one({'workflow_run_id': workflow_run_id})
        if not workflow:
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"Workflow {workflow_run_id} not found")
            return

        project_path = workflow.get('project_path')
        if not project_path:
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"No project_path for workflow {workflow_run_id}")
            return

        # Get selected indices
        data = event.get('data', {})
        state_mapped = data.get('_state_mapped', {})
        indices = state_mapped.get('selected_concept_indices', data.get('selected_indices'))

        if not indices or len(indices) < 3:
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"Invalid indices for workflow {workflow_run_id}: {indices}")
            return

        concept_idx = indices[1]
        idea_idx = indices[2]

        # Load aesthetic_concepts.json
        ac_path = os.path.join(project_path, 'ws', 'aesthetic_concepts.json')
        if not os.path.exists(ac_path):
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"File not found: {ac_path}")
            return

        try:
            with open(ac_path, 'r', encoding='utf-8') as f:
                ac_data = json.load(f)
        except Exception as e:
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"Error reading {ac_path}: {e}")
            return

        # Extract keywords
        concepts = ac_data.get('aesthetic_concepts', [])
        if concept_idx >= len(concepts):
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"Concept index {concept_idx} out of range for {ac_path}")
            return

        concept = concepts[concept_idx]
        ideas = concept.get('ideas', [])
        if idea_idx >= len(ideas):
            self.stats['events_skipped'] += 1
            self.stats['errors'].append(f"Idea index {idea_idx} out of range for {ac_path}")
            return

        idea = ideas[idea_idx]

        # Get workflow template name
        workflow_template_name = workflow.get('workflow_template_name', 'oms_workflow_v3')

        # Calculate expiry
        if isinstance(timestamp, datetime):
            expires = timestamp + timedelta(days=self.selected_expiry_days)
        else:
            expires = datetime.now() + timedelta(days=self.selected_expiry_days)

        # Process keywords
        project_name = os.path.basename(project_path)
        date_name = os.path.basename(os.path.dirname(project_path))
        print(f"  {date_name}/{project_name}: concept[{concept_idx}].idea[{idea_idx}]")

        # Aesthetic keywords
        for kw_data in concept.get('aesthetic_keywords', []):
            self._save_keyword(
                keyword=kw_data.get('keyword', ''),
                weight=kw_data.get('weight', 50),
                category=kw_data.get('category'),
                workflow_template_name=workflow_template_name,
                step_id=step_id,
                module_name='select_concept',
                timestamp=timestamp,
                expires=expires
            )

        # Idea keywords
        for kw_data in idea.get('idea_keywords', []):
            self._save_keyword(
                keyword=kw_data.get('keyword', ''),
                weight=kw_data.get('weight', 50),
                category=kw_data.get('category'),
                workflow_template_name=workflow_template_name,
                step_id=step_id,
                module_name='select_concept',
                timestamp=timestamp,
                expires=expires
            )

    def _save_keyword(
        self,
        keyword: str,
        weight: int,
        category: Optional[str],
        workflow_template_name: str,
        step_id: str,
        module_name: str,
        timestamp: datetime,
        expires: datetime
    ) -> None:
        """Save or update a keyword in the database."""
        keyword = keyword.lower().strip()
        if not keyword:
            return

        # Format timestamps
        if isinstance(timestamp, datetime):
            last_used_str = timestamp.isoformat()
        else:
            last_used_str = str(timestamp)

        if isinstance(expires, datetime):
            expires_str = expires.isoformat()
        else:
            expires_str = str(expires)

        # Check if keyword exists
        existing = self.db.keyword_history.find_one({
            'workflow_template_name': workflow_template_name,
            'keyword': keyword
        })

        if existing:
            # Check if existing has more recent last_used
            existing_last_used = existing.get('last_used')
            if existing_last_used:
                if isinstance(existing_last_used, datetime):
                    existing_ts = existing_last_used
                else:
                    try:
                        existing_ts = datetime.fromisoformat(str(existing_last_used))
                    except:
                        existing_ts = datetime.min

                if isinstance(timestamp, datetime):
                    new_ts = timestamp
                else:
                    new_ts = datetime.min

                if existing_ts >= new_ts:
                    self.stats['keywords_skipped'] += 1
                    return

            # Update existing
            if not self.dry_run:
                self.db.keyword_history.update_one(
                    {'_id': existing['_id']},
                    {'$set': {
                        'source': 'selected',
                        'last_used': last_used_str,
                        'expires': expires_str,
                        'weight': weight,
                        'category': category
                    }}
                )
            self.stats['keywords_updated'] += 1
        else:
            # Insert new
            if not self.dry_run:
                self.db.keyword_history.insert_one({
                    'workflow_template_name': workflow_template_name,
                    'step_id': step_id,
                    'module_name': module_name,
                    'keyword': keyword,
                    'weight': weight,
                    'category': category,
                    'source': 'selected',
                    'last_used': last_used_str,
                    'expires': expires_str
                })
            self.stats['keywords_inserted'] += 1

    def _print_summary(self) -> None:
        """Print migration summary."""
        print()
        print("=" * 50)
        print(f"{'[DRY RUN] ' if self.dry_run else ''}Migration Summary")
        print("=" * 50)
        print(f"Events processed: {self.stats['events_processed']}")
        print(f"Events skipped:   {self.stats['events_skipped']}")
        print(f"Keywords inserted: {self.stats['keywords_inserted']}")
        print(f"Keywords updated:  {self.stats['keywords_updated']}")
        print(f"Keywords skipped:  {self.stats['keywords_skipped']}")

        if self.stats['errors']:
            print()
            print(f"Errors ({len(self.stats['errors'])}):")
            for err in self.stats['errors'][:10]:
                print(f"  - {err}")
            if len(self.stats['errors']) > 10:
                print(f"  ... and {len(self.stats['errors']) - 10} more")


def main():
    parser = argparse.ArgumentParser(description='Migrate selected keywords to database')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without saving')
    parser.add_argument('--db', default='workflow_prod_db', help='Database name')
    args = parser.parse_args()

    migration = KeywordMigration(db_name=args.db, dry_run=args.dry_run)
    migration.run()


if __name__ == '__main__':
    main()
