/**
 * Terminal renderer - routes to specific renderer based on render_as type.
 * This is the main entry point for rendering individual field values.
 */

import type { RenderAs, Nudge } from "../types";
import { TextRenderer } from "./TextRenderer";
import { ColorRenderer } from "./ColorRenderer";
import { UrlRenderer } from "./UrlRenderer";
import { DateTimeRenderer } from "./DateTimeRenderer";
import { NumberRenderer } from "./NumberRenderer";
import { ImageRenderer } from "./ImageRenderer";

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
}

export function TerminalRenderer({
  fieldKey: _fieldKey,
  value,
  label,
  renderAs,
  nudges = [],
  className,
}: TerminalRendererProps) {
  // Handle null/undefined values
  if (value === null || value === undefined) {
    return null;
  }

  // Convert value to string for most renderers
  const stringValue = String(value);

  // Route to appropriate renderer based on render_as
  switch (renderAs) {
    case "text":
      return (
        <TextRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    case "color":
      return (
        <ColorRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    case "url":
      return (
        <UrlRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    case "datetime":
      return (
        <DateTimeRenderer
          value={value as string | number}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    case "number":
      return (
        <NumberRenderer
          value={value as number | string}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    case "image":
      return (
        <ImageRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );

    default:
      // Default to text rendering - render_as is a suggestion, not requirement
      return (
        <TextRenderer
          value={stringValue}
          label={label}
          nudges={nudges}
          className={className}
        />
      );
  }
}
