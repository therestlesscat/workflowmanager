/**
 * Controlled file input using text input for URLs.
 * Allows entering image URLs directly.
 */

import { useState, useCallback } from "react";
import { Link, Image as ImageIcon, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ControlledFileInputProps } from "../types";
import type { FileInputState } from "@/lib/interaction-state";

export function FileInputTextControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledFileInputProps) {
  const [inputValue, setInputValue] = useState(state.filePath || "");
  const [previewError, setPreviewError] = useState(false);

  const handleInputChange = useCallback(
    (value: string) => {
      setInputValue(value);
      setPreviewError(false);

      // Basic URL validation
      const isValidUrl = value.startsWith("http://") || value.startsWith("https://") || value.startsWith("data:");

      onStateChange({
        ...state,
        filePath: value,
        fileData: isValidUrl ? value : undefined,
        fileName: value.split("/").pop() || value,
        fileType: undefined, // Unknown for URLs
        isDirty: true,
        isValid: value.trim().length > 0,
      } as FileInputState);
    },
    [state, onStateChange]
  );

  const handleImageError = useCallback(() => {
    setPreviewError(true);
  }, []);

  const handleImageLoad = useCallback(() => {
    setPreviewError(false);
  }, []);

  const isUrl = inputValue.startsWith("http://") || inputValue.startsWith("https://");
  const isDataUrl = inputValue.startsWith("data:");
  const showPreview = (isUrl || isDataUrl) && inputValue.length > 0;

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
      )}

      {/* URL Input */}
      <div className="space-y-2">
        <Label htmlFor="file-url" className="flex items-center gap-2">
          <Link className="h-4 w-4" />
          Image URL
        </Label>
        <Input
          id="file-url"
          type="text"
          value={inputValue}
          onChange={(e) => handleInputChange(e.target.value)}
          placeholder="https://example.com/image.png or data:image/..."
          disabled={disabled}
        />
      </div>

      {/* Preview */}
      {showPreview && (
        <div className="space-y-2">
          <Label className="flex items-center gap-2">
            <ImageIcon className="h-4 w-4" />
            Preview
          </Label>
          <div className="relative rounded-lg overflow-hidden border bg-muted/30 min-h-[100px] flex items-center justify-center">
            {previewError ? (
              <div className="flex flex-col items-center gap-2 text-muted-foreground py-4">
                <AlertCircle className="h-8 w-8" />
                <p className="text-sm">Failed to load image</p>
              </div>
            ) : (
              <img
                src={inputValue}
                alt="Preview"
                className="max-h-[300px] w-full object-contain"
                onError={handleImageError}
                onLoad={handleImageLoad}
              />
            )}
          </div>
        </div>
      )}

      {/* Submit button */}
      {showSubmitButton && onSubmit && (
        <div className="flex gap-2 justify-end pt-2">
          <Button onClick={onSubmit} disabled={disabled || !state.isValid}>
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}
