/**
 * FileDownload - File download component using InteractionContext.
 *
 * Features:
 * - File content preview
 * - Download button
 * - Tracks download status
 *
 * Registers itself with InteractionContext via updateProvider().
 * Title, prompt, and submit button are handled by InteractionHost.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { useInteraction } from "@/lib/interaction-context";

interface DownloadState {
  downloaded: boolean;
  filePath: string;
  error?: string;
}

export function FileDownload() {
  const { request, updateProvider, mode } = useInteraction();

  const isReadonly = mode.type === "readonly";

  // In readonly mode, get download status from response (handle both old and new formats)
  const readonlyDownloaded = isReadonly && (mode.response.file_written === true || mode.response.value === "downloaded");

  // Local state
  const [state, setState] = useState<DownloadState>({
    downloaded: false,
    filePath: "",
  });

  // Effective values - in readonly mode, use response data
  const effectiveDownloaded = isReadonly ? readonlyDownloaded : state.downloaded;

  // Keep ref in sync for getResponse closure
  const stateRef = useRef(state);
  stateRef.current = state;

  // Always valid - download is optional, user can continue without downloading
  const isValid = true;

  // Register provider with InteractionHost
  useEffect(() => {
    updateProvider({
      getResponse: () => ({
        // Server expects file_written and file_path fields
        file_written: true,
        file_path: stateRef.current.filePath || request.file_name || "",
      }),
      getState: () => ({
        isValid,
        selectedCount: 0,
        selectedGroupIds: [],
      }),
    });
  }, [isValid, updateProvider, request.file_name]);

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

      setState({
        downloaded: true,
        filePath: request.file_name || "",
        error: undefined,
      });
    } catch (e) {
      setState((prev) => ({
        ...prev,
        error: e instanceof Error ? e.message : "Download failed",
      }));
    }
  }, [request.file_content, request.file_name, request.file_content_type]);

  return (
    <div className={isReadonly ? "space-y-2" : "space-y-4"}>
      {/* File info */}
      <Card>
        <CardHeader className="py-2">
          <CardTitle className="text-sm font-medium flex items-center gap-2">
            <Download className="h-4 w-4" />
            {request.file_name || "file"}
            {request.file_content_type && (
              <span className="text-xs text-muted-foreground">
                ({request.file_content_type})
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="py-2">
          {/* Content preview */}
          <pre className={cn(
            "text-xs bg-muted p-2 rounded-md overflow-auto whitespace-pre-wrap font-mono",
            isReadonly ? "max-h-32" : "max-h-64"
          )}>
            {displayContent.slice(0, isReadonly ? 500 : 2000)}
            {displayContent.length > (isReadonly ? 500 : 2000) && "\n... (truncated)"}
          </pre>
        </CardContent>
      </Card>

      {/* Download button - available in both active and readonly modes */}
      <div className="flex items-center gap-4">
        <Button
          onClick={handleDownload}
          disabled={false}
          variant={effectiveDownloaded ? "outline" : "secondary"}
          size={isReadonly ? "sm" : "default"}
        >
          <Download className="h-4 w-4 mr-2" />
          {effectiveDownloaded ? "Downloaded" : "Download File"}
        </Button>
        {effectiveDownloaded && (
          <span className={cn("text-green-600", isReadonly ? "text-xs" : "text-sm")}>
            File downloaded successfully
          </span>
        )}
        {state.error && <span className="text-sm text-red-600">{state.error}</span>}
      </div>
    </div>
  );
}
