/**
 * extractInnerData - Extracts iterable items from objects/arrays.
 *
 * This is the core data extraction logic that makes SchemaRenderer a pure router.
 * It handles:
 * - Arrays: each item becomes an InnerDataItem with items schema
 * - Objects: each property becomes an InnerDataItem with its property schema
 * - Computed fields: virtual fields from schema.computed
 * - Display filtering: respects display=true and strictMode rules
 * - Ordering: sorts by display_order
 */

import type { SchemaProperty } from "../types";
import type { InnerDataItem } from "../renderers/renderer-types";

// =============================================================================
// Helper: Check for displayable descendants
// =============================================================================

/**
 * Check if a schema has any descendant (including itself) with display=true.
 * Used in non-strict mode to decide whether to traverse into a field.
 */
function hasDisplayableDescendant(schema: SchemaProperty): boolean {
  if (schema.display === true) {
    return true;
  }

  if (schema.properties) {
    for (const propSchema of Object.values(schema.properties)) {
      if (hasDisplayableDescendant(propSchema)) {
        return true;
      }
    }
  }

  if (schema.additionalProperties && typeof schema.additionalProperties === "object") {
    if (hasDisplayableDescendant(schema.additionalProperties as SchemaProperty)) {
      return true;
    }
  }

  if (schema.items) {
    if (hasDisplayableDescendant(schema.items)) {
      return true;
    }
  }

  if (schema.computed) {
    for (const computedSchema of Object.values(schema.computed)) {
      if (computedSchema.display === true) {
        return true;
      }
    }
  }

  return false;
}

// =============================================================================
// Main Function
// =============================================================================

/**
 * Extract inner data items from an object or array.
 *
 * @param data - The data to extract from
 * @param schema - Schema describing the data structure
 * @param strictMode - If true, only fields with display=true are included
 * @returns Array of InnerDataItem for iteration
 */
export function extractInnerData(
  data: unknown,
  schema: SchemaProperty,
  strictMode: boolean
): InnerDataItem[] {
  // Handle arrays
  if (schema.type === "array" && Array.isArray(data)) {
    const itemsSchema = schema.items || { type: "object" as const };

    // In strict mode, check if items have displayable content
    if (strictMode && !hasDisplayableDescendant(itemsSchema)) {
      return [];
    }

    return data.map((item, idx) => ({
      key: idx,
      value: item,
      schema: itemsSchema,
      strictMode, // Arrays don't trigger new strict mode - that comes from display=true on fields
    }));
  }

  // Handle objects
  if (schema.type === "object" && typeof data === "object" && data !== null) {
    const dataObj = data as Record<string, unknown>;
    const properties = schema.properties || {};
    const additionalProps = schema.additionalProperties;
    const computed = schema.computed || {};
    const dataKeys = Object.keys(dataObj);

    const items: InnerDataItem[] = [];

    // Collect regular properties
    for (const key of dataKeys) {
      if (properties[key]) {
        const propSchema = properties[key];

        if (strictMode) {
          // Strict mode: require display=true
          if (propSchema.display === true) {
            items.push({
              key,
              value: dataObj[key],
              schema: propSchema,
              strictMode: true, // Stay in strict mode
            });
          }
        } else {
          // Non-strict mode: include if has display=true OR has displayable descendants
          if (propSchema.display === true || hasDisplayableDescendant(propSchema)) {
            items.push({
              key,
              value: dataObj[key],
              schema: propSchema,
              // Child enters strict mode if this field has display=true
              strictMode: propSchema.display === true,
            });
          }
        }
      } else if (additionalProps && typeof additionalProps === "object") {
        // Use additionalProperties schema for dynamic keys
        items.push({
          key,
          value: dataObj[key],
          schema: additionalProps as SchemaProperty,
          strictMode,
        });
      }
    }

    // Collect computed fields (virtual fields derived from data)
    for (const [key, computedSchema] of Object.entries(computed)) {
      // Computed fields must have display=true and display_format
      if (computedSchema.display === true && computedSchema.display_format) {
        items.push({
          key,
          value: dataObj, // Computed fields receive the whole object for template rendering
          schema: { ...computedSchema }, // Spread the whole schema
          strictMode: true,
        });
      }
    }

    // Sort by display_order
    items.sort((a, b) => {
      const orderA = a.schema.display_order ?? 999;
      const orderB = b.schema.display_order ?? 999;
      return orderA - orderB;
    });

    return items;
  }

  // Not an array or object - no inner data
  return [];
}

/**
 * Check if data has any extractable inner items.
 * Useful for determining if we should recurse or terminal-render.
 */
export function hasInnerData(
  data: unknown,
  schema: SchemaProperty,
  strictMode: boolean
): boolean {
  return extractInnerData(data, schema, strictMode).length > 0;
}
