/**
 * DefaultObjectRenderer - Default renderer for objects without explicit render_as.
 *
 * Simple vertical list with minimal spacing.
 * No slots - children pass through flat.
 */

import React from "react";
import type { Renderer, RendererProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";

const ObjectWrapper: React.FC<RendererProps> = ({ children }) => {
  const hasChildren = React.Children.count(children) > 0;

  if (!hasChildren) {
    return null;
  }

  return <div className="space-y-1">{children}</div>;
};

export const DefaultObjectRenderer: Renderer = {
  Render: ObjectWrapper,
};

registerRenderer("object", DefaultObjectRenderer);
