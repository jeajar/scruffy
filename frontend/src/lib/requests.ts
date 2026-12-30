import type { MediaItem } from "@/lib/api";

export const SHOW_OPTIONS = ["leaving", "extended", "processing"] as const;
export const SORT_OPTIONS = ["title", "size", "requested"] as const;

/** Everything here is optional: an absent value means the default. */
export interface RequestFilters {
  q?: string;
  type?: "movie" | "tv";
  show?: (typeof SHOW_OPTIONS)[number];
  mine?: true;
  /** Defaults to soonest deletion first. */
  sort?: (typeof SORT_OPTIONS)[number];
}

function oneOf<T extends string>(
  options: readonly T[],
  value: unknown
): T | undefined {
  return options.find((option) => option === value);
}

/** Read filters from URL search params, dropping anything invalid. */
export function parseFilters(search: Record<string, unknown>): RequestFilters {
  return {
    // The router turns ?q=2012 into a number
    q: search.q === undefined ? undefined : String(search.q) || undefined,
    type: oneOf(["movie", "tv"], search.type),
    show: oneOf(SHOW_OPTIONS, search.show),
    mine: search.mine === true ? true : undefined,
    sort: oneOf(SORT_OPTIONS, search.sort),
  };
}

export const isLeavingSoon = ({ retention }: MediaItem) =>
  retention !== null && (retention.remind || retention.delete);

const matchesShow: Record<
  NonNullable<RequestFilters["show"]>,
  (item: MediaItem) => boolean
> = {
  leaving: isLeavingSoon,
  extended: ({ retention }) => retention?.extended ?? false,
  processing: ({ retention }) => retention === null,
};

const byTitle = (a: MediaItem, b: MediaItem) =>
  a.media.title.localeCompare(b.media.title);

const daysLeft = ({ retention }: MediaItem) =>
  retention?.days_left ?? Number.MAX_SAFE_INTEGER; // processing goes last

const comparators: Record<
  NonNullable<RequestFilters["sort"]> | "days",
  (a: MediaItem, b: MediaItem) => number
> = {
  days: (a, b) => daysLeft(a) - daysLeft(b) || byTitle(a, b),
  title: byTitle,
  size: (a, b) => (b.media.size_on_disk ?? 0) - (a.media.size_on_disk ?? 0),
  requested: (a, b) =>
    (b.request.requested_at ?? "").localeCompare(a.request.requested_at ?? ""),
};

export function filterRequests(
  items: MediaItem[],
  { q, type, show, mine, sort }: RequestFilters
): MediaItem[] {
  const needle = q?.trim().toLowerCase();
  return items
    .filter(
      (item) =>
        (!needle || item.media.title.toLowerCase().includes(needle)) &&
        (!type || item.request.type === type) &&
        (!mine || item.mine) &&
        (!show || matchesShow[show](item))
    )
    .sort(comparators[sort ?? "days"]);
}

/** One page of items. Pages past either end are clamped. */
export function paginate<T>(items: T[], page: number, pageSize: number) {
  const pages = Math.max(1, Math.ceil(items.length / pageSize));
  const current = Math.min(Math.max(1, page), pages);
  return {
    page: current,
    items: items.slice((current - 1) * pageSize, current * pageSize),
  };
}

/** Disk space used, counting media with several requests once. */
export function totalSize(items: MediaItem[]): number {
  // ponytail: requests sharing only some seasons are still counted twice
  const sizes = new Map(
    items.map(({ request, media }) => [
      `${request.type}-${media.id}-${media.seasons}`,
      media.size_on_disk ?? 0,
    ])
  );
  return [...sizes.values()].reduce((sum, size) => sum + size, 0);
}
