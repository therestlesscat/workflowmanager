/**
 * InteractionHost - Container for interaction variants.
 *
 * In dev mode: Shows checkboxes to toggle visibility of different variants.
 * In prod mode: Shows only the selected variant.
 *
 * All visible variants share the same state - changes in one sync to others.
 */

import { useState, useCallback, useMemo } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Settings2 } from "lucide-react";
import type { InteractionRequest, InteractionResponseData } from "@/lib/types";
import type { InteractionTypeId } from "./types";
import type {
  SelectListState,
  TextInputState,
  ConfirmState,
  StructuredSelectState,
  ReviewGroupedState,
  FileInputState,
  FileDownloadState,
} from "@/lib/interaction-state";
import {
  createSelectListState,
  selectListStateToResponse,
  validateSelectListState,
  createTextInputState,
  textInputStateToResponse,
  validateTextInputState,
  createConfirmState,
  confirmStateToResponse,
  validateConfirmState,
  createStructuredSelectState,
  structuredSelectStateToResponse,
  validateStructuredSelectState,
  createReviewGroupedState,
  reviewGroupedStateToResponse,
  createFileInputState,
  fileInputStateToResponse,
  createFileDownloadState,
  fileDownloadStateToResponse,
  validateFileDownloadState,
} from "@/lib/interaction-state";
import { selectListControlledVariants } from "./select-list";
import { textInputControlledVariants } from "./text-input";
import { confirmControlledVariants } from "./confirm";
import { structuredSelectControlledVariants } from "./structured-select";
import { reviewGroupedControlledVariants } from "./review-grouped";
import { fileInputControlledVariants } from "./file-input";
import { fileDownloadControlledVariants } from "./file-download";

// =============================================================================
// Settings
// =============================================================================

interface InteractionHostSettings {
  devMode: boolean;
  visibleVariants: string[];
  selectedVariant: string; // For production mode
}

const DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["checkbox", "cards", "chips", "dropdown"],
  selectedVariant: "checkbox",
};

function loadSettings(interactionType: InteractionTypeId): InteractionHostSettings {
  try {
    const stored = localStorage.getItem(`interaction-host-${interactionType}`);
    if (stored) {
      return { ...DEFAULT_SETTINGS, ...JSON.parse(stored) };
    }
  } catch {
    // Ignore localStorage errors
  }
  return DEFAULT_SETTINGS;
}

function saveSettings(interactionType: InteractionTypeId, settings: InteractionHostSettings) {
  try {
    localStorage.setItem(`interaction-host-${interactionType}`, JSON.stringify(settings));
  } catch {
    // Ignore localStorage errors
  }
}

// =============================================================================
// Select List Host
// =============================================================================

