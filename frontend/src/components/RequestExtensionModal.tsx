import { useMutation } from "@tanstack/react-query";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { MediaPoster, MediaSeasons, MediaTypeBadge } from "@/components/media";
import { Badge } from "@/components/ui/badge";
import { requestExtend, type MediaItem } from "@/lib/api";
import { formatDate } from "@/lib/utils";

interface RequestExtensionModalProps {
  requestId: number;
  item?: MediaItem;
  extensionDays: number;
  onClose: () => void;
  onSuccess: () => void;
}

function dateInDays(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return formatDate(date.toISOString());
}

export function RequestExtensionModal({
  requestId,
  item,
  extensionDays,
  onClose,
  onSuccess,
}: RequestExtensionModalProps) {
  const {
    mutate,
    isPending: isLoading,
    error,
  } = useMutation({
    mutationFn: () => requestExtend(requestId),
    onSuccess: () => {
      onSuccess();
      onClose();
    },
  });

  return (
    <Dialog open onOpenChange={() => !isLoading && onClose()}>
      <DialogContent showClose={!isLoading}>
        <DialogHeader>
          <DialogTitle>Request Extension</DialogTitle>
          <DialogDescription>
            {item
              ? "Request more time for this media. Scruffy will hold off on deletion."
              : "Request extension for this media."}
          </DialogDescription>
        </DialogHeader>

        {item && (
          <div className="flex gap-4 py-2">
            <MediaPoster item={item} className="h-20 w-14" />
            <div className="flex-1 min-w-0">
              <div className="font-medium text-white truncate">
                {item.media.title}
              </div>
              <MediaSeasons seasons={item.media.seasons} />
              <div className="flex items-center gap-2 mt-1">
                <MediaTypeBadge type={item.request.type} />
                <Badge
                  variant={item.retention.days_left <= 0 ? "danger" : "warning"}
                >
                  {item.retention.days_left <= 0
                    ? "Due for deletion"
                    : `${item.retention.days_left} days left`}
                </Badge>
              </div>
              <div className="mt-2 text-sm text-gray-400">
                After extension: new deletion date{" "}
                <span className="font-medium text-green-400">
                  {dateInDays(item.retention.days_left + extensionDays)}
                </span>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-md bg-red-900/30 border border-red-800 px-4 py-3 text-sm text-red-300">
            {error.message}
          </div>
        )}

        <DialogFooter className="gap-2 sm:gap-0">
          <Button
            variant="ghost"
            onClick={onClose}
            disabled={isLoading}
            className="text-gray-300 hover:text-white"
          >
            Cancel
          </Button>
          <Button
            variant="plex"
            onClick={() => mutate()}
            disabled={isLoading}
            className="min-w-[100px]"
          >
            {isLoading ? (
              <span className="flex items-center justify-center gap-2">
                <span className="plex-spinner h-4 w-4" />
                Requesting...
              </span>
            ) : (
              "OK"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
