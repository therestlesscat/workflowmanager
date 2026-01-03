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

    // Create a schema copy WITHOUT selectable to prevent infinite recursion
    // The child SchemaRenderer renders the actual content (array/object/primitive)
    const innerSchema = { ...schema, selectable: undefined };

    return (
      <SelectableItem path={path} data={data} schema={schema}>
        <SchemaRenderer
          data={data}
          schema={innerSchema}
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
    const additionalProps = schema.additionalProperties;
    const dataKeys = Object.keys(dataObj);

    // Build list of fields to render by merging properties and additionalProperties
    // For each key in data: use properties[key] if exists, otherwise use additionalProperties
    const fieldsToRender: Array<{ key: string; fieldSchema: SchemaProperty }> = [];

    for (const key of dataKeys) {
      if (properties[key]) {
        // Explicit property schema
        if (properties[key].display === true) {
          fieldsToRender.push({ key, fieldSchema: properties[key] });
        }
      } else if (additionalProps && typeof additionalProps === "object") {
        // Use additionalProperties schema for dynamic keys
        fieldsToRender.push({ key, fieldSchema: additionalProps as SchemaProperty });
      }
    }

    if (fieldsToRender.length > 0) {
      return (
        <ObjectContainer className={className}>
          {fieldsToRender.map(({ key, fieldSchema }) => (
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

    // No renderable fields - fall through to primitive/error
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
