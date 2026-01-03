/**
 * Schema utilities - workflow-agnostic helpers.
 *
 * Only contains utilities that don't access data fields by name
 * (except _addon which is a server-injected convention).
 */

import type { AddonData } from "./types";

// =============================================================================
// Utility Functions
// =============================================================================

/**
 * Format a schema key as a display label.
 * Converts snake_case to Title Case.
 */
export function formatLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Get addon data from an item's _addon field.
 * _addon is a server-injected convention for display hints (color, score, last_used).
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

// Re-export types
export type { AddonData } from "./types";
