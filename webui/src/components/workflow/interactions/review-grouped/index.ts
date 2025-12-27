// Controlled variants
export { ReviewGroupedCardsControlled } from "./ReviewGroupedCardsControlled";
export { ReviewGroupedListControlled } from "./ReviewGroupedListControlled";

import type { ControlledVariant } from "../types";
import type { ReviewGroupedState } from "@/lib/interaction-state";

import { ReviewGroupedCardsControlled } from "./ReviewGroupedCardsControlled";
import { ReviewGroupedListControlled } from "./ReviewGroupedListControlled";

export const reviewGroupedControlledVariants: ControlledVariant<ReviewGroupedState>[] = [
  {
    id: "cards",
    name: "Expandable Cards",
    description: "Collapsible cards for each group with inline feedback.",
    component: ReviewGroupedCardsControlled,
  },
  {
    id: "list",
    name: "Compact List",
    description: "Simple list view with compact content display.",
    component: ReviewGroupedListControlled,
  },
];
