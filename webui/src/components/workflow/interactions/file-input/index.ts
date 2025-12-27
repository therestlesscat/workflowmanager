// Controlled variants
export { FileInputDropzoneControlled } from "./FileInputDropzoneControlled";
export { FileInputTextControlled } from "./FileInputTextControlled";

import type { ControlledVariant } from "../types";
import type { FileInputState } from "@/lib/interaction-state";

import { FileInputDropzoneControlled } from "./FileInputDropzoneControlled";
import { FileInputTextControlled } from "./FileInputTextControlled";

export const fileInputControlledVariants: ControlledVariant<FileInputState>[] = [
  {
    id: "dropzone",
    name: "Dropzone",
    description: "Drag-and-drop file upload with preview.",
    component: FileInputDropzoneControlled,
  },
  {
    id: "text",
    name: "URL Input",
    description: "Enter image URL directly with preview.",
    component: FileInputTextControlled,
  },
];
