import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createSchedule,
  deleteSchedule,
  getSchedules,
  updateSchedule,
  type JobType,
  type Schedule,
} from "@/lib/api";

const QUERY_KEY = ["admin", "schedules"];

export function useSchedules() {
  const { data, error } = useQuery({
    queryKey: QUERY_KEY,
    queryFn: getSchedules,
  });
  return { schedules: data, error };
}

/** Create, change or remove the one schedule a job can have. */
export function useEditSchedule(jobType: JobType, schedule?: Schedule) {
  const queryClient = useQueryClient();
  const onSuccess = () =>
    queryClient.invalidateQueries({ queryKey: QUERY_KEY });

  const save = useMutation({
    mutationFn: (body: { cron_expression: string; enabled: boolean }) =>
      schedule
        ? updateSchedule(schedule.id, body)
        : createSchedule({ job_type: jobType, ...body }),
    onSuccess,
  });
  const remove = useMutation({ mutationFn: deleteSchedule, onSuccess });

  return { save, remove };
}
