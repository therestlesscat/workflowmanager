/**
 * CardStackRenderer - Renders data as a vertical stack of cards.
 *
 * Supports both arrays and objects.
 *
 * Card Discovery:
 * - For arrays: each item becomes a card, fields discovered from items.properties
 * - For objects: scans properties for render_as: "card-content" to find cards
 *   - Properties with display: false and nested properties are passthrough (recursed)
 *   - Follows same discovery pattern as TableRenderer/SectionListRenderer
 *
 * Title Resolution:
 * - First checks for fields with render_as: "card-title"
 * - Falls back to schema's display_label if no title field found
 * - Falls back to property key or "Card N" if neither available
 *
 * Role Types:
 * - card-title: displayed as card header title
 * - card-subtitle: displayed below title
 * - card-content: the card's main content (uses display_label as title, data as body)
 *
 * Selection:
 * - If schema.items.selectable=true, cards are clickable for selection
 * - Selection indicator appears in top-right corner
 *
 * Smart Layout:
 * - Short fields (< 60 chars) arranged in responsive grid
 * - Long fields span full width
 * - Prevents wasted space while maintaining readability
 */

import { useMemo } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import type { SchemaProperty } from "../../types";
import { ErrorRenderer } from "../ErrorRenderer";
import { SchemaRenderer } from "../../SchemaRenderer";
import { useSelectionOptional } from "../../SelectionContext";
import { useInteraction } from "@/lib/interaction-context";

// =============================================================================
// Types
// =============================================================================

interface CardStackRendererProps {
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
  highlights: FieldInfo[];
  body: FieldInfo[];
}

/** Card discovered from object properties */
interface DiscoveredCard {
  /** Property key path (e.g., ["prompt_a"]) */
  keyPath: string[];
  /** Card title from display_label or key */
  title: string;
  /** The data for this card */
  data: unknown;
  /** The schema for this card */
  schema: SchemaProperty;
}

/** Result of card discovery for objects */
interface CardDiscoveryResult {
  cards: DiscoveredCard[];
  /** Header fields (card-title, card-subtitle, display fields) at the top level */
  headerFields: CardFields;
  error?: string;
}

// Threshold for considering a field value "short" vs "long"
const SHORT_VALUE_THRESHOLD = 60;

// =============================================================================
// Card Discovery for Objects
// =============================================================================

/**
 * Discover cards by scanning object properties for render_as: "card-content".
 * Also extracts header metadata fields (card-title, card-subtitle, display fields).
 * Follows same pattern as TableRenderer's discoverColumns.
 *
 * Rules:
 * - render_as: "card-content" → valid card content
 * - render_as: "card-title/card-subtitle" → header metadata
 * - display: true with highlight → header highlight field
 * - display: true without highlight → header body field
 * - No render_as, no display, but has properties → passthrough, recurse
 *
 * @param data - The object data to scan
 * @param properties - The properties schema to scan
 * @param parentPath - Path from root to current level
 */
function discoverCards(
  data: Record<string, unknown>,
  properties: Record<string, SchemaProperty>,
  parentPath: string[] = []
): CardDiscoveryResult {
  const cards: DiscoveredCard[] = [];
  const headerFields: CardFields = {
    titles: [],
    subtitles: [],
    highlights: [],
    body: [],
  };

  for (const [key, schema] of Object.entries(properties)) {
    const currentPath = [...parentPath, key];
    const value = data[key];
    const fieldInfo: FieldInfo = { key, value, schema };

    if (schema.render_as === "card-content") {
      // Found a card
      cards.push({
        keyPath: currentPath,
        title: schema.display_label || key,
        data: value,
        schema,
      });
    } else if (schema.render_as === "card-title") {
      // Header title field
      headerFields.titles.push(fieldInfo);
    } else if (schema.render_as === "card-subtitle") {
      // Header subtitle field
      headerFields.subtitles.push(fieldInfo);
    } else if (schema.display === true) {
      // Display field - categorize by highlight
      if (schema.highlight === true) {
        headerFields.highlights.push(fieldInfo);
      } else {
        headerFields.body.push(fieldInfo);
      }
    } else if (schema.properties && typeof value === "object" && value !== null) {
      // No render_as, no display - passthrough, recurse into children
      const result = discoverCards(
        value as Record<string, unknown>,
        schema.properties,
        currentPath
      );
      if (result.error) {
        return result;
      }
      cards.push(...result.cards);
      // Merge header fields from nested discovery
      headerFields.titles.push(...result.headerFields.titles);
      headerFields.subtitles.push(...result.headerFields.subtitles);
      headerFields.highlights.push(...result.headerFields.highlights);
      headerFields.body.push(...result.headerFields.body);
    }
    // If no properties and not a card, skip
  }

  return { cards, headerFields };
}

