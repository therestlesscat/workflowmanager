/**
 * Controlled multi-select using checkbox list.
 * State is managed by parent component.
 */

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Card } from "@/components/ui/card";
import type { ControlledSelectListProps } from "../types";
import {
  toggleSelectListItem,
  validateSelectListState,
} from "@/lib/interaction-state";
import { getAddonDisplay, hexToStyle } from "@/lib/interaction-utils";

export function SelectListCheckboxControlled({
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

      <Card className="p-0 overflow-hidden">
        <ScrollArea className="h-[350px]">
          <div className="divide-y">
            {options.map((option, index) => {
              const isSelected = state.selectedIndices.includes(index);
              const isDisabled =
                disabled ||
                (!isSelected && state.selectedIndices.length >= maxSelections);

              // Get addon display data
              const { color: addonColor, suffix: addonSuffix } = getAddonDisplay(
                option.metadata || {}
              );

              return (
                <label
                  key={option.id}
                  className={`flex items-start gap-3 p-4 cursor-pointer transition-colors ${
                    isSelected ? "bg-accent" : "hover:bg-muted/50"
                  } ${isDisabled && !isSelected ? "opacity-50 cursor-not-allowed" : ""}`}
                >
                  <Checkbox
                    checked={isSelected}
                    onCheckedChange={() => !isDisabled && handleToggle(index)}
                    disabled={isDisabled && !isSelected}
                    className="mt-0.5"
                  />
                  <div className="flex-1 min-w-0">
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
                      <div className="text-sm text-muted-foreground mt-0.5">
                        {option.description}
                      </div>
                    )}
                    {/* Show color swatch if metadata has color */}
                    {typeof option.metadata?.color === "string" ? (
                      <div className="flex items-center gap-2 mt-1">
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
                </label>
              );
            })}
          </div>
        </ScrollArea>
      </Card>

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
