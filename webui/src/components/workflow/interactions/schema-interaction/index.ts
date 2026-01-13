/**
 * Schema Interaction Module
 *
 * Unified schema-driven rendering for both select and review modes.
 * Replaces the old StructuredSelect and ReviewGrouped implementations.
 */

// Types
export type { SchemaProperty, AddonData, RenderAs, Nudge, ComputedField, DisplayMode, SpecialRendererType } from "./types";
export { normalizeDisplay, isSpecialRendererType, SPECIAL_RENDERER_TYPES } from "./types";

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
export { SelectableItem } from "./SelectableItem"; // Kept for potential future use
export { useSelectable, isSelectable, type SelectableState } from "./useSelectable";

// Terminal renderers
export { TerminalRenderer, ErrorRenderer, ColorSwatch } from "./renderers";

// Layout renderers (Renderer pattern)
export * from "./renderers/layouts";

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
