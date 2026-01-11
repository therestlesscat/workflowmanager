/**
 * CardRenderer - Renders an object as a single styled card.
 *
 * This is NOT a container (no nested discovery). It simply renders
 * an object's fields within a card layout using SchemaRenderer.
 *
 * Role Types (reused from card-stack):
 * - card-title: displayed in card header
 * - card-subtitle: displayed below title in header
 * - display: true fields rendered in body (vertically stacked)
 *
 * Usage:
 * Set render_as: "card" on an object schema to display it as a card.
 */

import { useMemo } from "react";
import type { SchemaProperty } from "../types";
import { SchemaRenderer } from "../SchemaRenderer";
import { ErrorRenderer } from "./ErrorRenderer";

// =============================================================================
// Types
// =============================================================================

interface CardRendererProps {
  data: unknown;
  schema: SchemaProperty;
  path: string[];
  strictMode?: boolean;
}

/** Field with value and schema info */
interface FieldInfo {
  key: string;
  value: unknown;
  schema: SchemaProperty;
}

/** Fields extracted for card display */
interface CardFields {
  titles: FieldInfo[];
  subtitles: FieldInfo[];
  body: FieldInfo[];
}

// =============================================================================
// Field Discovery
// =============================================================================

/**
 * Extract field categories from object data based on role types.
 */
function discoverCardFields(
  data: Record<string, unknown>,
  schema: SchemaProperty
): CardFields {
  const result: CardFields = {
    titles: [],
    subtitles: [],
    body: [],
  };
  const properties = schema.properties || {};

  for (const [key, fieldSchema] of Object.entries(properties)) {
    const value = data[key];
    const fieldInfo: FieldInfo = { key, value, schema: fieldSchema };

    // Check role types
    switch (fieldSchema.render_as) {
      case "card-title":
        result.titles.push(fieldInfo);
        continue;
      case "card-subtitle":
        result.subtitles.push(fieldInfo);
        continue;
    }

    // Non-role fields with display: true go to body
    if (fieldSchema.display === true) {
      result.body.push(fieldInfo);
    }
  }

  return result;
}

/**
 * Normalize value to array for consistent iteration.
 */
function toArray(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  if (value === undefined || value === null) return [];
  return [value];
}

/**
 * Create schema for rendering a single value (strips role type).
 */
function singleValueSchema(parentSchema: SchemaProperty): SchemaProperty {
  return {
    ...parentSchema,
    display: true,
    render_as: undefined,
    items: undefined,
  };
}

// =============================================================================
// Component
// =============================================================================

export function CardRenderer({
  data,
  schema,
  path,
  strictMode = false,
}: CardRendererProps) {
  const isObject = typeof data === "object" && data !== null && !Array.isArray(data);

  if (!isObject) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "card"}
        renderAs="text"
        value="card requires object data"
      />
    );
  }

  const fields = useMemo(
    () => discoverCardFields(data as Record<string, unknown>, schema),
    [data, schema]
  );

  const hasTitles = fields.titles.some((f) => toArray(f.value).length > 0);
  const resolvedTitle = hasTitles ? null : schema.display_label;

  return (
    <div className="rounded-lg border-2 bg-card/80 border-border overflow-hidden">
      {/* Card Header */}
      {(hasTitles || resolvedTitle || fields.subtitles.length > 0) && (
        <div className="px-5 py-4 border-b border-border bg-muted/30">
          {/* Titles */}
          {hasTitles ? (
            <div className="flex items-center gap-2 flex-wrap">
              {fields.titles.map((field) =>
                toArray(field.value).map((val, i) => (
                  <h4
                    key={`${field.key}-${i}`}
                    className="text-base font-semibold leading-snug"
                  >
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </h4>
                ))
              )}
            </div>
          ) : resolvedTitle ? (
            <h4 className="text-base font-semibold leading-snug">{resolvedTitle}</h4>
          ) : null}

          {/* Subtitles */}
          {fields.subtitles.length > 0 && (
            <div className="mt-1 space-y-0.5">
              {fields.subtitles.map((field) =>
                toArray(field.value).map((val, i) => (
                  <p
                    key={`${field.key}-${i}`}
                    className="text-sm text-muted-foreground leading-relaxed"
                  >
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </p>
                ))
              )}
            </div>
          )}
        </div>
      )}

      {/* Card Body */}
      {fields.body.length > 0 && (
        <div className="px-5 py-4 space-y-4">
          {fields.body.map((field) => {
            const label = field.schema.display_label ?? field.key;
            return (
              <div key={field.key}>
                <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1.5">
                  {label}
                </div>
                <div className="text-sm text-foreground/90 leading-relaxed">
                  <SchemaRenderer
                    data={field.value}
                    schema={{ ...field.schema, display_label: undefined }}
                    path={[...path, field.key]}
                    strictMode={strictMode}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Empty state */}
      {fields.body.length === 0 && !hasTitles && !resolvedTitle && (
        <div className="px-5 py-8 text-center text-muted-foreground">
          No content to display
        </div>
      )}
    </div>
  );
}
