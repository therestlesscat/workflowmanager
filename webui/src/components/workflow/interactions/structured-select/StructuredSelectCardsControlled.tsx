/**
 * Controlled structured select using expandable cards.
 * Displays hierarchical data with parent groups and selectable children.
 */

import { useState } from "react";
import { Check, ChevronDown, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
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

export function StructuredSelectCardsControlled({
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

  // Debug: log what Cards receives
  console.log("[StructuredSelectCards] Config:", {
    multiSelect,
    minSelections,
    maxSelections,
    display_data_multi_select: displayData.multi_select,
    request_max_selections: request.max_selections,
  });

  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(
    new Set()
  );

  const { groups, flatItems } = parseSchemaData(data, schema);

  const toggleGroup = (key: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const handleSelect = (item: SelectableItem) => {
    const isSelected = state.selectedIndices.some((idx) =>
      indicesEqual(idx, item.indices)
    );

    let newIndices: StructuredIndex[];
    let newData: Record<string, unknown>[];

    if (isSelected) {
      // Deselect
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
      // Multi select - add
      newIndices = [...state.selectedIndices, item.indices];
      newData = [...state.selectedData, item.data];
    } else {
      // At max - no change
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

  // Auto-expand first group if only one
  if (groups.length === 1 && !expandedGroups.has(groups[0].key)) {
    setExpandedGroups(new Set([groups[0].key]));
  }

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-base text-foreground/80 whitespace-pre-line">{request.prompt}</p>
      )}

      <ScrollArea className="h-[400px] pr-4">
        <div className="space-y-3">
          {groups.map((group) => {
            const isExpanded = expandedGroups.has(group.key);
            const selectedInGroup = group.items.filter((item) =>
              state.selectedIndices.some((idx) => indicesEqual(idx, item.indices))
            ).length;

            return (
              <Card key={group.key} className="overflow-hidden">
                {/* Group header */}
                <div
                  className={cn(
                    "flex items-center justify-between p-3 cursor-pointer hover:bg-muted/50",
                    isExpanded && "border-b"
                  )}
                  onClick={() => toggleGroup(group.key)}
                >
                  <div className="flex items-center gap-2">
                    {isExpanded ? (
                      <ChevronDown className="h-4 w-4 text-muted-foreground" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-muted-foreground" />
                    )}
                    <span className="font-medium">{group.label}</span>
                    <Badge variant="secondary" className="text-xs">
                      {group.items.length}
                    </Badge>
                    {selectedInGroup > 0 && (
                      <Badge variant="default" className="text-xs">
                        {selectedInGroup} selected
                      </Badge>
                    )}
                  </div>
                </div>

                {/* Group items */}
                {isExpanded && (
                  <div className="p-2 space-y-2">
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
                            "relative p-3 rounded-md border cursor-pointer transition-all",
                            isSelected
                              ? "border-primary bg-primary/5 ring-1 ring-primary"
                              : "hover:border-muted-foreground/50 hover:bg-muted/30",
                            (disabled || atMax) && !isSelected && "opacity-50 cursor-not-allowed"
                          )}
                          onClick={() => !disabled && !atMax && handleSelect(item)}
                          style={addon?.color ? { borderLeftColor: addon.color, borderLeftWidth: '3px' } : undefined}
                        >
                          {isSelected && (
                            <div className="absolute top-2 right-2">
                              <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
                                <Check className="h-3 w-3 text-primary-foreground" />
                              </div>
                            </div>
                          )}
                          <div className="pr-8">
                            <div className="flex items-center gap-2">
                              {addon?.color && (
                                <div
                                  className="w-3 h-3 rounded-full flex-shrink-0"
                                  style={{ backgroundColor: addon.color }}
                                />
                              )}
                              <span className="font-medium">
                                {getItemLabel(item.data)}
                              </span>
                              {addon?.score !== undefined && (
                                <Badge variant="outline" className="text-xs ml-auto">
                                  {addon.score}%
                                </Badge>
                              )}
                            </div>
                            {getItemDescription(item.data) && (
                              <div className="text-sm text-muted-foreground mt-1 line-clamp-2">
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
                )}
              </Card>
            );
          })}

          {groups.length === 0 && flatItems.length === 0 && (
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
