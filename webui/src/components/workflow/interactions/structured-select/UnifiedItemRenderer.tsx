/**
 * UnifiedItemRenderer - Unified rendering for schema-driven items.
 *
 * Replaces the old 3-tier rendering (DisplayComponents → displayFormat → SchemaFields)
 * with a single, schema-first approach using render_as and nudges.
 *
 * Features:
 * - Collects fields from properties + computed
 * - Sorts by display_order
 * - Routes to terminal renderers based on render_as
 * - Handles nested objects/arrays via recursion
 * - Same visual output for selectable and non-selectable items
 * - NO FALLBACKS - missing render_as shows ErrorRenderer
 */

import { cn } from "@/lib/utils";
import type { SchemaProperty, DisplayableField } from "./types";
import { collectDisplayableFields } from "./schema-utils";
import { TerminalRenderer, ArrayRenderer, ErrorRenderer } from "./renderers";

interface UnifiedItemRendererProps {
  /** The data to render */
  data: Record<string, unknown>;
  /** The schema describing how to render */
  schema: SchemaProperty;
  /** Whether this item is selectable (for future UI toggle, currently unused) */
  selectable?: boolean;
  /** Additional CSS classes */
  className?: string;
}

/**
 * Render an item according to its schema.
 * NO FALLBACKS - if render_as is missing, shows error.
 */
export function UnifiedItemRenderer({
  data,
  schema,
  selectable: _selectable,
  className,
}: UnifiedItemRendererProps) {
  // Collect all displayable fields (properties + computed)
  const fields = collectDisplayableFields(schema, data);

  // If no fields to display, return null
  if (fields.length === 0) {
    return null;
  }

  return (
    <div className={cn("space-y-1", className)}>
      {fields.map((field) => (
        <FieldRenderer key={field.key} field={field} />
      ))}
    </div>
  );
}

interface FieldRendererProps {
  field: DisplayableField;
}

/**
 * Render a single field, handling nested structures.
 * Routes to appropriate renderer based on field type.
 */
function FieldRenderer({ field }: FieldRendererProps) {
  const { key, label, value, type, render_as, nudges, schema, highlight, highlightColor } = field;

  // Handle nested objects - recurse with UnifiedItemRenderer
  if (type === "object" && typeof value === "object" && value !== null && schema) {
    return (
      <div className="text-sm">
        <span
          className={cn(
            "font-medium",
            highlight ? (highlightColor ? undefined : "text-cyan-400") : "text-muted-foreground"
          )}
          style={highlight && highlightColor ? { color: highlightColor } : undefined}
        >
          {label}:
        </span>
        <div className="ml-4">
          <UnifiedItemRenderer
            data={value as Record<string, unknown>}
            schema={schema}
          />
        </div>
      </div>
    );
  }

  // Handle arrays - use ArrayRenderer
  if (type === "array" && Array.isArray(value)) {
    // If no items schema, show error
    if (!schema?.items) {
      return (
        <ErrorRenderer
          fieldKey={key}
          renderAs={undefined}
          value={value}
        />
      );
    }

    return (
      <div className="text-sm">
        <span
          className={cn(
            "font-medium",
            highlight ? (highlightColor ? undefined : "text-cyan-400") : "text-muted-foreground"
          )}
          style={highlight && highlightColor ? { color: highlightColor } : undefined}
        >
          {label}:
        </span>
        <ArrayRenderer
          fieldKey={key}
          value={value}
          itemsSchema={schema.items}
          renderAs={render_as}
          nudges={nudges}
          renderObjectItem={(item, itemSchema, idx) => (
            <UnifiedItemRenderer
              key={idx}
              data={item}
              schema={itemSchema}
            />
          )}
          className="ml-4"
        />
      </div>
    );
  }

  // Terminal field - use TerminalRenderer
  // Note: TerminalRenderer will show ErrorRenderer if render_as is missing
  return (
    <div className={highlight ? "flex items-start gap-1" : undefined}>
      {highlight && (
        <span
          className="text-sm"
          style={highlightColor ? { color: highlightColor } : { color: "rgb(34, 211, 238)" }}
        >
          ►
        </span>
      )}
      <TerminalRenderer
        fieldKey={key}
        value={value}
        label={label}
        renderAs={render_as}
        nudges={nudges}
      />
    </div>
  );
}
