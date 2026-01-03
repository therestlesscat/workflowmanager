/**
 * High-level hook that integrates SSE streaming with the workflow store.
 * This is the main hook components should use for workflow execution.
 */

import { useCallback, useRef, useState } from "react";
import { useWorkflowStore } from "@/lib/workflow-store";
import type {
  InteractionRequest,
  InteractionResponseData,
  SSEEventType,
  StartWorkflowRequest,
  VersionDiff,
} from "@/lib/types";

export interface VersionConfirmationState {
  pending: boolean;
  diff?: VersionDiff;
  oldHash?: string;
  newHash?: string;
  request?: StartWorkflowRequest;
}

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:9000";

export function useWorkflowExecution() {
  const store = useWorkflowStore();
  const eventSourceRef = useRef<EventSource | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Version confirmation state
  const [versionConfirmation, setVersionConfirmation] = useState<VersionConfirmationState>({
    pending: false,
  });

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    store.setConnected(false);
  }, [store]);

  const handleSSEEvent = useCallback(
    (eventType: SSEEventType, data: Record<string, unknown>) => {
      // Skip logging progress events (too noisy)
      if (eventType !== "progress") {
        console.log(`[SSE] Received event: ${eventType}`, data);
      }
      store.addEvent(eventType, data);

      switch (eventType) {
        case "started":
          store.setStatus("processing");
          store.setProcessing(true);
          // Clear interaction only after server confirms it's processing
          // This ensures we don't lose state if the request fails
          store.setCurrentInteraction(null);
          break;

        case "progress":
          store.updateProgress(
            (data.elapsed_ms as number) || 0,
            data.message as string | undefined
          );
          break;

        case "interaction":
          console.log("[SSE] Setting new interaction:", data);
          store.setStatus("awaiting_input");
          store.setCurrentInteraction(data as unknown as InteractionRequest);
          store.addToInteractionHistory(data as unknown as InteractionRequest);
          break;

        case "complete":
          store.setStatus("completed");
          store.setProcessing(false);
          store.setCurrentInteraction(null);
          // Update module outputs if provided
          if (data && typeof data === "object") {
            store.setModuleOutputs(data);
          }
          disconnect();
          break;

        case "error":
          store.setStatus("error");
          store.setError((data.message as string) || "Unknown error");
          disconnect();
          break;

        case "cancelled":
          store.setError("Workflow cancelled");
          store.setProcessing(false);
          disconnect();
          break;
      }
    },
    [store, disconnect]
  );

  /**
   * Connect to workflow execution stream
   */
  const connectToStream = useCallback(
    (workflowRunId: string) => {
      disconnect();

      const url = `${API_URL}/workflow/${workflowRunId}/stream`;
      const eventSource = new EventSource(url, { withCredentials: true });
      eventSourceRef.current = eventSource;

      eventSource.onopen = () => {
        store.setConnected(true);
      };

      const eventTypes: SSEEventType[] = [
        "started",
        "progress",
        "interaction",
        "complete",
        "error",
        "cancelled",
      ];

      eventTypes.forEach((eventType) => {
        eventSource.addEventListener(eventType, (event) => {
          try {
            const data = JSON.parse((event as MessageEvent).data);
            handleSSEEvent(eventType, data);
          } catch (e) {
            console.error(`Failed to parse SSE event: ${eventType}`, e);
          }
        });
      });

      eventSource.onerror = (event) => {
        console.error("[SSE] Connection error:", event);
        store.setConnected(false);
        store.setError("SSE connection lost. Please try again.");
        disconnect();
      };
    },
    [store, disconnect, handleSSEEvent]
  );

  /**
   * Start a new workflow
   */
  const startWorkflow = useCallback(
    async (request: StartWorkflowRequest) => {
      disconnect();
      store.reset();
      setVersionConfirmation({ pending: false });

      try {
        const response = await fetch(`${API_URL}/workflow/start`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(request),
        });

        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}));
          throw new Error(errorData.detail || `HTTP ${response.status}`);
        }

        const data = await response.json();

        // Check if version confirmation is required
        if (data.result?.requires_confirmation) {
          setVersionConfirmation({
            pending: true,
            diff: data.result.version_diff,
            oldHash: data.result.old_hash,
            newHash: data.result.new_hash,
            request,
          });
          return data;
        }

        store.startWorkflow(data.workflow_run_id, request.project_name);
        store.setStatus(data.status);

        if (data.progress) {
          store.setProgress(data.progress);
        }

        // If there's an immediate interaction, set it
        if (data.interaction_request) {
          store.setCurrentInteraction(data.interaction_request);
          store.addToInteractionHistory(data.interaction_request);
        } else if (data.status === "processing") {
          // Connect to stream for ongoing execution
          connectToStream(data.workflow_run_id);
        }

        return data;
      } catch (error) {
        store.setError((error as Error).message);
        throw error;
      }
    },
    [store, disconnect]
  );

  /**
   * Confirm version change and start workflow
   */
  const confirmVersionAndStart = useCallback(async () => {
    if (!versionConfirmation.request) {
      throw new Error("No pending version confirmation");
    }

    const request = versionConfirmation.request;
    setVersionConfirmation({ pending: false });

    try {
      const response = await fetch(`${API_URL}/workflow/start/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `HTTP ${response.status}`);
      }

      const data = await response.json();
      store.startWorkflow(data.workflow_run_id, request.project_name);
      store.setStatus(data.status);

      if (data.progress) {
        store.setProgress(data.progress);
      }

      if (data.interaction_request) {
        store.setCurrentInteraction(data.interaction_request);
        store.addToInteractionHistory(data.interaction_request);
      } else if (data.status === "processing") {
        connectToStream(data.workflow_run_id);
      }

      return data;
    } catch (error) {
      store.setError((error as Error).message);
      throw error;
    }
  }, [versionConfirmation, store, connectToStream]);

  /**
   * Cancel version confirmation
   */
  const cancelVersionConfirmation = useCallback(() => {
    setVersionConfirmation({ pending: false });
  }, []);

  /**
   * Respond to current interaction and continue execution
   */
  const respond = useCallback(
    async (response: InteractionResponseData) => {
      const { workflowRunId, currentInteraction } = store;

      if (!workflowRunId || !currentInteraction) {
        throw new Error("No active interaction to respond to");
      }

      // Keep the interaction until we confirm the request succeeded
      // This prevents losing state if the request fails
      const previousInteraction = currentInteraction;
      store.setProcessing(true);

      const url = `${API_URL}/workflow/${workflowRunId}/stream/respond`;
      const controller = new AbortController();
      abortControllerRef.current = controller;

      try {
        store.setConnected(true);

        const fetchResponse = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({
            workflow_run_id: workflowRunId,
            interaction_id: currentInteraction.interaction_id,
            response,
          }),
          signal: controller.signal,
        });

        if (!fetchResponse.ok) {
          throw new Error(`HTTP ${fetchResponse.status}: ${fetchResponse.statusText}`);
        }

        const reader = fetchResponse.body?.getReader();
        if (!reader) {
          throw new Error("No response body");
        }

        const decoder = new TextDecoder();
        let buffer = "";
        let currentEventType: SSEEventType | null = null;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });

          const lines = buffer.split("\n");
          buffer = lines.pop() || "";
          for (const line of lines) {
            if (line.startsWith("event: ")) {
              currentEventType = line.slice(7).trim() as SSEEventType;
            } else if (line.startsWith("data: ") && currentEventType) {
              try {
                const data = JSON.parse(line.slice(6));
                handleSSEEvent(currentEventType, data);
              } catch (e) {
                console.error("Failed to parse SSE data", e);
              }
              currentEventType = null;
            }
          }
        }
      } catch (error) {
        if ((error as Error).name !== "AbortError") {
          store.setError((error as Error).message);
          // Restore the interaction so user can retry
          store.setCurrentInteraction(previousInteraction);
          store.setProcessing(false);
        }
      } finally {
        store.setConnected(false);
      }
    },
    [store, handleSSEEvent]
  );

  /**
   * Cancel current workflow execution
   */
  const cancel = useCallback(async () => {
    const { workflowRunId } = store;
    if (!workflowRunId) return;

    disconnect();

    try {
      await fetch(`${API_URL}/workflow/${workflowRunId}/cancel`, {
        method: "POST",
        credentials: "include",
      });
    } catch (e) {
      console.error("Failed to cancel workflow", e);
    }
  }, [store, disconnect]);

  /**
   * Resume an existing workflow by connecting to its SSE stream.
   * The stream will emit the current state:
   * - If awaiting_input: emits the pending interaction
   * - If processing: emits progress events
   * - If completed/error: emits complete/error event
   */
  const resumeWorkflow = useCallback(
    (workflowRunId: string, projectName: string) => {
      disconnect();
      store.reset();
      store.startWorkflow(workflowRunId, projectName);
      store.setStatus("processing");
      // Connect to stream - it will emit current state (pending interaction or progress)
      connectToStream(workflowRunId);
    },
    [store, disconnect, connectToStream]
  );

  return {
    // State (from store)
    workflowRunId: store.workflowRunId,
    projectName: store.projectName,
    status: store.status,
    progress: store.progress,
    error: store.error,
    currentInteraction: store.currentInteraction,
    interactionHistory: store.interactionHistory,
    isConnected: store.isConnected,
    isProcessing: store.isProcessing,
    elapsedMs: store.elapsedMs,
    lastMessage: store.lastMessage,
    moduleOutputs: store.moduleOutputs,
    events: store.events,

    // Version confirmation state
    versionConfirmation,

    // Actions
    startWorkflow,
    resumeWorkflow,
    respond,
    cancel,
    disconnect,
    reset: store.reset,
    clearEvents: store.clearEvents,

    // Version confirmation actions
    confirmVersionAndStart,
    cancelVersionConfirmation,
  };
}
