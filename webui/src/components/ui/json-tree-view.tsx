/**
 * JsonTreeView - Collapsible JSON viewer with syntax highlighting.
 *
 * Features:
 * - Expand/collapse objects and arrays
 * - Syntax highlighting for different value types
 * - Copy value on double-click
 */

import { useState, useCallback } from "react";
import { ChevronRight, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

interface JsonTreeViewProps {
  data: unknown;
  /** Initial expansion depth (default: 1) */
  defaultExpandDepth?: number;
  className?: string;
}

interface JsonNodeProps {
  keyName: string | null;
  value: unknown;
  depth: number;
  defaultExpandDepth: number;
  isLast: boolean;
}

function getValueType(value: unknown): string {
  if (value === null) return "null";
  if (value === undefined) return "undefined";
  if (Array.isArray(value)) return "array";
  return typeof value;
}

function JsonNode({ keyName, value, depth, defaultExpandDepth, isLast }: JsonNodeProps) {
  const [isExpanded, setIsExpanded] = useState(depth < defaultExpandDepth);
  const valueType = getValueType(value);
  const isExpandable = valueType === "object" || valueType === "array";

  const handleToggle = useCallback(() => {
    if (isExpandable) {
      setIsExpanded((prev) => !prev);
    }
  }, [isExpandable]);

  const renderValue = () => {
    if (valueType === "null") {
      return <span className="text-orange-500 dark:text-orange-400">null</span>;
    }
    if (valueType === "undefined") {
      return <span className="text-gray-400">undefined</span>;
    }
    if (valueType === "boolean") {
      return <span className="text-purple-600 dark:text-purple-400">{String(value)}</span>;
    }
    if (valueType === "number") {
      return <span className="text-blue-600 dark:text-blue-400">{String(value)}</span>;
    }
    if (valueType === "string") {
      const str = value as string;
      const displayStr = str.length > 100 ? str.slice(0, 100) + "..." : str;
      return <span className="text-green-600 dark:text-green-400">"{displayStr}"</span>;
    }
    return null;
  };

  // For non-expandable values
  if (!isExpandable) {
    return (
      <div className="flex items-start py-0.5" style={{ paddingLeft: `${depth * 16}px` }}>
        {keyName !== null && (
          <>
            <span className="text-foreground">{keyName}</span>
            <span className="text-muted-foreground mx-1">:</span>
          </>
        )}
        {renderValue()}
        {!isLast && <span className="text-muted-foreground">,</span>}
      </div>
    );
  }

  // For objects and arrays
  const entries = valueType === "array"
    ? (value as unknown[]).map((v, i) => [String(i), v] as [string, unknown])
    : Object.entries(value as Record<string, unknown>);

  const openBracket = valueType === "array" ? "[" : "{";
  const closeBracket = valueType === "array" ? "]" : "}";

  return (
    <div className="select-none">
      {/* Header row with key and bracket */}
      <div
        className={cn(
          "flex items-center py-0.5 cursor-pointer hover:bg-muted/50 rounded",
        )}
        style={{ paddingLeft: `${depth * 16}px` }}
        onClick={handleToggle}
      >
        {/* Expand/collapse icon */}
        {isExpanded ? (
          <ChevronDown className="h-3.5 w-3.5 text-muted-foreground shrink-0 mr-1" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 text-muted-foreground shrink-0 mr-1" />
        )}

        {keyName !== null && (
          <>
            <span className="text-foreground">{keyName}</span>
            <span className="text-muted-foreground mx-1">:</span>
          </>
        )}

        <span className="text-muted-foreground">{openBracket}</span>

        {/* Collapsed preview */}
        {!isExpanded && (
          <>
            <span className="text-muted-foreground text-xs ml-1">
              {valueType === "array" ? `${entries.length} items` : `${entries.length} keys`}
            </span>
            <span className="text-muted-foreground ml-1">{closeBracket}</span>
            {!isLast && <span className="text-muted-foreground">,</span>}
          </>
        )}
      </div>

      {/* Expanded children */}
      {isExpanded && (
        <>
          {entries.map(([key, val], index) => (
            <JsonNode
              key={key}
              keyName={valueType === "array" ? null : key}
              value={val}
              depth={depth + 1}
              defaultExpandDepth={defaultExpandDepth}
              isLast={index === entries.length - 1}
            />
          ))}
          <div style={{ paddingLeft: `${depth * 16}px` }}>
            <span className="text-muted-foreground">{closeBracket}</span>
            {!isLast && <span className="text-muted-foreground">,</span>}
          </div>
        </>
      )}
    </div>
  );
}

export function JsonTreeView({ data, defaultExpandDepth = 1, className }: JsonTreeViewProps) {
  return (
    <div className={cn("font-mono text-sm", className)}>
      <JsonNode
        keyName={null}
        value={data}
        depth={0}
        defaultExpandDepth={defaultExpandDepth}
        isLast={true}
      />
    </div>
  );
}
