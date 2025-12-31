/**
 * Controlled structured select using a flat list view.
 * Displays all items in a flat list with group labels as section headers.
 */

import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ControlledStructuredSelectProps } from "../types";
import type { StructuredIndex } from "@/lib/interaction-state";
import {
  parseSchemaData,
  indicesEqual,
  getItemLabel,
  getItemDescription,
  getItemAddon,
  formatTimeAgo,
  type SelectableItem,
} from "./schema-utils";

export function StructuredSelectListControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledStructuredSelectProps) {
  const displayData = request.display_data || {};
  const schema = (displayData.schema || {}) as Record<string, unknown>;
  const data = displayData.data;
  // multi_select from display_data is the source of truth
  // Server defaults max_selections to 1, so we override based on multi_select
  const multiSelect = displayData.multi_select === true;
  const minSelections = request.min_selections || 1;
  const maxSelections = multiSelect ? 999 : (request.max_selections || 1);

  const { flatItems: items } = parseSchemaData(data, schema);

  // Group items by groupKey for section headers
  const groupedItems: Map<string, { label: string; items: SelectableItem[] }> = new Map();
  for (const item of items) {
    if (!groupedItems.has(item.groupKey)) {
      groupedItems.set(item.groupKey, { label: item.groupLabel, items: [] });
    }
    groupedItems.get(item.groupKey)!.items.push(item);
  }

  const handleSelect = (item: SelectableItem) => {
    const isSelected = state.selectedIndices.some((idx) =>
      indicesEqual(idx, item.indices)
    );

    let newIndices: StructuredIndex[];
    let newData: Record<string, unknown>[];

    if (isSelected) {
      const filterIdx = state.selectedIndices.findIndex((idx) =>
        indicesEqual(idx, item.indices)
      );
      newIndices = state.selectedIndices.filter((_, i) => i !== filterIdx);
      newData = state.selectedData.filter((_, i) => i !== filterIdx);
    } else if (!multiSelect) {
      // Single select - replace current selection
      newIndices = [item.indices];
      newData = [item.data];
    } else if (state.selectedIndices.length < maxSelections) {
      newIndices = [...state.selectedIndices, item.indices];
      newData = [...state.selectedData, item.data];
    } else {
      return;
    }

    const isValid = newIndices.length >= minSelections && newIndices.length <= maxSelections;

    onStateChange({
      ...state,
      selectedIndices: newIndices,
      selectedData: newData,
      isDirty: true,
      isValid,
    });
  };

  const groupEntries = Array.from(groupedItems.entries());

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-base text-foreground/80 whitespace-pre-line">{request.prompt}</p>
      )}

      <ScrollArea className="h-[400px] pr-4">
        <div className="space-y-4">
          {groupEntries.map(([groupKey, group], groupIdx) => (
            <div key={groupKey}>
              {groupEntries.length > 1 && (
                <>
                  {groupIdx > 0 && <Separator className="my-4" />}
                  <h4 className="text-sm font-medium text-muted-foreground mb-2">
                    {group.label}
                  </h4>
                </>
              )}
              <div className="space-y-2">
                {group.items.map((item, idx) => {
                  const isSelected = state.selectedIndices.some((i) =>
                    indicesEqual(i, item.indices)
                  );
                  // Only block selection at max for multi-select
                  // In single-select, clicking another item replaces the selection
                  const atMax = multiSelect &&
                    !isSelected && state.selectedIndices.length >= maxSelections;
                  const addon = getItemAddon(item.data);

                  return (
                    <div
                      key={idx}
                      className={cn(
                        "relative flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-all",
                        isSelected
                          ? "border-primary bg-primary/5"
                          : "hover:border-muted-foreground/50 hover:bg-muted/30",
                        (disabled || atMax) && !isSelected && "opacity-50 cursor-not-allowed"
                      )}
                      onClick={() => !disabled && !atMax && handleSelect(item)}
                      style={addon?.color ? { borderLeftColor: addon.color, borderLeftWidth: '3px' } : undefined}
                    >
                      <div
                        className={cn(
                          "flex-shrink-0 w-5 h-5 rounded-full border-2 flex items-center justify-center mt-0.5",
                          isSelected
                            ? "border-primary bg-primary"
                            : "border-muted-foreground/30"
                        )}
                        style={addon?.color && !isSelected ? { borderColor: addon.color } : undefined}
                      >
                        {isSelected && (
                          <Check className="h-3 w-3 text-primary-foreground" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          {addon?.color && (
                            <div
                              className="w-3 h-3 rounded-full flex-shrink-0"
                              style={{ backgroundColor: addon.color }}
                            />
                          )}
                          <span className="font-medium">{getItemLabel(item.data)}</span>
                          {addon?.score !== undefined && (
                            <Badge variant="outline" className="text-xs ml-auto">
                              {addon.score}%
                            </Badge>
                          )}
                        </div>
                        {getItemDescription(item.data) && (
                          <div className="text-sm text-muted-foreground mt-0.5 line-clamp-2">
                            {getItemDescription(item.data)}
                          </div>
                        )}
                        {addon?.last_used && (
                          <div className="text-xs text-muted-foreground mt-1">
                            Last used: {formatTimeAgo(addon.last_used)}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          {items.length === 0 && (
            <div className="text-center text-muted-foreground py-8">
              No selectable items found
            </div>
          )}
        </div>
      </ScrollArea>

      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          {state.selectedIndices.length} of{" "}
          {multiSelect ? `${minSelections}-${maxSelections}` : "1"} selected
        </p>
        {showSubmitButton && onSubmit && (
          <Button onClick={onSubmit} disabled={disabled || !state.isValid}>
            Continue
          </Button>
        )}
      </div>
    </div>
  );
}
