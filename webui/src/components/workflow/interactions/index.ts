// Types
export * from "./types";

// Select List variants
export * from "./select-list";
export { selectListVariants } from "./select-list";

// Text Input variants
export * from "./text-input";
export { textInputVariants } from "./text-input";

// Confirm variants
export * from "./confirm";
export { confirmVariants } from "./confirm";

// All variants grouped by interaction type
export const allVariants = {
  select_from_list: () => import("./select-list").then((m) => m.selectListVariants),
  text_input: () => import("./text-input").then((m) => m.textInputVariants),
  confirm: () => import("./confirm").then((m) => m.confirmVariants),
};
