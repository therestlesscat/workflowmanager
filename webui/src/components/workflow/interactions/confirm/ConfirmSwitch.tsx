/**
 * Confirm using a toggle switch.
 * Good for: Enable/disable settings, on/off states.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import type { BaseInteractionProps } from "../types";

export function ConfirmSwitch({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const [value, setValue] = useState(request.default_confirm ?? false);
  const yesLabel = request.yes_label || "Yes";
  const noLabel = request.no_label || "No";

  const handleSubmit = () => {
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

      <div className="flex items-center justify-between p-4 border rounded-lg">
        <div className="space-y-1">
          <Label className="text-base font-medium">
            {value ? yesLabel : noLabel}
          </Label>
          {request.description && (
            <p className="text-sm text-muted-foreground">{request.description}</p>
          )}
        </div>
        <Switch
          checked={value}
          onCheckedChange={setValue}
          disabled={disabled}
        />
      </div>

      <div className="flex gap-2 justify-end">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button onClick={handleSubmit} disabled={disabled}>
          Continue
        </Button>
      </div>
    </div>
  );
}
