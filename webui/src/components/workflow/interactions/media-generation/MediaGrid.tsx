/**
 * MediaGrid - Grid display of generated images with selection.
 *
 * Features:
 * - Displays images from all generations for a prompt
 * - Single-select with visual indicator
 * - Lazy loading support for readonly/history mode
 */

import { useState } from "react";
import { cn } from "@/lib/utils";
import { Check } from "lucide-react";
import type { GenerationResult } from "./types";

// =============================================================================
// Types
// =============================================================================

interface ContentItem {
  contentId: string;
  url: string;
  metadataId: string;
}

interface MediaGridProps {
  /** Generation results to display */
  generations: GenerationResult[];
  /** Currently selected content ID (global across all prompts) */
  selectedContentId: string | null;
  /** Callback when content is selected */
  onSelect: (contentId: string) => void;
  /** Enable lazy loading (for readonly mode) */
  lazyLoad?: boolean;
  /** Disable selection (readonly mode) */
  disabled?: boolean;
}

// =============================================================================
// Component
// =============================================================================

export function MediaGrid({
  generations,
  selectedContentId,
  onSelect,
  lazyLoad = false,
  disabled = false,
}: MediaGridProps) {
  // Flatten all generations into content items
  const allContent: ContentItem[] = generations.flatMap((gen) =>
    gen.content_ids.map((contentId, idx) => ({
      contentId,
      url: gen.urls[idx],
      metadataId: gen.metadata_id,
    }))
  );

  if (allContent.length === 0) {
    return null;
  }

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 items-start">
      {allContent.map((item) => (
        <MediaGridItem
          key={item.contentId}
          item={item}
          isSelected={selectedContentId === item.contentId}
          onSelect={onSelect}
          lazyLoad={lazyLoad}
          disabled={disabled}
        />
      ))}
    </div>
  );
}

// =============================================================================
// Grid Item Component
// =============================================================================

interface MediaGridItemProps {
  item: ContentItem;
  isSelected: boolean;
  onSelect: (contentId: string) => void;
  lazyLoad: boolean;
  disabled: boolean;
}

function MediaGridItem({
  item,
  isSelected,
  onSelect,
  lazyLoad,
  disabled,
}: MediaGridItemProps) {
  const [loaded, setLoaded] = useState(!lazyLoad);
  const [error, setError] = useState(false);
  const [aspectRatio, setAspectRatio] = useState<number>(1);

  const handleClick = () => {
    if (!disabled) {
      onSelect(item.contentId);
    }
  };

  const handleImageLoad = (e: React.SyntheticEvent<HTMLImageElement>) => {
    const img = e.currentTarget;
    setAspectRatio(img.naturalWidth / img.naturalHeight);
    setLoaded(true);
  };

  return (
    <div
      className={cn(
        "relative rounded-lg overflow-hidden border-2 transition-all bg-muted/30",
        isSelected
          ? "border-primary ring-2 ring-primary ring-offset-2"
          : "border-transparent hover:border-muted-foreground/50",
        disabled ? "cursor-default" : "cursor-pointer"
      )}
      style={{ aspectRatio: loaded ? aspectRatio : 1 }}
      onClick={handleClick}
    >
      {/* Image */}
      {error ? (
        <div className="w-full h-full flex items-center justify-center bg-muted">
          <span className="text-xs text-muted-foreground">Failed to load</span>
        </div>
      ) : (
        <img
          src={item.url}
          alt=""
          loading={lazyLoad ? "lazy" : "eager"}
          onLoad={handleImageLoad}
          onError={() => setError(true)}
          className={cn(
            "w-full h-full object-contain transition-opacity",
            loaded ? "opacity-100" : "opacity-0"
          )}
        />
      )}

      {/* Loading placeholder */}
      {!loaded && !error && (
        <div className="absolute inset-0 bg-muted animate-pulse" />
      )}

      {/* Selection indicator */}
      {isSelected && (
        <div className="absolute top-2 right-2 bg-primary text-primary-foreground rounded-full p-1 shadow-lg">
          <Check className="w-4 h-4" />
        </div>
      )}
    </div>
  );
}
