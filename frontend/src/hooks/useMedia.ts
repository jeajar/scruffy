import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getMediaList, type MediaListResponse } from "@/lib/api";

const QUERY_KEY = ["media"];
const FIVE_MINUTES = 1000 * 60 * 5;

export function useMedia(enabled: boolean) {
  const queryClient = useQueryClient();
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: QUERY_KEY,
    queryFn: getMediaList,
    enabled,
    // Pick up the newer list soon when the server says one is coming
    refetchInterval: ({ state }) =>
      state.status === "success" && state.data?.refreshing
        ? 3000
        : FIVE_MINUTES,
  });

  /** Show an extension right away; the server needs a moment to recompute. */
  const markExtended = (requestId: number) => {
    queryClient.setQueryData<MediaListResponse>(
      QUERY_KEY,
      (list) =>
        list && {
          ...list,
          media: list.media.map((item) =>
            item.request.id === requestId && item.retention
              ? {
                  ...item,
                  retention: {
                    ...item.retention,
                    days_left: item.retention.days_left + list.extension_days,
                    extended: true,
                    remind: false,
                    delete: false,
                  },
                }
              : item
          ),
        }
    );
    refetch();
  };

  return { data, error, isFetching, refetch, markExtended };
}
