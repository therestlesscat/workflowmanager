// Controlled variants
export { FileDownloadControlled } from "./FileDownloadControlled";

import type { ControlledVariant } from "../types";
import type { FileDownloadState } from "@/lib/interaction-state";

import { FileDownloadControlled } from "./FileDownloadControlled";

export const fileDownloadControlledVariants: ControlledVariant<FileDownloadState>[] = [
  {
    id: "default",
    name: "Default",
    description: "Download file with preview.",
    component: FileDownloadControlled,
  },
];