// =============================================================================
// Field Discovery
// =============================================================================

/**
 * Extract all field categories from card item.
 * Role fields (title, subtitle) are collected as arrays since
 * multiple fields can have the same role.
 */
function discoverCardFields(
  itemData: Record<string, unknown>,
  itemSchema: SchemaProperty
): CardFields {
  const result: CardFields = {
    titles: [],
    subtitles: [],
    highlights: [],
    body: [],
  };
  const properties = itemSchema.properties || {};

  for (const [key, schema] of Object.entries(properties)) {
    const value = itemData[key];
    const fieldInfo: FieldInfo = { key, value, schema };

    // Check role types first
    switch (schema.render_as) {
      case "card-title":
        result.titles.push(fieldInfo);
        continue;
      case "card-subtitle":
        result.subtitles.push(fieldInfo);
        continue;
    }

    // For non-role fields, check display and highlight
    if (schema.display !== true) continue;

    if (schema.highlight === true) {
      result.highlights.push(fieldInfo);
    } else {
      result.body.push(fieldInfo);
    }
  }

  return result;
}

// Card highlight colors - teal theme (distinct from section's amber)
const CARD_HIGHLIGHT_COLOR = "rgb(13, 148, 136)"; // teal-600
const CARD_HIGHLIGHT_BG = "rgba(13, 148, 136, 0.1)"; // teal with 10% opacity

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
    display: true,
    render_as: undefined,
    items: undefined,
  };
}

/**
 * Estimate if a string value is "short" (suitable for grid layout).
 */
function isShortValue(value: unknown): boolean {
  if (typeof value === "string") {
    return value.length < SHORT_VALUE_THRESHOLD;
  }
  if (typeof value === "boolean" || typeof value === "number") {
    return true;
  }
  return false;
}

/**
 * Check if a field is complex (object/array needing full SchemaRenderer).
 */
function isComplexField(schema: SchemaProperty): boolean {
  return (
    schema.type === "object" ||
    schema.type === "array" ||
    !!schema.properties
  );
}

// =============================================================================
// Card Component
// =============================================================================

interface CardProps {
  itemData: unknown;
  itemSchema: SchemaProperty;
  path: string[];
  index: number;
  strictMode: boolean;
  /** Title from schema's display_label (used for card-content mode) */
  schemaTitle?: string;
  /** If true, render as card-content mode (title from schema, content is the data itself) */
  isContentCard?: boolean;
}

