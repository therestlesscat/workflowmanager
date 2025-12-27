/**
 * Controlled review grouped using expandable cards.
 * Displays grouped content for review with per-group feedback options.
 */

import { useState } from "react";
import { ChevronDown, ChevronRight, MessageSquare, Check, RotateCcw, ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import type { ControlledReviewGroupedProps } from "../types";
import type { ReviewGroupedState } from "@/lib/interaction-state";

interface GroupData {
  key: string;
  label: string;
  data: unknown;
  schema?: Record<string, unknown>;
}

interface RetryableOption {
  id: string;
  mode: string;
  label: string;
  shortcut?: string;
  target_module?: string;
  target_step?: string;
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

  // Find root data - may be wrapped in a container object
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

  // Extract groups from root data
  for (const [key, value] of Object.entries(rootData)) {
    const propSchema = rootSchema[key] || {};
    const displayLabel = (propSchema.display_label as string) || key.replace(/_/g, " ");

    groups.push({
      key,
      label: displayLabel,
      data: value,
      schema: propSchema,
    });
  }

  return groups;
}

function renderValue(value: unknown, indent = 0): React.ReactNode {
  if (value === null || value === undefined) {
    return <span className="text-muted-foreground italic">—</span>;
  }

  if (typeof value === "string") {
    // Check if it's a long string that should be rendered as a block
    if (value.length > 100 || value.includes("\n")) {
      return (
        <pre className="text-sm whitespace-pre-wrap bg-muted/50 p-2 rounded mt-1 max-h-[200px] overflow-y-auto">
          {value}
        </pre>
      );
    }
    return <span>{value}</span>;
  }

  if (typeof value === "number" || typeof value === "boolean") {
    return <span className="font-mono">{String(value)}</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span className="text-muted-foreground italic">Empty list</span>;
    }
    return (
      <ul className="list-disc list-inside space-y-1 ml-2">
        {value.map((item, idx) => (
          <li key={idx} className="text-sm">
            {renderValue(item, indent + 1)}
          </li>
        ))}
      </ul>
    );
  }

  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) {
      return <span className="text-muted-foreground italic">Empty object</span>;
    }
    return (
      <div className="space-y-2 ml-2">
        {entries.map(([k, v]) => (
          <div key={k}>
            <span className="font-medium text-muted-foreground">
              {k.replace(/_/g, " ")}:
            </span>{" "}
            {renderValue(v, indent + 1)}
          </div>
        ))}
      </div>
    );
  }

  return <span>{String(value)}</span>;
}

export function ReviewGroupedCardsControlled({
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
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(
    new Set(groups.map((g) => g.key))
  );
  const [feedbackGroup, setFeedbackGroup] = useState<string | null>(null);
  const [currentFeedback, setCurrentFeedback] = useState("");

  // Check if per-group feedback is enabled
  const perGroupFeedback = retryable?.options?.some(
    (opt) => opt.feedback?.per_group
  ) ?? false;

  const toggleGroup = (key: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const handleAddFeedback = (groupKey: string) => {
    setFeedbackGroup(groupKey);
    setCurrentFeedback(state.feedbackByGroup[groupKey] || "");
  };

  const handleSaveFeedback = () => {
    if (!feedbackGroup) return;

    const newFeedbackByGroup = {
      ...state.feedbackByGroup,
      [feedbackGroup]: currentFeedback,
    };

    const newRetryGroups = currentFeedback
      ? [...new Set([...state.retryGroups, feedbackGroup])]
      : state.retryGroups.filter((g) => g !== feedbackGroup);

    onStateChange({
      ...state,
      feedbackByGroup: newFeedbackByGroup,
      retryGroups: newRetryGroups,
      isDirty: true,
    } as ReviewGroupedState);

    setFeedbackGroup(null);
    setCurrentFeedback("");
  };

  const handleCancelFeedback = () => {
    setFeedbackGroup(null);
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

      <ScrollArea className="h-[400px] pr-4">
        <div className="space-y-3">
          {groups.map((group) => {
            const isExpanded = expandedGroups.has(group.key);
            const groupFeedback = state.feedbackByGroup[group.key];

            return (
              <Card key={group.key} className="overflow-hidden">
                <Collapsible open={isExpanded} onOpenChange={() => toggleGroup(group.key)}>
                  <CollapsibleTrigger asChild>
                    <CardHeader className="py-3 px-4 cursor-pointer hover:bg-muted/50">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4 text-muted-foreground" />
                          ) : (
                            <ChevronRight className="h-4 w-4 text-muted-foreground" />
                          )}
                          <CardTitle className="text-base capitalize">
                            {group.label}
                          </CardTitle>
                        </div>
                        <div className="flex items-center gap-2">
                          {groupFeedback && (
                            <Badge variant="outline" className="text-xs">
                              <MessageSquare className="h-3 w-3 mr-1" />
                              Feedback
                            </Badge>
                          )}
                        </div>
                      </div>
                    </CardHeader>
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <CardContent className="pt-0 pb-4 px-4">
                      {/* Group content */}
                      <div className="text-sm">{renderValue(group.data)}</div>

                      {/* Per-group feedback section */}
                      {perGroupFeedback && (
                        <div className="mt-4 pt-3 border-t">
                          {feedbackGroup === group.key ? (
                            <div className="space-y-2">
                              <Textarea
                                value={currentFeedback}
                                onChange={(e) => setCurrentFeedback(e.target.value)}
                                placeholder="Enter feedback for regeneration..."
                                className="min-h-[80px]"
                                disabled={disabled}
                              />
                              <div className="flex gap-2 justify-end">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={handleCancelFeedback}
                                >
                                  Cancel
                                </Button>
                                <Button size="sm" onClick={handleSaveFeedback}>
                                  Save Feedback
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => handleAddFeedback(group.key)}
                              disabled={disabled}
                              className="w-full justify-start"
                            >
                              <MessageSquare className="h-4 w-4 mr-2" />
                              {groupFeedback ? "Edit feedback" : "Add feedback for regeneration"}
                            </Button>
                          )}
                          {groupFeedback && feedbackGroup !== group.key && (
                            <div className="mt-2 p-2 bg-muted/50 rounded text-sm text-muted-foreground">
                              {groupFeedback}
                            </div>
                          )}
                        </div>
                      )}
                    </CardContent>
                  </CollapsibleContent>
                </Collapsible>
              </Card>
            );
          })}

          {groups.length === 0 && (
            <div className="text-center text-muted-foreground py-8">
              No content to review
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Retryable options */}
      {retryable?.options && (
        <div className="space-y-2 pt-2 border-t">
          <p className="text-sm text-muted-foreground">Options:</p>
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
                    // Update state to indicate which action was taken
                    if (option.mode === "continue") {
                      onStateChange({
                        ...state,
                        isDirty: true,
                        isValid: true,
                      });
                      if (onSubmit) onSubmit();
                    } else if (option.mode === "retry") {
                      onStateChange({
                        ...state,
                        isDirty: true,
                        isValid: true,
                      });
                      // The response will include retry info
                      if (onSubmit) onSubmit();
                    }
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
                      ).length}{" "}
                      feedback
                    </Badge>
                  )}
                </Button>
              );
            })}
          </div>
        </div>
      )}

      {/* Submit button (for non-retryable mode) */}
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
