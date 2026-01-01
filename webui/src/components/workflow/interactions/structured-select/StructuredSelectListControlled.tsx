/**
 * Controlled structured select using a flat list view.
 * Displays all items in a flat list with group labels as section headers.
 *
 * Now uses schema-aware field rendering matching TUI behavior:
 * - Displays all fields with display: true
 * - Supports highlight and highlight_color
 * - Supports display_format templates
 */

import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ControlledStructuredSelectProps } from "../types";
import type { StructuredIndex } from "@/lib/interaction-state";
import type { SchemaProperty } from "./types";
import {
  parseSchemaData,
  indicesEqual,
  getItemLabel,
  getItemAddon,
  type SelectableItem,
  type SelectableGroup,
} from "./schema-utils";
import {
  SchemaFields,
  DisplayComponents,
  ColorSwatch,
  formatTimeAgo,
} from "./schema-renderer";
import { renderTemplate } from "./template-parser";

export function StructuredSelectListControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledStructuredSelectProps) {
  const displayData = request.display_data || {};
  const schema = (displayData.schema || {}) as SchemaProperty;
  const data = displayData.data;
  const multiSelect = displayData.multi_select === true;
  const minSelections = request.min_selections || 1;
  const maxSelections = multiSelect ? 999 : (request.max_selections || 1);

  const { groups, flatItems: items } = parseSchemaData(data, schema);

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
      newIndices = [item.indices];
      newData = [item.data];
    } else if (state.selectedIndices.length < maxSelections) {
      newIndices = [...state.selectedIndices, item.indices];
      newData = [...state.selectedData, item.data];
    } else {
      return;
    }

    const isValid =
      newIndices.length >= minSelections && newIndices.length <= maxSelections;

    onStateChange({
      ...state,
      selectedIndices: newIndices,
      selectedData: newData,
      isDirty: true,
      isValid,
    });
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-base text-foreground/80 whitespace-pre-line">
          {request.prompt}
        </p>
      )}

      <ScrollArea className="h-[500px] pr-4">
        <div className="space-y-4">
          {groups.map((group, groupIdx) => (
            <GroupSection
              key={group.key}
              group={group}
              showHeader={groups.length > 1}
              showSeparator={groupIdx > 0}
              selectedIndices={state.selectedIndices}
              onSelect={handleSelect}
              disabled={disabled}
              multiSelect={multiSelect}
              maxSelections={maxSelections}
            />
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

// =============================================================================
// Group Section Component
// =============================================================================

interface GroupSectionProps {
  group: SelectableGroup;
  showHeader: boolean;
  showSeparator: boolean;
  selectedIndices: StructuredIndex[];
  onSelect: (item: SelectableItem) => void;
  disabled?: boolean;
  multiSelect: boolean;
  maxSelections: number;
}

function GroupSection({
  group,
  showHeader,
  showSeparator,
  selectedIndices,
  onSelect,
  disabled,
  multiSelect,
  maxSelections,
}: GroupSectionProps) {
  // Determine header color from highlight settings
  const headerStyle = group.highlightColor
    ? { color: group.highlightColor }
    : undefined;
  const headerClass = group.highlight && !group.highlightColor
    ? "text-cyan-400"
    : "text-muted-foreground";

  return (
    <div>
      {showHeader && (
        <>
          {showSeparator && <Separator className="my-4" />}
          <h4
            className={cn("text-sm font-medium mb-2", headerClass)}
            style={headerStyle}
          >
            {group.label}
          </h4>
          {/* Show parent fields if available */}
          {group.parentData && group.parentSchema && (
            <div className="mb-3 pl-2 border-l-2 border-muted">
              <SchemaFields
                data={group.parentData}
                schema={group.parentSchema}
              />
            </div>
          )}
        </>
      )}

      <div className="space-y-2">
        {group.items.map((item, idx) => (
          <SelectableListItem
            key={idx}
            item={item}
            isSelected={selectedIndices.some((i) =>
              indicesEqual(i, item.indices)
            )}
            onSelect={() => onSelect(item)}
            disabled={disabled}
            atMax={
              multiSelect &&
              !selectedIndices.some((i) => indicesEqual(i, item.indices)) &&
              selectedIndices.length >= maxSelections
            }
          />
        ))}
      </div>
    </div>
  );
}

// =============================================================================
// Selectable List Item Component
// =============================================================================

interface SelectableListItemProps {
  item: SelectableItem;
  isSelected: boolean;
  onSelect: () => void;
  disabled?: boolean;
  atMax: boolean;
}

function SelectableListItem({
  item,
  isSelected,
  onSelect,
  disabled,
  atMax,
}: SelectableListItemProps) {
  const addon = getItemAddon(item.data);
  const label = getItemLabel(item.data);

  // Rendering priority: displayComponents > displayFormat > SchemaFields
  const displayComponents = item.displayComponents;
  const displayFormat = item.displayFormat;

  // Determine what to render for item content
  const renderContent = () => {
    // 1. display_components takes precedence
    if (displayComponents && displayComponents.length > 0) {
      return (
        <div className="mt-1">
          <DisplayComponents components={displayComponents} data={item.data} />
        </div>
      );
    }
    // 2. display_format template
    if (typeof displayFormat === "string" && displayFormat) {
      return (
        <div className="text-sm text-muted-foreground mt-1">
          {renderTemplate(displayFormat, item.data)}
        </div>
      );
    }
    // 3. Fall back to display:true fields from schema
    return (
      <div className="mt-1">
        <SchemaFields data={item.data} schema={item.schema} />
      </div>
    );
  };

  return (
    <div
      className={cn(
        "relative flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-all",
        isSelected
          ? "border-primary bg-primary/5"
          : "hover:border-muted-foreground/50 hover:bg-muted/30",
        (disabled || atMax) && !isSelected && "opacity-50 cursor-not-allowed"
      )}
      onClick={() => !disabled && !atMax && onSelect()}
      style={
        addon?.color
          ? { borderLeftColor: addon.color, borderLeftWidth: "3px" }
          : undefined
      }
    >
      {/* Selection indicator */}
      <div
        className={cn(
          "flex-shrink-0 w-5 h-5 rounded-full border-2 flex items-center justify-center mt-0.5",
          isSelected ? "border-primary bg-primary" : "border-muted-foreground/30"
        )}
        style={addon?.color && !isSelected ? { borderColor: addon.color } : undefined}
      >
        {isSelected && <Check className="h-3 w-3 text-primary-foreground" />}
      </div>

      <div className="flex-1 min-w-0">
        {/* Header with label and addon */}
        <div className="flex items-center gap-2">
          {addon?.color && <ColorSwatch color={addon.color} size="sm" />}
          <span className="font-medium">{label}</span>
          {addon?.score !== undefined && (
            <Badge variant="outline" className="text-xs ml-auto">
              {Math.round(addon.score)}%
            </Badge>
          )}
        </div>

        {/* Render item content */}
        {renderContent()}

        {/* Addon metadata */}
        {addon?.last_used && (
          <div className="text-xs text-muted-foreground mt-1">
            Last used: {formatTimeAgo(addon.last_used)}
          </div>
        )}
      </div>
    </div>
  );
}
