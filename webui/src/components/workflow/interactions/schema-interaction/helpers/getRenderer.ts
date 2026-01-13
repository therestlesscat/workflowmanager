/**
 * getRenderer - Returns the appropriate Renderer for a schema.
 *
 * Renderer resolution:
 * 1. Explicit render_as with registered renderer → use that renderer
 * 2. No render_as but type: "array" → DefaultArrayRenderer
 * 3. No render_as but type: "object" → DefaultObjectRenderer
 * 4. Otherwise → null (terminal render)
 */

import type { SchemaProperty } from "../types";
import type { Renderer } from "../renderers/renderer-types";

// Renderer registry - populated by renderers via registerRenderer()
const rendererRegistry: Record<string, Renderer> = {};

/**
 * Register a renderer for a container type.
 * Called by renderer modules on load.
 */
export function registerRenderer(key: string, renderer: Renderer): void {
  rendererRegistry[key] = renderer;
}

/**
 * Check if a render_as value has a registered renderer.
 */
export function isRegisteredRenderer(renderAs: string | undefined): boolean {
  return renderAs !== undefined && renderAs in rendererRegistry;
}

/**
 * Check if schema has an EXPLICIT container renderer (not just type-based default).
 * Used to determine if wrapper pattern should apply.
 */
export function hasExplicitRenderer(schema: SchemaProperty): boolean {
  return schema.render_as !== undefined && isRegisteredRenderer(schema.render_as);
}

/**
 * Get the renderer key for a schema.
 * Returns the key to look up in the registry, or null if terminal.
 */
export function getRendererKey(schema: SchemaProperty): string | null {
  // Explicit render_as with registered renderer takes precedence
  if (schema.render_as && isRegisteredRenderer(schema.render_as)) {
    return schema.render_as;
  }

  // Implicit array/object containers
  if (schema.type === "array") {
    return "array";
  }
  if (schema.type === "object") {
    return "object";
  }

  // Terminal - no renderer
  return null;
}

/**
 * Get the Renderer for a schema.
 * Returns null if the schema should be terminal-rendered.
 */
export function getRenderer(schema: SchemaProperty): Renderer | null {
  const key = getRendererKey(schema);
  if (!key) {
    return null;
  }
  return rendererRegistry[key] || null;
}

/**
 * Check if a schema should use a Renderer (vs terminal rendering).
 */
export function hasRenderer(schema: SchemaProperty): boolean {
  return getRendererKey(schema) !== null;
}
