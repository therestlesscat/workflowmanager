"""
Keyword History Module - Track aesthetic keywords for duplicate prevention

Storage Structure:
- keyword_history.json: Keyword usage tracking with weights and expiry
"""

import os
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class LoadKeywordHistoryModule(Module):
    """
    Load keyword history and generate exclusion list based on weight and expiry.

    Uses reserved slots approach:
    - First N slots for selected keywords (sorted by weight)
    - Remaining slots for generated keywords (sorted by weight)

    Inputs:
        - history_file: Path to keyword history JSON file
        - generated_expiry_days: Days until generated keywords expire (default: 5)
        - selected_expiry_days: Days until selected keywords expire (default: 10)
        - max_selected_keywords: Max slots for selected keywords (default: 30)
        - max_generated_keywords: Max slots for generated keywords (default: 20)

    Outputs:
        - keyword_exclusion_list: Formatted list of keywords to exclude
        - keyword_stats: Statistics about keyword history
        - keyword_history: Full history data for later updates
    """

    @property
    def module_id(self) -> str:
        return "history.load_keyword_history"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to keyword history JSON file"
            ),
            ModuleInput(
                name="generated_expiry_days",
                type="number",
                required=False,
                default=5,
                description="Days until generated keywords expire"
            ),
            ModuleInput(
                name="selected_expiry_days",
                type="number",
                required=False,
                default=10,
                description="Days until selected keywords expire"
            ),
            ModuleInput(
                name="max_selected_keywords",
                type="number",
                required=False,
                default=30,
                description="Maximum slots reserved for selected keywords"
            ),
            ModuleInput(
                name="max_generated_keywords",
                type="number",
                required=False,
                default=20,
                description="Maximum slots for generated keywords"
            ),
            ModuleInput(
                name="exclusion_categories",
                type="array",
                required=False,
                default=["setting", "object"],
                description="Categories to use for exclusion (others are protected)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="keyword_exclusion_list",
                type="string",
                description="Formatted list of keywords to exclude"
            ),
            ModuleOutput(
                name="keyword_stats",
                type="object",
                description="Statistics about keyword history"
            ),
            ModuleOutput(
                name="keyword_history",
                type="object",
                description="Full history data for later updates"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Load keyword history and generate exclusion list"""
        try:
            history_file = inputs['history_file']
            generated_expiry_days = self.get_input_value(inputs, 'generated_expiry_days')
            selected_expiry_days = self.get_input_value(inputs, 'selected_expiry_days')
            max_selected = self.get_input_value(inputs, 'max_selected_keywords')
            max_generated = self.get_input_value(inputs, 'max_generated_keywords')
            exclusion_categories = self.get_input_value(inputs, 'exclusion_categories')

            # Validate required config values
            if max_selected is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Missing config: max_selected_keywords. Check $config.keyword_history.max_selected_keywords in workflow."
                )
            if max_generated is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Missing config: max_generated_keywords. Check $config.keyword_history.max_generated_keywords in workflow."
                )
            if generated_expiry_days is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Missing config: generated_expiry_days. Check $config.keyword_history.generated_expiry_days in workflow."
                )
            if selected_expiry_days is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Missing config: selected_expiry_days. Check $config.keyword_history.selected_expiry_days in workflow."
                )

            # Default exclusion categories if not provided
            if exclusion_categories is None:
                exclusion_categories = ["setting", "object"]

            # Load or initialize history
            history_data = self._load_history(history_file, context)

            # Get non-expired keywords separated by source
            now = datetime.now()
            selected_keywords = []
            generated_keywords = []

            for keyword, data in history_data.get('keyword_usage', {}).items():
                expires_str = data.get('expires')
                if not expires_str:
                    continue

                expires = datetime.fromisoformat(expires_str)
                if expires < now:
                    # Expired, skip
                    continue

                # Check if keyword's category is in exclusion list
                keyword_category = data.get('category')
                if keyword_category and keyword_category not in exclusion_categories:
                    # Category is protected, skip from exclusion
                    continue

                entry = {
                    'keyword': keyword,
                    'total_weight': data.get('total_weight', 0),
                    'source': data.get('source', 'generated'),
                    'category': keyword_category
                }

                if data.get('source') == 'selected':
                    selected_keywords.append(entry)
                else:
                    generated_keywords.append(entry)

            # Sort by weight (descending)
            selected_keywords.sort(key=lambda x: x['total_weight'], reverse=True)
            generated_keywords.sort(key=lambda x: x['total_weight'], reverse=True)

            # Apply slot limits
            selected_keywords = selected_keywords[:max_selected]
            generated_keywords = generated_keywords[:max_generated]

            # Build exclusion list
            all_excluded = selected_keywords + generated_keywords
            exclusion_lines = [f"- {k['keyword']}" for k in all_excluded]
            exclusion_list = "\n".join(exclusion_lines) if exclusion_lines else ""

            # Calculate stats
            total_keywords = len(history_data.get('keyword_usage', {}))
            stats = {
                "total_keywords": total_keywords,
                "active_selected": len(selected_keywords),
                "active_generated": len(generated_keywords),
                "excluded_count": len(all_excluded)
            }

            context.logger.info(
                f"✓ Keyword history loaded: {total_keywords} total, "
                f"{len(selected_keywords)} selected + {len(generated_keywords)} generated = "
                f"{len(all_excluded)} excluded"
            )

            return {
                "keyword_exclusion_list": exclusion_list,
                "keyword_stats": stats,
                "keyword_history": history_data
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to load keyword history: {str(e)}",
                e
            )

    def _load_history(self, history_file: str, context) -> Dict[str, Any]:
        """Load history from JSON file or create new"""
        if not os.path.exists(history_file):
            context.logger.info(f"Keyword history file not found, creating new: {history_file}")
            os.makedirs(os.path.dirname(history_file), exist_ok=True)
            history_data = {"keyword_usage": {}}
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)
            return history_data

        with open(history_file, 'r', encoding='utf-8') as f:
            return json.load(f)


class SaveKeywordsFromAestheticsModule(Module):
    """
    Extract and save keywords from generated aesthetics.

    Accumulates keyword weights and sets expiry based on source type.

    Inputs:
        - history_file: Path to keyword history JSON file
        - aesthetics: List of generated aesthetic concepts (with keywords)
        - generated_expiry_days: Days until generated keywords expire (default: 5)

    Outputs:
        - saved_count: Number of unique keywords saved/updated
    """

    @property
    def module_id(self) -> str:
        return "history.save_keywords_from_aesthetics"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to keyword history JSON file"
            ),
            ModuleInput(
                name="aesthetics",
                type="array",
                required=True,
                description="List of generated aesthetic concepts with keywords"
            ),
            ModuleInput(
                name="generated_expiry_days",
                type="number",
                required=False,
                default=5,
                description="Days until generated keywords expire"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="saved_count",
                type="number",
                description="Number of unique keywords saved/updated"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Extract keywords from aesthetics and save to history"""
        try:
            history_file = inputs['history_file']
            aesthetics = inputs['aesthetics']
            expiry_days = self.get_input_value(inputs, 'generated_expiry_days')

            # Load current history from disk
            if os.path.exists(history_file):
                with open(history_file, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)
            else:
                history_data = {"keyword_usage": {}}

            now = datetime.now()
            expires = (now + timedelta(days=expiry_days)).isoformat()
            keywords_updated = set()

            # Extract keywords from all aesthetics and ideas
            for aesthetic in aesthetics:
                # Aesthetic-level keywords
                for kw_data in aesthetic.get('aesthetic_keywords', []):
                    keyword = kw_data.get('keyword', '').lower().strip()
                    weight = kw_data.get('weight', 50)
                    category = kw_data.get('category')
                    if keyword:
                        self._update_keyword(
                            history_data, keyword, weight, 'generated', now, expires, category
                        )
                        keywords_updated.add(keyword)

                # Idea-level keywords
                for idea in aesthetic.get('ideas', []):
                    for kw_data in idea.get('idea_keywords', []):
                        keyword = kw_data.get('keyword', '').lower().strip()
                        weight = kw_data.get('weight', 50)
                        category = kw_data.get('category')
                        if keyword:
                            self._update_keyword(
                                history_data, keyword, weight, 'generated', now, expires, category
                            )
                            keywords_updated.add(keyword)

            # Save updated history
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)

            context.logger.info(f"✓ Saved {len(keywords_updated)} keywords from aesthetics")

            return {"saved_count": len(keywords_updated)}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to save keywords: {str(e)}",
                e
            )

    def _update_keyword(
        self,
        history_data: Dict[str, Any],
        keyword: str,
        weight: int,
        source: str,
        now: datetime,
        expires: str,
        category: Optional[str] = None
    ):
        """Update a single keyword in history"""
        usage = history_data.setdefault('keyword_usage', {})

        if keyword in usage:
            # Accumulate weight
            usage[keyword]['total_weight'] = usage[keyword].get('total_weight', 0) + weight
            usage[keyword]['last_used'] = now.isoformat()
            # Only update expires if new expiry is later
            if expires > usage[keyword].get('expires', ''):
                usage[keyword]['expires'] = expires
            # Don't downgrade from selected to generated
            if usage[keyword].get('source') != 'selected':
                usage[keyword]['source'] = source
            # Update category if provided
            if category:
                usage[keyword]['category'] = category
        else:
            # New keyword
            usage[keyword] = {
                'total_weight': weight,
                'last_used': now.isoformat(),
                'expires': expires,
                'source': source
            }
            if category:
                usage[keyword]['category'] = category


