/**
 * SchemaRenderer - Recursive entry point for schema-driven rendering.
 *
 * Logic per architecture doc:
 * 1. Check selectable FIRST → wrap in SelectableItem
 * 2. Check display_format → collapse via template → TerminalRenderer
 * 3. Route by type → ArrayContainer, ObjectContainer
 * 4. Fall through to TerminalRenderer for primitives
 *
 * Two-mode traversal:
 * - Before first display=true: traverse without requiring display (non-strict mode)
 * - After first display=true: ALL children must have display=true (strict mode)
 */

import type { SchemaProperty } from "./types";
import { isContainerType, isRoleType } from "./types";
import { SelectableItem } from "./SelectableItem";
import { ArrayContainer } from "./ArrayContainer";
import { ObjectContainer } from "./ObjectContainer";
import { TerminalRenderer, ErrorRenderer, CardRenderer } from "./renderers";
import { ContainerRenderer } from "./renderers/containers";
import { renderTemplate } from "@/lib/template-service";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";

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
  /**
   * Strict mode - when true, fields must have display=true to render.
   * Becomes true after the first display=true node is rendered.
   */
  strictMode?: boolean;
}

// =============================================================================
// Helper: Check for displayable descendants
// =============================================================================

/**
 * Check if a schema has any descendant (including itself) with display=true.
 * Used at root level to determine if there's anything to render.
 * Also used in non-strict mode to decide whether to traverse into a field.
 */
