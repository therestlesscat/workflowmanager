/**
 * SectionListRenderer - Renders data as collapsible sections (accordion style).
 *
 * Supports both arrays and objects.
 *
 * Section Discovery:
 * - For arrays: each item becomes a section, fields discovered from items.properties
 * - For objects: scans properties for render_as: "card-stack" to find sections
 *   - Properties with display: false and nested properties are passthrough (recursed)
 *   - Follows same discovery pattern as TableRenderer
 *
 * Title Resolution:
 * - First checks for fields with render_as: "section-title"
 * - Falls back to schema's display_label if no title field found
 * - Falls back to property key or "Section N" if neither available
 *
 * Role Types:
 * - section-title: displayed as section header title
 * - section-badge: displayed as badge next to title
 * - section-summary: displayed as summary text below title
 * - card-stack: becomes the expandable content
 *
 * Layout:
 * - Each section has a collapsible header showing title(s), badge(s), summary(ies)
 * - Highlight fields (highlight: true) shown prominently below title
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

/** Section discovered from object properties */
interface DiscoveredSection {
  /** Property key path (e.g., ["prompts", "midjourney"]) */
  keyPath: string[];
  /** Section title from display_label or key */
  title: string;
  /** The data for this section */
  data: unknown;
  /** The schema for this section */
  schema: SchemaProperty;
}

/** Result of section discovery for objects */
interface SectionDiscoveryResult {
  sections: DiscoveredSection[];
  /** Header fields (section-title, section-summary, etc.) at the top level */
  headerFields: SectionFields;
  error?: string;
}

// =============================================================================
// Section Discovery for Objects
// =============================================================================

/**
 * Discover sections by scanning object properties for render_as: "card-stack".
 * Also extracts header metadata fields (section-title, section-summary, etc.)
 * Follows same pattern as TableRenderer's discoverColumns.
 *
 * Rules:
 * - render_as: "card-stack" → valid section content
 * - render_as: "section-title/section-summary/section-badge" → header metadata
 * - display: true with highlight → header highlight field
 * - display: true without valid role → header meta field
 * - No render_as, no display, but has properties → passthrough, recurse
 *
 * @param data - The object data to scan
 * @param properties - The properties schema to scan
 * @param parentPath - Path from root to current level
 */
function discoverSections(
  data: Record<string, unknown>,
  properties: Record<string, SchemaProperty>,
  parentPath: string[] = []
): SectionDiscoveryResult {
  const sections: DiscoveredSection[] = [];
  const headerFields: SectionFields = {
    titles: [],
    badges: [],
    summaries: [],
    highlights: [],
    meta: [],
    content: [],
  };

  for (const [key, schema] of Object.entries(properties)) {
    const currentPath = [...parentPath, key];
    const value = data[key];
    const fieldInfo: FieldInfo = { key, value, schema };

    if (schema.render_as === "card-stack") {
      // Found a section
      sections.push({
        keyPath: currentPath,
        title: schema.display_label || key,
        data: value,
        schema,
      });
    } else if (schema.render_as === "section-title") {
      // Header title field
      headerFields.titles.push(fieldInfo);
    } else if (schema.render_as === "section-badge") {
      // Header badge field
      headerFields.badges.push(fieldInfo);
    } else if (schema.render_as === "section-summary") {
      // Header summary field
      headerFields.summaries.push(fieldInfo);
    } else if (schema.display === true) {
      // Display field - categorize by highlight
      if (schema.highlight === true) {
        headerFields.highlights.push(fieldInfo);
      } else {
        headerFields.meta.push(fieldInfo);
      }
    } else if (schema.properties && typeof value === "object" && value !== null) {
      // No render_as, no display - passthrough, recurse into children
      const result = discoverSections(
        value as Record<string, unknown>,
        schema.properties,
        currentPath
      );
      if (result.error) {
        return result;
      }
      sections.push(...result.sections);
      // Merge header fields from nested discovery
      headerFields.titles.push(...result.headerFields.titles);
      headerFields.badges.push(...result.headerFields.badges);
      headerFields.summaries.push(...result.headerFields.summaries);
      headerFields.highlights.push(...result.headerFields.highlights);
      headerFields.meta.push(...result.headerFields.meta);
    }
    // If no properties and not a section, skip
  }

  return { sections, headerFields };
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
  /** Title from schema's display_label (used as fallback) */
  schemaTitle?: string;
  /** If true, this section was discovered from object mode - render whole data as card-stack */
  isObjectSection?: boolean;
}

