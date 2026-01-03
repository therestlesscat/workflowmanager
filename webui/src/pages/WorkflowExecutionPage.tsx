/**
 * WorkflowExecutionPage - Main page for starting and running workflows.
 *
 * This page is workflow-agnostic - it renders whatever interactions
 * the server sends without knowing the specific workflow being executed.
 */

import { useState, useCallback, useEffect, useRef } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Play, StopCircle, RefreshCw, Upload, FileJson, Archive, History, Clock, CheckCircle2, XCircle, AlertCircle, Pause, ChevronDown } from "lucide-react";
import { VersionDiffDialog } from "@/components/workflow/start/VersionDiffDialog";
import { useWorkflowExecution } from "@/hooks/useWorkflowExecution";
import { ExecutionStatus } from "@/components/workflow/state/ExecutionStatus";
import { InteractionHost } from "@/components/workflow/interactions/InteractionHost";
import { WorkflowStateProvider } from "@/contexts/WorkflowStateContext";
import { api } from "@/lib/api";
import type { InteractionResponseData } from "@/lib/types";
import JSZip from "jszip";

interface StatusDisplayField {
  id: string;
  label: string;
  value: string;
}

type PageState = "start" | "running" | "completed" | "error";
type WorkflowSource = "template" | "upload" | "runs";
type UploadedFileType = "json" | "zip" | null;

interface WorkflowTemplate {
  template_name: string;
  template_id: string;
  last_updated: string;
  content_hash: string;
}

