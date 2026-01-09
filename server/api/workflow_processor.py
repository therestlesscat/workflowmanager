"""
Stateless Workflow Processor

Executes workflow modules without maintaining internal state.
All state is stored in and retrieved from the database.

Key principles:
- No internal state - everything comes from DB or request
- Each call processes one "segment" until interaction or completion
- Retry context is built from DB events, not side-channel state
"""

import json
import os
import logging
import time
import threading
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple, Union

from .database_provider import DatabaseProvider, DbEventType
from .models import (
    WorkflowStatus,
    WorkflowResponse,
    WorkflowProgress,
    ApiInteractionRequest,
    InteractionResponseData,
    ApiSelectOption,
    ApiInteractionType,
)

# Import context classes from separate module
from .workflow_context import WorkflowExecutionContext, StateProxy

# Import engine components
import sys
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

from engine.module_registry import ModuleRegistry
from engine.jinja2_resolver import Jinja2Resolver as ParameterResolver
from engine.module_interface import (
    InteractiveModule,
    ExecutableModule,
    InteractionRequest as EngineInteractionRequest,
    InteractionResponse as EngineInteractionResponse,
    SelectOption as EngineSelectOption,
)
from modules.addons.processor import AddonProcessor


from .workflow_streaming import WorkflowStreamingMixin
from .utils import sanitize_error_message


