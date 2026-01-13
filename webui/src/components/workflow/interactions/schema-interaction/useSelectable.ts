/**
 * useSelectable - Hook for selection state in renderers.
 *
 * Extracts selection logic from SelectableItem so renderers can handle
 * their own selection UI. This allows CardRenderer, SectionRenderer, etc.
 * to integrate selection styling directly without double-wrapping.
 *
 * Usage:
 * ```tsx
 * const selectable = useSelectable(path, data, schema);
 * if (selectable) {
 *   // Render with selection UI
 *   const { selected, disabled, handleClick, decorators } = selectable;
 * }
 * ```
 */

import { useCallback } from "react";
import type { SchemaProperty } from "./types";
import { useSelectionOptional } from "./SelectionContext";
import { useInteraction } from "@/lib/interaction-context";
import { getDecorators, type DecoratorInfo } from "./schema-utils";

// =============================================================================
// Types
// =============================================================================

export interface SelectableState {
  /** Whether this item is currently selected */
  selected: boolean;
  /** Whether selection is disabled for this item */
  disabled: boolean;
  /** Whether the interaction is readonly (history view) */
  isReadonly: boolean;
  /** Current selection mode: "select" or "review" */
  mode: "select" | "review";
  /** Display variant: "cards" or "list" */
  variant: "cards" | "list";
  /** Click handler for toggling selection */
  handleClick: () => void;
  /** Decorator info (border color, swatch, badges) */
  decorators: DecoratorInfo;
  /** Schema display label */
  label?: string;
}

// =============================================================================
// Hook
// =============================================================================

/**
 * Hook for selection state in renderers.
 *
 * @param path - Path to this item for selection tracking
 * @param data - The item data
 * @param schema - Schema for the item
 * @returns SelectableState if in a selection context and schema is selectable, null otherwise
 */
export function useSelectable(
  path: string[],
  data: unknown,
  schema: SchemaProperty
): SelectableState | null {
  const selection = useSelectionOptional();
  const { mode: interactionMode } = useInteraction();

  // Not in a selection context or not selectable
  if (!selection || !schema.selectable) {
    return null;
  }

  const { variant, isSelected, toggleSelection, canSelect, mode } = selection;

  const selected = isSelected(path);
  const canSelectThis = canSelect(path);
  const isReadonly = interactionMode.type === "readonly";
  const disabled = isReadonly || (!canSelectThis && !selected);

  // Get decorator info from item data
  const itemData = typeof data === "object" && data !== null
    ? data as Record<string, unknown>
    : { value: data };
  const decorators = getDecorators(itemData);

  // Click handler
  const handleClick = useCallback(() => {
    if (mode === "review") return;
    if (isReadonly) return;
    if (disabled) return;
    toggleSelection(path, data);
  }, [mode, isReadonly, disabled, toggleSelection, path, data]);

  return {
    selected,
    disabled,
    isReadonly,
    mode,
    variant,
    handleClick,
    decorators,
    label: schema.display_label,
  };
}

/**
 * Check if a schema is selectable.
 * Useful for conditional rendering without calling the full hook.
 */
export function isSelectable(schema: SchemaProperty): boolean {
  return schema.selectable === true;
}
