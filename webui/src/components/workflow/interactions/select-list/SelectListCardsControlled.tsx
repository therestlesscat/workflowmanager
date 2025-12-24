/**
 * Controlled multi-select using clickable cards.
 */

import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { ControlledSelectListProps } from "../types";
import {
  toggleSelectListItem,
  validateSelectListState,
} from "@/lib/interaction-state";
import { getAddonDisplay, hexToStyle } from "@/lib/interaction-utils";

export function SelectListCardsControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledSelectListProps) {
  const options = request.options || [];
  const minSelections = request.min_selections || 1;
  const maxSelections = request.max_selections || options.length;
  const isMultiple = maxSelections > 1;

  const validatedState = validateSelectListState(state, minSelections, maxSelections);

  const handleToggle = (index: number) => {
    const newState = toggleSelectListItem(state, index, options, maxSelections);
    const validated = validateSelectListState(newState, minSelections, maxSelections);
    onStateChange(validated);
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
      )}

      <ScrollArea className="h-[350px] pr-4">
        <div className="grid gap-3">
          {options.map((option, index) => {
            const isSelected = state.selectedIndices.includes(index);
            const isDisabled =
              disabled ||
              (!isSelected && state.selectedIndices.length >= maxSelections);

            const { color: addonColor, suffix: addonSuffix } = getAddonDisplay(
              option.metadata || {}
            );

            return (
              <Card
                key={option.id}
                className={cn(
                  "relative p-4 cursor-pointer transition-all",
                  isSelected
                    ? "border-primary bg-primary/5 ring-1 ring-primary"
                    : "hover:border-muted-foreground/50",
                  isDisabled && !isSelected && "opacity-50 cursor-not-allowed"
                )}
                onClick={() => !isDisabled && handleToggle(index)}
              >
                {isSelected && (
                  <div className="absolute top-3 right-3">
                    <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
                      <Check className="h-3 w-3 text-primary-foreground" />
                    </div>
                  </div>
                )}
                <div className="pr-8">
                  <div
                    className="font-medium flex items-center gap-2"
                    style={addonColor ? hexToStyle(addonColor) : undefined}
                  >
                    {option.label}
                    {addonSuffix && (
                      <span className="text-xs text-muted-foreground">
                        {addonSuffix}
                      </span>
                    )}
                  </div>
                  {option.description && (
                    <div className="text-sm text-muted-foreground mt-1">
                      {option.description}
                    </div>
                  )}
                  {typeof option.metadata?.color === "string" ? (
                    <div className="flex items-center gap-2 mt-2">
                      <div
                        className="w-4 h-4 rounded border"
                        style={{ backgroundColor: option.metadata.color }}
                      />
                      <span className="text-xs text-muted-foreground">
                        {option.metadata.color}
                      </span>
                    </div>
                  ) : null}
                </div>
              </Card>
            );
          })}
        </div>
      </ScrollArea>

      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          {state.selectedIndices.length} of{" "}
          {isMultiple ? `${minSelections}-${maxSelections}` : "1"} selected
        </p>
        {showSubmitButton && onSubmit && (
          <Button
            onClick={onSubmit}
            disabled={disabled || !validatedState.isValid}
          >
            Continue
          </Button>
        )}
      </div>
    </div>
  );
}
