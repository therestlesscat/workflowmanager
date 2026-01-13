/**
 * Renderer Interface - Types for the slot-based renderer pattern.
 *
 * Renderers receive pre-rendered children grouped into slots.
 * They control LAYOUT only - no access to raw data or children's schemas.
 *
 * Architecture (from R4):
 * - SchemaRenderer extracts innerData from objects/arrays
 * - SchemaRenderer iterates renderer.slotConfigs
 * - SchemaRenderer filters data by match function, wraps in Slot component
 * - Renderer receives only schema (for styling hints) and children (pre-rendered)
 *
 * Styling:
 * - Renderer can style itself using its own schema
 * - Slots can style children using CSS (relative selectors like [&>*])
 * - Renderer cannot programmatically access children's schemas
 */

import type { ReactNode, FC } from "react";
import type { SchemaProperty } from "../types";

// =============================================================================
// Slot Configuration
// =============================================================================

/**
 * Props for Slot wrapper components.
 */
export interface SlotProps {
  /** Slot identifier for parent layout detection */
  "data-slot"?: string;
  /** The slot contents */
  children: ReactNode;
}

/**
 * Slot configuration for grouping fields.
 *
 * Order matters - first matching slot wins (like CSS cascade).
 * Always include a fallback slot with `match: () => true` at the end.
 */
export interface SlotConfig {
  /** Slot identifier (e.g., "title", "badge", "body") - passed as data-slot prop */
  name: string;

  /** Filter function - receives schema, returns true if field belongs in this slot */
  match: (schema: SchemaProperty) => boolean;

  /** Component to wrap matched fields. Receives data-slot prop for parent detection. */
  Slot: FC<SlotProps>;
}

// =============================================================================
// Renderer Interface
// =============================================================================

/**
 * Renderer definition for container types.
 *
 * Renderers define:
 * - Render: The wrapper component for the container
 * - slotConfigs: How to group children into slots (for objects)
 * - Field: Renderer to use for array items (for arrays)
 *
 * If a child has render_as that's a container, it gets its own Renderer.
 * Otherwise, children eventually hit TerminalRenderer.
 */
export interface Renderer {
  /**
   * Slot configuration for grouping children.
   * If not provided, children are rendered flat.
   * Order matters - first matching slot wins.
   */
  slotConfigs?: SlotConfig[];

  /**
   * Wrapper component for the container.
   * Receives schema (for styling hints), optional index, and children.
   */
  Render: FC<RendererProps>;

  /**
   * Renderer to use for array items.
   * When set, each array item is rendered using this renderer's
   * Render component and slotConfigs (if any).
   * This allows list containers (section-list, card-stack) to delegate
   * item rendering to item renderers (section, card).
   */
  Field?: Renderer;

  /**
   * When true, this renderer acts as a wrapper/container for arbitrary content.
   * Children with their own render_as will be rendered INSIDE this wrapper.
   *
   * When false (default), this renderer provides a template for content.
   * Children with their own render_as will REPLACE this renderer entirely.
   *
   * Example:
   * - SectionRenderer (isWrapper: true): section wraps card-stack content
   * - CardRenderer (isWrapper: false): card-content replaces card template
   */
  isWrapper?: boolean;
}

/**
 * Props passed to Renderer.Render component.
 */
export interface RendererProps {
  /** Schema for this level (for styling hints like display_label, selectable) */
  schema: SchemaProperty;
  /** Path to this data in the tree (for selection tracking) */
  path: string[];
  /** The data being rendered (for selection and decorators) */
  data: unknown;
  /** Index in parent array (for numbered items like "1", "2", "3") */
  index?: number;
  /** Pre-rendered children (already grouped into slots if slotConfigs defined) */
  children: ReactNode;
}

// =============================================================================
// Inner Data Item (used by SchemaRenderer)
// =============================================================================

/**
 * Extracted item from object/array for iteration.
 * SchemaRenderer produces these, then filters by slot match functions.
 */
export interface InnerDataItem {
  /** Key (property name for objects, index for arrays) */
  key: string | number;
  /** The data value */
  value: unknown;
  /** Schema for this item */
  schema: SchemaProperty;
  /** Whether strict mode should be applied to children */
  strictMode: boolean;
}
