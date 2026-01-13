/**
 * DefaultObjectRenderer - Default renderer for objects without explicit render_as.
 *
 * Simple vertical list with minimal spacing.
 * No slots - children pass through flat.
 *
 * Selection:
 * - Uses useSelectable hook for selection state
 * - Wraps in SelectableWrapper when selectable
 */

import React from "react";
import type { Renderer, RendererProps } from "../renderer-types";
import { registerRenderer } from "../../helpers/getRenderer";
import { useSelectable } from "../../useSelectable";
import { SelectableWrapper } from "../../SelectableWrapper";

const ObjectWrapper: React.FC<RendererProps> = ({ schema, path, data, children }) => {
  const hasChildren = React.Children.count(children) > 0;

  // Selection state (null if not selectable)
  const selectable = useSelectable(path, data, schema);

  if (!hasChildren) {
    return null;
  }

  const content = <div className="space-y-1">{children}</div>;

  // If selectable, wrap in SelectableWrapper
  if (selectable) {
    return (
      <SelectableWrapper selectable={selectable}>
        {content}
      </SelectableWrapper>
    );
  }

  return content;
};

export const DefaultObjectRenderer: Renderer = {
  Render: ObjectWrapper,
};

registerRenderer("object", DefaultObjectRenderer);
