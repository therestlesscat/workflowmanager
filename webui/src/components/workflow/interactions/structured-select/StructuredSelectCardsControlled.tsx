/**
 * Controlled structured select using expandable cards.
 * Displays hierarchical data with parent groups and selectable children.
 *
 * Now uses schema-aware field rendering matching TUI behavior:
 * - Displays all fields with display: true
 * - Supports highlight and highlight_color
 * - Supports display_format templates
 * - Shows parent item fields before child items
 */

import { useState, useEffect } from "react";
import { Check, ChevronDown, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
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

export function StructuredSelectCardsControlled({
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

  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());

  const { groups, flatItems } = parseSchemaData(data, schema);

  // Auto-expand first group if only one, or all groups for better UX
  useEffect(() => {
    if (groups.length === 1) {
      setExpandedGroups(new Set([groups[0].key]));
    } else if (groups.length <= 3) {
      // Auto-expand all if 3 or fewer groups
      setExpandedGroups(new Set(groups.map((g) => g.key)));
    }
  }, [groups.length]);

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
        <div className="space-y-3">
          {groups.map((group) => (
            <GroupCard
              key={group.key}
              group={group}
              isExpanded={expandedGroups.has(group.key)}
              onToggle={() => toggleGroup(group.key)}
              selectedIndices={state.selectedIndices}
              onSelect={handleSelect}
              disabled={disabled}
              multiSelect={multiSelect}
              maxSelections={maxSelections}
            />
          ))}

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

// =============================================================================
// Group Card Component
// =============================================================================

interface GroupCardProps {
  group: SelectableGroup;
  isExpanded: boolean;
  onToggle: () => void;
  selectedIndices: StructuredIndex[];
  onSelect: (item: SelectableItem) => void;
  disabled?: boolean;
  multiSelect: boolean;
  maxSelections: number;
}

function GroupCard({
  group,
  isExpanded,
  onToggle,
  selectedIndices,
  onSelect,
  disabled,
  multiSelect,
  maxSelections,
}: GroupCardProps) {
  const selectedInGroup = group.items.filter((item) =>
    selectedIndices.some((idx) => indicesEqual(idx, item.indices))
  ).length;

  // Determine header color from highlight settings
  const headerStyle = group.highlightColor
    ? { color: group.highlightColor }
    : undefined;
  const headerClass = group.highlight && !group.highlightColor
    ? "text-cyan-400"
    : undefined;

  return (
    <Card className="overflow-hidden">
      {/* Group header */}
      <div
        className={cn(
          "flex items-center justify-between p-3 cursor-pointer hover:bg-muted/50",
          isExpanded && "border-b"
        )}
        onClick={onToggle}
      >
        <div className="flex items-center gap-2">
          {isExpanded ? (
            <ChevronDown className="h-4 w-4 text-muted-foreground" />
          ) : (
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
          )}
          <span
            className={cn("font-semibold", headerClass)}
            style={headerStyle}
          >
            {group.label}
          </span>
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

      {/* Group content */}
      {isExpanded && (
        <div className="p-3 space-y-3">
          {/* Parent item fields (if this group has parent data) */}
          {group.parentData && group.parentSchema && (
            <div className="pb-3 border-b border-border/50">
              <SchemaFields
                data={group.parentData}
                schema={group.parentSchema}
              />
            </div>
          )}

          {/* Selectable child items */}
          <div className="space-y-2">
            {group.items.map((item, idx) => (
              <SelectableItemCard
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
      )}
    </Card>
  );
}

// =============================================================================
// Selectable Item Card Component
// =============================================================================

interface SelectableItemCardProps {
  item: SelectableItem;
  isSelected: boolean;
  onSelect: () => void;
  disabled?: boolean;
  atMax: boolean;
}

function SelectableItemCard({
  item,
  isSelected,
  onSelect,
  disabled,
  atMax,
}: SelectableItemCardProps) {
  const addon = getItemAddon(item.data);
  const label = getItemLabel(item.data);

  // Rendering priority: displayComponents > displayFormat > SchemaFields
  const displayComponents = item.displayComponents;
  const displayFormat = item.displayFormat;

  // Determine what to render for item content
  const renderContent = () => {
    // 1. display_components takes precedence
    if (displayComponents && displayComponents.length > 0) {
      return <DisplayComponents components={displayComponents} data={item.data} />;
    }
    // 2. display_format template
    if (typeof displayFormat === "string" && displayFormat) {
      return (
        <div className="text-sm text-muted-foreground">
          {renderTemplate(displayFormat, item.data)}
        </div>
      );
    }
    // 3. Fall back to display:true fields from schema
    return <SchemaFields data={item.data} schema={item.schema} />;
  };

  return (
    <div
      className={cn(
        "relative p-3 rounded-md border cursor-pointer transition-all",
        isSelected
          ? "border-primary bg-primary/5 ring-1 ring-primary"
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
      {isSelected && (
        <div className="absolute top-2 right-2">
          <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
            <Check className="h-3 w-3 text-primary-foreground" />
          </div>
        </div>
      )}

      <div className="pr-8">
        {/* Header row with label and addon info */}
        <div className="flex items-center gap-2 mb-1">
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
          <div className="text-xs text-muted-foreground mt-2">
            Last used: {formatTimeAgo(addon.last_used)}
          </div>
        )}
      </div>
    </div>
  );
}
