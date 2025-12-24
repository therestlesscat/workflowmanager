// Uncontrolled variants (legacy)
export { TextInputSimple } from "./TextInputSimple";
export { TextInputArea } from "./TextInputArea";
export { TextInputCard } from "./TextInputCard";

// Controlled variants
export { TextInputSimpleControlled } from "./TextInputSimpleControlled";
export { TextInputEnhancedControlled } from "./TextInputEnhancedControlled";

import type { ComponentVariant, ControlledVariant } from "../types";
import type { TextInputState } from "@/lib/interaction-state";

// Legacy uncontrolled variants
import { TextInputSimple } from "./TextInputSimple";
import { TextInputArea } from "./TextInputArea";
import { TextInputCard } from "./TextInputCard";

// Controlled variants
import { TextInputSimpleControlled } from "./TextInputSimpleControlled";
import { TextInputEnhancedControlled } from "./TextInputEnhancedControlled";

export const textInputVariants: ComponentVariant[] = [
  {
    id: "simple",
    name: "Simple Input",
    description: "Basic single-line input. Good for short text like names or titles.",
    component: TextInputSimple,
  },
  {
    id: "textarea",
    name: "Text Area",
    description: "Multi-line textarea with character count. For longer content.",
    component: TextInputArea,
  },
  {
    id: "card",
    name: "Card Input",
    description: "Prominent card-based input. Best for important questions.",
    component: TextInputCard,
  },
];

export const textInputControlledVariants: ControlledVariant<TextInputState>[] = [
  {
    id: "simple",
    name: "Simple Input",
    description: "Basic text input or textarea for multiline.",
    component: TextInputSimpleControlled,
  },
  {
    id: "enhanced",
    name: "Enhanced Input",
    description: "Input with character count, clear button, and default value helper.",
    component: TextInputEnhancedControlled,
  },
];
