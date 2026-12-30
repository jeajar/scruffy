import { createFileRoute, Navigate, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import {
  Film,
  Trash2,
  AlertTriangle,
  CheckCircle2,
  MoreVertical,
  Clock,
  ExternalLink,
} from "lucide-react";
import { Layout } from "@/components/layout";
import { Badge } from "@/components/ui/badge";
import { LoadingScreen } from "@/components/ui/loading-screen";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/hooks/useAuth";
import { useMedia } from "@/hooks/useMedia";
import { cn, formatDate } from "@/lib/utils";
import { type MediaItem } from "@/lib/api";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button } from "@/components/ui/button";
import { MediaPoster, MediaSeasons, MediaTypeBadge } from "@/components/media";
import { RequestExtensionModal } from "@/components/RequestExtensionModal";

export const Route = createFileRoute("/")({
  component: HomePage,
  validateSearch: (search: Record<string, unknown>) => ({
    extend: Number(search.extend) || undefined,
  }),
});

function HomePage() {
  const navigate = useNavigate();
  const { extend } = Route.useSearch();
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const {
    media,
    count,
    overseerrUrl,
    extensionDays,
    isLoading: mediaLoading,
    isFetched,
    refetch,
  } = useMedia(isAuthenticated);
  const [selectedRequestId, setSelectedRequestId] = useState<number>();

  // Show full loading screen during initial load (auth check or first media fetch)
  if (authLoading || (mediaLoading && !isFetched)) {
    return <LoadingScreen />;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" search={{}} replace />;
  }

  // The extend search param (e.g. from email link after login) also opens the modal
  const extendRequestId = extend ?? selectedRequestId;

  const closeExtendModal = () => {
    setSelectedRequestId(undefined);
    if (extend !== undefined) {
      navigate({ to: "/", search: { extend: undefined } });
    }
  };

  return (
    <Layout>
      <div className="px-4 sm:px-0">
        {/* Header */}
        <div className="sm:flex sm:items-center">
          <div className="sm:flex-auto">
            <h1 className="text-2xl font-semibold text-white">
              Media Requests
            </h1>
            <p className="mt-2 text-sm text-gray-400">
              A list of all available media requests and when Scruffy will clean
              them up.
            </p>
          </div>
          <div className="mt-4 sm:ml-16 sm:mt-0 sm:flex-none">
            <Badge variant="secondary" className="text-sm">
              {count} items
            </Badge>
          </div>
        </div>

        {media.length > 0 ? (
          <>
            {/* Media Table */}
            <div className="mt-8 flow-root">
              <div className="-mx-4 -my-2 overflow-x-auto sm:-mx-6 lg:-mx-8">
                <div className="inline-block min-w-full py-2 align-middle sm:px-6 lg:px-8">
                  <div className="overflow-hidden shadow ring-1 ring-gray-700 sm:rounded-lg">
                    <Table className="min-w-[600px]">
                      <TableHeader className="bg-scruffy-dark">
                        <TableRow className="border-gray-700 hover:bg-scruffy-dark">
                          <TableHead className="sticky left-0 z-10 bg-scruffy-dark text-white font-semibold pl-6">
                            Media
                          </TableHead>
                          <TableHead className="text-white font-semibold">
                            Type
                          </TableHead>
                          <TableHead className="text-white font-semibold">
                            Available Since
                          </TableHead>
                          <TableHead className="text-white font-semibold">
                            Days Left
                          </TableHead>
                          <TableHead className="text-white font-semibold">
                            Status
                          </TableHead>
                          <TableHead className="text-white font-semibold w-12">
                            <span className="sr-only">Actions</span>
                          </TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody className="bg-scruffy-darker">
                        {media.map((item) => (
                          <MediaRow
                            key={`${item.request.id}-${item.media.id}`}
                            item={item}
                            overseerrUrl={overseerrUrl}
                            onExtend={() =>
                              setSelectedRequestId(item.request.id)
                            }
                          />
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </div>
              </div>
            </div>

            {/* Legend */}
            <div className="mt-8 rounded-lg bg-scruffy-dark p-4 border border-gray-700">
              <h3 className="text-sm font-medium text-white mb-3">
                Status Legend
              </h3>
              <div className="flex flex-wrap gap-4 text-sm">
                <div className="flex items-center">
                  <Badge variant="safe" className="mr-2">
                    Green
                  </Badge>
                  <span className="text-gray-400">Safe - plenty of time</span>
                </div>
                <div className="flex items-center">
                  <Badge variant="warning" className="mr-2">
                    Yellow
                  </Badge>
                  <span className="text-gray-400">
                    Warning - reminder period
                  </span>
                </div>
                <div className="flex items-center">
                  <Badge variant="danger" className="mr-2">
                    Red
                  </Badge>
                  <span className="text-gray-400">Due for deletion</span>
                </div>
              </div>
            </div>
          </>
        ) : (
          /* Empty state */
          <div className="mt-8 text-center">
            <div className="rounded-lg border-2 border-dashed border-gray-700 p-12">
              <Film className="mx-auto h-12 w-12 text-gray-500" />
              <h3 className="mt-4 text-lg font-medium text-white">
                No media requests
              </h3>
              <p className="mt-2 text-sm text-gray-400">
                There are no available media requests to display at this time.
              </p>
            </div>
          </div>
        )}

        {extendRequestId !== undefined && (
          <RequestExtensionModal
            requestId={extendRequestId}
            item={media.find((m) => m.request.id === extendRequestId)}
            extensionDays={extensionDays}
            onClose={closeExtendModal}
            onSuccess={refetch}
          />
        )}
      </div>
    </Layout>
  );
}

function MediaRowActions({
  request,
  overseerrUrl,
  isExtended,
  onExtend,
}: {
  request: MediaItem["request"];
  overseerrUrl: string | null;
  isExtended: boolean;
  onExtend: () => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-10 w-10 text-gray-400 hover:text-white"
        >
          <MoreVertical className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="bg-scruffy-dark border-gray-700"
      >
        {overseerrUrl && request.tmdb_id && (
          <DropdownMenuItem
            asChild
            className="text-gray-300 focus:bg-gray-700 focus:text-white"
          >
            <a
              href={`${overseerrUrl}/${request.type}/${request.tmdb_id}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink className="h-4 w-4 mr-2" />
              Open in Seerr
            </a>
          </DropdownMenuItem>
        )}
        <DropdownMenuItem
          onClick={onExtend}
          disabled={isExtended}
          className="text-gray-300 focus:bg-gray-700 focus:text-white"
        >
          <Clock className="h-4 w-4 mr-2" />
          {isExtended ? "Already extended" : "Request extension"}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function getStatus(retention: MediaItem["retention"]) {
  if (retention.delete) {
    return {
      text: "Scheduled for deletion",
      color: "text-red-400",
      Icon: Trash2,
    };
  }
  if (retention.remind) {
    return {
      text: retention.reminder_sent ? "Reminder sent" : "Approaching deletion",
      color: "text-yellow-400",
      Icon: AlertTriangle,
    };
  }
  return { text: "Safe", color: "text-green-400", Icon: CheckCircle2 };
}

function getDaysLeftVariant(retention: MediaItem["retention"]) {
  if (retention.days_left <= 0) return "danger";
  return retention.remind ? "warning" : "safe";
}

function MediaRow({
  item,
  overseerrUrl,
  onExtend,
}: {
  item: MediaItem;
  overseerrUrl: string | null;
  onExtend: () => void;
}) {
  const { media, request, retention } = item;
  const isExtended = request.extended ?? retention.extended ?? false;

  const status = getStatus(retention);

  return (
    <TableRow className="border-gray-700 hover:bg-scruffy-dark transition-colors">
      <TableCell className="sticky left-0 z-10 bg-scruffy-darker pl-6">
        <div className="flex items-center">
          <MediaPoster item={item} className="h-16 w-11" />
          <div className="ml-4">
            <div className="font-medium text-white">{media.title}</div>
            <MediaSeasons seasons={media.seasons} />
          </div>
        </div>
      </TableCell>
      <TableCell>
        <div className="flex items-center gap-2">
          <MediaTypeBadge type={request.type} />
          {isExtended && (
            <Badge variant="secondary" className="gap-1">
              <Clock className="h-3 w-3" />
              Extended
            </Badge>
          )}
        </div>
      </TableCell>
      <TableCell className="text-gray-300">
        {formatDate(media.available_since)}
      </TableCell>
      <TableCell>
        <Badge variant={getDaysLeftVariant(retention)}>
          {retention.days_left <= 0
            ? "Due for deletion"
            : `${retention.days_left} days`}
        </Badge>
      </TableCell>
      <TableCell>
        <span className={cn("inline-flex items-center gap-1.5", status.color)}>
          <status.Icon className="h-4 w-4" />
          {status.text}
        </span>
      </TableCell>
      <TableCell className="w-12">
        <MediaRowActions
          request={request}
          overseerrUrl={overseerrUrl}
          isExtended={isExtended}
          onExtend={onExtend}
        />
      </TableCell>
    </TableRow>
  );
}
