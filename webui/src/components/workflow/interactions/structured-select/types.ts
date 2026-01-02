/**
 * TypeScript interfaces for schema-based rendering.
 * Mirrors TUI's SchemaRenderMixin data structures.
 *
 * NEW ARCHITECTURE (2026-01-01):
 * - render_as: Explicit rendering type (text, color, url, datetime, number, image)
 * - nudges: UI enhancements (copy, swatch, external-link, preview, download)
 * - computed: Virtual fields with display_format templates
 * - display_order: Sort position for fields
 */

/** UX nudge hints for preferred display mode */
export type UxNudge = "list" | "table" | "cards" | "compact" | "dropdown";

/** Explicit rendering type for terminal renderers */
export type RenderAs = "text" | "color" | "url" | "datetime" | "number" | "image";

/** UI enhancement nudges applied to rendered values */
export type Nudge = "copy" | "swatch" | "external-link" | "preview" | "download";

/**
 * Computed field definition - virtual fields derived from other properties.
 * Lives in schema.computed alongside schema.properties.
 */
export interface ComputedField {
  /** Whether to display this computed field */
  display?: boolean;
  /** Sort position (works across properties + computed) */
  display_order?: number;
  /** Human-readable label */
  display_label?: string;
  /** Jinja2 template - REQUIRED for computed fields */
  display_format: string;
  /** How to render the computed value */
  render_as?: RenderAs;
  /** UI enhancements to apply */
  nudges?: Nudge[];
}

/**
 * JSON Schema property definition with display hints.
 * Used throughout the schema rendering system.
 */
export interface SchemaProperty {
  type?: "string" | "number" | "boolean" | "array" | "object";
  display?: boolean;
  display_label?: string;
  display_format?: string;
  /** Sort position for display (works across properties + computed) */
  display_order?: number;
  /** Explicit rendering type - REQUIRED for new schemas */
  render_as?: RenderAs;
  /** UI enhancements to apply */
  nudges?: Nudge[];
  /** Virtual fields derived from other properties */
  computed?: Record<string, ComputedField>;
  /** UX hint for preferred display mode */
  ux_nudge?: UxNudge;
  highlight?: boolean;
  highlight_color?: string;
  selectable?: boolean;
  description?: string;
  items?: SchemaProperty;
  properties?: Record<string, SchemaProperty>;
  additionalProperties?: SchemaProperty;
  enum?: string[];
}

/**
 * Addon data embedded in items by the server.
 * Provides styling hints and usage metadata.
 */
export interface AddonData {
  color?: string;      // Hex color for styling
  score?: number;      // Compatibility score (0-100)
  last_used?: string;  // ISO timestamp of last usage
}

/**
 * Displayable field ready for terminal rendering.
 * Output of collectDisplayableFields(), input to TerminalRenderer.
 */
export interface DisplayableField {
  /** Field key (property name or computed field name) */
  key: string;
  /** Human-readable label */
  label: string;
  /** Evaluated value (from data or computed template) */
  value: unknown;
  /** Schema type for recursion decisions */
  type?: "string" | "number" | "boolean" | "array" | "object";
  /** How to render this field */
  render_as?: RenderAs;
  /** UI enhancements to apply */
  nudges?: Nudge[];
  /** Sort order */
  display_order?: number;
  /** Whether this is a computed field */
  isComputed: boolean;
  /** Schema for nested recursion (arrays/objects) */
  schema?: SchemaProperty;
  /** Highlighting */
  highlight?: boolean;
  highlightColor?: string;
}

/**
 * @deprecated Use DisplayableField instead.
 * Rendered field ready for display.
 */
export interface RenderedField {
  key: string;
  label: string;
  value: string | string[];
  type: "scalar" | "array";
  highlight: boolean;
  highlightColor?: string;
  displayFormat?: "list" | "join" | string;
}

/**
 * Context for template parsing.
 * Contains item data and optional workflow state.
 */
export interface TemplateContext {
  [key: string]: unknown;
  state?: Record<string, unknown>;
}

/**
 * Schema with parsed display metadata.
 * Used for rendering decisions.
 */
export interface ParsedSchema {
  type: string;
  isSelectable: boolean;
  hasNestedSelectable: boolean;
  displayLabel: string;
  displayFormat?: string;
  highlight: boolean;
  highlightColor?: string;
  properties: Record<string, ParsedSchemaProperty>;
  items?: ParsedSchema;
  additionalProperties?: ParsedSchema;
}

export interface ParsedSchemaProperty extends ParsedSchema {
  key: string;
  shouldDisplay: boolean;
}

/**
 * Selectable item with full context for rendering.
 * Extends the basic SelectableItem from schema-utils.
 */
export interface RenderableItem {
  indices: (string | number)[];
  data: Record<string, unknown>;
  schema: SchemaProperty;
  parentData?: Record<string, unknown>;
  parentSchema?: SchemaProperty;
  groupKey: string;
  groupLabel: string;
  addon?: AddonData;
}

/**
 * Group of selectable items with rendering context.
 */
export interface RenderableGroup {
  key: string;
  label: string;
  description?: string;
  schema: SchemaProperty;
  parentData?: Record<string, unknown>;
  items: RenderableItem[];
  highlight?: boolean;
  highlightColor?: string;
}
