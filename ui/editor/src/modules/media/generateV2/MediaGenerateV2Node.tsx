import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import { useReportNodeHeight } from "@/hooks/useNodeHeights";
import {
  PromptEditor,
  type PromptEditorGroup,
  type PromptEditorNode,
  type StateVariable,
} from "@/components/prompt-editor";
import {
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  Input,
  Label,
  Checkbox,
  type SchemaProperty,
  type InteractionRequest,
} from "@wfm/shared";
import { ModuleNodeShell } from "@/components/module-node/ModuleNodeShell";
import { UxSchemaEditor, type DataSchemaNode } from "@/components/ux-schema-editor";
import { EmbeddedRuntimePreview } from "@/runtime";
import type { NodeDataFactoryParams } from "@/modules";
import {
  ACTION_TYPE_LABELS,
  PROVIDERS_BY_ACTION,
  PROVIDER_LABELS,
  SHARED_PROMPT_REF_TOKEN,
  createDefaultContainerSchema,
  createDefaultProviderConfig,
  stitchContainerWithProviders,
  type ActionType,
  type MediaGenerateV2Module,
  type PromptMode,
  type ProviderConfig,
  type ProviderId,
} from "./types";

function isJsonRefObject(value: unknown): value is { $ref: string; type?: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    "$ref" in value &&
    typeof (value as { $ref?: unknown }).$ref === "string"
  );
}

function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return null;
  }
  return value as Record<string, unknown>;
}

function extractProviderSchemaForEditor(
  provider: ProviderId,
  value: unknown,
  actionType: ActionType
): Record<string, unknown> {
  const direct = asRecord(value);
  if (!direct || isJsonRefObject(direct)) {
    return createDefaultProviderConfig(provider, actionType).display_schema || {};
  }

  const providerNode = asRecord(direct[provider]);
  if (providerNode) {
    return providerNode;
  }

  const nested = asRecord(direct.properties);
  const prompts = nested ? asRecord(nested.prompts) : null;
  const promptProps = prompts ? asRecord(prompts.properties) : null;
  const nestedProviderNode = promptProps ? asRecord(promptProps[provider]) : null;
  if (nestedProviderNode) {
    return nestedProviderNode;
  }

  return direct;
}

function normalizeContainerSchemaForEditor(
  module: MediaGenerateV2Module,
  actionType: ActionType
): Record<string, unknown> {
  const raw = module.inputs.prompt_config.container_schema;
  if (isJsonRefObject(raw)) {
    const providerConfigs = module.inputs.prompt_config.provider_configs || {};
    return stitchContainerWithProviders(
      createDefaultContainerSchema(),
      module.inputs.providers,
      providerConfigs,
      actionType
    );
  }

  const container = asRecord(raw);
  if (container) {
    return container;
  }

  const providerConfigs = module.inputs.prompt_config.provider_configs || {};
  return stitchContainerWithProviders(
    createDefaultContainerSchema(),
    module.inputs.providers,
    providerConfigs,
    actionType
  );
}

function deepClone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function getAtPath(value: unknown, path: string[]): unknown {
  let current: unknown = value;
  for (const key of path) {
    if (typeof current !== "object" || current === null || !(key in current)) {
      return undefined;
    }
    current = (current as Record<string, unknown>)[key];
  }
  return current;
}

function setAtPath(value: Record<string, unknown>, path: string[], leaf: unknown): Record<string, unknown> {
  if (path.length === 0) {
    return asRecord(leaf) || {};
  }

  const next = deepClone(value);
  let current: Record<string, unknown> = next;
  for (let i = 0; i < path.length - 1; i += 1) {
    const key = path[i];
    const child = asRecord(current[key]);
    if (!child) {
      current[key] = {};
    }
    current = current[key] as Record<string, unknown>;
  }
  current[path[path.length - 1]] = leaf;
  return next;
}

function stripProviderBlocksFromContainer(value: Record<string, unknown>): Record<string, unknown> {
  const next = deepClone(value);
  const properties = asRecord(next.properties);
  const prompts = properties ? asRecord(properties.prompts) : null;
  if (prompts && "properties" in prompts) {
    delete prompts.properties;
  }
  return next;
}

function schemaToDataSchema(schema: unknown): DataSchemaNode {
  const node = asRecord(schema);
  const typeValue = node?.type;
  const normalizedType: DataSchemaNode["type"] =
    typeValue === "array" ||
    typeValue === "object" ||
    typeValue === "string" ||
    typeValue === "number" ||
    typeValue === "boolean"
      ? typeValue
      : "object";

  if (normalizedType === "object") {
    const properties = asRecord(node?.properties);
    const dataProperties: Record<string, DataSchemaNode> = {};
    if (properties) {
      for (const [key, child] of Object.entries(properties)) {
        dataProperties[key] = schemaToDataSchema(child);
      }
    }
    return { type: "object", properties: dataProperties };
  }

  if (normalizedType === "array") {
    return {
      type: "array",
      items: schemaToDataSchema(node?.items),
    };
  }

  return { type: normalizedType };
}

function buildPreviewData(schema: unknown): unknown {
  const node = asRecord(schema);
  if (!node) return {};

  const nodeType = node.type;
  if (nodeType === "object") {
    const properties = asRecord(node.properties);
    const out: Record<string, unknown> = {};
    if (properties) {
      for (const [key, child] of Object.entries(properties)) {
        out[key] = buildPreviewData(child);
      }
    }
    return out;
  }

  if (nodeType === "array") return [];
  if (nodeType === "boolean") return typeof node.default === "boolean" ? node.default : false;
  if (nodeType === "number" || nodeType === "integer") {
    return typeof node.default === "number" ? node.default : 0;
  }
  return typeof node.default === "string" ? node.default : "";
}

