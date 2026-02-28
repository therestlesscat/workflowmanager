"""
media.generateV2 module.

Combines prompt generation and media generation interaction in a single module.
"""

from __future__ import annotations

from copy import deepcopy
import json
from typing import Any, Dict, List, Optional

from ...engine.module_interface import InteractionRequest, ModuleInput, ModuleOutput
from ..api.llm_call import LLMCallModule
from .generate import MediaGenerateModule
from backend.providers.media.registry import MediaProviderRegistry


class MediaGenerateV2Module(MediaGenerateModule):

    @property
    def module_id(self) -> str:
        return "media.generateV2"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput("action_type", "string", required=False, default="txt2img"),
            ModuleInput("providers", "array", required=True),
            ModuleInput("prompt_config", "object", required=True),
            ModuleInput("title", "string", required=False, default="Generate Media"),
            ModuleInput("source_image", "string", required=False, default=None),
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput("selected_content_id", "string"),
            ModuleOutput("selected_content", "object"),
            ModuleOutput("generations", "object"),
            ModuleOutput("generated_prompts", "object"),
        ]

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context,
    ) -> Optional[InteractionRequest]:
        action_type = self.get_input_value(inputs, "action_type") or "txt2img"
        providers = self._normalize_providers(inputs.get("providers"))
        self._validate_provider_constraints(action_type, providers)

        prompt_config = inputs.get("prompt_config")
        if not isinstance(prompt_config, dict):
            raise ValueError("prompt_config must be an object")
        resolved_prompt_config = self._resolve_prompt_config(prompt_config, providers)

        generated_prompts = self._generate_prompts(
            inputs,
            providers,
            action_type,
            context,
            resolved_prompt_config,
        )
        display_schema = self._stitch_display_schema(
            resolved_prompt_config["container_schema"],
            providers,
            resolved_prompt_config["provider_display_schemas"],
        )

        proxy_inputs = {
            "prompts": generated_prompts,
            "schema": display_schema,
            "title": self.get_input_value(inputs, "title") or "Generate Media",
            "action_type": action_type,
        }
        if inputs.get("source_image"):
            proxy_inputs["source_image"] = inputs["source_image"]

        # IMPORTANT: resolved_inputs are persisted on INTERACTION_REQUESTED event
        # and later fed into execute_with_response; store generated prompts there.
        inputs["_generated_prompts"] = generated_prompts

        req = super().get_interaction_request(proxy_inputs, context)
        if req:
            display_data = deepcopy(req.display_data or {})
            data = display_data.get("data")
            if isinstance(data, dict):
                data["_generated_prompts"] = generated_prompts
                display_data["data"] = data
            req.display_data = display_data
        return req

    def execute_with_response(self, inputs: Dict[str, Any], context, response):
        outputs = super().execute_with_response(inputs, context, response)
        outputs["generated_prompts"] = inputs.get("_generated_prompts", {})
        return outputs

    def _generate_prompts(
        self,
        inputs: Dict[str, Any],
        providers: List[str],
        action_type: str,
        context,
        resolved_prompt_config: Dict[str, Any],
    ) -> Dict[str, Any]:
        prompt_config = inputs.get("prompt_config")
        if not isinstance(prompt_config, dict):
            raise ValueError("prompt_config must be an object")

        user_prompt = self._extract_prompt_text(prompt_config.get("user"))
        if not user_prompt.strip():
            raise ValueError("prompt_config.user must be a non-empty string")

        prompt_mode = resolved_prompt_config["prompt_mode"]
        shared_prompt = resolved_prompt_config["shared_prompt_text"]
        provider_prompts = resolved_prompt_config["provider_prompt_texts"]
        provider_subprompt_prompts = resolved_prompt_config["provider_subprompt_prompt_texts"]
        provider_subprompt_descriptions = resolved_prompt_config["provider_subprompt_descriptions"]
        provider_prompt_ids = resolved_prompt_config["provider_prompt_ids"]

        shared_prefix = (
            "This message applies to all providers. "
            "Provider-specific instructions follow in subsequent system messages."
        )

        shared_parts = [shared_prefix]
        if isinstance(shared_prompt, str) and shared_prompt.strip():
            shared_parts.append(shared_prompt)
        shared_system_content = "\n\n".join(shared_parts)

        system_input = prompt_config.get("system")
        if isinstance(system_input, list):
            llm_system: List[Any] = [*system_input]
        elif system_input is None:
            llm_system = []
        else:
            llm_system = [system_input]

        llm_system.append(
            {
                "type": "text",
                "content": shared_system_content,
                "cache_ttl": 10800,
            }
        )

        required_prompt_keys = {
            provider: list(provider_prompt_ids.get(provider, []))
            for provider in providers
        }
        llm_system.append(
            {
                "type": "text",
                "content": "\n\n".join(
                    [
                        "# Output Contract",
                        "Return JSON that matches output_schema exactly.",
                        "Populate all required provider/prompt_id keys.",
                        "Do not invent extra keys.",
                        f"Prompt mode: {prompt_mode}",
                        "Required prompt keys:",
                        json.dumps(required_prompt_keys, ensure_ascii=True, indent=2),
                    ]
                ),
                "cache_ttl": 10800,
            }
        )

        for provider in providers:
            body = provider_prompts.get(provider, "")
            if body.strip():
                provider_body = body
            else:
                provider_body = (
                    "Inherit from shared instructions only. "
                    "No provider-specific overrides."
                )

            llm_system.append(
                {
                    "type": "text",
                    "content": "\n\n".join(
                        [
                            f"# Provider: {provider}",
                            provider_body,
                        ]
                    ),
                    "cache_ttl": 10800,
                }
            )

        for provider in providers:
            prompt_texts = provider_subprompt_prompts.get(provider, {})
            for prompt_id in provider_prompt_ids.get(provider, []):
                subprompt_prompt = prompt_texts.get(prompt_id, "")
                if not subprompt_prompt.strip():
                    continue
                llm_system.append(
                    {
                        "type": "text",
                        "content": "\n\n".join(
                            [
                                f"# Provider: {provider} / Prompt: {prompt_id}",
                                subprompt_prompt,
                            ]
                        ),
                        "cache_ttl": 10800,
                    }
                )

        llm_inputs: Dict[str, Any] = {
            "provider": prompt_config.get("provider") or "openai",
            "model": prompt_config.get("model"),
            "system": llm_system,
            "input": user_prompt,
            "ai_config": prompt_config.get("ai_config") or {},
            "output_schema": self._build_prompt_output_schema(
                providers,
                action_type,
                provider_prompt_ids,
                provider_subprompt_descriptions,
            ),
            "metadata": prompt_config.get("metadata")
            or {"step_id": getattr(context, "step_id", None)},
        }

        llm_result = LLMCallModule().execute(llm_inputs, context)
        parsed = llm_result.get("response")
        if not isinstance(parsed, dict):
            raise ValueError("V2 LLM response must be an object")
        prompts = parsed.get("prompts")
        if not isinstance(prompts, dict):
            raise ValueError("V2 LLM response must include prompts object")

        for provider in providers:
            provider_prompts = prompts.get(provider)
            if not isinstance(provider_prompts, dict):
                raise ValueError(
                    f"V2 LLM response prompts.{provider} must be an object"
                )
            for prompt_id in provider_prompt_ids.get(provider, []):
                if prompt_id not in provider_prompts:
                    raise ValueError(
                        "V2 LLM response missing required prompt key: "
                        f"prompts.{provider}.{prompt_id}"
                    )
                prompt_value = provider_prompts[prompt_id]
                if not isinstance(prompt_value, str):
                    raise ValueError(
                        "V2 LLM response prompt value must be a string for key: "
                        f"prompts.{provider}.{prompt_id}"
                    )

        return parsed

    def _resolve_prompt_config(
        self,
        prompt_config: Dict[str, Any],
        providers: List[str],
    ) -> Dict[str, Any]:
        prompt_mode = prompt_config.get("prompt_mode", "single")
        if prompt_mode not in {"single", "multiple"}:
            raise ValueError("prompt_config.prompt_mode must be 'single' or 'multiple'")

        container_schema = prompt_config.get("container_schema")
        if not isinstance(container_schema, dict):
            raise ValueError("prompt_config.container_schema must be an object")

        provider_configs = prompt_config.get("provider_configs")
        if not isinstance(provider_configs, dict):
            raise ValueError("prompt_config.provider_configs must be an object")

        config_keys = list(provider_configs.keys())
        unknown_provider_keys = [key for key in config_keys if key not in providers]
        if unknown_provider_keys:
            raise ValueError(
                "prompt_config.provider_configs contains providers not present in inputs.providers: "
                + ", ".join(unknown_provider_keys)
            )

        missing_provider_keys = [provider for provider in providers if provider not in provider_configs]
        if missing_provider_keys:
            raise ValueError(
                "prompt_config.provider_configs is missing selected providers: "
                + ", ".join(missing_provider_keys)
            )

        resolved_provider_prompt_texts: Dict[str, str] = {}
        resolved_provider_subprompt_prompt_texts: Dict[str, Dict[str, str]] = {}
        resolved_provider_subprompt_descriptions: Dict[str, Dict[str, str]] = {}
        resolved_provider_prompt_ids: Dict[str, List[str]] = {}
        resolved_provider_display_schemas: Dict[str, Dict[str, Any]] = {}

        for provider in providers:
            provider_config = provider_configs.get(provider)
            if not isinstance(provider_config, dict):
                raise ValueError(f"prompt_config.provider_configs.{provider} must be an object")

            if "display_schema" not in provider_config:
                raise ValueError(
                    f"prompt_config.provider_configs.{provider}.display_schema is required"
                )
            prompts = provider_config.get("prompts")
            if not isinstance(prompts, dict):
                raise ValueError(
                    f"prompt_config.provider_configs.{provider}.prompts must be an object"
                )
            if not prompts:
                raise ValueError(
                    f"prompt_config.provider_configs.{provider}.prompts cannot be empty"
                )

            prompt_ids = list(prompts.keys())
            for prompt_id in prompt_ids:
                if not isinstance(prompt_id, str) or not prompt_id:
                    raise ValueError(
                        "prompt_config.provider_configs."
                        f"{provider}.prompts contains an invalid prompt_id"
                    )

            prompt_texts: Dict[str, str] = {}
            prompt_descriptions: Dict[str, str] = {}
            for prompt_id, prompt_variant in prompts.items():
                if not isinstance(prompt_variant, dict):
                    raise ValueError(
                        "prompt_config.provider_configs."
                        f"{provider}.prompts.{prompt_id} must be an object"
                    )

                label = prompt_variant.get("label")
                if label is not None and not isinstance(label, str):
                    raise ValueError(
                        "prompt_config.provider_configs."
                        f"{provider}.prompts.{prompt_id}.label must be a string"
                    )

                description = prompt_variant.get("description")
                if description is not None and not isinstance(description, str):
                    raise ValueError(
                        "prompt_config.provider_configs."
                        f"{provider}.prompts.{prompt_id}.description must be a string"
                    )

                prompt_texts[prompt_id] = self._extract_prompt_text(
                    prompt_variant.get("prompt")
                )
                prompt_descriptions[prompt_id] = description or ""

            resolved_provider_prompt_texts[provider] = self._extract_prompt_text(
                provider_config.get("provider_prompt")
            )
            resolved_provider_subprompt_prompt_texts[provider] = prompt_texts
            resolved_provider_subprompt_descriptions[provider] = prompt_descriptions
            resolved_provider_prompt_ids[provider] = prompt_ids

            display_schema = provider_config.get("display_schema")
            if not isinstance(display_schema, dict):
                raise ValueError(
                    f"prompt_config.provider_configs.{provider}.display_schema must be an object"
                )
            resolved_provider_display_schemas[provider] = self._extract_provider_display_schema(
                provider,
                display_schema,
            )

        return {
            "prompt_mode": prompt_mode,
            "container_schema": deepcopy(container_schema),
            "shared_prompt_text": self._extract_prompt_text(prompt_config.get("shared_prompt")),
            "provider_prompt_texts": resolved_provider_prompt_texts,
            "provider_subprompt_prompt_texts": resolved_provider_subprompt_prompt_texts,
            "provider_subprompt_descriptions": resolved_provider_subprompt_descriptions,
            "provider_prompt_ids": resolved_provider_prompt_ids,
            "provider_display_schemas": resolved_provider_display_schemas,
        }

    def _extract_prompt_text(self, value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            content = value.get("content")
            if isinstance(content, str):
                return content
            ref_value = value.get("$ref")
            if isinstance(ref_value, str):
                return ref_value
        if value is None:
            return ""
        raise ValueError("Prompt content values must be string or text-like objects")

    def _stitch_display_schema(
        self,
        container_schema: Dict[str, Any],
        providers: List[str],
        provider_display_schemas: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        stitched = deepcopy(container_schema)

        properties = stitched.get("properties")
        if not isinstance(properties, dict):
            properties = {}
            stitched["properties"] = properties

        prompts_node = properties.get("prompts")
        if not isinstance(prompts_node, dict):
            prompts_node = {
                "type": "object",
                "_ux": {"display": "visible", "render_as": "tabs"},
            }
            properties["prompts"] = prompts_node

        prompt_properties: Dict[str, Any] = {}
        for provider in providers:
            provider_schema = provider_display_schemas.get(provider)
            if not isinstance(provider_schema, dict):
                raise ValueError(f"Missing provider display schema for {provider}")
            prompt_properties[provider] = deepcopy(provider_schema)

        prompts_node["properties"] = prompt_properties
        return stitched

    def _extract_provider_display_schema(
        self,
        provider: str,
        value: Dict[str, Any],
    ) -> Dict[str, Any]:
        direct_provider = value.get(provider)
        if isinstance(direct_provider, dict):
            return deepcopy(direct_provider)

        nested_provider = (
            value.get("properties", {})
            .get("prompts", {})
            .get("properties", {})
            .get(provider)
        )
        if isinstance(nested_provider, dict):
            return deepcopy(nested_provider)

        return deepcopy(value)

    def _build_prompt_output_schema(
        self,
        providers: List[str],
        action_type: str,
        provider_prompt_ids: Dict[str, List[str]],
        provider_prompt_descriptions: Dict[str, Dict[str, str]],
    ) -> Dict[str, Any]:
        prompt_props: Dict[str, Any] = {}
        for provider_name in providers:
            provider_class = MediaProviderRegistry.get_class(provider_name)
            provider_schema = provider_class.get_data_schema_for_action(action_type)
            if not isinstance(provider_schema, dict) or not provider_schema:
                raise ValueError(
                    f"Provider '{provider_name}' does not expose data schema for action_type '{action_type}'"
                )

            prompt_ids = provider_prompt_ids.get(provider_name, [])
            if not prompt_ids:
                raise ValueError(
                    f"No prompt ids configured for provider '{provider_name}'"
                )

            descriptions = provider_prompt_descriptions.get(provider_name, {})
            provider_prompt_schema = provider_class.get_prompt_output_schema_for_action(
                action_type,
                prompt_ids,
                descriptions,
            )
            if not isinstance(provider_prompt_schema, dict) or not provider_prompt_schema:
                raise ValueError(
                    f"Provider '{provider_name}' returned invalid prompt output schema for action_type '{action_type}'"
                )

            prompt_props[provider_name] = deepcopy(provider_prompt_schema)

        top_level_properties: Dict[str, Any] = {"prompts": {
            "type": "object",
            "properties": prompt_props,
            "required": providers,
            "additionalProperties": False,
        }}

        required_top: List[str] = ["prompts"]
        if action_type == "txt2img":
            top_level_properties["scene_title"] = {
                "type": "string",
                "description": "The title of the scene these prompts are for",
            }
            top_level_properties["key_moment"] = {
                "type": "string",
                "description": "Brief description of the key visual moment being captured",
            }
            required_top = ["scene_title", "key_moment", "prompts"]
        elif action_type == "img2vid":
            top_level_properties["scene_title"] = {
                "type": "string",
                "description": "The scene this video prompt is for",
            }
            top_level_properties["motion_summary"] = {
                "type": "string",
                "description": "Brief description of the primary motion/movement in this video",
            }
            required_top = ["scene_title", "motion_summary", "prompts"]

        return {
            "type": "object",
            "properties": top_level_properties,
            "required": required_top,
            "additionalProperties": False,
        }

    def _build_default_display_schema(
        self,
        providers: List[str],
        action_type: str,
    ) -> Dict[str, Any]:
        tab_render = {
            "txt2img": "tab.media[input_schema,image_generation]",
            "img2vid": "tab.media[input_schema,video_generation]",
            "txt2audio": "tab.media[input_schema,audio_generation]",
        }.get(action_type, "tab.media[input_schema,image_generation]")

        prompts_props: Dict[str, Any] = {}
        for provider in providers:
            prompts_props[provider] = {
                "type": "object",
                "_ux": {
                    "display": "visible",
                    "tab_label": provider.replace("_", " ").title(),
                    "render_as": tab_render,
                    "provider": provider,
                    "input_schema": {
                        "type": "object",
                        "_ux": {
                            "layout": "grid",
                            "layout_columns": 3,
                            "layout_columns_sm": 2,
                        },
                        "properties": {
                            "_text": {
                                "type": "string",
                                "title": "Prompt",
                                "destination_field": "prompt",
                                "_ux": {
                                    "input_type": "textarea",
                                    "col_span": "full",
                                    "rows": 4,
                                    "source_field": "prompt",
                                },
                            }
                        },
                    },
                },
                "properties": {
                    "prompt": {"type": "string", "_ux": {"display": False}}
                },
            }

        return {
            "type": "object",
            "_ux": {"display": "passthrough"},
            "properties": {
                "prompts": {
                    "type": "object",
                    "_ux": {"display": "visible", "render_as": "tabs"},
                    "properties": prompts_props,
                }
            },
        }

    def _normalize_providers(self, providers: Any) -> List[str]:
        if not isinstance(providers, list):
            raise ValueError("providers must be an array")
        out: List[str] = []
        for item in providers:
            if not isinstance(item, str) or not item:
                raise ValueError("provider ids must be non-empty strings")
            if item in out:
                raise ValueError(f"duplicate provider not allowed: {item}")
            out.append(item)
        if not out:
            raise ValueError("providers cannot be empty")
        return out

    def _validate_provider_constraints(self, action_type: str, providers: List[str]) -> None:
        allowed = {
            "txt2img": {"midjourney", "leonardo", "openai", "stable_diffusion"},
            "img2vid": {"openai", "leonardo"},
            "txt2audio": {"elevenlabs"},
        }
        valid = allowed.get(action_type)
        if not valid:
            raise ValueError(f"Unsupported action_type: {action_type}")
        invalid = [p for p in providers if p not in valid]
        if invalid:
            raise ValueError(
                f"Invalid providers for action_type '{action_type}': {', '.join(invalid)}"
            )
