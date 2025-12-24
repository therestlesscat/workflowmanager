// Uncontrolled variants (legacy)
export { SelectListDropdown } from "./SelectListDropdown";
export { SelectListCheckbox } from "./SelectListCheckbox";
export { SelectListCards } from "./SelectListCards";
export { SelectListChips } from "./SelectListChips";

// Controlled variants
export { SelectListDropdownControlled } from "./SelectListDropdownControlled";
export { SelectListCheckboxControlled } from "./SelectListCheckboxControlled";
export { SelectListCardsControlled } from "./SelectListCardsControlled";
export { SelectListChipsControlled } from "./SelectListChipsControlled";

import type { ComponentVariant, ControlledVariant } from "../types";
import type { SelectListState } from "@/lib/interaction-state";

// Legacy uncontrolled variants
import { SelectListDropdown } from "./SelectListDropdown";
import { SelectListCheckbox } from "./SelectListCheckbox";
import { SelectListCards } from "./SelectListCards";
import { SelectListChips } from "./SelectListChips";

// Controlled variants
import { SelectListDropdownControlled } from "./SelectListDropdownControlled";
import { SelectListCheckboxControlled } from "./SelectListCheckboxControlled";
import { SelectListCardsControlled } from "./SelectListCardsControlled";
import { SelectListChipsControlled } from "./SelectListChipsControlled";

export const selectListVariants: ComponentVariant[] = [
  {
    id: "dropdown",
    name: "Dropdown",
    description: "Compact dropdown with checkboxes. Good for limited space with many options.",
    component: SelectListDropdown,
  },
  {
    id: "checkbox",
    name: "Checkbox List",
    description: "Traditional checkbox list. All options visible, easy to scan.",
    component: SelectListCheckbox,
  },
  {
    id: "cards",
    name: "Cards",
    description: "Clickable cards with visual prominence. Best for fewer options with descriptions.",
    component: SelectListCards,
  },
  {
    id: "chips",
    name: "Chips/Pills",
    description: "Toggle chips for compact display. Great for tags or categories.",
    component: SelectListChips,
  },
];

export const selectListControlledVariants: ControlledVariant<SelectListState>[] = [
  {
    id: "dropdown",
    name: "Dropdown",
    description: "Compact dropdown with checkboxes. Good for limited space with many options.",
    component: SelectListDropdownControlled,
  },
  {
    id: "checkbox",
    name: "Checkbox List",
    description: "Traditional checkbox list. All options visible, easy to scan.",
    component: SelectListCheckboxControlled,
  },
  {
    id: "cards",
    name: "Cards",
    description: "Clickable cards with visual prominence. Best for fewer options with descriptions.",
    component: SelectListCardsControlled,
  },
  {
    id: "chips",
    name: "Chips/Pills",
    description: "Toggle chips for compact display. Great for tags or categories.",
    component: SelectListChipsControlled,
  },
];
