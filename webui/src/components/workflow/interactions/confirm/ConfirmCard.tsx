/**
 * Confirm using clickable cards.
 * Good for: Prominent choices, options with descriptions.
 */

import { Check, X } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { BaseInteractionProps } from "../types";

export function ConfirmCard({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const yesLabel = request.yes_label || "Yes";
  const noLabel = request.no_label || "No";

  const handleConfirm = (value: boolean) => {
    onSubmit({ value });
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-muted-foreground">{request.prompt}</p>
      )}
      {request.description && (
        <p className="text-sm text-muted-foreground">{request.description}</p>
      )}

      <div className="grid grid-cols-2 gap-4 pt-2">
        <Card
          className={cn(
            "p-6 cursor-pointer transition-all hover:border-destructive hover:bg-destructive/5",
            disabled && "opacity-50 cursor-not-allowed"
          )}
          onClick={() => !disabled && handleConfirm(false)}
        >
          <div className="flex flex-col items-center gap-3 text-center">
            <div className="h-12 w-12 rounded-full bg-destructive/10 flex items-center justify-center">
              <X className="h-6 w-6 text-destructive" />
            </div>
            <span className="font-medium text-lg">{noLabel}</span>
          </div>
        </Card>

        <Card
          className={cn(
            "p-6 cursor-pointer transition-all hover:border-primary hover:bg-primary/5",
            disabled && "opacity-50 cursor-not-allowed"
          )}
          onClick={() => !disabled && handleConfirm(true)}
        >
          <div className="flex flex-col items-center gap-3 text-center">
            <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center">
              <Check className="h-6 w-6 text-primary" />
            </div>
            <span className="font-medium text-lg">{yesLabel}</span>
          </div>
        </Card>
      </div>

      {onCancel && (
        <div className="flex justify-center pt-2">
          <Button variant="ghost" size="sm" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        </div>
      )}
    </div>
  );
}
