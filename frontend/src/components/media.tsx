import { Film, Tv } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { MediaItem } from "@/lib/api";
import { cn } from "@/lib/utils";

export function MediaPoster({
  item: { media, request },
  className,
}: {
  item: MediaItem;
  className: string;
}) {
  if (media.poster) {
    return (
      <img
        className={cn("flex-shrink-0 rounded object-cover", className)}
        src={media.poster}
        alt={media.title}
      />
    );
  }
  const Icon = request.type === "movie" ? Film : Tv;
  return (
    <div
      className={cn(
        "flex flex-shrink-0 items-center justify-center rounded bg-gray-700",
        className
      )}
    >
      <Icon className="h-6 w-6 text-gray-500" />
    </div>
  );
}

export function MediaSeasons({ seasons }: { seasons: number[] | null }) {
  if (!seasons?.length) return null;
  return (
    <div className="text-sm text-gray-400">
      {seasons.length === 1 ? "Season:" : "Seasons:"} {seasons.join(", ")}
    </div>
  );
}

export function MediaTypeBadge({ type }: { type: string }) {
  const isMovie = type === "movie";
  return (
    <Badge variant={isMovie ? "movie" : "tv"}>
      {isMovie ? "Movie" : "TV Show"}
    </Badge>
  );
}
