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
import concurrent.futures
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple, Union

# SSE intervals - configurable via environment variables
PROGRESS_INTERVAL = float(os.environ.get("PROGRESS_INTERVAL", "0.1"))  # SSE progress event rate
POLL_INTERVAL = float(os.environ.get("POLL_INTERVAL", "0.05"))  # SSE loop sleep/poll rate

from .database_provider import DatabaseProvider, EventType
import asyncio
from .models import (
    WorkflowStatus,
    WorkflowResponse,
    WorkflowProgress,
    InteractionRequest,
    InteractionResponseData,
    SelectOption,
    InteractionType,
    SSEEvent,
    SSEEventType,
)

# Import engine components
import sys
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

from engine.module_registry import ModuleRegistry
from engine.parameter_resolver import ParameterResolver
from engine.module_interface import (
    InteractiveModule,
    ExecutableModule,
    InteractionRequest as EngineInteractionRequest,
    InteractionResponse as EngineInteractionResponse,
    SelectOption as EngineSelectOption,
)


class WorkflowExecutionContext:
    """
    Minimal execution context for modules.

    Unlike the old ExecutionContext, this doesn't hold persistent state.
    State access is proxied through methods that read from module_outputs.
    """

    def __init__(
        self,
        workflow_id: str,
        db: DatabaseProvider,
        module_outputs: Dict[str, Any],
        services: Dict[str, Any],
        config: Dict[str, Any],
        workflow_dir: str,
        workflow_path: str = None,
        logger: logging.Logger = None
    ):
        self.workflow_id = workflow_id
        self.db = db
        self._module_outputs = module_outputs
        self.services = services
        self.config = config
        self.workflow_dir = workflow_dir
        self.workflow_path = workflow_path or workflow_dir
        self.logger = logger or logging.getLogger('workflow')
        self.current_module_name = None
        self.current_module_index = None
        self.step_id = None
        self.router = None  # No router in API mode
        self.retryable = None  # Module's retryable config
        self.cancel_event = None  # threading.Event for cancellation support (thread-safe)

        # Create a state proxy that modules can use - use workflow_path for option usage tracking
        self.state = StateProxy(module_outputs, workflow_id, workflow_path or workflow_dir)

    def get_service(self, name: str) -> Any:
        if name not in self.services:
            raise KeyError(f"Service '{name}' not found")
        return self.services[name]

    def has_service(self, name: str) -> bool:
        return name in self.services

    def get_config(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)


class StateProxy:
    """
    Proxy for state access that reads from module_outputs.

    Modules expect a state object with get/set/has/delete methods.
    This proxy provides that interface while keeping state in module_outputs.
    """

    def __init__(
        self,
        module_outputs: Dict[str, Any],
        workflow_id: str,
        workflow_path: str = None
    ):
        self._outputs = module_outputs
        self._workflow_id = workflow_id
        self._workflow_path = workflow_path
        self._step_config = {}  # Current step's configuration
        self._step_outputs = {}  # Outputs from completed steps

    def set_step_config(self, step_config: Dict[str, Any]):
        """Set current step configuration for $step references"""
        self._step_config = step_config or {}

    def get_step_config(self) -> Dict[str, Any]:
        """Get current step configuration for $step references"""
        return self._step_config

    def get_step_output(self, step_id: str) -> Any:
        """Get output from a completed step (for $step.step_id.key)"""
        # First check step_outputs, then check _step_config for current step
        if step_id in self._step_outputs:
            return self._step_outputs.get(step_id)
        # For current step, return step config
        return self._step_config.get(step_id)

    def get_all_step_outputs(self) -> Dict[str, Any]:
        """Get all step outputs"""
        return dict(self._step_outputs)

    @property
    def workflow_path(self) -> str:
        """Get workflow path for usage history"""
        return self._workflow_path

    def get(self, key: str, default: Any = None) -> Any:
        return self._outputs.get(key, default)

    def set(self, key: str, value: Any):
        self._outputs[key] = value

    def has(self, key: str) -> bool:
        return key in self._outputs

    def delete(self, key: str):
        if key in self._outputs:
            del self._outputs[key]

    def save_step_output(self, step_id: str, outputs: Dict[str, Any]):
        """Called at end of step - we store in DB via events instead"""
        pass  # Handled by processor storing MODULE_COMPLETED events

    def get_all_state(self) -> Dict[str, Any]:
        """Return all state as a dictionary"""
        return dict(self._outputs)


