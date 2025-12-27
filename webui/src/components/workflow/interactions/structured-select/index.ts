// Controlled variants
export { StructuredSelectCardsControlled } from "./StructuredSelectCardsControlled";
export { StructuredSelectListControlled } from "./StructuredSelectListControlled";

import type { ControlledVariant } from "../types";
import type { StructuredSelectState } from "@/lib/interaction-state";

import { StructuredSelectCardsControlled } from "./StructuredSelectCardsControlled";
import { StructuredSelectListControlled } from "./StructuredSelectListControlled";

export const structuredSelectControlledVariants: ControlledVariant<StructuredSelectState>[] = [
  {
    id: "cards",
    name: "Expandable Cards",
    description: "Grouped cards with expandable sections. Best for hierarchical data.",
    component: StructuredSelectCardsControlled,
  },
  {
    id: "list",
    name: "Flat List",
    description: "Simple list with section headers. Good for scanning all options.",
    component: StructuredSelectListControlled,
  },
];
