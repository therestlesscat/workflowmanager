/**
 * Schema-aware field rendering for structured select.
 * Port of TUI's _display_schema_fields from mixins.py:617-673.
 *
 * Renders item fields according to JSON Schema with display hints:
 * - display: true/false - whether to show the field
 * - display_label - custom label text
 * - display_format - "join" for arrays, or template string
 * - highlight - whether to highlight this field
 * - highlight_color - hex color for highlighting
 */

import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import type { SchemaProperty, AddonData, DisplayComponent } from "./types";
import { renderTemplate } from "./template-parser";

interface SchemaFieldsProps {
  /** The data item to render */
  data: Record<string, unknown>;
  /** The schema describing how to render fields */
  schema: SchemaProperty;
  /** Indentation level for nested content */
  indent?: number;
  /** Additional CSS classes */
  className?: string;
}

/**
 * Render all displayable fields of an item according to its schema.
 * Follows architecture/2025_12_31_DISPLAY_SCHEMA_PROCESSING.md
 *
 * Processing order:
 * 1. display_format template → render with Nunjucks
 * 2. array schema → recurse with items schema
 * 3. object with properties → render display:true fields
 * 4. no rendering guidance → return null (no fallback)
 */
export function SchemaFields({
  data,
  schema,
  indent = 0,
  className,
}: SchemaFieldsProps) {
  // 1. If schema has display_format, use template
  if (schema.display_format) {
    return (
      <div className={cn("text-sm", className)} style={{ marginLeft: indent * 16 }}>
        {renderTemplate(schema.display_format, data)}
      </div>
    );
  }

  // 2. If array schema, recurse with items schema
  if (schema.type === "array" && schema.items) {
    return <SchemaFields data={data} schema={schema.items} indent={indent} className={className} />;
  }

  // 3. If object with properties, render display:true fields
  if (schema.type === "object" && schema.properties) {
    const fields = Object.entries(schema.properties)
      .filter(([key, propSchema]) => {
        if (propSchema.display !== true) return false;
        if (propSchema.type === "array" && propSchema.selectable) return false;
        const value = data[key];
        return value !== null && value !== undefined && value !== "";
      });

    if (fields.length === 0) return null;

    return (
      <div className={cn("space-y-1", className)} style={{ marginLeft: indent * 16 }}>
        {fields.map(([key, propSchema]) => (
          <SchemaField
            key={key}
            fieldKey={key}
            schema={propSchema}
            value={data[key]}
            context={data}
          />
        ))}
      </div>
    );
  }

  // 4. No rendering guidance - return null (no fallback)
  return null;
}

// =============================================================================
// Display Components Renderer
// =============================================================================

interface DisplayComponentsProps {
  /** The display_components array from schema */
  components: DisplayComponent[];
  /** The data item to render */
  data: Record<string, unknown>;
  /** Additional CSS classes */
  className?: string;
}

/**
 * Render display_components - platform-agnostic structured rendering.
 * Takes precedence over display_format when present.
 * See architecture/2025_12_31_DISPLAY_COMPONENTS_SPEC.md
 */
export function DisplayComponents({
  components,
  data,
  className,
}: DisplayComponentsProps) {
  if (!components || components.length === 0) return null;

  return (
    <div className={cn("space-y-1", className)}>
      {components.map((component, idx) => (
        <DisplayComponentItem key={idx} component={component} data={data} />
      ))}
    </div>
  );
}

interface DisplayComponentItemProps {
  component: DisplayComponent;
  data: Record<string, unknown>;
}

/**
 * Render a single display component.
 */
