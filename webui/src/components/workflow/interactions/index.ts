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

// Structured Select variants
export * from "./structured-select";
export { structuredSelectControlledVariants } from "./structured-select";

// Review Grouped variants
export * from "./review-grouped";
export { reviewGroupedControlledVariants } from "./review-grouped";

// File Input variants
export * from "./file-input";
export { fileInputControlledVariants } from "./file-input";

// Host components
export {
  InteractionHost,
  SelectListHost,
  TextInputHost,
  ConfirmHost,
  StructuredSelectHost,
  ReviewGroupedHost,
  FileInputHost,
} from "./InteractionHost";

// All variants grouped by interaction type
export const allVariants = {
  select_from_list: () => import("./select-list").then((m) => m.selectListVariants),
  text_input: () => import("./text-input").then((m) => m.textInputVariants),
  confirm: () => import("./confirm").then((m) => m.confirmVariants),
  select_from_structured: () => import("./structured-select").then((m) => m.structuredSelectControlledVariants),
  review_grouped: () => import("./review-grouped").then((m) => m.reviewGroupedControlledVariants),
  file_input: () => import("./file-input").then((m) => m.fileInputControlledVariants),
};
