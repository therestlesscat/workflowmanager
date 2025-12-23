/**
 * Multi-select using checkbox list (listbox style).
 * Good for: All options visible, moderate number of options, easy scanning.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Card } from "@/components/ui/card";
import type { BaseInteractionProps } from "../types";

export function SelectListCheckbox({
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

      <Card className="p-0 overflow-hidden">
        <ScrollArea className="h-[350px]">
          <div className="divide-y">
            {options.map((option, index) => {
              const isSelected = selectedIndices.includes(index);
              const isDisabled =
                disabled ||
                (!isSelected && selectedIndices.length >= maxSelections);

              return (
                <label
                  key={option.id}
                  className={`flex items-start gap-3 p-4 cursor-pointer transition-colors ${
                    isSelected ? "bg-accent" : "hover:bg-muted/50"
                  } ${isDisabled && !isSelected ? "opacity-50 cursor-not-allowed" : ""}`}
                >
                  <Checkbox
                    checked={isSelected}
                    onCheckedChange={() => !isDisabled && toggleOption(index)}
                    disabled={isDisabled && !isSelected}
                    className="mt-0.5"
                  />
                  <div className="flex-1 min-w-0">
                    <div className="font-medium">{option.label}</div>
                    {option.description && (
                      <div className="text-sm text-muted-foreground mt-0.5">
                        {option.description}
                      </div>
                    )}
                  </div>
                </label>
              );
            })}
          </div>
        </ScrollArea>
      </Card>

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
