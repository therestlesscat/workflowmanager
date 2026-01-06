/**
 * InteractionContext - Unified context for interaction components.
 *
 * Provides two mechanisms:
 * 1. Provider pattern - children register getResponse/getState, host pulls data on submit
 * 2. Feedback popup - children can trigger feedback popup, host manages it
 *
 * All action buttons (Continue, Retry All, Retry Selected) are rendered by InteractionHost.
 * Children only render content and optional per-group feedback triggers.
 */

import {
  createContext,
  useContext,
  useRef,
  useState,
  useCallback,
  useMemo,
  type ReactNode,
} from "react";
import type { InteractionRequest, InteractionResponseData, InteractionMode } from "./types";

// =============================================================================
// Types
// =============================================================================

/** Parameters passed to getResponse when action button is clicked */
export interface ResponseParams {
  action: "continue" | "retry_all" | "retry_selected";
  feedbackByGroup: Record<string, string>;
  globalFeedback: string;
}

/** State reported by child for button enabling */
export interface ProviderState {
  isValid: boolean;
  selectedCount: number;
  selectedGroupIds: string[];
}

/** Configuration provided by child component */
export interface ProviderConfig {
  /** Build response in correct format - called when action button clicked */
  getResponse: (params: ResponseParams) => InteractionResponseData;
  /** Get current state for button enabling */
  getState: () => ProviderState;
}

/** Context for feedback popup */
export interface FeedbackPopupState {
  groupId: string;
  groupLabel: string;
  existingFeedback: string;
}

/** What child components see */
export interface InteractionContextValue {
  /** The interaction request data */
  request: InteractionRequest;
  /** Whether interaction is disabled */
  disabled: boolean;
  /** Interaction mode - active (interactive) or readonly (history view) */
  mode: InteractionMode;
  /** Register provider config - call when state changes */
  updateProvider: (config: ProviderConfig) => void;
  /** Trigger feedback popup for a specific group */
  openFeedbackPopup: (groupId: string, groupLabel: string) => void;
  /** Get existing feedback for a group (for display) */
  getFeedback: (groupId: string) => string | undefined;
}

/** Internal state for InteractionHost */
export interface InteractionHostInternalState {
  providerState: ProviderState;
  feedbackByGroup: Record<string, string>;
  globalFeedback: string;
  feedbackPopup: FeedbackPopupState | null;
  setGlobalFeedback: (feedback: string) => void;
  handleAction: (action: "continue" | "retry_all" | "retry_selected") => void;
  handleFeedbackSubmit: (feedback: string) => void;
  handleFeedbackCancel: () => void;
}

// =============================================================================
// Context
// =============================================================================

const InteractionContext = createContext<InteractionContextValue | null>(null);
const HostInternalContext = createContext<InteractionHostInternalState | null>(null);

// =============================================================================
// Hooks
// =============================================================================

/**
 * Hook for child components to access interaction context.
 * Use this to register provider and trigger feedback popup.
 */
export function useInteraction(): InteractionContextValue {
  const ctx = useContext(InteractionContext);
  if (!ctx) {
    throw new Error("useInteraction must be used within InteractionHost");
  }
  return ctx;
}

/**
 * Hook for InteractionHost internal components (buttons, feedback modal).
 * Not for use by child interaction components.
 */
export function useInteractionHostInternal(): InteractionHostInternalState {
  const ctx = useContext(HostInternalContext);
  if (!ctx) {
    throw new Error("useInteractionHostInternal must be used within InteractionHost");
  }
  return ctx;
}

// =============================================================================
// Provider Component
// =============================================================================

interface InteractionProviderProps {
  request: InteractionRequest;
  disabled?: boolean;
  /** Interaction mode - defaults to active */
  mode?: InteractionMode;
  onSubmit: (response: InteractionResponseData) => void;
  children: ReactNode;
}

const DEFAULT_MODE: InteractionMode = { type: "active" };

export function InteractionProvider({
  request,
  disabled = false,
  mode = DEFAULT_MODE,
  onSubmit,
  children,
}: InteractionProviderProps) {
  // Provider registration
  const providerRef = useRef<ProviderConfig | null>(null);
  const [providerState, setProviderState] = useState<ProviderState>({
    isValid: false,
    selectedCount: 0,
    selectedGroupIds: [],
  });

  // Feedback collection
  const [feedbackByGroup, setFeedbackByGroup] = useState<Record<string, string>>({});
  const [globalFeedback, setGlobalFeedback] = useState("");
  const [feedbackPopup, setFeedbackPopup] = useState<FeedbackPopupState | null>(null);

  // === Child API ===

  const updateProvider = useCallback((config: ProviderConfig) => {
    providerRef.current = config;
    setProviderState(config.getState());
  }, []);

  const openFeedbackPopup = useCallback(
    (groupId: string, groupLabel: string) => {
      setFeedbackPopup({
        groupId,
        groupLabel,
        existingFeedback: feedbackByGroup[groupId] || "",
      });
    },
    [feedbackByGroup]
  );

  const getFeedback = useCallback(
    (groupId: string): string | undefined => {
      return feedbackByGroup[groupId];
    },
    [feedbackByGroup]
  );

  // === Host Internal API ===

  const handleAction = useCallback(
    (action: "continue" | "retry_all" | "retry_selected") => {
      if (providerRef.current) {
        const response = providerRef.current.getResponse({
          action,
          feedbackByGroup,
          globalFeedback,
        });
        onSubmit(response);
      }
    },
    [feedbackByGroup, globalFeedback, onSubmit]
  );

  const handleFeedbackSubmit = useCallback((feedback: string) => {
    if (feedbackPopup) {
      setFeedbackByGroup((prev) => ({
        ...prev,
        [feedbackPopup.groupId]: feedback,
      }));
      setFeedbackPopup(null);
    }
  }, [feedbackPopup]);

  const handleFeedbackCancel = useCallback(() => {
    setFeedbackPopup(null);
  }, []);

  // === Context values ===

  const childContext = useMemo<InteractionContextValue>(
    () => ({
      request,
      disabled,
      mode,
      updateProvider,
      openFeedbackPopup,
      getFeedback,
    }),
    [request, disabled, mode, updateProvider, openFeedbackPopup, getFeedback]
  );

  const hostInternalState = useMemo<InteractionHostInternalState>(
    () => ({
      providerState,
      feedbackByGroup,
      globalFeedback,
      feedbackPopup,
      setGlobalFeedback,
      handleAction,
      handleFeedbackSubmit,
      handleFeedbackCancel,
    }),
    [
      providerState,
      feedbackByGroup,
      globalFeedback,
      feedbackPopup,
      handleAction,
      handleFeedbackSubmit,
      handleFeedbackCancel,
    ]
  );

  return (
    <InteractionContext.Provider value={childContext}>
      <HostInternalContext.Provider value={hostInternalState}>
        {children}
      </HostInternalContext.Provider>
    </InteractionContext.Provider>
  );
}
