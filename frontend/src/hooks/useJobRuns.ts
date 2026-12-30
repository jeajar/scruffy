import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  getJobRuns,
  runScheduleNow,
  type JobType,
  type Schedule,
} from "@/lib/api";
import type { PageSize } from "@/hooks/usePageSize";

const QUERY_KEY = ["admin", "jobs"];
const POLL_MS = 2000;

/** Past runs, newest first. Without a job type, runs of both jobs. */
export function useJobRuns(
  page: number,
  pageSize: PageSize | 1,
  jobType?: JobType
) {
  const { data, error } = useQuery({
    queryKey: [...QUERY_KEY, { page, pageSize, jobType }],
    queryFn: () => getJobRuns(page, pageSize, jobType),
    placeholderData: keepPreviousData,
    // Scheduled runs finish without the page knowing
    refetchInterval: 60_000,
  });
  return { data, error };
}

/** Runs a job now. Stays pending until the run shows up in the history. */
export function useRunJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, job_type }: Schedule) => {
      const lastRunId = async () =>
        (await getJobRuns(1, 1, job_type)).items[0]?.id;

      const before = await lastRunId();
      await runScheduleNow(id);
      while ((await lastRunId()) === before) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: ["media"] });
    },
  });
}
