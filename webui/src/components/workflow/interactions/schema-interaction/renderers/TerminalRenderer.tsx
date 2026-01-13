/**
 * Terminal renderer - routes to specific renderer based on render_as type.
 * This is the main entry point for rendering individual field values.
 *
 * Selection:
 * - When path/data/schema are provided and schema.selectable is true,
 *   wraps content in SelectableWrapper with selection UI.
 */

import type { RenderAs, Nudge, SchemaProperty } from "../types";
import { useSelectable } from "../useSelectable";
import { SelectableWrapper } from "../SelectableWrapper";
import { TextRenderer } from "./TextRenderer";
import { ColorRenderer } from "./ColorRenderer";
import { UrlRenderer } from "./UrlRenderer";
import { DateTimeRenderer } from "./DateTimeRenderer";
import { NumberRenderer } from "./NumberRenderer";
import { ImageRenderer } from "./ImageRenderer";

// =============================================================================
// Types
// =============================================================================

interface TerminalRendererProps {
  /** Field key */
  fieldKey: string;
  /** The value to render */
  value: unknown;
  /** Field label */
  label?: string;
  /** How to render the value */
  renderAs?: RenderAs;
  /** UI enhancements to apply */
  nudges?: Nudge[];
  /** Additional CSS classes */
  className?: string;
  /** Path for selection tracking (optional) */
  path?: string[];
  /** Data for selection (optional) */
  data?: unknown;
  /** Schema for selection (optional) */
  schema?: SchemaProperty;
}

// =============================================================================
// TerminalRenderer
// =============================================================================

export function TerminalRenderer({
  fieldKey: _fieldKey,
  value,
  label,
  renderAs,
  nudges = [],
  className,
  path = [],
  data,
  schema,
}: TerminalRendererProps) {
  // Selection state (null if not selectable or missing props)
  const selectable = useSelectable(path, data ?? value, schema ?? { type: "string" });

  // Handle null/undefined values
  if (value === null || value === undefined) {
    return null;
  }

  // Convert value to string for most renderers
  const stringValue = String(value);

  // Route to appropriate renderer based on render_as
  let content: React.ReactNode;
  switch (renderAs) {
    case "text":
      content = (
        <TextRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    case "color":
      content = (
        <ColorRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    case "url":
      content = (
        <UrlRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    case "datetime":
      content = (
        <DateTimeRenderer
          value={value as string | number}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    case "number":
      content = (
        <NumberRenderer
          value={value as number | string}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    case "image":
      content = (
        <ImageRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
      break;

    default:
      // Default to text rendering - render_as is a suggestion, not requirement
      content = (
        <TextRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
  }

  // If selectable, wrap in SelectableWrapper
  if (selectable) {
    return (
      <SelectableWrapper selectable={selectable}>
        {content}
      </SelectableWrapper>
    );
  }

  return content;
}
