/**
 * Multi-select using toggle chips/pills.
 * Good for: Compact display, tags/categories, quick scanning.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { BaseInteractionProps } from "../types";

export function SelectListChips({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const options = request.options || [];
  const minSelections = request.min_selections || 1;
  const maxSelections = request.max_selections || options.length;
  const isMultiple = maxSelections > 1;

  const [selectedIndices, setSelectedIndices] = useState<number[]>(
    request.default_selection !== undefined
      ? Array.isArray(request.default_selection)
        ? request.default_selection
        : [request.default_selection]
      : []
  );

  const toggleOption = (index: number) => {
    setSelectedIndices((prev) => {
      if (prev.includes(index)) {
        return prev.filter((i) => i !== index);
      }
      if (isMultiple) {
        if (prev.length >= maxSelections) {
          return prev;
        }
        return [...prev, index];
      }
      return [index];
    });
  };

  const handleSubmit = () => {
    const selectedOptions = selectedIndices.map((i) => ({
      id: options[i].id,
      label: options[i].label,
      description: options[i].description,
      metadata: options[i].metadata,
    }));

    onSubmit({
      selected_indices: selectedIndices,
      selected_options: selectedOptions,
    });
  };

  const isValid = selectedIndices.length >= minSelections && selectedIndices.length <= maxSelections;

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
            const isSelected = selectedIndices.includes(index);
            const isDisabled =
              disabled ||
              (!isSelected && selectedIndices.length >= maxSelections);

            return (
              <button
                key={option.id}
                type="button"
                onClick={() => !isDisabled && toggleOption(index)}
                disabled={isDisabled && !isSelected}
                className={cn(
                  "inline-flex items-center px-4 py-2 rounded-full text-sm font-medium transition-all",
                  "border-2 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2",
                  isSelected
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-background hover:bg-accent hover:border-accent-foreground/20",
                  isDisabled && !isSelected && "opacity-50 cursor-not-allowed"
                )}
              >
                {option.label}
              </button>
            );
          })}
        </div>
      </ScrollArea>

      {/* Show descriptions of selected items */}
      {selectedIndices.length > 0 && (
        <div className="space-y-2 p-3 bg-muted/50 rounded-lg">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
            Selected
          </p>
          <div className="space-y-1">
            {selectedIndices.map((index) => (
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
          {selectedIndices.length} of {isMultiple ? `${minSelections}-${maxSelections}` : "1"} selected
        </p>
        <div className="flex gap-2">
          {onCancel && (
            <Button variant="outline" onClick={onCancel} disabled={disabled}>
              Cancel
            </Button>
          )}
          <Button onClick={handleSubmit} disabled={disabled || !isValid}>
            Continue
          </Button>
        </div>
      </div>
    </div>
  );
}
