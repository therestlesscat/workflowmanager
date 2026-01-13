/**
 * CardContentRenderer - Renders a labeled content block (mini-card).
 *
 * Visual: Header bar (display_label) + content area below.
 * Used for card-content items inside card-stack containers.
 *
 * Content handling:
 * - Strings: renders the value directly
 * - Objects with display_format: renders formatted template
 * - Objects without display_format: renders children via slots
 */

import React from "react";
import { cn } from "@/lib/utils";
import type { Renderer, RendererProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";
import { renderTemplate } from "@/lib/template-service";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";

// =============================================================================
// Component
// =============================================================================

const CardContentWrapper: React.FC<RendererProps> = ({ schema, path: _path, data, children }) => {
  const { state: workflowState } = useWorkflowStateContext();
  const templateState = (workflowState.state_mapped || {}) as Record<string, unknown>;

  const header = schema.display_label;
  const hasChildren = React.Children.count(children) > 0;

  // Determine content to display
  let content: React.ReactNode;

  if (schema.display_format) {
    // Object or string with display_format - render template
    const formatted = renderTemplate(schema.display_format, data, templateState);
    content = (
      <div className="text-sm text-foreground whitespace-pre-wrap break-words">
        {formatted}
      </div>
    );
  } else if (typeof data === "string") {
    // Plain string - render directly
    content = (
      <div className="text-sm text-foreground whitespace-pre-wrap break-words">
        {data}
      </div>
    );
  } else if (hasChildren) {
    // Object with children - render them
    content = <div className="space-y-2">{children}</div>;
  } else {
    // Fallback
    content = (
      <div className="text-sm text-muted-foreground italic">
        No content
      </div>
    );
  }

  return (
    <div className={cn(
      "rounded-lg border bg-card overflow-hidden",
      "shadow-sm"
    )}>
      {/* Header */}
      {header && (
        <div className="px-4 py-2 bg-muted/50 border-b">
          <span className="font-medium text-sm">{header}</span>
        </div>
      )}

      {/* Content */}
      <div className="p-4">
        {content}
      </div>
    </div>
  );
};

// =============================================================================
// Renderer Definition
// =============================================================================

export const CardContentRenderer: Renderer = {
  Render: CardContentWrapper,
  // No slotConfigs - content is handled directly
  // No Field - not a container that iterates
};

registerRenderer("card-content", CardContentRenderer);