interface WorkflowRun {
  workflow_run_id: string;
  project_name: string;
  workflow_name: string;
  status: string;
  current_step: string | null;
  current_step_name: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export function WorkflowExecutionPage() {
  // Form state
  const [projectName, setProjectName] = useState("");
  const [workflowSource, setWorkflowSource] = useState<WorkflowSource>("upload");

  // Template selection state
  const [selectedTemplate, setSelectedTemplate] = useState<string>("");
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [isLoadingTemplates, setIsLoadingTemplates] = useState(true);

  // Workflow runs state
  const [workflowRuns, setWorkflowRuns] = useState<WorkflowRun[]>([]);
  const [isLoadingRuns, setIsLoadingRuns] = useState(true);

  // Expanded run state (for "resume with update" feature)
  const [expandedRunId, setExpandedRunId] = useState<string | null>(null);
  const [runUploadedFile, setRunUploadedFile] = useState<File | null>(null);
  const [runUploadedFileType, setRunUploadedFileType] = useState<UploadedFileType>(null);
  const [runUploadedContent, setRunUploadedContent] = useState<string | null>(null);
  const [runZipJsonFiles, setRunZipJsonFiles] = useState<string[]>([]);
  const [runEntryPoint, setRunEntryPoint] = useState<string>("");
  const [isProcessingRunFile, setIsProcessingRunFile] = useState(false);
  const [isResumingWithUpdate, setIsResumingWithUpdate] = useState(false);
  const [isRunDragging, setIsRunDragging] = useState(false);
  const runFileInputRef = useRef<HTMLInputElement>(null);

  // File upload state
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [uploadedFileType, setUploadedFileType] = useState<UploadedFileType>(null);
  const [uploadedContent, setUploadedContent] = useState<string | null>(null); // base64 for zip, JSON string for json
  const [zipJsonFiles, setZipJsonFiles] = useState<string[]>([]); // .json files at root of zip
  const [entryPoint, setEntryPoint] = useState<string>("");
  const [isProcessingFile, setIsProcessingFile] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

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
        // Don't show error - templates are optional if uploading
      } finally {
        setIsLoadingTemplates(false);
      }
    };
    fetchTemplates();
  }, []);

  // Fetch workflow runs on mount
  useEffect(() => {
    const fetchWorkflowRuns = async () => {
      try {
        const response = await api.listWorkflowRuns(50);
        setWorkflowRuns(response.workflows);
      } catch (e) {
        console.error("Failed to fetch workflow runs", e);
      } finally {
        setIsLoadingRuns(false);
      }
    };
    fetchWorkflowRuns();
  }, []);

  // Drag state
  const [isDragging, setIsDragging] = useState(false);

  // Process uploaded file (shared by input and drag/drop)
  const processFile = useCallback(async (file: File) => {
    setStartError(null);
    setIsProcessingFile(true);
    setUploadedFile(file);
    setZipJsonFiles([]);
    setEntryPoint("");

    try {
      if (file.name.endsWith(".json")) {
        // JSON file - read as text
        const text = await file.text();
        // Validate it's valid JSON
        JSON.parse(text);
        setUploadedFileType("json");
        setUploadedContent(text);
      } else if (file.name.endsWith(".zip")) {
        // ZIP file - read and find root .json files
        const arrayBuffer = await file.arrayBuffer();
        const zip = await JSZip.loadAsync(arrayBuffer);

        // Collect all file paths (normalize to forward slashes)
        const allFiles: string[] = [];
        zip.forEach((relativePath, zipEntry) => {
          if (!zipEntry.dir) {
            const normalizedPath = relativePath.replace(/\\/g, "/");
            allFiles.push(normalizedPath);
          }
        });

        // Find .json files at root level (no "/" in path)
        let rootJsonFiles = allFiles.filter(
          (path) => path.endsWith(".json") && !path.includes("/")
        );

        // If no root json files, check if zip has a single parent folder wrapping everything
        if (rootJsonFiles.length === 0 && allFiles.length > 0) {
          const firstFile = allFiles[0];
          const firstSlashIndex = firstFile.indexOf("/");
          if (firstSlashIndex > 0) {
            const possiblePrefix = firstFile.substring(0, firstSlashIndex + 1);
            const allSharePrefix = allFiles.every((f) => f.startsWith(possiblePrefix));

            if (allSharePrefix) {
              // Find json files at first level inside this parent folder
              // Keep the full path (with prefix) so server can find the file
              rootJsonFiles = allFiles.filter((path) => {
                const relPath = path.substring(possiblePrefix.length);
                return relPath.endsWith(".json") && !relPath.includes("/");
              });
            }
          }
        }

        // Convert to base64
        const base64 = btoa(
          new Uint8Array(arrayBuffer).reduce((data, byte) => data + String.fromCharCode(byte), "")
        );

        setUploadedFileType("zip");
        setUploadedContent(base64);
        setZipJsonFiles(rootJsonFiles);

        // Auto-select if only one json file
        if (rootJsonFiles.length === 1) {
          setEntryPoint(rootJsonFiles[0]);
        }
      } else {
        throw new Error("Please upload a .json or .zip file");
      }
    } catch (err) {
      setStartError((err as Error).message);
      setUploadedFile(null);
      setUploadedFileType(null);
      setUploadedContent(null);
    } finally {
      setIsProcessingFile(false);
    }
  }, []);

  // Handle file input change
  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processFile(file);
    }
  }, [processFile]);

  // Drag and drop handlers
  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    const file = e.dataTransfer.files[0];
    if (file) {
      processFile(file);
    }
  }, [processFile]);

  // Clear uploaded file
  const clearUploadedFile = useCallback(() => {
    setUploadedFile(null);
    setUploadedFileType(null);
    setUploadedContent(null);
    setZipJsonFiles([]);
    setEntryPoint("");
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }, []);

  // Process uploaded file for run update (reuses same logic as main upload)
  const processRunFile = useCallback(async (file: File) => {
    setStartError(null);
    setIsProcessingRunFile(true);
    setRunUploadedFile(file);
    setRunZipJsonFiles([]);
    setRunEntryPoint("");

    try {
      if (file.name.endsWith(".json")) {
        const text = await file.text();
        JSON.parse(text); // Validate JSON
        setRunUploadedFileType("json");
        setRunUploadedContent(text);
      } else if (file.name.endsWith(".zip")) {
        const arrayBuffer = await file.arrayBuffer();
        const zip = await JSZip.loadAsync(arrayBuffer);

        const allFiles: string[] = [];
        zip.forEach((relativePath, zipEntry) => {
          if (!zipEntry.dir) {
            allFiles.push(relativePath.replace(/\\/g, "/"));
          }
        });

        let rootJsonFiles = allFiles.filter(
          (path) => path.endsWith(".json") && !path.includes("/")
        );

        if (rootJsonFiles.length === 0 && allFiles.length > 0) {
          const firstFile = allFiles[0];
          const firstSlashIndex = firstFile.indexOf("/");
          if (firstSlashIndex > 0) {
            const possiblePrefix = firstFile.substring(0, firstSlashIndex + 1);
            const allSharePrefix = allFiles.every((f) => f.startsWith(possiblePrefix));
            if (allSharePrefix) {
              rootJsonFiles = allFiles.filter((path) => {
                const relPath = path.substring(possiblePrefix.length);
                return relPath.endsWith(".json") && !relPath.includes("/");
              });
            }
          }
        }

        const base64 = btoa(
          new Uint8Array(arrayBuffer).reduce((data, byte) => data + String.fromCharCode(byte), "")
        );

        setRunUploadedFileType("zip");
        setRunUploadedContent(base64);
        setRunZipJsonFiles(rootJsonFiles);

        if (rootJsonFiles.length === 1) {
          setRunEntryPoint(rootJsonFiles[0]);
        }
      } else {
        throw new Error("Please upload a .json or .zip file");
      }
    } catch (err) {
      setStartError((err as Error).message);
      setRunUploadedFile(null);
      setRunUploadedFileType(null);
      setRunUploadedContent(null);
    } finally {
      setIsProcessingRunFile(false);
    }
  }, []);

  // Handle file input change for run update
  const handleRunFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processRunFile(file);
    }
  }, [processRunFile]);

  // Clear run upload state
  const clearRunUpload = useCallback(() => {
    setRunUploadedFile(null);
    setRunUploadedFileType(null);
    setRunUploadedContent(null);
    setRunZipJsonFiles([]);
    setRunEntryPoint("");
    if (runFileInputRef.current) {
      runFileInputRef.current.value = "";
    }
  }, []);

  // Toggle run expansion
  const toggleRunExpand = useCallback((runId: string) => {
    if (expandedRunId === runId) {
      setExpandedRunId(null);
      clearRunUpload();
    } else {
      setExpandedRunId(runId);
      clearRunUpload();
    }
  }, [expandedRunId, clearRunUpload]);

  // Drag and drop handlers for run upload
  const handleRunDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsRunDragging(true);
  }, []);

  const handleRunDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsRunDragging(false);
  }, []);

  const handleRunDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsRunDragging(false);

    const file = e.dataTransfer.files[0];
    if (file) {
      processRunFile(file);
    }
  }, [processRunFile]);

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
    resumeWorkflow,
    respond,
    cancel,
    reset,
    // Version confirmation
    versionConfirmation,
    confirmVersionAndStart,
    cancelVersionConfirmation,
  } = useWorkflowExecution();

  // Track loading state for version confirmation
  const [isConfirmingVersion, setIsConfirmingVersion] = useState(false);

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

    if (workflowSource === "template") {
      if (!selectedTemplate) {
        setStartError("Please select a workflow template");
        return;
      }
    } else {
      // Upload mode
      if (!uploadedContent) {
        setStartError("Please upload a workflow file");
        return;
      }
      if (uploadedFileType === "zip" && !entryPoint.trim()) {
        setStartError("Please select or enter an entry point for the zip file");
        return;
      }
    }

    setIsStarting(true);
    setStartError(null);

    try {
      if (workflowSource === "template") {
        await startWorkflow({
          project_name: projectName.trim(),
          workflow_template_name: selectedTemplate,
          force_new: false,
        });
      } else {
        // Upload mode
        if (uploadedFileType === "json") {
          // Send parsed JSON object
          const jsonContent = JSON.parse(uploadedContent!);
          await startWorkflow({
            project_name: projectName.trim(),
            workflow_content: jsonContent,
            force_new: false,
          });
        } else {
          // Send base64 zip with entry point
          await startWorkflow({
            project_name: projectName.trim(),
            workflow_content: uploadedContent!,
            workflow_entry_point: entryPoint.trim(),
            force_new: false,
          });
        }
      }
    } catch (e) {
      setStartError((e as Error).message);
    } finally {
      setIsStarting(false);
    }
  }, [projectName, workflowSource, selectedTemplate, uploadedContent, uploadedFileType, entryPoint, startWorkflow]);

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
    clearUploadedFile();
  }, [reset, clearUploadedFile]);

  // Handle version confirmation
  const handleConfirmVersion = useCallback(async () => {
    setIsConfirmingVersion(true);
    try {
      await confirmVersionAndStart();
    } catch (e) {
      setStartError((e as Error).message);
    } finally {
      setIsConfirmingVersion(false);
    }
  }, [confirmVersionAndStart]);

  // Handle version confirmation cancel
  const handleCancelVersion = useCallback(() => {
    cancelVersionConfirmation();
  }, [cancelVersionConfirmation]);

  // Handle resume with updated template
  const handleResumeWithUpdate = useCallback(async (run: WorkflowRun) => {
    if (!runUploadedContent) {
      setStartError("Please upload a workflow file");
      return;
    }
    if (runUploadedFileType === "zip" && !runEntryPoint.trim()) {
      setStartError("Please select or enter an entry point for the zip file");
      return;
    }

    setIsResumingWithUpdate(true);
    setStartError(null);

    try {
      if (runUploadedFileType === "json") {
        const jsonContent = JSON.parse(runUploadedContent);
        await startWorkflow({
          project_name: run.project_name,
          workflow_content: jsonContent,
          force_new: false,
        });
      } else {
        await startWorkflow({
          project_name: run.project_name,
          workflow_content: runUploadedContent,
          workflow_entry_point: runEntryPoint.trim(),
          force_new: false,
        });
      }
      // Clear state on success
      setExpandedRunId(null);
      clearRunUpload();
    } catch (e) {
      setStartError((e as Error).message);
    } finally {
      setIsResumingWithUpdate(false);
    }
  }, [runUploadedContent, runUploadedFileType, runEntryPoint, startWorkflow, clearRunUpload]);

  // Check if start button should be disabled
  const isStartDisabled = (() => {
    if (isStarting || isProcessingFile) return true;
    if (!projectName.trim()) return true;
    if (workflowSource === "template") {
      return !selectedTemplate;
    } else {
      if (!uploadedContent) return true;
      if (uploadedFileType === "zip" && !entryPoint.trim()) return true;
      return false;
    }
  })();

  // Render start form
  if (pageState === "start") {
    return (
      <div className="container mx-auto p-4 max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>Start Workflow</CardTitle>
            <CardDescription>
              Upload a workflow file or select an existing template
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Tabs value={workflowSource} onValueChange={(v) => setWorkflowSource(v as WorkflowSource)}>
              <TabsList className="grid w-full grid-cols-3">
                <TabsTrigger value="upload" className="flex items-center gap-2">
                  <Upload className="h-4 w-4" />
                  Upload
                </TabsTrigger>
                <TabsTrigger value="template" className="flex items-center gap-2">
                  <FileJson className="h-4 w-4" />
                  Template
                </TabsTrigger>
                <TabsTrigger value="runs" className="flex items-center gap-2">
                  <History className="h-4 w-4" />
                  History
                </TabsTrigger>
              </TabsList>

              {/* Upload Tab */}
              <TabsContent value="upload" className="space-y-4 mt-4">
                {/* File dropzone */}
                {!uploadedFile ? (
                  <div
                    className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                      isDragging
                        ? "border-primary bg-primary/5"
                        : "border-muted-foreground/25 hover:border-muted-foreground/50"
                    }`}
                    onClick={() => fileInputRef.current?.click()}
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".json,.zip"
                      onChange={handleFileSelect}
                      className="hidden"
                    />
                    <div className="flex flex-col items-center gap-2">
                      <Upload className={`h-10 w-10 ${isDragging ? "text-primary" : "text-muted-foreground"}`} />
                      <p className="font-medium">
                        {isDragging ? "Drop file here" : "Drag & drop or click to upload"}
                      </p>
                      <p className="text-sm text-muted-foreground">
                        .json (resolved workflow) or .zip (workflow folder)
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {/* File info */}
                    <div className="flex items-center gap-3 p-4 rounded-lg border bg-muted/30">
                      {uploadedFileType === "zip" ? (
                        <Archive className="h-8 w-8 text-muted-foreground" />
                      ) : (
                        <FileJson className="h-8 w-8 text-muted-foreground" />
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="font-medium truncate">{uploadedFile.name}</p>
                        <p className="text-sm text-muted-foreground">
                          {uploadedFileType === "zip" ? "ZIP Archive" : "JSON File"}
                          {uploadedFileType === "zip" && zipJsonFiles.length > 0 && (
                            <span> • {zipJsonFiles.length} JSON file(s) at root</span>
                          )}
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={clearUploadedFile}
                        disabled={isStarting}
                      >
                        Change
                      </Button>
                    </div>

                    {/* Entry point selection for zip files */}
                    {uploadedFileType === "zip" && (
                      <div className="space-y-2">
                        <Label htmlFor="entry-point">Entry Point (main workflow file)</Label>
                        <Input
                          id="entry-point"
                          list="json-files-list"
                          placeholder="e.g., workflow.json"
                          value={entryPoint}
                          onChange={(e) => setEntryPoint(e.target.value)}
                          disabled={isStarting}
                        />
                        {zipJsonFiles.length > 0 && (
                          <datalist id="json-files-list">
                            {zipJsonFiles.map((file) => (
                              <option key={file} value={file} />
                            ))}
                          </datalist>
                        )}
                        <p className="text-xs text-muted-foreground">
                          {zipJsonFiles.length > 0
                            ? "Select from detected files or type a custom path"
                            : "Enter the path to the main workflow file"}
                        </p>
                      </div>
                    )}
                  </div>
                )}

                {isProcessingFile && (
                  <div className="flex items-center justify-center py-4">
                    <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                    <span className="ml-2 text-muted-foreground">Processing file...</span>
                  </div>
                )}
              </TabsContent>

              {/* Template Tab */}
              <TabsContent value="template" className="space-y-4 mt-4">
                {isLoadingTemplates ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                    <span className="ml-2 text-muted-foreground">Loading templates...</span>
                  </div>
                ) : templates.length === 0 ? (
                  <Alert>
                    <AlertDescription>
                      No workflow templates found. Upload a workflow first, or run one via TUI to create a template.
                    </AlertDescription>
                  </Alert>
                ) : (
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
                      Previously uploaded workflow definitions
                    </p>
                  </div>
                )}
              </TabsContent>

              {/* Workflow Runs Tab */}
              <TabsContent value="runs" className="space-y-4 mt-4">
                {isLoadingRuns ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                    <span className="ml-2 text-muted-foreground">Loading workflow runs...</span>
                  </div>
                ) : workflowRuns.length === 0 ? (
                  <Alert>
                    <AlertDescription>
                      No workflow runs found. Start a new workflow to see it here.
                    </AlertDescription>
                  </Alert>
                ) : (
                  <div className="space-y-2 max-h-[400px] overflow-y-auto">
                    {workflowRuns.map((run) => {
                      const statusIcon = (() => {
                        switch (run.status) {
                          case "completed":
                            return <CheckCircle2 className="h-4 w-4 text-green-500" />;
                          case "error":
                            return <XCircle className="h-4 w-4 text-red-500" />;
                          case "running":
                            return <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />;
                          case "awaiting_input":
                            return <Pause className="h-4 w-4 text-yellow-500" />;
                          default:
                            return <AlertCircle className="h-4 w-4 text-muted-foreground" />;
                        }
                      })();

                      const timeAgo = (() => {
                        const date = new Date(run.updated_at);
                        const now = new Date();
                        const diffMs = now.getTime() - date.getTime();
                        const diffMins = Math.floor(diffMs / 60000);
                        const diffHours = Math.floor(diffMins / 60);
                        const diffDays = Math.floor(diffHours / 24);

                        if (diffDays > 0) return `${diffDays}d ago`;
                        if (diffHours > 0) return `${diffHours}h ago`;
                        if (diffMins > 0) return `${diffMins}m ago`;
                        return "just now";
                      })();

                      const isExpanded = expandedRunId === run.workflow_run_id;

                      return (
                        <div key={run.workflow_run_id} className="rounded-lg border">
                          {/* Run info row */}
                          <div className="flex items-center gap-3 p-3">
                            {statusIcon}
                            <div className="flex-1 min-w-0">
                              <p className="font-medium truncate">{run.project_name}</p>
                              <p className="text-xs text-muted-foreground truncate">
                                {run.workflow_name}
                                {run.current_step_name && ` • ${run.current_step_name}`}
                              </p>
                            </div>
                            <div className="flex items-center gap-1 text-xs text-muted-foreground mr-2">
                              <Clock className="h-3 w-3" />
                              {timeAgo}
                            </div>
                            {/* Action buttons */}
                            <div className="flex items-center gap-1">
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8"
                                title="Resume workflow"
                                onClick={() => {
                                  setProjectName(run.project_name);
                                  resumeWorkflow(run.workflow_run_id, run.project_name);
                                }}
                              >
                                <Play className="h-4 w-4" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8"
                                title="Resume with updated template"
                                onClick={() => toggleRunExpand(run.workflow_run_id)}
                              >
                                {isExpanded ? (
                                  <ChevronDown className="h-4 w-4" />
                                ) : (
                                  <Upload className="h-4 w-4" />
                                )}
                              </Button>
                            </div>
                          </div>

                          {/* Expandable upload panel */}
                          {isExpanded && (
                            <div className="border-t p-3 bg-muted/30 space-y-3">
                              <p className="text-sm text-muted-foreground">
                                Upload a new template to resume this workflow with updated steps
                              </p>

                              {/* File upload zone */}
                              {!runUploadedFile ? (
                                <div
                                  className={`border-2 border-dashed rounded-lg p-4 text-center cursor-pointer transition-colors ${
                                    isRunDragging
                                      ? "border-primary bg-primary/5"
                                      : "border-muted-foreground/25 hover:border-muted-foreground/50"
                                  }`}
                                  onClick={() => runFileInputRef.current?.click()}
                                  onDragOver={handleRunDragOver}
                                  onDragLeave={handleRunDragLeave}
                                  onDrop={handleRunDrop}
                                >
                                  <input
                                    ref={runFileInputRef}
                                    type="file"
                                    accept=".json,.zip"
                                    onChange={handleRunFileSelect}
                                    className="hidden"
                                  />
                                  <Upload className={`h-6 w-6 mx-auto mb-1 ${isRunDragging ? "text-primary" : "text-muted-foreground"}`} />
                                  <p className="text-sm">{isRunDragging ? "Drop file here" : "Drop or click to upload"}</p>
                                  <p className="text-xs text-muted-foreground">.json or .zip</p>
                                </div>
                              ) : (
                                <div className="space-y-2">
                                  {/* Uploaded file info */}
                                  <div className="flex items-center gap-2 p-2 rounded border bg-background">
                                    {runUploadedFileType === "zip" ? (
                                      <Archive className="h-5 w-5 text-muted-foreground" />
                                    ) : (
                                      <FileJson className="h-5 w-5 text-muted-foreground" />
                                    )}
                                    <span className="flex-1 text-sm truncate">{runUploadedFile.name}</span>
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={clearRunUpload}
                                      disabled={isResumingWithUpdate}
                                    >
                                      Change
                                    </Button>
                                  </div>

                                  {/* Entry point for zip */}
                                  {runUploadedFileType === "zip" && (
                                    <div className="space-y-1">
                                      <Label className="text-xs">Entry Point</Label>
                                      <Input
                                        list="run-json-files-list"
                                        placeholder="e.g., workflow.json"
                                        value={runEntryPoint}
                                        onChange={(e) => setRunEntryPoint(e.target.value)}
                                        disabled={isResumingWithUpdate}
                                        className="h-8 text-sm"
                                      />
                                      {runZipJsonFiles.length > 0 && (
                                        <datalist id="run-json-files-list">
                                          {runZipJsonFiles.map((file) => (
                                            <option key={file} value={file} />
                                          ))}
                                        </datalist>
                                      )}
                                    </div>
                                  )}
                                </div>
                              )}

                              {isProcessingRunFile && (
                                <div className="flex items-center justify-center py-2">
                                  <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                                  <span className="ml-2 text-sm text-muted-foreground">Processing...</span>
                                </div>
                              )}

                              {/* Resume button */}
                              <div className="flex justify-end gap-2">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => {
                                    setExpandedRunId(null);
                                    clearRunUpload();
                                  }}
                                  disabled={isResumingWithUpdate}
                                >
                                  Cancel
                                </Button>
                                <Button
                                  size="sm"
                                  onClick={() => handleResumeWithUpdate(run)}
                                  disabled={
                                    isResumingWithUpdate ||
                                    isProcessingRunFile ||
                                    !runUploadedContent ||
                                    (runUploadedFileType === "zip" && !runEntryPoint.trim())
                                  }
                                >
                                  {isResumingWithUpdate ? (
                                    <>
                                      <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                                      Resuming...
                                    </>
                                  ) : (
                                    <>
                                      <Play className="mr-1 h-3 w-3" />
                                      Resume with Update
                                    </>
                                  )}
                                </Button>
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </TabsContent>
            </Tabs>

            {/* Project name and start button - only for upload/template tabs */}
            {workflowSource !== "runs" && (
              <>
                <div className="space-y-2 pt-2 border-t">
                  <Label htmlFor="project-name">Project Name</Label>
                  <Input
                    id="project-name"
                    placeholder="my-project-001"
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !isStartDisabled) {
                        handleStart();
                      }
                    }}
                    disabled={isStarting}
                  />
                  <p className="text-xs text-muted-foreground">
                    A unique identifier for this workflow run
                  </p>
                </div>

                {startError && (
                  <Alert variant="destructive">
                    <AlertDescription>{startError}</AlertDescription>
                  </Alert>
                )}

                <div className="flex gap-2">
                  <Button
                    onClick={handleStart}
                    disabled={isStartDisabled}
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
              </>
            )}
          </CardContent>
        </Card>

        {/* Version Confirmation Dialog */}
        {versionConfirmation.pending && versionConfirmation.diff && (
          <VersionDiffDialog
            open={versionConfirmation.pending}
            onOpenChange={(open) => !open && handleCancelVersion()}
            diff={versionConfirmation.diff}
            oldHash={versionConfirmation.oldHash}
            newHash={versionConfirmation.newHash}
            onConfirm={handleConfirmVersion}
            onCancel={handleCancelVersion}
            isLoading={isConfirmingVersion}
          />
        )}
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
            <WorkflowStateProvider workflowRunId={workflowRunId}>
              <Card>
                <CardContent className="pt-6">
                  <InteractionHost
                    request={currentInteraction}
                    onSubmit={handleInteractionSubmit}
                    disabled={isProcessing}
                  />
                </CardContent>
              </Card>
            </WorkflowStateProvider>
          )}

          {pageState === "running" && !currentInteraction && (
            <Card>
              <CardContent className="pt-6">
                <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
                  <Loader2 className="h-8 w-8 animate-spin mb-4" />
                  <p>{isProcessing ? "Processing..." : "Waiting for workflow..."}</p>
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

      {/* Version Confirmation Dialog */}
      {versionConfirmation.pending && versionConfirmation.diff && (
        <VersionDiffDialog
          open={versionConfirmation.pending}
          onOpenChange={(open) => !open && handleCancelVersion()}
          diff={versionConfirmation.diff}
          oldHash={versionConfirmation.oldHash}
          newHash={versionConfirmation.newHash}
          onConfirm={handleConfirmVersion}
          onCancel={handleCancelVersion}
          isLoading={isConfirmingVersion}
        />
      )}
    </div>
  );
}
