/**
 * StateTreeView - Live workflow state viewer as a tree.
 *
 * Shows current workflow state in a collapsible tree structure.
 * - Interior nodes are expandable/collapsible
 * - Leaf nodes show field name only
 * - Double-click leaf nodes to view value in popup
 */

import { useState, useCallback, useMemo } from "react";
import { ChevronRight, ChevronDown, Circle, Search, Settings, Maximize2, Copy, Check } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { JsonTreeView } from "@/components/ui/json-tree-view";
import { useWorkflowStateContext } from "@/contexts/WorkflowStateContext";
import { cn } from "@/lib/utils";

// =============================================================================
// Types
// =============================================================================

interface TreeNodeData {
  key: string;
  value: unknown;
  path: string[];
}

interface ValuePopupState {
  open: boolean;
  path: string;
  value: unknown;
}

// =============================================================================
// Helper Functions
// =============================================================================

function isLeafNode(value: unknown): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value !== "object") return true;
  if (Array.isArray(value) && value.length === 0) return true;
  if (typeof value === "object" && Object.keys(value).length === 0) return true;
  return false;
}

function formatValue(value: unknown): string {
  if (value === null) return "null";
  if (value === undefined) return "undefined";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

/**
 * Try to parse a value as JSON if it's a string.
 * Returns { isJson: true, parsed: object } if successful,
 * or { isJson: false, original: value } if not.
 */
function tryParseJson(value: unknown): { isJson: true; parsed: object } | { isJson: false; original: unknown } {
  if (value !== null && typeof value === "object") {
    return { isJson: true, parsed: value as object };
  }
  if (typeof value === "string") {
    const trimmed = value.trim();
    if ((trimmed.startsWith("{") && trimmed.endsWith("}")) ||
        (trimmed.startsWith("[") && trimmed.endsWith("]"))) {
      try {
        const parsed = JSON.parse(trimmed);
        if (typeof parsed === "object" && parsed !== null) {
          return { isJson: true, parsed };
        }
      } catch {
        // Not valid JSON
      }
    }
  }
  return { isJson: false, original: value };
}

function getValuePreview(value: unknown): string {
  if (value === null) return "null";
  if (value === undefined) return "undefined";
  if (typeof value === "string") {
    return value.length > 30 ? value.slice(0, 30) + "..." : value;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return `Array(${value.length})`;
  }
  if (typeof value === "object") {
    const keys = Object.keys(value);
    return `{${keys.length} keys}`;
  }
  return String(value);
}

// =============================================================================
// Tree Node Component
// =============================================================================

interface TreeNodeProps {
  node: TreeNodeData;
  level: number;
  searchTerm: string;
  /** Index within parent (for module numbering, 0-based) */
  indexInParent?: number;
  /** Index for steps (0-based) */
  stepIndex?: number;
  /** Current step ID for module config lookup */
  stepId?: string;
  onLeafDoubleClick: (path: string, value: unknown) => void;
  onShowModuleConfig?: (stepId: string, moduleName: string) => void;
}

/**
 * Extract _metadata from a node value if present.
 * Returns { nodeType, metadata } where nodeType is the node_type from _metadata.
 */
function getNodeMetadata(value: unknown): { nodeType: string | null; metadata: Record<string, unknown> | null } {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const obj = value as Record<string, unknown>;
    const metadata = obj._metadata as Record<string, unknown> | undefined;
    if (metadata && typeof metadata === "object") {
      return {
        nodeType: (metadata.node_type as string) || null,
        metadata,
      };
    }
  }
  return { nodeType: null, metadata: null };
}

/**
 * Check if a node or any of its descendants match the search term
 */
function nodeMatchesSearch(node: TreeNodeData, searchTerm: string): boolean {
  if (!searchTerm) return true;
  const term = searchTerm.toLowerCase();

  // Check if this node's key matches
  if (node.key.toLowerCase().includes(term)) return true;

  // Check if any child matches (for non-leaf nodes)
  if (node.value && typeof node.value === "object") {
    const entries = Array.isArray(node.value)
      ? node.value.map((v, i) => [String(i), v])
      : Object.entries(node.value);

    for (const [key, value] of entries) {
      const childNode: TreeNodeData = {
        key: String(key),
        value,
        path: [...node.path, String(key)],
      };
      if (nodeMatchesSearch(childNode, searchTerm)) return true;
    }
  }

  return false;
}

