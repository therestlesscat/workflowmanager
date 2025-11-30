"""
Aesthetic History Module - Track aesthetics with embedding-based similarity detection

Storage Structure:
- aesthetic_history.json: Metadata only (small, fast to load)
- aesthetic_embeddings.pkl: Binary embeddings (loaded only when needed)
"""

import os
import json
import pickle
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class LoadAestheticHistoryModule(ExecutableModule):
    """
    Load aesthetic history and generate exclusion list based on status and time window.

    Uses different exclusion windows based on status:
    - "selected" aesthetics: Longer exclusion (default 10 days)
    - "generated" aesthetics: Shorter exclusion (default 5 days)

    Inputs:
        - history_file: Path to history JSON file
        - selected_exclusion_days: Days to exclude selected aesthetics (default: 10)
        - generated_exclusion_days: Days to exclude generated aesthetics (default: 5)
        - max_exclusion_items: Maximum number of items to include in exclusion prompt (default: 20)

    Outputs:
        - recent_aesthetics: List of recent aesthetic entries
        - exclusion_prompt: Formatted text for prompt exclusion
        - history_stats: Statistics about history
        - all_history: Full history for similarity checking later
    """

    @property
    def module_id(self) -> str:
        return "history.load_aesthetic_history"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to aesthetic history JSON file"
            ),
            ModuleInput(
                name="selected_exclusion_days",
                type="number",
                required=False,
                default=10,
                description="Number of days to exclude selected aesthetics"
            ),
            ModuleInput(
                name="generated_exclusion_days",
                type="number",
                required=False,
                default=5,
                description="Number of days to exclude generated-only aesthetics"
            ),
            ModuleInput(
                name="max_exclusion_items",
                type="number",
                required=False,
                default=20,
                description="Maximum number of items in exclusion prompt"
            ),
            ModuleInput(
                name="exclusion_item_template",
                type="string",
                required=False,
                default="- {title}: {description}",
                description="Template for formatting each exclusion item (supports: title, description, emotional_summary)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="recent_aesthetics",
                type="array",
                description="Recent aesthetics within exclusion window"
            ),
            ModuleOutput(
                name="exclusion_list",
                type="string",
                description="Bullet list of prohibited aesthetic titles (just the list, header is in template)"
            ),
            ModuleOutput(
                name="history_stats",
                type="object",
                description="History statistics"
            ),
            ModuleOutput(
                name="all_history",
                type="object",
                description="Full history data for later similarity checking"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Load history and generate exclusion data"""
        try:
            history_file = inputs['history_file']
            selected_exclusion_days = self.get_input_value(inputs, 'selected_exclusion_days')
            generated_exclusion_days = self.get_input_value(inputs, 'generated_exclusion_days')
            max_exclusion_items = self.get_input_value(inputs, 'max_exclusion_items')
            exclusion_item_template = self.get_input_value(inputs, 'exclusion_item_template')

            # Load global config for aesthetic history (per-model settings)
            global_config = self._load_global_config(context)

            # Load or initialize history
            history_data = self._load_history(history_file, context, global_config)

            # Get recent aesthetics within windows
            recent_aesthetics = self._get_recent_aesthetics(
                history_data,
                selected_exclusion_days,
                generated_exclusion_days
            )

            # Limit to max items (most recent first)
            if len(recent_aesthetics) > max_exclusion_items:
                recent_aesthetics = recent_aesthetics[:max_exclusion_items]
                context.logger.info(
                    f"Limited exclusion list to {max_exclusion_items} most recent items"
                )

            # Format exclusion list using template
            exclusion_list = self._format_exclusion_list(
                recent_aesthetics,
                exclusion_item_template,
                context
            )

            # Calculate statistics
            total = len(history_data.get('aesthetics', []))
            selected_count = sum(1 for a in history_data.get('aesthetics', []) if a.get('status') == 'selected')
            generated_count = total - selected_count

            stats = {
                "total_aesthetics": total,
                "selected_count": selected_count,
                "generated_count": generated_count,
                "excluded_count": len(recent_aesthetics),
                "selected_exclusion_days": selected_exclusion_days,
                "generated_exclusion_days": generated_exclusion_days
            }

            context.logger.info(
                f"✓ History loaded: {total} total "
                f"({selected_count} selected, {generated_count} generated-only), "
                f"{stats['excluded_count']} excluded"
            )

            return {
                "recent_aesthetics": recent_aesthetics,
                "exclusion_list": exclusion_list,
                "history_stats": stats,
                "all_history": history_data
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to load aesthetic history: {str(e)}",
                e
            )

    def _load_global_config(self, context) -> Dict[str, Any]:
        """
        Load aesthetic history config from workflow config first, then fall back to global config.
        Selects appropriate config based on current AI model.
        """
        aesthetic_config = {}

        # First try to get config from workflow JSON (workflow.config.aesthetic_history)
        workflow = context.services.get('workflow', {})
        workflow_config = workflow.get('config', {})
        if workflow_config.get('aesthetic_history'):
            aesthetic_config = workflow_config['aesthetic_history']
            context.logger.debug("Using aesthetic history config from workflow JSON")
        else:
            # Fall back to global config.json
            config_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                'config.json'
            )

            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        global_config = json.load(f)
                    aesthetic_config = global_config.get('aesthetic_history', {})
                    if aesthetic_config:
                        context.logger.debug("Using aesthetic history config from global config.json")
                except Exception as e:
                    context.logger.warning(f"Failed to load global config: {e}")

        if not aesthetic_config:
            context.logger.warning("No 'aesthetic_history' config found, using defaults")
            return self._get_default_config()

        # Determine current AI model from services
        ai_config = context.services.get('ai_config', {})
        current_model = ai_config.get('model', 'default')

        # Get model-specific config, fall back to default
        model_config = aesthetic_config.get(current_model)
        if model_config:
            context.logger.info(f"Using aesthetic history config for model: {current_model}")
            return model_config
        else:
            default_config = aesthetic_config.get('default')
            if default_config:
                context.logger.info(f"No config for model '{current_model}', using default config")
                return default_config
            else:
                context.logger.warning("No 'default' config found, using hardcoded defaults")
                return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get hardcoded default config as fallback"""
        return {
            "selected_exclusion_days": 10,
            "generated_exclusion_days": 5,
            "max_entries": 100,
            "similarity_threshold_title": 0.85,
            "similarity_threshold_description": 0.6,
            "similarity_threshold_emotion": 0.6
        }

    def _load_history(self, history_file: str, context, global_config: Dict[str, Any]) -> Dict[str, Any]:
        """Load history from JSON file or create new"""
        if not os.path.exists(history_file):
            context.logger.info(f"History file not found, creating new: {history_file}")
            os.makedirs(os.path.dirname(history_file), exist_ok=True)
            history_data = {
                "aesthetics": [],
                "config": global_config  # Use global config from modular/config.json
            }
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)
            return history_data

        with open(history_file, 'r', encoding='utf-8') as f:
            history_data = json.load(f)

        # Override config from file with global config
        history_data['config'] = global_config
        context.logger.debug("Overrode history file config with global config from modular/config.json")

        return history_data

    def _get_recent_aesthetics(
        self,
        history_data: Dict[str, Any],
        selected_days: int,
        generated_days: int
    ) -> List[Dict[str, Any]]:
        """Get aesthetics within exclusion windows based on status"""
        now = datetime.now()
        selected_cutoff = now - timedelta(days=selected_days)
        generated_cutoff = now - timedelta(days=generated_days)

        recent = []

        for aesthetic in history_data.get('aesthetics', []):
            status = aesthetic.get('status', 'generated')

            # Determine which timestamp to use
            if status == 'selected':
                timestamp_str = aesthetic.get('selected_at') or aesthetic.get('generated_at')
                cutoff = selected_cutoff
            else:
                timestamp_str = aesthetic.get('generated_at')
                cutoff = generated_cutoff

            if not timestamp_str:
                continue

            # Parse ISO format datetime
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))

            if timestamp >= cutoff:
                recent.append(aesthetic)

        # Sort by most recent first (selected_at or generated_at)
        def get_sort_key(a):
            if a.get('status') == 'selected' and a.get('selected_at'):
                return datetime.fromisoformat(a['selected_at'].replace('Z', '+00:00'))
            return datetime.fromisoformat(a.get('generated_at', '1970-01-01').replace('Z', '+00:00'))

        recent.sort(key=get_sort_key, reverse=True)

        return recent

    def _format_exclusion_list(
        self,
        aesthetics: List[Dict[str, Any]],
        item_template: str,
        context
    ) -> str:
        """
        Format aesthetics into a list using customizable template.
        Returns empty string if no aesthetics.

        Template can use: {title}, {description}, {emotional_summary}
        Example: "- {title}: {description}"

        Note: Header text ("⚠️ CRITICAL REPEATING AESTHETIC IDENTIFIER" etc.)
        is in the template file, giving user easy control over wording.
        """
        if not aesthetics:
            return ""

        lines = []
        for aesthetic in aesthetics:
            try:
                # Prepare template variables
                template_vars = {
                    'title': aesthetic.get('title', 'Untitled'),
                    'description': aesthetic.get('description', ''),
                    'emotional_summary': aesthetic.get('emotional_summary', '')
                }

                # Format line using template
                line = item_template.format(**template_vars)
                lines.append(line)
            except KeyError as e:
                context.logger.warning(
                    f"Invalid template variable {e} in exclusion_item_template. "
                    f"Available: title, description, emotional_summary"
                )
                # Fallback to simple format
                lines.append(f"- {aesthetic.get('title', 'Untitled')}")
            except Exception as e:
                context.logger.warning(f"Failed to format exclusion item: {e}")
                lines.append(f"- {aesthetic.get('title', 'Untitled')}")

        return "\n".join(lines)


