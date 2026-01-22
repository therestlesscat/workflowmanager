/**
 * SelectInputRenderer - Dropdown select input renderer.
 *
 * Supports two modes:
 * 1. Simple mode: options prop with {value, label} array
 * 2. Controlled mode: enumData with objects + valueKey/labelKey + controls
 *
 * Controlled mode allows this select to update sibling fields when value changes.
 * Uses controls config to extract options from selected object and set them
 * as dynamic options for dependent fields.
 *
 * Behavior:
 * - readonly mode: renders selected label as text
 * - active mode: renders select dropdown
 * - supports enum and enum_labels from schema
 */

import { useEffect, useMemo, useRef } from "react";
import { cn } from "@/lib/utils";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useInputOptional, type DynamicOption } from "../InputContext";

// =============================================================================
// Types
// =============================================================================

export interface SelectOption {
  value: string;
  label: string;
}

/** Config for a controlled field */
export interface ControlConfig {
  /** Type of control - currently only "enum" is supported */
  type: "enum";
  /** Path to extract options from in the selected object (e.g., "params.sampler_combo") */
  enum_path: string;
  /** Key in each option object to use as value */
  value_key: string;
  /** Key in each option object to use as label (simple case) */
  label_key?: string;
  /** Format string for label using {field} placeholders (complex case) */
  label_format?: string;
  /** Index of option to auto-select (default: 0, use -1 for no auto-select) */
  default_index?: number;
  /** Reset field value when parent changes (default: false) */
  reset?: boolean;
}

interface SelectInputRendererProps {
  /** Path to this value in the input context */
  path: string[];
  /** Current value (for uncontrolled/display mode) */
  value?: string;
  /** Field label */
  label?: string;
  /** Placeholder text */
  placeholder?: string;
  /** Additional CSS classes */
  className?: string;
  /** Direct onChange handler (used when not in InputContext) */
  onChange?: (value: string) => void;
  /** Direct disabled state (used when not in InputContext) */
  disabled?: boolean;
  /** Direct readonly state (used when not in InputContext) */
  readonly?: boolean;

  // === Options can be provided in multiple ways ===

  /** Simple options array - {value, label}[] */
  options?: SelectOption[];

  /** Enum from schema - can be string[] or object[] */
  enumData?: unknown[];
  /** For object enum: key to use as value */
  valueKey?: string;
  /** For object enum: key to use as label */
  labelKey?: string;
  /** For object enum: format string for label with {field} placeholders */
  labelFormat?: string;
  /** Controls config for dependent fields */
  controls?: Record<string, ControlConfig>;
  /** Enum labels map (for string enums) */
  enumLabels?: Record<string, string>;
}

// =============================================================================
// Helpers
// =============================================================================

/**
 * Get a value from an object using a dot-separated path.
 */
function getByPath(obj: unknown, path: string): unknown {
  if (!obj || typeof obj !== "object") return undefined;

  const parts = path.split(".");
  let current: unknown = obj;

  for (const part of parts) {
    if (current === null || current === undefined) return undefined;
    if (typeof current !== "object") return undefined;
    current = (current as Record<string, unknown>)[part];
  }

  return current;
}

/**
 * Format a label string using {field} placeholders.
 * Example: "{sampler} / {scheduler}" with {sampler: "Euler", scheduler: "Karras"}
 * Returns: "Euler / Karras"
 */
function formatLabel(format: string, data: unknown): string {
  if (!data || typeof data !== "object") return String(data ?? "");

  return format.replace(/\{(\w+)\}/g, (_, key) => {
    const value = (data as Record<string, unknown>)[key];
    return value !== undefined ? String(value) : "";
  });
}

/**
 * Build options from an array of objects using value_key and label_key/label_format.
 */
function buildOptionsFromEnumData(
  items: unknown[],
  valueKey: string,
  labelKey?: string,
  labelFormat?: string
): SelectOption[] {
  return items
    .map((item) => {
      if (!item || typeof item !== "object") return null;

      const itemRecord = item as Record<string, unknown>;
      const rawValue = itemRecord[valueKey];

      // Convert value to string for SelectItem compatibility
      const value = typeof rawValue === "object"
        ? JSON.stringify(rawValue)
        : String(rawValue ?? "");

      let label: string;
      if (labelFormat) {
        // If value is an object, use it for formatting; otherwise use the item itself
        const valueData = typeof rawValue === "object" ? rawValue : itemRecord;
        label = formatLabel(labelFormat, valueData);
      } else if (labelKey) {
        label = String(itemRecord[labelKey] ?? value);
      } else {
        label = value;
      }

      return { value, label };
    })
    .filter((opt): opt is SelectOption => opt !== null);
}