function TreeNode({ node, level, searchTerm, indexInParent, stepIndex, stepId, onLeafDoubleClick, onShowModuleConfig }: TreeNodeProps) {
  // Auto-expand if search matches a descendant
  const hasMatchingDescendant = useMemo(() => {
    if (!searchTerm) return false;
    return nodeMatchesSearch(node, searchTerm);
  }, [node, searchTerm]);

  const [isOpen, setIsOpen] = useState(false);

  // Force open when search matches
  const effectiveIsOpen = isOpen || (searchTerm && hasMatchingDescendant);
  const isLeaf = isLeafNode(node.value);

  // Get metadata for this node to determine node type
  const { nodeType } = getNodeMetadata(node.value);
  const isModuleNode = nodeType === "module";
  const isStepNode = nodeType === "step";

  const handleDoubleClick = useCallback(() => {
    if (isLeaf) {
      onLeafDoubleClick(node.path.join("."), node.value);
    }
  }, [isLeaf, node.path, node.value, onLeafDoubleClick]);

  const handleToggle = useCallback(() => {
    if (!isLeaf) {
      setIsOpen((prev) => !prev);
    }
  }, [isLeaf]);

  const handleShowConfig = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    if (isModuleNode && stepId && onShowModuleConfig) {
      onShowModuleConfig(stepId, node.key);
    }
  }, [isModuleNode, stepId, node.key, onShowModuleConfig]);

  // Get children for non-leaf nodes
  const children: TreeNodeData[] = [];
  if (!isLeaf && node.value !== null && node.value !== undefined) {
    if (Array.isArray(node.value)) {
      node.value.forEach((item, index) => {
        children.push({
          key: String(index),
          value: item,
          path: [...node.path, String(index)],
        });
      });
    } else if (typeof node.value === "object") {
      Object.entries(node.value as Record<string, unknown>).forEach(([key, value]) => {
        children.push({
          key,
          value,
          path: [...node.path, key],
        });
      });
    }
  }

  // Count children for display (excluding _metadata)
  const childCount = children.filter((c) => c.key !== "_metadata").length;

  // Check if this node's key matches search
  const keyMatches = searchTerm && node.key.toLowerCase().includes(searchTerm.toLowerCase());

  return (
    <div className="select-none">
      <div
        className={cn(
          "flex items-center gap-2 py-1.5 px-2 rounded hover:bg-muted/50",
          !isLeaf && "cursor-pointer",
          isLeaf && "cursor-default",
          keyMatches && "bg-yellow-100 dark:bg-yellow-900/30",
          // Extra right padding for module nodes with gear icon
          isModuleNode && "pr-4"
        )}
        style={{ paddingLeft: `${level * 16 + 8}px` }}
        onClick={handleToggle}
        onDoubleClick={handleDoubleClick}
      >
        {/* Icon */}
        {isLeaf ? (
          <Circle className="h-2.5 w-2.5 text-muted-foreground shrink-0" />
        ) : effectiveIsOpen ? (
          <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
        ) : (
          <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
        )}

        {/* Key name with optional step/module number */}
        <span className={cn(
          "font-mono text-sm",
          isLeaf ? "text-foreground" : "text-primary font-medium",
          keyMatches && "font-bold"
        )}>
          {isStepNode && stepIndex !== undefined && (
            <span className="text-muted-foreground mr-1">{stepIndex + 1}.</span>
          )}
          {isModuleNode && indexInParent !== undefined && (
            <span className="text-muted-foreground mr-1">{indexInParent + 1}.</span>
          )}
          {node.key}
        </span>

        {/* Child count for non-leaf nodes */}
        {!isLeaf && (
          <span className="text-muted-foreground text-xs">
            ({childCount})
          </span>
        )}

        {/* Settings button for module nodes - mr-2 to avoid scrollbar overlap */}
        {isModuleNode && onShowModuleConfig && (
          <button
            onClick={handleShowConfig}
            className="ml-auto mr-2 p-1 hover:bg-muted rounded opacity-60 hover:opacity-100 transition-opacity"
            title="Show module configuration"
          >
            <Settings className="h-3.5 w-3.5 text-muted-foreground" />
          </button>
        )}

        {/* Preview for leaf nodes */}
        {isLeaf && (
          <span className="text-muted-foreground text-xs ml-1 truncate max-w-[150px]">
            {getValuePreview(node.value)}
          </span>
        )}
      </div>

      {/* Children */}
      {!isLeaf && effectiveIsOpen && (
        <div className="border-l border-border/50 ml-4">
          {(() => {
            // Filter out _metadata from children and track module/step indices
            let moduleIndex = 0;
            let stepIndex = 0;

            return children
              .filter((child) => child.key !== "_metadata")
              .map((child) => {
                const childMetadata = getNodeMetadata(child.value);
                const childIsModule = childMetadata.nodeType === "module";
                const childIsStep = childMetadata.nodeType === "step";

                // Track stepId: if child is a step node, its key is the step_id
                let childStepId = stepId;
                if (childIsStep) {
                  childStepId = child.key;
                }

                // Capture current index before incrementing
                const currentModuleIndex = childIsModule ? moduleIndex++ : undefined;
                const currentStepIndex = childIsStep ? stepIndex++ : undefined;

                return (
                  <TreeNode
                    key={child.key}
                    node={child}
                    level={level + 1}
                    searchTerm={searchTerm}
                    indexInParent={currentModuleIndex}
                    stepIndex={currentStepIndex}
                    stepId={childStepId}
                    onLeafDoubleClick={onLeafDoubleClick}
                    onShowModuleConfig={onShowModuleConfig}
                  />
                );
              });
          })()}
        </div>
      )}
    </div>
  );
}

