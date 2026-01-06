/**
 * SelectableItem - Wrapper that adds selection UI to an item.
 *
 * Shows checkbox (multi-select) or radio (single-select) based on context.
 * Handles click to toggle selection.
 * Provides selected state styling.
 */

import { type ReactNode } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import type { SchemaProperty } from "./types";
import { useSelection } from "./SelectionContext";
import { useInteraction } from "@/lib/interaction-context";
import { getItemAddon, formatTimeAgo } from "./schema-utils";
import { ColorSwatch } from "./renderers/nudges";
import { Badge } from "@/components/ui/badge";

// =============================================================================
// Types
// =============================================================================

interface SelectableItemProps {
  /** Path to this item for selection tracking */
  path: string[];
  /** The item data */
  data: unknown;
  /** Schema for the item */
  schema: SchemaProperty;
  /** Content to render inside the item */
  children: ReactNode;
}

// =============================================================================
// Component
// =============================================================================

export function SelectableItem({
  path,
  data,
  schema,
  children,
}: SelectableItemProps) {
  const { variant, isSelected, toggleSelection, canSelect, mode } = useSelection();
  const { mode: interactionMode } = useInteraction();

  const selected = isSelected(path);
  const canSelectThis = canSelect(path);
  const isReadonly = interactionMode.type === "readonly";
  const disabled = isReadonly || (!canSelectThis && !selected);

  // Get item metadata - schema-driven, no field guessing
  const itemData = typeof data === "object" && data !== null
    ? data as Record<string, unknown>
    : { value: data };

  // Label comes from schema, not from guessing field names
  const label = schema.display_label;
  const addon = getItemAddon(itemData);

  const handleClick = () => {
    if (mode === "review") return; // No selection in review mode
    if (isReadonly) return; // No selection in readonly mode (history view)
    if (disabled) return;
    toggleSelection(path, data);
  };

  // Cards variant
  if (variant === "cards") {
    return (
      <Card
        className={cn(
          "relative p-3 cursor-pointer transition-all",
          selected
            ? "border-primary bg-primary/5 ring-1 ring-primary"
            : "hover:border-muted-foreground/50 hover:bg-muted/30",
          disabled && !isReadonly && "opacity-50 cursor-not-allowed",
          (mode === "review" || isReadonly) && "cursor-default",
          isReadonly && !selected && "opacity-60"
        )}
        onClick={handleClick}
        style={
          addon?.color
            ? { borderLeftColor: addon.color, borderLeftWidth: "3px" }
            : undefined
        }
      >
        {/* Selection indicator (top-right for cards) */}
        {mode === "select" && selected && (
          <div className="absolute top-2 right-2">
            <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
              <Check className="h-3 w-3 text-primary-foreground" />
            </div>
          </div>
        )}

        <div className={cn(mode === "select" && selected && "pr-8")}>
          {/* Header row with addon info - only if we have addon or label */}
          {(label || addon?.color || addon?.score !== undefined) && (
            <div className="flex items-center gap-2 mb-1">
              {addon?.color && <ColorSwatch color={addon.color} size="sm" />}
              {label && <span className="font-medium">{label}</span>}
              {addon?.score !== undefined && (
                <Badge variant="outline" className="text-xs ml-auto">
                  {Math.round(addon.score)}%
                </Badge>
              )}
            </div>
          )}

          {/* Item content */}
          {children}

          {/* Addon metadata */}
          {addon?.last_used && (
            <div className="text-xs text-muted-foreground mt-2">
              Last used: {formatTimeAgo(addon.last_used)}
            </div>
          )}
        </div>
      </Card>
    );
  }

  // List variant
  return (
    <div
      className={cn(
        "relative flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-all",
        selected
          ? "border-primary bg-primary/5"
          : "hover:border-muted-foreground/50 hover:bg-muted/30",
        disabled && !isReadonly && "opacity-50 cursor-not-allowed",
        (mode === "review" || isReadonly) && "cursor-default",
        isReadonly && !selected && "opacity-60"
      )}
      onClick={handleClick}
      style={
        addon?.color
          ? { borderLeftColor: addon.color, borderLeftWidth: "3px" }
          : undefined
      }
    >
      {/* Selection indicator (left side for list) */}
      {mode === "select" && (
        <div
          className={cn(
            "flex-shrink-0 w-5 h-5 rounded-full border-2 flex items-center justify-center mt-0.5",
            selected ? "border-primary bg-primary" : "border-muted-foreground/30"
          )}
          style={addon?.color && !selected ? { borderColor: addon.color } : undefined}
        >
          {selected && <Check className="h-3 w-3 text-primary-foreground" />}
        </div>
      )}

      <div className="flex-1 min-w-0">
        {/* Header with addon - only if we have addon or label */}
        {(label || addon?.color || addon?.score !== undefined) && (
          <div className="flex items-center gap-2">
            {addon?.color && <ColorSwatch color={addon.color} size="sm" />}
            {label && <span className="font-medium">{label}</span>}
            {addon?.score !== undefined && (
              <Badge variant="outline" className="text-xs ml-auto">
                {Math.round(addon.score)}%
              </Badge>
            )}
          </div>
        )}

        {/* Item content */}
        <div className={label || addon?.color || addon?.score !== undefined ? "mt-1" : undefined}>
          {children}
        </div>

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
