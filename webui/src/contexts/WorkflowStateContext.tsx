/**
 * Context for workflow state - keeps state synced from server via SSE.
 * Used for template rendering and future left-side display panel.
 */

import { createContext, useContext, useEffect } from "react";
import type { ReactNode } from "react";
import { useWorkflowState } from "@/hooks/useWorkflowState";

interface WorkflowStateContextValue {
  /** Current workflow state */
  state: Record<string, unknown>;
  /** Whether SSE connection is active */
  isConnected: boolean;
  /** Any connection error */
  error: string | null;
  /** Get a nested value from state */
  getValue: <T>(key: string, defaultValue?: T) => T | undefined;
}

const WorkflowStateContext = createContext<WorkflowStateContextValue | null>(null);

interface WorkflowStateProviderProps {
  workflowRunId: string | null;
  children: ReactNode;
}

export function WorkflowStateProvider({
  workflowRunId,
  children,
}: WorkflowStateProviderProps) {
  const { state, isConnected, error, getValue, fetchState } = useWorkflowState(workflowRunId, {
    autoConnect: true,
  });

  // Fetch initial state immediately (SSE may take time to connect)
  useEffect(() => {
    if (workflowRunId) {
      fetchState();
    }
  }, [workflowRunId, fetchState]);

  // Keep module-level state in sync for non-React access
  useEffect(() => {
    setCurrentWorkflowState(state);
  }, [state]);

  return (
    <WorkflowStateContext.Provider value={{ state, isConnected, error, getValue }}>
      {children}
    </WorkflowStateContext.Provider>
  );
}

/**
 * Hook to access workflow state.
 * Must be used within WorkflowStateProvider.
 */
export function useWorkflowStateContext(): WorkflowStateContextValue {
  const context = useContext(WorkflowStateContext);
  if (!context) {
    // Return empty state if not in provider (allows components to work standalone)
    return {
      state: {},
      isConnected: false,
      error: null,
      getValue: () => undefined,
    };
  }
  return context;
}

/**
 * Get current workflow state directly (for use outside React components).
 * Returns empty object if no provider.
 */
let currentState: Record<string, unknown> = {};

export function setCurrentWorkflowState(state: Record<string, unknown>) {
  currentState = state;
}

export function getCurrentWorkflowState(): Record<string, unknown> {
  return currentState;
}
