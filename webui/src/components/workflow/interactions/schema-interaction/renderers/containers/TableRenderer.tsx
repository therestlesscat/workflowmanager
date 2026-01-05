/**
 * TableRenderer - Renders data as a table with schema-defined columns.
 *
 * Column Discovery:
 * - Scans items.properties for render_as: "column" fields
 * - Columns MUST have display: true
 * - If display: true found without render_as: "column" → ERROR
 * - Nested columns (e.g., details.col1) get merged headers
 *
 * Cell Rendering:
 * - Each cell uses SchemaRenderer with column's schema (minus render_as: "column")
 * - If column has nested display: true fields, they render inside the cell
 */

import { useMemo } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import type { SchemaProperty } from "../../types";
import { SchemaRenderer } from "../../SchemaRenderer";
import { ErrorRenderer } from "../ErrorRenderer";
import { useSelectionOptional } from "../../SelectionContext";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

// =============================================================================
// Types
// =============================================================================

interface TableRendererProps {
  data: unknown;
  schema: SchemaProperty;
  path: string[];
  strictMode?: boolean;
}

/** Column definition extracted from schema */
interface ColumnDef {
  /** Key path to this column data (e.g., ["details", "col1"]) */
  keyPath: string[];
  /** Display label for column header */
  label: string;
  /** Schema for the column (used for cell rendering) */
  schema: SchemaProperty;
  /** Parent key for merged headers (first level parent if nested) */
  parentKey?: string;
}

/** Result of column discovery */
interface ColumnDiscoveryResult {
  columns: ColumnDef[];
  error?: string;
}

// =============================================================================
// Column Discovery
// =============================================================================

/**
 * Discover columns by scanning properties for render_as: "column".
 *
 * Rules:
 * - render_as: "column" + display: true → valid column
 * - render_as: "column" without display: true → ERROR
 * - display: true without render_as: "column" → ERROR (in table context)
 * - Neither → recurse into nested properties
 *
 * @param properties - The properties object to scan
 * @param parentPath - Path from items root to current level
 */
function discoverColumns(
  properties: Record<string, SchemaProperty>,
  parentPath: string[] = []
): ColumnDiscoveryResult {
  const columns: ColumnDef[] = [];

  for (const [key, schema] of Object.entries(properties)) {
    const currentPath = [...parentPath, key];

    if (schema.render_as === "column") {
      // Found a column - MUST have display: true
      if (schema.display !== true) {
        return {
          columns: [],
          error: `Column "${currentPath.join(".")}" must have display: true`,
        };
      }

      columns.push({
        keyPath: currentPath,
        label: schema.display_label || key,
        schema,
        // First-level parent becomes merged header (if nested)
        parentKey: parentPath.length > 0 ? parentPath[0] : undefined,
      });
    } else if (schema.display === true) {
      // display: true without render_as: "column" is invalid in table context
      return {
        columns: [],
        error: `Field "${currentPath.join(".")}" has display: true but is not a column. In a table, all displayed fields must have render_as: "column".`,
      };
    } else if (schema.properties) {
      // Not a column, not displayed - recurse to find nested columns
      const result = discoverColumns(schema.properties, currentPath);
      if (result.error) {
        return result;
      }
      columns.push(...result.columns);
    }
    // If no properties and not a column, skip (no nested structure to search)
  }

  return { columns };
}

/**
 * Get value at a key path from an object.
 */
function getValueAtPath(
  obj: Record<string, unknown>,
  keyPath: string[]
): unknown {
  let value: unknown = obj;
  for (const key of keyPath) {
    if (value === null || value === undefined) return undefined;
    if (typeof value !== "object") return undefined;
    value = (value as Record<string, unknown>)[key];
  }
  return value;
}

/**
 * Build merged header structure from columns.
 * Returns array of header groups, each with label and column span.
 */
function buildMergedHeaders(
  columns: ColumnDef[]
): Array<{ label: string; colSpan: number }> {
  const groups: Array<{ label: string; colSpan: number }> = [];
  let currentGroup: { label: string; colSpan: number } | null = null;

  for (const col of columns) {
    const groupLabel = col.parentKey || "";

    if (!currentGroup || currentGroup.label !== groupLabel) {
      // Start new group
      if (currentGroup) {
        groups.push(currentGroup);
      }
      currentGroup = { label: groupLabel, colSpan: 1 };
    } else {
      // Extend current group
      currentGroup.colSpan++;
    }
  }

  if (currentGroup) {
    groups.push(currentGroup);
  }

  return groups;
}

// =============================================================================
// Component
// =============================================================================

