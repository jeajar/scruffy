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
import { MediaPoster, MediaSeasons, RetentionBadge } from "@/components/media";
import { requestExtend, type MediaItem } from "@/lib/api";
import { dateInDays } from "@/lib/utils";

interface RequestExtensionModalProps {
  requestId: number;
  item?: MediaItem;
  extensionDays: number;
  onClose: () => void;
  onSuccess: () => void;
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

  const blocked =
    item &&
    (!item.retention
      ? "This request is still processing, so it has no deletion date yet."
      : item.retention.extended
        ? "This request has already been extended."
        : undefined);

  return (
    <Dialog open onOpenChange={() => !isLoading && onClose()}>
      <DialogContent showClose={!isLoading}>
        <DialogHeader>
          <DialogTitle>Extend request</DialogTitle>
          <DialogDescription>
            Keep this for {extensionDays} more days. A request can only be
            extended once.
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
              <div className="mt-2">
                <RetentionBadge retention={item.retention} />
              </div>
              <div className="mt-2 text-sm text-gray-400">
                {blocked ?? (
                  <>
                    New deletion date:{" "}
                    <span className="font-medium text-green-400">
                      {dateInDays(
                        (item.retention?.days_left ?? 0) + extensionDays
                      )}
                    </span>
                  </>
                )}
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
            disabled={isLoading || !!blocked}
            className="min-w-[100px]"
          >
            {isLoading ? (
              <span className="flex items-center justify-center gap-2">
                <span className="plex-spinner h-4 w-4" />
                Extending...
              </span>
            ) : (
              "Extend"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
