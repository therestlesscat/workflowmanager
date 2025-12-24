/**
 * Controlled confirm variant using cards.
 * Visual card selection for Yes/No.
 */

import { Check, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { ControlledConfirmProps } from "../types";
import { validateConfirmState } from "@/lib/interaction-state";

export function ConfirmCardsControlled({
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

      <div className="grid grid-cols-2 gap-4">
        <Card
          className={cn(
            "p-6 cursor-pointer transition-all text-center",
            state.value === true
              ? "border-green-500 bg-green-500/10 ring-2 ring-green-500"
              : "hover:border-muted-foreground/50",
            disabled && "opacity-50 cursor-not-allowed"
          )}
          onClick={() => !disabled && handleSelect(true)}
        >
          <div className="flex flex-col items-center gap-2">
            <div
              className={cn(
                "w-12 h-12 rounded-full flex items-center justify-center",
                state.value === true
                  ? "bg-green-500 text-white"
                  : "bg-muted"
              )}
            >
              <Check className="h-6 w-6" />
            </div>
            <span className="font-medium">{yesLabel}</span>
          </div>
        </Card>

        <Card
          className={cn(
            "p-6 cursor-pointer transition-all text-center",
            state.value === false
              ? "border-red-500 bg-red-500/10 ring-2 ring-red-500"
              : "hover:border-muted-foreground/50",
            disabled && "opacity-50 cursor-not-allowed"
          )}
          onClick={() => !disabled && handleSelect(false)}
        >
          <div className="flex flex-col items-center gap-2">
            <div
              className={cn(
                "w-12 h-12 rounded-full flex items-center justify-center",
                state.value === false
                  ? "bg-red-500 text-white"
                  : "bg-muted"
              )}
            >
              <X className="h-6 w-6" />
            </div>
            <span className="font-medium">{noLabel}</span>
          </div>
        </Card>
      </div>

      {request.default_confirm !== undefined && !state.isDirty && (
        <p className="text-xs text-muted-foreground text-center">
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
