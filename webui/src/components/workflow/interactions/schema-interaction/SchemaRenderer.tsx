/**
 * SchemaRenderer - Recursive entry point for schema-driven rendering.
 *
 * Correct logic per architecture doc:
 * 1. Check selectable FIRST → wrap in SelectableItem
 * 2. Route by type → ArrayContainer, ObjectContainer
 * 3. Fall through to TerminalRenderer for primitives and edge cases
 *
 * No separate SelectableArray or DisplayArray - all handled here.
 */

import type { SchemaProperty } from "./types";
import { SelectableItem } from "./SelectableItem";
import { ArrayContainer } from "./ArrayContainer";
import { ObjectContainer } from "./ObjectContainer";
import { TerminalRenderer, ErrorRenderer } from "./renderers";

// =============================================================================
// Types
// =============================================================================

interface SchemaRendererProps {
  /** The data to render */
  data: unknown;
  /** The schema describing how to render */
  schema: SchemaProperty;
  /** Path to this data in the tree (for selection tracking) */
  path?: string[];
  /** Additional CSS classes */
  className?: string;
}

// =============================================================================
// Helper: Check for nested selectables
// =============================================================================

/**
 * Check if a schema has any nested selectable.
 * Used to show error when nested selectables are detected.
 */
function hasNestedSelectable(schema: SchemaProperty): boolean {
  if (schema.type === "array" && schema.selectable === true) {
    return true;
  }

  if (schema.type === "object" && schema.properties) {
    for (const propSchema of Object.values(schema.properties)) {
      if (hasNestedSelectable(propSchema)) {
        return true;
      }
    }
  }

  if (schema.type === "array" && schema.items) {
    return hasNestedSelectable(schema.items);
  }

  return false;
}

// =============================================================================
// Component
// =============================================================================

export function SchemaRenderer({
  data,
  schema,
  path = [],
  className,
}: SchemaRendererProps) {
  const schemaType = schema.type;

  // DEBUG: Track SchemaRenderer routing
  console.log("[SchemaRenderer] Routing", {
    path: path.join(".") || "root",
    schemaType,
    selectable: schema.selectable,
    dataType: Array.isArray(data) ? "array" : typeof data,
  });

  // ==========================================================================
  // 1. Check selectable FIRST - wrap in SelectableItem
  // ==========================================================================
  if (schema.selectable === true) {
    // Check for nested selectables (error)
    if (hasNestedSelectable(schema.items || schema)) {
      return (
        <ErrorRenderer
          fieldKey={path.join(".") || "root"}
          renderAs="nested_selectable"
          value={data}
        />
      );
    }

    return (
      <SelectableItem path={path} data={data} schema={schema}>
        <SchemaRenderer
          data={data}
          schema={schema}
          path={path}
          className={className}
        />
      </SelectableItem>
    );
  }

  // ==========================================================================
  // 2. Route by type - Array (only if data IS an array)
  // ==========================================================================
  if (schemaType === "array" && Array.isArray(data)) {
    const itemsSchema = schema.items || { type: "object" as const };

    return (
      <ArrayContainer label={schema.display_label} className={className}>
        {data.map((item, idx) => (
          <SchemaRenderer
            key={idx}
            data={item}
            schema={itemsSchema}
            path={[...path, String(idx)]}
          />
        ))}
      </ArrayContainer>
    );
  }

  // ==========================================================================
  // 2. Route by type - Object (only if data IS an object, not null)
  // ==========================================================================
  if (schemaType === "object" && typeof data === "object" && data !== null) {
    const dataObj = data as Record<string, unknown>;
    const properties = schema.properties || {};

    // Get displayable fields (display: true only)
    const displayableFields = Object.entries(properties).filter(
      ([, propSchema]) => propSchema.display === true
    );

    return (
      <ObjectContainer className={className}>
        {displayableFields.map(([key, fieldSchema]) => (
          <SchemaRenderer
            key={key}
            data={dataObj[key]}
            schema={fieldSchema}
            path={[...path, key]}
          />
        ))}
      </ObjectContainer>
    );
  }

  // ==========================================================================
  // 3. Primitive - TerminalRenderer handles everything else
  // ==========================================================================
  const effectiveRenderAs = schema.render_as || "text";

  return (
    <TerminalRenderer
      fieldKey={path.join(".") || "value"}
      value={data}
      label={schema.display_label}
      renderAs={effectiveRenderAs}
      nudges={schema.nudges}
      className={className}
    />
  );
}
