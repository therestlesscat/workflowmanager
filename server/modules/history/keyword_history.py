"""
Keyword History Module - Track aesthetic keywords for duplicate prevention

Uses MongoDB database storage (keyed by workflow_template_name for stable identity).
Single module with mode parameter for load/save operations.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class KeywordHistoryModule(ExecutableModule):
    """
    Unified keyword history module with multiple modes.

    Modes:
        - load: Load keyword history and generate exclusion list
        - save_generated: Save keywords from generated aesthetics
        - save_selected: Update keywords from selected aesthetic to 'selected' status

    Uses database storage via StateProxy (keyed by workflow_template_id, step_id, module_name).
    """

    @property
    def module_id(self) -> str:
        return "history.keyword_history"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="mode",
                type="string",
                required=True,
                description="Operation mode: 'load', 'save_generated', or 'save_selected'"
            ),
            # Load mode inputs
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
            ),
            ModuleInput(
                name="source_module_name",
                type="string",
                required=False,
                description="Module name that saved the keywords (for load mode). If not provided, uses current module name."
            ),
            ModuleInput(
                name="source_step_id",
                type="string",
                required=False,
                description="Step ID where keywords were saved (for load mode). If not provided, uses current step ID."
            ),
            # Save selected mode - target location (where keywords were originally saved)
            ModuleInput(
                name="target_module_name",
                type="string",
                required=False,
                description="Module name where keywords were originally saved (for save_selected mode). Required to update correct records."
            ),
            ModuleInput(
                name="target_step_id",
                type="string",
                required=False,
                description="Step ID where keywords were originally saved (for save_selected mode). If not provided, uses current step ID."
            ),
            # Save mode inputs
            ModuleInput(
                name="aesthetics",
                type="array",
                required=False,
                description="List of generated aesthetic concepts with keywords (for save_generated mode)"
            ),
            ModuleInput(
                name="aesthetic",
                type="object",
                required=False,
                description="Selected aesthetic concept with keywords (for save_selected mode)"
            ),
            ModuleInput(
                name="idea",
                type="object",
                required=False,
                description="Selected idea with keywords (for save_selected mode)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            # Load mode outputs
            ModuleOutput(
                name="keyword_exclusion_list",
                type="string",
                description="Formatted list of keywords to exclude (load mode)"
            ),
            ModuleOutput(
                name="keyword_stats",
                type="object",
                description="Statistics about keyword history (load mode)"
            ),
            ModuleOutput(
                name="keyword_history",
                type="object",
                description="Full history data for later updates (load mode)"
            ),
            # Save mode outputs
            ModuleOutput(
                name="saved_count",
                type="number",
                description="Number of unique keywords saved/updated (save modes)"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute based on mode"""
        mode = inputs.get('mode')
        if not mode:
            raise ModuleExecutionError(self.module_id, "Missing required input: mode")

        if mode == 'load':
            return self._execute_load(inputs, context)
        elif mode == 'save_generated':
            return self._execute_save_generated(inputs, context)
        elif mode == 'save_selected':
            return self._execute_save_selected(inputs, context)
        else:
            raise ModuleExecutionError(
                self.module_id,
                f"Invalid mode: {mode}. Must be 'load', 'save_generated', or 'save_selected'"
            )

    def _execute_load(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Load keyword history and generate exclusion list"""
        try:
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

            # Load history from database
            db = getattr(context, 'db', None)
            workflow_template_name = getattr(context, 'workflow_template_name', None)
            user_id = getattr(context, 'user_id', None)
            # Use source_step_id if provided, otherwise use current step ID
            source_step_id = inputs.get('source_step_id')
            step_id = source_step_id or getattr(context, 'step_id', None)
            # Use source_module_name if provided, otherwise use current module name
            source_module_name = inputs.get('source_module_name')
            module_name = source_module_name or getattr(context, 'current_module_name', None)

            if not db:
                raise ModuleExecutionError(self.module_id, "context.db is required for keyword history")
            if not workflow_template_name:
                raise ModuleExecutionError(self.module_id, "context.workflow_template_name is required for keyword history")
            if not user_id:
                raise ModuleExecutionError(self.module_id, "context.user_id is required for keyword history")

            history_data = db.get_keyword_history(workflow_template_name, step_id, module_name, user_id)
            context.logger.debug(f"Loaded keyword history from database (step: {step_id}, module: {module_name})")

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

            # Build exclusion list (as array of keywords)
            all_excluded = selected_keywords + generated_keywords
            exclusion_list = [k['keyword'] for k in all_excluded]

            # Calculate stats
            total_keywords = len(history_data.get('keyword_usage', {}))
            stats = {
                "total_keywords": total_keywords,
                "active_selected": len(selected_keywords),
                "active_generated": len(generated_keywords),
                "excluded_count": len(all_excluded)
            }

            context.logger.info(
                f"Keyword history loaded: {total_keywords} total, "
                f"{len(selected_keywords)} selected + {len(generated_keywords)} generated = "
                f"{len(all_excluded)} excluded"
            )

            return {
                "keyword_exclusion_list": exclusion_list,
                "keyword_stats": stats,
                "keyword_history": history_data,
                "saved_count": 0
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to load keyword history: {str(e)}",
                e
            )

    def _execute_save_generated(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Extract keywords from aesthetics and save to history"""
        try:
            aesthetics = inputs.get('aesthetics', [])
            expiry_days = self.get_input_value(inputs, 'generated_expiry_days')

            if not aesthetics:
                context.logger.debug("No aesthetics provided, skipping keyword save")
                return {"saved_count": 0, "keyword_exclusion_list": [], "keyword_stats": {}, "keyword_history": {}}

            # Get database access
            db = getattr(context, 'db', None)
            workflow_template_name = getattr(context, 'workflow_template_name', None)
            user_id = getattr(context, 'user_id', None)
            step_id = getattr(context, 'step_id', None)
            module_name = getattr(context, 'current_module_name', self.module_id)

            if not db:
                raise ModuleExecutionError(self.module_id, "context.db is required for keyword history")
            if not workflow_template_name:
                raise ModuleExecutionError(self.module_id, "context.workflow_template_name is required for keyword history")
            if not user_id:
                raise ModuleExecutionError(self.module_id, "context.user_id is required for keyword history")

            now = datetime.now()
            expires = now + timedelta(days=expiry_days)
            keywords_updated = set()

            # Extract keywords from all aesthetics and ideas
            for aesthetic in aesthetics:
                # Aesthetic-level keywords
                for kw_data in aesthetic.get('aesthetic_keywords', []):
                    keyword = kw_data.get('keyword', '').lower().strip()
                    weight = kw_data.get('weight', 50)
                    category = kw_data.get('category')
                    if keyword:
                        db.update_keyword(workflow_template_name, step_id, module_name, keyword, weight, 'generated', now, expires, category, user_id)
                        keywords_updated.add(keyword)

                # Idea-level keywords
                for idea in aesthetic.get('ideas', []):
                    for kw_data in idea.get('idea_keywords', []):
                        keyword = kw_data.get('keyword', '').lower().strip()
                        weight = kw_data.get('weight', 50)
                        category = kw_data.get('category')
                        if keyword:
                            db.update_keyword(workflow_template_name, step_id, module_name, keyword, weight, 'generated', now, expires, category, user_id)
                            keywords_updated.add(keyword)

            context.logger.info(f"Saved {len(keywords_updated)} keywords from aesthetics")

            return {"saved_count": len(keywords_updated), "keyword_exclusion_list": [], "keyword_stats": {}, "keyword_history": {}}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to save keywords: {str(e)}",
                e
            )

    def _execute_save_selected(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Update selected aesthetic's keywords to have longer expiry"""
        try:
            aesthetic = inputs.get('aesthetic')
            idea = inputs.get('idea')
            expiry_days = self.get_input_value(inputs, 'selected_expiry_days')

            # Skip if no aesthetic/idea selected (e.g., retry was requested)
            if not aesthetic or not idea:
                context.logger.debug("No aesthetic/idea selected, skipping keyword update")
                return {"saved_count": 0, "keyword_exclusion_list": [], "keyword_stats": {}, "keyword_history": {}}

            # Get database access
            db = getattr(context, 'db', None)
            workflow_template_name = getattr(context, 'workflow_template_name', None)
            user_id = getattr(context, 'user_id', None)

            # Use target_step_id/target_module_name to update keywords where they were originally saved
            # This is critical - keywords are saved by save_generated with one module_name,
            # but we need to UPDATE those same records, not create new ones
            target_step_id = inputs.get('target_step_id')
            step_id = target_step_id or getattr(context, 'step_id', None)

            target_module_name = inputs.get('target_module_name')
            module_name = target_module_name or getattr(context, 'current_module_name', self.module_id)

            if not db:
                raise ModuleExecutionError(self.module_id, "context.db is required for keyword history")
            if not workflow_template_name:
                raise ModuleExecutionError(self.module_id, "context.workflow_template_name is required for keyword history")
            if not user_id:
                raise ModuleExecutionError(self.module_id, "context.user_id is required for keyword history")

            now = datetime.now()
            expires = now + timedelta(days=expiry_days)
            keywords_updated = set()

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

            # Update each keyword to selected status via database
            for kw_entry in keywords_to_update:
                keyword = kw_entry['keyword']
                category = kw_entry['category']
                db.update_keyword_to_selected(workflow_template_name, step_id, module_name, keyword, now, expires, category, user_id)
                keywords_updated.add(keyword)

            context.logger.info(
                f"Updated {len(keywords_updated)} keywords to 'selected' status "
                f"(expires in {expiry_days} days)"
            )

            return {"saved_count": len(keywords_updated), "keyword_exclusion_list": [], "keyword_stats": {}, "keyword_history": {}}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to update selected keywords: {str(e)}",
                e
            )
