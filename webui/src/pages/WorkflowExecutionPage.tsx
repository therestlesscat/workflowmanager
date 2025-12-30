/**
 * WorkflowExecutionPage - Main page for starting and running workflows.
 *
 * This page is workflow-agnostic - it renders whatever interactions
 * the server sends without knowing the specific workflow being executed.
 */

import { useState, useCallback, useEffect } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Loader2, Play, StopCircle, RefreshCw } from "lucide-react";
import { useWorkflowExecution } from "@/hooks/useWorkflowExecution";
import { ExecutionStatus } from "@/components/workflow/ExecutionStatus";
import { InteractionHost } from "@/components/workflow/interactions/InteractionHost";
import { api } from "@/lib/api";
import type { InteractionResponseData } from "@/lib/types";

interface StatusDisplayField {
  id: string;
  label: string;
  value: string;
}

type PageState = "start" | "running" | "completed" | "error";

interface WorkflowTemplate {
  template_name: string;
  template_id: string;
  last_updated: string;
  content_hash: string;
}

export function WorkflowExecutionPage() {
  // Form state
  const [projectName, setProjectName] = useState("");
  const [selectedTemplate, setSelectedTemplate] = useState<string>("");
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [isLoadingTemplates, setIsLoadingTemplates] = useState(true);
  const [isStarting, setIsStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  // Status display fields from workflow config
  const [statusDisplayFields, setStatusDisplayFields] = useState<StatusDisplayField[]>([]);

  // Fetch available templates on mount
  useEffect(() => {
    const fetchTemplates = async () => {
      try {
        const response = await api.listWorkflowTemplates();
        setTemplates(response.templates);
        // Auto-select first template if available
        if (response.templates.length > 0) {
          setSelectedTemplate(response.templates[0].template_name);
        }
      } catch (e) {
        console.error("Failed to fetch templates", e);
        setStartError("Failed to load workflow templates. Run a workflow via TUI first to create a template.");
      } finally {
        setIsLoadingTemplates(false);
      }
    };
    fetchTemplates();
  }, []);

  // Workflow execution hook
  const {
    workflowRunId,
    status,
    progress,
    error,
    currentInteraction,
    isProcessing,
    elapsedMs,
    lastMessage,
    startWorkflow,
    respond,
    cancel,
    reset,
  } = useWorkflowExecution();

  // Determine page state
  const pageState: PageState = (() => {
    if (!workflowRunId) return "start";
    if (status === "completed") return "completed";
    if (status === "error") return "error";
    return "running";
  })();

  // Fetch status display fields when workflow is running
  useEffect(() => {
    if (!workflowRunId || status === "completed" || status === "error") {
      return;
    }

    const fetchStatusDisplay = async () => {
      try {
        const response = await api.getStatusDisplay(workflowRunId);
        if (response.display_fields) {
          setStatusDisplayFields(response.display_fields);
        }
      } catch (e) {
        // Silently ignore - status display is optional
        console.debug("Failed to fetch status display", e);
      }
    };

    // Fetch immediately and then every 5 seconds
    fetchStatusDisplay();
    const interval = setInterval(fetchStatusDisplay, 5000);

    return () => clearInterval(interval);
  }, [workflowRunId, status]);

  // Handle workflow start
  const handleStart = useCallback(async () => {
    if (!projectName.trim()) {
      setStartError("Project name is required");
      return;
    }

    if (!selectedTemplate) {
      setStartError("Please select a workflow template");
      return;
    }

    setIsStarting(true);
    setStartError(null);

    try {
      await startWorkflow({
        project_name: projectName.trim(),
        workflow_template_name: selectedTemplate,
        force_new: false,
      });
    } catch (e) {
      setStartError((e as Error).message);
    } finally {
      setIsStarting(false);
    }
  }, [projectName, selectedTemplate, startWorkflow]);

  // Handle interaction response
  const handleInteractionSubmit = useCallback(
    async (response: InteractionResponseData) => {
      try {
        await respond(response);
      } catch (e) {
        console.error("Failed to submit response", e);
      }
    },
    [respond]
  );

  // Handle cancel
  const handleCancel = useCallback(async () => {
    await cancel();
  }, [cancel]);

  // Handle restart
  const handleRestart = useCallback(() => {
    reset();
    setStatusDisplayFields([]);
    setProjectName("");
  }, [reset]);

  // Render start form
  if (pageState === "start") {
    return (
      <div className="container mx-auto p-4 max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>Start Workflow</CardTitle>
            <CardDescription>
              Select a workflow template and enter a project name to start
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoadingTemplates ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                <span className="ml-2 text-muted-foreground">Loading templates...</span>
              </div>
            ) : templates.length === 0 ? (
              <Alert>
                <AlertDescription>
                  No workflow templates found. Run a workflow via TUI first to create a template that can be used here.
                </AlertDescription>
              </Alert>
            ) : (
              <>
                <div className="space-y-2">
                  <Label htmlFor="template">Workflow Template</Label>
                  <Select value={selectedTemplate} onValueChange={setSelectedTemplate}>
                    <SelectTrigger>
                      <SelectValue placeholder="Select a workflow template" />
                    </SelectTrigger>
                    <SelectContent>
                      {templates.map((template) => (
                        <SelectItem key={template.template_id} value={template.template_name}>
                          {template.template_name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-xs text-muted-foreground">
                    The workflow definition to execute
                  </p>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="project-name">Project Name</Label>
                  <Input
                    id="project-name"
                    placeholder="my-project-001"
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !isStarting) {
                        handleStart();
                      }
                    }}
                    disabled={isStarting}
                  />
                  <p className="text-xs text-muted-foreground">
                    A unique identifier for this workflow run
                  </p>
                </div>
              </>
            )}

            {startError && (
              <Alert variant="destructive">
                <AlertDescription>{startError}</AlertDescription>
              </Alert>
            )}

            <div className="flex gap-2">
              <Button
                onClick={handleStart}
                disabled={isStarting || isLoadingTemplates || templates.length === 0}
              >
                {isStarting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Starting...
                  </>
                ) : (
                  <>
                    <Play className="mr-2 h-4 w-4" />
                    Start Workflow
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  // Render running/completed/error state
  return (
    <div className="container mx-auto p-4">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left sidebar - Status */}
        <div className="lg:col-span-1 space-y-4">
          <ExecutionStatus
            status={status}
            progress={progress}
            isProcessing={isProcessing}
            elapsedMs={elapsedMs}
            lastMessage={lastMessage}
            error={error}
            statusDisplayFields={statusDisplayFields}
          />

          {/* Action buttons */}
          <div className="flex gap-2">
            {pageState === "running" && (
              <Button variant="outline" onClick={handleCancel} size="sm">
                <StopCircle className="mr-2 h-4 w-4" />
                Cancel
              </Button>
            )}
            {(pageState === "completed" || pageState === "error") && (
              <Button variant="outline" onClick={handleRestart} size="sm">
                <RefreshCw className="mr-2 h-4 w-4" />
                Start New
              </Button>
            )}
          </div>

          {/* Project info */}
          <Card>
            <CardContent className="pt-4">
              <div className="text-sm space-y-1">
                <div>
                  <span className="text-muted-foreground">Project: </span>
                  <span className="font-mono">{projectName}</span>
                </div>
                {workflowRunId && (
                  <div>
                    <span className="text-muted-foreground">Run ID: </span>
                    <span className="font-mono text-xs">{workflowRunId}</span>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Main content - Interaction or completion */}
        <div className="lg:col-span-2">
          {pageState === "running" && currentInteraction && (
            <Card>
              <CardContent className="pt-6">
                <InteractionHost
                  request={currentInteraction}
                  onSubmit={handleInteractionSubmit}
                  disabled={isProcessing}
                />
              </CardContent>
            </Card>
          )}

          {pageState === "running" && !currentInteraction && isProcessing && (
            <Card>
              <CardContent className="pt-6">
                <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
                  <Loader2 className="h-8 w-8 animate-spin mb-4" />
                  <p>Processing...</p>
                  {lastMessage && (
                    <p className="text-sm mt-2">{lastMessage}</p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}

          {pageState === "completed" && (
            <Card>
              <CardContent className="pt-6">
                <div className="flex flex-col items-center justify-center py-12">
                  <div className="h-12 w-12 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center mb-4">
                    <svg
                      className="h-6 w-6 text-green-600 dark:text-green-400"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M5 13l4 4L19 7"
                      />
                    </svg>
                  </div>
                  <h3 className="text-lg font-semibold">Workflow Completed</h3>
                  <p className="text-muted-foreground mt-1">
                    All steps have been executed successfully
                  </p>
                </div>
              </CardContent>
            </Card>
          )}

          {pageState === "error" && (
            <Card>
              <CardContent className="pt-6">
                <div className="flex flex-col items-center justify-center py-12">
                  <div className="h-12 w-12 rounded-full bg-red-100 dark:bg-red-900 flex items-center justify-center mb-4">
                    <svg
                      className="h-6 w-6 text-red-600 dark:text-red-400"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M6 18L18 6M6 6l12 12"
                      />
                    </svg>
                  </div>
                  <h3 className="text-lg font-semibold">Workflow Error</h3>
                  {error && (
                    <p className="text-muted-foreground mt-1 text-center max-w-md">
                      {error}
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
