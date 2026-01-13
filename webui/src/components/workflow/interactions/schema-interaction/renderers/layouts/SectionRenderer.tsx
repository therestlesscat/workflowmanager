/**
 * SectionRenderer - Renders an object as a collapsible section.
 *
 * Slots (order matters - first match wins):
 * - section-title: Header title
 * - section-badge: Badge next to title
 * - section-summary: Summary text below title
 * - highlight: true: Prominent fields in header
 * - fallback: Expandable content area
 *
 * Usage: Set render_as: "section" on an object schema.
 */

import React, { useState, type ReactNode } from "react";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Renderer, RendererProps, SlotConfig, SlotProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";

// =============================================================================
// Slot Components
// =============================================================================

/** Title slot - section heading, inline for same line as badge */
const SectionTitleSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <span className="text-base font-semibold" data-slot={dataSlot}>{children}</span>
);

/** Badge slot - pill next to title, inline */
const SectionBadgeSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-primary/10 text-primary uppercase tracking-wide" data-slot={dataSlot}>
    {children}
  </span>
);

/** Summary slot - muted text below title row */
const SectionSummarySlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="mt-2 text-sm text-muted-foreground line-clamp-2" data-slot={dataSlot}>
    {children}
  </div>
);

/** Highlight slot - prominent fields with colored background */
const SectionHighlightSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="mt-2 flex flex-wrap gap-2" data-slot={dataSlot}>
    {React.Children.map(children, (child) => (
      <span className="text-sm font-medium px-2 py-0.5 rounded-md border-l-2 border-l-amber-600 bg-amber-600/10 text-amber-600">
        {child}
      </span>
    ))}
  </div>
);

/** Content slot - expandable body with responsive field layout */
const SectionContentSlot: React.FC<SlotProps> = ({ children, "data-slot": dataSlot }) => (
  <div className="border-t border-border pt-4 space-y-4" data-slot={dataSlot}>
    {children}
  </div>
);

// =============================================================================
// Section Wrapper (with expand/collapse)
// =============================================================================

/**
 * Separates children by their data-slot attribute.
 * Returns { titleRow: [...], belowTitle: [...], body: [...] }
 */
function separateSlotChildren(children: ReactNode) {
  const titleRow: ReactNode[] = [];
  const belowTitle: ReactNode[] = [];
  const body: ReactNode[] = [];

  React.Children.forEach(children, (child) => {
    if (!React.isValidElement(child)) return;

    const props = child.props as { "data-slot"?: string };
    const slot = props["data-slot"];
    if (slot === "title" || slot === "badge") {
      titleRow.push(child);
    } else if (slot === "summary" || slot === "highlight") {
      belowTitle.push(child);
    } else if (slot === "content") {
      body.push(child);
    } else {
      // Unknown slot goes to body
      body.push(child);
    }
  });

  return { titleRow, belowTitle, body };
}

const SectionWrapper: React.FC<RendererProps> = ({ schema, path: _path, data: _data, children }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  const { titleRow, belowTitle, body } = separateSlotChildren(children);

  const hasTitle = titleRow.length > 0;
  const hasBelowTitle = belowTitle.length > 0;
  const hasBody = body.length > 0;

  return (
    <div className="border-2 border-border rounded-lg overflow-hidden bg-card/50 shadow-sm border-l-4 border-l-primary/40">
      {/* Section Header - Clickable */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-start gap-3 p-4 text-left hover:bg-muted/30 transition-colors"
      >
        {/* Toggle Icon */}
        <ChevronRight
          className={cn(
            "h-5 w-5 shrink-0 text-muted-foreground mt-0.5 transition-transform duration-200",
            isExpanded && "rotate-90"
          )}
        />

        {/* Section Info */}
        <div className="flex-1 min-w-0">
          {/* Title Row - title and badge inline */}
          <div className="flex items-center gap-2 flex-wrap">
            {hasTitle ? titleRow : (
              schema.display_label && (
                <span className="text-base font-semibold">{schema.display_label}</span>
              )
            )}
          </div>

          {/* Below title - summary, highlights on separate lines */}
          {hasBelowTitle && belowTitle}
        </div>
      </button>

      {/* Section Content - Expandable */}
      {isExpanded && hasBody && (
        <div className="px-4 pb-4 pt-0">
          {body}
        </div>
      )}
    </div>
  );
};

// =============================================================================
// Slot Configuration
// =============================================================================

const sectionSlotConfigs: SlotConfig[] = [
  { name: "title", match: (s) => s.render_as === "section-title", Slot: SectionTitleSlot },
  { name: "badge", match: (s) => s.render_as === "section-badge", Slot: SectionBadgeSlot },
  { name: "summary", match: (s) => s.render_as === "section-summary", Slot: SectionSummarySlot },
  { name: "highlight", match: (s) => s.highlight === true, Slot: SectionHighlightSlot },
  { name: "content", match: () => true, Slot: SectionContentSlot }, // Fallback - expandable content
];

// =============================================================================
// Renderer Definition
// =============================================================================

export const SectionRenderer: Renderer = {
  slotConfigs: sectionSlotConfigs,
  Render: SectionWrapper,
  isWrapper: true, // Section wraps arbitrary content (e.g., card-stack inside section)
};

registerRenderer("section", SectionRenderer);
