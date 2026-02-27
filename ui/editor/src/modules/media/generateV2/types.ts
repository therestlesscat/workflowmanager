import type { AIConfig, InputContent, SystemMessageItem } from "@/modules/api/llm";
import containerSchemaTemplate from "./single-prompt/container_schema.json";
import midjourneyProviderTemplate from "./single-prompt/providers/midjourney.json";
import leonardoProviderTemplate from "./single-prompt/providers/leonardo.json";
import openaiProviderTemplate from "./single-prompt/providers/openai.json";
import stableDiffusionProviderTemplate from "./single-prompt/providers/stable_diffusion.json";

export type ActionType = "txt2img" | "img2vid" | "txt2audio";

export type ProviderId =
  | "midjourney"
  | "leonardo"
  | "openai"
  | "stable_diffusion"
  | "elevenlabs";

export const PROVIDERS_BY_ACTION: Record<ActionType, ProviderId[]> = {
  txt2img: ["midjourney", "leonardo", "openai", "stable_diffusion"],
  img2vid: ["openai", "leonardo"],
  txt2audio: ["elevenlabs"],
};

export const ACTION_TYPE_LABELS: Record<ActionType, string> = {
  txt2img: "Text to Image",
  img2vid: "Image to Video",
  txt2audio: "Text to Audio",
};

export const PROVIDER_LABELS: Record<ProviderId, string> = {
  midjourney: "Midjourney",
  leonardo: "Leonardo",
  openai: "OpenAI",
  stable_diffusion: "Stable Diffusion",
  elevenlabs: "ElevenLabs",
};

export const SHARED_PROMPT_REF_TOKEN = "{{shared_prompt_ref}}";

export type PromptMode = "single" | "multiple";

export type PromptVariantConfig = {
  label?: string;
  prompt?: unknown;
};

export type ProviderConfig = {
  provider_prompt?: SystemMessageItem;
  prompts?: Record<string, PromptVariantConfig>;
  display_schema?: Record<string, unknown>;
};

export type PromptConfig = {
  prompt_mode?: PromptMode;
  provider?: string;
  model?: string;
  system?: string | SystemMessageItem[];
  user?: InputContent;
  shared_prompt?: SystemMessageItem;
  container_schema?: Record<string, unknown>;
  provider_configs?: Partial<Record<ProviderId, ProviderConfig>>;
  ai_config?: AIConfig;
  metadata?: Record<string, unknown>;
};

export type MediaGenerateV2Inputs = {
  action_type: ActionType;
  providers: ProviderId[];
  prompt_config: PromptConfig;
  title?: string;
  source_image?: string;
};

export type MediaGenerateV2Outputs = {
  selected_content_id: string;
  selected_content: string;
  generations: string;
  generated_prompts: string;
};

export type MediaGenerateV2Module = {
  module_id: "media.generateV2";
  name: string;
  inputs: MediaGenerateV2Inputs;
  outputs_to_state: MediaGenerateV2Outputs;
  sub_actions?: Record<string, unknown>[];
  retryable?: Record<string, unknown>;
};

export function isMediaGenerateV2Module(
  module: unknown
): module is MediaGenerateV2Module {
  return (
    typeof module === "object" &&
    module !== null &&
    "module_id" in module &&
    (module as { module_id: string }).module_id === "media.generateV2"
  );
}

const PROVIDER_DISPLAY_SCHEMA_TEMPLATES: Partial<
  Record<ProviderId, Record<string, unknown>>
> = {
  midjourney: midjourneyProviderTemplate as Record<string, unknown>,
  leonardo: leonardoProviderTemplate as Record<string, unknown>,
  openai: openaiProviderTemplate as Record<string, unknown>,
  stable_diffusion: stableDiffusionProviderTemplate as Record<string, unknown>,
};

function deepClone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return null;
  }
  return value as Record<string, unknown>;
}

