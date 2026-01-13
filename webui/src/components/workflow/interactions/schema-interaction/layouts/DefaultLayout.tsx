/**
 * DefaultLayout - Simple container for children.
 * Used when no specific layout is specified.
 */

import React from "react";
import { registerLayout } from "./registry";
import type { LayoutProps } from "./types";

export const DefaultLayout: React.FC<LayoutProps> = ({ children }) => {
  return <div className="space-y-2">{children}</div>;
};

registerLayout("default", DefaultLayout);
