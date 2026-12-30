import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  getSchedules,
  createSchedule,
  updateSchedule,
  deleteSchedule,
  runScheduleNow,
  type ScheduleUpdate,
} from "@/lib/api";

const QUERY_KEY = ["admin", "schedules"];

export function useSchedules() {
  const queryClient = useQueryClient();
  const onSuccess = () => {
    queryClient.invalidateQueries({ queryKey: QUERY_KEY });
  };

  const query = useQuery({ queryKey: QUERY_KEY, queryFn: getSchedules });
  const createMutation = useMutation({ mutationFn: createSchedule, onSuccess });
  const updateMutation = useMutation({
    mutationFn: ({ id, body }: { id: number; body: ScheduleUpdate }) =>
      updateSchedule(id, body),
    onSuccess,
  });
  const deleteMutation = useMutation({ mutationFn: deleteSchedule, onSuccess });
  const runNowMutation = useMutation({ mutationFn: runScheduleNow, onSuccess });

  return {
    schedules: query.data ?? [],
    isLoading: query.isLoading,
    error: query.error,
    createSchedule: createMutation.mutateAsync,
    isCreating: createMutation.isPending,
    updateSchedule: updateMutation.mutateAsync,
    deleteSchedule: deleteMutation.mutateAsync,
    runScheduleNow: runNowMutation.mutateAsync,
    runningId: runNowMutation.isPending ? runNowMutation.variables : null,
  };
}
