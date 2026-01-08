/**
 * FormInput - Table-style input for data items with additional fields.
 *
 * Renders a table where:
 * - First column: Data items rendered via SchemaRenderer
 * - Additional columns: Input fields for each item (from input_schema)
 *
 * Returns form_data as an array of input values, one per data item.
 */

import React, { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { useInteraction } from "@/lib/interaction-context";
import { SchemaRenderer } from "@/components/workflow/schema-renderer";

// =============================================================================
// Types
// =============================================================================

interface InputSchema {
  type: "object";
  properties?: Record<string, PropertySchema>;
  required?: string[];
}

interface PropertySchema {
  type: "string" | "number" | "integer" | "boolean";
  title?: string;
  description?: string;
  default?: unknown;
  enum?: string[];
  enumLabels?: Record<string, string>;
  minimum?: number;
  maximum?: number;
  multiline?: boolean;
  // Display hint for how to render the input
  display?: "slider" | "input" | "select" | "textarea" | "checkbox";
}

// =============================================================================
// Main Component
// =============================================================================

export function FormInput() {
  const { request, disabled, updateProvider } = useInteraction();

  // Extract data from display_data
  const displayData = request.display_data || {};
  const data = (displayData.data || []) as Record<string, unknown>[];
  const schema = (displayData.schema || {}) as Record<string, unknown>;

  // Input schema from form_schema
  const inputSchema = (request.form_schema || {}) as InputSchema;
  const inputProperties = inputSchema.properties || {};
  const inputPropertyKeys = Object.keys(inputProperties);

  // Defaults from form_defaults (array, one per item)
  const defaults = (request.form_defaults || []) as Record<string, unknown>[];

  // Initialize form data with defaults
  const [formData, setFormData] = useState<Record<string, unknown>[]>(() => {
    return data.map((_, index) => ({
      ...(defaults[index] || {}),
    }));
  });

  // Use ref to track form data for getResponse callback
  const formDataRef = useRef(formData);
  formDataRef.current = formData;

  // Check if form is valid (all required fields have values for all items)
  const required = new Set(inputSchema.required || []);
  const isValid = useMemo(() => {
    return formData.every((itemData) =>
      [...required].every((key) => {
        const value = itemData[key];
        return value !== undefined && value !== null && value !== "";
      })
    );
  }, [formData, required]);

  // Use ref to track validity for getState callback
  const isValidRef = useRef(isValid);
  isValidRef.current = isValid;

  // Register provider for host
  useEffect(() => {
    updateProvider({
      getState: () => ({
        isValid: isValidRef.current,
        selectedCount: 0,
        selectedGroupIds: [],
      }),
      getResponse: () => ({
        form_data: formDataRef.current,
      }),
    });
  }, [updateProvider]);

  // Update provider state when validity changes
  useEffect(() => {
    updateProvider({
      getState: () => ({
        isValid: isValidRef.current,
        selectedCount: 0,
        selectedGroupIds: [],
      }),
      getResponse: () => ({
        form_data: formDataRef.current,
      }),
    });
  }, [isValid, updateProvider]);

  // Handle field changes
  const handleChange = (itemIndex: number, key: string, value: unknown) => {
    setFormData((prev) => {
      const newData = [...prev];
      newData[itemIndex] = {
        ...newData[itemIndex],
        [key]: value,
      };
      return newData;
    });
  };

  // Build column headers from input properties
  const columns = inputPropertyKeys.map((key) => ({
    key,
    title: inputProperties[key].title || key,
  }));

  return (
    <div className="space-y-4">
      {/* Table layout */}
      <div className="border rounded-lg overflow-hidden">
        {/* Header row */}
        <div
          className="grid bg-muted/50 border-b"
          style={{
            gridTemplateColumns: `1fr ${columns.map(() => "auto").join(" ")}`,
          }}
        >
          <div className="p-3 font-medium">Item</div>
          {columns.map((col) => (
            <div key={col.key} className="p-3 font-medium min-w-[120px]">
              {col.title}
            </div>
          ))}
        </div>

        {/* Data rows */}
        {data.map((item, index) => (
          <div
            key={index}
            className="grid border-b last:border-b-0 items-center"
            style={{
              gridTemplateColumns: `1fr ${columns.map(() => "auto").join(" ")}`,
            }}
          >
            {/* Data column - SchemaRenderer */}
            <div className="p-3">
              <SchemaRenderer data={item} schema={schema} />
            </div>

            {/* Input columns */}
            {columns.map((col) => (
              <div key={col.key} className="p-3 min-w-[120px]">
                <FormField
                  property={inputProperties[col.key]}
                  value={formData[index]?.[col.key]}
                  onChange={(value) => handleChange(index, col.key, value)}
                  disabled={disabled}
                />
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

// =============================================================================
// Form Field Component
// =============================================================================

interface FormFieldProps {
  property: PropertySchema;
  value: unknown;
  onChange: (value: unknown) => void;
  disabled: boolean;
}

function FormField({ property, value, onChange, disabled }: FormFieldProps) {
  // Determine display type
  const displayType = property.display || inferDisplayType(property);

  // Enum select
  if (property.enum) {
    return (
      <Select
        value={(value as string) || ""}
        onValueChange={onChange}
        disabled={disabled}
      >
        <SelectTrigger className="w-full">
          <SelectValue placeholder="Select..." />
        </SelectTrigger>
        <SelectContent>
          {property.enum.map((option) => (
            <SelectItem key={option} value={option}>
              {property.enumLabels?.[option] || option}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    );
  }

  // Boolean checkbox
  if (property.type === "boolean") {
    return (
      <Checkbox
        checked={(value as boolean) || false}
        onCheckedChange={onChange}
        disabled={disabled}
      />
    );
  }

  // Number with slider
  if (displayType === "slider" && property.type === "number") {
    const min = property.minimum ?? 0;
    const max = property.maximum ?? 100;
    const current = (value as number) ?? property.default ?? min;

    return (
      <div className="flex items-center gap-2">
        <Slider
          value={[current]}
          onValueChange={([v]) => onChange(v)}
          min={min}
          max={max}
          step={1}
          disabled={disabled}
          className="flex-1"
        />
        <span className="text-sm text-muted-foreground w-8 text-right">
          {current}
        </span>
      </div>
    );
  }

  // Number input
  if (property.type === "number" || property.type === "integer") {
    return (
      <Input
        type="number"
        value={value !== undefined ? String(value) : ""}
        onChange={(e) => {
          const v = e.target.value;
          if (v === "") {
            onChange(undefined);
          } else {
            onChange(
              property.type === "integer" ? parseInt(v, 10) : parseFloat(v)
            );
          }
        }}
        min={property.minimum}
        max={property.maximum}
        disabled={disabled}
        className="w-full"
      />
    );
  }

  // Multiline textarea
  if (property.multiline || displayType === "textarea") {
    return (
      <Textarea
        value={(value as string) || ""}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        className="min-h-[60px]"
      />
    );
  }

  // Default: single-line text input
  return (
    <Input
      type="text"
      value={(value as string) || ""}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className="w-full"
    />
  );
}

// =============================================================================
// Helpers
// =============================================================================

function inferDisplayType(property: PropertySchema): string {
  // If has min/max and is number, suggest slider
  if (
    property.type === "number" &&
    property.minimum !== undefined &&
    property.maximum !== undefined
  ) {
    return "slider";
  }

  if (property.multiline) {
    return "textarea";
  }

  return "input";
}

export default FormInput;
