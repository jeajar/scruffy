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
        className={cn("shrink-0 rounded-md object-cover", className)}
        src={media.poster}
        alt=""
        loading="lazy"
        decoding="async"
      />
    );
  }
  const Icon = request.type === "movie" ? Film : Tv;
  return (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center rounded-md bg-gray-700",
        className
      )}
    >
      <Icon className="h-6 w-6 text-gray-500" />
    </span>
  );
}

export function MediaSeasons({ seasons }: { seasons: number[] | null }) {
  if (!seasons?.length) return null;
  return (
    <span className="flex flex-wrap items-center gap-1.5 text-sm text-gray-300">
      {seasons.length === 1 ? "Season" : "Seasons"}
      {seasons.map((season) => (
        <Badge key={season} variant="secondary" className="px-2">
          {season === 0 ? "Specials" : season}
        </Badge>
      ))}
    </span>
  );
}

export function RetentionBadge({
  retention,
}: {
  retention: MediaItem["retention"];
}) {
  if (!retention) return <Badge variant="processing">Processing</Badge>;
  const { days_left, leaving_soon } = retention;
  if (days_left <= 0) return <Badge variant="danger">Due for deletion</Badge>;
  return (
    <Badge variant={leaving_soon ? "warning" : "safe"}>
      {days_left} {days_left === 1 ? "day" : "days"} left
    </Badge>
  );
}
