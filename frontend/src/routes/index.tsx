import { createFileRoute, Navigate, useNavigate } from "@tanstack/react-router";
import { useState, type ReactNode } from "react";
import { AlertTriangle, Film } from "lucide-react";
import { Layout } from "@/components/layout";
import { RequestCard } from "@/components/RequestCard";
import { RequestExtensionModal } from "@/components/RequestExtensionModal";
import { RequestFilterBar } from "@/components/RequestFilterBar";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useMedia } from "@/hooks/useMedia";
import { usePageSize, type PageSize } from "@/hooks/usePageSize";
import type { MediaListResponse } from "@/lib/api";
import {
  filterRequests,
  isLeavingSoon,
  paginate,
  parseFilters,
  totalSize,
  type RequestFilters,
} from "@/lib/requests";
import { formatSize } from "@/lib/utils";

interface HomeSearch extends RequestFilters {
  /** Request to extend, from the link in reminder emails. */
  extend?: number;
  page?: number;
}

export const Route = createFileRoute("/")({
  component: HomePage,
  validateSearch: (search: Record<string, unknown>): HomeSearch => ({
    ...parseFilters(search),
    extend: Number(search.extend) || undefined,
    page: Number(search.page) || undefined,
  }),
});

const PAGE_SIZES: PageSize[] = [25, 50, 100];

function HomePage() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { data, error, isFetching, refetch, markExtended } =
    useMedia(isAuthenticated);

  if (!authLoading && !isAuthenticated) {
    return <Navigate to="/login" search={{}} replace />;
  }

  return (
    <Layout>
      <div className="px-4 sm:px-0">
        <h1 className="text-2xl font-semibold text-white">Requests</h1>
        {data ? (
          <RequestList
            data={data}
            refreshFailed={!!error}
            onExtended={markExtended}
          />
        ) : error ? (
          <Notice title="Unable to load requests">
            <Button onClick={() => refetch()} disabled={isFetching}>
              {isFetching ? "Retrying..." : "Retry"}
            </Button>
          </Notice>
        ) : (
          <ListSkeleton />
        )}
      </div>
    </Layout>
  );
}

function RequestList({
  data,
  refreshFailed,
  onExtended,
}: {
  data: MediaListResponse;
  refreshFailed: boolean;
  onExtended: (requestId: number) => void;
}) {
  const navigate = useNavigate({ from: "/" });
  const { extend, page: requestedPage = 1, ...filters } = Route.useSearch();
  const [pageSize, setPageSize] = usePageSize(
    "scruffy_requests_page_size",
    PAGE_SIZES
  );
  const [expandedId, setExpandedId] = useState<number>();
  const [selectedId, setSelectedId] = useState<number>();
  const extendId = extend ?? selectedId;

  const matching = filterRequests(data.media, filters);
  const { page, items } = paginate(matching, requestedPage, pageSize ?? 25);

  const setFilters = (changes: RequestFilters, replace = false) =>
    navigate({
      search: (prev) => ({ ...prev, ...changes, page: undefined }),
      replace,
    });

  const clearFilters = () => navigate({ search: {} });

  const goToPage = (next: number) => {
    navigate({ search: (prev) => ({ ...prev, page: next }) });
    window.scrollTo(0, 0);
  };

  const closeExtend = () => {
    setSelectedId(undefined);
    if (extend !== undefined) {
      navigate({
        search: (prev) => ({ ...prev, extend: undefined }),
        replace: true,
      });
    }
  };

  return (
    <>
      <p className="mt-1 text-sm text-gray-400">
        {data.count} {data.count === 1 ? "request" : "requests"} ·{" "}
        {formatSize(totalSize(data.media))} on disk ·{" "}
        {formatSize(totalSize(data.media.filter(isLeavingSoon)))} leaving soon
      </p>

      {refreshFailed && (
        <Warning>Unable to refresh. This list may be out of date.</Warning>
      )}
      {data.failed_lookups > 0 && (
        <Warning>
          Unable to check {data.failed_lookups}{" "}
          {data.failed_lookups === 1 ? "request" : "requests"}. Some information
          may be missing.
        </Warning>
      )}

      <RequestFilterBar filters={filters} onChange={setFilters} />

      {items.length > 0 ? (
        <>
          <ul className="mt-4 space-y-3">
            {items.map((item) => (
              <RequestCard
                key={item.request.id}
                item={item}
                seerrUrl={data.overseerr_url}
                expanded={expandedId === item.request.id}
                onToggle={() =>
                  setExpandedId((id) =>
                    id === item.request.id ? undefined : item.request.id
                  )
                }
                onExtend={() => setSelectedId(item.request.id)}
              />
            ))}
          </ul>
          <Pagination
            page={page}
            pageSize={pageSize}
            pageSizes={PAGE_SIZES}
            total={matching.length}
            onPageChange={goToPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              goToPage(1);
            }}
          />
        </>
      ) : data.count > 0 ? (
        <Notice title="No matching requests">
          <Button onClick={clearFilters}>Show all requests</Button>
        </Notice>
      ) : (
        <Notice title="No requests">
          <p className="text-sm text-gray-400">
            Requests approved in Seerr will show up here.
          </p>
        </Notice>
      )}

      {extendId !== undefined && (
        <RequestExtensionModal
          requestId={extendId}
          item={data.media.find((m) => m.request.id === extendId)}
          extensionDays={data.extension_days}
          onClose={closeExtend}
          onSuccess={() => onExtended(extendId)}
        />
      )}
    </>
  );
}

function ListSkeleton() {
  return (
    <div role="status">
      <span className="sr-only">Loading requests</span>
      <Skeleton className="mt-2 h-4 w-64 max-w-full rounded" />
      <Skeleton className="mt-4 h-10 rounded-md" />
      <div className="mt-4 space-y-3">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-[116px]" />
        ))}
      </div>
    </div>
  );
}

function Warning({ children }: { children: ReactNode }) {
  return (
    <div
      role="alert"
      className="mt-4 flex items-start gap-2 rounded-lg border border-yellow-700/50 bg-yellow-900/30 px-4 py-3 text-sm text-yellow-200"
    >
      <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden />
      <span>{children}</span>
    </div>
  );
}

function Notice({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mt-8 flex flex-col items-center gap-4 rounded-xl border-2 border-dashed border-gray-700 px-4 py-12 text-center">
      <Film className="h-12 w-12 text-gray-500" aria-hidden />
      <h2 className="text-lg font-medium text-white">{title}</h2>
      {children}
    </div>
  );
}
