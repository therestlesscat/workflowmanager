/**
 * Text input in a card with prominent styling.
 * Good for: Important inputs, main workflow questions.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BaseInteractionProps } from "../types";

export function TextInputCard({
  request,
  onSubmit,
  onCancel,
  disabled,
}: BaseInteractionProps) {
  const [value, setValue] = useState(request.default_value || "");
  const isMultiline = request.multiline;

  const handleSubmit = () => {
    onSubmit({
      value,
      custom_value: value,
    });
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey && !isMultiline && isValid) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const isValid = request.allow_empty || value.trim().length > 0;

  return (
    <Card className="w-full">
      <CardHeader>
        {request.title && <CardTitle>{request.title}</CardTitle>}
        {request.prompt && (
          <CardDescription className="text-base">{request.prompt}</CardDescription>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {isMultiline ? (
          <Textarea
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder={request.placeholder || "Enter your response..."}
            disabled={disabled}
            rows={5}
            className="resize-y"
            autoFocus
          />
        ) : (
          <Input
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={request.placeholder || "Enter your response..."}
            disabled={disabled}
            className="text-lg py-6"
            autoFocus
          />
        )}

        {request.description && (
          <p className="text-sm text-muted-foreground">{request.description}</p>
        )}

        <div className="flex gap-2 justify-end pt-2">
          {onCancel && (
            <Button variant="outline" onClick={onCancel} disabled={disabled}>
              Cancel
            </Button>
          )}
          <Button onClick={handleSubmit} disabled={disabled || !isValid} size="lg">
            Continue
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
