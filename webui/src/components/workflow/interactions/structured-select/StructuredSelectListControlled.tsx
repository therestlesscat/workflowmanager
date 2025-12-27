/**
 * Controlled structured select using a flat list view.
 * Displays all items in a flat list with group labels as section headers.
 */

import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import type { ControlledStructuredSelectProps } from "../types";
import type { StructuredIndex } from "@/lib/interaction-state";

interface SelectableItem {
  indices: StructuredIndex;
  data: Record<string, unknown>;
  groupKey: string;
  groupLabel: string;
}

/**
 * Parse display_data according to schema to extract selectable items.
 */
function parseSchemaData(
  data: unknown,
  schema: Record<string, unknown>
): SelectableItem[] {
  const items: SelectableItem[] = [];

  if (!data || typeof data !== "object") {
    return items;
  }

  const schemaProps = (schema.properties || {}) as Record<string, unknown>;
  const dataObj = data as Record<string, unknown>;

  for (const [key, propSchema] of Object.entries(schemaProps)) {
    const prop = propSchema as Record<string, unknown>;
    const propData = dataObj[key];

    if (!propData) continue;

    if (prop.type === "array" && Array.isArray(propData)) {
      const displayLabel = (prop.display_label as string) || key;

      propData.forEach((item, idx) => {
        items.push({
          indices: [key, idx],
          data: item as Record<string, unknown>,
          groupKey: key,
          groupLabel: displayLabel,
        });
      });
    } else if (prop.type === "object" && prop.properties) {
      const nestedProps = prop.properties as Record<string, unknown>;
      const nestedData = propData as Record<string, unknown>;

      for (const [nestedKey, nestedSchema] of Object.entries(nestedProps)) {
        const nested = nestedSchema as Record<string, unknown>;
        const nestedItems = nestedData[nestedKey];

        if (nested.type === "array" && Array.isArray(nestedItems)) {
          const displayLabel =
            (nested.display_label as string) || `${key} / ${nestedKey}`;

          nestedItems.forEach((item, idx) => {
            items.push({
              indices: [key, nestedKey, idx],
              data: item as Record<string, unknown>,
              groupKey: `${key}.${nestedKey}`,
              groupLabel: displayLabel,
            });
          });
        }
      }
    }
  }

  return items;
}

function indicesEqual(a: StructuredIndex, b: StructuredIndex): boolean {
  const arrA = Array.isArray(a) ? a : [a];
  const arrB = Array.isArray(b) ? b : [b];
  if (arrA.length !== arrB.length) return false;
  return arrA.every((v, i) => v === arrB[i]);
}

function getItemLabel(item: Record<string, unknown>): string {
  for (const field of ["label", "name", "title", "id", "value"]) {
    if (typeof item[field] === "string") {
      return item[field] as string;
    }
  }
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
  const multiSelect = displayData.multi_select ?? false;
  const minSelections = request.min_selections || 1;
  const maxSelections = request.max_selections || (multiSelect ? 999 : 1);

  const items = parseSchemaData(data, schema);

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
    } else if (!multiSelect || maxSelections === 1) {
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
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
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
                  const atMax =
                    !isSelected && state.selectedIndices.length >= maxSelections;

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
                    >
                      <div
                        className={cn(
                          "flex-shrink-0 w-5 h-5 rounded-full border-2 flex items-center justify-center mt-0.5",
                          isSelected
                            ? "border-primary bg-primary"
                            : "border-muted-foreground/30"
                        )}
                      >
                        {isSelected && (
                          <Check className="h-3 w-3 text-primary-foreground" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="font-medium">{getItemLabel(item.data)}</div>
                        {getItemDescription(item.data) && (
                          <div className="text-sm text-muted-foreground mt-0.5 line-clamp-2">
                            {getItemDescription(item.data)}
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
