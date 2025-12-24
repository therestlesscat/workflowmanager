// Uncontrolled variants (legacy)
export { ConfirmButtons } from "./ConfirmButtons";
export { ConfirmSwitch } from "./ConfirmSwitch";
export { ConfirmRadio } from "./ConfirmRadio";
export { ConfirmCard } from "./ConfirmCard";

// Controlled variants
export { ConfirmButtonsControlled } from "./ConfirmButtonsControlled";
export { ConfirmCardsControlled } from "./ConfirmCardsControlled";

import type { ComponentVariant, ControlledVariant } from "../types";
import type { ConfirmState } from "@/lib/interaction-state";

// Legacy uncontrolled variants
import { ConfirmButtons } from "./ConfirmButtons";
import { ConfirmSwitch } from "./ConfirmSwitch";
import { ConfirmRadio } from "./ConfirmRadio";
import { ConfirmCard } from "./ConfirmCard";

// Controlled variants
import { ConfirmButtonsControlled } from "./ConfirmButtonsControlled";
import { ConfirmCardsControlled } from "./ConfirmCardsControlled";

export const confirmVariants: ComponentVariant[] = [
  {
    id: "buttons",
    name: "Button Pair",
    description: "Side-by-side Yes/No buttons. Classic confirmation pattern.",
    component: ConfirmButtons,
  },
  {
    id: "switch",
    name: "Toggle Switch",
    description: "On/off toggle with explicit submit. Good for settings.",
    component: ConfirmSwitch,
  },
  {
    id: "radio",
    name: "Radio Buttons",
    description: "Radio selection with submit. Clear, explicit choice.",
    component: ConfirmRadio,
  },
  {
    id: "cards",
    name: "Click Cards",
    description: "Large clickable cards. Prominent, visual choice.",
    component: ConfirmCard,
  },
];

export const confirmControlledVariants: ControlledVariant<ConfirmState>[] = [
  {
    id: "buttons",
    name: "Button Pair",
    description: "Side-by-side Yes/No buttons. Classic confirmation pattern.",
    component: ConfirmButtonsControlled,
  },
  {
    id: "cards",
    name: "Visual Cards",
    description: "Large clickable cards with icons. Prominent, visual choice.",
    component: ConfirmCardsControlled,
  },
];
