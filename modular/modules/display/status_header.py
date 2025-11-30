"""
Status Header Display Module - Updates the status display header
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError
from engine.workflow_status import get_status_display


class StatusHeaderModule(ExecutableModule):
    """
    Module for updating the status display header.

    Inputs:
        - action: Action to perform (start, stop, set_duration, set_tones, set_aesthetic, set_idea, set_step)
        - duration: Video duration (for set_duration action)
        - tones: List of emotional tones (for set_tones action)
        - aesthetic_title: Aesthetic title (for set_aesthetic action)
        - aesthetic_description: Aesthetic description (for set_aesthetic action)
        - idea_title: Idea title (for set_idea action)
        - idea_visual: Idea visual description (for set_idea action)
        - step_id: Step ID (for set_step action)
        - step_name: Step name (for set_step action)

    Outputs:
        - success: True if action completed
    """

    @staticmethod
    def _safe_str(s: Any) -> str:
        """Convert to string and encode safely for console output"""
        if s is None:
            return ""
        try:
            return str(s).encode('ascii', errors='replace').decode('ascii')
        except:
            return str(s)

    @property
    def module_id(self) -> str:
        return "display.status_header"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="action",
                type="string",
                required=True,
                description="Action: start, stop, set_duration, set_tones, set_theme, set_brightness, set_visual_style, set_motion_strength, set_aesthetic, set_idea, set_step, load_state"
            ),
            ModuleInput(
                name="duration",
                type="number",
                required=False,
                description="Video duration in seconds"
            ),
            ModuleInput(
                name="tones",
                type="array",
                required=False,
                description="List of emotional tones"
            ),
            ModuleInput(
                name="aesthetic_title",
                type="string",
                required=False,
                description="Aesthetic concept title"
            ),
            ModuleInput(
                name="aesthetic_description",
                type="string",
                required=False,
                description="Aesthetic concept description"
            ),
            ModuleInput(
                name="aesthetic_emotional_summary",
                type="string",
                required=False,
                description="Aesthetic emotional summary"
            ),
            ModuleInput(
                name="idea_title",
                type="string",
                required=False,
                description="Idea title"
            ),
            ModuleInput(
                name="idea_visual",
                type="string",
                required=False,
                description="Idea visual description"
            ),
            ModuleInput(
                name="idea_emotional_summary",
                type="string",
                required=False,
                description="Idea emotional summary"
            ),
            ModuleInput(
                name="step_id",
                type="string",
                required=False,
                description="Step ID"
            ),
            ModuleInput(
                name="step_name",
                type="string",
                required=False,
                description="Step name"
            ),
            ModuleInput(
                name="state_data",
                type="object",
                required=False,
                description="State data to load (for resume)"
            ),
            ModuleInput(
                name="theme",
                type="string",
                required=False,
                description="Theme selection"
            ),
            ModuleInput(
                name="brightness",
                type="string",
                required=False,
                description="Brightness level"
            ),
            ModuleInput(
                name="visual_style",
                type="string",
                required=False,
                description="Visual style"
            ),
            ModuleInput(
                name="motion_strength",
                type="string",
                required=False,
                description="Motion strength"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="success",
                type="boolean",
                description="True if action completed successfully"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute status header update"""
        try:
            action = inputs['action']
            display = get_status_display()

            if action == "start":
                display.start()
                context.logger.debug("Status display started")

            elif action == "stop":
                display.stop()
                context.logger.debug("Status display stopped")

            elif action == "set_duration":
                duration = self.get_input_value(inputs, 'duration')
                if duration:
                    display.set_duration(duration)
                    context.logger.debug(f"Status display: set duration to {duration}s")

            elif action == "set_tones":
                tones = self.get_input_value(inputs, 'tones')
                if tones:
                    # Sanitize list of tones
                    safe_tones = [self._safe_str(t) for t in tones] if isinstance(tones, list) else tones
                    display.set_tones(safe_tones)
                    context.logger.debug(f"Status display: set tones to {self._safe_str(tones)}")

            elif action == "set_theme":
                theme = self.get_input_value(inputs, 'theme')
                if theme:
                    display.set_theme(self._safe_str(theme))
                    context.logger.debug(f"Status display: set theme to {self._safe_str(theme)}")

            elif action == "set_brightness":
                brightness = self.get_input_value(inputs, 'brightness')
                if brightness:
                    display.set_brightness(self._safe_str(brightness))
                    context.logger.debug(f"Status display: set brightness to {self._safe_str(brightness)}")

            elif action == "set_visual_style":
                visual_style = self.get_input_value(inputs, 'visual_style')
                if visual_style:
                    display.set_visual_style(self._safe_str(visual_style))
                    context.logger.debug(f"Status display: set visual style to {self._safe_str(visual_style)}")

            elif action == "set_motion_strength":
                motion_strength = self.get_input_value(inputs, 'motion_strength')
                if motion_strength:
                    display.set_motion_strength(self._safe_str(motion_strength))
                    context.logger.debug(f"Status display: set motion strength to {self._safe_str(motion_strength)}")

            elif action == "set_aesthetic":
                title = self.get_input_value(inputs, 'aesthetic_title')
                description = self.get_input_value(inputs, 'aesthetic_description')
                emotional_summary = self.get_input_value(inputs, 'aesthetic_emotional_summary')
                if title:
                    display.set_aesthetic(
                        self._safe_str(title),
                        self._safe_str(description) if description else None,
                        self._safe_str(emotional_summary) if emotional_summary else None
                    )
                    context.logger.debug(f"Status display: set aesthetic to {self._safe_str(title)}")

            elif action == "set_idea":
                title = self.get_input_value(inputs, 'idea_title')
                visual = self.get_input_value(inputs, 'idea_visual')
                emotional_summary = self.get_input_value(inputs, 'idea_emotional_summary')
                if title:
                    display.set_idea(
                        self._safe_str(title),
                        self._safe_str(visual) if visual else None,
                        self._safe_str(emotional_summary) if emotional_summary else None
                    )
                    context.logger.debug(f"Status display: set idea to {self._safe_str(title)}")

            elif action == "set_step":
                step_id = self.get_input_value(inputs, 'step_id')
                step_name = self.get_input_value(inputs, 'step_name')
                if step_id and step_name:
                    display.set_current_step(self._safe_str(step_id), self._safe_str(step_name))
                    context.logger.debug(f"Status display: set step to {self._safe_str(step_name)}")

            elif action == "load_state":
                state_data = self.get_input_value(inputs, 'state_data')
                if state_data:
                    display.load_state(state_data)
                    context.logger.debug("Status display: loaded state from workflow resume")

            else:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Unknown action: {action}",
                    None
                )

            return {"success": True}

        except ModuleExecutionError:
            raise
        except Exception as e:
            # Use safe string conversion to avoid Unicode encoding errors
            error_msg = self._safe_str(str(e)) if hasattr(e, '__str__') else repr(e)
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to update status display: {error_msg}",
                e
            )