class WorkflowProcessor(WorkflowStreamingMixin):
    """
    Stateless workflow processor.

    Each method call:
    1. Loads context from database
    2. Processes until interaction needed or completion
    3. Stores events in database
    4. Returns response

    SSE streaming methods are provided by WorkflowStreamingMixin.
    """

    def __init__(self, db: DatabaseProvider):
        self.db = db
        self.registry = ModuleRegistry()
        self.registry.discover_modules()
        self.logger = logging.getLogger('workflow.processor')

    def _setup_addon_processor(
        self,
        module: InteractiveModule,
        module_config: Dict[str, Any],
        resolver: ParameterResolver,
        module_outputs: Dict[str, Any],
        context: Any
    ) -> None:
        """
        Create and inject addon processor into module if addons are configured.

        Args:
            module: The interactive module to setup
            module_config: Module configuration from step.json
            resolver: Parameter resolver for resolving addon inputs
            module_outputs: Module outputs for resolving references
            context: Workflow execution context
        """
        if not hasattr(module, 'set_addon_processor'):
            return

        addon_configs = module_config.get('addons', [])
        if not addon_configs:
            return

        # Resolve addon inputs using resolver
        resolved_addon_configs = []
        for addon in addon_configs:
            resolved_addon = addon.copy()
            if 'inputs' in addon:
                resolved_addon['inputs'] = resolver.resolve_with_schema(addon['inputs'], module_outputs)
            resolved_addon_configs.append(resolved_addon)

        addon_processor = AddonProcessor(resolved_addon_configs, context)
        module.set_addon_processor(addon_processor)

    def start_workflow(
        self,
        project_name: str,
        resolved_workflow: Dict[str, Any],
        workflow_template_name: str,
        content_hash: str,
        source_type: str,
        user_id: str,
        ai_config: Dict[str, Any] = None,
        force_new: bool = False,
        capabilities: List[str] = None
    ) -> WorkflowResponse:
        """
        Start or resume a workflow.

        Args:
            project_name: User-provided project identifier (unique within user + template scope)
            resolved_workflow: Fully resolved workflow JSON (all $refs expanded)
            workflow_template_name: The workflow_id from workflow JSON
            content_hash: SHA256 hash of the original content
            source_type: "zip" or "json" (how content was submitted)
            user_id: User ID (required)
            ai_config: AI configuration
            force_new: Force new workflow even if one exists
            capabilities: List of client capabilities for resolution selection

        Returns:
            WorkflowResponse with status and optional interaction request
        """
        # Default capabilities if not provided
        if capabilities is None:
            capabilities = []

        # Use the resolved workflow directly (will be replaced with flattened version if resolutions exist)
        workflow_def = resolved_workflow

        # Check for existing workflow
        version_changed = False
        if force_new:
            existing = self.db.get_workflow_by_project(user_id, project_name, workflow_template_name)
            if existing:
                self.db.reset_workflow(existing["workflow_run_id"])
                workflow_run_id = existing["workflow_run_id"]
                is_new = False
                # Get template_id for existing workflow
                _, workflow_template_id, _ = self.db.get_or_create_workflow_version(
                    content_hash=content_hash,
                    source_type=source_type,
                    resolved_workflow=workflow_def,
                    workflow_template_name=workflow_template_name,
                    user_id=user_id
                )
            else:
                workflow_run_id, is_new, workflow_template_id, version_changed = self.db.get_or_create_workflow(
                    project_name=project_name,
                    user_id=user_id,
                    workflow_template_name=workflow_template_name,
                    content_hash=content_hash,
                    resolved_workflow=workflow_def
                )
        else:
            workflow_run_id, is_new, workflow_template_id, version_changed = self.db.get_or_create_workflow(
                project_name=project_name,
                user_id=user_id,
                workflow_template_name=workflow_template_name,
                content_hash=content_hash,
                resolved_workflow=workflow_def
            )

        # Select and apply resolution based on capabilities
        workflow = self.db.get_workflow(workflow_run_id)
        source_version_id = workflow.get("current_workflow_version_id") or workflow.get("initial_workflow_version_id")

        self.logger.debug(f"[START] Resolution check: source_version_id={source_version_id}, "
                         f"workflow_template_id={workflow_template_id}, capabilities={capabilities}")

        if source_version_id and workflow_template_id and capabilities:
            # Check if there's already an active resolution for this run
            active_run_res = self.db.get_active_run_resolution(workflow_run_id)

            if not active_run_res or is_new:
                # Need to select a resolution for this run
                selected_resolution = self.db.select_resolution_for_capabilities(
                    workflow_template_id,
                    source_version_id,
                    capabilities
                )

                if selected_resolution:
                    # Get the flattened workflow
                    flattened_version_id = selected_resolution.get("resolved_workflow_version_id")
                    if flattened_version_id:
                        flattened_workflow = self.db.get_resolved_workflow(flattened_version_id)
                        if flattened_workflow:
                            workflow_def = flattened_workflow
                            self.logger.debug(
                                f"[RESOLUTION] Selected resolution with score {selected_resolution.get('computed_score', 0)}, "
                                f"paths={selected_resolution.get('selected_paths', {})}"
                            )

                    # Create run resolution record
                    if is_new or not active_run_res:
                        self.db.create_workflow_run_resolution({
                            "workflow_run_id": workflow_run_id,
                            "workflow_resolution_id": selected_resolution["workflow_resolution_id"],
                            "source_workflow_version_id": source_version_id,
                            "client_capabilities": capabilities
                        })
            else:
                # Use existing resolution's workflow via pipeline lookup
                result = self.db.get_flattened_workflow_for_run(workflow_run_id)
                if result and result.get('resolved_workflow'):
                    workflow_def = result['resolved_workflow']
                    self.logger.debug(f"[RESOLUTION] Using existing resolution: {result.get('selected_paths', {})}")

        # Store ai_config in workflow document for resume
        if ai_config:
            self.db.workflow_runs.update_one(
                {"workflow_run_id": workflow_run_id},
                {"$set": {"ai_config": ai_config}}
            )

        # Get current branch_id from workflow
        workflow = self.db.get_workflow(workflow_run_id)
        branch_id = workflow.get('current_branch_id', '') if workflow else ''

        # Setup services
        # No filesystem access - all outputs go to database
        services = {
            'ai_config': ai_config or {},
            'workflow_run_id': workflow_run_id,  # For storing files in DB
            'project_name': project_name,  # User-provided project identifier
            'workflow_template_name': workflow_template_name,  # Stable name for history tracking
            'workflow_template_id': workflow_template_id,  # DB ID for db.query context filtering
            'user_id': user_id,  # User ID for multi-tenant scoping
            'branch_id': branch_id,  # Current branch for file isolation
            'session_timestamp': datetime.now().strftime('%Y%m%d_%H%M%S'),
        }

        # Get current position
        position = self.db.get_workflow_position(workflow_run_id)

        self.logger.debug(f"[RESUME] Position: current_step={position.get('current_step')}, "
                         f"completed_steps={position.get('completed_steps')}, "
                         f"current_module_index={position.get('current_module_index')}, "
                         f"has_pending_interaction={position['pending_interaction'] is not None}, "
                         f"version_changed={version_changed}")

        if position['pending_interaction'] and not version_changed:
            # There's a pending interaction and version hasn't changed - return it
            self.logger.debug(f"[RESUME] Returning pending interaction")
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.AWAITING_INPUT,
                message="Pending interaction",
                interaction_request=self._convert_interaction_request(
                    position['pending_interaction']
                ),
                progress=self._build_progress(workflow_def, position)
            )

        if version_changed and position['pending_interaction']:
            self.logger.debug(f"[RESUME] Version changed with pending interaction - re-executing to use new schema")

        self.logger.debug(f"[RESUME] Executing from position")
        # Execute workflow from current position
        return self._execute_from_position(
            workflow_run_id=workflow_run_id,
            workflow_def=workflow_def,
            position=position,
            services=services
        )

    def resume_workflow_with_update(
        self,
        workflow_run_id: str,
        resolved_workflow: Dict[str, Any],
        content_hash: str,
        source_type: str,
        user_id: str,
        ai_config: Dict[str, Any] = None,
        capabilities: List[str] = None
    ) -> WorkflowResponse:
        """
        Resume a workflow with an updated workflow definition.

        Called after user confirms version change. Updates the workflow version
        and continues execution from current position.

        Args:
            workflow_run_id: Existing workflow run ID
            resolved_workflow: New resolved workflow definition
            content_hash: Hash of new workflow content
            source_type: "zip" or "json"
            user_id: User ID
            ai_config: AI configuration
            capabilities: Client capabilities for resolution selection

        Returns:
            WorkflowResponse with status and optional interaction request
        """
        # Default capabilities if not provided
        if capabilities is None:
            capabilities = []

        # Get existing workflow
        workflow = self.db.get_workflow(workflow_run_id)
        if not workflow:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        # Verify ownership
        if workflow.get("user_id") != user_id:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Access denied"
            )

        project_name = workflow.get("project_path", "")
        workflow_template_name = resolved_workflow.get("workflow_id")

        # Get or create new version with resolutions
        workflow_version_id, workflow_template_id, _ = self.db.process_and_store_workflow_resolutions(
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            workflow_template_name=workflow_template_name,
            user_id=user_id
        )

        # Update workflow to use new version (use version_id, not template_id)
        self.db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {"$set": {"current_workflow_version_id": workflow_version_id}}
        )

        # Select and apply resolution based on capabilities
        workflow_def = resolved_workflow
        if capabilities and workflow_template_id:
            selected_resolution = self.db.select_resolution_for_capabilities(
                workflow_template_id,
                workflow_version_id,
                capabilities
            )

            if selected_resolution:
                # Get the flattened workflow
                flattened_version_id = selected_resolution.get("resolved_workflow_version_id")
                if flattened_version_id:
                    flattened_workflow = self.db.get_resolved_workflow(flattened_version_id)
                    if flattened_workflow:
                        workflow_def = flattened_workflow
                        self.logger.info(
                            f"[RESUME WITH UPDATE] Selected resolution with score {selected_resolution.get('computed_score', 0)}, "
                            f"paths={selected_resolution.get('selected_paths', {})}"
                        )

                # Switch run resolution to new one
                self.db.switch_run_resolution(
                    workflow_run_id,
                    selected_resolution["workflow_resolution_id"],
                    capabilities,
                    workflow_version_id
                )

        # Update ai_config if provided
        if ai_config:
            self.db.workflow_runs.update_one(
                {"workflow_run_id": workflow_run_id},
                {"$set": {"ai_config": ai_config}}
            )

        # Get current position
        position = self.db.get_workflow_position(workflow_run_id)
        branch_id = workflow.get('current_branch_id', '')

        # Setup services
        services = {
            'ai_config': ai_config or {},
            'workflow_run_id': workflow_run_id,
            'project_name': project_name,
            'workflow_template_name': workflow_template_name,
            'workflow_template_id': workflow_template_id,
            'user_id': user_id,
            'branch_id': branch_id,
            'session_timestamp': datetime.now().strftime('%Y%m%d_%H%M%S'),
        }

        self.logger.debug(f"[RESUME WITH UPDATE] Resuming workflow {workflow_run_id} with new version {content_hash[:20]}...")

        # If there's a pending interaction, the new schema might apply
        # Re-execute from position to use new workflow definition
        return self._execute_from_position(
            workflow_run_id=workflow_run_id,
            workflow_def=workflow_def,
            position=position,
            services=services
        )

    def respond(
        self,
        workflow_run_id: str,
        interaction_id: str,
        response: InteractionResponseData
    ) -> WorkflowResponse:
        """
        Process user response to an interaction.

        Args:
            workflow_run_id: Workflow ID
            interaction_id: Interaction ID being responded to
            response: User's response data

        Returns:
            WorkflowResponse with next status
        """
        import time
        t0 = time.time()

        # Get workflow info
        workflow = self.db.get_workflow(workflow_run_id)
        self.logger.debug(f"[TIMING] get_workflow: {(time.time()-t0)*1000:.0f}ms")
        if not workflow:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        # Store response event
        t1 = time.time()
        self.db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.INTERACTION_RESPONSE,
            data={
                "interaction_id": interaction_id,
                "response": response.model_dump()
            }
        )
        self.logger.debug(f"[TIMING] store_event: {(time.time()-t1)*1000:.0f}ms")

        # Check if this is a retry request
        if self._is_retry_response(response):
            return self._handle_retry_from_response(workflow_run_id, workflow, response)

        # Get workflow definition from database
        t2 = time.time()
        workflow_def = self._get_workflow_def(workflow)
        if workflow_def is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow definition not found in database"
            )
        self.logger.debug(f"[TIMING] get_workflow_def: {(time.time()-t2)*1000:.0f}ms")

        # Get position and rebuild services
        t3 = time.time()
        position = self.db.get_workflow_position(workflow_run_id)
        self.logger.debug(f"[TIMING] get_workflow_position: {(time.time()-t3)*1000:.0f}ms")
        services = self._rebuild_services(workflow, workflow_def)

        # Get module outputs from DB
        t4 = time.time()
        module_outputs = self.db.get_module_outputs(workflow_run_id)
        self.logger.debug(f"[TIMING] get_module_outputs: {(time.time()-t4)*1000:.0f}ms")

        # Find the module that requested this interaction and continue
        t5 = time.time()
        result = self._continue_after_interaction(
            workflow_run_id=workflow_run_id,
            workflow_def=workflow_def,
            position=position,
            services=services,
            module_outputs=module_outputs,
            interaction_response=response
        )
        self.logger.debug(f"[TIMING] continue_after_interaction: {(time.time()-t5)*1000:.0f}ms")
        self.logger.debug(f"[TIMING] TOTAL respond: {(time.time()-t0)*1000:.0f}ms")

        return result

    def retry(
        self,
        workflow_run_id: str,
        target_module: str,
        feedback: Optional[str] = None
    ) -> WorkflowResponse:
        """
        Retry a module with optional feedback.

        Args:
            workflow_run_id: Workflow ID
            target_module: Module to re-execute
            feedback: Optional user feedback

        Returns:
            WorkflowResponse with status
        """
        workflow = self.db.get_workflow(workflow_run_id)
        if not workflow:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        # Store retry event
        self.db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.RETRY_REQUESTED,
            data={
                "target_module": target_module,
                "feedback": feedback
            }
        )

        # Get workflow definition from database
        workflow_def = self._get_workflow_def(workflow)
        if workflow_def is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow definition not found in database"
            )

        # Find the step and module index for target
        step_id, module_index = self._find_module_in_workflow(workflow_def, target_module)

        if step_id is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Target module '{target_module}' not found"
            )

        # Get previous response and build retry context
        retry_context = self.db.get_retry_context(workflow_run_id, target_module)

        # Rebuild services
        services = self._rebuild_services(workflow, workflow_def)

        # Execute from target module with retry context
        return self._execute_from_module(
            workflow_run_id=workflow_run_id,
            workflow_def=workflow_def,
            step_id=step_id,
            module_index=module_index,
            services=services,
            retry_context=retry_context
        )

    def jump(
        self,
        workflow_run_id: str,
        target_step: str,
        target_module: str
    ) -> WorkflowResponse:
        """
        Jump to a specific step/module in the workflow by creating a new branch.

        Unlike retry, this creates a new branch that forks from just before the
        target module. All state after the fork point is discarded on the new branch.

        Args:
            workflow_run_id: Workflow ID
            target_step: Step to jump to
            target_module: Module within the step to start from

        Returns:
            WorkflowResponse with status
        """
        workflow = self.db.get_workflow(workflow_run_id)
        if not workflow:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        self.logger.info(f"[JUMP] Jumping to step={target_step}, module={target_module}")

        # Get workflow definition from database
        workflow_def = self._get_workflow_def(workflow)
        if workflow_def is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow definition not found in database"
            )

        # Find module index in target step
        module_index = None
        step_found = False
        for step in workflow_def.get("steps", []):
            # Check both 'id' and 'step_id' for step identification
            step_id = step.get("id") or step.get("step_id")
            if step_id == target_step:
                step_found = True
                self.logger.info(f"[JUMP] Found step '{target_step}' with {len(step.get('modules', []))} modules")
                for i, mod in enumerate(step.get("modules", [])):
                    mod_name = mod.get("name") or mod.get("module_id", "").split(".")[-1]
                    self.logger.debug(f"[JUMP]   Module {i}: name='{mod.get('name')}', module_id='{mod.get('module_id')}', resolved='{mod_name}'")
                    if mod_name == target_module:
                        module_index = i
                        break
                break

        if not step_found:
            available = [s.get('id') or s.get('step_id') for s in workflow_def.get('steps', [])]
            self.logger.warning(f"[JUMP] Step '{target_step}' not found in workflow. Available steps: {available}")

        if module_index is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Target module '{target_module}' not found in step '{target_step}'"
            )

        # Create new branch forking from just before the target module
        # This invalidates all state from the target module onwards
        try:
            new_branch_id = self.db.jump_to_module(
                workflow_run_id=workflow_run_id,
                target_step=target_step,
                target_module=target_module
            )
            self.logger.info(f"[JUMP] Created new branch: {new_branch_id}")
        except ValueError as e:
            # Target module not found in events - it may not have been executed yet
            # In this case, we just continue without creating a new branch
            self.logger.warning(f"[JUMP] Could not create branch: {e}. Executing directly.")
            new_branch_id = None

        # Store jump event on the new branch
        self.db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.JUMP_REQUESTED,
            data={
                "target_step": target_step,
                "target_module": target_module,
                "new_branch_id": new_branch_id
            }
        )

        # Rebuild services
        services = self._rebuild_services(workflow, workflow_def)

        # Execute from target step/module (no retry context - clean jump)
        return self._execute_from_module(
            workflow_run_id=workflow_run_id,
            workflow_def=workflow_def,
            step_id=target_step,
            module_index=module_index,
            services=services,
            retry_context=None
        )

    def get_status(self, workflow_run_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow status"""
        workflow = self.db.get_workflow(workflow_run_id)
        if not workflow:
            return None

        position = self.db.get_workflow_position(workflow_run_id)

        return {
            "workflow_run_id": workflow_run_id,
            "project_path": workflow.get("project_path"),
            "status": workflow.get("status"),
            "current_step": position.get("current_step"),
            "completed_steps": position.get("completed_steps", []),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at")
        }

    # =========================================================================
    # Private Methods
    # =========================================================================

    def _execute_from_position(
        self,
        workflow_run_id: str,
        workflow_def: Dict,
        position: Dict,
        services: Dict,
        cancel_event=None
    ) -> WorkflowResponse:
        """Execute workflow from current position until interaction or completion"""
        steps = workflow_def.get('steps', [])
        config = workflow_def.get('config', {})

        # Load all module outputs from DB
        module_outputs = self.db.get_module_outputs(workflow_run_id)

        # Find starting point
        completed_steps = position.get('completed_steps', [])
        current_step = position.get('current_step')
        current_module_index = position.get('current_module_index', 0)

        # Find step index to start from
        start_step_index = 0
        if current_step:
            for i, step in enumerate(steps):
                if step.get('step_id') == current_step:
                    start_step_index = i
                    break
        else:
            # Find first uncompleted step
            for i, step in enumerate(steps):
                if step.get('step_id') not in completed_steps:
                    start_step_index = i
                    break

        # Execute steps
        for step_index in range(start_step_index, len(steps)):
            step = steps[step_index]
            step_id = step.get('step_id')

            # Skip if already completed
            if step_id in completed_steps:
                continue

            # Store step started event
            self.db.store_event(
                workflow_run_id=workflow_run_id,
                event_type=DbEventType.STEP_STARTED,
                step_id=step_id
            )

            # Get step name, replacing {step_number} placeholder
            step_name = step.get('name', step_id)
            step_name = step_name.replace('{step_number}', str(step_index + 1))

            self.db.update_workflow_status(
                workflow_run_id=workflow_run_id,
                status="processing",
                current_step=step_id,
                current_step_name=step_name
            )

            # Determine module start index
            module_start = current_module_index if step_index == start_step_index else 0

            # Execute modules in step
            result = self._execute_step_modules(
                workflow_run_id=workflow_run_id,
                step=step,
                step_id=step_id,
                module_start=module_start,
                module_outputs=module_outputs,
                services=services,
                config=config,
                workflow_def=workflow_def,
                cancel_event=cancel_event
            )

            if result.status == WorkflowStatus.AWAITING_INPUT:
                return result

            if result.status == WorkflowStatus.ERROR:
                return result

            # Step completed
            self.db.store_event(
                workflow_run_id=workflow_run_id,
                event_type=DbEventType.STEP_COMPLETED,
                step_id=step_id
            )

        # Workflow completed
        self.db.update_workflow_status(workflow_run_id, "completed")
        self.db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.WORKFLOW_COMPLETED
        )

        return WorkflowResponse(
            workflow_run_id=workflow_run_id,
            status=WorkflowStatus.COMPLETED,
            message="Workflow completed successfully",
            result=module_outputs
        )

    def _execute_step_modules(
        self,
        workflow_run_id: str,
        step: Dict,
        step_id: str,
        module_start: int,
        module_outputs: Dict,
        services: Dict,
        config: Dict,
        workflow_def: Dict,
        cancel_event=None
    ) -> WorkflowResponse:
        """Execute modules within a step"""
        modules = step.get('modules', [])
        workflow_dir = services.get('workflow_dir', '.')
        workflow_path = services.get('workflow_path', '')

        # Create state proxy and set step config for $step references
        state_proxy = StateProxy(module_outputs, workflow_run_id, workflow_path)
        state_proxy.set_step_config(step)  # Allow $step.xxx to access step-level config

        # Create parameter resolver (Jinja2 expressions only, $refs resolved at upload)
        resolver = ParameterResolver(
            state_proxy,
            config=config
        )

        # Create context
        workflow_template_name = services.get('workflow_template_name')
        workflow_template_id = services.get('workflow_template_id')
        user_id = services.get('user_id')
        branch_id = services.get('branch_id')
        context = WorkflowExecutionContext(
            workflow_run_id=workflow_run_id,
            db=self.db,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_dir=workflow_dir,
            workflow_path=workflow_path,
            workflow_template_name=workflow_template_name,
            workflow_template_id=workflow_template_id,
            user_id=user_id,
            branch_id=branch_id,
            logger=self.logger
        )
        context.cancel_event = cancel_event  # For streaming cancellation support

        for i in range(module_start, len(modules)):
            module_config = modules[i]
            module_id = module_config.get('module_id')
            module_name = module_config.get('name', module_id)

            context.current_module_name = module_name
            context.current_module_index = i
            context.step_id = step_id
            context.retryable = module_config.get('retryable')

            # Store module started event
            self.db.store_event(
                workflow_run_id=workflow_run_id,
                event_type=DbEventType.MODULE_STARTED,
                step_id=step_id,
                module_name=module_name,
                data={"module_id": module_id}
            )

            try:
                module = self.registry.get_module(module_id)
                raw_inputs = module_config.get('inputs', {}).copy()

                # Extract resolver_schema before resolution (resolver strips it from result)
                resolver_schema = raw_inputs.get('resolver_schema')

                # Resolve inputs - resolver looks for embedded resolver_schema inside inputs
                resolved_inputs = resolver.resolve_with_schema(raw_inputs, module_outputs)

                # Validate inputs
                is_valid, error_msg = module.validate_inputs(resolved_inputs)
                if not is_valid:
                    return WorkflowResponse(
                        workflow_run_id=workflow_run_id,
                        status=WorkflowStatus.ERROR,
                        error=f"Module '{module_id}' validation failed: {sanitize_error_message(str(error_msg))}"
                    )

                # Execute module
                if isinstance(module, InteractiveModule):
                    # Setup addon processor if module supports addons
                    self._setup_addon_processor(module, module_config, resolver, module_outputs, context)

                    # Get interaction request
                    interaction_request = module.get_interaction_request(resolved_inputs, context)

                    # Store interaction requested event with resolved_inputs for later use
                    request_data = self._serialize_interaction_request(interaction_request)
                    request_data['_resolved_inputs'] = resolved_inputs
                    # Include resolver_schema so TUI knows which fields to resolve client-side
                    if resolver_schema:
                        request_data['resolver_schema'] = resolver_schema
                    self.db.store_event(
                        workflow_run_id=workflow_run_id,
                        event_type=DbEventType.INTERACTION_REQUESTED,
                        step_id=step_id,
                        module_name=module_name,
                        data=request_data
                    )

                    self.db.update_workflow_status(
                        workflow_run_id=workflow_run_id,
                        status="awaiting_input",
                        current_module=module_name
                    )

                    return WorkflowResponse(
                        workflow_run_id=workflow_run_id,
                        status=WorkflowStatus.AWAITING_INPUT,
                        message=f"Waiting for input at {module_name}",
                        interaction_request=self._convert_interaction_request(request_data),
                        progress=WorkflowProgress(
                            current_step=step_id,
                            current_module=module_name,
                            step_index=i
                        )
                    )
                else:
                    # Execute executable module
                    outputs = module.execute(resolved_inputs, context)

                # Store outputs
                self._store_module_outputs(
                    workflow_run_id=workflow_run_id,
                    step_id=step_id,
                    module_name=module_name,
                    module_config=module_config,
                    outputs=outputs,
                    module_outputs=module_outputs
                )

            except Exception as e:
                self.logger.error(f"Module {module_id} failed: {e}")
                self.db.store_event(
                    workflow_run_id=workflow_run_id,
                    event_type=DbEventType.MODULE_ERROR,
                    step_id=step_id,
                    module_name=module_name,
                    data={"error": sanitize_error_message(str(e))}
                )
                return WorkflowResponse(
                    workflow_run_id=workflow_run_id,
                    status=WorkflowStatus.ERROR,
                    error=f"Module '{module_id}' failed: {sanitize_error_message(str(e))}"
                )

        return WorkflowResponse(
            workflow_run_id=workflow_run_id,
            status=WorkflowStatus.PROCESSING,
            message=f"Step {step_id} completed"
        )

    def _continue_after_interaction(
        self,
        workflow_run_id: str,
        workflow_def: Dict,
        position: Dict,
        services: Dict,
        module_outputs: Dict,
        interaction_response: InteractionResponseData,
        cancel_event: Union[threading.Event, asyncio.Event] = None
    ) -> WorkflowResponse:
        """Continue execution after receiving interaction response"""
        tc0 = time.time()

        # Find the module that was waiting for input
        last_interaction = self.db.get_latest_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.INTERACTION_REQUESTED
        )
        self.logger.debug(f"[TIMING]   get_latest_event: {(time.time()-tc0)*1000:.0f}ms")

        if not last_interaction:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="No pending interaction found"
            )

        step_id = last_interaction.get('step_id')
        module_name = last_interaction.get('module_name')

        # Find step and module
        steps = workflow_def.get('steps', [])
        config = workflow_def.get('config', {})
        workflow_dir = services.get('workflow_dir', '.')

        step = None
        step_index = 0
        for i, s in enumerate(steps):
            if s.get('step_id') == step_id:
                step = s
                step_index = i
                break

        if not step:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Step '{step_id}' not found"
            )

        # Find module index
        modules = step.get('modules', [])
        module_index = None
        module_config = None
        for i, m in enumerate(modules):
            if m.get('name', m.get('module_id')) == module_name:
                module_index = i
                module_config = m
                break

        if module_index is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Module '{module_name}' not found in step"
            )

        # Create context and resolver
        workflow_path = services.get('workflow_path', '')
        state_proxy = StateProxy(module_outputs, workflow_run_id, workflow_path)
        state_proxy.set_step_config(step)  # Allow $step.xxx to access step-level config
        resolver = ParameterResolver(
            state_proxy,
            config=config
        )

        workflow_template_name = services.get('workflow_template_name')
        workflow_template_id = services.get('workflow_template_id')
        user_id = services.get('user_id')
        branch_id = services.get('branch_id')
        context = WorkflowExecutionContext(
            workflow_run_id=workflow_run_id,
            db=self.db,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_dir=workflow_dir,
            workflow_path=workflow_path,
            workflow_template_name=workflow_template_name,
            workflow_template_id=workflow_template_id,
            user_id=user_id,
            branch_id=branch_id,
            logger=self.logger
        )
        context.current_module_name = module_name
        context.current_module_index = module_index
        context.step_id = step_id
        context.retryable = module_config.get('retryable')
        context.cancel_event = cancel_event  # For streaming cancellation support
        self.logger.info(f"[CANCEL] Set context.cancel_event = {cancel_event}, type={type(cancel_event)}")

        # Execute the interactive module with response
        try:
            tc1 = time.time()
            module_id = module_config.get('module_id')
            module = self.registry.get_module(module_id)
            self.logger.debug(f"[TIMING]   get_module: {(time.time()-tc1)*1000:.0f}ms")

            # Setup addon processor if module supports addons (needed for on_selection callbacks)
            self._setup_addon_processor(module, module_config, resolver, module_outputs, context)

            tc2 = time.time()
            # Use stored resolved_inputs from when interaction was first requested
            # This ensures $state references are resolved correctly
            stored_resolved_inputs = last_interaction.get('data', {}).get('_resolved_inputs')
            if stored_resolved_inputs:
                resolved_inputs = stored_resolved_inputs
                self.logger.debug(f"[TIMING]   using stored resolved_inputs")
            else:
                # Fallback to re-resolving (for backwards compatibility with old events)
                raw_inputs = module_config.get('inputs', {}).copy()
                resolved_inputs = resolver.resolve_with_schema(raw_inputs, module_outputs)
                self.logger.debug(f"[TIMING]   resolve_inputs (fallback): {(time.time()-tc2)*1000:.0f}ms")

            # Convert response to engine format
            engine_response = EngineInteractionResponse(
                interaction_id=last_interaction['data'].get('interaction_id', ''),
                value=interaction_response.value,
                selected_indices=interaction_response.selected_indices,
                selected_options=interaction_response.selected_options,
                custom_value=interaction_response.custom_value,
                cancelled=interaction_response.cancelled,
                retry_requested=interaction_response.retry_requested,
                retry_groups=interaction_response.retry_groups,
                retry_feedback=interaction_response.retry_feedback,
                jump_back_requested=interaction_response.jump_back_requested,
                jump_back_target=interaction_response.jump_back_target,
                # FILE_DOWNLOAD response fields
                file_written=interaction_response.file_written,
                file_path=interaction_response.file_path,
                file_error=interaction_response.file_error,
                # FORM_INPUT response fields
                form_data=interaction_response.form_data,
            )

            tc3 = time.time()
            outputs = module.execute_with_response(resolved_inputs, context, engine_response)
            self.logger.debug(f"[TIMING]   execute_with_response: {(time.time()-tc3)*1000:.0f}ms")
            self.logger.info(f"[MODULE_OUTPUT] {module_name}: {outputs}")

            # Check for retry request in outputs
            if outputs.get('retry_requested'):
                retryable = module_config.get('retryable', {})
                feedback = outputs.get('retry_feedback', '')

                # Find retry option in retryable config
                target_module = None
                default_feedback = ''

                for opt in retryable.get('options', []):
                    if opt.get('mode') == 'retry':
                        target_module = opt.get('target_module')
                        feedback_config = opt.get('feedback', {})
                        default_feedback = feedback_config.get('default_message', '')
                        break

                # If no explicit feedback, use default from config
                if not feedback:
                    feedback = default_feedback

                if target_module:
                    return self.retry(workflow_run_id, target_module, feedback)

            # Check for jump back request in outputs
            if outputs.get('jump_back_requested'):
                jump_target = outputs.get('jump_back_target', '')
                retryable = module_config.get('retryable', {})

                # Find jump option in retryable config
                # TUI sends target_module as jump_back_target, so we match on that
                target_step = None
                target_module = None

                for opt in retryable.get('options', []):
                    if opt.get('mode') == 'jump':
                        # Match on target_module (what TUI sends) or option id
                        if opt.get('target_module') == jump_target or opt.get('id') == jump_target:
                            target_step = opt.get('target_step')
                            target_module = opt.get('target_module')
                            break

                if target_step and target_module:
                    self.logger.info(f"[JUMP_BACK] User requested jump to step={target_step}, module={target_module}")
                    return self.jump(workflow_run_id, target_step, target_module)
                else:
                    self.logger.warning(f"[JUMP_BACK] Jump target '{jump_target}' not found in retryable options")

            # Store outputs
            tc4 = time.time()
            self._store_module_outputs(
                workflow_run_id=workflow_run_id,
                step_id=step_id,
                module_name=module_name,
                module_config=module_config,
                outputs=outputs,
                module_outputs=module_outputs
            )
            self.logger.debug(f"[TIMING]   store_module_outputs: {(time.time()-tc4)*1000:.0f}ms")

        except Exception as e:
            self.logger.error(f"Module execution failed: {e}")
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Module execution failed: {sanitize_error_message(str(e))}"
            )

        # Continue with remaining modules in this step
        tc5 = time.time()
        result = self._execute_step_modules(
            workflow_run_id=workflow_run_id,
            step=step,
            step_id=step_id,
            module_start=module_index + 1,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_def=workflow_def,
            cancel_event=cancel_event
        )
        self.logger.debug(f"[TIMING]   execute_step_modules: {(time.time()-tc5)*1000:.0f}ms")

        # If step completed (PROCESSING status), continue to next steps
        if result.status == WorkflowStatus.PROCESSING:
            # Mark current step as completed
            self.db.store_event(
                workflow_run_id=workflow_run_id,
                event_type=DbEventType.STEP_COMPLETED,
                step_id=step_id
            )

            # Find and execute next steps
            steps = workflow_def.get('steps', [])
            next_step_index = step_index + 1

            if next_step_index < len(steps):
                # Get updated position
                position = self.db.get_workflow_position(workflow_run_id)
                return self._execute_from_position(
                    workflow_run_id=workflow_run_id,
                    workflow_def=workflow_def,
                    position=position,
                    services=services,
                    cancel_event=cancel_event
                )
            else:
                # Workflow completed
                self.db.update_workflow_status(workflow_run_id, "completed")
                self.db.store_event(
                    workflow_run_id=workflow_run_id,
                    event_type=DbEventType.WORKFLOW_COMPLETED
                )
                return WorkflowResponse(
                    workflow_run_id=workflow_run_id,
                    status=WorkflowStatus.COMPLETED,
                    message="Workflow completed successfully",
                    result=module_outputs
                )

        return result

    def _execute_from_module(
        self,
        workflow_run_id: str,
        workflow_def: Dict,
        step_id: str,
        module_index: int,
        services: Dict,
        retry_context: Dict = None
    ) -> WorkflowResponse:
        """Execute from a specific module (for retry)"""
        steps = workflow_def.get('steps', [])
        config = workflow_def.get('config', {})
        workflow_dir = services.get('workflow_dir', '.')

        # Find step
        step = None
        for s in steps:
            if s.get('step_id') == step_id:
                step = s
                break

        if not step:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"Step '{step_id}' not found"
            )

        # Get module outputs and inject retry context
        module_outputs = self.db.get_module_outputs(workflow_run_id)

        if retry_context:
            # Pass conversation history for multi-turn retry context
            conversation_history = retry_context.get('conversation_history', [])
            feedback = retry_context.get('feedback')

            if conversation_history:
                # Store full conversation history
                module_outputs['_retry_conversation_history'] = conversation_history
            if feedback:
                # Store latest feedback for backwards compatibility
                module_outputs['_retry_feedback'] = feedback

        # Execute from module
        return self._execute_step_modules(
            workflow_run_id=workflow_run_id,
            step=step,
            step_id=step_id,
            module_start=module_index,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_def=workflow_def
        )

    def _store_module_outputs(
        self,
        workflow_run_id: str,
        step_id: str,
        module_name: str,
        module_config: Dict,
        outputs: Dict,
        module_outputs: Dict
    ):
        """Store module outputs to DB and update module_outputs dict"""
        # Map outputs to state
        output_mapping = module_config.get('outputs_to_state', {})
        state_mapped = {}
        for module_output_key, state_key in output_mapping.items():
            value = self._get_nested_value(outputs, module_output_key)
            module_outputs[state_key] = value
            state_mapped[state_key] = value
            # Debug logging for aesthetic selections
            if state_key == 'aesthetic_selections':
                self.logger.info(f"[STORE_OUTPUT] Storing {state_key}: type={type(value).__name__}, len={len(value) if isinstance(value, list) else 'N/A'}")
                if isinstance(value, list) and len(value) > 0:
                    first = value[0]
                    self.logger.info(f"[STORE_OUTPUT] First item type={type(first).__name__}, keys={list(first.keys()) if isinstance(first, dict) else 'N/A'}")
                    if isinstance(first, dict) and 'aesthetic' in first:
                        self.logger.info(f"[STORE_OUTPUT] First item aesthetic: {first['aesthetic']}")

        # Store event with both raw outputs and state mappings
        event_data = outputs.copy()
        event_data['_state_mapped'] = state_mapped

        self.db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.MODULE_COMPLETED,
            step_id=step_id,
            module_name=module_name,
            data=event_data
        )

    def _get_nested_value(self, obj: Dict, path: str) -> Any:
        """Get value from nested dict using dot notation"""
        keys = path.split('.')
        value = obj
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
        return value

    def _find_module_in_workflow(
        self,
        workflow_def: Dict,
        module_name: str
    ) -> Tuple[Optional[str], int]:
        """Find step_id and module_index for a module by name"""
        for step in workflow_def.get('steps', []):
            step_id = step.get('step_id')
            for i, module in enumerate(step.get('modules', [])):
                if module.get('name') == module_name or module.get('module_id') == module_name:
                    return step_id, i
        return None, 0

    def _serialize_interaction_request(self, request: EngineInteractionRequest) -> Dict:
        """Convert engine InteractionRequest to serializable dict"""
        return {
            "interaction_id": request.interaction_id,
            "interaction_type": request.interaction_type.value,
            "title": request.title,
            "prompt": request.prompt,
            "description": request.description,
            "options": [
                {
                    "id": opt.id,
                    "label": opt.label,
                    "description": opt.description,
                    "metadata": opt.metadata
                }
                for opt in request.options
            ],
            "min_selections": request.min_selections,
            "max_selections": request.max_selections,
            "allow_custom": request.allow_custom,
            "default_selection": request.default_selection,
            "groups": request.groups,
            "display_data": request.display_data,
            "multiline": request.multiline,
            "placeholder": request.placeholder,
            "default_value": request.default_value,
            "allow_empty": request.allow_empty,
            "context": request.context,
            "extra_options": [
                {
                    "id": opt.id,
                    "label": opt.label,
                    "description": opt.description,
                    "metadata": opt.metadata
                }
                for opt in request.extra_options
            ],
            # FILE_DOWNLOAD fields
            "file_content": request.file_content,
            "file_name": request.file_name,
            "file_content_type": request.file_content_type,
            "file_destination": request.file_destination,
        }

    def _convert_interaction_request(self, data: Dict) -> ApiInteractionRequest:
        """Convert dict to API InteractionRequest model"""
        return ApiInteractionRequest(
            interaction_id=data.get("interaction_id", ""),
            interaction_type=ApiInteractionType(data.get("interaction_type", "text_input")),
            title=data.get("title", ""),
            prompt=data.get("prompt", ""),
            description=data.get("description", ""),
            options=[
                ApiSelectOption(**opt) for opt in data.get("options", [])
            ],
            min_selections=data.get("min_selections", 1),
            max_selections=data.get("max_selections", 1),
            allow_custom=data.get("allow_custom", False),
            default_selection=data.get("default_selection"),
            groups=data.get("groups", {}),
            display_data=data.get("display_data", {}),
            multiline=data.get("multiline", False),
            placeholder=data.get("placeholder", ""),
            default_value=data.get("default_value", ""),
            allow_empty=data.get("allow_empty", False),
            context=data.get("context", {}),
            extra_options=[
                ApiSelectOption(**opt) for opt in data.get("extra_options", [])
            ],
            # FILE_DOWNLOAD fields
            file_content=data.get("file_content"),
            file_name=data.get("file_name", ""),
            file_content_type=data.get("file_content_type", "text"),
            file_destination=data.get("file_destination", "root"),
            # FORM_INPUT fields
            form_schema=data.get("form_schema", {}),
            form_type=data.get("form_type", ""),
            form_defaults=data.get("form_defaults", []),
        )

    def _build_progress(self, workflow_def: Dict, position: Dict) -> WorkflowProgress:
        """Build progress info from workflow and position"""
        steps = workflow_def.get('steps', [])
        return WorkflowProgress(
            current_step=position.get('current_step'),
            completed_steps=position.get('completed_steps', []),
            total_steps=len(steps),
            step_index=len(position.get('completed_steps', []))
        )

    def _get_workflow_def(self, workflow: Dict) -> Optional[Dict[str, Any]]:
        """
        Get workflow definition from database.

        First checks for an active run resolution (created when workflow starts with capabilities).
        If found, uses the flattened workflow from that resolution via a single aggregation pipeline.
        Otherwise falls back to the latest workflow version.

        Args:
            workflow: Workflow document from database

        Returns:
            Resolved workflow definition or None if not found
        """
        workflow_run_id = workflow.get('workflow_run_id')
        workflow_template_name = workflow.get('workflow_template_name')
        user_id = workflow.get('user_id')

        if not workflow_template_name or not user_id:
            self.logger.error(f"[GET_WORKFLOW_DEF] Missing workflow_template_name or user_id")
            return None

        # First, check if there's an active run resolution for this workflow run
        if workflow_run_id:
            result = self.db.get_flattened_workflow_for_run(workflow_run_id)
            if result and result.get('resolved_workflow'):
                self.logger.debug(
                    f"[GET_WORKFLOW_DEF] Using flattened workflow from run resolution: "
                    f"paths={result.get('selected_paths', {})}"
                )
                return result['resolved_workflow']

        # Fall back to latest version (for workflows without capability-based resolution)
        version = self.db.get_latest_workflow_version(workflow_template_name, user_id)
        if version and version.get('resolved_workflow'):
            self.logger.debug(f"[GET_WORKFLOW_DEF] Using latest workflow version (no active run resolution)")
            return version['resolved_workflow']

        self.logger.error(f"[GET_WORKFLOW_DEF] No resolved workflow found for template: {workflow_template_name}")
        return None

    def _rebuild_services(self, workflow: Dict, workflow_def: Dict[str, Any]) -> Dict:
        """
        Rebuild services dict from workflow metadata and definition.

        Args:
            workflow: Workflow document from database
            workflow_def: Resolved workflow definition

        Returns:
            Services dictionary for module execution
        """
        workflow_run_id = workflow.get('workflow_run_id', '')
        project_name = workflow.get('project_name', '')
        user_id = workflow.get('user_id', '')
        branch_id = workflow.get('current_branch_id', '')
        self.logger.info(f"[REBUILD] project_name from workflow: {project_name}, branch_id: {branch_id}")

        # Get workflow_template_name from the resolved workflow definition
        workflow_template_name = workflow_def.get('workflow_id')
        if not workflow_template_name:
            raise ValueError("Workflow definition missing 'workflow_id' field")

        # Get workflow_template_id for db.query context filtering
        template = self.db.get_workflow_template_by_name(workflow_template_name, user_id)
        workflow_template_id = template['workflow_template_id'] if template else None

        # Get ai_config from stored workflow document
        ai_config = workflow.get('ai_config', {})
        self.logger.info(f"[REBUILD] ai_config from workflow: model={ai_config.get('model')}, "
                        f"has_api_key={bool(ai_config.get('openai_api_key') or ai_config.get('anthropic_api_key') or ai_config.get('api_key'))}")

        # Set API keys in environment if provided
        if ai_config.get('api_key'):
            provider = ai_config.get('provider', 'openai')
            if provider == 'openai':
                ai_config['openai_api_key'] = ai_config['api_key']
                os.environ['OPENAI_API_KEY'] = ai_config['api_key']
            elif provider == 'anthropic':
                ai_config['anthropic_api_key'] = ai_config['api_key']
                os.environ['ANTHROPIC_API_KEY'] = ai_config['api_key']

        return {
            'ai_config': ai_config,
            'workflow_run_id': workflow_run_id,  # For storing files in DB
            'project_name': project_name,  # User-provided project identifier
            'workflow_template_name': workflow_template_name,  # Stable name for history tracking
            'workflow_template_id': workflow_template_id,  # DB ID for db.query context filtering
            'user_id': user_id,  # User ID for multi-tenant scoping
            'branch_id': branch_id,  # Current branch for file isolation
            'session_timestamp': datetime.now().strftime('%Y%m%d_%H%M%S'),
        }

    def _is_retry_response(self, response: InteractionResponseData) -> bool:
        """Check if response indicates a retry request"""
        # Check selected options for retry
        for opt in response.selected_options:
            if opt.get('metadata', {}).get('is_retry'):
                return True
            if opt.get('id') == 'retry':
                return True

        # If no options selected but custom_value provided, treat as retry with feedback
        if not response.selected_options and response.custom_value:
            return True

        return False

    def _handle_retry_from_response(
        self,
        workflow_run_id: str,
        workflow: Dict,
        response: InteractionResponseData
    ) -> WorkflowResponse:
        """Handle retry when user selects retry option in interaction"""
        # Get the interaction that prompted this
        last_interaction = self.db.get_latest_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.INTERACTION_REQUESTED
        )

        if not last_interaction:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="No interaction context for retry"
            )

        module_name = last_interaction.get('module_name')

        # Get workflow definition from database
        workflow_def = self._get_workflow_def(workflow)
        if workflow_def is None:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error="Workflow definition not found in database"
            )

        # Find the module's retryable config
        target_module = None
        default_feedback = ""
        for step in workflow_def.get('steps', []):
            for module in step.get('modules', []):
                if module.get('name') == module_name:
                    retryable = module.get('retryable', {})
                    for opt in retryable.get('options', []):
                        if opt.get('mode') == 'retry':
                            target_module = opt.get('target_module')
                            feedback_config = opt.get('feedback', {})
                            default_feedback = feedback_config.get('default_message', '')
                            break
                    break

        if not target_module:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                error=f"No retry target configured for {module_name}"
            )

        # Extract feedback from response if available, fall back to default
        feedback = response.custom_value or default_feedback

        return self.retry(workflow_run_id, target_module, feedback)