function getDefaultRenderAs(actionType: ActionType): string {
  if (actionType === "img2vid") {
    return "tab.media[input_schema,video_generation]";
  }
  if (actionType === "txt2audio") {
    return "tab.media[input_schema,audio_generation]";
  }
  return "tab.media[input_schema,image_generation]";
}

export function createDefaultContainerSchema(): Record<string, unknown> {
  return deepClone(containerSchemaTemplate as Record<string, unknown>);
}

export function createDefaultProviderDisplaySchema(
  provider: ProviderId,
  actionType: ActionType
): Record<string, unknown> {
  const template = PROVIDER_DISPLAY_SCHEMA_TEMPLATES[provider];
  const providerNode =
    template && typeof template[provider] === "object" && template[provider] !== null
      ? deepClone(template[provider] as Record<string, unknown>)
      : {
          type: "object",
          _ux: {
            display: "visible",
            tab_label: PROVIDER_LABELS[provider],
            provider,
            input_schema: {
              type: "object",
              properties: {
                _text: {
                  type: "string",
                  title: "Prompt",
                  destination_field: "prompt",
                  _ux: {
                    input_type: "textarea",
                    col_span: "full",
                    rows: 4,
                    source_field: "prompt",
                  },
                },
              },
            },
          },
          properties: {
            prompt: {
              type: "string",
              _ux: { display: false },
            },
          },
        };

  const ux =
    typeof providerNode._ux === "object" && providerNode._ux !== null
      ? (providerNode._ux as Record<string, unknown>)
      : {};

  providerNode._ux = {
    ...ux,
    tab_label: PROVIDER_LABELS[provider],
    provider,
    render_as: getDefaultRenderAs(actionType),
  };

  return providerNode;
}

export function createDefaultProviderConfig(
  provider: ProviderId,
  actionType: ActionType
): ProviderConfig {
  return {
    provider_prompt: `Use ${SHARED_PROMPT_REF_TOKEN}.`,
    prompts: {
      default: {
        label: "Default",
        prompt: "",
      },
    },
    display_schema: createDefaultProviderDisplaySchema(provider, actionType),
  };
}

export function normalizeProviderDisplaySchema(
  provider: ProviderId,
  value: unknown,
  actionType: ActionType
): Record<string, unknown> {
  const direct = asRecord(value);
  if (!direct) {
    return createDefaultProviderDisplaySchema(provider, actionType);
  }

  const directProviderNode = asRecord(direct[provider]);
  if (directProviderNode) {
    return directProviderNode;
  }

  const rootProps = asRecord(direct.properties);
  const promptsNode = rootProps ? asRecord(rootProps.prompts) : null;
  const promptProps = promptsNode ? asRecord(promptsNode.properties) : null;
  const nestedProviderNode = promptProps ? asRecord(promptProps[provider]) : null;
  if (nestedProviderNode) {
    return nestedProviderNode;
  }

  return direct;
}

export function stitchContainerWithProviders(
  containerSchema: Record<string, unknown>,
  providers: ProviderId[],
  providerConfigs: Partial<Record<ProviderId, ProviderConfig>>,
  actionType: ActionType
): Record<string, unknown> {
  const next = deepClone(containerSchema);
  const rootProps =
    typeof next.properties === "object" && next.properties !== null
      ? (next.properties as Record<string, unknown>)
      : {};
  const promptsNode =
    typeof rootProps.prompts === "object" && rootProps.prompts !== null
      ? (rootProps.prompts as Record<string, unknown>)
      : { type: "object", _ux: { display: "visible", render_as: "tabs" } };

  const stitchedPromptProps: Record<string, unknown> = {};
  for (const provider of providers) {
    stitchedPromptProps[provider] = normalizeProviderDisplaySchema(
      provider,
      providerConfigs[provider]?.display_schema,
      actionType
    );
  }

  promptsNode.properties = stitchedPromptProps;
  rootProps.prompts = promptsNode;
  next.properties = rootProps;

  return next;
}
