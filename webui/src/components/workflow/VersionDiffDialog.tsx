/**
 * Dialog to display workflow version changes and request confirmation.
 * Shows a diff of changes as a tree structure for easier reading.
 */

import { useState, useMemo } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { VersionDiff, VersionDiffChange } from "@/lib/types";
import {
  ChevronDown,
  ChevronRight,
  Plus,
  Minus,
  RefreshCw,
  FileText,
} from "lucide-react";

// =============================================================================
// Types
// =============================================================================

interface TreeNode {
  name: string;
  path: string;
  children: Map<string, TreeNode>;
  change?: VersionDiffChange;
}

interface VersionDiffDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  diff: VersionDiff;
  oldHash?: string;
  newHash?: string;
  onConfirm: () => void;
  onCancel: () => void;
  isLoading?: boolean;
}

// =============================================================================
// Tree Building
// =============================================================================

function buildTree(changes: VersionDiffChange[]): TreeNode {
  const root: TreeNode = {
    name: "root",
    path: "",
    children: new Map(),
  };

  for (const change of changes) {
    // Split path by dots and brackets, e.g., "steps[0].name" -> ["steps", "0", "name"]
    const parts = change.path
      .replace(/\[(\d+)\]/g, ".$1")  // Convert array notation to dot notation
      .split(".")
      .filter(Boolean);

    let current = root;
    let currentPath = "";

    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      currentPath = currentPath ? `${currentPath}.${part}` : part;

      if (!current.children.has(part)) {
        current.children.set(part, {
          name: part,
          path: currentPath,
          children: new Map(),
        });
      }

      current = current.children.get(part)!;

      // If this is the last part, attach the change
      if (i === parts.length - 1) {
        current.change = change;
      }
    }
  }

  return root;
}

// =============================================================================
// Main Component
// =============================================================================

