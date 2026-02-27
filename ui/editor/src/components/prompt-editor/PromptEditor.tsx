import { useState, useCallback, useMemo, useRef, useEffect, type ReactNode } from "react";
import type * as Monaco from "monaco-editor";
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  Label,
} from "@wfm/shared";
import Editor from "@monaco-editor/react";
import type { SystemMessageItem } from "@/modules/api/llm";
import { useMonacoTheme } from "@/hooks/useMonacoTheme";

export type StateVariable = {
  key: string;
  path: string;
  type: "string" | "number" | "boolean" | "array" | "object" | "unknown";
};

export type PromptEditorNodeAction = {
  id: string;
  label: string;
  alignmentKey?: string;
  icon?: ReactNode;
  onClick?: () => void;
};

export type PromptEditorMoveConfig = {
  canReorderWithinParent?: boolean;
  canMoveAcrossParents?: boolean;
  allowedTargetParentIds?: string[];
};

export type PromptEditorNode = {
  id: string;
  label: string;
  content: SystemMessageItem;
  badge?: "system" | "user" | "suggested";
  actions?: PromptEditorNodeAction[];
  children?: PromptEditorNode[];
  move?: PromptEditorMoveConfig;
  removable?: boolean;
};

export type PromptEditorGroupAddAction = {
  id: string;
  label: string;
  icon?: ReactNode;
  createNode: () => PromptEditorNode;
};

export type PromptEditorGroup = {
  id: string;
  title: string;
  description?: string;
  nodes: PromptEditorNode[];
  addActions?: PromptEditorGroupAddAction[];
};

export type PromptEditorProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  stateVariables: StateVariable[];
  groups: PromptEditorGroup[];
  onSave: (groups: PromptEditorGroup[]) => void;
};

type NodeLocation = {
  groupId: string;
  parentId: string;
  index: number;
  node: PromptEditorNode;
  parentChain: string[];
};

type EditableNode = {
  groupId: string;
  node: PromptEditorNode;
};

type GroupActionLayout = {
  keys: string[];
  labels: Record<string, string>;
  hasIcon: Record<string, boolean>;
};

const EDIT_ACTION_KEY = "__edit_prompt__";

function getGroupRootId(groupId: string): string {
  return `group:${groupId}`;
}

function generateId(): string {
  return Math.random().toString(36).slice(2, 9);
}

function isContentRef(value: unknown): value is { $ref: string; type?: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    "$ref" in value &&
    typeof (value as { $ref?: unknown }).$ref === "string"
  );
}

function contentToPlainText(content: SystemMessageItem): string {
  if (typeof content === "string") return content;
  if (isContentRef(content)) return content.$ref;
  if (typeof content === "object" && content !== null) {
    return (content as { content?: string }).content ?? "";
  }
  return "";
}

