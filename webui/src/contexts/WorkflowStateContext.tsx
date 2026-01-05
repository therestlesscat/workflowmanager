/**
 * Context for workflow state - keeps state synced from server via SSE.
 * Used for template rendering and future left-side display panel.
 */

import { createContext, useContext, useEffect, useState, useCallback } from "react";
import type { ReactNode } from "react";
import { useWorkflowState } from "@/hooks/useWorkflowState";
import { api } from "@/lib/api";
import type { WorkflowDefinition, ModuleConfig } from "@/lib/types";

interface WorkflowStateContextValue {
  /** Current workflow state */
  state: Record<string, unknown>;
  /** Whether SSE connection is active */
  isConnected: boolean;
  /** Any connection error */
  error: string | null;
  /** Get a nested value from state */
  getValue: <T>(key: string, defaultValue?: T) => T | undefined;
  /** Workflow definition (steps and modules) */
  workflowDefinition: WorkflowDefinition | null;
  /** Get module config by step_id and module_name */
  getModuleConfig: (stepId: string, moduleName: string) => ModuleConfig | null;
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

  const [workflowDefinition, setWorkflowDefinition] = useState<WorkflowDefinition | null>(null);

  // Fetch initial state immediately (SSE may take time to connect)
  useEffect(() => {
    if (workflowRunId) {
      fetchState();
    }
  }, [workflowRunId, fetchState]);

  // Fetch workflow definition once
  useEffect(() => {
    if (workflowRunId) {
      api.getWorkflowDefinition(workflowRunId)
        .then((response) => {
          setWorkflowDefinition(response.definition);
        })
        .catch((err) => {
          console.error("Failed to fetch workflow definition", err);
        });
    }
  }, [workflowRunId]);

  // Get module config by step_id and module_name
  const getModuleConfig = useCallback((stepId: string, moduleName: string): ModuleConfig | null => {
    if (!workflowDefinition) return null;
    const step = workflowDefinition.steps.find((s) => s.step_id === stepId);
    if (!step) return null;
    const module = step.modules.find((m) => m.name === moduleName);
    return module || null;
  }, [workflowDefinition]);

  // Keep module-level state in sync for non-React access
  useEffect(() => {
    setCurrentWorkflowState(state);
  }, [state]);

  return (
    <WorkflowStateContext.Provider value={{ state, isConnected, error, getValue, workflowDefinition, getModuleConfig }}>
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
      workflowDefinition: null,
      getModuleConfig: () => null,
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
