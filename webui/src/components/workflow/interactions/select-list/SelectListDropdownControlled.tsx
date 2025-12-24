/**
 * Controlled multi-select using dropdown/popover with checkboxes.
 */

import { useState } from "react";
import { Check, ChevronDown, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Checkbox } from "@/components/ui/checkbox";
import { ScrollArea } from "@/components/ui/scroll-area";
import type { ControlledSelectListProps } from "../types";
import {
  toggleSelectListItem,
  validateSelectListState,
} from "@/lib/interaction-state";
import { getAddonDisplay, hexToStyle } from "@/lib/interaction-utils";

export function SelectListDropdownControlled({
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
  const [open, setOpen] = useState(false);

  const validatedState = validateSelectListState(state, minSelections, maxSelections);

  const handleToggle = (index: number) => {
    const newState = toggleSelectListItem(state, index, options, maxSelections);
    const validated = validateSelectListState(newState, minSelections, maxSelections);
    onStateChange(validated);
  };

  const handleRemove = (index: number) => {
    const newIndices = state.selectedIndices.filter((i) => i !== index);
    const newOptions = newIndices.map((i) => options[i]).filter(Boolean);
    const newState = {
      ...state,
      selectedIndices: newIndices,
      selectedOptions: newOptions,
      isDirty: true,
    };
    onStateChange(validateSelectListState(newState, minSelections, maxSelections));
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
      )}

      <div className="space-y-2">
        <Popover open={open} onOpenChange={setOpen}>
          <PopoverTrigger asChild>
            <Button
              variant="outline"
              role="combobox"
              aria-expanded={open}
              className="w-full justify-between"
              disabled={disabled}
            >
              <span className="truncate">
                {state.selectedIndices.length === 0
                  ? "Select options..."
                  : `${state.selectedIndices.length} selected`}
              </span>
              <ChevronDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-full p-0" align="start">
            <ScrollArea className="h-[300px]">
              <div className="p-2 space-y-1">
                {options.map((option, index) => {
                  const isSelected = state.selectedIndices.includes(index);
                  const isDisabled =
                    !isSelected && state.selectedIndices.length >= maxSelections;

                  const { color: addonColor, suffix: addonSuffix } = getAddonDisplay(
                    option.metadata || {}
                  );

                  return (
                    <div
                      key={option.id}
                      className={`flex items-start gap-3 p-2 rounded-md cursor-pointer hover:bg-accent ${
                        isDisabled ? "opacity-50 cursor-not-allowed" : ""
                      }`}
                      onClick={() => !isDisabled && handleToggle(index)}
                    >
                      <Checkbox
                        checked={isSelected}
                        disabled={isDisabled}
                        className="mt-0.5"
                      />
                      <div className="flex-1 min-w-0">
                        <div
                          className="font-medium flex items-center gap-2"
                          style={addonColor ? hexToStyle(addonColor) : undefined}
                        >
                          {typeof option.metadata?.color === "string" ? (
                            <div
                              className="w-3 h-3 rounded border shrink-0"
                              style={{ backgroundColor: option.metadata.color }}
                            />
                          ) : null}
                          {option.label}
                          {addonSuffix && (
                            <span className="text-xs text-muted-foreground">
                              {addonSuffix}
                            </span>
                          )}
                        </div>
                        {option.description && (
                          <div className="text-sm text-muted-foreground">
                            {option.description}
                          </div>
                        )}
                      </div>
                      {isSelected && (
                        <Check className="h-4 w-4 text-primary shrink-0" />
                      )}
                    </div>
                  );
                })}
              </div>
            </ScrollArea>
          </PopoverContent>
        </Popover>

        {/* Selected items as badges */}
        {state.selectedIndices.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {state.selectedIndices.map((index) => (
              <Badge
                key={options[index].id}
                variant="secondary"
                className="gap-1"
              >
                {typeof options[index].metadata?.color === "string" ? (
                  <div
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: options[index].metadata.color }}
                  />
                ) : null}
                {options[index].label}
                <button
                  type="button"
                  onClick={() => handleRemove(index)}
                  className="ml-1 hover:text-destructive"
                  disabled={disabled}
                >
                  <X className="h-3 w-3" />
                </button>
              </Badge>
            ))}
          </div>
        )}

        <p className="text-xs text-muted-foreground">
          {isMultiple
            ? `Select ${minSelections}-${maxSelections} options`
            : "Select one option"}
        </p>
      </div>

      <div className="flex gap-2 justify-end">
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
