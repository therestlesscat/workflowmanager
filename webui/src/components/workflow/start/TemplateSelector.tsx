/**
 * TemplateSelector - Dropdown for selecting stored workflow templates.
 *
 * Fetches templates on mount and displays them in a Select dropdown.
 */

import { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";

// =============================================================================
// Types
// =============================================================================

export interface WorkflowTemplate {
  template_name: string;
  template_id: string;
  last_updated: string;
  content_hash: string;
}

interface TemplateSelectorProps {
  /** Currently selected template name */
  value: string;
  /** Called when selection changes */
  onChange: (templateName: string) => void;
  /** Whether the selector is disabled */
  disabled?: boolean;
}

// =============================================================================
// Component
// =============================================================================

export function TemplateSelector({
  value,
  onChange,
  disabled,
}: TemplateSelectorProps) {
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Fetch templates on mount
  useEffect(() => {
    const fetchTemplates = async () => {
      try {
        const response = await api.listWorkflowTemplates();
        setTemplates(response.templates);
        // Auto-select first template if none selected
        if (response.templates.length > 0 && !value) {
          onChange(response.templates[0].template_name);
        }
      } catch (e) {
        console.error("Failed to fetch templates", e);
      } finally {
        setIsLoading(false);
      }
    };
    fetchTemplates();
  }, []);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading templates...</span>
      </div>
    );
  }

  if (templates.length === 0) {
    return (
      <Alert>
        <AlertDescription>
          No workflow templates found. Upload a workflow first, or run one via
          TUI to create a template.
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="space-y-2">
      <Label htmlFor="template">Workflow Template</Label>
      <Select value={value} onValueChange={onChange} disabled={disabled}>
        <SelectTrigger>
          <SelectValue placeholder="Select a workflow template" />
        </SelectTrigger>
        <SelectContent>
          {templates.map((template) => (
            <SelectItem
              key={template.template_id}
              value={template.template_name}
            >
              {template.template_name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <p className="text-xs text-muted-foreground">
        Previously uploaded workflow definitions
      </p>
    </div>
  );
}