function Section({
  itemData,
  itemSchema,
  path,
  index,
  strictMode,
  defaultExpanded = false,
  schemaTitle,
  isObjectSection = false,
}: SectionProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  // For object sections, the whole section IS the card-stack - don't discover header fields
  // For array sections, discover title/badge/summary/meta/content fields from item properties
  const fields = useMemo(
    () => isObjectSection
      ? { titles: [], badges: [], summaries: [], highlights: [], meta: [], content: [] }
      : discoverSectionFields(itemData, itemSchema),
    [itemData, itemSchema, isObjectSection]
  );

  // Check if we have any title content from data fields
  const hasTitles = fields.titles.some((f) => {
    const vals = toArray(f.value);
    return vals.length > 0;
  });

  // Resolve title: data fields > schema display_label > fallback
  const resolvedTitle = hasTitles
    ? null // Will render from fields.titles
    : schemaTitle || itemSchema.display_label || `Section ${index + 1}`;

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
              <span className="text-base font-semibold">{resolvedTitle}</span>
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
        {isExpanded && isObjectSection && (
          /* Object section: render whole data as card-stack */
          <div className="px-4 pb-4 pt-0">
            <div className="border-t border-border pt-4">
              <SchemaRenderer
                data={itemData}
                schema={itemSchema}
                path={path}
                strictMode={strictMode}
              />
            </div>
          </div>
        )}
        {isExpanded && !isObjectSection && fields.content.length > 0 && (
          /* Array section: render nested card-stack fields */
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
  const isArray = Array.isArray(data);
  const isObject = typeof data === "object" && data !== null && !isArray;

  // Discover sections for object mode
  const objectDiscovery = useMemo(() => {
    if (!isObject) return null;
    const properties = schema.properties || {};
    return discoverSections(data as Record<string, unknown>, properties);
  }, [isObject, data, schema.properties]);

  // Validate data type
  if (!isArray && !isObject) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "section-list"}
        renderAs="text"
        value="section-list requires array or object data"
      />
    );
  }

  // Check for discovery errors (object mode only)
  if (objectDiscovery?.error) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "section-list"}
        renderAs="text"
        value={objectDiscovery.error}
      />
    );
  }

  // Render array mode
  if (isArray) {
    const itemSchema = schema.items || { type: "object" as const };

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

  // Render object mode
  const sections = objectDiscovery?.sections || [];
  const headerFields = objectDiscovery?.headerFields || {
    titles: [],
    badges: [],
    summaries: [],
    highlights: [],
    meta: [],
    content: [],
  };

  // Check if we have any header content
  const hasHeader =
    headerFields.titles.length > 0 ||
    headerFields.badges.length > 0 ||
    headerFields.summaries.length > 0 ||
    headerFields.highlights.length > 0 ||
    headerFields.meta.length > 0;

  return (
    <div className="flex flex-col gap-3">
      {/* Header metadata for object mode */}
      {hasHeader && (
        <div className="mb-2">
          {/* Title Row */}
          {(headerFields.titles.length > 0 || headerFields.badges.length > 0) && (
            <div className="flex items-center gap-2 flex-wrap mb-2">
              {/* Titles */}
              {headerFields.titles.map((field) =>
                toArray(field.value).map((val, i) => (
                  <span key={`${field.key}-${i}`} className="text-lg font-semibold">
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </span>
                ))
              )}

              {/* Badges */}
              {headerFields.badges.map((field) =>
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
          )}

          {/* Highlight fields */}
          {headerFields.highlights.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-2">
              {headerFields.highlights.map((field) =>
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
          {headerFields.summaries.length > 0 && (
            <div className="space-y-1 mb-2">
              {headerFields.summaries.map((field) =>
                toArray(field.value).map((val, i) => (
                  <p
                    key={`${field.key}-${i}`}
                    className="text-sm text-muted-foreground"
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

          {/* Meta fields */}
          {headerFields.meta.length > 0 && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
              {headerFields.meta.map((field) => {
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
      )}

      {/* Sections */}
      {sections.map((section, idx) => {
        const sectionData = section.data;
        if (typeof sectionData !== "object" || sectionData === null) {
          return null;
        }

        return (
          <Section
            key={section.keyPath.join(".")}
            itemData={sectionData as Record<string, unknown>}
            itemSchema={section.schema}
            path={[...path, ...section.keyPath]}
            index={idx}
            strictMode={strictMode}
            defaultExpanded={false}
            schemaTitle={section.title}
            isObjectSection={true}
          />
        );
      })}

      {sections.length === 0 && !hasHeader && (
        <div className="text-center text-muted-foreground py-4">
          No sections found. Ensure properties have render_as: &quot;card-stack&quot;.
        </div>
      )}
    </div>
  );
}
