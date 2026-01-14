/**
 * UX namespace utilities for schema-driven rendering.
 *
 * Supports three formats (checked in priority order):
 * 1. _ux object: { "_ux": { "display": "visible", "render_as": "card" } }
 * 2. _ux.* flat: { "_ux.display": "visible", "_ux.render_as": "card" }
 * 3. Legacy root: { "display": "visible", "render_as": "card" }
 *
 * This enables clean separation of JSON Schema validation from UI rendering.
 */

import type { UxConfig } from "./types";

// =============================================================================
// UX Property Keys
// =============================================================================

/**
 * All UX property keys that should be extracted from schema.
 * Used for both extraction and validation.
 */
const UX_KEYS = [
  "display",
  "display_label",
  "display_format",
  "display_order",
  "display_mode",
  "render_as",
  "nudges",
  "computed",
  "highlight",
  "highlight_color",
  "selectable",
  "input_schema",
  "input_type",
  "form_type",
  "enum_labels",
] as const;

// =============================================================================
// getUx() - Main Extraction Function
// =============================================================================

/**
 * Extract UX configuration from a schema node.
 *
 * Checks for UX properties in priority order:
 * 1. _ux object namespace: schema._ux.property
 * 2. _ux.* flat notation: schema["_ux.property"]
 * 3. Legacy root-level: schema.property
 *
 * @param schema - The schema node to extract UX from
 * @returns UxConfig with all found UX properties
 *
 * @example
 * // All three formats produce the same result:
 * getUx({ _ux: { display: "visible" } })
 * getUx({ "_ux.display": "visible" })
 * getUx({ display: "visible" })
 * // => { display: "visible" }
 */
export function getUx(schema: Record<string, unknown> | undefined | null): UxConfig {
  if (!schema) return {};

  const result: UxConfig = {};

  // Check for _ux object namespace first (highest priority)
  const uxObject = schema._ux as Record<string, unknown> | undefined;

  for (const key of UX_KEYS) {
    // Priority 1: _ux object namespace
    if (uxObject && key in uxObject) {
      (result as Record<string, unknown>)[key] = uxObject[key];
      continue;
    }

    // Priority 2: _ux.* flat notation
    const flatKey = `_ux.${key}`;
    if (flatKey in schema) {
      (result as Record<string, unknown>)[key] = schema[flatKey];
      continue;
    }

    // Priority 3: Legacy root-level
    if (key in schema) {
      (result as Record<string, unknown>)[key] = schema[key];
    }
  }

  return result;
}

/**
 * Check if a schema has any UX configuration.
 *
 * @param schema - The schema node to check
 * @returns true if schema has _ux object, _ux.* keys, or legacy UX properties
 */
export function hasUx(schema: Record<string, unknown> | undefined | null): boolean {
  if (!schema) return false;

  // Check for _ux object
  if (schema._ux) return true;

  // Check for _ux.* flat keys
  for (const key of Object.keys(schema)) {
    if (key.startsWith("_ux.")) return true;
  }

  // Check for legacy root-level UX properties
  for (const key of UX_KEYS) {
    if (key in schema) return true;
  }

  return false;
}
