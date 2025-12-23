export { SelectListDropdown } from "./SelectListDropdown";
export { SelectListCheckbox } from "./SelectListCheckbox";
export { SelectListCards } from "./SelectListCards";
export { SelectListChips } from "./SelectListChips";

import type { ComponentVariant } from "../types";
import { SelectListDropdown } from "./SelectListDropdown";
import { SelectListCheckbox } from "./SelectListCheckbox";
import { SelectListCards } from "./SelectListCards";
import { SelectListChips } from "./SelectListChips";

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
