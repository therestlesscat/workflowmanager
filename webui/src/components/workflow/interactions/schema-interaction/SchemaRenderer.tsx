/**
 * SchemaRenderer - Pure type-based router.
 *
 * Routes to:
 * - Special renderers (before type routing):
 *   - ContentPanelSchemaRenderer for render_as: "content-panel"
 *   - TableSchemaRenderer for render_as: "table"
 * - Type-based routing:
 *   - ArraySchemaRenderer for arrays
 *   - ObjectSchemaRenderer for objects
 *   - TerminalRenderer for primitives
 *
 * This is the new simplified architecture (R5) that:
 * - Has no strictMode
 * - Has no innerData extraction (delegated to Array/ObjectSchemaRenderer)
 * - Has no Field pattern
 * - Uses explicit display modes: visible, hidden, passthrough
 *
 * Special Renderer Convention:
 * - Some render_as values need direct data/schema access for coordinated rendering
 * - These are handled specially at this level BEFORE type routing
 * - Currently: content-panel, table
 */

import type { SchemaProperty } from "./types";
import { normalizeDisplay } from "./types";
import { TerminalRenderer } from "./renderers";
import { renderTemplate } from "@/lib/template-service";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";

// Import the type-specific renderers
import { ArraySchemaRenderer } from "./ArraySchemaRenderer";
import { ObjectSchemaRenderer } from "./ObjectSchemaRenderer";

// Import special renderers (handled before type routing)
import { ContentPanelSchemaRenderer } from "./ContentPanelSchemaRenderer";
import { TableSchemaRenderer } from "./TableSchemaRenderer";

// Import layouts to trigger registration
import "./layouts";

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
}

// =============================================================================
// Component
// =============================================================================

export function SchemaRenderer({
  data,
  schema,
  path = [],
}: SchemaRendererProps) {
  const { state: workflowState } = useWorkflowStateContext();
  const templateState = (workflowState.state_mapped || {}) as Record<string, unknown>;

  // ==========================================================================
  // 1. Handle null/undefined data
  // ==========================================================================
  if (data == null) {
    return null;
  }

  // ==========================================================================
  // 2. Special renderers (before type routing)
  // ==========================================================================
  // Some render_as values need direct data/schema access for coordinated rendering.
  // These are handled specially BEFORE type routing.

  // content-panel: Header from display_label, body via SchemaRenderer
  if (schema.render_as === "content-panel") {
    return (
      <ContentPanelSchemaRenderer
        data={data}
        schema={schema}
        path={path}
      />
    );
  }

  // table: Coordinated table rendering with column discovery
  if (schema.render_as === "table") {
    return (
      <TableSchemaRenderer
        data={data}
        schema={schema}
        path={path}
      />
    );
  }

  // ==========================================================================
  // 3. Handle display_format (without render_as) - collapses content via template
  // ==========================================================================
  // This applies to ANY type (array, object, primitive) - the template collapses
  // the underlying content into a single rendered string.
  if (schema.display_format && !schema.render_as) {
    const formatted = renderTemplate(schema.display_format, data, templateState);
    return (
      <TerminalRenderer
        fieldKey={path.join(".") || "value"}
        value={formatted}
        label={schema.display_label}
        renderAs="text"
        nudges={schema.nudges}
        path={path}
        data={data}
        schema={schema}
      />
    );
  }

  // ==========================================================================
  // 4. Route by schema type
  // ==========================================================================
  if (schema.type === "array") {
    return (
      <ArraySchemaRenderer
        data={data}
        schema={schema}
        path={path}
      />
    );
  }

  if (schema.type === "object") {
    return (
      <ObjectSchemaRenderer
        data={data}
        schema={schema}
        path={path}
      />
    );
  }

  // ==========================================================================
  // 5. Primitive - check display mode and use TerminalRenderer
  // ==========================================================================
  const displayMode = normalizeDisplay(schema.display);
  if (displayMode === "hidden") {
    return null;
  }

  return (
    <TerminalRenderer
      fieldKey={path.join(".") || "value"}
      value={data}
      label={schema.display_label}
      renderAs={schema.render_as || "text"}
      nudges={schema.nudges}
      path={path}
      data={data}
      schema={schema}
    />
  );
}
