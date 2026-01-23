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
import { getUx } from "./ux-utils";
import { TerminalRenderer } from "./renderers";
import { renderTemplate } from "@/lib/template-service";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";

// Import the type-specific renderers
import { ArraySchemaRenderer } from "./ArraySchemaRenderer";
import { ObjectSchemaRenderer } from "./ObjectSchemaRenderer";

// Import special renderers (handled before type routing)
import { ContentPanelSchemaRenderer } from "./ContentPanelSchemaRenderer";
import { TableSchemaRenderer } from "./TableSchemaRenderer";
import { MediaPanel } from "../media-generation/MediaPanel";

// Import layouts to trigger registration
import "./layouts";

// =============================================================================
// Types
// =============================================================================

import type { UxConfig } from "./types";

interface SchemaRendererProps {
  /** The data to render */
  data: unknown;
  /** The schema describing how to render */
  schema: SchemaProperty;
  /** Path to this data in the tree (for selection tracking) */
  path?: string[];
  /** Pre-extracted UX config (optional - will be extracted if not provided) */
  ux?: UxConfig;
}

// =============================================================================
// Component
// =============================================================================

export function SchemaRenderer({
  data,
  schema,
  path = [],
  ux: uxProp,
}: SchemaRendererProps) {
  const { state: workflowState } = useWorkflowStateContext();
  const templateState = (workflowState.state_mapped || {}) as Record<string, unknown>;

  // Extract UX config if not provided (supports _ux namespace, _ux.* flat, and legacy root)
  const ux = uxProp ?? getUx(schema as Record<string, unknown>);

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
  if (ux.render_as === "content-panel") {
    return (
      <ContentPanelSchemaRenderer
        data={data}
        schema={schema}
        path={path}
        ux={ux}
      />
    );
  }

  // media: Dedicated media generation panel with inputs and generation grid
  if (ux.render_as === "media") {
    return (
      <MediaPanel
        data={data}
        schema={schema}
        path={path}
        ux={ux}
      />
    );
  }

  // table: Coordinated table rendering with column discovery
  if (ux.render_as === "table") {
    return (
      <TableSchemaRenderer
        data={data}
        schema={schema}
        path={path}
        ux={ux}
      />
    );
  }

  // ==========================================================================
  // 3. Handle display_format (without render_as) - collapses content via template
  // ==========================================================================
  // This applies to ANY type (array, object, primitive) - the template collapses
  // the underlying content into a single rendered string.
  if (ux.display_format && !ux.render_as) {
    const formatted = renderTemplate(ux.display_format, data, templateState);
    return (
      <TerminalRenderer
        fieldKey={path.join(".") || "value"}
        value={formatted}
        path={path}
        data={data}
        schema={schema}
        ux={ux}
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
        ux={ux}
      />
    );
  }

  if (schema.type === "object") {
    return (
      <ObjectSchemaRenderer
        data={data}
        schema={schema}
        path={path}
        ux={ux}
      />
    );
  }

  // ==========================================================================
  // 5. Primitive - check display mode and use TerminalRenderer
  // ==========================================================================
  const displayMode = normalizeDisplay(ux.display);
  if (displayMode === "hidden") {
    return null;
  }

  return (
    <TerminalRenderer
      fieldKey={path.join(".") || "value"}
      value={data}
      path={path}
      data={data}
      schema={schema}
      ux={ux}
    />
  );
}