class SaveGeneratedAestheticsModule(ExecutableModule):
    """
    Save all generated aesthetics to history with embeddings (batch processing).

    This module saves ALL aesthetics generated by the AI before user selection.
    Uses batch embedding API to generate embeddings for all aesthetics in one call.

    Inputs:
        - history_file: Path to history JSON file
        - aesthetics: List of all generated aesthetic concepts
        - all_history: Full history data (from load module)
        - similarity_threshold: Similarity threshold for detecting duplicates (default: 0.85)
        - api_key: OpenAI API key for embeddings

    Outputs:
        - saved_count: Number of aesthetics saved
        - duplicate_count: Number of similar aesthetics detected
        - duplicate_info: List of similar aesthetics found
    """

    @property
    def module_id(self) -> str:
        return "history.save_generated_aesthetics"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to aesthetic history JSON file"
            ),
            ModuleInput(
                name="aesthetics",
                type="array",
                required=True,
                description="List of all generated aesthetic concepts"
            ),
            ModuleInput(
                name="all_history",
                type="object",
                required=True,
                description="Full history data from load module (includes config with thresholds)"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="OpenAI API key for embeddings (uses OPENAI_API_KEY env if not provided)"
            ),
            ModuleInput(
                name="title_field",
                type="string",
                required=False,
                default="aesthetic_title",
                description="Field name for item title in the data structure"
            ),
            ModuleInput(
                name="description_field",
                type="string",
                required=False,
                default="aesthetic_description",
                description="Field name for item description in the data structure"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="saved_count",
                type="number",
                description="Number of aesthetics saved to history"
            ),
            ModuleOutput(
                name="duplicate_count",
                type="number",
                description="Number of similar aesthetics detected"
            ),
            ModuleOutput(
                name="duplicate_info",
                type="array",
                description="List of detected duplicates"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Save all generated aesthetics to history with batch embeddings"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ModuleExecutionError(
                self.module_id,
                "openai library not installed. Install with: pip install openai",
                None
            )

        try:
            history_file = inputs['history_file']
            aesthetics = inputs['aesthetics']
            passed_history = inputs['all_history']  # Renamed - we'll reload from disk instead
            api_key = self.get_input_value(inputs, 'api_key')
            title_field = self.get_input_value(inputs, 'title_field') or 'aesthetic_title'
            description_field = self.get_input_value(inputs, 'description_field') or 'aesthetic_description'

            # Initialize OpenAI client
            if not api_key:
                api_key = os.getenv('OPENAI_API_KEY')

            if not api_key:
                raise ModuleExecutionError(
                    self.module_id,
                    "No OpenAI API key provided (set OPENAI_API_KEY env or pass api_key input)",
                    None
                )

            client = OpenAI(api_key=api_key)

            # IMPORTANT: Reload history from disk to get latest state
            # Don't use passed_history as it may be stale from previous retry attempts
            with open(history_file, 'r', encoding='utf-8') as f:
                all_history = json.load(f)

            context.logger.debug(f"Reloaded history from disk: {len(all_history.get('aesthetics', []))} aesthetics")

            # Generate embeddings for all aesthetics and ideas in batch
            # Returns: [(aesthetic_emb, [idea1_emb, idea2_emb, idea3_emb]), ...]
            embedding_data = self._get_embeddings_batch(
                client, aesthetics, title_field, description_field, context
            )

            # Load existing embeddings
            embeddings_file = history_file.replace('.json', '_embeddings.pkl')
            existing_embeddings = self._load_embeddings(embeddings_file, context)

            # Check for duplicates and save
            duplicate_info = []
            now = datetime.now().isoformat()

            for i, aesthetic in enumerate(aesthetics):
                aesthetic_id = str(uuid.uuid4())
                emb_data = embedding_data[i]

                # Check similarity with existing history using cascading check
                match = self._find_similar_aesthetic(
                    emb_data,
                    all_history.get('aesthetics', []),
                    existing_embeddings,
                    all_history.get('config', {}),
                    context
                )

                if match['found']:
                    duplicate_info.append({
                        'new_title': aesthetic.get(title_field, 'Untitled'),
                        'similar_to': match['title'],
                        'similarity_title': match.get('similarity_title', 0),
                        'similarity_description': match.get('similarity_description', 0),
                        'similarity_emotion': match.get('similarity_emotion', 0),
                        'status': match['status']
                    })
                    context.logger.debug(
                        f"Similar aesthetic detected: '{aesthetic.get(title_field)}' "
                        f"→ '{match['title']}' (T:{match.get('similarity_title', 0):.2f} "
                        f"D:{match.get('similarity_description', 0):.2f} "
                        f"E:{match.get('similarity_emotion', 0):.2f})"
                    )

                    # PENALTY: Reset the original aesthetic's timestamp to NOW
                    # This keeps it in the exclusion list longer since AI ignored the prohibition
                    original_index = match.get('index', -1)
                    if original_index >= 0 and original_index < len(all_history['aesthetics']):
                        all_history['aesthetics'][original_index]['generated_at'] = now
                        context.logger.info(
                            f"⚠️ Penalty applied: '{match['title']}' timestamp reset to now "
                            f"(AI ignored prohibition)"
                        )

                # Save metadata to JSON (no embeddings)
                # Map from source field names to standard history keys
                new_entry = {
                    "id": aesthetic_id,
                    "title": aesthetic.get(title_field, 'Untitled'),
                    "description": aesthetic.get(description_field, ''),
                    "emotional_summary": aesthetic.get('aesthetic_emotional_summary', aesthetic.get('emotional_summary', '')),
                    "ideas": aesthetic.get('ideas', []),
                    "status": "generated",
                    "generated_at": now,
                    "selected_at": None
                }

                all_history['aesthetics'].append(new_entry)

                # Save embeddings to separate file (new structure)
                existing_embeddings[aesthetic_id] = {
                    "title": emb_data['title'],
                    "description": emb_data['description'],
                    "emotion": emb_data['emotion'],
                    "ideas": emb_data['ideas']
                }

            # Cleanup old entries if needed
            max_entries = all_history.get('config', {}).get('max_entries', 100)
            if len(all_history['aesthetics']) > max_entries:
                all_history['aesthetics'].sort(
                    key=lambda x: datetime.fromisoformat(x.get('generated_at', '1970-01-01').replace('Z', '+00:00'))
                )
                removed_count = len(all_history['aesthetics']) - max_entries
                removed_aesthetics = all_history['aesthetics'][:-max_entries]
                all_history['aesthetics'] = all_history['aesthetics'][-max_entries:]

                # Remove embeddings for deleted aesthetics
                for removed in removed_aesthetics:
                    existing_embeddings.pop(removed['id'], None)

                context.logger.info(f"Cleaned up {removed_count} old entries (kept last {max_entries})")

            # Save updated history (metadata only)
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(all_history, f, indent=2, ensure_ascii=False)

            # Save embeddings (binary)
            self._save_embeddings(embeddings_file, existing_embeddings, context)

            context.logger.info(
                f"✓ Saved {len(aesthetics)} aesthetics to history "
                f"({len(embedding_data)} aesthetics × 4 embeddings = {len(embedding_data) * 4} total embeddings in 1 API call)"
            )
            if duplicate_info:
                context.logger.info(f"  ⚠ {len(duplicate_info)} similar to existing")

            return {
                "saved_count": len(aesthetics),
                "duplicate_count": len(duplicate_info),
                "duplicate_info": duplicate_info
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to save generated aesthetics: {str(e)}",
                e
            )

    def _get_embeddings_batch(
        self,
        client: Any,
        aesthetics: List[Dict[str, Any]],
        title_field: str,
        description_field: str,
        context
    ) -> List[Dict[str, Any]]:
        """
        Generate embeddings for all aesthetics and ideas in one batch API call.

        Returns:
            List of dicts: [{
                'title': embedding,
                'description': embedding,
                'emotion': embedding,
                'ideas': [idea1_emb, idea2_emb, idea3_emb]
            }, ...]
        """
        # Derive emotional summary field name from title field
        # aesthetic_title -> aesthetic_emotional_summary
        emotion_field = title_field.replace('_title', '_emotional_summary')

        # Build text representations for all aesthetics and ideas
        texts = []
        text_indices = []  # Track which texts belong to which aesthetic

        for i, aesthetic in enumerate(aesthetics):
            # 1. Title embedding (separate)
            if title_field in aesthetic:
                texts.append(aesthetic[title_field])
                text_indices.append(('title', i, 0))

            # 2. Description embedding (separate)
            if description_field in aesthetic:
                texts.append(aesthetic[description_field])
                text_indices.append(('description', i, 0))

            # 3. Emotional summary embedding (separate)
            if emotion_field in aesthetic:
                texts.append(aesthetic[emotion_field])
                text_indices.append(('emotion', i, 0))

            # 4. Idea-level embeddings (one per idea)
            ideas = aesthetic.get('ideas', [])
            for j, idea in enumerate(ideas):
                idea_parts = []
                if 'title' in idea:
                    idea_parts.append(f"Title: {idea['title']}")
                if 'visual_description' in idea:
                    idea_parts.append(f"Visual: {idea['visual_description']}")
                if 'emotional_summary' in idea:
                    idea_parts.append(f"Emotion: {idea['emotional_summary']}")
                if 'camera_framing' in idea:
                    idea_parts.append(f"Framing: {idea['camera_framing']}")
                if 'lighting_palette' in idea:
                    idea_parts.append(f"Lighting: {idea['lighting_palette']}")

                texts.append(" | ".join(idea_parts))
                text_indices.append(('idea', i, j))

        context.logger.debug(
            f"Generating embeddings for {len(aesthetics)} aesthetics "
            f"(3 aesthetic fields + 3 ideas per aesthetic) "
            f"= {len(texts)} total in batch..."
        )

        # Single batch API call for ALL embeddings
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=texts
        )

        embeddings = [item.embedding for item in response.data]
        context.logger.info(
            f"✓ Generated {len(embeddings)} embeddings in 1 API call "
            f"({len(aesthetics)} aesthetics × 6 embeddings each)"
        )

        # Reorganize embeddings by aesthetic
        result = []
        for i in range(len(aesthetics)):
            aesthetic_data = {
                'title': None,
                'description': None,
                'emotion': None,
                'ideas': []
            }

            for idx, (emb_type, aesthetic_idx, idea_idx) in enumerate(text_indices):
                if aesthetic_idx != i:
                    continue

                if emb_type == 'title':
                    aesthetic_data['title'] = embeddings[idx]
                elif emb_type == 'description':
                    aesthetic_data['description'] = embeddings[idx]
                elif emb_type == 'emotion':
                    aesthetic_data['emotion'] = embeddings[idx]
                else:  # idea
                    aesthetic_data['ideas'].append(embeddings[idx])

            result.append(aesthetic_data)

        return result

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        import math

        dot_product = sum(x * y for x, y in zip(a, b))
        magnitude_a = math.sqrt(sum(x * x for x in a))
        magnitude_b = math.sqrt(sum(y * y for y in b))

        if magnitude_a == 0 or magnitude_b == 0:
            return 0.0

        return dot_product / (magnitude_a * magnitude_b)

    def _find_similar_aesthetic(
        self,
        new_emb_data: Dict[str, Any],
        history_aesthetics: List[Dict[str, Any]],
        existing_embeddings: Dict[str, Any],
        config: Dict[str, Any],
        context
    ) -> Dict[str, Any]:
        """
        Find similar aesthetic using cascading similarity checks.

        Cascading logic:
        1. Check title similarity (threshold from config, default 0.85)
        2. If title passes, check description similarity (threshold from config, default 0.6)
        3. If description passes, check emotion similarity (threshold from config, default 0.6)
        4. Only flag as duplicate if ALL THREE pass
        """
        # Get thresholds from config
        threshold_title = config.get('similarity_threshold_title', 0.85)
        threshold_description = config.get('similarity_threshold_description', 0.6)
        threshold_emotion = config.get('similarity_threshold_emotion', 0.6)

        best_match = {
            'found': False,
            'similarity_title': 0.0,
            'similarity_description': 0.0,
            'similarity_emotion': 0.0,
            'index': -1,
            'title': '',
            'status': ''
        }

        for i, aesthetic in enumerate(history_aesthetics):
            aesthetic_id = aesthetic.get('id')
            if not aesthetic_id or aesthetic_id not in existing_embeddings:
                continue

            stored_emb = existing_embeddings[aesthetic_id]

            # Cascading check: Step 1 - Title
            if not stored_emb.get('title') or not new_emb_data.get('title'):
                continue

            title_sim = self._cosine_similarity(new_emb_data['title'], stored_emb['title'])

            if title_sim < threshold_title:
                # Title doesn't match, skip this aesthetic
                continue

            # Step 2 - Description (only if title passed)
            if not stored_emb.get('description') or not new_emb_data.get('description'):
                continue

            desc_sim = self._cosine_similarity(new_emb_data['description'], stored_emb['description'])

            if desc_sim < threshold_description:
                # Description doesn't match, skip this aesthetic
                continue

            # Step 3 - Emotion (only if title AND description passed)
            if not stored_emb.get('emotion') or not new_emb_data.get('emotion'):
                continue

            emotion_sim = self._cosine_similarity(new_emb_data['emotion'], stored_emb['emotion'])

            if emotion_sim < threshold_emotion:
                # Emotion doesn't match, skip this aesthetic
                continue

            # All three checks passed! This is a duplicate
            # Check if this is a better match than previous best
            combined_score = (title_sim + desc_sim + emotion_sim) / 3
            best_combined = (best_match['similarity_title'] +
                           best_match['similarity_description'] +
                           best_match['similarity_emotion']) / 3

            if combined_score > best_combined:
                best_match = {
                    'found': True,
                    'similarity_title': title_sim,
                    'similarity_description': desc_sim,
                    'similarity_emotion': emotion_sim,
                    'index': i,
                    'title': aesthetic.get('title', 'Untitled'),
                    'status': aesthetic.get('status', 'generated')
                }

        return best_match

    def _load_embeddings(self, embeddings_file: str, context) -> Dict[str, Any]:
        """Load embeddings from pickle file"""
        if not os.path.exists(embeddings_file):
            context.logger.debug(f"Embeddings file not found, starting fresh: {embeddings_file}")
            return {}

        try:
            with open(embeddings_file, 'rb') as f:
                embeddings = pickle.load(f)
            context.logger.debug(f"Loaded {len(embeddings)} aesthetic embeddings from {embeddings_file}")
            return embeddings
        except Exception as e:
            context.logger.warning(f"Failed to load embeddings file: {e}. Starting fresh.")
            return {}

    def _save_embeddings(self, embeddings_file: str, embeddings: Dict[str, Any], context):
        """Save embeddings to pickle file"""
        os.makedirs(os.path.dirname(embeddings_file), exist_ok=True)
        with open(embeddings_file, 'wb') as f:
            pickle.dump(embeddings, f, protocol=pickle.HIGHEST_PROTOCOL)

        # Get file size for logging
        size_kb = os.path.getsize(embeddings_file) / 1024
        context.logger.info(f"✓ Saved {len(embeddings)} aesthetic embeddings ({size_kb:.1f} KB)")


