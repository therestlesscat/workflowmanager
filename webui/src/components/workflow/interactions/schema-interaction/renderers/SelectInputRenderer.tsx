/**
 * SelectInputRenderer - Dropdown select input renderer.
 *
 * Behavior:
 * - readonly mode: renders selected label as text
 * - active mode: renders select dropdown
 * - supports enum and enum_labels from schema
 */

import { cn } from "@/lib/utils";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useInputOptional } from "../InputContext";

// =============================================================================
// Types
// =============================================================================

interface SelectOption {
  value: string;
  label: string;
}

interface SelectInputRendererProps {
  /** Path to this value in the input context */
  path: string[];
  /** Current value (for uncontrolled/display mode) */
  value?: string;
  /** Available options */
  options: SelectOption[];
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
}

// =============================================================================
// Component
// =============================================================================

export function SelectInputRenderer({
  path,
  value: propValue,
  options,
  label,
  placeholder = "Select...",
  className,
  onChange: propOnChange,
  disabled: propDisabled,
  readonly: propReadonly,
}: SelectInputRendererProps) {
  const inputContext = useInputOptional();

  // Determine value source - prefer context value, fall back to prop default
  const contextValue = inputContext?.getValue(path) as string | undefined;
  const value = contextValue ?? propValue ?? "";

  // Determine state
  const disabled = inputContext?.disabled ?? propDisabled ?? false;
  const readonly = inputContext?.readonly ?? propReadonly ?? false;
  const error = inputContext?.getError(path);

  // Handle change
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
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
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
