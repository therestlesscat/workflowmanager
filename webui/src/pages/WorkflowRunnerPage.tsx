/**
 * WorkflowRunnerPage - Page for running and monitoring an active workflow.
 *
 * This page displays:
 * - Workflow status and progress (sidebar)
 * - Current interaction (when awaiting input)
 * - Completion/error states
 *
 * Note: This page works with useWorkflowExecution hook state.
 * The workflow should already be started before rendering this page.
 */

import { useState, useCallback, useEffect } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Loader2 } from "lucide-react";
import { VersionDiffDialog } from "@/components/workflow/start/VersionDiffDialog";
import { WorkflowSidebar, StateTreeView } from "@/components/workflow/state";
import { InteractionPanel, WorkflowCompletion } from "@/components/workflow/runner";
import { useWorkflowExecution } from "@/hooks/useWorkflowExecution";
import { WorkflowStateProvider } from "@/contexts/WorkflowStateContext";
import { api } from "@/lib/api";
import type { InteractionResponseData } from "@/lib/types";

// =============================================================================
// Types
// =============================================================================

interface StatusDisplayField {
  id: string;
  label: string;
  value: string;
}

type PageState = "running" | "completed" | "error";

interface WorkflowRunnerPageProps {
  /** Called when user wants to start a new workflow */
  onRestart?: () => void;
}

// =============================================================================
// Component
// =============================================================================

export function WorkflowRunnerPage({ onRestart }: WorkflowRunnerPageProps) {
  // Status display fields from workflow config
  const [statusDisplayFields, setStatusDisplayFields] = useState<StatusDisplayField[]>([]);

  // Version confirmation loading state
  const [isConfirmingVersion, setIsConfirmingVersion] = useState(false);

  // Workflow execution hook
  const {
    workflowRunId,
    projectName,
    status,
    progress,
    error,
    currentInteraction,
    isProcessing,
    elapsedMs,
    lastMessage,
    respond,
    disconnect,
    reset,
    // Version confirmation
    versionConfirmation,
    confirmVersionAndStart,
    cancelVersionConfirmation,
  } = useWorkflowExecution();

  // Determine page state
  const pageState: PageState = (() => {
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

  // Handle exit - disconnect streams and go back to home
  const handleExit = useCallback(() => {
    disconnect();
    reset();
    onRestart?.();
  }, [disconnect, reset, onRestart]);

  // Handle restart
  const handleRestart = useCallback(() => {
    reset();
    setStatusDisplayFields([]);
    onRestart?.();
  }, [reset, onRestart]);

  // Handle version confirmation
  const handleConfirmVersion = useCallback(async () => {
    setIsConfirmingVersion(true);
    try {
      await confirmVersionAndStart();
    } catch (e) {
      console.error("Failed to confirm version", e);
    } finally {
      setIsConfirmingVersion(false);
    }
  }, [confirmVersionAndStart]);

  // Handle version confirmation cancel
  const handleCancelVersion = useCallback(() => {
    cancelVersionConfirmation();
  }, [cancelVersionConfirmation]);

  return (
    <div className="container mx-auto p-4">
      <WorkflowStateProvider workflowRunId={workflowRunId}>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Left sidebar - Status */}
          <div className="lg:col-span-1 space-y-4">
            <WorkflowSidebar
              pageState={pageState}
              status={status}
              progress={progress}
              isProcessing={isProcessing}
              elapsedMs={elapsedMs}
              lastMessage={lastMessage ?? ""}
              error={error}
              statusDisplayFields={statusDisplayFields}
              projectName={projectName ?? "Unknown"}
              workflowRunId={workflowRunId ?? ""}
              onCancel={handleExit}
              onRestart={handleRestart}
            />

            {/* Live State Tree */}
            {pageState === "running" && <StateTreeView />}
          </div>

          {/* Main content - Interaction or completion */}
          <div className="lg:col-span-2">
            {pageState === "running" && currentInteraction && workflowRunId && (
              <InteractionPanel
                request={currentInteraction}
                onSubmit={handleInteractionSubmit}
                disabled={isProcessing}
              />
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

          {(pageState === "completed" || pageState === "error") && (
            <WorkflowCompletion status={pageState} error={error} />
          )}
        </div>
        </div>
      </WorkflowStateProvider>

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
