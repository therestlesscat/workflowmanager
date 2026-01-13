/**
 * Layout renderers using the Renderer pattern.
 *
 * Import this module to register all layout renderers.
 *
 * IMPORTANT: Import order matters!
 * - Item renderers (CardRenderer, SectionRenderer) must be imported BEFORE
 *   their parent list renderers (CardStackRenderer, SectionListRenderer)
 *   because list renderers reference item renderers via Field.
 */

// Import to trigger registration via registerRenderer()
// 1. Default renderers (no dependencies)
import "./DefaultArrayRenderer";
import "./DefaultObjectRenderer";

// 2. Item renderers (used by list renderers' Field property)
import "./CardRenderer";
import "./CardContentRenderer";
import "./SectionRenderer";

// 3. List renderers (depend on item renderers)
import "./CardStackRenderer";
import "./SectionListRenderer";

// Re-export for direct access if needed
export { DefaultArrayRenderer } from "./DefaultArrayRenderer";
export { DefaultObjectRenderer } from "./DefaultObjectRenderer";
export { CardRenderer } from "./CardRenderer";
export { CardContentRenderer } from "./CardContentRenderer";
export { SectionRenderer } from "./SectionRenderer";
export { CardStackRenderer } from "./CardStackRenderer";
export { SectionListRenderer } from "./SectionListRenderer";