/**
 * Build dynamic options from an array for controlled fields.
 * Stores the full source item for nested controls (when controlled field also controls others).
 */
function buildDynamicOptions(
  items: unknown[],
  valueKey: string,
  labelKey?: string,
  labelFormat?: string
): DynamicOption[] {
  return items
    .map((item) => {
      if (!item || typeof item !== "object") return null;

      const itemRecord = item as Record<string, unknown>;
      const value = itemRecord[valueKey];

      let label: string;
      if (labelFormat) {
        const valueData = typeof value === "object" ? value : itemRecord;
        label = formatLabel(labelFormat, valueData);
      } else if (labelKey) {
        label = String(itemRecord[labelKey] ?? "");
      } else if (Array.isArray(value)) {
        // For array values (like vae), join elements as plain text
        label = value.join(", ");
      } else {
        label = typeof value === "object" ? JSON.stringify(value) : String(value ?? "");
      }

      // Store full source item for nested controls
      return { value, label, sourceItem: item };
    })
    .filter((opt): opt is DynamicOption => opt !== null);
}

// =============================================================================
// Component
// =============================================================================

export function SelectInputRenderer({
  path,
  value: propValue,
  options: propOptions,
  enumData,
  valueKey,
  labelKey,
  labelFormat,
  controls,
  enumLabels,
  label,
  placeholder = "Select...",
  className,
  onChange: propOnChange,
  disabled: propDisabled,
  readonly: propReadonly,
}: SelectInputRendererProps) {
  const inputContext = useInputOptional();

  // Check for dynamic options from context (this field is controlled by another)
  const dynamicOptions = inputContext?.getDynamicOptions(path);

  // Determine mode based on what's provided
  const isObjectEnumMode = enumData !== undefined && valueKey !== undefined &&
    Array.isArray(enumData) && enumData.length > 0 && typeof enumData[0] === "object";
  const isPrimitiveEnumMode = Array.isArray(enumData) && enumData.length > 0 &&
    (typeof enumData[0] === "string" || typeof enumData[0] === "number");
  const hasDynamicOptions = dynamicOptions && dynamicOptions.length > 0;

  // Build options based on mode (priority: dynamic > object enum > primitive enum > prop options)
  const options = useMemo((): SelectOption[] => {
    // Dynamic options from controller field
    if (hasDynamicOptions) {
      return dynamicOptions!.map((opt) => ({
        value: typeof opt.value === "object" ? JSON.stringify(opt.value) : String(opt.value ?? ""),
        label: opt.label,
      }));
    }

    // Object enum with valueKey
    if (isObjectEnumMode) {
      return buildOptionsFromEnumData(enumData!, valueKey!, labelKey, labelFormat);
    }

    // Primitive enum (string or number array)
    if (isPrimitiveEnumMode) {
      return (enumData as (string | number)[]).map((val) => {
        const strVal = String(val);
        return {
          value: strVal,
          label: enumLabels?.[strVal] ?? strVal,
        };
      });
    }

    // Prop options
    return propOptions ?? [];
  }, [hasDynamicOptions, dynamicOptions, isObjectEnumMode, enumData, valueKey, labelKey, labelFormat, isPrimitiveEnumMode, enumLabels, propOptions]);

  // Determine value source - prefer context value, fall back to prop default
  const contextValue = inputContext?.getValue(path) as string | undefined;
  const value = contextValue ?? propValue ?? "";

  // Determine state
  const disabled = inputContext?.disabled ?? propDisabled ?? false;
  const readonly = inputContext?.readonly ?? propReadonly ?? false;
  const error = inputContext?.getError(path);

  // Get path prefix for sibling fields (remove last element which is this field's key)
  const siblingPathPrefix = useMemo(() => path.slice(0, -1), [path]);

  // Find the currently selected object (for fields with controls)
  // Supports both prop-based enum and dynamic options (controlled fields that also control others)
  const selectedObject = useMemo(() => {
    if (!controls || !value) return undefined;

    // Case 1: Prop-based enum (isObjectEnumMode)
    if (isObjectEnumMode && Array.isArray(enumData)) {
      return enumData.find((item) => {
        if (!item || typeof item !== "object") return false;
        const itemValue = (item as Record<string, unknown>)[valueKey!];
        const itemValueStr = typeof itemValue === "object"
          ? JSON.stringify(itemValue)
          : String(itemValue ?? "");
        return itemValueStr === value;
      });
    }

    // Case 2: Dynamic options (controlled field with nested controls)
    if (hasDynamicOptions && dynamicOptions) {
      const matchedOption = dynamicOptions.find((opt) => {
        const optValueStr = typeof opt.value === "object"
          ? JSON.stringify(opt.value)
          : String(opt.value ?? "");
        return optValueStr === value;
      });
      // Return the full source item for nested controls
      return matchedOption?.sourceItem;
    }

    return undefined;
  }, [controls, value, isObjectEnumMode, enumData, valueKey, hasDynamicOptions, dynamicOptions]);

  // Ref to track last updated value to prevent infinite loops
  const lastUpdatedValueRef = useRef<string | undefined>(undefined);

  // Effect to update controlled fields when selection changes
  // Runs for both prop-based enum and controlled fields with nested controls
  useEffect(() => {
    if (!controls || !inputContext) return;

    // Prevent infinite loop - only update if value actually changed
    if (lastUpdatedValueRef.current === value) return;
    lastUpdatedValueRef.current = value;

    // Handle case when value is cleared (undefined/empty)
    // We still need to reset controlled fields even if selectedObject is undefined
    const valueIsCleared = !value || value === "";

    for (const [fieldName, config] of Object.entries(controls)) {
      if (config.type !== "enum") continue;

      const fieldPath = [...siblingPathPrefix, fieldName];

      // If value is cleared, clear all controlled fields
      if (valueIsCleared) {
        inputContext.setDynamicOptions(fieldPath, []);
        if (config.reset) {
          inputContext.setValue(fieldPath, undefined);
        }
        continue;
      }

      // Value is set but no selectedObject found (shouldn't happen normally)
      if (!selectedObject) continue;

      // Get the array from the selected object
      const items = getByPath(selectedObject, config.enum_path);
      if (!Array.isArray(items) || items.length === 0) {
        // Clear options and reset value if no items found
        inputContext.setDynamicOptions(fieldPath, []);
        if (config.reset) {
          inputContext.setValue(fieldPath, undefined);
        }
        continue;
      }

      // Build options for this controlled field
      const fieldOptions = buildDynamicOptions(
        items,
        config.value_key,
        config.label_key,
        config.label_format
      );

      // Set dynamic options
      inputContext.setDynamicOptions(fieldPath, fieldOptions);

      // Reset field value if reset is enabled
      if (config.reset) {
        inputContext.setValue(fieldPath, undefined);
      }

      // Auto-select default index if field has no value (or was just reset)
      // Skip auto-selection if default_index is negative (explicitly optional)
      const defaultIndex = config.default_index ?? 0;
      if (defaultIndex >= 0 && fieldOptions.length > 0 && fieldOptions[defaultIndex]) {
        const currentFieldValue = config.reset ? undefined : inputContext.getValue(fieldPath);
        if (currentFieldValue === undefined) {
          inputContext.setValue(fieldPath, fieldOptions[defaultIndex].value);
        }
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]); // Only re-run when value changes

  // Handle change - effect will update controlled fields when value changes
  const handleChange = (newValue: string) => {
    if (inputContext) {
      inputContext.setValue(path, newValue);
    } else {
      propOnChange?.(newValue);
    }
  };

  // Find label for current value
  const selectedOption = options.find((opt) => opt.value === value);
  const displayLabel = selectedOption?.label ?? value;

  // Readonly mode - render as text
  if (readonly) {
    return (
      <div className={cn("text-sm", className)}>
        {label && (
          <span className="font-medium text-muted-foreground block mb-1">
            {label}
          </span>
        )}
        <div className="text-foreground">
          {displayLabel || (
            <span className="text-muted-foreground italic">Not selected</span>
          )}
        </div>
      </div>
    );
  }

  // Active mode - render select
  return (
    <div className={cn("space-y-1", className)}>
      {label && (
        <label className="text-sm font-medium text-foreground block">
          {label}
        </label>
      )}
      <Select
        value={value}
        onValueChange={handleChange}
        disabled={disabled}
      >
        <SelectTrigger
          className={cn(
            "w-full",
            error && "border-destructive focus:ring-destructive"
          )}
        >
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent>
          {options.map((option, index) => (
            <SelectItem key={`${option.value}-${index}`} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {error && (
        <p className="text-xs text-destructive">{error}</p>
      )}
    </div>
  );
}

// =============================================================================
// Helper
// =============================================================================

/**
 * Build options array from schema enum and enum_labels.
 */
export function buildOptionsFromSchema(
  enumValues?: string[],
  enumLabels?: Record<string, string>
): SelectOption[] {
  if (!enumValues) return [];
  return enumValues.map((value) => ({
    value,
    label: enumLabels?.[value] ?? value,
  }));
}
