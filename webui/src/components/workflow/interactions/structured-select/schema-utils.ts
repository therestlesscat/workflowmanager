/**
 * Schema parsing utilities for structured select.
 * Port of TUI's schema parsing from SchemaRenderMixin.
 *
 * Key TUI functions ported:
 * - _display_schema_data (mixins.py:425-560)
 * - _has_nested_selectable (mixins.py:562-575)
 * - _display_nested_selectable (mixins.py:577-615)
 */

import type { StructuredIndex } from "@/lib/interaction-state";
import type { SchemaProperty, AddonData, DisplayComponent } from "./types";

// =============================================================================
// Interfaces
// =============================================================================

export interface SelectableItem {
  indices: StructuredIndex;
  data: Record<string, unknown>;
  schema: SchemaProperty;
  groupKey: string;
  groupLabel: string;
  parentData?: Record<string, unknown>;
  parentSchema?: SchemaProperty;
  /** Jinja2 template for rendering this item */
  displayFormat?: string;
  /** Structured display components for rich rendering (takes precedence when present) */
  displayComponents?: DisplayComponent[];
}

export interface SelectableGroup {
  key: string;
  label: string;
  description?: string;
  schema: SchemaProperty;
  parentData?: Record<string, unknown>;
  parentSchema?: SchemaProperty;
  items: SelectableItem[];
  highlight?: boolean;
  highlightColor?: string;
}

export interface ParsedSchemaData {
  groups: SelectableGroup[];
  flatItems: SelectableItem[];
}

// =============================================================================
// Main Parsing Function
// =============================================================================

/**
 * Parse display_data according to schema to extract selectable items.
 * Port of TUI's _display_schema_data (mixins.py:425-560).
 *
 * Handles:
 * 1. Root-level array with selectable items
 * 2. Root-level object with selectable additionalProperties
 * 3. Object properties containing selectable arrays
 * 4. Nested structures where parent arrays contain objects with selectable child arrays
 */
