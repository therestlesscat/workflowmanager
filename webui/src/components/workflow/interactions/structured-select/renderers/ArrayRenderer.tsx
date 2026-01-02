/**
 * Array renderer - handles arrays of items.
 *
 * This is a "wrapper" renderer, not a terminal renderer.
 * It orchestrates rendering of array items by delegating to:
 * - TerminalRenderer for primitive items
 * - UnifiedItemRenderer for object items (via callback to avoid circular import)
 */

import { cn } from "@/lib/utils";
import type { SchemaProperty, RenderAs, Nudge } from "../types";
import { TerminalRenderer } from "./TerminalRenderer";
import { ErrorRenderer } from "./ErrorRenderer";

interface ArrayRendererProps {
  /** Field key for error messages */
  fieldKey: string;
  /** The array value */
  value: unknown[];
  /** Field label */
  label?: string;
  /** Schema for array items */
  itemsSchema?: SchemaProperty;
  /** render_as for primitive items */
  renderAs?: RenderAs;
  /** nudges for primitive items */
  nudges?: Nudge[];
  /** Callback to render object items (avoids circular import with UnifiedItemRenderer) */
  renderObjectItem?: (item: Record<string, unknown>, schema: SchemaProperty, key: string | number) => React.ReactNode;
  /** Additional CSS classes */
  className?: string;
}

export function ArrayRenderer({
  fieldKey,
  value,
  label,
  itemsSchema,
  renderAs,
  nudges,
  renderObjectItem,
  className,
}: ArrayRendererProps) {
  if (!Array.isArray(value) || value.length === 0) {
    return null;
  }

  return (
    <div className={cn("text-sm", className)}>
      {label && (
        <div className="font-medium text-muted-foreground mb-1">{label}:</div>
      )}
      <div className="ml-4 space-y-1">
        {value.map((item, idx) => {
          // Primitive items - use TerminalRenderer
          if (typeof item !== "object" || item === null) {
            return (
              <TerminalRenderer
                key={idx}
                fieldKey={`${fieldKey}[${idx}]`}
                value={item}
                renderAs={renderAs}
                nudges={nudges}
              />
            );
          }

          // Object items - use callback if provided
          if (renderObjectItem && itemsSchema) {
            return renderObjectItem(item as Record<string, unknown>, itemsSchema, idx);
          }

          // Missing renderObjectItem or itemsSchema - show error
          return (
            <ErrorRenderer
              key={idx}
              fieldKey={`${fieldKey}[${idx}]`}
              renderAs={undefined}
              value={item}
            />
          );
        })}
      </div>
    </div>
  );
}
