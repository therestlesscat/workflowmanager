/**
 * Template parsing for display_format strings.
 * Uses Nunjucks for full Jinja2 support.
 *
 * Supports:
 * - {{ field_name }} - variable substitution
 * - {{ field_name | filter }} - Jinja2 filters
 * - {{ state.key }} - workflow state access
 * - [color:field_name] - color swatch + hex value (pre-processed)
 */

import nunjucks from "nunjucks";
import type { TemplateContext } from "./types";
import { getCurrentWorkflowState } from "@/contexts/WorkflowStateContext";

// Configure Nunjucks environment
const env = new nunjucks.Environment(null, {
  autoescape: false,
  throwOnUndefined: false,
});

export class TemplateRenderError extends Error {
  template: string;
  context: TemplateContext;
  cause?: Error;

  constructor(
    message: string,
    template: string,
    context: TemplateContext,
    cause?: Error
  ) {
    super(message);
    this.name = "TemplateRenderError";
    this.template = template;
    this.context = context;
    this.cause = cause;
  }
}

/**
 * Render a display_format template string.
 * Throws TemplateRenderError on failure.
 */
export function renderTemplate(
  template: string,
  context: TemplateContext
): string {
  try {
    // Build full context with workflow state
    const fullContext = {
      ...context,
      state: getCurrentWorkflowState(),
    };

    // Step 1: Pre-process [color:field] syntax
    const processed = processColorSyntax(template, fullContext);

    // Step 2: Render with Nunjucks
    return env.renderString(processed, fullContext);
  } catch (error) {
    throw new TemplateRenderError(
      `Failed to render template: ${error instanceof Error ? error.message : String(error)}`,
      template,
      context,
      error instanceof Error ? error : undefined
    );
  }
}

/**
 * Process [color:field_name] syntax.
 */
function processColorSyntax(template: string, context: TemplateContext): string {
  return template.replace(/\[color:(\w+)\]/g, (_, fieldName) => {
    const hexValue = context[fieldName];
    if (typeof hexValue === "string" && /^#[0-9A-Fa-f]{6}$/.test(hexValue)) {
      return hexValue;
    }
    return "";
  });
}