export function parseSchemaData(
  data: unknown,
  schema: SchemaProperty
): ParsedSchemaData {
  const groups: SelectableGroup[] = [];
  const flatItems: SelectableItem[] = [];

  if (!data) {
    return { groups, flatItems };
  }

  const schemaType = schema.type;

  // Case 1: Root-level array
  if (schemaType === "array" && Array.isArray(data)) {
    const isSelectable = schema.selectable !== false; // Default true for root arrays
    const itemsSchema = schema.items || {};

    if (isSelectable) {
      const displayLabel = schema.display_label || "Items";

      const groupItems: SelectableItem[] = data.map((item, idx) => ({
        indices: [idx],
        // Wrap primitive items (string/number/boolean) as {value: item}
        // so getItemLabel and rendering work correctly
        data: (typeof item === "object" && item !== null)
          ? item as Record<string, unknown>
          : { value: item },
        schema: itemsSchema,
        groupKey: "_root",
        groupLabel: displayLabel,
        // Check array-level first, then items-level (matches TUI behavior)
        displayFormat: schema.display_format || itemsSchema.display_format,
        displayComponents: schema.display_components || itemsSchema.display_components,
      }));

      groups.push({
        key: "_root",
        label: displayLabel,
        description: schema.description,
        schema: itemsSchema,
        items: groupItems,
        highlight: schema.highlight,
        highlightColor: schema.highlight_color,
      });

      flatItems.push(...groupItems);
    }
    return { groups, flatItems };
  }

  // Case 2+: Root-level object
  if (schemaType !== "object" || typeof data !== "object") {
    return { groups, flatItems };
  }

  const dataObj = data as Record<string, unknown>;

  // Case 2a: Root object with selectable additionalProperties
  if (schema.selectable === true && schema.additionalProperties) {
    const itemSchema = schema.additionalProperties;
    const displayLabel = schema.display_label || "Items";

    const groupItems: SelectableItem[] = Object.entries(dataObj).map(
      ([key, itemData]) => ({
        indices: key,  // TUI uses just the key string for dict entries
        data: itemData as Record<string, unknown>,
        schema: itemSchema,
        groupKey: "_root",
        groupLabel: displayLabel,
        // Check object-level first, then additionalProperties-level (matches TUI behavior)
        displayFormat: schema.display_format || itemSchema.display_format,
        displayComponents: schema.display_components || itemSchema.display_components,
      })
    );

    groups.push({
      key: "_root",
      label: displayLabel,
      description: schema.description,
      schema: itemSchema,
      items: groupItems,
    });

    flatItems.push(...groupItems);
    return { groups, flatItems };
  }

  // Case 2b: Object with properties - iterate to find selectable arrays
  const schemaProps = schema.properties || {};

  for (const [key, propSchema] of Object.entries(schemaProps)) {
    const propData = dataObj[key];
    if (!propData) continue;

    if (propSchema.type === "array" && propSchema.items) {
      const items = propData as unknown[];
      const itemsSchema = propSchema.items;
      const isSelectable = propSchema.selectable === true;
      const displayLabel = propSchema.display_label || formatLabel(key);
      const hasNested = hasNestedSelectable(itemsSchema);

      if (isSelectable && !hasNested) {
        // Case 3a: Direct selectable array
        const groupItems: SelectableItem[] = items.map((item, idx) => ({
          indices: [key, idx],
          // Wrap primitive items as {value: item}
          data: (typeof item === "object" && item !== null)
            ? item as Record<string, unknown>
            : { value: item },
          schema: itemsSchema,
          groupKey: key,
          groupLabel: displayLabel,
          // Check array-level first, then items-level (matches TUI behavior)
          displayFormat: propSchema.display_format || itemsSchema.display_format,
          displayComponents: propSchema.display_components || itemsSchema.display_components,
        }));

        groups.push({
          key,
          label: displayLabel,
          description: propSchema.description,
          schema: itemsSchema,
          items: groupItems,
          highlight: propSchema.highlight,
          highlightColor: propSchema.highlight_color,
        });

        flatItems.push(...groupItems);
      } else if (hasNested) {
        // Case 3b: Array with nested selectable arrays
        // Each parent item becomes a group
        items.forEach((parentItem, parentIdx) => {
          const parentObj = parentItem as Record<string, unknown>;
          const parentItemSchema = propSchema.items!;  // Schema for parent object

          const childResults = parseNestedSelectable(
            parentObj,
            parentItemSchema,
            [key, parentIdx],
            flatItems.length + 1
          );

          if (childResults.items.length > 0) {
            const parentLabel = getItemLabel(parentObj);
            const parentDescription = getItemDescription(parentObj);
            const groupKey = `${key}[${parentIdx}]`;

            groups.push({
              key: groupKey,
              label: parentLabel,
              description: parentDescription,
              schema: parentItemSchema,
              parentData: parentObj,
              parentSchema: parentItemSchema,
              items: childResults.items,
              highlight: propSchema.highlight,
              highlightColor: propSchema.highlight_color,
            });

            flatItems.push(...childResults.items);
          }
        });
      }
    } else if (propSchema.type === "object" && propSchema.properties) {
      // Case 3c: Nested object with selectable arrays
      const nestedData = propData as Record<string, unknown>;
      const nestedProps = propSchema.properties;

      for (const [nestedKey, nestedSchema] of Object.entries(nestedProps)) {
        if (nestedSchema.type === "array" && nestedSchema.selectable === true) {
          const nestedItems = nestedData[nestedKey];
          if (!Array.isArray(nestedItems)) continue;

          const nestedItemsSchema = nestedSchema.items || {};
          const displayLabel = nestedSchema.display_label || `${formatLabel(key)} / ${formatLabel(nestedKey)}`;

          const groupItems: SelectableItem[] = nestedItems.map((item, idx) => ({
            indices: [key, nestedKey, idx],
            // Wrap primitive items as {value: item}
            data: (typeof item === "object" && item !== null)
              ? item as Record<string, unknown>
              : { value: item },
            schema: nestedItemsSchema,
            groupKey: `${key}.${nestedKey}`,
            groupLabel: displayLabel,
            // Check array-level first, then items-level (matches TUI behavior)
            displayFormat: nestedSchema.display_format || nestedItemsSchema.display_format,
            displayComponents: nestedSchema.display_components || nestedItemsSchema.display_components,
          }));

          groups.push({
            key: `${key}.${nestedKey}`,
            label: displayLabel,
            description: nestedSchema.description,
            schema: nestedItemsSchema,
            items: groupItems,
            highlight: nestedSchema.highlight,
            highlightColor: nestedSchema.highlight_color,
          });

          flatItems.push(...groupItems);
        }
      }
    }
  }

  return { groups, flatItems };
}

// =============================================================================
// Nested Selectable Detection
// =============================================================================

/**
 * Check if schema has any nested selectable arrays.
 * Port of TUI's _has_nested_selectable (mixins.py:562-575).
 */
