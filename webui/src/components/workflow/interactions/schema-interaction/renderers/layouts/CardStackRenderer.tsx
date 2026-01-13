/**
 * CardStackRenderer - Renders array items as a vertical stack of cards.
 *
 * Layout container that wraps children in a flex column with spacing.
 * Uses Field: CardRenderer to render each array item as a styled card
 * with slots for title, subtitle, highlight, and body.
 */

import React from "react";
import type { Renderer, RendererProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";
import { CardRenderer } from "./CardRenderer";

// =============================================================================
// Component
// =============================================================================

const CardStackWrapper: React.FC<RendererProps> = ({ schema: _schema, children, path: _path, data: _data }) => {
  const hasChildren = React.Children.count(children) > 0;

  if (!hasChildren) {
    return (
      <div className="text-center text-muted-foreground py-4">
        No items
      </div>
    );
  }

  return <div className="flex flex-col gap-3">{children}</div>;
};

// =============================================================================
// Renderer Definition
// =============================================================================

export const CardStackRenderer: Renderer = {
  Render: CardStackWrapper,
  Field: CardRenderer,
};

registerRenderer("card-stack", CardStackRenderer);