class WorkflowProcessor:
    """
    Stateless workflow processor.

    Each method call:
    1. Loads context from database
    2. Processes until interaction needed or completion
    3. Stores events in database
    4. Returns response
    """

    def __init__(self, db: DatabaseProvider):
        self.db = db
        self.registry = ModuleRegistry()
        self.registry.discover_modules()
        self.logger = logging.getLogger('workflow.processor')

    def start_workflow(
        self,
        project_path: str,
        workflow_path: str,
        workflow_name: str = "default",
        ai_config: Dict[str, Any] = None,
        ai_config_path: str = None,
        force_new: bool = False
    ) -> WorkflowResponse:
        """
        Start or resume a workflow.

        Args:
            project_path: Path to project folder
            workflow_path: Path to workflow JSON
            workflow_name: Workflow identifier
            ai_config: AI configuration
            ai_config_path: Path to AI config file (stored for resume)
            force_new: Force new workflow even if one exists

        Returns:
            WorkflowResponse with status and optional interaction request
        """
        # Resolve workflow path to absolute
        workflow_path = os.path.abspath(workflow_path)

        # Check for existing workflow
        if force_new:
            existing = self.db.get_workflow_by_project(project_path)
            if existing:
                self.db.reset_workflow(existing["workflow_id"])
                workflow_id = existing["workflow_id"]
                is_new = False
            else:
                workflow_id, is_new = self.db.get_or_create_workflow(
                    project_path, workflow_name, workflow_path
                )
        else:
            workflow_id, is_new = self.db.get_or_create_workflow(
                project_path, workflow_name, workflow_path
            )

        # Store ai_config_path in workflow document for resume
        if ai_config_path:
            self.db.workflows.update_one(
                {"workflow_id": workflow_id},
                {"$set": {"ai_config_path": ai_config_path}}
            )

        # Load workflow definition
        try:
            workflow_def = self._load_workflow(workflow_path)
        except Exception as e:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"Failed to load workflow: {str(e)}"
            )

        # Setup services
        services = {
            'ai_config': ai_config or {},
            'project_folder': project_path,
            'ws_folder': os.path.join(project_path, 'ws'),
            'workflow_dir': os.path.dirname(os.path.abspath(workflow_path)),
            'workflow_path': os.path.abspath(workflow_path),
            'session_timestamp': datetime.now().strftime('%Y%m%d_%H%M%S'),
        }

        # Ensure ws folder exists
        os.makedirs(services['ws_folder'], exist_ok=True)

        # Get current position
        position = self.db.get_workflow_position(workflow_id)

        self.logger.info(f"[RESUME] Position: current_step={position.get('current_step')}, "
                        f"completed_steps={position.get('completed_steps')}, "
                        f"current_module_index={position.get('current_module_index')}, "
                        f"has_pending_interaction={position['pending_interaction'] is not None}")

        if position['pending_interaction']:
            # There's a pending interaction - return it
            self.logger.info(f"[RESUME] Returning pending interaction")
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.AWAITING_INPUT,
                message="Pending interaction",
                interaction_request=self._convert_interaction_request(
                    position['pending_interaction']
                ),
                progress=self._build_progress(workflow_def, position)
            )

        self.logger.info(f"[RESUME] No pending interaction, executing from position")
        # Execute workflow from current position
        return self._execute_from_position(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            position=position,
            services=services
        )

    def respond(
        self,
        workflow_id: str,
        interaction_id: str,
        response: InteractionResponseData
    ) -> WorkflowResponse:
        """
        Process user response to an interaction.

        Args:
            workflow_id: Workflow ID
            interaction_id: Interaction ID being responded to
            response: User's response data

        Returns:
            WorkflowResponse with next status
        """
        import time
        t0 = time.time()

        # Get workflow info
        workflow = self.db.get_workflow(workflow_id)
        self.logger.info(f"[TIMING] get_workflow: {(time.time()-t0)*1000:.0f}ms")
        if not workflow:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        # Store response event
        t1 = time.time()
        self.db.store_event(
            workflow_id=workflow_id,
            event_type=EventType.INTERACTION_RESPONSE,
            data={
                "interaction_id": interaction_id,
                "response": response.model_dump()
            }
        )
        self.logger.info(f"[TIMING] store_event: {(time.time()-t1)*1000:.0f}ms")

        # Check if this is a retry request
        if self._is_retry_response(response):
            return self._handle_retry_from_response(workflow_id, workflow, response)

        # Load workflow definition
        t2 = time.time()
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)
        self.logger.info(f"[TIMING] load_workflow: {(time.time()-t2)*1000:.0f}ms")

        # Get position and rebuild services
        t3 = time.time()
        position = self.db.get_workflow_position(workflow_id)
        self.logger.info(f"[TIMING] get_workflow_position: {(time.time()-t3)*1000:.0f}ms")
        services = self._rebuild_services(workflow)

        # Get module outputs from DB
        t4 = time.time()
        module_outputs = self.db.get_module_outputs(workflow_id)
        self.logger.info(f"[TIMING] get_module_outputs: {(time.time()-t4)*1000:.0f}ms")

        # Find the module that requested this interaction and continue
        t5 = time.time()
        result = self._continue_after_interaction(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            position=position,
            services=services,
            module_outputs=module_outputs,
            interaction_response=response
        )
        self.logger.info(f"[TIMING] continue_after_interaction: {(time.time()-t5)*1000:.0f}ms")
        self.logger.info(f"[TIMING] TOTAL respond: {(time.time()-t0)*1000:.0f}ms")

        return result

    def retry(
        self,
        workflow_id: str,
        target_module: str,
        feedback: Optional[str] = None
    ) -> WorkflowResponse:
        """
        Retry a module with optional feedback.

        Args:
            workflow_id: Workflow ID
            target_module: Module to re-execute
            feedback: Optional user feedback

        Returns:
            WorkflowResponse with status
        """
        workflow = self.db.get_workflow(workflow_id)
        if not workflow:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        # Store retry event
        self.db.store_event(
            workflow_id=workflow_id,
            event_type=EventType.RETRY_REQUESTED,
            data={
                "target_module": target_module,
                "feedback": feedback
            }
        )

        # Load workflow and find target module
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)

        # Find the step and module index for target
        step_id, module_index = self._find_module_in_workflow(workflow_def, target_module)

        if step_id is None:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"Target module '{target_module}' not found"
            )

        # Get previous response and build retry context
        retry_context = self.db.get_retry_context(workflow_id, target_module)

        # Rebuild services
        services = self._rebuild_services(workflow)

        # Execute from target module with retry context
        return self._execute_from_module(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            step_id=step_id,
            module_index=module_index,
            services=services,
            retry_context=retry_context
        )

    def jump(
        self,
        workflow_id: str,
        target_step: str,
        target_module: str
    ) -> WorkflowResponse:
        """
        Jump to a specific step/module in the workflow by creating a new branch.

        Unlike retry, this creates a new branch that forks from just before the
        target module. All state after the fork point is discarded on the new branch.

        Args:
            workflow_id: Workflow ID
            target_step: Step to jump to
            target_module: Module within the step to start from

        Returns:
            WorkflowResponse with status
        """
        workflow = self.db.get_workflow(workflow_id)
        if not workflow:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error="Workflow not found"
            )

        self.logger.info(f"[JUMP] Jumping to step={target_step}, module={target_module}")

        # Load workflow definition first to validate target exists
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)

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
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"Target module '{target_module}' not found in step '{target_step}'"
            )

        # Create new branch forking from just before the target module
        # This invalidates all state from the target module onwards
        try:
            new_branch_id = self.db.jump_to_module(
                workflow_id=workflow_id,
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
            workflow_id=workflow_id,
            event_type=EventType.JUMP_REQUESTED,
            data={
                "target_step": target_step,
                "target_module": target_module,
                "new_branch_id": new_branch_id
            }
        )

        # Rebuild services
        services = self._rebuild_services(workflow)

        # Execute from target step/module (no retry context - clean jump)
        return self._execute_from_module(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            step_id=target_step,
            module_index=module_index,
            services=services,
            retry_context=None
        )

    def get_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow status"""
        workflow = self.db.get_workflow(workflow_id)
        if not workflow:
            return None

        position = self.db.get_workflow_position(workflow_id)

        return {
            "workflow_id": workflow_id,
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

    def _load_workflow(self, path: str) -> Dict[str, Any]:
        """Load workflow JSON with step resolution"""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Workflow not found: {path}")

        with open(path, 'r', encoding='utf-8') as f:
            workflow = json.load(f)

        workflow_dir = os.path.dirname(os.path.abspath(path))
        return self._resolve_step_references(workflow, workflow_dir)

    def _resolve_step_references(self, workflow: Dict, workflow_dir: str) -> Dict:
        """Resolve $ref in steps array"""
        steps = workflow.get('steps', [])
        resolved = []

        for step in steps:
            if isinstance(step, dict) and '$ref' in step:
                step_path = os.path.join(workflow_dir, step['$ref'])
                with open(step_path, 'r', encoding='utf-8') as f:
                    step_content = json.load(f)
                # Adjust paths in step
                step_rel_dir = os.path.dirname(step['$ref'])
                if step_rel_dir:
                    step_content = self._adjust_ref_paths(step_content, step_rel_dir)
                resolved.append(step_content)
            else:
                resolved.append(step)

        workflow['steps'] = resolved
        return workflow

    def _adjust_ref_paths(self, obj: Any, prefix: str) -> Any:
        """Recursively adjust $ref paths"""
        if isinstance(obj, dict):
            result = {}
            for k, v in obj.items():
                if k == '$ref' and isinstance(v, str) and not v.startswith('$'):
                    result[k] = os.path.join(prefix, v).replace('\\', '/')
                else:
                    result[k] = self._adjust_ref_paths(v, prefix)
            return result
        elif isinstance(obj, list):
            return [self._adjust_ref_paths(item, prefix) for item in obj]
        return obj

    def _execute_from_position(
        self,
        workflow_id: str,
        workflow_def: Dict,
        position: Dict,
        services: Dict,
        cancel_event=None
    ) -> WorkflowResponse:
        """Execute workflow from current position until interaction or completion"""
        steps = workflow_def.get('steps', [])
        config = workflow_def.get('config', {})

        # Load all module outputs from DB
        module_outputs = self.db.get_module_outputs(workflow_id)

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
                workflow_id=workflow_id,
                event_type=EventType.STEP_STARTED,
                step_id=step_id
            )

            # Get step name, replacing {step_number} placeholder
            step_name = step.get('name', step_id)
            step_name = step_name.replace('{step_number}', str(step_index + 1))

            self.db.update_workflow_status(
                workflow_id=workflow_id,
                status="processing",
                current_step=step_id,
                current_step_name=step_name
            )

            # Determine module start index
            module_start = current_module_index if step_index == start_step_index else 0

            # Execute modules in step
            result = self._execute_step_modules(
                workflow_id=workflow_id,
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
                workflow_id=workflow_id,
                event_type=EventType.STEP_COMPLETED,
                step_id=step_id
            )

        # Workflow completed
        self.db.update_workflow_status(workflow_id, "completed")
        self.db.store_event(
            workflow_id=workflow_id,
            event_type=EventType.WORKFLOW_COMPLETED
        )

        return WorkflowResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.COMPLETED,
            message="Workflow completed successfully",
            result=module_outputs
        )

    def _execute_step_modules(
        self,
        workflow_id: str,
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
        state_proxy = StateProxy(module_outputs, workflow_id, workflow_path)
        state_proxy.set_step_config(step)  # Allow $step.xxx to access step-level config

        # Create parameter resolver
        resolver = ParameterResolver(
            state_proxy,
            base_dir=workflow_dir,
            config=config
        )

        # Create context
        context = WorkflowExecutionContext(
            workflow_id=workflow_id,
            db=self.db,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_dir=workflow_dir,
            workflow_path=workflow_path,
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
                workflow_id=workflow_id,
                event_type=EventType.MODULE_STARTED,
                step_id=step_id,
                module_name=module_name,
                data={"module_id": module_id}
            )

            try:
                module = self.registry.get_module(module_id)
                raw_inputs = module_config.get('inputs', {}).copy()

                # Resolve inputs
                resolved_inputs = resolver.resolve(raw_inputs, module_outputs)

                # Validate inputs
                is_valid, error_msg = module.validate_inputs(resolved_inputs)
                if not is_valid:
                    return WorkflowResponse(
                        workflow_id=workflow_id,
                        status=WorkflowStatus.ERROR,
                        error=f"Module '{module_id}' validation failed: {error_msg}"
                    )

                # Execute module
                if isinstance(module, InteractiveModule):
                    # Get interaction request
                    interaction_request = module.get_interaction_request(resolved_inputs, context)

                    # Store interaction requested event with resolved_inputs for later use
                    request_data = self._serialize_interaction_request(interaction_request)
                    request_data['_resolved_inputs'] = resolved_inputs
                    self.db.store_event(
                        workflow_id=workflow_id,
                        event_type=EventType.INTERACTION_REQUESTED,
                        step_id=step_id,
                        module_name=module_name,
                        data=request_data
                    )

                    self.db.update_workflow_status(
                        workflow_id=workflow_id,
                        status="awaiting_input",
                        current_module=module_name
                    )

                    return WorkflowResponse(
                        workflow_id=workflow_id,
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
                    workflow_id=workflow_id,
                    step_id=step_id,
                    module_name=module_name,
                    module_config=module_config,
                    outputs=outputs,
                    module_outputs=module_outputs
                )

            except Exception as e:
                self.logger.error(f"Module {module_id} failed: {e}")
                self.db.store_event(
                    workflow_id=workflow_id,
                    event_type=EventType.MODULE_ERROR,
                    step_id=step_id,
                    module_name=module_name,
                    data={"error": str(e)}
                )
                return WorkflowResponse(
                    workflow_id=workflow_id,
                    status=WorkflowStatus.ERROR,
                    error=f"Module '{module_id}' failed: {str(e)}"
                )

        return WorkflowResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.PROCESSING,
            message=f"Step {step_id} completed"
        )

    def _continue_after_interaction(
        self,
        workflow_id: str,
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
            workflow_id=workflow_id,
            event_type=EventType.INTERACTION_REQUESTED
        )
        self.logger.info(f"[TIMING]   get_latest_event: {(time.time()-tc0)*1000:.0f}ms")

        if not last_interaction:
            return WorkflowResponse(
                workflow_id=workflow_id,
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
                workflow_id=workflow_id,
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
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"Module '{module_name}' not found in step"
            )

        # Create context and resolver
        workflow_path = services.get('workflow_path', '')
        state_proxy = StateProxy(module_outputs, workflow_id, workflow_path)
        state_proxy.set_step_config(step)  # Allow $step.xxx to access step-level config
        resolver = ParameterResolver(
            state_proxy,
            base_dir=workflow_dir,
            config=config
        )

        context = WorkflowExecutionContext(
            workflow_id=workflow_id,
            db=self.db,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_dir=workflow_dir,
            workflow_path=workflow_path,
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
            self.logger.info(f"[TIMING]   get_module: {(time.time()-tc1)*1000:.0f}ms")

            tc2 = time.time()
            # Use stored resolved_inputs from when interaction was first requested
            # This ensures $state references are resolved correctly
            stored_resolved_inputs = last_interaction.get('data', {}).get('_resolved_inputs')
            if stored_resolved_inputs:
                resolved_inputs = stored_resolved_inputs
                self.logger.info(f"[TIMING]   using stored resolved_inputs")
            else:
                # Fallback to re-resolving (for backwards compatibility with old events)
                raw_inputs = module_config.get('inputs', {}).copy()
                resolved_inputs = resolver.resolve(raw_inputs, module_outputs)
                self.logger.info(f"[TIMING]   resolve_inputs (fallback): {(time.time()-tc2)*1000:.0f}ms")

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
                jump_back_requested=interaction_response.jump_back_requested,
                jump_back_target=interaction_response.jump_back_target
            )

            tc3 = time.time()
            outputs = module.execute_with_response(resolved_inputs, context, engine_response)
            self.logger.info(f"[TIMING]   execute_with_response: {(time.time()-tc3)*1000:.0f}ms")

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
                    return self.retry(workflow_id, target_module, feedback)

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
                    return self.jump(workflow_id, target_step, target_module)
                else:
                    self.logger.warning(f"[JUMP_BACK] Jump target '{jump_target}' not found in retryable options")

            # Store outputs
            tc4 = time.time()
            self._store_module_outputs(
                workflow_id=workflow_id,
                step_id=step_id,
                module_name=module_name,
                module_config=module_config,
                outputs=outputs,
                module_outputs=module_outputs
            )
            self.logger.info(f"[TIMING]   store_module_outputs: {(time.time()-tc4)*1000:.0f}ms")

        except Exception as e:
            self.logger.error(f"Module execution failed: {e}")
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=str(e)
            )

        # Continue with remaining modules in this step
        tc5 = time.time()
        result = self._execute_step_modules(
            workflow_id=workflow_id,
            step=step,
            step_id=step_id,
            module_start=module_index + 1,
            module_outputs=module_outputs,
            services=services,
            config=config,
            workflow_def=workflow_def,
            cancel_event=cancel_event
        )
        self.logger.info(f"[TIMING]   execute_step_modules: {(time.time()-tc5)*1000:.0f}ms")

        # If step completed (PROCESSING status), continue to next steps
        if result.status == WorkflowStatus.PROCESSING:
            # Mark current step as completed
            self.db.store_event(
                workflow_id=workflow_id,
                event_type=EventType.STEP_COMPLETED,
                step_id=step_id
            )

            # Find and execute next steps
            steps = workflow_def.get('steps', [])
            next_step_index = step_index + 1

            if next_step_index < len(steps):
                # Get updated position
                position = self.db.get_workflow_position(workflow_id)
                return self._execute_from_position(
                    workflow_id=workflow_id,
                    workflow_def=workflow_def,
                    position=position,
                    services=services,
                    cancel_event=cancel_event
                )
            else:
                # Workflow completed
                self.db.update_workflow_status(workflow_id, "completed")
                self.db.store_event(
                    workflow_id=workflow_id,
                    event_type=EventType.WORKFLOW_COMPLETED
                )
                return WorkflowResponse(
                    workflow_id=workflow_id,
                    status=WorkflowStatus.COMPLETED,
                    message="Workflow completed successfully",
                    result=module_outputs
                )

        return result

    def _execute_from_module(
        self,
        workflow_id: str,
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
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"Step '{step_id}' not found"
            )

        # Get module outputs and inject retry context
        module_outputs = self.db.get_module_outputs(workflow_id)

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
            workflow_id=workflow_id,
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
        workflow_id: str,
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

        # Store event with both raw outputs and state mappings
        event_data = outputs.copy()
        event_data['_state_mapped'] = state_mapped

        self.db.store_event(
            workflow_id=workflow_id,
            event_type=EventType.MODULE_COMPLETED,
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
            ]
        }

    def _convert_interaction_request(self, data: Dict) -> InteractionRequest:
        """Convert dict to API InteractionRequest model"""
        return InteractionRequest(
            interaction_id=data.get("interaction_id", ""),
            interaction_type=InteractionType(data.get("interaction_type", "text_input")),
            title=data.get("title", ""),
            prompt=data.get("prompt", ""),
            description=data.get("description", ""),
            options=[
                SelectOption(**opt) for opt in data.get("options", [])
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
                SelectOption(**opt) for opt in data.get("extra_options", [])
            ]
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

    def _get_workflow_path(self, workflow: Dict) -> str:
        """Get workflow path from workflow metadata"""
        workflow_path = workflow.get('workflow_path')
        if workflow_path:
            return workflow_path
        raise ValueError("Workflow path not stored in database. Please restart the workflow.")

    def _rebuild_services(self, workflow: Dict) -> Dict:
        """Rebuild services dict from workflow metadata"""
        project_path = workflow.get('project_path', '')
        self.logger.info(f"[REBUILD] project_path from workflow: {project_path}")
        workflow_path = self._get_workflow_path(workflow)

        # Reload ai_config from stored path (using _load_ai_config to handle api_key_file)
        ai_config = {}
        ai_config_path = workflow.get('ai_config_path')
        self.logger.info(f"[REBUILD] ai_config_path from workflow: {ai_config_path}")
        if ai_config_path and os.path.exists(ai_config_path):
            try:
                from .workflow_api import _load_ai_config
                ai_config = _load_ai_config(ai_config_path)
                self.logger.info(f"[REBUILD] Loaded ai_config: model={ai_config.get('model')}, has_api_key={bool(ai_config.get('openai_api_key') or ai_config.get('anthropic_api_key'))}")
            except Exception as e:
                self.logger.warning(f"Failed to reload ai_config from {ai_config_path}: {e}")
        else:
            self.logger.warning(f"[REBUILD] ai_config_path not found or doesn't exist: {ai_config_path}")

        return {
            'ai_config': ai_config,
            'project_folder': project_path,
            'ws_folder': os.path.join(project_path, 'ws'),
            'workflow_dir': os.path.dirname(workflow_path),
            'workflow_path': workflow_path,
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
        workflow_id: str,
        workflow: Dict,
        response: InteractionResponseData
    ) -> WorkflowResponse:
        """Handle retry when user selects retry option in interaction"""
        # Get the interaction that prompted this
        last_interaction = self.db.get_latest_event(
            workflow_id=workflow_id,
            event_type=EventType.INTERACTION_REQUESTED
        )

        if not last_interaction:
            return WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error="No interaction context for retry"
            )

        module_name = last_interaction.get('module_name')

        # Load workflow to find retry target
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)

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
                workflow_id=workflow_id,
                status=WorkflowStatus.ERROR,
                error=f"No retry target configured for {module_name}"
            )

        # Extract feedback from response if available, fall back to default
        feedback = response.custom_value or default_feedback

        return self.retry(workflow_id, target_module, feedback)

    # =========================================================================
    # SSE Streaming Methods
    # =========================================================================

    async def execute_stream(
        self,
        workflow_id: str,
        cancel_event: asyncio.Event
    ):
        """
        Execute workflow with streaming events.

        Yields SSEEvent objects as execution progresses.
        Checks cancel_event between operations to support cancellation.
        """
        workflow = self.db.get_workflow(workflow_id)
        if not workflow:
            yield SSEEvent(type=SSEEventType.ERROR, data={"message": "Workflow not found"})
            return

        # Check for pending interaction first
        position = self.db.get_workflow_position(workflow_id)
        if position.get('has_pending_interaction'):
            # Return the pending interaction
            last_interaction = self.db.get_latest_event(
                workflow_id=workflow_id,
                event_type=EventType.INTERACTION_REQUESTED
            )
            if last_interaction:
                interaction_data = last_interaction.get('data', {})
                yield SSEEvent(
                    type=SSEEventType.INTERACTION,
                    data=interaction_data
                )
                return

        # Resume from current position
        services = self._rebuild_services(workflow)
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)

        # Yield started event
        yield SSEEvent(
            type=SSEEventType.STARTED,
            data={
                "workflow_id": workflow_id,
                "step_id": position.get('current_step'),
                "module_index": position.get('current_module_index', 0)
            }
        )

        # Execute with streaming
        async for event in self._execute_from_position_stream(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            position=position,
            services=services,
            cancel_event=cancel_event
        ):
            yield event

    async def respond_stream(
        self,
        workflow_id: str,
        interaction_id: str,
        response: InteractionResponseData,
        cancel_event: asyncio.Event
    ):
        """
        Process interaction response and stream execution events.

        Combines respond + execute_stream into one operation.
        """
        self.logger.info(f"[SSE] respond_stream called with cancel_event={cancel_event}, type={type(cancel_event)}")

        # Yield immediate progress to establish connection
        yield SSEEvent(
            type=SSEEventType.PROGRESS,
            data={"elapsed_ms": 0, "message": "Processing response..."}
        )

        workflow = self.db.get_workflow(workflow_id)
        if not workflow:
            yield SSEEvent(type=SSEEventType.ERROR, data={"message": "Workflow not found"})
            return

        # Check for retry response
        if self._is_retry_response(response):
            # Handle retry - this returns a WorkflowResponse, need to convert to stream
            result = self._handle_retry_from_response(workflow_id, workflow, response)
            if result.status == WorkflowStatus.AWAITING_INPUT and result.interaction_request:
                yield SSEEvent(
                    type=SSEEventType.INTERACTION,
                    data=result.interaction_request.model_dump()
                )
            elif result.status == WorkflowStatus.COMPLETED:
                yield SSEEvent(type=SSEEventType.COMPLETE, data=result.result or {})
            elif result.status == WorkflowStatus.ERROR:
                yield SSEEvent(type=SSEEventType.ERROR, data={"message": result.error})
            return

        # Store response event
        self.db.store_event(
            workflow_id=workflow_id,
            event_type=EventType.INTERACTION_RESPONSE,
            data={
                "interaction_id": interaction_id,
                "response": response.model_dump()
            }
        )

        # Get position and continue execution
        position = self.db.get_workflow_position(workflow_id)
        services = self._rebuild_services(workflow)
        workflow_path = self._get_workflow_path(workflow)
        workflow_def = self._load_workflow(workflow_path)
        module_outputs = self.db.get_module_outputs(workflow_id)

        yield SSEEvent(
            type=SSEEventType.STARTED,
            data={
                "workflow_id": workflow_id,
                "step_id": position.get('current_step'),
                "module_index": position.get('current_module_index', 0)
            }
        )

        # Continue execution with streaming - use _continue_after_interaction like respond()
        async for event in self._continue_after_interaction_stream(
            workflow_id=workflow_id,
            workflow_def=workflow_def,
            position=position,
            services=services,
            module_outputs=module_outputs,
            interaction_response=response,
            cancel_event=cancel_event
        ):
            yield event

    async def _continue_after_interaction_stream(
        self,
        workflow_id: str,
        workflow_def: Dict,
        position: Dict,
        services: Dict,
        module_outputs: Dict,
        interaction_response: InteractionResponseData,
        cancel_event: asyncio.Event
    ):
        """
        Continue after interaction with streaming events.

        This is the streaming equivalent of _continue_after_interaction.
        Uses concurrent.futures to run sync code while allowing async yields.
        """
        self.logger.info("[SSE STREAM] Starting _continue_after_interaction_stream")
        start_time = time.time()

        # Yield initial progress immediately
        yield SSEEvent(
            type=SSEEventType.PROGRESS,
            data={
                "elapsed_ms": 0,
                "message": "Starting execution..."
            }
        )

        # Use ThreadPoolExecutor to run sync code
        loop = asyncio.get_event_loop()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        self.logger.info(f"[SSE STREAM] Passing cancel_event={cancel_event} to _continue_after_interaction")

        future = loop.run_in_executor(
            executor,
            lambda: self._continue_after_interaction(
                workflow_id=workflow_id,
                workflow_def=workflow_def,
                position=position,
                services=services,
                module_outputs=module_outputs,
                interaction_response=interaction_response,
                cancel_event=cancel_event  # Pass cancel_event for AI request cancellation
            )
        )

        # Poll for completion while yielding progress events
        last_progress_time = time.time()
        progress_count = 0

        while not future.done():
            # Check for cancellation
            if cancel_event.is_set():
                self.logger.info("[SSE STREAM] Cancellation requested by client")
                future.cancel()
                executor.shutdown(wait=False, cancel_futures=True)
                yield SSEEvent(
                    type=SSEEventType.CANCELLED,
                    data={"reason": "user_cancelled"}
                )
                return

            # Yield progress event every 100ms for responsive UI
            now = time.time()
            if now - last_progress_time >= PROGRESS_INTERVAL:
                progress_count += 1
                elapsed_ms = int((now - start_time) * 1000)
                self.logger.debug(f"[SSE STREAM] Yielding progress #{progress_count}, elapsed={elapsed_ms}ms")
                yield SSEEvent(
                    type=SSEEventType.PROGRESS,
                    data={
                        "elapsed_ms": elapsed_ms,
                        "message": "Processing..."
                    }
                )
                last_progress_time = now

            # Non-blocking wait - use shorter interval for responsiveness
            await asyncio.sleep(POLL_INTERVAL)

        # Get result from future
        try:
            result = future.result()
            elapsed_ms = int((time.time() - start_time) * 1000)
            self.logger.info(f"[SSE STREAM] Execution complete, status={result.status}, elapsed={elapsed_ms}ms")
        except concurrent.futures.CancelledError:
            self.logger.info("[SSE STREAM] Execution was cancelled")
            yield SSEEvent(
                type=SSEEventType.CANCELLED,
                data={"reason": "execution_cancelled"}
            )
            return
        except Exception as e:
            self.logger.error(f"[SSE STREAM] Execution error: {e}")
            yield SSEEvent(
                type=SSEEventType.ERROR,
                data={"message": str(e)}
            )
            return
        finally:
            executor.shutdown(wait=False)

        # Yield final result
        if result.status == WorkflowStatus.AWAITING_INPUT and result.interaction_request:
            yield SSEEvent(
                type=SSEEventType.INTERACTION,
                data=result.interaction_request.model_dump()
            )
        elif result.status == WorkflowStatus.COMPLETED:
            yield SSEEvent(
                type=SSEEventType.COMPLETE,
                data=result.result or {}
            )
        elif result.status == WorkflowStatus.ERROR:
            yield SSEEvent(
                type=SSEEventType.ERROR,
                data={"message": result.error or "Unknown error"}
            )
        else:
            # Processing status means step completed but workflow continues
            # This shouldn't happen in streaming mode since we run to completion
            self.logger.warning(f"[SSE STREAM] Unexpected status: {result.status}")
            yield SSEEvent(
                type=SSEEventType.PROGRESS,
                data={"message": f"Status: {result.status}", "elapsed_ms": int((time.time() - start_time) * 1000)}
            )

    async def _execute_from_position_stream(
        self,
        workflow_id: str,
        workflow_def: Dict,
        position: Dict,
        services: Dict,
        cancel_event: asyncio.Event
    ):
        """
        Execute from current position with streaming events.

        This is the streaming equivalent of _execute_from_position.
        Uses concurrent.futures to run sync code while allowing async yields.
        """
        self.logger.info("[SSE STREAM] Starting _execute_from_position_stream")
        start_time = time.time()

        # Yield initial progress immediately
        yield SSEEvent(
            type=SSEEventType.PROGRESS,
            data={
                "elapsed_ms": 0,
                "message": "Starting execution..."
            }
        )

        # Use ThreadPoolExecutor to run sync code
        loop = asyncio.get_event_loop()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        future = loop.run_in_executor(
            executor,
            lambda: self._execute_from_position(
                workflow_id=workflow_id,
                workflow_def=workflow_def,
                position=position,
                services=services,
                cancel_event=cancel_event
            )
        )

        # Poll for completion while yielding progress events
        last_progress_time = time.time()
        progress_count = 0

        while not future.done():
            # Check for cancellation
            if cancel_event.is_set():
                self.logger.info("[SSE STREAM] Cancellation requested by client")
                future.cancel()
                executor.shutdown(wait=False, cancel_futures=True)
                yield SSEEvent(
                    type=SSEEventType.CANCELLED,
                    data={"reason": "user_cancelled"}
                )
                return

            # Yield progress event every 100ms for responsive UI
            now = time.time()
            if now - last_progress_time >= PROGRESS_INTERVAL:
                progress_count += 1
                elapsed_ms = int((now - start_time) * 1000)
                self.logger.debug(f"[SSE STREAM] Yielding progress #{progress_count}, elapsed={elapsed_ms}ms")
                yield SSEEvent(
                    type=SSEEventType.PROGRESS,
                    data={
                        "elapsed_ms": elapsed_ms,
                        "message": "Processing..."
                    }
                )
                last_progress_time = now

            # Non-blocking wait - use shorter interval for responsiveness
            await asyncio.sleep(POLL_INTERVAL)

        # Get result from future
        try:
            result = future.result()
            elapsed_ms = int((time.time() - start_time) * 1000)
            self.logger.info(f"[SSE STREAM] Execution complete, status={result.status}, elapsed={elapsed_ms}ms")
        except concurrent.futures.CancelledError:
            self.logger.info("[SSE STREAM] Execution was cancelled")
            yield SSEEvent(
                type=SSEEventType.CANCELLED,
                data={"reason": "execution_cancelled"}
            )
            return
        except Exception as e:
            self.logger.error(f"[SSE STREAM] Execution error: {e}")
            yield SSEEvent(
                type=SSEEventType.ERROR,
                data={"message": str(e)}
            )
            return
        finally:
            executor.shutdown(wait=False)

        # Yield final result
        if result.status == WorkflowStatus.AWAITING_INPUT and result.interaction_request:
            yield SSEEvent(
                type=SSEEventType.INTERACTION,
                data=result.interaction_request.model_dump()
            )
        elif result.status == WorkflowStatus.COMPLETED:
            yield SSEEvent(
                type=SSEEventType.COMPLETE,
                data=result.result or {}
            )
        elif result.status == WorkflowStatus.ERROR:
            yield SSEEvent(
                type=SSEEventType.ERROR,
                data={"message": result.error or "Unknown error"}
            )
        else:
            # Processing status means step completed but workflow continues
            self.logger.warning(f"[SSE STREAM] Unexpected status: {result.status}")
            yield SSEEvent(
                type=SSEEventType.PROGRESS,
                data={"message": f"Status: {result.status}", "elapsed_ms": int((time.time() - start_time) * 1000)}
            )
