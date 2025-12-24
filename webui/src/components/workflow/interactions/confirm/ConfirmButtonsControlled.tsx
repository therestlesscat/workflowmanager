/**
 * Controlled confirm variant using buttons.
 * Simple Yes/No buttons side by side.
 */

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { ControlledConfirmProps } from "../types";
import { validateConfirmState } from "@/lib/interaction-state";

export function ConfirmButtonsControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledConfirmProps) {
  const yesLabel = request.yes_label || "Yes";
  const noLabel = request.no_label || "No";
  const validatedState = validateConfirmState(state);

  const handleSelect = (value: boolean) => {
    onStateChange({
      ...state,
      value,
      isDirty: true,
      isValid: true,
    });
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
      )}

      <div className="flex gap-3">
        <Button
          variant={state.value === true ? "default" : "outline"}
          onClick={() => handleSelect(true)}
          disabled={disabled}
          className={cn(
            "flex-1",
            state.value === true && "ring-2 ring-primary ring-offset-2"
          )}
        >
          {yesLabel}
        </Button>
        <Button
          variant={state.value === false ? "default" : "outline"}
          onClick={() => handleSelect(false)}
          disabled={disabled}
          className={cn(
            "flex-1",
            state.value === false && "ring-2 ring-primary ring-offset-2"
          )}
        >
          {noLabel}
        </Button>
      </div>

      {request.default_confirm !== undefined && !state.isDirty && (
        <p className="text-xs text-muted-foreground">
          Default: {request.default_confirm ? yesLabel : noLabel}
        </p>
      )}

      {showSubmitButton && onSubmit && (
        <div className="flex justify-end">
          <Button
            onClick={onSubmit}
            disabled={disabled || !validatedState.isValid}
          >
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}
