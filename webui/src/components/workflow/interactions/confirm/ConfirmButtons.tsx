/**
 * Confirm dialog with button pair (Yes/No).
 * Good for: Clear binary choices, prominent decisions.
 */

import { Button } from "@/components/ui/button";
import type { BaseInteractionProps } from "../types";

export function ConfirmButtons({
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

      <div className="flex gap-3 pt-2">
        <Button
          variant="outline"
          onClick={() => handleConfirm(false)}
          disabled={disabled}
          className="flex-1"
        >
          {noLabel}
        </Button>
        <Button
          onClick={() => handleConfirm(true)}
          disabled={disabled}
          className="flex-1"
        >
          {yesLabel}
        </Button>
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
