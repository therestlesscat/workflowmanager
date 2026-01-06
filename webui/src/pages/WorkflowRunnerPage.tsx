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

import { useState, useCallback, useEffect, useRef, useMemo } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Loader2 } from "lucide-react";
import { VersionDiffDialog } from "@/components/workflow/start/VersionDiffDialog";
import { WorkflowSidebar, StateTreeView } from "@/components/workflow/state";
import { InteractionPanel, WorkflowCompletion } from "@/components/workflow/runner";
import { CompletedInteractionCard } from "@/components/workflow/history";
import { useWorkflowExecution } from "@/hooks/useWorkflowExecution";
import { WorkflowStateProvider } from "@/contexts/WorkflowStateContext";
import { api } from "@/lib/api";
import type { CompletedInteraction, InteractionResponseData } from "@/lib/types";

/** Interaction with step context for rendering */
interface InteractionWithStep extends CompletedInteraction {
  isFirstInStep: boolean;
}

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
    completedInteractions,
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

  // Ref for auto-scrolling to current interaction
  const currentInteractionRef = useRef<HTMLDivElement>(null);

  // Ref for the scroll container and tracking visible card
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const [currentCardIndex, setCurrentCardIndex] = useState(0);

  // Flatten interactions with step context (for showing step headers on first item)
  const interactionsWithSteps = useMemo<InteractionWithStep[]>(() => {
    if (!completedInteractions.length) return [];

    const seenSteps = new Set<string>();
    return completedInteractions.map((interaction) => {
      const stepId = interaction.step_id || "unknown";
      const isFirstInStep = !seenSteps.has(stepId);
      if (isFirstInStep) seenSteps.add(stepId);
      return { ...interaction, isFirstInStep };
    });
  }, [completedInteractions]);

  // Determine page state
  const pageState: PageState = (() => {
    if (status === "completed") return "completed";
    if (status === "error") return "error";
    return "running";
  })();

  // Calculate total card count
  const totalCards = useMemo(() => {
    let count = interactionsWithSteps.length;
    // Add 1 for current interaction or processing state
    if (pageState === "running") count += 1;
    // Add 1 for completion/error state
    if (pageState === "completed" || pageState === "error") count += 1;
    return Math.max(count, 1);
  }, [interactionsWithSteps.length, pageState]);

  // Track visible card using Intersection Observer
  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;

    const cards = container.querySelectorAll("[data-card-index]");
    if (cards.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && entry.intersectionRatio > 0.5) {
            const index = parseInt(entry.target.getAttribute("data-card-index") || "0", 10);
            setCurrentCardIndex(index);
          }
        });
      },
      {
        root: container,
        threshold: 0.5,
      }
    );

    cards.forEach((card) => observer.observe(card));

    return () => observer.disconnect();
  }, [interactionsWithSteps.length, currentInteraction, pageState]);

  // Auto-scroll to current interaction when it changes
  useEffect(() => {
    if (currentInteraction && currentInteractionRef.current) {
      // Use setTimeout to ensure DOM is fully rendered before scrolling
      const timer = setTimeout(() => {
        currentInteractionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);
      return () => clearTimeout(timer);
    }
  }, [currentInteraction]);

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

          {/* Main content - Magnetic scroll-snap interaction cards */}
          <div className="lg:col-span-2 relative">
            {/* Card position counter */}
            {totalCards > 1 && (
              <div className="absolute top-2 right-4 z-10 bg-background/80 backdrop-blur-sm rounded-full px-3 py-1 text-xs font-medium text-muted-foreground border shadow-sm">
                {currentCardIndex + 1} / {totalCards}
              </div>
            )}

            {/* Scrollable container */}
            <div
              ref={scrollContainerRef}
              className="h-[calc(100vh-8rem)] overflow-y-auto scroll-smooth scrollbar-outer snap-y snap-mandatory"
            >
              {/* Completed interactions - each in its own snap container */}
              {interactionsWithSteps.map((interaction, index) => (
                <div
                  key={interaction.interaction_id}
                  data-card-index={index}
                  className="snap-start h-[calc(100vh-8rem)]"
                >
                  <CompletedInteractionCard
                    interaction={interaction}
                    stepName={interaction.isFirstInStep ? (interaction.step_id || "unknown") : undefined}
                    defaultExpanded={true}
                  />
                </div>
              ))}

              {/* Current interaction - full height snap container */}
              {pageState === "running" && currentInteraction && workflowRunId && (
                <div
                  ref={currentInteractionRef}
                  data-card-index={interactionsWithSteps.length}
                  className="snap-start h-[calc(100vh-8rem)]"
                >
                  <InteractionPanel
                    request={currentInteraction}
                    onSubmit={handleInteractionSubmit}
                    disabled={isProcessing}
                  />
                </div>
              )}

              {/* Processing/waiting state - full height snap container */}
              {pageState === "running" && !currentInteraction && (
                <div
                  data-card-index={interactionsWithSteps.length}
                  className="snap-start h-[calc(100vh-8rem)]"
                >
                  <Card className="h-full">
                    <CardContent className="pt-6 h-full flex items-center justify-center">
                      <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
                        <Loader2 className="h-8 w-8 animate-spin mb-4" />
                        <p>{isProcessing ? "Processing..." : "Waiting for workflow..."}</p>
                        {lastMessage && (
                          <p className="text-sm mt-2">{lastMessage}</p>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Completion/error states */}
              {(pageState === "completed" || pageState === "error") && (
                <div
                  data-card-index={interactionsWithSteps.length}
                  className="snap-start h-[calc(100vh-8rem)]"
                >
                  <WorkflowCompletion status={pageState} error={error} />
                </div>
              )}
            </div>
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