export function hasNestedSelectable(schema: SchemaProperty): boolean {
  if (schema.type !== "object") {
    return false;
  }

  const properties = schema.properties || {};

  for (const propSchema of Object.values(properties)) {
    if (propSchema.type === "array") {
      if (propSchema.selectable === true) {
        return true;
      }
      // Recursively check array items
      if (propSchema.items && hasNestedSelectable(propSchema.items)) {
        return true;
      }
    }
  }

  return false;
}

// =============================================================================
// Nested Selectable Parsing
// =============================================================================

interface NestedSelectableResult {
  items: SelectableItem[];
}

/**
 * Parse nested selectable arrays from a parent object.
 * Port of TUI's _display_nested_selectable (mixins.py:577-615).
 */
function parseNestedSelectable(
  parentData: Record<string, unknown>,
  parentSchema: SchemaProperty,
  parentIndices: (string | number)[],
  _startNumber: number
): NestedSelectableResult {
  const items: SelectableItem[] = [];

  if (parentSchema.type !== "object" || !parentSchema.properties) {
    return { items };
  }

  const properties = parentSchema.properties;

  for (const [key, propSchema] of Object.entries(properties)) {
    if (propSchema.type !== "array") continue;

    const arrayData = parentData[key];
    if (!Array.isArray(arrayData)) continue;

    const itemsSchema = propSchema.items || {};
    const isSelectable = propSchema.selectable === true;
    const displayLabel = propSchema.display_label || formatLabel(key);

    if (isSelectable) {
      arrayData.forEach((childItem, childIdx) => {
        items.push({
          indices: [...parentIndices, childIdx],
          // Wrap primitive items as {value: item}
          data: (typeof childItem === "object" && childItem !== null)
            ? childItem as Record<string, unknown>
            : { value: childItem },
          schema: itemsSchema,
          groupKey: `${parentIndices.join(".")}.${key}`,
          groupLabel: displayLabel,
          parentData,
          parentSchema,
          // Check array-level first, then items-level (matches TUI behavior)
          displayFormat: propSchema.display_format || itemsSchema.display_format,
          displayComponents: propSchema.display_components || itemsSchema.display_components,
        });
      });
    }
  }

  return { items };
}

// =============================================================================
// Utility Functions
// =============================================================================

/**
 * Check if two structured indices are equal.
 */
export function indicesEqual(a: StructuredIndex, b: StructuredIndex): boolean {
  const arrA = Array.isArray(a) ? a : [a];
  const arrB = Array.isArray(b) ? b : [b];
  if (arrA.length !== arrB.length) return false;
  return arrA.every((v, i) => v === arrB[i]);
}

/**
 * Get a display label from an item by checking common label fields.
 * Matches TUI's label extraction behavior.
 */
export function getItemLabel(item: Record<string, unknown>): string {
  // Check common label fields in order of preference
  for (const field of ["label", "name", "title", "aesthetic_title", "id", "value"]) {
    if (typeof item[field] === "string" && item[field]) {
      return item[field] as string;
    }
  }
  // Fallback: use first short string value
  for (const value of Object.values(item)) {
    if (typeof value === "string" && value.length > 0 && value.length < 100) {
      return value;
    }
  }
  return "Item";
}

/**
 * Get a description from an item by checking common description fields.
 */
export function getItemDescription(
  item: Record<string, unknown>
): string | undefined {
  for (const field of [
    "description",
    "aesthetic_description",
    "visual_description",
    "summary",
    "details",
  ]) {
    if (typeof item[field] === "string" && item[field]) {
      return item[field] as string;
    }
  }
  return undefined;
}

/**
 * Format a schema key as a display label.
 */
export function formatLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Get addon data from an item's _addon field.
 */
export function getItemAddon(
  item: Record<string, unknown>
): AddonData | undefined {
  return item._addon as AddonData | undefined;
}

/**
 * Format a timestamp as "X ago" string.
 */
export function formatTimeAgo(timestamp: string): string {
  try {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMinutes = Math.floor(diffSeconds / 60);
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);
    const diffMonths = Math.floor(diffDays / 30);

    if (diffMonths > 0) return `${diffMonths}mo ago`;
    if (diffDays > 0) return `${diffDays}d ago`;
    if (diffHours > 0) return `${diffHours}h ago`;
    if (diffMinutes > 0) return `${diffMinutes}m ago`;
    return "just now";
  } catch {
    return "unknown";
  }
}

// Re-export AddonData for backwards compatibility
export type { AddonData } from "./types";