export function TableRenderer({
  data,
  schema,
  path,
}: TableRendererProps) {
  const selection = useSelectionOptional();

  // Determine if data is array or object
  const isArray = Array.isArray(data);
  const isObject = typeof data === "object" && data !== null && !isArray;

  if (!isArray && !isObject) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "table"}
        renderAs="text"
        value="Table requires array or object data"
      />
    );
  }

  // Get the schema for row items
  const itemSchema = isArray
    ? schema.items || { type: "object" as const }
    : schema;

  // Check if rows are selectable
  const isSelectable = itemSchema.selectable === true && selection !== null;

  // Get properties to scan for columns
  const properties = itemSchema.properties || {};

  // Discover columns from schema
  const discoveryResult = useMemo(
    () => discoverColumns(properties),
    [properties]
  );

  if (discoveryResult.error) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "table"}
        renderAs="text"
        value={discoveryResult.error}
      />
    );
  }

  const columns = discoveryResult.columns;

  if (columns.length === 0) {
    return (
      <ErrorRenderer
        fieldKey={path.join(".") || "table"}
        renderAs="text"
        value="No columns found. Add render_as: 'column' and display: true to fields."
      />
    );
  }

  // Build rows from data
  const rows: Array<{ key: string; data: Record<string, unknown> }> = [];

  if (isArray) {
    (data as unknown[]).forEach((item, idx) => {
      if (typeof item === "object" && item !== null) {
        rows.push({ key: String(idx), data: item as Record<string, unknown> });
      }
    });
  } else {
    // Object: treat as single row
    rows.push({ key: "0", data: data as Record<string, unknown> });
  }

  // Check if we need merged headers (any column has parentKey)
  const hasMergedHeaders = columns.some((col) => col.parentKey !== undefined);
  const mergedHeaders = hasMergedHeaders ? buildMergedHeaders(columns) : null;

  return (
    <div className="rounded-md border overflow-auto">
      <Table>
        <TableHeader>
          {/* Merged header row (if applicable) */}
          {mergedHeaders && (
            <TableRow>
              {mergedHeaders.map((group, idx) => (
                <TableHead
                  key={idx}
                  colSpan={group.colSpan}
                  className={group.label ? "text-center border-b font-semibold" : "border-b"}
                >
                  {group.label}
                </TableHead>
              ))}
            </TableRow>
          )}

          {/* Column headers */}
          <TableRow>
            {isSelectable && <TableHead className="w-10" />}
            {columns.map((col, idx) => (
              <TableHead key={idx}>{col.label}</TableHead>
            ))}
          </TableRow>
        </TableHeader>

        <TableBody>
          {rows.map((row) => {
            const rowPath = [...path, row.key];
            const isSelected = isSelectable && selection?.isSelected(rowPath);
            const canSelectRow = isSelectable && selection?.canSelect(rowPath);
            const disabled = isSelectable && !canSelectRow && !isSelected;

            const handleRowClick = () => {
              if (!isSelectable || selection?.mode === "review") return;
              if (disabled) return;
              selection?.toggleSelection(rowPath, row.data);
            };

            return (
              <TableRow
                key={row.key}
                className={cn(
                  isSelectable && "cursor-pointer",
                  isSelected && "bg-primary/10",
                  isSelectable && !isSelected && "hover:bg-muted/50",
                  disabled && "opacity-50 cursor-not-allowed"
                )}
                onClick={handleRowClick}
              >
                {/* Selection indicator column */}
                {isSelectable && (
                  <TableCell className="w-10 align-middle">
                    <div
                      className={cn(
                        "w-5 h-5 rounded-full border-2 flex items-center justify-center",
                        isSelected ? "border-primary bg-primary" : "border-muted-foreground/30"
                      )}
                    >
                      {isSelected && <Check className="h-3 w-3 text-primary-foreground" />}
                    </div>
                  </TableCell>
                )}
                {columns.map((col, colIdx) => {
                  const cellValue = getValueAtPath(row.data, col.keyPath);
                  const cellPath = [...path, row.key, ...col.keyPath];

                  // Create cell schema - strip render_as: "column" so cell content
                  // renders normally (not as another column)
                  const cellSchema: SchemaProperty = {
                    ...col.schema,
                    render_as: undefined,
                  };

                  return (
                    <TableCell key={colIdx} className="align-top">
                      <SchemaRenderer
                        data={cellValue}
                        schema={cellSchema}
                        path={cellPath}
                        strictMode={true}
                      />
                    </TableCell>
                  );
                })}
              </TableRow>
            );
          })}

          {rows.length === 0 && (
            <TableRow>
              <TableCell
                colSpan={columns.length + (isSelectable ? 1 : 0)}
                className="text-center text-muted-foreground py-4"
              >
                No data
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
}
