"""
Database History Operations

Option usage and keyword history management for workflow templates.
Extracted from database_provider.py for maintainability.
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .database_provider import DatabaseProvider


class DatabaseHistoryMixin:
    """
    Mixin providing option usage and keyword history operations.
    """

    # =========================================================================
    # Workflow Templates (stable identity by user_id + workflow_template_name)
    # =========================================================================

    def get_or_create_workflow_template(
        self: "DatabaseProvider",
        workflow_template_name: str,
        user_id: str
    ) -> str:
        """
        Get or create a workflow template by name (scoped to user).

        Args:
            workflow_template_name: The workflow_id from workflow JSON (e.g., 'oms_video_generation')
            user_id: User ID (required)

        Returns:
            workflow_template_id (random ID like tpl_xxxxxxxxxxxx)
        """
        import uuid

        # Check if template exists for this user + name
        existing = self.workflow_templates.find_one({
            "user_id": user_id,
            "workflow_template_name": workflow_template_name
        })
        if existing:
            return existing["workflow_template_id"]

        # Create new template
        template_id = f"tpl_{uuid.uuid4().hex[:12]}"
        self.workflow_templates.insert_one({
            "workflow_template_id": template_id,
            "user_id": user_id,
            "workflow_template_name": workflow_template_name,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        return template_id

    def get_workflow_template_by_name(
        self: "DatabaseProvider",
        workflow_template_name: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get workflow template by name (scoped to user)."""
        return self.workflow_templates.find_one({
            "user_id": user_id,
            "workflow_template_name": workflow_template_name
        })

    def get_workflow_template_by_id(self: "DatabaseProvider", template_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow template by ID."""
        return self.workflow_templates.find_one({"workflow_template_id": template_id})

    # =========================================================================
    # Workflow Versions (content-hash based identity, unique per template)
    # =========================================================================

    def get_or_create_workflow_version(
        self: "DatabaseProvider",
        content_hash: str,
        source_type: str,
        resolved_workflow: Dict[str, Any],
        workflow_template_name: str,
        user_id: str
    ) -> tuple[str, str, bool]:
        """
        Get or create a workflow version by content hash.

        If a version with the same content_hash exists for this template, returns it.
        Otherwise creates a new version record.

        Args:
            content_hash: SHA256 hash of submitted content (e.g., "sha256:abc123...")
            source_type: "zip" or "json"
            resolved_workflow: Fully resolved workflow JSON (all $refs expanded)
            workflow_template_name: The workflow_id from workflow JSON
            user_id: User ID (required)

        Returns:
            Tuple of (workflow_version_id, workflow_template_id, is_new)
        """
        from .database_provider import uuid7_str

        # Ensure template exists for this user
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        # Check if version exists with this content hash for this template
        existing = self.workflow_versions.find_one({
            "workflow_template_id": template_id,
            "content_hash": content_hash
        })
        if existing:
            return existing["workflow_version_id"], template_id, False

        # Create new version (raw - no execution groups)
        version_id = f"ver_{uuid7_str()}"
        self.workflow_versions.insert_one({
            "workflow_version_id": version_id,
            "workflow_template_id": template_id,
            "content_hash": content_hash,
            "source_type": source_type,
            "version_type": "raw",
            "parent_workflow_version_id": None,
            "requires": [],
            "resolved_workflow": resolved_workflow,
            "created_at": datetime.utcnow()
        })
        return version_id, template_id, True

    def get_workflow_version_by_hash(self: "DatabaseProvider", content_hash: str) -> Optional[Dict[str, Any]]:
        """Get workflow version by content hash."""
        return self.workflow_versions.find_one({"content_hash": content_hash})

    def get_workflow_version_by_id(self: "DatabaseProvider", version_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow version by ID."""
        return self.workflow_versions.find_one({"workflow_version_id": version_id})

    def get_resolved_workflow(self: "DatabaseProvider", version_id: str) -> Optional[Dict[str, Any]]:
        """Get the resolved workflow JSON for a version."""
        version = self.get_workflow_version_by_id(version_id)
        if version:
            return version.get("resolved_workflow")
        return None

    def get_latest_workflow_version(
        self: "DatabaseProvider",
        workflow_template_name: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get the latest workflow version for a template.

        DEPRECATED: Use get_latest_source_version instead.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            user_id: User ID for multi-tenant scoping

        Returns:
            Latest workflow version document or None if no versions exist
        """
        return self.get_latest_source_version(workflow_template_name, user_id)

    def get_latest_source_version(
        self: "DatabaseProvider",
        workflow_template_name: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get the latest source version (raw or unresolved) for a template.

        Source versions are the original uploaded workflow content:
        - raw: No execution groups, directly runnable
        - unresolved: Has execution groups, parent of resolved versions

        This excludes resolved versions which are derived.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            user_id: User ID for multi-tenant scoping

        Returns:
            Latest source version document or None if no versions exist
        """
        # Get the template ID for this user
        template = self.get_workflow_template_by_name(workflow_template_name, user_id)
        if not template:
            return None

        template_id = template["workflow_template_id"]

        # Get the most recent source version (raw or unresolved)
        version = self.workflow_versions.find_one(
            {
                "workflow_template_id": template_id,
                "version_type": {"$in": ["raw", "unresolved"]}
            },
            sort=[("created_at", -1)]
        )
        return version

    def get_source_versions_for_template(
        self: "DatabaseProvider",
        workflow_template_id: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get source versions for a template (raw and unresolved, excludes resolved).

        Returns versions sorted by created_at descending (newest first).
        Only includes source versions (version_type="raw" or "unresolved").

        Args:
            workflow_template_id: The template ID
            limit: Maximum number of versions to return (default 20)

        Returns:
            List of version documents with workflow_version_id, created_at, content_hash, source_type
        """
        versions = list(self.workflow_versions.find(
            {
                "workflow_template_id": workflow_template_id,
                "version_type": {"$in": ["raw", "unresolved"]}
            },
            {
                "workflow_version_id": 1,
                "created_at": 1,
                "content_hash": 1,
                "source_type": 1,
                "version_type": 1,
                "_id": 0
            }
        ).sort("created_at", -1).limit(limit))
        return versions

    def get_raw_versions_for_template(
        self: "DatabaseProvider",
        workflow_template_id: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        DEPRECATED: Use get_source_versions_for_template instead.

        Get source versions for a template (raw and unresolved).
        """
        return self.get_source_versions_for_template(workflow_template_id, limit)

    # =========================================================================
    # Option Usage History (normalized - one record per option)
    # =========================================================================

    def get_option_usage(self: "DatabaseProvider", workflow_template_name: str, step_id: str, module_name: str, user_id: str) -> Dict[str, str]:
        """
        Get option usage history for a specific step/module.

        Uses MongoDB aggregation to build option->timestamp dict.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Step identifier
            module_name: Module name
            user_id: User ID for multi-tenant scoping

        Returns:
            Dict mapping option_key -> last_used timestamp (ISO format)
        """
        import logging
        logger = logging.getLogger(__name__)

        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        logger.info(f"[DB] get_option_usage: workflow_template_name={workflow_template_name}, "
                   f"step_id={step_id}, module_name={module_name}, template_id={template_id}")

        pipeline = [
            {
                "$match": {
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "option": {"$exists": True, "$ne": None},
                    "updated_at": {"$exists": True, "$ne": None}
                }
            },
            {
                "$group": {
                    "_id": None,
                    "entries": {
                        "$push": {
                            "k": "$option",
                            "v": {"$dateToString": {"format": "%Y-%m-%dT%H:%M:%S.%LZ", "date": "$updated_at"}}
                        }
                    }
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "result": {"$arrayToObject": "$entries"}
                }
            }
        ]

        results = list(self.option_usage.aggregate(pipeline))
        result = results[0]["result"] if results else {}

        logger.info(f"[DB] get_option_usage result: {len(result)} options found")
        return result

    def update_option_usage(
        self: "DatabaseProvider",
        workflow_template_name: str,
        step_id: str,
        module_name: str,
        option_key: str,
        timestamp: str,
        user_id: str
    ):
        """
        Update usage timestamp for an option.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Step identifier
            module_name: Module name
            option_key: Option key (from history_key_format)
            timestamp: ISO format timestamp
            user_id: User ID for multi-tenant scoping
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        # Parse timestamp
        try:
            updated_at = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            updated_at = datetime.utcnow()

        # Upsert normalized record
        self.option_usage.update_one(
            {
                "workflow_template_id": template_id,
                "step_id": step_id,
                "module_name": module_name,
                "option": option_key
            },
            {
                "$set": {"updated_at": updated_at},
                "$setOnInsert": {"created_at": updated_at}
            },
            upsert=True
        )

    def get_all_option_usage(self: "DatabaseProvider", workflow_template_name: str, user_id: str) -> Dict[str, Dict[str, Dict[str, str]]]:
        """
        Get all option usage history for a workflow.

        Uses MongoDB aggregation to build nested structure.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            user_id: User ID for multi-tenant scoping

        Returns:
            Nested dict: {step_id: {module_name: {option_key: timestamp}}}
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        pipeline = [
            {"$match": {"workflow_template_id": template_id}},
            # Group by step_id + module_name, collect options as key-value pairs
            {
                "$group": {
                    "_id": {"step_id": "$step_id", "module_name": "$module_name"},
                    "options": {
                        "$push": {
                            "k": "$option",
                            "v": {"$dateToString": {"format": "%Y-%m-%dT%H:%M:%S.%LZ", "date": "$updated_at"}}
                        }
                    }
                }
            },
            # Group by step_id, collect modules
            {
                "$group": {
                    "_id": "$_id.step_id",
                    "modules": {
                        "$push": {
                            "k": "$_id.module_name",
                            "v": {"$arrayToObject": "$options"}
                        }
                    }
                }
            },
            # Convert to final structure
            {
                "$project": {
                    "_id": 0,
                    "step_id": "$_id",
                    "modules": {"$arrayToObject": "$modules"}
                }
            }
        ]

        result = {}
        for doc in self.option_usage.aggregate(pipeline):
            step_id = doc.get("step_id", "")
            modules = doc.get("modules", {})
            result[step_id] = modules

        return result

    # =========================================================================
    # Keyword History (normalized - one record per keyword per module)
    # =========================================================================

    def get_keyword_history(
        self: "DatabaseProvider",
        workflow_template_name: str,
        step_id: str = None,
        module_name: str = None,
        user_id: str = None
    ) -> Dict[str, Any]:
        """
        Get keyword usage history for a workflow.

        Uses MongoDB aggregation to build keyword dict with projection.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Optional step identifier to filter by
            module_name: Optional module name to filter by
            user_id: User ID for multi-tenant scoping

        Returns:
            Dict with 'keyword_usage' containing keyword -> usage data
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        match_query = {"workflow_template_id": template_id}
        if step_id:
            match_query["step_id"] = step_id
        if module_name:
            match_query["module_name"] = module_name

        pipeline = [
            {"$match": match_query},
            # Filter out docs without keyword
            {"$match": {"keyword": {"$exists": True, "$ne": None}}},
            # Project to key-value pair format
            {
                "$group": {
                    "_id": None,
                    "entries": {
                        "$push": {
                            "k": "$keyword",
                            "v": {
                                "total_weight": {"$ifNull": ["$total_weight", 0]},
                                "last_used": "$last_used",
                                "expires": "$expires",
                                "source": {"$ifNull": ["$source", "generated"]},
                                "category": "$category"
                            }
                        }
                    }
                }
            },
            # Convert array to object
            {
                "$project": {
                    "_id": 0,
                    "keyword_usage": {"$arrayToObject": "$entries"}
                }
            }
        ]

        results = list(self.keyword_history.aggregate(pipeline))
        if results:
            return results[0]
        return {"keyword_usage": {}}

    def update_keyword(
        self: "DatabaseProvider",
        workflow_template_name: str,
        step_id: str,
        module_name: str,
        keyword: str,
        weight: int,
        source: str,
        last_used: datetime,
        expires: datetime,
        category: Optional[str] = None,
        user_id: str = None
    ):
        """
        Update or insert a keyword in history.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Step identifier
            module_name: Module name
            keyword: The keyword (lowercase)
            weight: Weight to add to total
            source: 'generated' or 'selected'
            last_used: datetime object
            expires: datetime object for expiry
            category: Optional category
            user_id: User ID for multi-tenant scoping
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        update_ops = {
            "$inc": {"total_weight": weight},
            "$set": {
                "last_used": last_used,
                "expires": expires,
                "source": source
            }
        }

        if category:
            update_ops["$set"]["category"] = category

        self.keyword_history.update_one(
            {
                "workflow_template_id": template_id,
                "step_id": step_id,
                "module_name": module_name,
                "keyword": keyword
            },
            update_ops,
            upsert=True
        )

    def update_keyword_to_selected(
        self: "DatabaseProvider",
        workflow_template_name: str,
        step_id: str,
        module_name: str,
        keyword: str,
        last_used: datetime,
        expires: datetime,
        category: Optional[str] = None,
        user_id: str = None
    ):
        """
        Update a keyword to 'selected' status with new expiry.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Step identifier
            module_name: Module name
            keyword: The keyword (lowercase)
            last_used: datetime object
            expires: datetime object for expiry
            category: Optional category
            user_id: User ID for multi-tenant scoping
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        update_ops = {
            "$set": {
                "source": "selected",
                "last_used": last_used,
                "expires": expires
            },
            "$setOnInsert": {
                "total_weight": 50  # Default weight for new keywords
            }
        }

        if category:
            update_ops["$set"]["category"] = category

        self.keyword_history.update_one(
            {
                "workflow_template_id": template_id,
                "step_id": step_id,
                "module_name": module_name,
                "keyword": keyword
            },
            update_ops,
            upsert=True
        )

    def save_keyword_history(
        self: "DatabaseProvider",
        workflow_template_name: str,
        step_id: str,
        module_name: str,
        keyword_usage: Dict[str, Any],
        user_id: str = None
    ):
        """
        Save full keyword history for a specific module (replaces existing).

        This is a bulk operation that replaces all keywords for a specific module.

        Args:
            workflow_template_name: The workflow_id from workflow JSON
            step_id: Step identifier
            module_name: Module name
            keyword_usage: Dict of keyword -> usage data
            user_id: User ID for multi-tenant scoping
        """
        template_id = self.get_or_create_workflow_template(workflow_template_name, user_id)

        # Delete existing keywords for this module
        self.keyword_history.delete_many({
            "workflow_template_id": template_id,
            "step_id": step_id,
            "module_name": module_name
        })

        # Insert new records
        if keyword_usage:
            records = []
            for keyword, data in keyword_usage.items():
                if not isinstance(data, dict):
                    continue
                records.append({
                    "workflow_template_id": template_id,
                    "step_id": step_id,
                    "module_name": module_name,
                    "keyword": keyword,
                    "total_weight": data.get("total_weight", 0),
                    "last_used": data.get("last_used"),
                    "expires": data.get("expires"),
                    "source": data.get("source", "generated"),
                    "category": data.get("category")
                })

            if records:
                self.keyword_history.insert_many(records)