function getProviderReadonlyRangePaths(
  schema: Record<string, unknown>
): { start?: string[]; end?: string[] } {
  const properties = asRecord(schema.properties);
  if (!properties) {
    return {};
  }

  const promptsNode = asRecord(properties.prompts);
  if (promptsNode) {
    return {
      start: [],
      end: ["properties", "prompts"],
    };
  }

  const staticKeys = Object.keys(properties).filter((key) => {
    if (key === "prompts") return false;
    if (key.startsWith("_ux.")) return false;
    return asRecord(properties[key]) !== null;
  });
  if (staticKeys.length === 0) {
    return {};
  }

  return {
    start: ["properties", staticKeys[0]],
    end: ["properties", staticKeys[staticKeys.length - 1]],
  };
}

export type MediaGenerateV2NodeData = {
  module: MediaGenerateV2Module;
  onModuleChange: (module: MediaGenerateV2Module) => void;
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
  onViewState?: () => void;
  onPreview?: () => void;
  onPreviewWithOverride?: (moduleOverride: MediaGenerateV2Module) => Promise<void>;
  runtimePreview?: NodeDataFactoryParams["runtimePreview"];
};

function getSharedPrompt(module: MediaGenerateV2Module): string {
  return getPromptText(module.inputs.prompt_config.shared_prompt);
}

function getProviderPrompt(
  module: MediaGenerateV2Module,
  provider: ProviderId
): string {
  return getPromptText(
    module.inputs.prompt_config.provider_configs?.[provider]?.provider_prompt
  );
}

function getPromptMode(module: MediaGenerateV2Module): PromptMode {
  return module.inputs.prompt_config.prompt_mode === "multiple" ? "multiple" : "single";
}

function isMediaPreviewDebugEnabled(): boolean {
  if (typeof window === "undefined") return false;
  return window.localStorage.getItem("debug.media.generateV2.preview") === "1";
}

function getProviderPromptsMap(
  module: MediaGenerateV2Module,
  provider: ProviderId
): Record<string, { label?: string; prompt?: unknown }> {
  const raw = module.inputs.prompt_config.provider_configs?.[provider]?.prompts;
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    return { default: { label: "Default", prompt: "" } };
  }

  const entries = Object.entries(raw).filter(([key, value]) => {
    if (!key) return false;
    return typeof value === "object" && value !== null && !Array.isArray(value);
  });

  if (entries.length === 0) {
    return { default: { label: "Default", prompt: "" } };
  }

  return Object.fromEntries(entries) as Record<string, { label?: string; prompt?: unknown }>;
}

function normalizePromptsForMode(
  prompts: Record<string, { label?: string; prompt?: unknown }>,
  mode: PromptMode
): Record<string, { label?: string; prompt?: unknown }> {
  if (mode === "single") {
    const defaultPrompt = prompts.default;
    if (defaultPrompt && typeof defaultPrompt === "object") {
      return { default: defaultPrompt };
    }
    const first = Object.values(prompts)[0];
    return {
      default:
        first && typeof first === "object"
          ? first
          : { label: "Default", prompt: "" },
    };
  }

  if (Object.keys(prompts).length === 0) {
    return { default: { label: "Default", prompt: "" } };
  }
  return prompts;
}

function getPromptText(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "object" && value !== null) {
    if ("$ref" in value && typeof (value as { $ref?: unknown }).$ref === "string") {
      return (value as { $ref: string }).$ref;
    }
    if (
      "content" in value &&
      typeof (value as { content?: unknown }).content === "string"
    ) {
      return (value as { content: string }).content;
    }
  }
  return "";
}

