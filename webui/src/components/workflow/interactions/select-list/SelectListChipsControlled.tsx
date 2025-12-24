/**
 * Controlled multi-select using toggle chips/pills.
 */

import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { ControlledSelectListProps } from "../types";
import {
  toggleSelectListItem,
  validateSelectListState,
} from "@/lib/interaction-state";
import { getAddonDisplay, hexToStyle } from "@/lib/interaction-utils";

export function SelectListChipsControlled({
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

      <ScrollArea className="h-[300px]">
        <div className="flex flex-wrap gap-2 pb-2">
          {options.map((option, index) => {
            const isSelected = state.selectedIndices.includes(index);
            const isDisabled =
              disabled ||
              (!isSelected && state.selectedIndices.length >= maxSelections);

            const { color: addonColor, suffix: addonSuffix } = getAddonDisplay(
              option.metadata || {}
            );

            return (
              <button
                key={option.id}
                type="button"
                onClick={() => !isDisabled && handleToggle(index)}
                disabled={isDisabled && !isSelected}
                className={cn(
                  "inline-flex items-center px-4 py-2 rounded-full text-sm font-medium transition-all",
                  "border-2 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2",
                  isSelected
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-background hover:bg-accent hover:border-accent-foreground/20",
                  isDisabled && !isSelected && "opacity-50 cursor-not-allowed"
                )}
                style={!isSelected && addonColor ? hexToStyle(addonColor) : undefined}
              >
                {typeof option.metadata?.color === "string" ? (
                  <div
                    className="w-3 h-3 rounded-full mr-2 border"
                    style={{ backgroundColor: option.metadata.color }}
                  />
                ) : null}
                {option.label}
                {addonSuffix && (
                  <span className="ml-1 opacity-70 text-xs">{addonSuffix}</span>
                )}
              </button>
            );
          })}
        </div>
      </ScrollArea>

      {/* Show descriptions of selected items */}
      {state.selectedIndices.length > 0 && (
        <div className="space-y-2 p-3 bg-muted/50 rounded-lg">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
            Selected
          </p>
          <div className="space-y-1">
            {state.selectedIndices.map((index) => (
              <div key={options[index].id} className="text-sm">
                <span className="font-medium">{options[index].label}</span>
                {options[index].description && (
                  <span className="text-muted-foreground">
                    {" "}- {options[index].description}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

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
