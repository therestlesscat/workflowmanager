/**
 * Shared types for interaction components.
 */

import type { InteractionRequest, InteractionResponseData, SelectOption } from "@/lib/types";

// Base props all interaction components receive
export interface BaseInteractionProps {
  request: InteractionRequest;
  onSubmit: (response: InteractionResponseData) => void;
  onCancel?: () => void;
  disabled?: boolean;
}

// For multi-select interactions
export interface SelectionState {
  selectedIndices: number[];
  selectedOptions: SelectOption[];
  customValue?: string;
}

// Variant type for component showcase
export type ComponentVariant = {
  id: string;
  name: string;
  description: string;
  component: React.ComponentType<BaseInteractionProps>;
};