function CollapsedView({
  module,
  onExpand,
  onViewState,
  onPreview,
}: {
  module: MediaGenerateV2Module;
  onExpand: () => void;
  onViewState?: () => void;
  onPreview?: () => void;
}) {
  return (
    <ModuleNodeShell
      expanded={false}
      borderClass="border-rose-500/50"
      badgeText="Media"
      badgeClass="bg-rose-500"
      moduleId="media.generateV2"
      title={<p className="truncate text-sm font-semibold">{module.name}</p>}
      actions={
        <>
          {onViewState && (
            <Button
              size="sm"
              variant="ghost"
              className="h-6 px-2 text-xs"
              onClick={(e) => {
                e.stopPropagation();
                onViewState();
              }}
            >
              State
            </Button>
          )}
          {onPreview && (
            <Button
              size="sm"
              variant="ghost"
              className="h-6 px-2 text-xs"
              onClick={(e) => {
                e.stopPropagation();
                onPreview();
              }}
            >
              Preview
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            className="h-6 px-2 text-xs"
            onClick={(e) => {
              e.stopPropagation();
              onExpand();
            }}
          >
            Expand
          </Button>
        </>
      }
      onContainerClick={onExpand}
      onBodyClick={onExpand}
      bodyClassName="space-y-1 text-xs text-muted-foreground"
    >
      <div>
        <p>{ACTION_TYPE_LABELS[module.inputs.action_type]}</p>
        <p>{module.inputs.providers.length} provider(s)</p>
      </div>
    </ModuleNodeShell>
  );
}

function ExpandedView({
  module,
  onChange,
  onCollapse,
  onViewState,
  onPreview,
  onPreviewWithOverride,
  runtimePreview,
}: {
  module: MediaGenerateV2Module;
  onChange: (module: MediaGenerateV2Module) => void;
  onCollapse: () => void;
  onViewState?: () => void;
  onPreview?: () => void;
  onPreviewWithOverride?: (moduleOverride: MediaGenerateV2Module) => Promise<void>;
  runtimePreview?: NodeDataFactoryParams["runtimePreview"];
}) {
  const [isWorkspaceOpen, setIsWorkspaceOpen] = useState(false);
  const [isUxEditorOpen, setIsUxEditorOpen] = useState(false);
  const [uxEditMode, setUxEditMode] = useState<"container" | "provider">("container");
  const [uxProviderId, setUxProviderId] = useState<ProviderId | null>(null);
  const [uxDraftSchema, setUxDraftSchema] = useState<SchemaProperty | undefined>(undefined);
  const [uxEditablePath, setUxEditablePath] = useState<string[]>([]);
  const [uxReadonlyStartPath, setUxReadonlyStartPath] = useState<string[] | undefined>(
    undefined
  );
  const [uxReadonlyEndPath, setUxReadonlyEndPath] = useState<string[] | undefined>(
    undefined
  );
  const [uxPreviewProviderId, setUxPreviewProviderId] = useState<ProviderId | null>(null);
  const [autoRefreshPreview, setAutoRefreshPreview] = useState(true);
  const [isPreviewRefreshing, setIsPreviewRefreshing] = useState(false);
  const [didInitialPreview, setDidInitialPreview] = useState(false);
  const [hasEditedUxSchema, setHasEditedUxSchema] = useState(false);
  const [previewScale, setPreviewScale] = useState(0.7);
  const previewRequestSeqRef = useRef(0);

  const actionType = module.inputs.action_type;
  const promptMode = getPromptMode(module);
  const availableProviders = PROVIDERS_BY_ACTION[actionType];
  const uxDataSchema = useMemo(() => schemaToDataSchema(uxDraftSchema), [uxDraftSchema]);
  const uxPreviewData = useMemo(() => buildPreviewData(uxDraftSchema), [uxDraftSchema]);
  const runtimeRequest =
    (runtimePreview?.getPreviewRequest() as InteractionRequest | null) ?? null;

  const updateInputs = (patch: Partial<MediaGenerateV2Module["inputs"]>) => {
    onChange({ ...module, inputs: { ...module.inputs, ...patch } });
  };

  const updateOutputs = (key: keyof MediaGenerateV2Module["outputs_to_state"], value: string) => {
    onChange({
      ...module,
      outputs_to_state: {
        ...module.outputs_to_state,
        [key]: value,
      },
    });
  };

  const openContainerSchemaEditor = useCallback(() => {
    setUxEditMode("container");
    setUxProviderId(null);
    setUxEditablePath([]);
    const providerConfigs = module.inputs.prompt_config.provider_configs || {};
    const previewProvider = module.inputs.providers[0] || null;
    setUxPreviewProviderId(previewProvider);
    const previewProviderConfigs: Partial<Record<ProviderId, ProviderConfig>> =
      previewProvider
        ? {
            [previewProvider]:
              providerConfigs[previewProvider] ||
              createDefaultProviderConfig(previewProvider, actionType),
          }
        : {};

    const composedContainer = stitchContainerWithProviders(
      normalizeContainerSchemaForEditor(module, actionType),
      previewProvider ? [previewProvider] : [],
      previewProviderConfigs,
      actionType
    );
    setUxDraftSchema(composedContainer as SchemaProperty);
    if (previewProvider) {
      setUxReadonlyStartPath(["properties", "prompts", "properties", previewProvider]);
      setUxReadonlyEndPath(["properties", "prompts", "properties", previewProvider]);
    } else {
      setUxReadonlyStartPath(undefined);
      setUxReadonlyEndPath(undefined);
    }
    setDidInitialPreview(false);
    setHasEditedUxSchema(false);
    setIsUxEditorOpen(true);
  }, [actionType, module]);

  const openProviderSchemaEditor = useCallback((provider: ProviderId) => {
    setUxEditMode("provider");
    setUxProviderId(provider);
    const editablePath = ["properties", "prompts", "properties", provider];
    setUxEditablePath(editablePath);
    const providerSchema = extractProviderSchemaForEditor(
      provider,
      module.inputs.prompt_config.provider_configs?.[provider]?.display_schema,
      actionType
    );
    const providerConfigs = module.inputs.prompt_config.provider_configs || {};
    const selectedProviderConfig: Partial<Record<ProviderId, ProviderConfig>> = {
      [provider]: {
        ...(providerConfigs[provider] || createDefaultProviderConfig(provider, actionType)),
        display_schema: providerSchema,
      },
    };

    const staticSchema = stitchContainerWithProviders(
      normalizeContainerSchemaForEditor(module, actionType),
      [provider],
      selectedProviderConfig,
      actionType
    );
    const composed = setAtPath(staticSchema, editablePath, providerSchema);
    setUxDraftSchema(composed as SchemaProperty);
    const readonlyRange = getProviderReadonlyRangePaths(composed);
    setUxReadonlyStartPath(readonlyRange.start);
    setUxReadonlyEndPath(readonlyRange.end);
    setUxPreviewProviderId(provider);
    setDidInitialPreview(false);
    setHasEditedUxSchema(false);
    setIsUxEditorOpen(true);
  }, [actionType, module]);

  const buildPreviewModuleOverride = useCallback((): MediaGenerateV2Module | null => {
    if (!uxDraftSchema) {
      return null;
    }

    const basePromptConfig = module.inputs.prompt_config;

    if (uxEditMode === "provider" && uxProviderId) {
      const extractedProviderSchema = asRecord(getAtPath(uxDraftSchema, uxEditablePath));
      if (!extractedProviderSchema) {
        return null;
      }
      const existingProviderConfig =
        basePromptConfig.provider_configs?.[uxProviderId] ||
        createDefaultProviderConfig(uxProviderId, actionType);

      return {
        ...module,
        inputs: {
          ...module.inputs,
          providers: [uxProviderId],
          prompt_config: {
            ...basePromptConfig,
            container_schema: stripProviderBlocksFromContainer(
              uxDraftSchema as Record<string, unknown>
            ),
            provider_configs: {
              [uxProviderId]: {
                ...existingProviderConfig,
                display_schema: extractedProviderSchema,
              },
            },
          },
        },
      };
    }

    return {
      ...module,
      inputs: {
        ...module.inputs,
        providers:
          uxEditMode === "container" && uxPreviewProviderId
            ? [uxPreviewProviderId]
            : module.inputs.providers,
        prompt_config: {
          ...basePromptConfig,
          container_schema: stripProviderBlocksFromContainer(
            uxDraftSchema as Record<string, unknown>
          ),
          provider_configs:
            uxEditMode === "container" && uxPreviewProviderId
              ? {
                  [uxPreviewProviderId]:
                    basePromptConfig.provider_configs?.[uxPreviewProviderId] ||
                    createDefaultProviderConfig(uxPreviewProviderId, actionType),
                }
              : basePromptConfig.provider_configs,
        },
      },
    };
  }, [
    uxDraftSchema,
    module,
    uxEditMode,
    uxProviderId,
    uxEditablePath,
    actionType,
    uxPreviewProviderId,
  ]);

  const runRuntimePreview = useCallback(async () => {
    if (!onPreviewWithOverride || isPreviewRefreshing) return;
    const moduleOverride = buildPreviewModuleOverride();
    if (!moduleOverride) return;

    if (isMediaPreviewDebugEnabled()) {
      const promptConfig = moduleOverride.inputs.prompt_config;
      const providerConfigs = promptConfig.provider_configs || {};
      const providerSchemas = Object.fromEntries(
        Object.entries(providerConfigs).map(([providerId, config]) => [
          providerId,
          asRecord(config)?.display_schema ?? null,
        ])
      );

      console.groupCollapsed("[media.generateV2] Preview payload");
      console.log("target providers:", moduleOverride.inputs.providers);
      console.log("container_schema:", promptConfig.container_schema);
      console.log("provider display_schema map:", providerSchemas);
      console.log("full module override:", moduleOverride);
      console.groupEnd();
    }

    const runId = ++previewRequestSeqRef.current;
    setIsPreviewRefreshing(true);
    try {
      await onPreviewWithOverride(moduleOverride);
    } finally {
      if (runId === previewRequestSeqRef.current) {
        setIsPreviewRefreshing(false);
      }
    }
  }, [onPreviewWithOverride, isPreviewRefreshing, buildPreviewModuleOverride]);

  useEffect(() => {
    if (!isUxEditorOpen || didInitialPreview || !onPreviewWithOverride) {
      return;
    }
    setDidInitialPreview(true);
    void runRuntimePreview();
  }, [isUxEditorOpen, didInitialPreview, onPreviewWithOverride, runRuntimePreview]);

  useEffect(() => {
    if (
      !isUxEditorOpen ||
      !autoRefreshPreview ||
      !onPreviewWithOverride ||
      !hasEditedUxSchema
    ) {
      return;
    }
    const timer = setTimeout(() => {
      void runRuntimePreview();
    }, 600);
    return () => clearTimeout(timer);
  }, [
    isUxEditorOpen,
    autoRefreshPreview,
    onPreviewWithOverride,
    hasEditedUxSchema,
    uxDraftSchema,
    runRuntimePreview,
  ]);

  const handleSaveUxSchema = () => {
    if (!uxDraftSchema) {
      setIsUxEditorOpen(false);
      return;
    }

    if (uxEditMode === "container") {
      const providerConfigs = module.inputs.prompt_config.provider_configs || {};
      const containerOnlySchema = stripProviderBlocksFromContainer(
        uxDraftSchema as Record<string, unknown>
      );
      const stitchedContainer = stitchContainerWithProviders(
        containerOnlySchema,
        module.inputs.providers,
        providerConfigs,
        actionType
      );
      updateInputs({
        prompt_config: {
          ...module.inputs.prompt_config,
          container_schema: stitchedContainer,
          provider_configs: providerConfigs,
        },
      });
      setIsUxEditorOpen(false);
      return;
    }

    if (uxEditMode === "provider" && uxProviderId) {
      const extractedEditable = getAtPath(uxDraftSchema, uxEditablePath);
      const extractedProviderSchema = asRecord(extractedEditable);
      if (!extractedProviderSchema) {
        setIsUxEditorOpen(false);
        return;
      }

      const providerConfigs: Partial<Record<ProviderId, ProviderConfig>> = {
        ...(module.inputs.prompt_config.provider_configs || {}),
      };
      const currentConfig =
        providerConfigs[uxProviderId] || createDefaultProviderConfig(uxProviderId, actionType);
      providerConfigs[uxProviderId] = {
        ...currentConfig,
        display_schema: extractedProviderSchema,
      };

      const baseContainerSchema =
        module.inputs.prompt_config.container_schema || createDefaultContainerSchema();
      const stitchedContainer = stitchContainerWithProviders(
        baseContainerSchema,
        module.inputs.providers,
        providerConfigs,
        actionType
      );

      updateInputs({
        prompt_config: {
          ...module.inputs.prompt_config,
          container_schema: stitchedContainer,
          provider_configs: providerConfigs,
        },
      });
      setIsUxEditorOpen(false);
    }
  };

  const handleActionTypeChange = (next: ActionType) => {
    const allowed = new Set(PROVIDERS_BY_ACTION[next]);
    const filteredProviders = module.inputs.providers.filter((p) => allowed.has(p));
    const nextProviders = filteredProviders.length > 0 ? filteredProviders : [PROVIDERS_BY_ACTION[next][0]];
    const nextProviderConfigs: Partial<Record<ProviderId, ProviderConfig>> = {};
    const currentProviderConfigs = module.inputs.prompt_config.provider_configs || {};
    for (const provider of nextProviders) {
      const currentConfig = currentProviderConfigs[provider];
      if (currentConfig) {
        const normalizedPrompts = normalizePromptsForMode(
          getProviderPromptsMap(module, provider),
          promptMode
        );
        nextProviderConfigs[provider] = {
          ...currentConfig,
          provider_prompt:
            currentConfig.provider_prompt ?? `Use ${SHARED_PROMPT_REF_TOKEN}.`,
          prompts: normalizedPrompts,
          display_schema:
            currentConfig.display_schema ||
            createDefaultProviderConfig(provider, next).display_schema,
        };
      } else {
        nextProviderConfigs[provider] = createDefaultProviderConfig(provider, next);
      }
    }

    const baseContainerSchema =
      module.inputs.prompt_config.container_schema || createDefaultContainerSchema();
    const stitchedContainer = stitchContainerWithProviders(
      baseContainerSchema,
      nextProviders,
      nextProviderConfigs,
      next
    );

    updateInputs({
      action_type: next,
      providers: nextProviders,
      prompt_config: {
        ...module.inputs.prompt_config,
        container_schema: stitchedContainer,
        provider_configs: nextProviderConfigs,
      },
    });
  };

  const handleProviderToggle = (provider: ProviderId) => {
    const has = module.inputs.providers.includes(provider);
    let nextProviders: ProviderId[];
    if (has) {
      nextProviders = module.inputs.providers.filter((p) => p !== provider);
      if (nextProviders.length === 0) return;
    } else {
      nextProviders = [...module.inputs.providers, provider];
    }

    const nextProviderConfigs: Partial<Record<ProviderId, ProviderConfig>> = {
      ...(module.inputs.prompt_config.provider_configs || {}),
    };
    if (!has && !nextProviderConfigs[provider]) {
      nextProviderConfigs[provider] = createDefaultProviderConfig(provider, actionType);
    }
    if (!has && nextProviderConfigs[provider]) {
      const existing = nextProviderConfigs[provider] as ProviderConfig;
      nextProviderConfigs[provider] = {
        ...existing,
        provider_prompt: existing.provider_prompt ?? `Use ${SHARED_PROMPT_REF_TOKEN}.`,
        prompts: normalizePromptsForMode(
          getProviderPromptsMap(module, provider),
          promptMode
        ),
      };
    }
    if (has && nextProviderConfigs[provider]) {
      delete nextProviderConfigs[provider];
    }

    const baseContainerSchema =
      module.inputs.prompt_config.container_schema || createDefaultContainerSchema();
    const stitchedContainer = stitchContainerWithProviders(
      baseContainerSchema,
      nextProviders,
      nextProviderConfigs,
      actionType
    );

    updateInputs({
      providers: nextProviders,
      prompt_config: {
        ...module.inputs.prompt_config,
        container_schema: stitchedContainer,
        provider_configs: nextProviderConfigs,
      },
    });
  };

  const handlePromptModeChange = (mode: PromptMode) => {
    const currentProviderConfigs = module.inputs.prompt_config.provider_configs || {};
    const nextProviderConfigs: Partial<Record<ProviderId, ProviderConfig>> = {};
    for (const provider of module.inputs.providers) {
      const current =
        currentProviderConfigs[provider] || createDefaultProviderConfig(provider, actionType);
      const nextPrompts = normalizePromptsForMode(getProviderPromptsMap(module, provider), mode);
      nextProviderConfigs[provider] = {
        ...current,
        provider_prompt: current.provider_prompt ?? `Use ${SHARED_PROMPT_REF_TOKEN}.`,
        prompts: nextPrompts,
      };
    }

    updateInputs({
      prompt_config: {
        ...module.inputs.prompt_config,
        prompt_mode: mode,
        provider_configs: nextProviderConfigs,
      },
    });
  };

  const promptGroups = useMemo<PromptEditorGroup[]>(() => {
    const systemItems = Array.isArray(module.inputs.prompt_config.system)
      ? module.inputs.prompt_config.system
      : module.inputs.prompt_config.system
        ? [module.inputs.prompt_config.system]
        : [];

    const userItems = Array.isArray(module.inputs.prompt_config.user)
      ? module.inputs.prompt_config.user
      : module.inputs.prompt_config.user
        ? [module.inputs.prompt_config.user]
        : [];

    const workspaceNodes: PromptEditorNode[] = [
      {
        id: "shared_prompt",
        label: "Shared Prompt",
        badge: "suggested",
        content: getSharedPrompt(module),
        actions: [
          {
            id: "edit-shared-schema",
            label: "Display Schema",
            alignmentKey: "display-schema",
            onClick: openContainerSchemaEditor,
          },
        ],
        move: {
          canReorderWithinParent: true,
          canMoveAcrossParents: false,
        },
      },
      ...module.inputs.providers.map((provider) => {
        const prompts = normalizePromptsForMode(
          getProviderPromptsMap(module, provider),
          promptMode
        );
        const providerNodeId = `provider:${provider}`;
        const allowedTargetParents = module.inputs.providers.map((p) => `provider:${p}`);

        return {
          id: providerNodeId,
          label: `${PROVIDER_LABELS[provider]} Provider Prompt`,
          badge: "suggested",
          content: getProviderPrompt(module, provider),
          actions: [
            {
              id: `edit-provider-schema:${provider}`,
              label: "Display Schema",
              alignmentKey: "display-schema",
              onClick: () => openProviderSchemaEditor(provider),
            },
          ],
          move: {
            canReorderWithinParent: true,
            canMoveAcrossParents: false,
          },
          children: Object.keys(prompts).map((promptId) => ({
            id: `subprompt:${provider}:${promptId}`,
            label: `${PROVIDER_LABELS[provider]} / ${promptId}`,
            badge: "suggested",
            content: getPromptText(prompts[promptId]?.prompt),
            move: {
              canReorderWithinParent: true,
              canMoveAcrossParents: true,
              allowedTargetParentIds: allowedTargetParents,
            },
            removable: false,
          })),
        } satisfies PromptEditorNode;
      }),
    ];

    return [
      {
        id: "system-prompts",
        title: "System Prompts",
        nodes: systemItems.map((content, index) => ({
          id: `system:${index}`,
          label: `System ${index + 1}`,
          badge: "system",
          content,
          move: {
            canReorderWithinParent: true,
            canMoveAcrossParents: false,
          },
        })),
        addActions: [
          {
            id: "add-system",
            label: "+ Add System",
            createNode: () => ({
              id: `system:new:${Date.now()}`,
              label: "System",
              badge: "system",
              content: "",
              move: {
                canReorderWithinParent: true,
                canMoveAcrossParents: false,
              },
            }),
          },
        ],
      },
      {
        id: "user-prompts",
        title: "User Prompts",
        nodes: userItems.map((content, index) => ({
          id: `user:${index}`,
          label: `User ${index + 1}`,
          badge: "user",
          content,
          move: {
            canReorderWithinParent: true,
            canMoveAcrossParents: false,
          },
        })),
        addActions: [
          {
            id: "add-user",
            label: "+ Add User",
            createNode: () => ({
              id: `user:new:${Date.now()}`,
              label: "User",
              badge: "user",
              content: "",
              move: {
                canReorderWithinParent: true,
                canMoveAcrossParents: false,
              },
            }),
          },
        ],
      },
      {
        id: "prompt-workspace",
        title: "Prompt Workspace",
        description: "Unified editing for shared, provider, and subprompt prompts.",
        nodes: workspaceNodes,
      },
    ];
  }, [
    module,
    openContainerSchemaEditor,
    openProviderSchemaEditor,
    promptMode,
  ]);

  return (
    <>
      <ModuleNodeShell
        expanded
        borderClass="border-rose-500/50"
        badgeText="Media"
        badgeClass="bg-rose-500"
        moduleId="media.generateV2"
        title={
          <Input
            className="h-7 w-full border-0 px-0 text-sm font-semibold"
            value={module.name}
            onChange={(e) => onChange({ ...module, name: e.target.value })}
          />
        }
        actions={
          <>
            {onViewState && (
              <Button
                size="sm"
                variant="ghost"
                className="h-6 px-2 text-xs"
                onClick={onViewState}
              >
                State
              </Button>
            )}
            {onPreview && (
              <Button
                size="sm"
                variant="ghost"
                className="h-6 px-2 text-xs"
                onClick={onPreview}
              >
                Preview
              </Button>
            )}
            <Button
              size="sm"
              variant="ghost"
              className="h-6 px-2 text-xs"
              onClick={onCollapse}
            >
              Collapse
            </Button>
          </>
        }
        bodyClassName="space-y-3"
      >
        <div className="space-y-3">
          <div className="rounded-md border p-2 space-y-1">
            <Label className="text-xs">Action Type</Label>
            <div className="ui-segmented-track">
              {(Object.keys(ACTION_TYPE_LABELS) as ActionType[]).map((type) => (
                <button
                  key={type}
                  type="button"
                  className={`flex-1 rounded px-2 py-1 ${actionType === type ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`}
                  onClick={() => handleActionTypeChange(type)}
                >
                  {ACTION_TYPE_LABELS[type].split(" ")[0]}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-md border p-2 space-y-2">
            <Label className="text-xs">Providers</Label>
            <div className="flex flex-wrap gap-1">
              {availableProviders.map((provider) => {
                const active = module.inputs.providers.includes(provider);
                return (
                  <button
                    key={provider}
                    type="button"
                    className={`rounded border px-2 py-1 text-[11px] ${active ? "bg-primary/15 border-primary" : "hover:bg-muted"}`}
                    onClick={() => handleProviderToggle(provider)}
                  >
                    {PROVIDER_LABELS[provider]}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="rounded-md border p-2 space-y-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs">Prompt Configuration</Label>
              <div className="flex items-center gap-1">
                <Button
                  size="sm"
                  variant="outline"
                  className="h-6 px-2 text-xs"
                  onClick={() => setIsWorkspaceOpen(true)}
                >
                  Open Prompt Workspace
                </Button>
              </div>
            </div>
            <div className="space-y-1 text-[11px] text-muted-foreground">
              <p>{module.inputs.prompt_config.system ? "System configured" : "No system prompt"}</p>
              <p>{module.inputs.prompt_config.user ? "User prompt configured" : "No user prompt"}</p>
              <p>Mode: {promptMode}</p>
              <p>
                {Object.values(module.inputs.prompt_config.provider_configs || {}).filter(
                  (v) => getPromptText(v?.provider_prompt).trim().length > 0
                ).length} provider-specific prompt(s)
              </p>
            </div>
            <div className="space-y-1">
              <Label className="text-[11px] text-muted-foreground">Prompt Mode</Label>
              <div className="ui-segmented-track">
                {(["single", "multiple"] as PromptMode[]).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    className={`flex-1 rounded px-2 py-1 text-[11px] ${promptMode === mode ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`}
                    onClick={() => handlePromptModeChange(mode)}
                  >
                    {mode}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-md border p-2 space-y-1">
            <Label className="text-xs">Outputs to State</Label>
            <Input className="h-7 text-xs" value={module.outputs_to_state.selected_content_id} onChange={(e) => updateOutputs("selected_content_id", e.target.value)} />
            <Input className="h-7 text-xs" value={module.outputs_to_state.selected_content} onChange={(e) => updateOutputs("selected_content", e.target.value)} />
            <Input className="h-7 text-xs" value={module.outputs_to_state.generations} onChange={(e) => updateOutputs("generations", e.target.value)} />
            <Input className="h-7 text-xs" value={module.outputs_to_state.generated_prompts} onChange={(e) => updateOutputs("generated_prompts", e.target.value)} />
          </div>
        </div>
      </ModuleNodeShell>

      <PromptEditor
        open={isWorkspaceOpen}
        onOpenChange={setIsWorkspaceOpen}
        groups={promptGroups}
        stateVariables={[] as StateVariable[]}
        onSave={(groups) => {
          const systemGroup = groups.find((g) => g.id === "system-prompts");
          const userGroup = groups.find((g) => g.id === "user-prompts");
          const workspaceGroup = groups.find((g) => g.id === "prompt-workspace");

          const system = (systemGroup?.nodes || []).map((node) => node.content);
          const userItems = (userGroup?.nodes || []).map((node) => node.content);
          const workspaceNodes = workspaceGroup?.nodes || [];

          const sharedNode = workspaceNodes.find((node) => node.id === "shared_prompt");
          const sharedText = sharedNode ? getPromptText(sharedNode.content) : "";

          const nextProviderConfigs: Partial<Record<ProviderId, ProviderConfig>> = {};
          const currentProviderConfigs = module.inputs.prompt_config.provider_configs || {};

          for (const provider of module.inputs.providers) {
            const currentConfig = currentProviderConfigs[provider];
            const providerNode = workspaceNodes.find((node) => node.id === `provider:${provider}`);
            const currentRaw = currentConfig?.provider_prompt;
            const currentText = getPromptText(currentRaw);
            const nextProviderPromptValue = providerNode ? getPromptText(providerNode.content) : "";
            const ensuredDisplaySchema =
              currentConfig?.display_schema ||
              createDefaultProviderConfig(provider, actionType).display_schema;

            const prompts = normalizePromptsForMode(getProviderPromptsMap(module, provider), promptMode);
            const providerChildren = providerNode?.children || [];
            for (const promptId of Object.keys(prompts)) {
              const subpromptNode = providerChildren.find(
                (child) => child.id === `subprompt:${provider}:${promptId}`
              );
              if (subpromptNode) {
                prompts[promptId] = {
                  ...prompts[promptId],
                  prompt: getPromptText(subpromptNode.content),
                };
              }
            }

            nextProviderConfigs[provider] = {
              ...(currentConfig || {}),
              provider_prompt:
                currentRaw && nextProviderPromptValue === currentText
                  ? currentRaw
                  : nextProviderPromptValue,
              prompts,
              display_schema: ensuredDisplaySchema,
            };
          }

          const currentSharedRaw = module.inputs.prompt_config.shared_prompt;
          const currentSharedText = getPromptText(currentSharedRaw);
          const baseContainerSchema =
            module.inputs.prompt_config.container_schema || createDefaultContainerSchema();
          const stitchedContainer = stitchContainerWithProviders(
            baseContainerSchema,
            module.inputs.providers,
            nextProviderConfigs,
            actionType
          );

          const normalizedUserItems = userItems.map((item) => {
            if (typeof item === "string") return item;
            if (isJsonRefObject(item)) return item;
            if (typeof item === "object" && item !== null) {
              return (item as { content?: string }).content ?? "";
            }
            return "";
          });

          const nextUser =
            normalizedUserItems.length === 0
              ? ""
              : normalizedUserItems.length === 1
                ? normalizedUserItems[0]
                : normalizedUserItems;

          updateInputs({
            prompt_config: {
              ...module.inputs.prompt_config,
              system,
              user: nextUser,
              prompt_mode: promptMode,
              shared_prompt:
                currentSharedRaw && sharedText === currentSharedText
                  ? currentSharedRaw
                  : sharedText,
              container_schema: stitchedContainer,
              provider_configs: nextProviderConfigs,
            },
          });
        }}
      />

      <Dialog open={isUxEditorOpen} onOpenChange={setIsUxEditorOpen}>
        <DialogContent size="full" className="h-[90vh] max-h-[90vh] flex flex-col p-0">
          <DialogHeader className="px-6 pt-6 pb-2">
            <DialogTitle>
              {uxEditMode === "container"
                ? "Edit Container Display Schema"
                : `Edit ${uxProviderId ? PROVIDER_LABELS[uxProviderId] : "Provider"} Display Schema`}
            </DialogTitle>
            <DialogDescription>
              {uxEditMode === "container"
                ? "Edit container-level UX schema. Provider blocks are stitched from provider configs when saved."
                : "Edit selected provider UX schema only. Container schema remains unchanged."}
            </DialogDescription>
          </DialogHeader>

          <div className="flex-1 min-h-0 overflow-hidden">
            <UxSchemaEditor
              displaySchema={uxDraftSchema}
              dataSchema={uxDataSchema}
              data={uxPreviewData}
              onChange={(next) => {
                setUxDraftSchema(next);
                setHasEditedUxSchema(true);
              }}
              customPreview={
                runtimePreview ? (
                  <EmbeddedRuntimePreview
                    request={runtimeRequest}
                    busy={runtimePreview.busy || isPreviewRefreshing}
                    error={runtimePreview.error}
                    mockMode={runtimePreview.mockMode}
                    scale={previewScale}
                    getVirtualDb={runtimePreview.getVirtualDb}
                    getVirtualRunId={runtimePreview.getVirtualRunId}
                    getWorkflow={runtimePreview.getWorkflow}
                    onVirtualDbUpdate={runtimePreview.onVirtualDbUpdate}
                  />
                ) : (
                  <div className="p-3 text-xs text-muted-foreground">
                    Runtime preview is unavailable for this editor context.
                  </div>
                )
              }
              previewControls={
                onPreviewWithOverride ? (
                  <>
                    <label className="flex items-center gap-2 text-xs text-muted-foreground">
                      <Checkbox
                        checked={autoRefreshPreview}
                        onCheckedChange={(checked) =>
                          setAutoRefreshPreview(checked === true)
                        }
                      />
                      Auto-refresh
                    </label>
                    <Button
                      variant="outline"
                      size="sm"
                      className="w-32"
                      onClick={() => {
                        void runRuntimePreview();
                      }}
                      disabled={isPreviewRefreshing}
                    >
                      {isPreviewRefreshing ? "Refreshing..." : "Refresh Preview"}
                    </Button>
                    <label className="flex items-center gap-2 text-xs text-muted-foreground">
                      Zoom
                      <select
                        className="ui-control-compact h-8"
                        value={String(previewScale)}
                        onChange={(e) => setPreviewScale(Number(e.target.value))}
                      >
                        <option value="0.6">60%</option>
                        <option value="0.7">70%</option>
                        <option value="0.85">85%</option>
                        <option value="1">100%</option>
                      </select>
                    </label>
                  </>
                ) : undefined
              }
              readonly_start={uxReadonlyStartPath}
              readonly_end={uxReadonlyEndPath}
            />
          </div>

          <DialogFooter className="px-6 py-4 border-t">
            <Button variant="outline" onClick={() => setIsUxEditorOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleSaveUxSchema}>Save UX Schema</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function MediaGenerateV2NodeComponent({ id, data }: NodeProps) {
  const {
    module,
    onModuleChange,
    expanded,
    onExpandedChange,
    onViewState,
    onPreview,
    onPreviewWithOverride,
    runtimePreview,
  } = data as unknown as MediaGenerateV2NodeData;
  const containerRef = useRef<HTMLDivElement>(null);

  useReportNodeHeight(id, containerRef, expanded);

  const handleExpand = useCallback(() => {
    onExpandedChange(true);
  }, [onExpandedChange]);

  const handleCollapse = useCallback(() => {
    onExpandedChange(false);
  }, [onExpandedChange]);

  return (
    <div ref={containerRef} className="relative">
      <Handle type="target" position={Position.Top} id="in" className="!bg-primary" />
      {expanded ? (
        <ExpandedView
          module={module}
          onChange={onModuleChange}
          onCollapse={handleCollapse}
          onViewState={onViewState}
          onPreview={onPreview}
          onPreviewWithOverride={onPreviewWithOverride}
          runtimePreview={runtimePreview}
        />
      ) : (
        <CollapsedView
          module={module}
          onExpand={handleExpand}
          onViewState={onViewState}
          onPreview={onPreview}
        />
      )}
      <Handle type="source" position={Position.Bottom} id="out" className="!bg-primary" />
    </div>
  );
}

export const MediaGenerateV2Node = memo(MediaGenerateV2NodeComponent);
