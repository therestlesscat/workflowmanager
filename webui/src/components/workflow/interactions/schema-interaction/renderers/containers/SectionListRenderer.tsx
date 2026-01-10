/**
 * SectionListRenderer - Renders data as collapsible sections (accordion style).
 *
 * Section Discovery:
 * - Scans items.properties for role types: section-title, section-badge, section-summary
 * - Role fields can be arrays (multiple titles, badges, summaries)
 * - Collects highlight=true fields for prominent display below title
 * - Collects other display=true fields as metadata
 * - Properties with render_as: "card-stack" become the expandable content
 *
 * Layout:
 * - Each section has a collapsible header showing title(s), badge(s), summary(ies)
 * - Highlight fields shown prominently below title
 * - Meta fields shown as compact key-value pairs
 * - Expanded content renders the nested card-stack
 */

import { useState, useMemo } from "react";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import type { SchemaProperty } from "../../types";
import { SchemaRenderer } from "../../SchemaRenderer";
import { ErrorRenderer } from "../ErrorRenderer";

// =============================================================================
// Types
// =============================================================================

interface SectionListRendererProps {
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

/** Fields extracted for section display - role fields are arrays */
interface SectionFields {
  titles: FieldInfo[];
  badges: FieldInfo[];
  summaries: FieldInfo[];
  highlights: FieldInfo[];
  meta: FieldInfo[];
  content: FieldInfo[];
}

// =============================================================================
// Field Discovery
// =============================================================================

/**
 * Extract all field categories from section item.
 * Role fields (title, badge, summary) are collected as arrays since
 * multiple fields can have the same role.
 */
function discoverSectionFields(
  itemData: Record<string, unknown>,
  itemSchema: SchemaProperty
): SectionFields {
  const result: SectionFields = {
    titles: [],
    badges: [],
    summaries: [],
    highlights: [],
    meta: [],
    content: [],
  };
  const properties = itemSchema.properties || {};

  for (const [key, schema] of Object.entries(properties)) {
    const value = itemData[key];
    const fieldInfo: FieldInfo = { key, value, schema };

    // Check role types first
    switch (schema.render_as) {
      case "section-title":
        result.titles.push(fieldInfo);
        continue;
      case "section-badge":
        result.badges.push(fieldInfo);
        continue;
      case "section-summary":
        result.summaries.push(fieldInfo);
        continue;
      case "card-stack":
        result.content.push(fieldInfo);
        continue;
    }

    // For non-role fields, check display and highlight
    if (schema.display !== true) continue;

    if (schema.highlight === true) {
      result.highlights.push(fieldInfo);
    } else {
      result.meta.push(fieldInfo);
    }
  }

  return result;
}

// Section highlight colors - amber theme (distinct from card's teal)
const SECTION_HIGHLIGHT_COLOR = "rgb(217, 119, 6)"; // amber-600
const SECTION_HIGHLIGHT_BG = "rgba(217, 119, 6, 0.1)"; // amber with 10% opacity

/**
 * Normalize value to array for consistent iteration.
 */
function toArray(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  if (value === undefined || value === null) return [];
  return [value];
}

/**
 * Create schema for rendering a single value from an array item.
 * Spreads parent schema and overrides only what's needed for single value rendering.
 */
function singleValueSchema(parentSchema: SchemaProperty): SchemaProperty {
  return {
    ...parentSchema,
    // Force display true for rendering
    display: true,
    // Clear render_as since role is consumed by container
    render_as: undefined,
    // Clear items since we're rendering a single value, not array
    items: undefined,
  };
}

// =============================================================================
// Section Component
// =============================================================================

interface SectionProps {
  itemData: Record<string, unknown>;
  itemSchema: SchemaProperty;
  path: string[];
  index: number;
  strictMode: boolean;
  defaultExpanded?: boolean;
}

function Section({
  itemData,
  itemSchema,
  path,
  index,
  strictMode,
  defaultExpanded = false,
}: SectionProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  const fields = useMemo(
    () => discoverSectionFields(itemData, itemSchema),
    [itemData, itemSchema]
  );

  // Check if we have any title content
  const hasTitles = fields.titles.some((f) => {
    const vals = toArray(f.value);
    return vals.length > 0;
  });

  return (
    <div className="border-2 border-border rounded-lg overflow-hidden bg-card/50 shadow-sm border-l-4 border-l-primary/40">
      {/* Section Header - Clickable */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-start gap-3 p-4 text-left hover:bg-muted/30 transition-colors"
      >
        {/* Toggle Icon */}
        <ChevronRight
          className={cn(
            "h-5 w-5 shrink-0 text-muted-foreground mt-0.5 transition-transform duration-200",
            isExpanded && "rotate-90"
          )}
        />

        {/* Section Info */}
        <div className="flex-1 min-w-0">
          {/* Title Row */}
          <div className="flex items-center gap-2 flex-wrap">
            {/* Titles */}
            {hasTitles ? (
              fields.titles.map((field) =>
                toArray(field.value).map((val, i) => (
                  <span key={`${field.key}-${i}`} className="text-base font-semibold">
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </span>
                ))
              )
            ) : (
              <span className="text-base font-semibold">Section {index + 1}</span>
            )}

            {/* Badges */}
            {fields.badges.map((field) =>
              toArray(field.value).map((val, i) => (
                <span
                  key={`${field.key}-${i}`}
                  className="text-xs font-medium px-2 py-0.5 rounded-full bg-primary/10 text-primary uppercase tracking-wide"
                >
                  <SchemaRenderer
                    data={val}
                    schema={singleValueSchema(field.schema)}
                    path={[...path, field.key, String(i)]}
                  />
                </span>
              ))
            )}
          </div>

          {/* Highlight fields - prominent display below title with subtle background */}
          {fields.highlights.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-2">
              {fields.highlights.map((field) =>
                toArray(field.value).map((val, i) => (
                  <span
                    key={`${field.key}-${i}`}
                    className="text-sm font-medium px-2 py-0.5 rounded-md border-l-2"
                    style={{
                      color: SECTION_HIGHLIGHT_COLOR,
                      backgroundColor: SECTION_HIGHLIGHT_BG,
                      borderLeftColor: SECTION_HIGHLIGHT_COLOR,
                    }}
                  >
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </span>
                ))
              )}
            </div>
          )}

          {/* Summaries */}
          {fields.summaries.length > 0 && (
            <div className="mt-2 space-y-1">
              {fields.summaries.map((field) =>
                toArray(field.value).map((val, i) => (
                  <p
                    key={`${field.key}-${i}`}
                    className="text-sm text-muted-foreground line-clamp-2"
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

          {/* Meta fields - compact key-value pairs */}
          {fields.meta.length > 0 && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-muted-foreground">
              {fields.meta.map((field) => {
                const label = field.schema.display_label ?? field.key;
                return (
                  <span key={field.key}>
                    <span className="opacity-70">{label}:</span>{" "}
                    <span>
                      <SchemaRenderer
                        data={field.value}
                        schema={{ ...field.schema, display_label: undefined }}
                        path={[...path, field.key]}
                      />
                    </span>
                  </span>
                );
              })}
            </div>
          )}
        </div>
      </button>

      {/* Section Content - Expandable */}
      <div
        className={cn(
          "overflow-hidden transition-all duration-200",
          isExpanded ? "max-h-none" : "max-h-0"
        )}
      >
        {isExpanded && fields.content.length > 0 && (
          <div className="px-4 pb-4 pt-0">
            <div className="border-t border-border pt-4">
              {fields.content.map((field) => (
                <SchemaRenderer
                  key={field.key}
                  data={field.value}
                  schema={field.schema}
                  path={[...path, field.key]}
                  strictMode={strictMode}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// =============================================================================
// Main Component
// =============================================================================

export function SectionListRenderer({
  data,
  schema,
  path,
  strictMode = false,
}: SectionListRendererProps) {
  // Must be an array
  if (!Array.isArray(data)) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "section-list"}
        renderAs="text"
        value="section-list requires array data"
      />
    );
  }

  const itemSchema = schema.items || { type: "object" as const };

  // Simple flex container - parent handles scrolling
  return (
    <div className="flex flex-col gap-3">
      {data.map((item, idx) => {
        if (typeof item !== "object" || item === null) {
          return null;
        }

        return (
          <Section
            key={idx}
            itemData={item as Record<string, unknown>}
            itemSchema={itemSchema}
            path={[...path, String(idx)]}
            index={idx}
            strictMode={strictMode}
            defaultExpanded={false}
          />
        );
      })}

      {data.length === 0 && (
        <div className="text-center text-muted-foreground py-4">
          No sections
        </div>
      )}
    </div>
  );
}