export function VersionDiffDialog({
  open,
  onOpenChange,
  diff,
  oldHash,
  newHash,
  onConfirm,
  onCancel,
  isLoading = false,
}: VersionDiffDialogProps) {
  const [expandedPaths, setExpandedPaths] = useState<Set<string>>(() => {
    // Auto-expand first two levels
    const expanded = new Set<string>();
    for (const change of diff.changes) {
      const parts = change.path.replace(/\[(\d+)\]/g, ".$1").split(".").filter(Boolean);
      if (parts.length > 0) expanded.add(parts[0]);
      if (parts.length > 1) expanded.add(`${parts[0]}.${parts[1]}`);
    }
    return expanded;
  });

  const togglePath = (path: string) => {
    setExpandedPaths((prev) => {
      const next = new Set(prev);
      if (next.has(path)) {
        next.delete(path);
      } else {
        next.add(path);
      }
      return next;
    });
  };

  // Build tree from changes
  const tree = useMemo(() => buildTree(diff.changes), [diff.changes]);

  // Group changes by type for summary
  const changesByType = {
    added: diff.changes.filter((c) => c.type === "added"),
    removed: diff.changes.filter((c) => c.type === "removed"),
    changed: diff.changes.filter((c) => c.type === "changed"),
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[80vh] flex flex-col overflow-hidden">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Workflow Version Changed
          </DialogTitle>
          <DialogDescription>
            The workflow has been updated. Review the changes below before
            continuing.
          </DialogDescription>
        </DialogHeader>

        {/* Hash comparison */}
        {(oldHash || newHash) && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground font-mono">
            <span className="truncate max-w-[150px]" title={oldHash}>
              {oldHash?.slice(0, 12)}...
            </span>
            <span>→</span>
            <span className="truncate max-w-[150px]" title={newHash}>
              {newHash?.slice(0, 12)}...
            </span>
          </div>
        )}

        {/* Summary badges */}
        <div className="flex items-center gap-2 flex-wrap">
          {changesByType.added.length > 0 && (
            <Badge variant="default" className="bg-green-600">
              <Plus className="h-3 w-3 mr-1" />
              {changesByType.added.length} added
            </Badge>
          )}
          {changesByType.removed.length > 0 && (
            <Badge variant="destructive">
              <Minus className="h-3 w-3 mr-1" />
              {changesByType.removed.length} removed
            </Badge>
          )}
          {changesByType.changed.length > 0 && (
            <Badge variant="secondary">
              <RefreshCw className="h-3 w-3 mr-1" />
              {changesByType.changed.length} changed
            </Badge>
          )}
        </div>

        {/* Changes tree */}
        <div className="flex-1 min-h-0 max-h-[300px] border rounded-md overflow-auto">
          <div className="p-3 font-mono text-sm">
            {diff.changes.length === 0 ? (
              <p className="text-muted-foreground text-center py-4">
                No changes detected
              </p>
            ) : (
              <TreeNodeList
                nodes={Array.from(tree.children.values())}
                expandedPaths={expandedPaths}
                onToggle={togglePath}
                depth={0}
              />
            )}
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={isLoading}>
            Cancel
          </Button>
          <Button onClick={onConfirm} disabled={isLoading}>
            {isLoading ? "Starting..." : "Confirm & Continue"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Tree Node Components
// =============================================================================

interface TreeNodeListProps {
  nodes: TreeNode[];
  expandedPaths: Set<string>;
  onToggle: (path: string) => void;
  depth: number;
}

function TreeNodeList({ nodes, expandedPaths, onToggle, depth }: TreeNodeListProps) {
  return (
    <div className="space-y-0.5">
      {nodes.map((node) => (
        <TreeNodeItem
          key={node.path}
          node={node}
          expandedPaths={expandedPaths}
          onToggle={onToggle}
          depth={depth}
        />
      ))}
    </div>
  );
}

interface TreeNodeItemProps {
  node: TreeNode;
  expandedPaths: Set<string>;
  onToggle: (path: string) => void;
  depth: number;
}

function TreeNodeItem({ node, expandedPaths, onToggle, depth }: TreeNodeItemProps) {
  const hasChildren = node.children.size > 0;
  const isExpanded = expandedPaths.has(node.path);
  const isLeaf = !hasChildren;

  const changeTypeStyles = {
    added: "text-green-600",
    removed: "text-red-600",
    changed: "text-yellow-600",
  };

  const changeTypeIcons = {
    added: <Plus className="h-3 w-3" />,
    removed: <Minus className="h-3 w-3" />,
    changed: <RefreshCw className="h-3 w-3" />,
  };

  return (
    <div>
      <div
        className={cn(
          "flex items-center gap-1 py-0.5 hover:bg-muted/50 rounded px-1 -mx-1",
          hasChildren && "cursor-pointer"
        )}
        style={{ paddingLeft: depth * 16 }}
        onClick={hasChildren ? () => onToggle(node.path) : undefined}
      >
        {/* Tree lines / expand icon */}
        <span className="w-4 flex-shrink-0 text-muted-foreground">
          {hasChildren ? (
            isExpanded ? (
              <ChevronDown className="h-3 w-3" />
            ) : (
              <ChevronRight className="h-3 w-3" />
            )
          ) : (
            <span className="inline-block w-3 text-center">•</span>
          )}
        </span>

        {/* Change type indicator for leaf nodes */}
        {isLeaf && node.change && (
          <span className={cn("flex-shrink-0", changeTypeStyles[node.change.type])}>
            {changeTypeIcons[node.change.type]}
          </span>
        )}

        {/* Node name */}
        <span
          className={cn(
            "text-xs",
            isLeaf && node.change ? changeTypeStyles[node.change.type] : "text-foreground"
          )}
        >
          {node.name}
        </span>

        {/* Inline value preview for leaf nodes with small values */}
        {isLeaf && node.change && (
          <LeafValuePreview change={node.change} />
        )}
      </div>

      {/* Children */}
      {hasChildren && isExpanded && (
        <TreeNodeList
          nodes={Array.from(node.children.values())}
          expandedPaths={expandedPaths}
          onToggle={onToggle}
          depth={depth + 1}
        />
      )}
    </div>
  );
}

// =============================================================================
// Value Display
// =============================================================================

function LeafValuePreview({ change }: { change: VersionDiffChange }) {
  const formatValue = (value: unknown): string => {
    if (value === null) return "null";
    if (value === undefined) return "undefined";
    if (typeof value === "string") {
      return value.length > 30 ? `"${value.slice(0, 30)}..."` : `"${value}"`;
    }
    if (typeof value === "number" || typeof value === "boolean") {
      return String(value);
    }
    if (Array.isArray(value)) {
      return `[${value.length} items]`;
    }
    if (typeof value === "object") {
      const keys = Object.keys(value);
      return `{${keys.length} keys}`;
    }
    return String(value);
  };

  if (change.type === "changed") {
    const oldStr = formatValue(change.old_value);
    const newStr = formatValue(change.new_value);
    return (
      <span className="text-xs text-muted-foreground ml-2">
        <span className="text-red-500">{oldStr}</span>
        <span className="mx-1">→</span>
        <span className="text-green-500">{newStr}</span>
      </span>
    );
  }

  if (change.type === "added") {
    return (
      <span className="text-xs text-green-600 ml-2">
        {formatValue(change.new_value)}
      </span>
    );
  }

  if (change.type === "removed") {
    return (
      <span className="text-xs text-red-600 ml-2">
        {formatValue(change.old_value)}
      </span>
    );
  }

  return null;
}
