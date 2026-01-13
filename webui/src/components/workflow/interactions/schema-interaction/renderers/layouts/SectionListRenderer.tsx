/**
 * SectionListRenderer - Renders array items as a vertical list of sections.
 *
 * Layout container that wraps children in a flex column with spacing.
 * Uses Field: SectionRenderer to render each array item as a collapsible section
 * with slots for title, badge, summary, and content.
 */

import React from "react";
import type { Renderer, RendererProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";
import { SectionRenderer } from "./SectionRenderer";

// =============================================================================
// Component
// =============================================================================

const SectionListWrapper: React.FC<RendererProps> = ({ children, path: _path, data: _data }) => {
  const hasChildren = React.Children.count(children) > 0;

  if (!hasChildren) {
    return (
      <div className="text-center text-muted-foreground py-4">
        No sections
      </div>
    );
  }

  return <div className="flex flex-col gap-3">{children}</div>;
};

// =============================================================================
// Renderer Definition
// =============================================================================

export const SectionListRenderer: Renderer = {
  Render: SectionListWrapper,
  Field: SectionRenderer,
};

registerRenderer("section-list", SectionListRenderer);
