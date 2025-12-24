/**
 * Controlled simple text input variant.
 * Basic single-line or multiline input field.
 */

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import type { ControlledTextInputProps } from "../types";
import { validateTextInputState } from "@/lib/interaction-state";

export function TextInputSimpleControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledTextInputProps) {
  const allowEmpty = request.allow_empty ?? false;
  const validatedState = validateTextInputState(state, allowEmpty);

  const handleChange = (value: string) => {
    onStateChange({
      ...state,
      value,
      isDirty: true,
      isValid: allowEmpty || value.trim().length > 0,
    });
  };

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <Label htmlFor="text-input" className="text-sm text-muted-foreground">
          {request.prompt}
        </Label>
      )}

      <div className="space-y-2">
        {request.multiline ? (
          <Textarea
            id="text-input"
            value={state.value}
            onChange={(e) => handleChange(e.target.value)}
            placeholder={request.placeholder || "Enter text..."}
            disabled={disabled}
            rows={5}
            className="resize-y min-h-[120px]"
          />
        ) : (
          <Input
            id="text-input"
            type="text"
            value={state.value}
            onChange={(e) => handleChange(e.target.value)}
            placeholder={request.placeholder || "Enter text..."}
            disabled={disabled}
          />
        )}

        {request.default_value && !state.isDirty && (
          <p className="text-xs text-muted-foreground">
            Default: {request.default_value}
          </p>
        )}
      </div>

      {showSubmitButton && onSubmit && (
        <div className="flex justify-end">
          <Button
            onClick={onSubmit}
            disabled={disabled || !validatedState.isValid}
          >
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}
