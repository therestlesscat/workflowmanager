/**
 * TextInputEnhanced - Text input component using InteractionContext.
 *
 * Features:
 * - Character count display
 * - Clear button
 * - Multiline support
 *
 * Registers itself with InteractionContext via updateProvider().
 * Title, prompt, and submit button are handled by InteractionHost.
 */

import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { useInteraction } from "@/lib/interaction-context";

export function TextInputEnhanced() {
  const { request, disabled, updateProvider } = useInteraction();

  // Local state - initialize with default value if provided
  const [value, setValue] = useState(request.default_value || "");
  const [isDirty, setIsDirty] = useState(false);

  // Keep ref in sync for getResponse closure
  const valueRef = useRef(value);
  valueRef.current = value;

  // Derived values
  const allowEmpty = request.allow_empty ?? false;
  const isValid = allowEmpty || value.trim().length > 0;
  const charCount = value.length;
  const hasContent = charCount > 0;

  // Register provider with InteractionHost
  useEffect(() => {
    updateProvider({
      getResponse: () => ({
        value: valueRef.current,
      }),
      getState: () => ({
        isValid,
        selectedCount: 0,
        selectedGroupIds: [],
      }),
    });
  }, [isValid, updateProvider]);

  const handleChange = (newValue: string) => {
    setValue(newValue);
    setIsDirty(true);
  };

  const handleClear = () => {
    setValue("");
    setIsDirty(true);
  };

  return (
    <div className="space-y-2">
      <div className="relative">
        {request.multiline ? (
          <Textarea
            id="text-input-enhanced"
            value={value}
            onChange={(e) => handleChange(e.target.value)}
            placeholder={request.placeholder || "Enter text..."}
            disabled={disabled}
            rows={5}
            className={cn(
              "resize-y min-h-[120px] pr-10",
              !isValid && isDirty && "border-destructive"
            )}
          />
        ) : (
          <Input
            id="text-input-enhanced"
            type="text"
            value={value}
            onChange={(e) => handleChange(e.target.value)}
            placeholder={request.placeholder || "Enter text..."}
            disabled={disabled}
            className={cn(
              "pr-10",
              !isValid && isDirty && "border-destructive"
            )}
          />
        )}

        {hasContent && !disabled && (
          <button
            type="button"
            onClick={handleClear}
            className={cn(
              "absolute right-2 text-muted-foreground hover:text-foreground",
              request.multiline ? "top-2" : "top-1/2 -translate-y-1/2"
            )}
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <div>
          {!isValid && isDirty && (
            <span className="text-destructive">Input is required</span>
          )}
        </div>
        <span>{charCount} characters</span>
      </div>
    </div>
  );
}