function getPromptSummary(content: SystemMessageItem): string {
  if (typeof content === "string") {
    if (content.includes("{{")) {
      const match = content.match(/\{\{\s*state\.(\w+)/);
      return match ? `{{ state.${match[1]} }}` : "Jinja2 template";
    }
    return content.length > 50 ? `${content.slice(0, 50)}...` : content;
  }
  if (isContentRef(content)) {
    const parts = content.$ref.split("/");
    return parts[parts.length - 1];
  }
  if (typeof content === "object" && content !== null) {
    const c = content as { content?: string };
    if (c.content) {
      return c.content.length > 50 ? `${c.content.slice(0, 50)}...` : c.content;
    }
  }
  return "Unknown prompt";
}

function cloneGroups(groups: PromptEditorGroup[]): PromptEditorGroup[] {
  return groups.map((group) => ({
    ...group,
    nodes: cloneNodes(group.nodes),
  }));
}

function cloneNodes(nodes: PromptEditorNode[]): PromptEditorNode[] {
  return nodes.map((node) => ({
    ...node,
    children: node.children ? cloneNodes(node.children) : undefined,
  }));
}

function collectNodeLocations(groups: PromptEditorGroup[]): Map<string, NodeLocation> {
  const map = new Map<string, NodeLocation>();

  const visit = (
    groupId: string,
    parentId: string,
    nodes: PromptEditorNode[],
    parentChain: string[]
  ) => {
    nodes.forEach((node, index) => {
      map.set(node.id, {
        groupId,
        parentId,
        index,
        node,
        parentChain,
      });
      if (node.children?.length) {
        visit(groupId, node.id, node.children, [...parentChain, node.id]);
      }
    });
  };

  for (const group of groups) {
    visit(group.id, getGroupRootId(group.id), group.nodes, []);
  }

  return map;
}

function findNodeById(nodes: PromptEditorNode[], id: string): PromptEditorNode | null {
  for (const node of nodes) {
    if (node.id === id) return node;
    if (node.children?.length) {
      const found = findNodeById(node.children, id);
      if (found) return found;
    }
  }
  return null;
}

function removeNode(nodes: PromptEditorNode[], id: string): {
  nodes: PromptEditorNode[];
  removed: PromptEditorNode | null;
} {
  let removed: PromptEditorNode | null = null;
  const nextNodes: PromptEditorNode[] = [];

  for (const node of nodes) {
    if (node.id === id) {
      removed = node;
      continue;
    }

    if (node.children?.length) {
      const result = removeNode(node.children, id);
      if (result.removed) {
        removed = result.removed;
        nextNodes.push({ ...node, children: result.nodes });
      } else {
        nextNodes.push(node);
      }
      continue;
    }

    nextNodes.push(node);
  }

  return { nodes: nextNodes, removed };
}

function insertNodeAtParent(
  nodes: PromptEditorNode[],
  parentId: string,
  nodeToInsert: PromptEditorNode,
  atIndex: number,
  rootId: string
): PromptEditorNode[] {
  if (parentId === rootId) {
    const index = Math.max(0, Math.min(atIndex, nodes.length));
    return [...nodes.slice(0, index), nodeToInsert, ...nodes.slice(index)];
  }

  return nodes.map((node) => {
    if (node.id === parentId) {
      const children = node.children ? [...node.children] : [];
      const index = Math.max(0, Math.min(atIndex, children.length));
      children.splice(index, 0, nodeToInsert);
      return { ...node, children };
    }
    if (node.children?.length) {
      return {
        ...node,
        children: insertNodeAtParent(node.children, parentId, nodeToInsert, atIndex, rootId),
      };
    }
    return node;
  });
}

function updateNodeContent(
  nodes: PromptEditorNode[],
  id: string,
  content: SystemMessageItem
): PromptEditorNode[] {
  return nodes.map((node) => {
    if (node.id === id) {
      return { ...node, content };
    }
    if (node.children?.length) {
      return {
        ...node,
        children: updateNodeContent(node.children, id, content),
      };
    }
    return node;
  });
}

function getBadgeClass(badge: PromptEditorNode["badge"] | undefined): string {
  if (badge === "system") return "bg-blue-500";
  if (badge === "user") return "bg-green-500";
  if (badge === "suggested") return "bg-amber-500";
  return "bg-slate-500";
}

function getBadgeLabel(badge: PromptEditorNode["badge"] | undefined): string {
  if (badge === "system") return "System";
  if (badge === "user") return "User";
  if (badge === "suggested") return "Suggested";
  return "Prompt";
}

function resolveActionAlignmentKey(action: PromptEditorNodeAction): string {
  if (action.alignmentKey && action.alignmentKey.trim().length > 0) {
    return action.alignmentKey.trim();
  }
  return action.label.trim().toLowerCase().replace(/\s+/g, "-") || action.id;
}

function walkNodes(nodes: PromptEditorNode[], visitor: (node: PromptEditorNode) => void): void {
  for (const node of nodes) {
    visitor(node);
    if (node.children?.length) {
      walkNodes(node.children, visitor);
    }
  }
}

function buildGroupActionLayout(group: PromptEditorGroup): GroupActionLayout {
  const keys: string[] = [EDIT_ACTION_KEY];
  const labels: Record<string, string> = {
    [EDIT_ACTION_KEY]: "Edit Prompt",
  };
  const hasIcon: Record<string, boolean> = {
    [EDIT_ACTION_KEY]: false,
  };

  walkNodes(group.nodes, (node) => {
    for (const action of node.actions || []) {
      const key = resolveActionAlignmentKey(action);
      if (!keys.includes(key)) {
        keys.push(key);
      }
      labels[key] = labels[key] || action.label;
      hasIcon[key] = hasIcon[key] || !!action.icon;
    }
  });

  return { keys, labels, hasIcon };
}

function SortableNodeRow({
  node,
  actionLayout,
  onEdit,
  onRemove,
}: {
  node: PromptEditorNode;
  actionLayout: GroupActionLayout;
  onEdit: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: node.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  const actionsByKey = new Map<string, PromptEditorNodeAction>();
  for (const action of node.actions || []) {
    const key = resolveActionAlignmentKey(action);
    if (!actionsByKey.has(key)) {
      actionsByKey.set(key, action);
    }
  }

  return (
    <div ref={setNodeRef} style={style} className="rounded-md border bg-card p-2">
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="cursor-grab touch-none text-muted-foreground hover:text-foreground"
          {...attributes}
          {...listeners}
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="9" cy="5" r="1" />
            <circle cx="9" cy="12" r="1" />
            <circle cx="9" cy="19" r="1" />
            <circle cx="15" cy="5" r="1" />
            <circle cx="15" cy="12" r="1" />
            <circle cx="15" cy="19" r="1" />
          </svg>
        </button>

        <span
          className={`px-1.5 py-0.5 rounded text-[10px] font-medium text-white ${getBadgeClass(node.badge)}`}
        >
          {getBadgeLabel(node.badge)}
        </span>

        <span className="min-w-0 flex-1 text-xs text-muted-foreground truncate">
          {node.label}: {getPromptSummary(node.content)}
        </span>

        <div className="ml-auto flex items-center gap-1">
          <div className="flex items-center gap-1">
            {actionLayout.keys.map((key) => {
              if (key === EDIT_ACTION_KEY) {
                return (
                  <div key={`${node.id}:${key}`}>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-6 px-2 text-[11px]"
                      onClick={() => onEdit(node.id)}
                    >
                      Edit Prompt
                    </Button>
                  </div>
                );
              }

              const action = actionsByKey.get(key);
              if (!action) {
                const placeholderLabel = actionLayout.labels[key] || "";
                const placeholderHasIcon = !!actionLayout.hasIcon[key];
                return (
                  <Button
                    key={`${node.id}:${key}`}
                    size="sm"
                    variant="outline"
                    className="invisible h-6 px-2 text-[11px] pointer-events-none"
                    tabIndex={-1}
                    aria-hidden="true"
                  >
                    {placeholderHasIcon ? <span className="mr-1">.</span> : null}
                    {placeholderLabel}
                  </Button>
                );
              }

              return (
                <Button
                  key={`${node.id}:${key}`}
                  size="sm"
                  variant="outline"
                  className="h-6 px-2 text-[11px]"
                  onClick={action.onClick}
                >
                  {action.icon ? <span className="mr-1">{action.icon}</span> : null}
                  {action.label}
                </Button>
              );
            })}
          </div>
          {node.removable === false ? (
            <Button
              size="sm"
              variant="outline"
              className="invisible h-6 w-6 p-0 text-[11px] pointer-events-none"
              tabIndex={-1}
              aria-hidden="true"
            >
              x
            </Button>
          ) : (
            <Button
              size="sm"
              variant="outline"
              className="h-6 w-6 p-0 text-[11px]"
              onClick={() => onRemove(node.id)}
              title="Remove"
            >
              x
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

function RenderNodeTree({
  nodes,
  depth,
  actionLayout,
  onEdit,
  onRemove,
}: {
  nodes: PromptEditorNode[];
  depth: number;
  actionLayout: GroupActionLayout;
  onEdit: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  if (nodes.length === 0) {
    return null;
  }

  return (
    <SortableContext items={nodes.map((n) => n.id)} strategy={verticalListSortingStrategy}>
      <div className="space-y-2">
        {nodes.map((node) => (
          <div key={node.id} className={depth > 0 ? "ml-4 border-l pl-2" : ""}>
            <SortableNodeRow
              node={node}
              actionLayout={actionLayout}
              onEdit={onEdit}
              onRemove={onRemove}
            />
            {node.children?.length ? (
              <RenderNodeTree
                nodes={node.children}
                depth={depth + 1}
                actionLayout={actionLayout}
                onEdit={onEdit}
                onRemove={onRemove}
              />
            ) : null}
          </div>
        ))}
      </div>
    </SortableContext>
  );
}

function FullHeightPromptEditor({
  node,
  onSave,
}: {
  node: PromptEditorNode;
  onSave: (content: SystemMessageItem) => void;
}) {
  const monacoTheme = useMonacoTheme();
  const [content, setContent] = useState(() => contentToPlainText(node.content));
  const [promptType, setPromptType] = useState<"text" | "file">(() => {
    if (isContentRef(node.content)) return "file";
    return "text";
  });

  const editorRef = useRef<Monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorationsRef = useRef<Monaco.editor.IEditorDecorationsCollection | null>(null);

  const handleSave = () => {
    if (promptType === "file") {
      onSave({ $ref: content, type: "text" });
      return;
    }
    onSave(content);
  };

  const updateDecorations = useCallback((editor: Monaco.editor.IStandaloneCodeEditor) => {
    const model = editor.getModel();
    if (!model) return;

    const text = model.getValue();
    const decorations: Monaco.editor.IModelDeltaDecoration[] = [];

    const expressionRegex = /\{\{[\s\S]*?\}\}/g;
    let match: RegExpExecArray | null;
    while ((match = expressionRegex.exec(text)) !== null) {
      const startPos = model.getPositionAt(match.index);
      const endPos = model.getPositionAt(match.index + match[0].length);

      decorations.push({
        range: {
          startLineNumber: startPos.lineNumber,
          startColumn: startPos.column,
          endLineNumber: endPos.lineNumber,
          endColumn: endPos.column,
        },
        options: {
          inlineClassName: "jinja-expression-decoration",
          hoverMessage: { value: "**Jinja2 Variable**\n\nThis will be replaced at runtime." },
        },
      });
    }

    const controlRegex = /\{%[\s\S]*?%\}/g;
    while ((match = controlRegex.exec(text)) !== null) {
      const startPos = model.getPositionAt(match.index);
      const endPos = model.getPositionAt(match.index + match[0].length);
      const lower = match[0].toLowerCase();

      let className = "jinja-control-decoration";
      let hoverMessage = "**Jinja2 Control Block**";
      if (lower.includes("if") || lower.includes("else") || lower.includes("endif")) {
        className = "jinja-conditional-decoration";
        hoverMessage = "**Jinja2 Conditional**";
      } else if (lower.includes("for") || lower.includes("endfor")) {
        className = "jinja-loop-decoration";
        hoverMessage = "**Jinja2 Loop**";
      }

      decorations.push({
        range: {
          startLineNumber: startPos.lineNumber,
          startColumn: startPos.column,
          endLineNumber: endPos.lineNumber,
          endColumn: endPos.column,
        },
        options: {
          inlineClassName: className,
          hoverMessage: { value: hoverMessage },
        },
      });
    }

    if (decorationsRef.current) {
      decorationsRef.current.set(decorations);
    } else {
      decorationsRef.current = editor.createDecorationsCollection(decorations);
    }
  }, []);

  const handleEditorMount = useCallback(
    (editor: Monaco.editor.IStandaloneCodeEditor) => {
      editorRef.current = editor;
      const styleId = "jinja-decoration-styles";
      if (!document.getElementById(styleId)) {
        const style = document.createElement("style");
        style.id = styleId;
        style.textContent = `
          .jinja-expression-decoration {
            background-color: rgba(139, 92, 246, 0.35);
            border-radius: 3px;
            box-shadow: 0 0 0 1px rgba(139, 92, 246, 0.6);
          }
          .jinja-conditional-decoration {
            background-color: rgba(245, 158, 11, 0.35);
            border-radius: 3px;
            box-shadow: 0 0 0 1px rgba(245, 158, 11, 0.6);
          }
          .jinja-loop-decoration {
            background-color: rgba(6, 182, 212, 0.35);
            border-radius: 3px;
            box-shadow: 0 0 0 1px rgba(6, 182, 212, 0.6);
          }
          .jinja-control-decoration {
            background-color: rgba(156, 163, 175, 0.35);
            border-radius: 3px;
            box-shadow: 0 0 0 1px rgba(156, 163, 175, 0.6);
          }
        `;
        document.head.appendChild(style);
      }

      updateDecorations(editor);
      editor.onDidChangeModelContent(() => {
        updateDecorations(editor);
      });
    },
    [updateDecorations]
  );

  useEffect(() => {
    if (editorRef.current) {
      updateDecorations(editorRef.current);
    }
  }, [content, updateDecorations]);

  return (
    <div className="flex-1 flex flex-col min-h-0 overflow-hidden">
      <div className="flex items-center gap-2 p-3 border-b bg-muted/30">
        <span
          className={`px-1.5 py-0.5 rounded text-[10px] font-medium text-white ${getBadgeClass(node.badge)}`}
        >
          {getBadgeLabel(node.badge)}
        </span>
        <select
          className="text-xs rounded border bg-background px-2 py-1"
          value={promptType}
          onChange={(e) => setPromptType(e.target.value as typeof promptType)}
        >
          <option value="text">Text / Jinja2</option>
          <option value="file">File Reference</option>
        </select>
        <div className="flex-1" />
        <Button size="sm" variant="default" className="h-7 px-3 text-xs" onClick={handleSave}>
          Done
        </Button>
      </div>

      {promptType === "file" ? (
        <div className="p-4">
          <Label className="text-xs mb-2 block">File Path</Label>
          <input
            className="w-full rounded border bg-background px-3 py-2 text-sm font-mono"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="prompts/system_prompt.txt"
          />
        </div>
      ) : (
        <div className="flex-1 min-h-0">
          <Editor
            height="100%"
            language="plaintext"
            theme={monacoTheme}
            value={content}
            onChange={(value) => setContent(value ?? "")}
            onMount={handleEditorMount}
            options={{
              minimap: { enabled: true, scale: 1 },
              fontSize: 14,
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              automaticLayout: true,
              wordWrap: "on",
              padding: { top: 16, bottom: 16 },
              folding: true,
              glyphMargin: true,
              lineDecorationsWidth: 10,
              lineNumbersMinChars: 3,
              renderLineHighlight: "all",
              cursorBlinking: "smooth",
              smoothScrolling: true,
            }}
          />
        </div>
      )}
    </div>
  );
}

function StateVariablesPanel({
  variables,
  onInsert,
}: {
  variables: StateVariable[];
  onInsert: (path: string) => void;
}) {
  return (
    <div className="h-full flex flex-col">
      <div className="p-3 border-b">
        <h3 className="text-sm font-semibold">State Variables</h3>
        <p className="text-xs text-muted-foreground mt-1">Click to copy Jinja2 reference</p>
      </div>
      <div className="flex-1 overflow-auto p-2 space-y-1">
        {variables.length === 0 ? (
          <p className="text-xs text-muted-foreground p-2">No state variables available</p>
        ) : (
          variables.map((v) => (
            <button
              key={v.path}
              type="button"
              className="w-full text-left px-2 py-1.5 rounded hover:bg-muted transition-colors"
              onClick={() => onInsert(v.path)}
              title={`Click to copy: {{ ${v.path} }}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono truncate">{v.key}</span>
                <span className="text-[10px] text-muted-foreground">{v.type}</span>
              </div>
              <p className="text-[10px] text-muted-foreground font-mono truncate">{v.path}</p>
            </button>
          ))
        )}
      </div>
    </div>
  );
}

export function PromptEditor({
  open,
  onOpenChange,
  stateVariables,
  groups,
  onSave,
}: PromptEditorProps) {
  const [draftGroups, setDraftGroups] = useState<PromptEditorGroup[]>(() => cloneGroups(groups));
  const [editingId, setEditingId] = useState<string | null>(null);

  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (!open) return;
    setDraftGroups(cloneGroups(groups));
    setEditingId(null);
  }, [open, groups]);
  /* eslint-enable react-hooks/set-state-in-effect */

  const nodeLocations = useMemo(() => collectNodeLocations(draftGroups), [draftGroups]);

  const editingNode: EditableNode | null = (() => {
    if (!editingId) return null;
    for (const group of draftGroups) {
      const found = findNodeById(group.nodes, editingId);
      if (found) {
        return { groupId: group.id, node: found };
      }
    }
    return null;
  })();

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  const handleInsertVariable = useCallback((path: string) => {
    const reference = `{{ ${path} }}`;
    navigator.clipboard.writeText(reference);
  }, []);

  const handleAddNode = useCallback((groupId: string, action: PromptEditorGroupAddAction) => {
    const created = action.createNode();
    const nextNode = {
      ...created,
      id: created.id || generateId(),
      children: created.children ? cloneNodes(created.children) : undefined,
    };

    setDraftGroups((prev) =>
      prev.map((group) => {
        if (group.id !== groupId) return group;
        return {
          ...group,
          nodes: [...group.nodes, nextNode],
        };
      })
    );
  }, []);

  const handleRemoveNode = useCallback((id: string) => {
    setDraftGroups((prev) =>
      prev.map((group) => {
        const result = removeNode(group.nodes, id);
        if (!result.removed) return group;
        return {
          ...group,
          nodes: result.nodes,
        };
      })
    );
    if (editingId === id) {
      setEditingId(null);
    }
  }, [editingId]);

  const handleNodeContentSave = useCallback(
    (content: SystemMessageItem) => {
      if (!editingNode) return;
      setDraftGroups((prev) =>
        prev.map((group) => {
          if (group.id !== editingNode.groupId) return group;
          return {
            ...group,
            nodes: updateNodeContent(group.nodes, editingNode.node.id, content),
          };
        })
      );
      setEditingId(null);
    },
    [editingNode]
  );

  const handleDragEnd = useCallback(
    (event: DragEndEvent) => {
      const { active, over } = event;
      if (!over || active.id === over.id) return;

      const source = nodeLocations.get(active.id as string);
      const target = nodeLocations.get(over.id as string);
      if (!source || !target) return;

      if (target.parentChain.includes(source.node.id) || target.parentId === source.node.id) {
        return;
      }

      const sameParent =
        source.groupId === target.groupId && source.parentId === target.parentId;

      const moveConfig = source.node.move || {};
      if (sameParent && moveConfig.canReorderWithinParent === false) {
        return;
      }
      if (!sameParent) {
        if (moveConfig.canMoveAcrossParents !== true) {
          return;
        }
        if (
          moveConfig.allowedTargetParentIds &&
          !moveConfig.allowedTargetParentIds.includes(target.parentId)
        ) {
          return;
        }
      }

      setDraftGroups((prev) => {
        const next = cloneGroups(prev);
        const sourceGroup = next.find((g) => g.id === source.groupId);
        const targetGroup = next.find((g) => g.id === target.groupId);
        if (!sourceGroup || !targetGroup) return prev;

        const removedFromSource = removeNode(sourceGroup.nodes, source.node.id);
        if (!removedFromSource.removed) return prev;
        sourceGroup.nodes = removedFromSource.nodes;

        let insertIndex = target.index;
        if (sameParent && source.index < target.index) {
          insertIndex = Math.max(0, target.index - 1);
        }

        targetGroup.nodes = insertNodeAtParent(
          targetGroup.nodes,
          target.parentId,
          removedFromSource.removed,
          insertIndex,
          getGroupRootId(targetGroup.id)
        );

        return next;
      });
    },
    [nodeLocations]
  );

  const handleSave = useCallback(() => {
    onSave(cloneGroups(draftGroups));
    onOpenChange(false);
  }, [draftGroups, onOpenChange, onSave]);

  return (
    <>
      <Dialog
        open={open}
        onOpenChange={(nextOpen) => {
          onOpenChange(nextOpen);
          if (!nextOpen) {
            setEditingId(null);
          }
        }}
      >
        <DialogContent size="full" className="h-[85vh] max-h-[85vh] flex flex-col p-0">
          <DialogHeader className="px-6 pt-6 pb-2 shrink-0">
            <DialogTitle>Edit Prompts</DialogTitle>
            <DialogDescription>
              Configure prompt groups and nested prompt nodes.
            </DialogDescription>
          </DialogHeader>

          <div className="flex-1 min-h-0 overflow-hidden">
            <div className="h-full overflow-auto p-4 space-y-6">
              <DndContext
                sensors={sensors}
                collisionDetection={closestCenter}
                onDragEnd={handleDragEnd}
              >
                {draftGroups.map((group) => (
                  <div key={group.id} className="rounded-md border bg-muted/20 p-3 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <Label className="text-sm font-medium">{group.title}</Label>
                        {group.description ? (
                          <p className="text-xs text-muted-foreground mt-1">{group.description}</p>
                        ) : null}
                      </div>
                      {group.addActions?.length ? (
                        <div className="flex items-center gap-1">
                          {group.addActions.map((action) => (
                            <Button
                              key={`${group.id}:${action.id}`}
                              size="sm"
                              variant="outline"
                              className="h-7 text-xs"
                              onClick={() => handleAddNode(group.id, action)}
                            >
                              {action.icon ? <span className="mr-1">{action.icon}</span> : null}
                              {action.label}
                            </Button>
                          ))}
                        </div>
                      ) : null}
                    </div>

                    <div className="space-y-2 min-h-[60px] rounded-md border border-dashed p-2">
                      {group.nodes.length === 0 ? (
                        <p className="text-xs text-muted-foreground text-center py-4">
                          No prompts in this group.
                        </p>
                      ) : (
                        <RenderNodeTree
                          nodes={group.nodes}
                          depth={0}
                          actionLayout={buildGroupActionLayout(group)}
                          onEdit={setEditingId}
                          onRemove={handleRemoveNode}
                        />
                      )}
                    </div>
                  </div>
                ))}
              </DndContext>
            </div>
          </div>

          <DialogFooter className="px-6 py-4 border-t">
            <Button
              variant="outline"
              onClick={() => {
                onOpenChange(false);
                setEditingId(null);
              }}
            >
              Cancel
            </Button>
            <Button onClick={handleSave}>Save Prompts</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!editingNode}
        onOpenChange={(nextOpen) => {
          if (!nextOpen) {
            setEditingId(null);
          }
        }}
      >
        <DialogContent size="full" className="h-[85vh] max-h-[85vh] flex flex-col p-0">
          <DialogHeader className="px-6 pt-6 pb-2 shrink-0">
            <DialogTitle>Edit Prompt</DialogTitle>
            <DialogDescription>
              Update prompt content and reference state variables while editing.
            </DialogDescription>
          </DialogHeader>

          {editingNode ? (
            <div className="flex-1 min-h-0 flex overflow-hidden">
              <div className="w-64 border-r bg-muted/30 shrink-0">
                <StateVariablesPanel
                  variables={stateVariables}
                  onInsert={handleInsertVariable}
                />
              </div>
              <FullHeightPromptEditor
                key={editingNode.node.id}
                node={editingNode.node}
                onSave={handleNodeContentSave}
              />
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