function DisplayComponentItem({ component, data }: DisplayComponentItemProps) {
  const { field, display_label, type, prefix, suffix, display_format } = component;

  // If display_format is present, render template
  if (display_format) {
    const rendered = renderTemplate(display_format, data);
    return (
      <div className="text-sm">
        {display_label && (
          <span className="font-medium text-muted-foreground">{display_label}: </span>
        )}
        <span className="text-foreground">{rendered}</span>
      </div>
    );
  }

  // If field is specified, get value from data
  if (field) {
    const value = data[field];
    if (value === null || value === undefined || value === "") return null;

    const displayValue = `${prefix || ""}${String(value)}${suffix || ""}`;
    const label = display_label || field;

    // Handle color type
    if (type === "color" && typeof value === "string") {
      return (
        <div className="text-sm flex items-center gap-2">
          <span className="font-medium text-muted-foreground">{label}:</span>
          <ColorSwatch color={value} size="sm" />
          <span className="text-foreground">{value}</span>
        </div>
      );
    }

    // Handle image type
    if (type === "image" && typeof value === "string") {
      return (
        <div className="text-sm">
          <span className="font-medium text-muted-foreground">{label}: </span>
          <span className="text-foreground text-xs break-all">{displayValue}</span>
        </div>
      );
    }

    // Handle url type
    if (type === "url" && typeof value === "string") {
      return (
        <div className="text-sm">
          <span className="font-medium text-muted-foreground">{label}: </span>
          <a
            href={value}
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary underline hover:no-underline"
          >
            {displayValue}
          </a>
        </div>
      );
    }

    // Default: plain text
    return (
      <div className="text-sm">
        <span className="font-medium text-muted-foreground">{label}: </span>
        <span className="text-foreground">{displayValue}</span>
      </div>
    );
  }

  // Neither field nor display_format - invalid component
  return null;
}

interface SchemaFieldProps {
  fieldKey: string;
  schema: SchemaProperty;
  value: unknown;
  context: Record<string, unknown>;
}

/**
 * Render a single field according to its schema.
 */
function SchemaField({ fieldKey, schema, value, context }: SchemaFieldProps) {
  // Use display_label if provided, otherwise field name as-is
  const label = schema.display_label ?? fieldKey;
  const highlight = schema.highlight === true;
  const highlightColor = schema.highlight_color;

  // Determine text/highlight colors
  const textColorClass = highlight
    ? highlightColor
      ? undefined // Use inline style for custom color
      : "text-cyan-400"
    : "text-muted-foreground";

  const textStyle = highlight && highlightColor
    ? { color: highlightColor }
    : undefined;

  // Handle arrays
  if (schema.type === "array" && Array.isArray(value)) {
    return (
      <ArrayField
        label={label}
        value={value}
        displayFormat={schema.display_format}
        highlight={highlight}
        highlightColor={highlightColor}
      />
    );
  }

  // Handle nested objects - recurse if no display_format
  if (schema.type === "object" && typeof value === "object" && value !== null) {
    if (schema.display_format) {
      // Spread object fields into context (like TUI does)
      const displayValue = renderTemplate(schema.display_format, {
        ...context,
        ...(value as Record<string, unknown>),
      });
      return (
        <div className="text-sm">
          <span className={cn("font-medium", textColorClass)} style={textStyle}>
            {label}:
          </span>
          <div className="ml-4 text-foreground">{displayValue}</div>
        </div>
      );
    }
    // No display_format - recurse into nested object
    return (
      <div className="text-sm">
        <span className={cn("font-medium", textColorClass)} style={textStyle}>
          {label}:
        </span>
        <div className="ml-4">
          <SchemaFields data={value as Record<string, unknown>} schema={schema} indent={1} />
        </div>
      </div>
    );
  }

  // Handle primitives
  let displayValue = String(value ?? "");
  if (schema.display_format) {
    displayValue = renderTemplate(schema.display_format, {
      ...context,
      value,
    });
  }

  return (
    <div className="text-sm">
      {highlight && (
        <span className="mr-1" style={textStyle}>
          ►
        </span>
      )}
      <span className={cn("font-medium", textColorClass)} style={textStyle}>
        {label}:
      </span>{" "}
      <span className="text-foreground">{displayValue}</span>
    </div>
  );
}

interface ArrayFieldProps {
  label: string;
  value: unknown[];
  displayFormat?: string;
  highlight?: boolean;
  highlightColor?: string;
}

/**
 * Render an array field, either joined or as a list.
 */
