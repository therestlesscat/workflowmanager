/**
 * Multi-select using clickable cards.
 * Good for: Visual prominence, fewer options, rich descriptions.
 */

import { useState } from "react";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { BaseInteractionProps } from "../types";

export function SelectListCards({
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

      <ScrollArea className="h-[350px] pr-4">
        <div className="grid gap-3">
          {options.map((option, index) => {
            const isSelected = selectedIndices.includes(index);
            const isDisabled =
              disabled ||
              (!isSelected && selectedIndices.length >= maxSelections);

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
                onClick={() => !isDisabled && toggleOption(index)}
              >
                {isSelected && (
                  <div className="absolute top-3 right-3">
                    <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
                      <Check className="h-3 w-3 text-primary-foreground" />
                    </div>
                  </div>
                )}
                <div className="pr-8">
                  <div className="font-medium">{option.label}</div>
                  {option.description && (
                    <div className="text-sm text-muted-foreground mt-1">
                      {option.description}
                    </div>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      </ScrollArea>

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
