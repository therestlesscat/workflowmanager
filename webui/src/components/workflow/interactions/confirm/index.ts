export { ConfirmButtons } from "./ConfirmButtons";
export { ConfirmSwitch } from "./ConfirmSwitch";
export { ConfirmRadio } from "./ConfirmRadio";
export { ConfirmCard } from "./ConfirmCard";

import type { ComponentVariant } from "../types";
import { ConfirmButtons } from "./ConfirmButtons";
import { ConfirmSwitch } from "./ConfirmSwitch";
import { ConfirmRadio } from "./ConfirmRadio";
import { ConfirmCard } from "./ConfirmCard";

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
