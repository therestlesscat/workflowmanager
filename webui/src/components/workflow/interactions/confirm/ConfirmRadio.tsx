/**
 * Confirm using radio buttons.
 * Good for: Explicit selection, survey-style questions.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Label } from "@/components/ui/label";
import type { BaseInteractionProps } from "../types";

export function ConfirmRadio({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const [value, setValue] = useState<string | undefined>(
    request.default_confirm !== undefined
      ? request.default_confirm
        ? "yes"
        : "no"
      : undefined
  );
  const yesLabel = request.yes_label || "Yes";
  const noLabel = request.no_label || "No";

  const handleSubmit = () => {
    onSubmit({ value: value === "yes" });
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

      <RadioGroup
        value={value}
        onValueChange={setValue}
        disabled={disabled}
        className="space-y-3"
      >
        <div className="flex items-center space-x-3 p-3 border rounded-lg hover:bg-accent cursor-pointer">
          <RadioGroupItem value="yes" id="confirm-yes" />
          <Label htmlFor="confirm-yes" className="flex-1 cursor-pointer font-medium">
            {yesLabel}
          </Label>
        </div>
        <div className="flex items-center space-x-3 p-3 border rounded-lg hover:bg-accent cursor-pointer">
          <RadioGroupItem value="no" id="confirm-no" />
          <Label htmlFor="confirm-no" className="flex-1 cursor-pointer font-medium">
            {noLabel}
          </Label>
        </div>
      </RadioGroup>

      <div className="flex gap-2 justify-end">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button onClick={handleSubmit} disabled={disabled || !value}>
          Continue
        </Button>
      </div>
    </div>
  );
}