class UpdateSelectedAestheticModule(ExecutableModule):
    """
    Update the selected aesthetic's status in history.

    This module updates a single aesthetic from "generated" to "selected"
    and adds the selected_at timestamp.

    Inputs:
        - history_file: Path to history JSON file
        - aesthetic: Selected aesthetic concept
        - idea: Selected idea from the aesthetic
        - all_history: Full history data (from load module)

    Outputs:
        - updated: Boolean indicating if update was successful
        - aesthetic_index: Index of updated aesthetic in history
    """

    @property
    def module_id(self) -> str:
        return "history.update_selected_aesthetic"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="history_file",
                type="string",
                required=True,
                description="Path to aesthetic history JSON file"
            ),
            ModuleInput(
                name="aesthetic",
                type="object",
                required=True,
                description="Selected aesthetic concept"
            ),
            ModuleInput(
                name="idea",
                type="object",
                required=True,
                description="Selected idea from aesthetic"
            ),
            ModuleInput(
                name="all_history",
                type="object",
                required=True,
                description="Full history data from load module"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="updated",
                type="boolean",
                description="True if aesthetic was found and updated"
            ),
            ModuleOutput(
                name="aesthetic_index",
                type="number",
                description="Index of updated aesthetic in history"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Update selected aesthetic status in history"""
        try:
            history_file = inputs['history_file']
            aesthetic = inputs['aesthetic']
            idea = inputs['idea']
            # Note: all_history from state may be stale (from before save operation)
            # So we reload from disk to get the latest state

            # Reload history from disk to get the current state
            with open(history_file, 'r', encoding='utf-8') as f:
                all_history = json.load(f)
            context.logger.debug(f"Reloaded history from disk: {len(all_history.get('aesthetics', []))} aesthetics")

            # Find the aesthetic in history by title
            aesthetic_title = aesthetic.get('aesthetic_title', '')
            idea_title = idea.get('title', '')

            found_index = -1
            for i, hist_aesthetic in enumerate(all_history['aesthetics']):
                if hist_aesthetic.get('title') == aesthetic_title:
                    # Check if one of the ideas matches
                    for hist_idea in hist_aesthetic.get('ideas', []):
                        if hist_idea.get('title') == idea_title:
                            found_index = i
                            break
                    if found_index >= 0:
                        break

            if found_index >= 0:
                # Update status and add selected timestamp
                all_history['aesthetics'][found_index]['status'] = 'selected'
                all_history['aesthetics'][found_index]['selected_at'] = datetime.now().isoformat()
                all_history['aesthetics'][found_index]['selected_idea_title'] = idea_title

                # Save updated history
                with open(history_file, 'w', encoding='utf-8') as f:
                    json.dump(all_history, f, indent=2, ensure_ascii=False)

                context.logger.info(
                    f"✓ Updated aesthetic '{aesthetic_title}' to status: selected"
                )

                return {
                    "updated": True,
                    "aesthetic_index": found_index
                }
            else:
                context.logger.warning(
                    f"Aesthetic '{aesthetic_title}' not found in history for update"
                )
                return {
                    "updated": False,
                    "aesthetic_index": -1
                }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to update selected aesthetic: {str(e)}",
                e
            )


class EnrichAestheticsWithDuplicateInfo(ExecutableModule):
    """
    Enrich aesthetics with duplicate detection metadata for display.

    Takes the full response data and duplicate_info from save operation,
    and adds duplicate metadata to each aesthetic that was flagged.

    This allows the display layer to show duplicate warnings without
    hardcoding any logic.

    Inputs:
        - response_data: Full response object containing aesthetic_concepts array
        - duplicate_info: List of duplicate detection results
        - warning_template: Template for duplicate warning message (optional)

    Outputs:
        - enriched_response: Response object with enriched aesthetics
    """

    @property
    def module_id(self) -> str:
        return "history.enrich_aesthetics_with_duplicate_info"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="response_data",
                type="object",
                required=True,
                description="Full response object containing aesthetic_concepts array"
            ),
            ModuleInput(
                name="duplicate_info",
                type="array",
                required=True,
                description="List of duplicate detection results from save operation"
            ),
            ModuleInput(
                name="warning_template",
                type="string",
                required=False,
                default="⚠️⚠️⚠️ Similar to: {duplicate_of} (Title: {similarity_title:.0%}, Desc: {similarity_description:.0%}, Emotion: {similarity_emotion:.0%})",
                description="Template string for duplicate warning message"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="enriched_response",
                type="object",
                description="Response object with aesthetics enriched with duplicate metadata"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Enrich aesthetics with duplicate information"""
        try:
            response_data = inputs['response_data']
            duplicate_info = inputs['duplicate_info']
            warning_template = self.get_input_value(inputs, 'warning_template')

            # Make a copy of the response to avoid modifying the original
            enriched_response = dict(response_data)
            aesthetics = enriched_response.get('aesthetic_concepts', [])

            # Create a mapping of aesthetic titles to duplicate info
            duplicate_map = {}
            for dup in duplicate_info:
                new_title = dup.get('new_title')
                duplicate_map[new_title] = {
                    'similar_to': dup.get('similar_to'),
                    'similarity_title': dup.get('similarity_title', 0),
                    'similarity_description': dup.get('similarity_description', 0),
                    'similarity_emotion': dup.get('similarity_emotion', 0),
                    'status': dup.get('status')
                }

            # Enrich each aesthetic with duplicate metadata (in-place modification)
            enriched_count = 0
            for aesthetic in aesthetics:
                title = aesthetic.get('aesthetic_title', '')

                if title in duplicate_map:
                    dup_data = duplicate_map[title]

                    # Add duplicate metadata
                    aesthetic['duplicate_detected'] = True
                    aesthetic['duplicate_of'] = dup_data['similar_to']
                    aesthetic['similarity_scores'] = {
                        'title': dup_data['similarity_title'],
                        'description': dup_data['similarity_description'],
                        'emotion': dup_data['similarity_emotion']
                    }

                    # Generate warning message from template
                    try:
                        warning = warning_template.format(
                            duplicate_of=dup_data['similar_to'],
                            similarity_title=dup_data['similarity_title'],
                            similarity_description=dup_data['similarity_description'],
                            similarity_emotion=dup_data['similarity_emotion']
                        )
                        aesthetic['duplicate_warning'] = warning
                    except Exception as e:
                        context.logger.warning(f"Failed to format warning template: {e}")
                        aesthetic['duplicate_warning'] = f"⚠️⚠️⚠️ Similar to: {dup_data['similar_to']}"

                    enriched_count += 1
                    context.logger.debug(
                        f"Enriched '{title}' with duplicate info → '{dup_data['similar_to']}'"
                    )

            # Update the response with enriched aesthetics
            enriched_response['aesthetic_concepts'] = aesthetics

            context.logger.info(
                f"✓ Enriched {len(aesthetics)} aesthetics "
                f"({enriched_count} with duplicate warnings)"
            )

            return {
                "enriched_response": enriched_response
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to enrich aesthetics: {str(e)}",
                e
            )
