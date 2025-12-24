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
import type { SelectListState, TextInputState, ConfirmState } from "@/lib/interaction-state";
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
} from "@/lib/interaction-state";
import { selectListControlledVariants } from "./select-list";
import { textInputControlledVariants } from "./text-input";
import { confirmControlledVariants } from "./confirm";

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
            <p className="text-sm text-muted-foreground mt-1">{request.prompt}</p>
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
            <p className="text-sm text-muted-foreground mt-1">{request.prompt}</p>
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
            <p className="text-sm text-muted-foreground mt-1">{request.prompt}</p>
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

    // TODO: Add other interaction types

    default:
      return (
        <div className="p-4 text-center text-muted-foreground">
          Unsupported interaction type: {request.interaction_type}
        </div>
      );
  }
}
