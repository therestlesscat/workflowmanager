/**
 * SliderInputRenderer - Numeric slider input renderer.
 *
 * Behavior:
 * - readonly mode: renders value as number
 * - active mode: renders slider with current value display
 * - supports minimum/maximum from schema
 */

import { cn } from "@/lib/utils";
import { Slider } from "@/components/ui/slider";
import { useInputOptional } from "../InputContext";

// =============================================================================
// Types
// =============================================================================

interface SliderInputRendererProps {
  /** Path to this value in the input context */
  path: string[];
  /** Current value (for uncontrolled/display mode) */
  value?: number;
  /** Minimum value */
  min: number;
  /** Maximum value */
  max: number;
  /** Step increment */
  step?: number;
  /** Field label */
  label?: string;
  /** Additional CSS classes */
  className?: string;
  /** Show value display */
  showValue?: boolean;
  /** Direct onChange handler (used when not in InputContext) */
  onChange?: (value: number) => void;
  /** Direct disabled state (used when not in InputContext) */
  disabled?: boolean;
  /** Direct readonly state (used when not in InputContext) */
  readonly?: boolean;
}

// =============================================================================
// Component
// =============================================================================

export function SliderInputRenderer({
  path,
  value: propValue,
  min,
  max,
  step = 1,
  label,
  className,
  showValue = true,
  onChange: propOnChange,
  disabled: propDisabled,
  readonly: propReadonly,
}: SliderInputRendererProps) {
  const inputContext = useInputOptional();

  // Determine value source - prefer context value, fall back to prop default
  const contextValue = inputContext?.getValue(path);
  const rawValue = contextValue ?? propValue;
  const value = typeof rawValue === "number" ? rawValue : min;

  // Determine state
  const disabled = inputContext?.disabled ?? propDisabled ?? false;
  const readonly = inputContext?.readonly ?? propReadonly ?? false;
  const error = inputContext?.getError(path);

  // Handle change
  const handleChange = (values: number[]) => {
    const newValue = values[0];
    if (inputContext) {
      inputContext.setValue(path, newValue);
    } else {
      propOnChange?.(newValue);
    }
  };

  // Readonly mode - render as number
  if (readonly) {
    return (
      <div className={cn("text-sm", className)}>
        {label && (
          <span className="font-medium text-muted-foreground block mb-1">
            {label}
          </span>
        )}
        <div className="text-foreground">{value}</div>
      </div>
    );
  }

  // Active mode - render slider
  return (
    <div className={cn("space-y-2", className)}>
      {(label || showValue) && (
        <div className="flex items-center justify-between">
          {label && (
            <label className="text-sm font-medium text-foreground">
              {label}
            </label>
          )}
          {showValue && (
            <span className="text-sm text-muted-foreground tabular-nums">
              {value}
            </span>
          )}
        </div>
      )}
      <Slider
        value={[value]}
        onValueChange={handleChange}
        min={min}
        max={max}
        step={step}
        disabled={disabled}
        className={cn(
          "w-full",
          error && "[&_[role=slider]]:border-destructive"
        )}
      />
      {error && (
        <p className="text-xs text-destructive">{error}</p>
      )}
    </div>
  );
}