function hasDisplayableDescendant(schema: SchemaProperty): boolean {
  // This node has display=true
  if (schema.display === true) {
    return true;
  }

  // Check properties (for objects)
  if (schema.properties) {
    for (const propSchema of Object.values(schema.properties)) {
      if (hasDisplayableDescendant(propSchema)) {
        return true;
      }
    }
  }

  // Check additionalProperties (for objects with dynamic keys)
  if (schema.additionalProperties && typeof schema.additionalProperties === "object") {
    if (hasDisplayableDescendant(schema.additionalProperties as SchemaProperty)) {
      return true;
    }
  }

  // Check items (for arrays)
  if (schema.items) {
    if (hasDisplayableDescendant(schema.items)) {
      return true;
    }
  }

  // Check computed fields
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
  strictMode = false,
}: SchemaRendererProps) {
  const { state: workflowState } = useWorkflowStateContext();
  // Templates expect state.selected_core_aesthetic, use state_mapped for template access
  const templateState = (workflowState.state_mapped || {}) as Record<string, unknown>;
  const schemaType = schema.type;
  const isRoot = path.length === 0;

  // ==========================================================================
  // Root level check: any displayable content?
  // ==========================================================================
  if (isRoot && !hasDisplayableDescendant(schema)) {
    return (
      <div className="text-muted-foreground text-sm py-4 text-center">
        No displayable content
      </div>
    );
  }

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
    const innerSchema = { ...schema, selectable: undefined };

    return (
      <SelectableItem path={path} data={data} schema={schema}>
        <SchemaRenderer
          data={data}
          schema={innerSchema}
          path={path}
          className={className}
          strictMode={strictMode}
        />
      </SelectableItem>
    );
  }

  // ==========================================================================
  // 2. Check display_format - collapse via template
  // ==========================================================================
  if (schema.display_format) {
    const formatted = renderTemplate(
      schema.display_format,
      data,
      templateState
    );
    return (
      <TerminalRenderer
        fieldKey={path.join(".") || "value"}
        value={formatted}
        label={schema.display_label}
        renderAs={schema.render_as || "text"}
        nudges={schema.nudges}
        className={className}
      />
    );
  }

  // ==========================================================================
  // 3. Check render_as for container types (table, grid, list)
  // ==========================================================================
  if (isContainerType(schema.render_as)) {
    return (
      <ContainerRenderer
        type={schema.render_as}
        data={data}
        schema={schema}
        path={path}
        strictMode={strictMode}
      />
    );
  }

  // ==========================================================================
  // 3b. Check render_as for layout types (card)
  // ==========================================================================
  if (schema.render_as === "card") {
    return (
      <CardRenderer
        data={data}
        schema={schema}
        path={path}
        strictMode={strictMode}
      />
    );
  }

  // Role types (column, row, cell) should be consumed by parent container
  // If we encounter them here, warn and skip
  if (isRoleType(schema.render_as)) {
    console.warn(
      `Role type "${schema.render_as}" found at path "${path.join(".")}" outside container context`
    );
    // Don't render - role types are metadata for parent containers
    return null;
  }

  // ==========================================================================
  // 4. Route by data type - Array
  // ==========================================================================
  if (schemaType === "array" && Array.isArray(data)) {
    const itemsSchema = schema.items || { type: "object" as const };

    // In strict mode, check if items have displayable content
    // In non-strict mode, always iterate (we're looking for display=true descendants)
    if (strictMode && !hasDisplayableDescendant(itemsSchema)) {
      return null;
    }

    return (
      <ArrayContainer label={schema.display_label} className={className}>
        {data.map((item, idx) => (
          <SchemaRenderer
            key={idx}
            data={item}
            schema={itemsSchema}
            path={[...path, String(idx)]}
            strictMode={strictMode}
          />
        ))}
      </ArrayContainer>
    );
  }

  // ==========================================================================
  // 4. Route by data type - Object
  // ==========================================================================
  if (schemaType === "object" && typeof data === "object" && data !== null) {
    const dataObj = data as Record<string, unknown>;
    const properties = schema.properties || {};
    const additionalProps = schema.additionalProperties;
    const computed = schema.computed || {};
    const dataKeys = Object.keys(dataObj);

    // Build list of fields to render (properties + computed)
    const fieldsToRender: Array<{
      key: string;
      fieldSchema: SchemaProperty;
      isComputed: boolean;
    }> = [];

    // Collect regular properties
    for (const key of dataKeys) {
      if (properties[key]) {
        const propSchema = properties[key];

        if (strictMode) {
          // Strict mode: require display=true
          if (propSchema.display === true) {
            fieldsToRender.push({ key, fieldSchema: propSchema, isComputed: false });
          }
        } else {
          // Non-strict mode: include if has display=true OR has displayable descendants
          if (propSchema.display === true || hasDisplayableDescendant(propSchema)) {
            fieldsToRender.push({ key, fieldSchema: propSchema, isComputed: false });
          }
        }
      } else if (additionalProps && typeof additionalProps === "object") {
        // Use additionalProperties schema for dynamic keys
        fieldsToRender.push({ key, fieldSchema: additionalProps as SchemaProperty, isComputed: false });
      }
    }

    // Collect computed fields (virtual fields derived from data)
    for (const [key, computedSchema] of Object.entries(computed)) {
      // Computed fields must have display=true and display_format
      if (computedSchema.display === true && computedSchema.display_format) {
        // Convert ComputedField to SchemaProperty shape for consistency
        fieldsToRender.push({
          key,
          fieldSchema: {
            display: computedSchema.display,
            display_label: computedSchema.display_label,
            display_order: computedSchema.display_order,
            display_format: computedSchema.display_format,
            render_as: computedSchema.render_as,
            nudges: computedSchema.nudges,
          },
          isComputed: true,
        });
      }
    }

    // Sort all fields by display_order
    fieldsToRender.sort((a, b) => {
      const orderA = a.fieldSchema.display_order ?? 999;
      const orderB = b.fieldSchema.display_order ?? 999;
      return orderA - orderB;
    });

    if (fieldsToRender.length > 0) {
      return (
        <ObjectContainer className={className}>
          {fieldsToRender.map(({ key, fieldSchema, isComputed }) => {
            // Computed fields: render using display_format template
            if (isComputed && fieldSchema.display_format) {
              const computedValue = renderTemplate(
                fieldSchema.display_format,
                dataObj,
                templateState
              );
              return (
                <TerminalRenderer
                  key={key}
                  fieldKey={path.join(".") ? `${path.join(".")}.${key}` : key}
                  value={computedValue}
                  label={fieldSchema.display_label}
                  renderAs={fieldSchema.render_as || "text"}
                  nudges={fieldSchema.nudges}
                />
              );
            }

            // Regular fields: recurse with SchemaRenderer
            // Determine if this field triggers strict mode
            const childStrictMode = strictMode || fieldSchema.display === true;

            return (
              <SchemaRenderer
                key={key}
                data={dataObj[key]}
                schema={fieldSchema}
                path={[...path, key]}
                strictMode={childStrictMode}
              />
            );
          })}
        </ObjectContainer>
      );
    }

    // No renderable fields - return null in non-root
    if (!isRoot) {
      return null;
    }
  }

  // ==========================================================================
  // 5. Primitive - TerminalRenderer handles everything else
  // ==========================================================================

  // In strict mode, only render if this node has display=true
  // (This handles the case where we reached a primitive without display=true in strict mode)
  if (strictMode && schema.display !== true) {
    return null;
  }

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
