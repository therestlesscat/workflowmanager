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

interface SelectableItem {
  indices: StructuredIndex;
  data: Record<string, unknown>;
  parentKey?: string;
  parentData?: Record<string, unknown>;
}

interface ParsedData {
  groups: Array<{
    key: string;
    label: string;
    description?: string;
    items: SelectableItem[];
  }>;
  flatItems: SelectableItem[];
}

/**
 * Parse display_data according to schema to extract selectable items.
 */
function parseSchemaData(
  data: unknown,
  schema: Record<string, unknown>
): ParsedData {
  const groups: ParsedData["groups"] = [];
  const flatItems: SelectableItem[] = [];

  if (!data || typeof data !== "object") {
    return { groups, flatItems };
  }

  const schemaProps = (schema.properties || {}) as Record<string, unknown>;
  const dataObj = data as Record<string, unknown>;

  // Iterate through schema properties to find selectable groups
  for (const [key, propSchema] of Object.entries(schemaProps)) {
    const prop = propSchema as Record<string, unknown>;
    const propData = dataObj[key];

    if (!propData) continue;

    // Check if this is an array of selectable items
    if (prop.type === "array" && prop.items) {
      const items = propData as unknown[];
      const displayLabel = (prop.display_label as string) || key;

      const groupItems: SelectableItem[] = items.map((item, idx) => ({
        indices: [key, idx],
        data: item as Record<string, unknown>,
        parentKey: key,
      }));

      groups.push({
        key,
        label: displayLabel,
        description: prop.description as string | undefined,
        items: groupItems,
      });

      flatItems.push(...groupItems);
    }
    // Check if this is an object with nested selectable arrays
    else if (prop.type === "object" && prop.properties) {
      const nestedProps = prop.properties as Record<string, unknown>;
      const nestedData = propData as Record<string, unknown>;

      for (const [nestedKey, nestedSchema] of Object.entries(nestedProps)) {
        const nested = nestedSchema as Record<string, unknown>;
        const nestedItems = nestedData[nestedKey];

        if (nested.type === "array" && Array.isArray(nestedItems)) {
          const displayLabel =
            (nested.display_label as string) || `${key} / ${nestedKey}`;

          const groupItems: SelectableItem[] = nestedItems.map((item, idx) => ({
            indices: [key, nestedKey, idx],
            data: item as Record<string, unknown>,
            parentKey: `${key}.${nestedKey}`,
          }));

          groups.push({
            key: `${key}.${nestedKey}`,
            label: displayLabel,
            description: nested.description as string | undefined,
            items: groupItems,
          });

          flatItems.push(...groupItems);
        }
      }
    }
  }

  return { groups, flatItems };
}

function indicesEqual(a: StructuredIndex, b: StructuredIndex): boolean {
  const arrA = Array.isArray(a) ? a : [a];
  const arrB = Array.isArray(b) ? b : [b];
  if (arrA.length !== arrB.length) return false;
  return arrA.every((v, i) => v === arrB[i]);
}

function getItemLabel(item: Record<string, unknown>): string {
  // Try common label fields
  for (const field of ["label", "name", "title", "id", "value"]) {
    if (typeof item[field] === "string") {
      return item[field] as string;
    }
  }
  // Fallback to first string field
  for (const value of Object.values(item)) {
    if (typeof value === "string" && value.length < 100) {
      return value;
    }
  }
  return "Item";
}

function getItemDescription(item: Record<string, unknown>): string | undefined {
  for (const field of ["description", "summary", "details"]) {
    if (typeof item[field] === "string") {
      return item[field] as string;
    }
  }
  return undefined;
}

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
  const multiSelect = displayData.multi_select ?? false;
  const minSelections = request.min_selections || 1;
  const maxSelections = request.max_selections || (multiSelect ? 999 : 1);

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
    } else if (!multiSelect || maxSelections === 1) {
      // Single select - replace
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
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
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
                      const atMax =
                        !isSelected && state.selectedIndices.length >= maxSelections;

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
                        >
                          {isSelected && (
                            <div className="absolute top-2 right-2">
                              <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
                                <Check className="h-3 w-3 text-primary-foreground" />
                              </div>
                            </div>
                          )}
                          <div className="pr-8">
                            <div className="font-medium">
                              {getItemLabel(item.data)}
                            </div>
                            {getItemDescription(item.data) && (
                              <div className="text-sm text-muted-foreground mt-1 line-clamp-2">
                                {getItemDescription(item.data)}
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
