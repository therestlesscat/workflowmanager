import type { InteractionRequest, InteractionResponseData } from "@wfm/shared";

type JsonObject = Record<string, unknown>;

function asObject(value: unknown): JsonObject | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  return value as JsonObject;
}

function isSelectable(schema: unknown): boolean {
  const obj = asObject(schema);
  if (!obj) return false;

  if (obj.selectable === true) return true;
  const ux = asObject(obj._ux);
  return ux?.selectable === true;
}

function unwrapSelectionPath(path: Array<string | number>): string | number | Array<string | number> {
  if (path.length === 1) return path[0];
  return path;
}

function selectionCandidatesAtLevel(
  data: unknown,
  pathPrefix: Array<string | number>
): Array<string | number | Array<string | number>> {
  if (Array.isArray(data)) {
    return data.map((_, idx) => unwrapSelectionPath([...pathPrefix, idx]));
  }

  const obj = asObject(data);
  if (!obj) return [];
  return Object.keys(obj).map((key) => unwrapSelectionPath([...pathPrefix, key]));
}

function collectSelectableCandidates(
  schema: unknown,
  data: unknown,
  path: Array<string | number> = []
): Array<string | number | Array<string | number>> {
  const schemaObj = asObject(schema);
  if (!schemaObj) return [];

  if (isSelectable(schemaObj)) {
    return selectionCandidatesAtLevel(data, path);
  }

  const type = typeof schemaObj.type === "string" ? schemaObj.type : undefined;

  if (type === "array" && Array.isArray(data)) {
    const itemSchema = schemaObj.items;
    if (isSelectable(itemSchema)) {
      return selectionCandidatesAtLevel(data, path);
    }

    if (data.length > 0 && itemSchema) {
      return collectSelectableCandidates(itemSchema, data[0], [...path, 0]);
    }
  }

  if (type === "object") {
    const dataObj = asObject(data);
    const properties = asObject(schemaObj.properties);

    if (dataObj && properties) {
      for (const key of Object.keys(properties)) {
        if (!(key in dataObj)) continue;
        const propSchema = properties[key];
        const propData = dataObj[key];

        if (isSelectable(propSchema)) {
          const candidates = selectionCandidatesAtLevel(propData, [...path, key]);
          if (candidates.length) return candidates;
        }

        const nested = collectSelectableCandidates(propSchema, propData, [...path, key]);
        if (nested.length) return nested;
      }
    }
  }

  return [];
}

function desiredSelectionCount(request: InteractionRequest): number {
  const displayData = asObject(request.display_data);
  const multi = displayData?.multi_select === true;

  if (!multi) return 1;

  const minSelections =
    typeof request.min_selections === "number" && request.min_selections > 0
      ? request.min_selections
      : 1;

  const maxSelections =
    typeof request.max_selections === "number" && request.max_selections > 0
      ? request.max_selections
      : minSelections;

  return Math.max(1, Math.min(minSelections, maxSelections));
}

function toRecord(value: unknown): JsonObject | null {
  return asObject(value);
}

function defaultValueFromSchema(schema: unknown): unknown {
  const schemaObj = toRecord(schema);
  if (!schemaObj) return undefined;

  if (Object.prototype.hasOwnProperty.call(schemaObj, "default")) {
    return schemaObj.default;
  }

  if (Array.isArray(schemaObj.enum) && schemaObj.enum.length > 0) {
    return schemaObj.enum[0];
  }

  const type = typeof schemaObj.type === "string" ? schemaObj.type : undefined;
  switch (type) {
    case "boolean":
      return false;
    case "number":
    case "integer":
      return 0;
    case "string":
      return "";
    default:
      return undefined;
  }
}

function buildFormDefaultsFromSchema(schema: unknown): JsonObject {
  const schemaObj = toRecord(schema);
  const properties = toRecord(schemaObj?.properties);
  if (!properties) return {};

  const defaults: JsonObject = {};
  for (const [key, propSchema] of Object.entries(properties)) {
    const value = defaultValueFromSchema(propSchema);
    if (value !== undefined) {
      defaults[key] = value;
    }
  }
  return defaults;
}

function buildFormInputAutoResponse(
  request: InteractionRequest
): InteractionResponseData | null {
  if (request.interaction_type !== "form_input") return null;

  const displayData = asObject(request.display_data);
  const data = Array.isArray(displayData?.data) ? displayData.data : [];

  const explicitDefaults = Array.isArray(request.form_defaults)
    ? request.form_defaults
    : [];

  if (explicitDefaults.length >= data.length && explicitDefaults.length > 0) {
    return {
      form_data: explicitDefaults.map((item) => (asObject(item) ? item : {})),
      cancelled: false,
    };
  }

  const schemaDefaults = buildFormDefaultsFromSchema(request.form_schema);
  const fallbackLength = data.length > 0 ? data.length : Math.max(1, explicitDefaults.length);

  const formData: JsonObject[] = [];
  for (let i = 0; i < fallbackLength; i += 1) {
    const explicit = asObject(explicitDefaults[i]);
    formData.push(explicit ? explicit : { ...schemaDefaults });
  }

  return {
    form_data: formData,
    cancelled: false,
  };
}

function buildStructuredAutoResponse(
  request: InteractionRequest
): InteractionResponseData | null {
  const displayData = asObject(request.display_data);
  if (!displayData) return null;

  const schema = displayData.schema;
  const data = displayData.data;
  if (!schema || data === undefined) return null;

  const candidates = collectSelectableCandidates(schema, data);
  if (!candidates.length) {
    if (!Array.isArray(request.options) || request.options.length === 0) {
      return null;
    }

    const defaultSelection = request.default_selection;
    const normalizedDefaults = Array.isArray(defaultSelection)
      ? defaultSelection.filter((v): v is number => typeof v === "number")
      : typeof defaultSelection === "number"
        ? [defaultSelection]
        : [];

    const fallback = normalizedDefaults.length > 0 ? normalizedDefaults : [0];
    const count = desiredSelectionCount(request);
    const selected = fallback.slice(0, count);
    const selectedOptions: JsonObject[] = [];
    for (const idx of selected) {
      if (typeof idx !== "number") continue;
      const option = request.options?.[idx];
      if (option) selectedOptions.push({ ...option });
    }

    return {
      selected_indices: selected,
      selected_options: selectedOptions,
      cancelled: false,
    };
  }

  const count = desiredSelectionCount(request);
  const selected = candidates.slice(0, count);

  return {
    selected_indices: selected,
    cancelled: false,
  };
}

export function buildAutoSelectionResponse(
  request: InteractionRequest
): InteractionResponseData | null {
  if (request.interaction_type === "select_from_structured") {
    return buildStructuredAutoResponse(request);
  }

  if (request.interaction_type === "form_input") {
    return buildFormInputAutoResponse(request);
  }

  return null;
}
