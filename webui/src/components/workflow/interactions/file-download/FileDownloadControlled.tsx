/**
 * FileDownloadControlled - Controlled component for file download interaction.
 * Displays file content and provides download functionality.
 */

import { useCallback, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { InteractionRequest } from "@/lib/types";
import type { FileDownloadState } from "@/lib/interaction-state";
import type { ControlledInteractionProps } from "../types";

export function FileDownloadControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledInteractionProps<FileDownloadState>) {
  // Format content for display
  const displayContent = useMemo(() => {
    if (!request.file_content) return "";
    if (request.file_content_type === "json") {
      try {
        const parsed =
          typeof request.file_content === "string"
            ? JSON.parse(request.file_content)
            : request.file_content;
        return JSON.stringify(parsed, null, 2);
      } catch {
        return String(request.file_content);
      }
    }
    return String(request.file_content);
  }, [request.file_content, request.file_content_type]);

  // Handle download
  const handleDownload = useCallback(() => {
    try {
      const content = request.file_content || "";
      const blob = new Blob(
        [typeof content === "string" ? content : JSON.stringify(content, null, 2)],
        {
          type: request.file_content_type === "json" ? "application/json" : "text/plain",
        }
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = request.file_name || "download.txt";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      onStateChange({
        ...state,
        downloaded: true,
        filePath: request.file_name || "",
        error: undefined,
        isDirty: true,
        isValid: true,
      });
    } catch (e) {
      onStateChange({
        ...state,
        error: e instanceof Error ? e.message : "Download failed",
        isDirty: true,
        isValid: false,
      });
    }
  }, [request.file_content, request.file_name, request.file_content_type, state, onStateChange]);

  return (
    <div className="space-y-4">
      {/* File info */}
      <Card>
        <CardHeader className="py-3">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            📄 {request.file_name || "file"}
            {request.file_content_type && (
              <span className="text-xs text-muted-foreground">
                ({request.file_content_type})
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="py-3">
          {/* Content preview */}
          <pre className="text-xs bg-muted p-3 rounded-md overflow-auto max-h-64 whitespace-pre-wrap font-mono">
            {displayContent.slice(0, 2000)}
            {displayContent.length > 2000 && "\n... (truncated)"}
          </pre>
        </CardContent>
      </Card>

      {/* Download button */}
      <div className="flex items-center gap-4">
        <Button
          onClick={handleDownload}
          disabled={disabled}
          variant={state.downloaded ? "outline" : "secondary"}
        >
          {state.downloaded ? "✓ Downloaded" : "Download File"}
        </Button>
        {state.downloaded && (
          <span className="text-sm text-green-600">File downloaded successfully</span>
        )}
        {state.error && <span className="text-sm text-red-600">{state.error}</span>}
      </div>

      {/* Submit button */}
      {showSubmitButton && onSubmit && (
        <div className="flex justify-end">
          <Button onClick={onSubmit} disabled={disabled || !state.isValid}>
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}
