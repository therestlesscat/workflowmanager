/**
 * ContainerRenderer - Routes to specific container type implementations.
 *
 * Container types control the layout of their children:
 * - table: Renders data as a table with columns
 * - grid: (future) Grid layout
 * - list: (future) List layout with specific styling
 */

import type { SchemaProperty, ContainerType } from "../../types";
import { TableRenderer } from "./TableRenderer";
import { SectionListRenderer } from "./SectionListRenderer";
import { CardStackRenderer } from "./CardStackRenderer";
import { ErrorRenderer } from "../ErrorRenderer";

// =============================================================================
// Types
// =============================================================================

interface ContainerRendererProps {
  /** The container type to render */
  type: ContainerType;
  /** The data to render (usually array or object) */
  data: unknown;
  /** Schema with render_as set to a container type */
  schema: SchemaProperty;
  /** Path to this data in the tree */
  path: string[];
  /** Strict mode for display=true traversal */
  strictMode?: boolean;
}

// =============================================================================
// Component
// =============================================================================

export function ContainerRenderer({
  type,
  data,
  schema,
  path,
  strictMode = false,
}: ContainerRendererProps) {
  switch (type) {
    case "table":
      return (
        <TableRenderer
          data={data}
          schema={schema}
          path={path}
          strictMode={strictMode}
        />
      );

    case "section-list":
      return (
        <SectionListRenderer
          data={data}
          schema={schema}
          path={path}
          strictMode={strictMode}
        />
      );

    case "card-stack":
      return (
        <CardStackRenderer
          data={data}
          schema={schema}
          path={path}
          strictMode={strictMode}
        />
      );

    case "grid":
      // Future implementation
      return (
        <ErrorRenderer
          fieldKey={path.join(".") || "container"}
          renderAs="text"
          value={`Grid container not yet implemented`}
        />
      );

    case "list":
      // Future implementation
      return (
        <ErrorRenderer
          fieldKey={path.join(".") || "container"}
          renderAs="text"
          value={`List container not yet implemented`}
        />
      );

    default:
      return (
        <ErrorRenderer
          fieldKey={path.join(".") || "container"}
          renderAs="text"
          value={`Unknown container type: ${type}`}
        />
      );
  }
}
