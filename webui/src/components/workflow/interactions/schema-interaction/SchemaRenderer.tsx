/**
 * SchemaRenderer - Recursive entry point for schema-driven rendering.
 *
 * Architecture (R4):
 * 1. Handle null/undefined
 * 2. Handle selectable → wrap in SelectableItem
 * 3. Handle display_format (without render_as) → collapse via template
 * 4. Role types → warn and skip (should be consumed by parent)
 * 5. Get renderer from registry
 * 6. Extract inner data
 * 7. If renderer → renderWithSlots
 * 8. If innerData → iterate (fallback)
 * 9. Default → TerminalRenderer
 *
 * Two-mode traversal:
 * - Before first display=true: traverse without requiring display (non-strict mode)
 * - After first display=true: ALL children must have display=true (strict mode)
 */

import type { SchemaProperty } from "./types";
import { isRoleType } from "./types";
import { SelectableItem } from "./SelectableItem";
import { TerminalRenderer, ErrorRenderer } from "./renderers";
import { renderTemplate } from "@/lib/template-service";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";
import { extractInnerData } from "./helpers/extractInnerData";
import { getRenderer } from "./helpers/getRenderer";
import type { Renderer, InnerDataItem } from "./renderers/renderer-types";

// Import layouts to trigger registration
import "./renderers/layouts";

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
  /** Index in parent array (for numbered items) */
  index?: number;
  /**
   * Renderer to use for this node (passed from parent).
   * When provided, overrides the lookup via getRenderer(schema).
   * This allows parent containers to delegate item rendering to specific renderers
   * (e.g., SectionListRenderer passes Field: SectionRenderer to its items).
   */
  renderer?: Renderer;
}

// =============================================================================
// Helper: Check for displayable descendants
// =============================================================================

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
// Helper: Check for nested selectables
// =============================================================================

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
// Helper: Render with slots
// =============================================================================

/**
 * Prepare schema for child rendering.
 * - Strips role types (section-title, card-title, etc.) since they've been "consumed" by slot matching
 * - This allows the actual value to render instead of returning null for role types
 */
function prepareChildSchema(schema: SchemaProperty): SchemaProperty {
  if (isRoleType(schema.render_as)) {
    return { ...schema, render_as: undefined };
  }
  return schema;
}

function renderWithSlots(
  renderer: Renderer,
  schema: SchemaProperty,
  innerData: InnerDataItem[],
  path: string[],
  index?: number
) {
  const { slotConfigs, Render, Field } = renderer;
  const usedKeys = new Set<string | number>();

  return (
    <Render schema={schema} index={index}>
      {slotConfigs?.map((slotConfig, slotIdx) => {
        // Filter to matching items not yet used
        const filtered = innerData.filter(
          (d) => !usedKeys.has(d.key) && slotConfig.match(d.schema)
        );

        // Mark as used
        filtered.forEach((d) => usedKeys.add(d.key));

        if (filtered.length === 0) return null;

        return (
          <slotConfig.Slot key={slotIdx} data-slot={slotConfig.name}>
            {filtered.map((item) => (
              <SchemaRenderer
                key={item.key}
                data={item.value}
                schema={prepareChildSchema(item.schema)}
                path={[...path, String(item.key)]}
                strictMode={item.strictMode}
                index={typeof item.key === "number" ? item.key : undefined}
                renderer={Field}
              />
            ))}
          </slotConfig.Slot>
        );
      }) ?? (
        // No slots - render flat, pass Field to children
        innerData.map((item) => (
          <SchemaRenderer
            key={item.key}
            data={item.value}
            schema={prepareChildSchema(item.schema)}
            path={[...path, String(item.key)]}
            strictMode={item.strictMode}
            index={typeof item.key === "number" ? item.key : undefined}
            renderer={Field}
          />
        ))
      )}
    </Render>
  );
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
  index,
  renderer: rendererProp,
}: SchemaRendererProps) {
  const { state: workflowState } = useWorkflowStateContext();
  const templateState = (workflowState.state_mapped || {}) as Record<string, unknown>;
  const isRoot = path.length === 0;

  // ==========================================================================
  // 1. Handle null/undefined
  // ==========================================================================
  if (data == null) {
    return null;
  }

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
  // 2. Check selectable FIRST - wrap in SelectableItem
  // ==========================================================================
  if (schema.selectable === true) {
    if (hasNestedSelectable(schema.items || schema)) {
      return (
        <ErrorRenderer
          fieldKey={path.join(".") || "root"}
          renderAs="nested_selectable"
          value={data}
        />
      );
    }

    const innerSchema = { ...schema, selectable: undefined };

    return (
      <SelectableItem path={path} data={data} schema={schema}>
        <SchemaRenderer
          data={data}
          schema={innerSchema}
          path={path}
          className={className}
          strictMode={strictMode}
          index={index}
          renderer={rendererProp}
        />
      </SelectableItem>
    );
  }

  // ==========================================================================
  // 3. Check display_format (without render_as) - collapse via template
  // ==========================================================================
  if (schema.display_format && !schema.render_as) {
    const formatted = renderTemplate(schema.display_format, data, templateState);
    return (
      <TerminalRenderer
        fieldKey={path.join(".") || "value"}
        value={formatted}
        label={schema.display_label}
        renderAs="text"
        nudges={schema.nudges}
        className={className}
      />
    );
  }

  // ==========================================================================
  // 4. Role types should be consumed by parent - warn and skip
  // ==========================================================================
  if (isRoleType(schema.render_as)) {
    console.warn(
      `Role type "${schema.render_as}" found at path "${path.join(".")}" outside container context`
    );
    return null;
  }

  // ==========================================================================
  // 5. Get renderer and extract inner data
  // ==========================================================================
  // Use renderer prop if provided (from parent's Field), otherwise lookup by schema
  const renderer = rendererProp ?? getRenderer(schema);
  const innerData = extractInnerData(data, schema, strictMode);

  // ==========================================================================
  // 6. If renderer - use renderWithSlots
  // ==========================================================================
  if (renderer) {
    return renderWithSlots(renderer, schema, innerData, path, index);
  }

  // ==========================================================================
  // 7. If has inner data - iterate (fallback, should not normally happen)
  // ==========================================================================
  if (innerData.length > 0) {
    return (
      <>
        {innerData.map((item) => (
          <SchemaRenderer
            key={item.key}
            data={item.value}
            schema={item.schema}
            path={[...path, String(item.key)]}
            strictMode={item.strictMode}
            index={typeof item.key === "number" ? item.key : undefined}
          />
        ))}
      </>
    );
  }

  // ==========================================================================
  // 8. Default - TerminalRenderer for primitives
  // ==========================================================================
  // In strict mode, only render if this node has display=true
  if (strictMode && schema.display !== true) {
    return null;
  }

  return (
    <TerminalRenderer
      fieldKey={path.join(".") || "value"}
      value={data}
      label={schema.display_label}
      renderAs={schema.render_as || "text"}
      nudges={schema.nudges}
      className={className}
    />
  );
}
