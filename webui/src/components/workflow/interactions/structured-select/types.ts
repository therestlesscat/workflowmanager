/**
 * TypeScript interfaces for schema-based rendering.
 * Mirrors TUI's SchemaRenderMixin data structures.
 */

/**
 * Display component definition for platform-agnostic rendering.
 * Used within display_components array to define how fields are rendered.
 */
export interface DisplayComponent {
  /** Data field to display (mutually exclusive with display_format for value source) */
  field?: string;
  /** Label shown to user */
  display_label?: string;
  /** Rendering type hint: color, image, url, or default text */
  type?: "color" | "image" | "url";
  /** Text prepended to value */
  prefix?: string;
  /** Text appended to value */
  suffix?: string;
  /** Jinja2 template for complex rendering (alternative to field) */
  display_format?: string;
}

/** UX nudge hints for preferred display mode */
export type UxNudge = "list" | "table" | "cards" | "compact" | "dropdown";

/**
 * JSON Schema property definition with display hints.
 * Used throughout the schema rendering system.
 */
export interface SchemaProperty {
  type?: "string" | "number" | "boolean" | "array" | "object";
  display?: boolean;
  display_label?: string;
  display_format?: string;
  /** Platform-agnostic display components (takes precedence over display_format) */
  display_components?: DisplayComponent[];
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
 * Rendered field ready for display.
 * Output of schema-aware field rendering.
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
