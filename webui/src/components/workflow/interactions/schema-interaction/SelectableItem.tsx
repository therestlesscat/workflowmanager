/**
 * SelectableItem - Wrapper that adds selection UI to an item.
 *
 * Shows checkbox (multi-select) or radio (single-select) based on context.
 * Handles click to toggle selection.
 * Provides selected state styling.
 * Renders decorator elements (swatch, badges) from _metadata.decorators.
 */

import { type ReactNode } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import type { SchemaProperty } from "./types";
import { useSelection } from "./SelectionContext";
import { useInteraction } from "@/lib/interaction-context";
import { getDecorators } from "./schema-utils";
import { ColorSwatch, DecoratorBadges } from "./renderers";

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

  // Get item data and decorators
  const itemData = typeof data === "object" && data !== null
    ? data as Record<string, unknown>
    : { value: data };

  // Label comes from schema
  const label = schema.display_label;

  // Extract decorator info (border, swatch, badges)
  const { borderColor, swatchColor, badges } = getDecorators(itemData);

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
          !borderColor && (selected
            ? "border-primary bg-primary/5 ring-1 ring-primary"
            : "hover:border-muted-foreground/50 hover:bg-muted/30"),
          borderColor && (selected
            ? "bg-primary/5"
            : "hover:bg-muted/30"),
          disabled && !isReadonly && "opacity-50 cursor-not-allowed",
          (mode === "review" || isReadonly) && "cursor-default",
          isReadonly && !selected && "opacity-60"
        )}
        onClick={handleClick}
        style={
          borderColor
            ? {
                border: `${selected ? "2px" : "1px"} solid ${selected ? borderColor : `${borderColor}40`}`,
                borderLeft: `${selected ? "5px" : "3px"} solid ${borderColor}`,
              }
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
          {/* Single row: swatch, label, content, badges */}
          <div className="flex items-center gap-2">
            {swatchColor && <ColorSwatch color={swatchColor} size="sm" />}
            {label && <span>{label}</span>}
            {children}
            {badges.length > 0 && (
              <DecoratorBadges badges={badges} className="ml-auto flex gap-1" />
            )}
          </div>
        </div>
      </Card>
    );
  }

  // List variant
  return (
    <div
      className={cn(
        "relative flex items-start gap-3 p-3 rounded-lg cursor-pointer transition-all",
        !borderColor && "border",
        !borderColor && (selected
          ? "border-primary bg-primary/5"
          : "hover:border-muted-foreground/50 hover:bg-muted/30"),
        borderColor && (selected
          ? "bg-primary/5"
          : "hover:bg-muted/30"),
        disabled && !isReadonly && "opacity-50 cursor-not-allowed",
        (mode === "review" || isReadonly) && "cursor-default",
        isReadonly && !selected && "opacity-60"
      )}
      onClick={handleClick}
      style={
        borderColor
          ? {
              border: `${selected ? "2px" : "1px"} solid ${selected ? borderColor : `${borderColor}40`}`,
              borderLeft: `${selected ? "5px" : "3px"} solid ${borderColor}`,
            }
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
          style={swatchColor && !selected ? { borderColor: swatchColor } : undefined}
        >
          {selected && <Check className="h-3 w-3 text-primary-foreground" />}
        </div>
      )}

      <div className="flex-1 min-w-0">
        {/* Header row: swatch, label, content */}
        <div className="flex items-center gap-2">
          {swatchColor && <ColorSwatch color={swatchColor} size="sm" />}
          {label && <span>{label}</span>}
          {children}
        </div>

        {/* Badges below content */}
        {badges.length > 0 && (
          <div className="mt-1">
            <DecoratorBadges badges={badges} className="flex gap-1" />
          </div>
        )}
      </div>
    </div>
  );
}
