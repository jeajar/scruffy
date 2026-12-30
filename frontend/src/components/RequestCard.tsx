import type { ReactNode } from "react";
import { ChevronDown, Clock, ExternalLink, User } from "lucide-react";
import { MediaPoster, MediaSeasons, RetentionBadge } from "@/components/media";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { MediaItem } from "@/lib/api";
import { cn, dateInDays, formatDate, formatSize } from "@/lib/utils";

interface RequestCardProps {
  item: MediaItem;
  seerrUrl: string | null;
  expanded: boolean;
  onToggle: () => void;
  onExtend: () => void;
}

export function RequestCard({
  item,
  seerrUrl,
  expanded,
  onToggle,
  onExtend,
}: RequestCardProps) {
  const { media, request, retention } = item;
  const detailsId = `request-${request.id}-details`;

  return (
    <li className="relative overflow-hidden rounded-xl bg-scruffy-dark shadow-md ring-1 ring-gray-700">
      {media.backdrop && (
        <div className="absolute inset-x-0 top-0 h-28" aria-hidden>
          <img
            className="h-full w-full object-cover"
            src={media.backdrop}
            alt=""
            loading="lazy"
            decoding="async"
          />
          <div className="absolute inset-0 bg-linear-to-r from-scruffy-dark/70 to-scruffy-dark" />
          <div className="absolute inset-0 bg-linear-to-t from-scruffy-dark to-transparent" />
        </div>
      )}

      <button
        type="button"
        className="relative flex w-full items-center gap-3 p-3 text-left focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:gap-4 sm:p-4"
        aria-expanded={expanded}
        aria-controls={detailsId}
        onClick={onToggle}
      >
        <MediaPoster item={item} className="h-[84px] w-14 self-start" />
        <span className="flex min-w-0 flex-1 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
          <span className="flex min-w-0 flex-col gap-1">
            <span className="line-clamp-2 wrap-break-word text-base font-bold text-white sm:text-lg">
              {media.title}
            </span>
            <MediaSeasons seasons={media.seasons} />
            {request.requester && (
              <span className="flex min-w-0 items-center gap-1.5 text-sm text-gray-400">
                <User className="h-3.5 w-3.5 shrink-0" aria-hidden />
                <span className="sr-only">Requested by</span>
                <span className="truncate">{request.requester}</span>
              </span>
            )}
          </span>
          <span className="flex shrink-0 flex-wrap items-center gap-2">
            {retention?.extended && (
              <Badge variant="secondary" className="gap-1">
                <Clock className="h-3 w-3" aria-hidden />
                Extended
              </Badge>
            )}
            <RetentionBadge retention={retention} />
          </span>
        </span>
        <ChevronDown
          aria-hidden
          className={cn(
            "h-5 w-5 shrink-0 text-gray-400 transition-transform",
            expanded && "rotate-180"
          )}
        />
      </button>

      <div
        id={detailsId}
        hidden={!expanded}
        className="relative border-t border-gray-700 p-3 sm:p-4"
      >
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-3">
          {retention ? (
            <>
              <Detail label="Deletion date">
                {retention.days_left <= 0
                  ? "Next clean-up"
                  : dateInDays(retention.days_left)}
              </Detail>
              <Detail label="Available since">
                {formatDate(media.available_since)}
              </Detail>
              <Detail label="Reminder">
                {retention.reminder_sent ? "Sent" : "Not sent"}
              </Detail>
              <Detail label="Extension">
                {retention.extended ? "Used" : "Available"}
              </Detail>
            </>
          ) : (
            <Detail label="Progress">
              {media.episodes_total
                ? `${media.episodes_available} of ${media.episodes_total} episodes`
                : "Not available yet"}
            </Detail>
          )}
          <Detail label="Requested">{formatDate(request.requested_at)}</Detail>
          <Detail label="Size">{formatSize(media.size_on_disk)}</Detail>
        </dl>

        <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:justify-end">
          {seerrUrl && request.tmdb_id && (
            <a
              className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-gray-600 px-4 text-sm font-medium text-gray-200 transition-colors hover:bg-gray-700 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
              href={`${seerrUrl}/${request.type}/${request.tmdb_id}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink className="h-4 w-4" aria-hidden />
              Open in Seerr
            </a>
          )}
          <Button
            className="h-10"
            onClick={onExtend}
            disabled={!retention || retention.extended}
          >
            <Clock aria-hidden />
            {retention?.extended ? "Already extended" : "Extend"}
          </Button>
        </div>
      </div>
    </li>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-gray-400">{label}</dt>
      <dd className="font-medium text-gray-100">{children}</dd>
    </div>
  );
}
