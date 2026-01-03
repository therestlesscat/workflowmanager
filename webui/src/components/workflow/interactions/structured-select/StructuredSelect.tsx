/**
 * StructuredSelect - Structured selection using InteractionContext.
 *
 * Uses SchemaInteractionHost for rendering and registers with
 * InteractionHost via updateProvider for response handling.
 */

import { useCallback, useEffect, useRef } from "react";
import { useInteraction } from "@/lib/interaction-context";
import {
  SchemaInteractionHost,
  type SchemaInteractionState,
} from "../schema-interaction";

/**
 * Convert selection state to server response format
 */
function buildSelectResponse(
  selectedPaths: string[][],
  selectedData: unknown[],
  multiSelect: boolean
) {
  // Convert paths to indices format expected by server
  // For single select, unwrap: [['items', '0']] -> ['items', '0']
  let resultIndices: (string | number | (string | number)[])[] = selectedPaths.map(
    (path) =>
      path.map((p) => {
        const num = parseInt(p, 10);
        return isNaN(num) ? p : num;
      })
  );

  if (!multiSelect && resultIndices.length === 1) {
    const itemPath = resultIndices[0];
    if (Array.isArray(itemPath)) {
      resultIndices = itemPath as (string | number)[];
    }
  }

  return {
    selected_indices: resultIndices,
    selected_options: selectedData.map((data, i) => ({
      data,
      index: selectedPaths[i] || [],
    })),
  };
}

export function StructuredSelect() {
  const { request, disabled, updateProvider } = useInteraction();

  const displayData = request.display_data || {};
  const multiSelect = displayData.multi_select === true;

  // Keep refs for getResponse closure
  const stateRef = useRef<SchemaInteractionState | null>(null);
  const multiSelectRef = useRef(multiSelect);
  multiSelectRef.current = multiSelect;

  // Handle state changes from SchemaInteractionHost
  const handleStateChange = useCallback((state: SchemaInteractionState) => {
    stateRef.current = state;
  }, []);

  // Register provider with InteractionHost
  useEffect(() => {
    updateProvider({
      getResponse: () => {
        const state = stateRef.current;
        if (!state) {
          return { selected_indices: [], selected_options: [] };
        }
        return buildSelectResponse(
          state.selectedPaths,
          state.selectedData,
          multiSelectRef.current
        );
      },
      getState: () => {
        const state = stateRef.current;
        return {
          isValid: state?.isValid ?? false,
          selectedCount: state?.selectedCount ?? 0,
          selectedGroupIds: [],
        };
      },
    });
  }, [updateProvider]);

  // Re-register when state changes to update isValid
  useEffect(() => {
    if (stateRef.current) {
      updateProvider({
        getResponse: () => {
          const state = stateRef.current;
          if (!state) {
            return { selected_indices: [], selected_options: [] };
          }
          return buildSelectResponse(
            state.selectedPaths,
            state.selectedData,
            multiSelectRef.current
          );
        },
        getState: () => {
          const state = stateRef.current;
          return {
            isValid: state?.isValid ?? false,
            selectedCount: state?.selectedCount ?? 0,
            selectedGroupIds: [],
          };
        },
      });
    }
  }, [stateRef.current?.isValid, stateRef.current?.selectedCount, updateProvider]);

  return (
    <SchemaInteractionHost
      request={request}
      mode="select"
      variant="cards"
      disabled={disabled}
      onStateChange={handleStateChange}
    />
  );
}