// =============================================================================
// Copy Button Component
// =============================================================================

interface CopyButtonProps {
  value: unknown;
  className?: string;
}

function CopyButton({ value, className }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(async () => {
    try {
      // Arrays/objects → JSON.stringify, all others → plain string
      // Normalize line endings to \n (remove \r)
      const text = ((value !== null && typeof value === "object")
        ? JSON.stringify(value, null, 2)
        : String(value))
        .replace(/\r\n/g, "\n")
        .replace(/\r/g, "\n");
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error("Failed to copy:", err);
    }
  }, [value]);

  return (
    <button
      onClick={handleCopy}
      className={cn(
        "p-1.5 hover:bg-muted rounded opacity-70 hover:opacity-100 transition-opacity",
        className
      )}
      title={copied ? "Copied!" : "Copy to clipboard"}
    >
      {copied ? (
        <Check className="h-4 w-4 text-green-500" />
      ) : (
        <Copy className="h-4 w-4 text-muted-foreground" />
      )}
    </button>
  );
}

// =============================================================================
// Main Component
// =============================================================================

interface ConfigPopupState {
  open: boolean;
  stepId: string;
  moduleName: string;
}

export function StateTreeView() {
  const { state, isConnected, getModuleConfig } = useWorkflowStateContext();
  const [searchTerm, setSearchTerm] = useState("");
  const [isMaximized, setIsMaximized] = useState(false);
  const [popup, setPopup] = useState<ValuePopupState>({
    open: false,
    path: "",
    value: null,
  });
  const [configPopup, setConfigPopup] = useState<ConfigPopupState>({
    open: false,
    stepId: "",
    moduleName: "",
  });

  const handleLeafDoubleClick = useCallback((path: string, value: unknown) => {
    setPopup({ open: true, path, value });
  }, []);

  const handleClosePopup = useCallback(() => {
    setPopup((prev) => ({ ...prev, open: false }));
  }, []);

  const handleShowModuleConfig = useCallback((stepId: string, moduleName: string) => {
    setConfigPopup({ open: true, stepId, moduleName });
  }, []);

  const handleCloseConfigPopup = useCallback(() => {
    setConfigPopup((prev) => ({ ...prev, open: false }));
  }, []);

  // Get current module config for popup
  const currentModuleConfig = configPopup.open
    ? getModuleConfig(configPopup.stepId, configPopup.moduleName)
    : null;

  // Build root nodes from state
  const rootNodes: TreeNodeData[] = Object.entries(state).map(([key, value]) => ({
    key,
    value,
    path: [key],
  }));

  // Filter root nodes based on search
  const filteredNodes = useMemo(() => {
    if (!searchTerm) return rootNodes;
    return rootNodes.filter((node) => nodeMatchesSearch(node, searchTerm));
  }, [rootNodes, searchTerm]);

  return (
    <>
      <Card>
        <CardHeader className="py-3">
          <CardTitle className="text-sm flex items-center gap-2">
            Workflow State
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                isConnected ? "bg-green-500" : "bg-muted"
              )}
              title={isConnected ? "Connected" : "Disconnected"}
            />
            <button
              onClick={() => setIsMaximized(true)}
              className="ml-auto p-1 hover:bg-muted rounded opacity-60 hover:opacity-100 transition-opacity"
              title="Maximize"
            >
              <Maximize2 className="h-4 w-4 text-muted-foreground" />
            </button>
          </CardTitle>
        </CardHeader>
        <CardContent className="pt-0 pb-3 space-y-3">
          {/* Search input */}
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              type="text"
              placeholder="Search state..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9 h-9"
            />
          </div>

          <div className="h-[280px] overflow-y-auto overflow-x-hidden scrollbar-inner">
            {filteredNodes.length === 0 ? (
              <div className="text-sm text-muted-foreground italic py-2">
                {rootNodes.length === 0 ? "No state data yet" : "No matches found"}
              </div>
            ) : (
              <div>
                {filteredNodes.map((node) => (
                  <TreeNode
                    key={node.key}
                    node={node}
                    level={0}
                    searchTerm={searchTerm}
                    onLeafDoubleClick={handleLeafDoubleClick}
                    onShowModuleConfig={handleShowModuleConfig}
                  />
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Value Popup Dialog */}
      <Dialog open={popup.open} onOpenChange={handleClosePopup}>
        <DialogContent className="max-h-[80vh]">
          <CopyButton value={popup.value} className="absolute top-4 right-12" />
          <DialogHeader>
            <DialogTitle className="font-mono text-sm pr-16">{popup.path}</DialogTitle>
          </DialogHeader>
          <ScrollArea className="max-h-[60vh]">
            {(() => {
              const result = tryParseJson(popup.value);
              if (result.isJson) {
                return (
                  <div className="bg-muted p-4 rounded">
                    <JsonTreeView data={result.parsed} defaultExpandDepth={2} />
                  </div>
                );
              }
              return (
                <pre className="text-sm bg-muted p-4 rounded overflow-x-auto whitespace-pre-wrap break-words">
                  {formatValue(result.original)}
                </pre>
              );
            })()}
          </ScrollArea>
        </DialogContent>
      </Dialog>

      {/* Module Config Popup Dialog */}
      <Dialog open={configPopup.open} onOpenChange={handleCloseConfigPopup}>
        <DialogContent className="max-h-[80vh]">
          {currentModuleConfig && <CopyButton value={currentModuleConfig} className="absolute top-4 right-12" />}
          <DialogHeader>
            <DialogTitle className="font-mono text-sm pr-16">
              Module: {configPopup.moduleName}
              <span className="text-muted-foreground ml-2 font-normal">
                (Step: {configPopup.stepId})
              </span>
            </DialogTitle>
          </DialogHeader>
          <ScrollArea className="max-h-[60vh]">
            {currentModuleConfig ? (
              <div className="bg-muted p-4 rounded">
                <JsonTreeView data={currentModuleConfig} defaultExpandDepth={2} />
              </div>
            ) : (
              <div className="text-sm text-muted-foreground italic py-4">
                Module configuration not found. This may be because the workflow definition hasn't loaded yet.
              </div>
            )}
          </ScrollArea>
        </DialogContent>
      </Dialog>

      {/* Maximized State Tree Dialog */}
      <Dialog open={isMaximized} onOpenChange={setIsMaximized}>
        <DialogContent size="full" className="h-[80vh] max-h-[80vh] flex flex-col overflow-hidden">
          <DialogHeader className="shrink-0">
            <DialogTitle className="text-sm flex items-center gap-2">
              Workflow State
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  isConnected ? "bg-green-500" : "bg-muted"
                )}
                title={isConnected ? "Connected" : "Disconnected"}
              />
            </DialogTitle>
          </DialogHeader>
          {/* Search input */}
          <div className="relative shrink-0">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              type="text"
              placeholder="Search state..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9 h-9"
            />
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden scrollbar-inner pr-2">
            {filteredNodes.length === 0 ? (
              <div className="text-sm text-muted-foreground italic py-2">
                {rootNodes.length === 0 ? "No state data yet" : "No matches found"}
              </div>
            ) : (
              <div>
                {filteredNodes.map((node) => (
                  <TreeNode
                    key={node.key}
                    node={node}
                    level={0}
                    searchTerm={searchTerm}
                    onLeafDoubleClick={handleLeafDoubleClick}
                    onShowModuleConfig={handleShowModuleConfig}
                  />
                ))}
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
