/**
 * Renderers for schema-driven UI.
 *
 * Terminal renderers: handle specific render_as types
 * Wrapper renderers: orchestrate complex structures (arrays)
 */

// Main router
export { TerminalRenderer } from "./TerminalRenderer";

// Terminal renderers
export { TextRenderer } from "./TextRenderer";
export { ColorRenderer } from "./ColorRenderer";
export { UrlRenderer } from "./UrlRenderer";
export { DateTimeRenderer } from "./DateTimeRenderer";
export { NumberRenderer } from "./NumberRenderer";
export { ImageRenderer } from "./ImageRenderer";
export { ErrorRenderer } from "./ErrorRenderer";

// Wrapper renderers
export { ArrayRenderer } from "./ArrayRenderer";

// Nudge components
export { CopyButton, ColorSwatch, ExternalLink } from "./nudges";