interface SelectListHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function SelectListHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: SelectListHostProps) {
  const options = request.options || [];
  const minSelections = request.min_selections || 1;
  const maxSelections = request.max_selections || options.length;

  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() =>
    loadSettings("select_from_list")
  );
  const [showSettings, setShowSettings] = useState(false);

  // Shared state across all variants
  const [state, setState] = useState<SelectListState>(() =>
    createSelectListState(options, request.default_selection as number | number[] | undefined)
  );

  const validatedState = useMemo(
    () => validateSelectListState(state, minSelections, maxSelections),
    [state, minSelections, maxSelections]
  );

  const handleStateChange = useCallback((newState: SelectListState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = selectListStateToResponse(validatedState, request.interaction_id);
    onSubmit(response);
  }, [validatedState, request.interaction_id, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      saveSettings("select_from_list", newSettings);
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      saveSettings("select_from_list", newSettings);
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      saveSettings("select_from_list", newSettings);
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return selectListControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return selectListControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              /* Variant checkboxes for dev mode */
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {selectListControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              /* Single variant selection for prod mode */
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {selectListControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={validatedState}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        /* Single variant */
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={validatedState}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={false}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button
          onClick={handleSubmit}
          disabled={disabled || !validatedState.isValid}
        >
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Text Input Host
// =============================================================================

const TEXT_INPUT_DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["simple", "enhanced"],
  selectedVariant: "simple",
};

interface TextInputHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function TextInputHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: TextInputHostProps) {
  const allowEmpty = request.allow_empty ?? false;

  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() => {
    try {
      const stored = localStorage.getItem("interaction-host-text_input");
      if (stored) {
        return { ...TEXT_INPUT_DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch {
      // Ignore localStorage errors
    }
    return TEXT_INPUT_DEFAULT_SETTINGS;
  });
  const [showSettings, setShowSettings] = useState(false);

  // Shared state across all variants
  const [state, setState] = useState<TextInputState>(() =>
    createTextInputState(request.default_value)
  );

  const validatedState = useMemo(
    () => validateTextInputState(state, allowEmpty),
    [state, allowEmpty]
  );

  const handleStateChange = useCallback((newState: TextInputState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = textInputStateToResponse(validatedState, request.interaction_id);
    onSubmit(response);
  }, [validatedState, request.interaction_id, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      try {
        localStorage.setItem("interaction-host-text_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      try {
        localStorage.setItem("interaction-host-text_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      try {
        localStorage.setItem("interaction-host-text_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return textInputControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return textInputControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="text-dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="text-dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {textInputControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`text-variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`text-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {textInputControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`text-prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`text-prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={validatedState}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={validatedState}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={false}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button
          onClick={handleSubmit}
          disabled={disabled || !validatedState.isValid}
        >
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Confirm Host
// =============================================================================

const CONFIRM_DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["buttons", "cards"],
  selectedVariant: "buttons",
};

interface ConfirmHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function ConfirmHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: ConfirmHostProps) {
  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() => {
    try {
      const stored = localStorage.getItem("interaction-host-confirm");
      if (stored) {
        return { ...CONFIRM_DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch {
      // Ignore localStorage errors
    }
    return CONFIRM_DEFAULT_SETTINGS;
  });
  const [showSettings, setShowSettings] = useState(false);

  // Shared state across all variants
  const [state, setState] = useState<ConfirmState>(() =>
    createConfirmState(request.default_confirm)
  );

  const validatedState = useMemo(
    () => validateConfirmState(state),
    [state]
  );

  const handleStateChange = useCallback((newState: ConfirmState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = confirmStateToResponse(validatedState, request.interaction_id);
    onSubmit(response);
  }, [validatedState, request.interaction_id, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      try {
        localStorage.setItem("interaction-host-confirm", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      try {
        localStorage.setItem("interaction-host-confirm", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      try {
        localStorage.setItem("interaction-host-confirm", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return confirmControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return confirmControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="confirm-dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="confirm-dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {confirmControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`confirm-variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`confirm-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {confirmControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`confirm-prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`confirm-prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={validatedState}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={validatedState}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={false}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button
          onClick={handleSubmit}
          disabled={disabled || !validatedState.isValid}
        >
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Structured Select Host
// =============================================================================

const STRUCTURED_SELECT_DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["cards", "list"],
  selectedVariant: "cards",
};

interface StructuredSelectHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function StructuredSelectHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: StructuredSelectHostProps) {
  const displayData = request.display_data || {};
  // multi_select from display_data is the source of truth
  // Server defaults max_selections to 1, so we override based on multi_select
  const multiSelect = displayData.multi_select === true;
  const minSelections = request.min_selections || 1;
  const maxSelections = multiSelect ? 999 : (request.max_selections || 1);

  // Debug: log interaction data
  console.log("[StructuredSelectHost] Request:", {
    interaction_type: request.interaction_type,
    title: request.title,
    multiSelect,
    minSelections,
    maxSelections,
    displayData_keys: Object.keys(displayData),
    display_data_multi_select: displayData.multi_select,
    request_max_selections: request.max_selections,
    schema_type: (displayData.schema as Record<string, unknown>)?.type,
    data_length: Array.isArray(displayData.data) ? displayData.data.length : "not array",
  });

  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() => {
    try {
      const stored = localStorage.getItem("interaction-host-select_from_structured");
      if (stored) {
        return { ...STRUCTURED_SELECT_DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch {
      // Ignore localStorage errors
    }
    return STRUCTURED_SELECT_DEFAULT_SETTINGS;
  });
  const [showSettings, setShowSettings] = useState(false);

  // Shared state across all variants
  const [state, setState] = useState<StructuredSelectState>(() =>
    createStructuredSelectState()
  );

  const validatedState = useMemo(
    () => validateStructuredSelectState(state, minSelections, maxSelections),
    [state, minSelections, maxSelections]
  );

  const handleStateChange = useCallback((newState: StructuredSelectState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = structuredSelectStateToResponse(validatedState, request.interaction_id, multiSelect);
    onSubmit(response);
  }, [validatedState, request.interaction_id, multiSelect, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      try {
        localStorage.setItem("interaction-host-select_from_structured", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      try {
        localStorage.setItem("interaction-host-select_from_structured", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      try {
        localStorage.setItem("interaction-host-select_from_structured", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return structuredSelectControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return structuredSelectControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="structured-dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="structured-dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {structuredSelectControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`structured-variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`structured-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {structuredSelectControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`structured-prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`structured-prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={validatedState}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={validatedState}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={false}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button
          onClick={handleSubmit}
          disabled={disabled || !validatedState.isValid}
        >
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Review Grouped Host
// =============================================================================

const REVIEW_GROUPED_DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["cards", "list"],
  selectedVariant: "cards",
};

interface ReviewGroupedHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function ReviewGroupedHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: ReviewGroupedHostProps) {
  const displayData = request.display_data || {};
  const retryable = displayData.retryable as { options?: Array<{ mode: string }> } | undefined;

  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() => {
    try {
      const stored = localStorage.getItem("interaction-host-review_grouped");
      if (stored) {
        return { ...REVIEW_GROUPED_DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch {
      // Ignore localStorage errors
    }
    return REVIEW_GROUPED_DEFAULT_SETTINGS;
  });
  const [showSettings, setShowSettings] = useState(false);

  // Track the selected action mode
  const [actionMode, setActionMode] = useState<"continue" | "retry">("continue");

  // Shared state across all variants
  const [state, setState] = useState<ReviewGroupedState>(() =>
    createReviewGroupedState()
  );

  const handleStateChange = useCallback((newState: ReviewGroupedState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = reviewGroupedStateToResponse(state, request.interaction_id, actionMode);
    onSubmit(response);
  }, [state, request.interaction_id, actionMode, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      try {
        localStorage.setItem("interaction-host-review_grouped", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      try {
        localStorage.setItem("interaction-host-review_grouped", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      try {
        localStorage.setItem("interaction-host-review_grouped", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return reviewGroupedControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return reviewGroupedControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  // Custom submit handler that tracks action mode
  const handleVariantSubmit = useCallback(() => {
    // Check if we have feedback - if so, it's a retry
    const hasFeedback = Object.keys(state.feedbackByGroup).some(
      (k) => state.feedbackByGroup[k]
    );
    setActionMode(hasFeedback ? "retry" : "continue");
    handleSubmit();
  }, [state.feedbackByGroup, handleSubmit]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="review-dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="review-dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {reviewGroupedControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`review-variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`review-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {reviewGroupedControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`review-prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`review-prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={state}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                  onSubmit={handleVariantSubmit}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={state}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={!retryable}
              onSubmit={handleVariantSubmit}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons (only if no retryable options) */}
      {!retryable && (
        <div className="flex gap-2 justify-end pt-2">
          {onCancel && (
            <Button variant="outline" onClick={onCancel} disabled={disabled}>
              Cancel
            </Button>
          )}
          <Button onClick={handleSubmit} disabled={disabled}>
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}

// =============================================================================
// File Input Host
// =============================================================================

const FILE_INPUT_DEFAULT_SETTINGS: InteractionHostSettings = {
  devMode: true,
  visibleVariants: ["dropzone", "text"],
  selectedVariant: "dropzone",
};

interface FileInputHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function FileInputHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: FileInputHostProps) {
  // Settings
  const [settings, setSettings] = useState<InteractionHostSettings>(() => {
    try {
      const stored = localStorage.getItem("interaction-host-file_input");
      if (stored) {
        return { ...FILE_INPUT_DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch {
      // Ignore localStorage errors
    }
    return FILE_INPUT_DEFAULT_SETTINGS;
  });
  const [showSettings, setShowSettings] = useState(false);

  // Shared state across all variants
  const [state, setState] = useState<FileInputState>(() =>
    createFileInputState()
  );

  const handleStateChange = useCallback((newState: FileInputState) => {
    setState(newState);
  }, []);

  const handleSubmit = useCallback(() => {
    const response = fileInputStateToResponse(state, request.interaction_id);
    onSubmit(response);
  }, [state, request.interaction_id, onSubmit]);

  const toggleVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newVisible = prev.visibleVariants.includes(variantId)
        ? prev.visibleVariants.filter((v) => v !== variantId)
        : [...prev.visibleVariants, variantId];

      const newSettings = { ...prev, visibleVariants: newVisible };
      try {
        localStorage.setItem("interaction-host-file_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const setSelectedVariant = useCallback((variantId: string) => {
    setSettings((prev) => {
      const newSettings = { ...prev, selectedVariant: variantId };
      try {
        localStorage.setItem("interaction-host-file_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  const toggleDevMode = useCallback(() => {
    setSettings((prev) => {
      const newSettings = { ...prev, devMode: !prev.devMode };
      try {
        localStorage.setItem("interaction-host-file_input", JSON.stringify(newSettings));
      } catch {
        // Ignore
      }
      return newSettings;
    });
  }, []);

  // Get variants to display
  const visibleVariants = useMemo(() => {
    if (settings.devMode) {
      return fileInputControlledVariants.filter((v) =>
        settings.visibleVariants.includes(v.id)
      );
    }
    return fileInputControlledVariants.filter(
      (v) => v.id === settings.selectedVariant
    );
  }, [settings]);

  return (
    <div className="space-y-4">
      {/* Header with settings toggle */}
      <div className="flex items-center justify-between">
        <div>
          {request.title && (
            <h3 className="text-lg font-semibold">{request.title}</h3>
          )}
          {request.prompt && (
            <p className="text-base text-foreground/80 whitespace-pre-line mt-1">{request.prompt}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
          className="shrink-0"
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings panel */}
      {showSettings && (
        <Card className="bg-muted/50">
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium">Display Settings</CardTitle>
          </CardHeader>
          <CardContent className="py-3 space-y-4">
            {/* Dev mode toggle */}
            <div className="flex items-center gap-2">
              <Checkbox
                id="file-dev-mode"
                checked={settings.devMode}
                onCheckedChange={toggleDevMode}
              />
              <Label htmlFor="file-dev-mode" className="text-sm">
                Dev Mode (show multiple variants)
              </Label>
            </div>

            <Separator />

            {settings.devMode ? (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Visible variants:</p>
                <div className="grid grid-cols-2 gap-2">
                  {fileInputControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`file-variant-${variant.id}`}
                        checked={settings.visibleVariants.includes(variant.id)}
                        onCheckedChange={() => toggleVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`file-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Selected variant:</p>
                <div className="grid grid-cols-2 gap-2">
                  {fileInputControlledVariants.map((variant) => (
                    <div key={variant.id} className="flex items-center gap-2">
                      <Checkbox
                        id={`file-prod-variant-${variant.id}`}
                        checked={settings.selectedVariant === variant.id}
                        onCheckedChange={() => setSelectedVariant(variant.id)}
                      />
                      <Label
                        htmlFor={`file-prod-variant-${variant.id}`}
                        className="text-sm cursor-pointer"
                      >
                        {variant.name}
                      </Label>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Variants grid */}
      {settings.devMode && visibleVariants.length > 1 ? (
        <div className="grid gap-6" style={{
          gridTemplateColumns: `repeat(${Math.min(visibleVariants.length, 2)}, 1fr)`,
        }}>
          {visibleVariants.map((variant) => (
            <Card key={variant.id} className="overflow-hidden">
              <CardHeader className="py-2 px-4 bg-muted/50">
                <CardTitle className="text-sm font-medium">{variant.name}</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <variant.component
                  request={{ ...request, title: undefined, prompt: undefined }}
                  state={state}
                  onStateChange={handleStateChange}
                  disabled={disabled}
                  showSubmitButton={false}
                />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        visibleVariants.length > 0 && (() => {
          const VariantComponent = visibleVariants[0].component;
          return (
            <VariantComponent
              request={{ ...request, title: undefined, prompt: undefined }}
              state={state}
              onStateChange={handleStateChange}
              disabled={disabled}
              showSubmitButton={false}
            />
          );
        })()
      )}

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button
          onClick={handleSubmit}
          disabled={disabled || !state.isValid}
        >
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// File Download Host (simplified - single variant)
// =============================================================================

interface FileDownloadHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function FileDownloadHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: FileDownloadHostProps) {
  const [state, setState] = useState<FileDownloadState>(() =>
    createFileDownloadState()
  );

  const handleStateChange = useCallback((newState: FileDownloadState) => {
    setState(validateFileDownloadState(newState));
  }, []);

  const handleSubmit = useCallback(() => {
    const response = fileDownloadStateToResponse(state, request.interaction_id);
    onSubmit(response);
  }, [state, request.interaction_id, onSubmit]);

  // Get the single variant component
  const VariantComponent = fileDownloadControlledVariants[0].component;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div>
        {request.title && (
          <h3 className="text-lg font-semibold">{request.title}</h3>
        )}
        {request.prompt && (
          <p className="text-base text-foreground/80 whitespace-pre-line mt-1">
            {request.prompt}
          </p>
        )}
      </div>

      {/* File download component */}
      <VariantComponent
        request={{ ...request, title: undefined, prompt: undefined }}
        state={state}
        onStateChange={handleStateChange}
        disabled={disabled}
        showSubmitButton={false}
      />

      {/* Submit/Cancel buttons */}
      <div className="flex gap-2 justify-end pt-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button onClick={handleSubmit} disabled={disabled || !state.isValid}>
          Continue
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Generic Interaction Host (routes to specific hosts)
// =============================================================================

interface InteractionHostProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

export function InteractionHost({
  request,
  onSubmit,
  onCancel,
  disabled,
}: InteractionHostProps) {
  switch (request.interaction_type) {
    case "select_from_list":
      return (
        <SelectListHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "text_input":
      return (
        <TextInputHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "confirm":
      return (
        <ConfirmHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "select_from_structured":
      return (
        <StructuredSelectHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "review_grouped":
      return (
        <ReviewGroupedHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "file_input":
      return (
        <FileInputHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    case "file_download":
      return (
        <FileDownloadHost
          request={request}
          onSubmit={onSubmit}
          onCancel={onCancel}
          disabled={disabled}
        />
      );

    default:
      return (
        <div className="p-4 text-center text-muted-foreground">
          Unsupported interaction type: {request.interaction_type}
        </div>
      );
  }
}
