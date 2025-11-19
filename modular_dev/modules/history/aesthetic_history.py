"""
Aesthetic History Module - Track aesthetics with embedding-based similarity detection
"""

import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class LoadAestheticHistoryModule(Module):
    """
    Load aesthetic history and generate exclusion list based on time window.

    Uses embeddings to detect similar concepts across different wordings.

    Inputs:
        - history_file: Path to history JSON file
        - exclusion_window_days: Number of days to exclude recent aesthetics (default: 7)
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
                name="exclusion_window_days",
                type="number",
                required=False,
                default=7,
                description="Number of days to exclude recent aesthetics"
            ),
            ModuleInput(
                name="max_exclusion_items",
                type="number",
                required=False,
                default=20,
                description="Maximum number of items in exclusion prompt"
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
                name="exclusion_prompt",
                type="string",
                description="Formatted exclusion list for prompt"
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
            exclusion_window_days = self.get_input_value(inputs, 'exclusion_window_days')
            max_exclusion_items = self.get_input_value(inputs, 'max_exclusion_items')

            # Load or initialize history
            history_data = self._load_history(history_file, context)

            # Get recent aesthetics within window
            recent_aesthetics = self._get_recent_aesthetics(
                history_data,
                exclusion_window_days
            )

            # Limit to max items (most recent first)
            if len(recent_aesthetics) > max_exclusion_items:
                recent_aesthetics = recent_aesthetics[:max_exclusion_items]
                context.logger.info(
                    f"Limited exclusion list to {max_exclusion_items} most recent items"
                )

            # Format exclusion prompt
            exclusion_prompt = self._format_exclusion_prompt(recent_aesthetics)

            # Calculate statistics
            stats = {
                "total_aesthetics": len(history_data.get('aesthetics', [])),
                "excluded_count": len(recent_aesthetics),
                "exclusion_window_days": exclusion_window_days
            }

            context.logger.info(
                f"✓ History loaded: {stats['total_aesthetics']} total, "
                f"{stats['excluded_count']} excluded (last {exclusion_window_days} days)"
            )

            return {
                "recent_aesthetics": recent_aesthetics,
                "exclusion_prompt": exclusion_prompt,
                "history_stats": stats,
                "all_history": history_data
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to load aesthetic history: {str(e)}",
                e
            )

    def _load_history(self, history_file: str, context) -> Dict[str, Any]:
        """Load history from JSON file or create new"""
        # Check if file exists
        if not os.path.exists(history_file):
            context.logger.info(f"History file not found, creating new: {history_file}")
            # Create directory if needed
            os.makedirs(os.path.dirname(history_file), exist_ok=True)
            # Initialize empty history
            history_data = {
                "aesthetics": [],
                "config": {
                    "exclusion_window_days": 7,
                    "max_entries": 100,
                    "similarity_threshold": 0.85
                }
            }
            # Save initial file
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)
            return history_data

        # Load existing history
        with open(history_file, 'r', encoding='utf-8') as f:
            history_data = json.load(f)

        return history_data

    def _get_recent_aesthetics(
        self,
        history_data: Dict[str, Any],
        window_days: int
    ) -> List[Dict[str, Any]]:
        """Get aesthetics created within the time window"""
        cutoff_date = datetime.now() - timedelta(days=window_days)
        recent = []

        for aesthetic in history_data.get('aesthetics', []):
            created_at_str = aesthetic.get('created_at')
            if not created_at_str:
                continue

            # Parse ISO format datetime
            created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))

            if created_at >= cutoff_date:
                recent.append(aesthetic)

        # Sort by created_at descending (most recent first)
        recent.sort(
            key=lambda x: datetime.fromisoformat(x['created_at'].replace('Z', '+00:00')),
            reverse=True
        )

        return recent

    def _format_exclusion_prompt(self, aesthetics: List[Dict[str, Any]]) -> str:
        """Format aesthetics into exclusion prompt text"""
        if not aesthetics:
            return ""

        lines = []
        lines.append("RECENTLY USED AESTHETICS (DO NOT REPEAT):")
        lines.append("")

        for i, aesthetic in enumerate(aesthetics, 1):
            lines.append(f"[{i}] {aesthetic.get('title', 'Untitled')}")

            # Add description if available
            if 'description' in aesthetic:
                desc = aesthetic['description']
                if len(desc) > 150:
                    desc = desc[:150] + "..."
                lines.append(f"    {desc}")

            # Add idea if available
            idea = aesthetic.get('idea', {})
            if idea and isinstance(idea, dict):
                idea_title = idea.get('title', '')
                if idea_title:
                    lines.append(f"    Idea: {idea_title}")

            lines.append("")

        lines.append("Generate completely NEW concepts different from the above.")

        return "\n".join(lines)


class SaveAestheticSelectionModule(Module):
    """
    Save selected aesthetic to history with embedding for similarity detection.

    Checks if aesthetic is similar to existing entries and either:
    - Updates existing entry (increments usage_count)
    - Adds as new entry

    Inputs:
        - history_file: Path to history JSON file
        - aesthetic: Selected aesthetic concept
        - idea: Selected idea from the aesthetic
        - all_history: Full history data (from load module)
        - similarity_threshold: Similarity threshold for matching (default: 0.85)
        - api_key: OpenAI API key for embeddings

    Outputs:
        - match_found: Boolean indicating if similar aesthetic found
        - match_info: Information about the match (if any)
        - new_entry: Boolean indicating if new entry was added
    """

    @property
    def module_id(self) -> str:
        return "history.save_aesthetic_selection"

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
            ),
            ModuleInput(
                name="similarity_threshold",
                type="number",
                required=False,
                default=0.85,
                description="Similarity threshold for matching (0.0-1.0)"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="OpenAI API key for embeddings (uses OPENAI_API_KEY env if not provided)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="match_found",
                type="boolean",
                description="True if similar aesthetic found in history"
            ),
            ModuleOutput(
                name="match_info",
                type="object",
                description="Information about matched aesthetic"
            ),
            ModuleOutput(
                name="new_entry",
                type="boolean",
                description="True if new entry was added"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Save aesthetic to history with similarity checking"""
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
            aesthetic = inputs['aesthetic']
            idea = inputs['idea']
            all_history = inputs['all_history']
            similarity_threshold = self.get_input_value(inputs, 'similarity_threshold')
            api_key = self.get_input_value(inputs, 'api_key')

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

            # Generate embedding for new aesthetic
            new_embedding = self._get_embedding(client, aesthetic, idea, context)

            # Check for similar aesthetics
            match_result = self._find_similar_aesthetic(
                new_embedding,
                all_history.get('aesthetics', []),
                similarity_threshold,
                context
            )

            # Update history
            if match_result['found']:
                # Update existing entry
                self._update_existing_entry(
                    history_file,
                    all_history,
                    match_result['index'],
                    aesthetic,
                    idea,
                    context
                )

                context.logger.info(
                    f"✓ Similar aesthetic found: '{match_result['title']}' "
                    f"(similarity: {match_result['similarity']:.2%})"
                )

                return {
                    "match_found": True,
                    "match_info": match_result,
                    "new_entry": False
                }
            else:
                # Add new entry
                self._add_new_entry(
                    history_file,
                    all_history,
                    aesthetic,
                    idea,
                    new_embedding,
                    context
                )

                context.logger.info(f"✓ New aesthetic added to history")

                return {
                    "match_found": False,
                    "match_info": {},
                    "new_entry": True
                }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to save aesthetic selection: {str(e)}",
                e
            )

    def _get_embedding(
        self,
        client: Any,
        aesthetic: Dict[str, Any],
        idea: Dict[str, Any],
        context
    ) -> List[float]:
        """Generate embedding for aesthetic + idea"""
        # Combine aesthetic and idea into single text
        text_parts = []

        # Aesthetic parts
        if 'aesthetic_title' in aesthetic:
            text_parts.append(f"Title: {aesthetic['aesthetic_title']}")
        if 'aesthetic_description' in aesthetic:
            text_parts.append(f"Description: {aesthetic['aesthetic_description']}")
        if 'aesthetic_emotional_summary' in aesthetic:
            text_parts.append(f"Emotion: {aesthetic['aesthetic_emotional_summary']}")

        # Idea parts
        if 'title' in idea:
            text_parts.append(f"Idea: {idea['title']}")
        if 'visual_description' in idea:
            text_parts.append(f"Visual: {idea['visual_description']}")

        combined_text = " | ".join(text_parts)

        context.logger.debug(f"Generating embedding for: {combined_text[:100]}...")

        # Call OpenAI embeddings API
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=combined_text
        )

        embedding = response.data[0].embedding
        context.logger.debug(f"✓ Generated embedding ({len(embedding)} dimensions)")

        return embedding

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        import math

        # Dot product
        dot_product = sum(x * y for x, y in zip(a, b))

        # Magnitudes
        magnitude_a = math.sqrt(sum(x * x for x in a))
        magnitude_b = math.sqrt(sum(y * y for y in b))

        # Cosine similarity
        if magnitude_a == 0 or magnitude_b == 0:
            return 0.0

        return dot_product / (magnitude_a * magnitude_b)

    def _find_similar_aesthetic(
        self,
        new_embedding: List[float],
        history_aesthetics: List[Dict[str, Any]],
        threshold: float,
        context
    ) -> Dict[str, Any]:
        """Find similar aesthetic in history using embeddings"""
        best_match = {
            'found': False,
            'similarity': 0.0,
            'index': -1,
            'title': '',
            'usage_count': 0
        }

        for i, aesthetic in enumerate(history_aesthetics):
            # Skip if no embedding
            if 'embedding' not in aesthetic:
                continue

            # Calculate similarity
            similarity = self._cosine_similarity(new_embedding, aesthetic['embedding'])

            # Check if above threshold and better than current best
            if similarity >= threshold and similarity > best_match['similarity']:
                best_match = {
                    'found': True,
                    'similarity': similarity,
                    'index': i,
                    'title': aesthetic.get('title', 'Untitled'),
                    'usage_count': aesthetic.get('usage_count', 1)
                }

        if best_match['found']:
            context.logger.debug(
                f"Match found at index {best_match['index']}: "
                f"'{best_match['title']}' (similarity: {best_match['similarity']:.2%})"
            )

        return best_match

    def _update_existing_entry(
        self,
        history_file: str,
        all_history: Dict[str, Any],
        index: int,
        aesthetic: Dict[str, Any],
        idea: Dict[str, Any],
        context
    ):
        """Update existing history entry (increment usage count)"""
        entry = all_history['aesthetics'][index]

        # Increment usage count
        entry['usage_count'] = entry.get('usage_count', 1) + 1

        # Update last_used_at
        entry['last_used_at'] = datetime.now().isoformat()

        # Add variation to list
        if 'variations' not in entry:
            entry['variations'] = []

        variation_title = aesthetic.get('aesthetic_title', 'Untitled')
        if variation_title not in entry['variations']:
            entry['variations'].append(variation_title)

        # Save updated history
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(all_history, f, indent=2, ensure_ascii=False)

        context.logger.debug(
            f"Updated entry: {entry.get('title')} "
            f"(usage count: {entry['usage_count']})"
        )

    def _add_new_entry(
        self,
        history_file: str,
        all_history: Dict[str, Any],
        aesthetic: Dict[str, Any],
        idea: Dict[str, Any],
        embedding: List[float],
        context
    ):
        """Add new aesthetic to history"""
        now = datetime.now().isoformat()

        new_entry = {
            "title": aesthetic.get('aesthetic_title', 'Untitled'),
            "description": aesthetic.get('aesthetic_description', ''),
            "emotional_summary": aesthetic.get('aesthetic_emotional_summary', ''),
            "idea": {
                "title": idea.get('title', ''),
                "visual_description": idea.get('visual_description', ''),
                "emotional_summary": idea.get('emotional_summary', ''),
                "camera_framing": idea.get('camera_framing', ''),
                "lighting_palette": idea.get('lighting_palette', ''),
                "motion_emphasis": idea.get('motion_emphasis', '')
            },
            "embedding": embedding,
            "created_at": now,
            "last_used_at": now,
            "usage_count": 1,
            "variations": []
        }

        # Add to history
        all_history['aesthetics'].append(new_entry)

        # Cleanup if needed (limit to max entries)
        max_entries = all_history.get('config', {}).get('max_entries', 100)
        if len(all_history['aesthetics']) > max_entries:
            # Remove oldest entries
            all_history['aesthetics'].sort(
                key=lambda x: datetime.fromisoformat(x['created_at'].replace('Z', '+00:00'))
            )
            all_history['aesthetics'] = all_history['aesthetics'][-max_entries:]
            context.logger.info(f"Cleaned up old entries (kept last {max_entries})")

        # Save updated history
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(all_history, f, indent=2, ensure_ascii=False)

        context.logger.debug(f"Added new entry: {new_entry['title']}")
