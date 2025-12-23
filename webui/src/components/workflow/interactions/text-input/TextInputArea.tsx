/**
 * Multi-line textarea input with character count.
 * Good for: Long text, descriptions, multi-line content.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import type { BaseInteractionProps } from "../types";

export function TextInputArea({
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

  const isValid = request.allow_empty || value.trim().length > 0;
  const charCount = value.length;

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <Label className="text-sm text-muted-foreground">{request.prompt}</Label>
      )}

      <div className="space-y-2">
        <Textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={request.placeholder || "Enter text..."}
          disabled={disabled}
          rows={6}
          className="resize-y min-h-[120px]"
          autoFocus
        />
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{request.description || "Use Enter for new lines"}</span>
          <span>{charCount} characters</span>
        </div>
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
