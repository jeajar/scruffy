import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { getJobRuns } from "@/lib/api";
import type { PageSize } from "@/hooks/usePageSize";

export function useJobRuns(page: number, pageSize: PageSize) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["admin", "jobs", { page, pageSize }],
    queryFn: () => getJobRuns(page, pageSize),
    placeholderData: keepPreviousData,
  });

  return {
    jobRuns: data?.items ?? [],
    total: data?.total ?? 0,
    isLoading,
    error,
    refetch,
  };
}
