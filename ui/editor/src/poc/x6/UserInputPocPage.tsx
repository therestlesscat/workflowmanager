import { useEffect, useRef, useState } from "react";
import { Graph, type Node } from "@antv/x6";
import { userSelectNodeLabel } from "@/modules/user-select/presentation";
import { UserSelectModuleEditor } from "@/modules/user-select/UserSelectModuleEditor";
import { validateUserSelectModule } from "@/modules/user-select/types";
import { UserSelectRuntimePanel } from "@/runtime/UserSelectRuntimePanel";
import { useVirtualUserSelectRuntime } from "@/runtime/useVirtualUserSelectRuntime";

export function X6UserInputPocPage() {
  const runtime = useVirtualUserSelectRuntime();
  const modules = runtime.modules;
  const containerRef = useRef<HTMLDivElement>(null);
  const [selectedModuleName, setSelectedModuleName] = useState<string>(modules[0]?.name);
  const [previewOpen, setPreviewOpen] = useState(false);
  const selectedModule = modules.find((module) => module.name === selectedModuleName);
  const selectedIssues = selectedModule ? validateUserSelectModule(selectedModule) : [];

  useEffect(() => {
    if (!containerRef.current) return;

    const graph = new Graph({
      container: containerRef.current,
      background: { color: "transparent" },
      grid: { visible: true, size: 20 },
      panning: true,
      mousewheel: { enabled: true, modifiers: ["ctrl", "meta"] },
    });

    const stepGroup = graph.addNode({
      id: "x6-step-group",
      shape: "rect",
      x: 32,
      y: 32,
      width: 1040,
      height: 640,
      label: "user_input | Step 1",
      attrs: {
        body: {
          stroke: "var(--border)",
          fill: "var(--card)",
          rx: 12,
          ry: 12,
        },
        label: {
          fill: "var(--foreground)",
          textAnchor: "start",
          textVerticalAnchor: "top",
          refX: 12,
          refY: 10,
        },
      },
    });

    const rootNodes: Node[] = [];

    modules.forEach((module, moduleIndex) => {
      const moduleRoot = graph.addNode({
        id: `x6-module-root-${moduleIndex}`,
        shape: "rect",
        x: 52 + moduleIndex * 480,
        y: 88,
        width: 430,
        height: 200,
        label: `${userSelectNodeLabel(module)}\nstate: ${runtime.runStateByModule[module.name] || "idle"}`,
        attrs: {
          body: {
            stroke:
              module.name === selectedModuleName ? "var(--ring)" : "var(--border)",
            strokeWidth: module.name === selectedModuleName ? 2 : 1,
            fill: "var(--muted)",
            rx: 10,
            ry: 10,
          },
          label: {
            fill: "var(--foreground)",
            fontSize: 12,
            textAnchor: "start",
            textVerticalAnchor: "top",
            refX: 12,
            refY: 12,
          },
        },
      });

      moduleRoot.setData({ moduleName: module.name });
      stepGroup.addChild(moduleRoot);
      rootNodes.push(moduleRoot);

      if (moduleIndex > 0) {
        graph.addEdge({
          source: { cell: `x6-module-root-${moduleIndex - 1}` },
          target: { cell: `x6-module-root-${moduleIndex}` },
          attrs: {
            line: {
              stroke: "var(--foreground)",
              strokeWidth: 1.2,
              targetMarker: { name: "classic", size: 7 },
            },
          },
          labels: [{ attrs: { label: { text: "step flow", fill: "var(--foreground)" } } }],
        });
      }
    });

    graph.on("node:click", ({ node }) => {
      const moduleName = node.getData<{ moduleName?: string }>()?.moduleName;
      if (moduleName) {
        setSelectedModuleName(moduleName);
      }
    });

    graph.centerContent();

    return () => graph.dispose();
  }, [modules, selectedModuleName, runtime.runStateByModule]);

  return (
    <div className="h-full min-h-0 flex flex-col bg-background text-foreground">
      <header className="flex items-center justify-between border-b p-3">
        <div>
          <h1 className="text-lg font-semibold">X6 User Input PoC</h1>
          <p className="text-xs text-muted-foreground">
            `user.select` nodes show module summaries and shared runtime panel.
          </p>
        </div>
        <button
          className="rounded border bg-card px-3 py-1.5 text-xs"
          onClick={() => setPreviewOpen(true)}
          type="button"
        >
          Open Runtime Preview
        </button>
      </header>

      <div className="grid flex-1 min-h-0 grid-cols-[1fr_420px] grid-rows-[minmax(0,1fr)]">
        <div className="min-h-0 overflow-hidden border-r p-2">
          <div className="x6-canvas h-full w-full rounded-md border" ref={containerRef} />
        </div>
        <aside className="min-h-0 overflow-auto p-3">
          {selectedModule ? (
            <>
              <h2 className="mb-3 text-sm font-semibold">Module Parameters</h2>
              <div className="rounded border bg-card p-3">
                <UserSelectModuleEditor
                  onChange={(nextModule) => {
                    runtime.updateModule(selectedModule.name, nextModule);
                    if (nextModule.name !== selectedModule.name) {
                      setSelectedModuleName(nextModule.name);
                    }
                  }}
                  value={selectedModule}
                />
                <section className="mt-3 rounded border bg-background p-2">
                  <h3 className="text-xs font-semibold">Validation</h3>
                  {selectedIssues.length ? (
                    <ul className="mt-2 space-y-1 text-xs text-destructive">
                      {selectedIssues.map((issue) => (
                        <li key={issue}>- {issue}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-xs text-emerald-600">No validation issues.</p>
                  )}
                </section>
              </div>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">Select a module node to edit.</p>
          )}
        </aside>
      </div>

      {previewOpen ? (
        <div className="fixed inset-0 z-50 bg-black/40 p-6">
          <div className="mx-auto flex h-full max-w-4xl min-h-0 flex-col rounded-lg border bg-background">
            <div className="flex items-center justify-between border-b p-3">
              <h2 className="text-sm font-semibold">X6 Runtime Preview</h2>
              <button
                className="rounded border bg-card px-2 py-1 text-xs"
                onClick={() => setPreviewOpen(false)}
                type="button"
              >
                Close
              </button>
            </div>
            <div className="flex-1 min-h-0 overflow-hidden">
              <UserSelectRuntimePanel
                controller={runtime}
                modules={modules}
                selectedModuleName={selectedModuleName}
                onSelectModule={setSelectedModuleName}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