function ArrayField({
  label,
  value,
  displayFormat,
  highlight,
  highlightColor,
}: ArrayFieldProps) {
  const textStyle = highlight && highlightColor
    ? { color: highlightColor }
    : undefined;

  const textColorClass = highlight
    ? highlightColor
      ? undefined
      : "text-cyan-400"
    : "text-muted-foreground";

  // Join format: display as single line
  if (displayFormat === "join") {
    const joined = value.map((v) => String(v)).join(" ");
    return (
      <div className="text-sm">
        {highlight && (
          <span className="mr-1" style={textStyle}>
            ►
          </span>
        )}
        <span className={cn("font-medium", textColorClass)} style={textStyle}>
          {label}:
        </span>{" "}
        <span className="text-foreground">{joined}</span>
      </div>
    );
  }

  // List format: display as numbered list
  return (
    <div className="text-sm">
      <div className={cn("font-medium", textColorClass)} style={textStyle}>
        {label}:
      </div>
      <div className="ml-4 space-y-0.5">
        {value.map((item, idx) => (
          <div key={idx} className="text-foreground">
            [{idx + 1}] {String(item)}
          </div>
        ))}
      </div>
    </div>
  );
}

// =============================================================================
// Addon Display Components
// =============================================================================

interface AddonDisplayProps {
  addon?: AddonData;
  className?: string;
}

/**
 * Render addon data (score, last_used) as badges/text.
 * Port of TUI's _get_addon_display.
 */
export function AddonDisplay({ addon, className }: AddonDisplayProps) {
  if (!addon) return null;

  return (
    <div className={cn("flex items-center gap-2", className)}>
      {addon.score !== undefined && (
        <Badge variant="outline" className="text-xs">
          {Math.round(addon.score)}%
        </Badge>
      )}
      {addon.last_used && (
        <span className="text-xs text-muted-foreground">
          (last: {formatTimeAgo(addon.last_used)})
        </span>
      )}
    </div>
  );
}

/**
 * Color swatch for hex colors.
 */
export function ColorSwatch({
  color,
  size = "sm",
  showHex = false,
}: {
  color: string;
  size?: "sm" | "md";
  showHex?: boolean;
}) {
  const sizeClass = size === "sm" ? "w-3 h-3" : "w-4 h-4";

  return (
    <span className="inline-flex items-center gap-1">
      <span
        className={cn("rounded-sm flex-shrink-0", sizeClass)}
        style={{ backgroundColor: color }}
      />
      {showHex && <span className="text-xs text-muted-foreground">{color}</span>}
    </span>
  );
}

// =============================================================================
// Highlighted Header Components
// =============================================================================

interface HighlightedHeaderProps {
  label: string;
  index?: number;
  highlight?: boolean;
  highlightColor?: string;
  className?: string;
}

/**
 * Render a group/item header with optional highlighting.
 * Mirrors TUI's highlight rendering for array headers.
 */
export function HighlightedHeader({
  label,
  index,
  highlight,
  highlightColor,
  className,
}: HighlightedHeaderProps) {
  const textStyle = highlight && highlightColor
    ? { color: highlightColor }
    : undefined;

  const textClass = highlight
    ? highlightColor
      ? undefined
      : "text-cyan-400"
    : undefined;

  const displayLabel = index !== undefined ? `${label} ${index + 1}:` : label;

  return (
    <div
      className={cn("font-semibold", textClass, className)}
      style={textStyle}
    >
      {displayLabel}
    </div>
  );
}

// =============================================================================
// Utility Functions
// =============================================================================

/**
 * Format a timestamp as "X ago" string.
 * Port of TUI's _format_time_ago.
 */
export function formatTimeAgo(timestamp: string): string {
  try {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMinutes = Math.floor(diffSeconds / 60);
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);
    const diffMonths = Math.floor(diffDays / 30);

    if (diffMonths > 0) return `${diffMonths}mo ago`;
    if (diffDays > 0) return `${diffDays}d ago`;
    if (diffHours > 0) return `${diffHours}h ago`;
    if (diffMinutes > 0) return `${diffMinutes}m ago`;
    return "just now";
  } catch {
    return "unknown";
  }
}

/**
 * Get addon data from an item's _addon field.
 */
export function getAddonData(item: Record<string, unknown>): AddonData | undefined {
  const addon = item._addon as AddonData | undefined;
  return addon;
}
