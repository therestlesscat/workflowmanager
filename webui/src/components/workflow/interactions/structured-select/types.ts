/**
 * TypeScript interfaces for schema-based rendering.
 * Mirrors TUI's SchemaRenderMixin data structures.
 */

/**
 * JSON Schema property definition with display hints.
 * Used throughout the schema rendering system.
 */
export interface SchemaProperty {
  type?: "string" | "number" | "boolean" | "array" | "object";
  display?: boolean;
  display_label?: string;
  display_format?: string;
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
