/**
 * Renderers for schema-driven UI.
 *
 * Terminal renderers: handle specific render_as types (text, color, url, datetime, number, image)
 */

// Main router - entry point for primitive rendering
export { TerminalRenderer } from "./TerminalRenderer";

// Terminal renderers - one per render_as type
export { TextRenderer } from "./TextRenderer";
export { ColorRenderer } from "./ColorRenderer";
export { UrlRenderer } from "./UrlRenderer";
export { DateTimeRenderer } from "./DateTimeRenderer";
export { NumberRenderer } from "./NumberRenderer";
export { ImageRenderer } from "./ImageRenderer";
export { ErrorRenderer } from "./ErrorRenderer";

// Layout renderers - single-use layout wrappers
export { CardRenderer } from "./CardRenderer";

// Nudge components - UI enhancements
export { CopyButton, ColorSwatch, ExternalLink } from "./nudges";

// Decorator components
export { DecoratorBadges } from "./DecoratorBadges";