function Card({
  itemData,
  itemSchema,
  path,
  index,
  strictMode,
  schemaTitle,
  isContentCard = false,
}: CardProps) {
  const selection = useSelectionOptional();
  const { mode: interactionMode } = useInteraction();

  // For card-content mode, the entire data is the content, not an object with fields
  const isObjectData = typeof itemData === "object" && itemData !== null && !Array.isArray(itemData);

  const fields = useMemo(
    () => isObjectData && !isContentCard
      ? discoverCardFields(itemData as Record<string, unknown>, itemSchema)
      : { titles: [], subtitles: [], highlights: [], body: [] },
    [itemData, itemSchema, isObjectData, isContentCard]
  );

  // Categorize body fields for smart layout
  const { shortFields, longFields } = useMemo(() => {
    const short: FieldInfo[] = [];
    const long: FieldInfo[] = [];

    for (const field of fields.body) {
      const complex = isComplexField(field.schema) && !field.schema.display_format;
      const shortVal = !complex && isShortValue(field.value);

      if (shortVal) {
        short.push(field);
      } else {
        long.push(field);
      }
    }

    return { shortFields: short, longFields: long };
  }, [fields.body]);

  // Selection state
  const isSelectable = itemSchema.selectable === true && selection !== null;
  const isSelected = isSelectable && selection.isSelected(path);
  const canSelectThis = isSelectable && selection.canSelect(path);
  const isReadonly = interactionMode.type === "readonly";
  const disabled = isSelectable && !canSelectThis && !isSelected;
  const isReviewMode = selection?.mode === "review";

  // Check if we have any title content from data fields
  const hasTitles = fields.titles.some((f) => toArray(f.value).length > 0);

  // Resolve title: data fields > schema display_label > fallback
  const resolvedTitle = hasTitles
    ? null // Will render from fields.titles
    : schemaTitle || itemSchema.display_label || `Card ${index + 1}`;

  const handleClick = () => {
    if (!isSelectable) return;
    if (isReviewMode || isReadonly) return;
    if (disabled) return;
    selection?.toggleSelection(path, itemData);
  };

  return (
    <div
      className={cn(
        "relative rounded-lg border-2 bg-card/80 transition-all",
        isSelectable && !isReviewMode && !isReadonly && "cursor-pointer",
        isSelected
          ? "border-primary bg-primary/5"
          : "border-border hover:border-muted-foreground/50",
        disabled && !isReadonly && "opacity-50 cursor-not-allowed",
        isReadonly && !isSelected && "opacity-60"
      )}
      onClick={handleClick}
    >
      {/* Selection indicator */}
      {isSelectable && selection?.mode === "select" && (
        <div className="absolute top-4 right-4">
          <div
            className={cn(
              "w-6 h-6 rounded-full border-2 flex items-center justify-center transition-all",
              isSelected
                ? "border-primary bg-primary"
                : "border-muted-foreground/30"
            )}
          >
            {isSelected && <Check className="h-4 w-4 text-primary-foreground" />}
          </div>
        </div>
      )}

      {/* Card Header */}
      <div className={cn("p-5", isSelectable && "pr-14")}>
        <div className="flex items-start gap-3">
          {/* Index badge */}
          <div className="shrink-0 w-7 h-7 rounded-md bg-muted flex items-center justify-center">
            <span className="text-sm font-semibold text-muted-foreground">
              {index + 1}
            </span>
          </div>

          {/* Title block */}
          <div className="flex-1 min-w-0">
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

            {/* Highlight fields - prominent display below title with subtle background */}
            {fields.highlights.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-2">
                {fields.highlights.map((field) =>
                  toArray(field.value).map((val, i) => (
                    <span
                      key={`${field.key}-${i}`}
                      className="text-sm font-medium px-2 py-0.5 rounded-md border-l-2"
                      style={{
                        color: CARD_HIGHLIGHT_COLOR,
                        backgroundColor: CARD_HIGHLIGHT_BG,
                        borderLeftColor: CARD_HIGHLIGHT_COLOR,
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
        </div>
      </div>

      {/* Card Body */}
      {isContentCard ? (
        /* card-content mode: render data directly, full width, no field label */
        <div className="px-5 pb-5 pt-0">
          <div className="border-t border-border pt-4">
            <div className="text-sm text-foreground/90 leading-relaxed">
              <SchemaRenderer
                data={itemData}
                schema={{ ...itemSchema, render_as: undefined, display_label: undefined }}
                path={path}
                strictMode={strictMode}
              />
            </div>
          </div>
        </div>
      ) : fields.body.length > 0 ? (
        /* Traditional mode: smart layout for fields */
        <div className="px-5 pb-5 pt-0">
          <div className="border-t border-border pt-4 space-y-3">
            {/* Short fields in responsive grid */}
            {shortFields.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-4 gap-y-3">
                {shortFields.map((field) => {
                  const label = field.schema.display_label ?? field.key;
                  return (
                    <div key={field.key}>
                      <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">
                        {label}
                      </div>
                      <div className="text-sm text-foreground/90">
                        <SchemaRenderer
                          data={field.value}
                          schema={{ ...field.schema, display_label: undefined }}
                          path={[...path, field.key]}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Long/complex fields - full width */}
            {longFields.map((field) => {
              const label = field.schema.display_label ?? field.key;
              return (
                <div key={field.key}>
                  <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">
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
        </div>
      ) : null}
    </div>
  );
}

// =============================================================================
// Main Component
// =============================================================================

export function CardStackRenderer({
  data,
  schema,
  path,
  strictMode = false,
}: CardStackRendererProps) {
  const isArray = Array.isArray(data);
  const isObject = typeof data === "object" && data !== null && !isArray;

  // Discover cards for object mode
  const objectDiscovery = useMemo(() => {
    if (!isObject) return null;
    const properties = schema.properties || {};
    return discoverCards(data as Record<string, unknown>, properties);
  }, [isObject, data, schema.properties]);

  // Validate data type
  if (!isArray && !isObject) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "card-stack"}
        renderAs="text"
        value="card-stack requires array or object data"
      />
    );
  }

  // Check for discovery errors (object mode only)
  if (objectDiscovery?.error) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "card-stack"}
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
            <Card
              key={idx}
              itemData={item as Record<string, unknown>}
              itemSchema={itemSchema}
              path={[...path, String(idx)]}
              index={idx}
              strictMode={strictMode}
            />
          );
        })}

        {data.length === 0 && (
          <div className="text-center text-muted-foreground py-4">
            No items
          </div>
        )}
      </div>
    );
  }

  // Render object mode
  const cards = objectDiscovery?.cards || [];
  const headerFields = objectDiscovery?.headerFields || {
    titles: [],
    subtitles: [],
    highlights: [],
    body: [],
  };

  // Check if we have any header content
  const hasHeader =
    headerFields.titles.length > 0 ||
    headerFields.subtitles.length > 0 ||
    headerFields.highlights.length > 0 ||
    headerFields.body.length > 0;

  return (
    <div className="flex flex-col gap-3">
      {/* Header metadata for object mode */}
      {hasHeader && (
        <div className="mb-2">
          {/* Title Row */}
          {headerFields.titles.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap mb-2">
              {headerFields.titles.map((field) =>
                toArray(field.value).map((val, i) => (
                  <h4 key={`${field.key}-${i}`} className="text-lg font-semibold">
                    <SchemaRenderer
                      data={val}
                      schema={singleValueSchema(field.schema)}
                      path={[...path, field.key, String(i)]}
                    />
                  </h4>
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
                      color: CARD_HIGHLIGHT_COLOR,
                      backgroundColor: CARD_HIGHLIGHT_BG,
                      borderLeftColor: CARD_HIGHLIGHT_COLOR,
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

          {/* Subtitles */}
          {headerFields.subtitles.length > 0 && (
            <div className="space-y-1 mb-2">
              {headerFields.subtitles.map((field) =>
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

          {/* Body fields */}
          {headerFields.body.length > 0 && (
            <div className="space-y-2">
              {headerFields.body.map((field) => {
                const label = field.schema.display_label ?? field.key;
                return (
                  <div key={field.key}>
                    <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">
                      {label}
                    </div>
                    <div className="text-sm text-foreground/90">
                      <SchemaRenderer
                        data={field.value}
                        schema={{ ...field.schema, display_label: undefined }}
                        path={[...path, field.key]}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Cards */}
      {cards.map((card, idx) => (
        <Card
          key={card.keyPath.join(".")}
          itemData={card.data}
          itemSchema={card.schema}
          path={[...path, ...card.keyPath]}
          index={idx}
          strictMode={strictMode}
          schemaTitle={card.title}
          isContentCard={true}
        />
      ))}

      {cards.length === 0 && !hasHeader && (
        <div className="text-center text-muted-foreground py-4">
          No cards found. Ensure properties have render_as: &quot;card-content&quot;.
        </div>
      )}
    </div>
  );
}
