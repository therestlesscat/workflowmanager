/**
 * ArrayContainer - Pure styling container for array items.
 *
 * No logic, just layout. SchemaRenderer handles all rendering decisions.
 */

import { type ReactNode } from "react";
import { cn } from "@/lib/utils";

interface ArrayContainerProps {
  /** Optional label for the array */
  label?: string;
  /** Array item children */
  children: ReactNode;
  /** Additional CSS classes */
  className?: string;
}

export function ArrayContainer({ label, children, className }: ArrayContainerProps) {
  return (
    <div className={cn("space-y-1", className)}>
      {label && (
        <h4 className="text-sm font-medium text-muted-foreground">{label}</h4>
      )}
      {children}
    </div>
  );
}