class UpdateSelectedKeywordsModule(Module):
    """
    Update keywords from the selected aesthetic to have longer expiry.

    When user selects an aesthetic, its keywords get promoted to "selected"
    status with longer expiry time.

    Inputs:
        - history_file: Path to keyword history JSON file
        - aesthetic: Selected aesthetic concept (with keywords)
        - idea: Selected idea (with keywords)
        - selected_expiry_days: Days until selected keywords expire (default: 10)

    Outputs:
        - updated_count: Number of keywords updated to selected status
    """

    @property
    def module_id(self) -> str:
        return "history.update_selected_keywords"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to keyword history JSON file"
            ),
            ModuleInput(
                name="aesthetic",
                type="object",
                required=True,
                description="Selected aesthetic concept with keywords"
            ),
            ModuleInput(
                name="idea",
                type="object",
                required=True,
                description="Selected idea with keywords"
            ),
            ModuleInput(
                name="selected_expiry_days",
                type="number",
                required=False,
                default=10,
                description="Days until selected keywords expire"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="updated_count",
                type="number",
                description="Number of keywords updated to selected status"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Update selected aesthetic's keywords to have longer expiry"""
        try:
            history_file = inputs['history_file']
            aesthetic = inputs['aesthetic']
            idea = inputs['idea']
            expiry_days = self.get_input_value(inputs, 'selected_expiry_days')

            # Load current history from disk
            if os.path.exists(history_file):
                with open(history_file, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)
            else:
                history_data = {"keyword_usage": {}}

            now = datetime.now()
            expires = (now + timedelta(days=expiry_days)).isoformat()
            keywords_updated = set()

            usage = history_data.setdefault('keyword_usage', {})

            # Collect keywords from selected aesthetic
            keywords_to_update = []

            for kw_data in aesthetic.get('aesthetic_keywords', []):
                keyword = kw_data.get('keyword', '').lower().strip()
                category = kw_data.get('category')
                if keyword:
                    keywords_to_update.append({'keyword': keyword, 'category': category})

            for kw_data in idea.get('idea_keywords', []):
                keyword = kw_data.get('keyword', '').lower().strip()
                category = kw_data.get('category')
                if keyword:
                    keywords_to_update.append({'keyword': keyword, 'category': category})

            # Update each keyword to selected status
            for kw_entry in keywords_to_update:
                keyword = kw_entry['keyword']
                category = kw_entry['category']
                if keyword in usage:
                    usage[keyword]['source'] = 'selected'
                    usage[keyword]['last_used'] = now.isoformat()
                    usage[keyword]['expires'] = expires
                    if category:
                        usage[keyword]['category'] = category
                    keywords_updated.add(keyword)
                else:
                    # Keyword not in history (shouldn't happen, but handle gracefully)
                    entry = {
                        'total_weight': 50,  # Default weight
                        'last_used': now.isoformat(),
                        'expires': expires,
                        'source': 'selected'
                    }
                    if category:
                        entry['category'] = category
                    usage[keyword] = entry
                    keywords_updated.add(keyword)

            # Save updated history
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)

            context.logger.info(
                f"✓ Updated {len(keywords_updated)} keywords to 'selected' status "
                f"(expires in {expiry_days} days)"
            )

            return {"updated_count": len(keywords_updated)}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to update selected keywords: {str(e)}",
                e
            )
