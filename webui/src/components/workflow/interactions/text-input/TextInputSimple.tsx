/**
 * Simple single-line text input.
 * Good for: Short inputs like names, titles, single values.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { BaseInteractionProps } from "../types";

export function TextInputSimple({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const [value, setValue] = useState(request.default_value || "");

  const handleSubmit = () => {
    onSubmit({
      value,
      custom_value: value,
    });
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey && isValid) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const isValid = request.allow_empty || value.trim().length > 0;

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <Label className="text-sm text-muted-foreground">{request.prompt}</Label>
      )}

      <div className="space-y-2">
        <Input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={request.placeholder || "Enter text..."}
          disabled={disabled}
          autoFocus
        />
        {request.description && (
          <p className="text-xs text-muted-foreground">{request.description}</p>
        )}
      </div>

      <div className="flex gap-2 justify-end">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={disabled}>
            Cancel
          </Button>
        )}
        <Button onClick={handleSubmit} disabled={disabled || !isValid}>
          Continue
        </Button>
      </div>
    </div>
  );
}
