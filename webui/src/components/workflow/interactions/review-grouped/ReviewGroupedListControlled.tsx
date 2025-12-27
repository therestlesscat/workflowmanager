/**
 * Controlled review grouped using a simple list view.
 * Displays grouped content in a compact list format.
 */

import { useState } from "react";
import { MessageSquare, Check, RotateCcw, ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ControlledReviewGroupedProps } from "../types";
import type { ReviewGroupedState } from "@/lib/interaction-state";

interface GroupData {
  key: string;
  label: string;
  data: unknown;
}

interface RetryableOption {
  id: string;
  mode: string;
  label: string;
  feedback?: {
    enabled?: boolean;
    per_group?: boolean;
    prompt?: string;
    default_message?: string;
  };
}

function parseGroups(
  data: unknown,
  schema: Record<string, unknown>
): GroupData[] {
  const groups: GroupData[] = [];

  if (!data || typeof data !== "object") {
    return groups;
  }

  const dataObj = data as Record<string, unknown>;
  const schemaProps = (schema.properties || {}) as Record<string, Record<string, unknown>>;

  let rootData = dataObj;
  let rootSchema = schemaProps;

  for (const [key, propSchema] of Object.entries(schemaProps)) {
    if (propSchema.type === "object" && propSchema.display !== false) {
      if (key in dataObj && typeof dataObj[key] === "object") {
        rootData = dataObj[key] as Record<string, unknown>;
        rootSchema = (propSchema.properties || {}) as Record<string, Record<string, unknown>>;
        break;
      }
    }
  }

  for (const [key, value] of Object.entries(rootData)) {
    const propSchema = rootSchema[key] || {};
    const displayLabel = (propSchema.display_label as string) || key.replace(/_/g, " ");

    groups.push({
      key,
      label: displayLabel,
      data: value,
    });
  }

  return groups;
}

function renderCompactValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "string") {
    return value.length > 150 ? value.slice(0, 150) + "..." : value;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return `[${value.length} items]`;
  }
  if (typeof value === "object") {
    return `{${Object.keys(value as object).length} fields}`;
  }
  return String(value);
}

export function ReviewGroupedListControlled({
  request,
  state,
  onStateChange,
  disabled,
  showSubmitButton = true,
  onSubmit,
}: ControlledReviewGroupedProps) {
  const displayData = request.display_data || {};
  const schema = (displayData.schema || {}) as Record<string, unknown>;
  const data = displayData.data;
  const retryable = displayData.retryable as { options?: RetryableOption[] } | undefined;

  const groups = parseGroups(data, schema);
  const [editingFeedback, setEditingFeedback] = useState<string | null>(null);
  const [currentFeedback, setCurrentFeedback] = useState("");

  const perGroupFeedback = retryable?.options?.some(
    (opt) => opt.feedback?.per_group
  ) ?? false;

  const handleEditFeedback = (groupKey: string) => {
    setEditingFeedback(groupKey);
    setCurrentFeedback(state.feedbackByGroup[groupKey] || "");
  };

  const handleSaveFeedback = () => {
    if (!editingFeedback) return;

    const newFeedbackByGroup = {
      ...state.feedbackByGroup,
      [editingFeedback]: currentFeedback,
    };

    const newRetryGroups = currentFeedback
      ? [...new Set([...state.retryGroups, editingFeedback])]
      : state.retryGroups.filter((g) => g !== editingFeedback);

    onStateChange({
      ...state,
      feedbackByGroup: newFeedbackByGroup,
      retryGroups: newRetryGroups,
      isDirty: true,
    } as ReviewGroupedState);

    setEditingFeedback(null);
    setCurrentFeedback("");
  };

  const hasFeedback = Object.keys(state.feedbackByGroup).some(
    (k) => state.feedbackByGroup[k]
  );

  return (
    <div className="space-y-4">
      {request.title && (
        <h3 className="text-lg font-semibold">{request.title}</h3>
      )}
      {request.prompt && (
        <p className="text-sm text-muted-foreground">{request.prompt}</p>
      )}

      <ScrollArea className="h-[350px] pr-4">
        <div className="space-y-4">
          {groups.map((group, idx) => {
            const groupFeedback = state.feedbackByGroup[group.key];

            return (
              <div key={group.key}>
                {idx > 0 && <Separator className="my-4" />}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h4 className="font-medium capitalize">{group.label}</h4>
                    {groupFeedback && (
                      <Badge variant="outline" className="text-xs">
                        <MessageSquare className="h-3 w-3 mr-1" />
                        Has feedback
                      </Badge>
                    )}
                  </div>

                  <div className="text-sm text-muted-foreground pl-2 border-l-2">
                    {renderCompactValue(group.data)}
                  </div>

                  {perGroupFeedback && (
                    <div className="mt-2">
                      {editingFeedback === group.key ? (
                        <div className="space-y-2">
                          <Textarea
                            value={currentFeedback}
                            onChange={(e) => setCurrentFeedback(e.target.value)}
                            placeholder="Feedback for regeneration..."
                            className="min-h-[60px] text-sm"
                            disabled={disabled}
                          />
                          <div className="flex gap-2 justify-end">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setEditingFeedback(null)}
                            >
                              Cancel
                            </Button>
                            <Button size="sm" onClick={handleSaveFeedback}>
                              Save
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleEditFeedback(group.key)}
                            disabled={disabled}
                            className="h-7 text-xs"
                          >
                            <MessageSquare className="h-3 w-3 mr-1" />
                            {groupFeedback ? "Edit" : "Add"} feedback
                          </Button>
                          {groupFeedback && (
                            <p className="text-xs text-muted-foreground mt-1 pl-2">
                              {groupFeedback}
                            </p>
                          )}
                        </>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {groups.length === 0 && (
            <div className="text-center text-muted-foreground py-8">
              No content to review
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Options */}
      {retryable?.options && (
        <div className="space-y-2 pt-2 border-t">
          <div className="flex flex-wrap gap-2">
            {retryable.options.map((option) => {
              const Icon =
                option.mode === "continue"
                  ? Check
                  : option.mode === "retry"
                  ? RotateCcw
                  : ArrowLeft;

              const isRetryWithFeedback = option.mode === "retry" && hasFeedback;

              return (
                <Button
                  key={option.id}
                  variant={option.mode === "continue" ? "default" : "outline"}
                  size="sm"
                  disabled={disabled}
                  onClick={() => {
                    onStateChange({
                      ...state,
                      isDirty: true,
                      isValid: true,
                    });
                    if (onSubmit) onSubmit();
                  }}
                  className={cn(
                    isRetryWithFeedback && "ring-2 ring-primary ring-offset-2"
                  )}
                >
                  <Icon className="h-4 w-4 mr-2" />
                  {option.label}
                  {isRetryWithFeedback && (
                    <Badge variant="secondary" className="ml-2 text-xs">
                      {Object.keys(state.feedbackByGroup).filter(
                        (k) => state.feedbackByGroup[k]
                      ).length}
                    </Badge>
                  )}
                </Button>
              );
            })}
          </div>
        </div>
      )}

      {showSubmitButton && onSubmit && !retryable?.options && (
        <div className="flex gap-2 justify-end pt-2">
          <Button onClick={onSubmit} disabled={disabled}>
            Continue
          </Button>
        </div>
      )}
    </div>
  );
}
