export { TextInputSimple } from "./TextInputSimple";
export { TextInputArea } from "./TextInputArea";
export { TextInputCard } from "./TextInputCard";

import type { ComponentVariant } from "../types";
import { TextInputSimple } from "./TextInputSimple";
import { TextInputArea } from "./TextInputArea";
import { TextInputCard } from "./TextInputCard";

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
