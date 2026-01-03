/**
 * ObjectContainer - Pure styling container for object fields.
 *
 * No logic, just layout. SchemaRenderer handles all rendering decisions.
 */

import { type ReactNode } from "react";
import { cn } from "@/lib/utils";

interface ObjectContainerProps {
  /** Object field children */
  children: ReactNode;
  /** Additional CSS classes */
  className?: string;
}

export function ObjectContainer({ children, className }: ObjectContainerProps) {
  return (
    <div className={cn("space-y-1", className)}>
      {children}
    </div>
  );
}
