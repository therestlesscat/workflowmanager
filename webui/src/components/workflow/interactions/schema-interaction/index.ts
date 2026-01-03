/**
 * Schema Interaction Module
 *
 * Unified schema-driven rendering for both select and review modes.
 * Replaces the old StructuredSelect and ReviewGrouped implementations.
 */

// Types
export type { SchemaProperty, AddonData, RenderAs, Nudge, UxNudge, ComputedField } from "./types";

// Utilities
export { getItemAddon, formatTimeAgo, formatLabel } from "./schema-utils";

// Main host component
export {
  SchemaInteractionHost,
  type SchemaInteractionResult,
  type SchemaInteractionState,
} from "./SchemaInteractionHost";

// Context
export {
  SelectionProvider,
  useSelection,
  useSelectionOptional,
  type InteractionMode,
  type VariantStyle,
  type SelectionContextValue,
} from "./SelectionContext";

// Schema rendering
export { SchemaRenderer } from "./SchemaRenderer";
export { SelectableItem } from "./SelectableItem";

// Containers
export { ArrayContainer } from "./ArrayContainer";
export { ObjectContainer } from "./ObjectContainer";

// Terminal renderers
export { TerminalRenderer, ErrorRenderer, ColorSwatch } from "./renderers";

// Controlled variants for InteractionHost lazy loading
export const schemaInteractionControlledVariants = {
  cards: {
    Component: async () => {
      const { SchemaInteractionHost } = await import("./SchemaInteractionHost");
      return { default: SchemaInteractionHost };
    },
    defaultProps: { variant: "cards" as const },
  },
  list: {
    Component: async () => {
      const { SchemaInteractionHost } = await import("./SchemaInteractionHost");
      return { default: SchemaInteractionHost };
    },
    defaultProps: { variant: "list" as const },
  },
};
