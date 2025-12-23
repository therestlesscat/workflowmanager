/**
 * Multi-select using dropdown/popover with checkboxes.
 * Good for: Limited space, many options, familiar pattern.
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
import type { BaseInteractionProps } from "../types";

export function SelectListDropdown({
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
  const [open, setOpen] = useState(false);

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

  const removeOption = (index: number) => {
    setSelectedIndices((prev) => prev.filter((i) => i !== index));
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
                {selectedIndices.length === 0
                  ? "Select options..."
                  : `${selectedIndices.length} selected`}
              </span>
              <ChevronDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-full p-0" align="start">
            <ScrollArea className="h-[300px]">
              <div className="p-2 space-y-1">
                {options.map((option, index) => {
                  const isSelected = selectedIndices.includes(index);
                  const isDisabled =
                    !isSelected &&
                    selectedIndices.length >= maxSelections;

                  return (
                    <div
                      key={option.id}
                      className={`flex items-start gap-3 p-2 rounded-md cursor-pointer hover:bg-accent ${
                        isDisabled ? "opacity-50 cursor-not-allowed" : ""
                      }`}
                      onClick={() => !isDisabled && toggleOption(index)}
                    >
                      <Checkbox
                        checked={isSelected}
                        disabled={isDisabled}
                        className="mt-0.5"
                      />
                      <div className="flex-1 min-w-0">
                        <div className="font-medium">{option.label}</div>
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
        {selectedIndices.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {selectedIndices.map((index) => (
              <Badge
                key={options[index].id}
                variant="secondary"
                className="gap-1"
              >
                {options[index].label}
                <button
                  type="button"
                  onClick={() => removeOption(index)}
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
  );
}
