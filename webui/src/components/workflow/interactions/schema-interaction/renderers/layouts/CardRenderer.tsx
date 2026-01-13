/**
 * CardRenderer - Renders an object as a styled card with slots.
 *
 * Slots (order matters - first match wins):
 * - card-title: Header title area
 * - card-subtitle: Below title, muted text
 * - highlight: true: Prominent fields with colored background
 * - fallback: Body content area
 *
 * Selection:
 * - Uses useSelectable hook for selection state
 * - Renders selection indicator and applies selection styling
 *
 * Usage: Set render_as: "card" on an object schema.
 */

import React, { type ReactNode } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Renderer, RendererProps, SlotConfig, SlotProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";
import { useSelectable } from "../../useSelectable";

// =============================================================================
// Slot Components
// =============================================================================

/** Title slot - heading style */
const CardTitleSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="text-base font-semibold leading-snug" data-slot={dataSlot}>
    {children}
  </div>
);

/** Subtitle slot - muted text below title */
const CardSubtitleSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="mt-1 text-sm text-muted-foreground leading-relaxed" data-slot={dataSlot}>
    {children}
  </div>
);

/** Highlight slot - prominent fields with background */
const CardHighlightSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="mt-3 flex flex-wrap gap-2" data-slot={dataSlot}>
    {React.Children.map(children, (child) => (
      <span className="text-sm font-medium px-2 py-0.5 rounded-md bg-teal-600/10 text-teal-600 border-l-2 border-l-teal-600">
        {child}
      </span>
    ))}
  </div>
);

/** Body slot - main content with separator */
const CardBodySlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="border-t border-border mt-4 pt-4 space-y-3" data-slot={dataSlot}>
    {children}
  </div>
);

// =============================================================================
// Card Wrapper
// =============================================================================

/**
 * Check if children contain a title slot
 */
function hasTitleSlot(children: ReactNode): boolean {
  let hasTitle = false;
  React.Children.forEach(children, (child) => {
    if (React.isValidElement(child)) {
      const props = child.props as { "data-slot"?: string };
      if (props["data-slot"] === "title") {
        hasTitle = true;
      }
    }
  });
  return hasTitle;
}

const CardWrapper: React.FC<RendererProps> = ({ schema, path, data, index, children }) => {
  const hasChildren = React.Children.count(children) > 0;
  const hasTitle = hasTitleSlot(children);

  // Selection state (null if not selectable)
  const selectable = useSelectable(path, data, schema);

  // Extract selection state for styling
  const isSelectable = selectable !== null;
  const selected = selectable?.selected ?? false;
  const disabled = selectable?.disabled ?? false;
  const isReadonly = selectable?.isReadonly ?? false;
  const mode = selectable?.mode ?? "select";
  const handleClick = selectable?.handleClick;
  const borderColor = selectable?.decorators.borderColor;

  return (
    <div
      className={cn(
        "relative rounded-lg border-2 bg-card/80 transition-all",
        // Non-selectable: default border
        !isSelectable && "border-border",
        // Selectable without decorator border
        isSelectable && !borderColor && (selected
          ? "border-primary bg-primary/5 ring-1 ring-primary"
          : "border-border hover:border-muted-foreground/50 hover:bg-muted/30"),
        // Selectable with decorator border
        isSelectable && borderColor && (selected
          ? "bg-primary/5"
          : "hover:bg-muted/30"),
        // Interactive states
        isSelectable && "cursor-pointer",
        isSelectable && disabled && !isReadonly && "opacity-50 cursor-not-allowed",
        isSelectable && (mode === "review" || isReadonly) && "cursor-default",
        isSelectable && isReadonly && !selected && "opacity-60"
      )}
      onClick={handleClick}
      style={
        isSelectable && borderColor
          ? {
              border: `${selected ? "2px" : "1px"} solid ${selected ? borderColor : `${borderColor}40`}`,
              borderLeft: `${selected ? "5px" : "3px"} solid ${borderColor}`,
            }
          : undefined
      }
    >
      <div className="p-5">
        {/* Selection indicator (top-right) */}
        {isSelectable && mode === "select" && selected && (
          <div className="absolute top-2 right-2">
            <div className="h-5 w-5 rounded-full bg-primary flex items-center justify-center">
              <Check className="h-3 w-3 text-primary-foreground" />
            </div>
          </div>
        )}

        {/* Index badge */}
        {index !== undefined && (
          <div className="absolute -left-3 -top-3 w-7 h-7 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-sm font-bold shadow-sm z-10">
            {index + 1}
          </div>
        )}

        {/* Content with padding for selection indicator */}
        <div className={cn(isSelectable && mode === "select" && selected && "pr-8")}>
          {/* Fallback title from schema.display_label only if no title slot */}
          {!hasTitle && schema.display_label && (
            <div className="text-base font-semibold leading-snug mb-2">
              {schema.display_label}
            </div>
          )}

          {hasChildren ? children : (
            <div className="text-center text-muted-foreground py-4">
              No content
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// =============================================================================
// Slot Configuration
// =============================================================================

const cardSlotConfigs: SlotConfig[] = [
  { name: "title", match: (s) => s.render_as === "card-title", Slot: CardTitleSlot },
  { name: "subtitle", match: (s) => s.render_as === "card-subtitle", Slot: CardSubtitleSlot },
  { name: "highlight", match: (s) => s.highlight === true, Slot: CardHighlightSlot },
  { name: "body", match: () => true, Slot: CardBodySlot }, // Fallback
];

// =============================================================================
// Renderer Definition
// =============================================================================

export const CardRenderer: Renderer = {
  slotConfigs: cardSlotConfigs,
  Render: CardWrapper,
};

registerRenderer("card", CardRenderer);
