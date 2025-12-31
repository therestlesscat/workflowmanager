/**
 * Shared utilities for parsing structured select schemas.
 * Used by both Cards and List variants.
 */

import type { StructuredIndex } from "@/lib/interaction-state";

export interface SelectableItem {
  indices: StructuredIndex;
  data: Record<string, unknown>;
  groupKey: string;
  groupLabel: string;
  parentKey?: string;
}

export interface SelectableGroup {
  key: string;
  label: string;
  description?: string;
  items: SelectableItem[];
}

export interface ParsedSchemaData {
  groups: SelectableGroup[];
  flatItems: SelectableItem[];
}

/**
 * Parse display_data according to schema to extract selectable items.
 * Handles two main cases:
 * 1. Root-level array: schema.type === "array" with items (flat selection)
 * 2. Root-level object: schema.type === "object" with properties containing arrays
 */
export function parseSchemaData(
  data: unknown,
  schema: Record<string, unknown>
): ParsedSchemaData {
  const groups: SelectableGroup[] = [];
  const flatItems: SelectableItem[] = [];

  if (!data) {
    return { groups, flatItems };
  }

  const schemaType = schema.type as string;

  // Case 1: Root-level array (flat selection like duration, tone, etc.)
  if (schemaType === "array" && Array.isArray(data)) {
    const isSelectable = schema.selectable !== false; // Default to true for arrays
    if (isSelectable) {
      const displayLabel = (schema.display_label as string) || "Items";

      const groupItems: SelectableItem[] = data.map((item, idx) => ({
        indices: [idx],
        data: item as Record<string, unknown>,
        groupKey: "_root",
        groupLabel: displayLabel,
      }));

      groups.push({
        key: "_root",
        label: displayLabel,
        description: schema.description as string | undefined,
        items: groupItems,
      });

      flatItems.push(...groupItems);
    }
    return { groups, flatItems };
  }

  // Case 2: Root-level object
  if (typeof data !== "object") {
    return { groups, flatItems };
  }

  const dataObj = data as Record<string, unknown>;
  const isRootSelectable = schema.selectable === true;
  const additionalProps = schema.additionalProperties as Record<string, unknown> | undefined;

  // Case 2a: Root-level selectable object with additionalProperties
  // Each key in the data object becomes a selectable item
  if (isRootSelectable && additionalProps && schemaType === "object") {
    const displayLabel = (schema.display_label as string) || "Items";

    const groupItems: SelectableItem[] = Object.entries(dataObj).map(([key, itemData]) => {
      const item = itemData as Record<string, unknown>;
      return {
        indices: [key], // Use key as index for objects
        data: item,
        groupKey: "_root",
        groupLabel: displayLabel,
      };
    });

    groups.push({
      key: "_root",
      label: displayLabel,
      description: schema.description as string | undefined,
      items: groupItems,
    });

    flatItems.push(...groupItems);
    return { groups, flatItems };
  }

  const schemaProps = (schema.properties || {}) as Record<string, unknown>;

  // Iterate through schema properties to find selectable groups
  for (const [key, propSchema] of Object.entries(schemaProps)) {
    const prop = propSchema as Record<string, unknown>;
    const propData = dataObj[key];

    if (!propData) continue;

    // Check if this is an array
    if (prop.type === "array" && prop.items) {
      const items = propData as unknown[];
      const itemsSchema = prop.items as Record<string, unknown>;
      const isSelectable = prop.selectable === true;
      const displayLabel = (prop.display_label as string) || key;

      // Case 3a: Array with selectable: true - each item is selectable
      if (isSelectable) {
        const groupItems: SelectableItem[] = items.map((item, idx) => ({
          indices: [key, idx],
          data: item as Record<string, unknown>,
          parentKey: key,
          groupKey: key,
          groupLabel: displayLabel,
        }));

        groups.push({
          key,
          label: displayLabel,
          description: prop.description as string | undefined,
          items: groupItems,
        });

        flatItems.push(...groupItems);
      }
    }
    // Check if this is an object with nested selectable arrays
    else if (prop.type === "object" && prop.properties) {
      const nestedProps = prop.properties as Record<string, unknown>;
      const nestedData = propData as Record<string, unknown>;

      for (const [nestedKey, nestedSchema] of Object.entries(nestedProps)) {
        const nested = nestedSchema as Record<string, unknown>;
        const nestedItems = nestedData[nestedKey];

        if (nested.type === "array" && nested.selectable === true && Array.isArray(nestedItems)) {
          const displayLabel =
            (nested.display_label as string) || `${key} / ${nestedKey}`;

          const groupItems: SelectableItem[] = nestedItems.map((item, idx) => ({
            indices: [key, nestedKey, idx],
            data: item as Record<string, unknown>,
            parentKey: `${key}.${nestedKey}`,
            groupKey: `${key}.${nestedKey}`,
            groupLabel: displayLabel,
          }));

          groups.push({
            key: `${key}.${nestedKey}`,
            label: displayLabel,
            description: nested.description as string | undefined,
            items: groupItems,
          });

          flatItems.push(...groupItems);
        }
      }
    }
  }

  return { groups, flatItems };
}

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
 */
export function getItemLabel(item: Record<string, unknown>): string {
  for (const field of ["label", "name", "title", "id", "value"]) {
    if (typeof item[field] === "string") {
      return item[field] as string;
    }
  }
  for (const value of Object.values(item)) {
    if (typeof value === "string" && value.length < 100) {
      return value;
    }
  }
  return "Item";
}

/**
 * Get a description from an item by checking common description fields.
 */
export function getItemDescription(item: Record<string, unknown>): string | undefined {
  for (const field of ["description", "summary", "details"]) {
    if (typeof item[field] === "string") {
      return item[field] as string;
    }
  }
  return undefined;
}

/**
 * Addon data embedded in items by the server.
 */
export interface AddonData {
  color?: string;      // Hex color for styling
  score?: number;      // Compatibility score (0-100)
  last_used?: string;  // ISO timestamp of last usage
}

/**
 * Get addon data from an item.
 */
export function getItemAddon(item: Record<string, unknown>): AddonData | undefined {
  const addon = item._addon as AddonData | undefined;
  return addon;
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
