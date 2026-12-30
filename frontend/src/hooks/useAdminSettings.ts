import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getAdminSettings, updateAdminSettings } from "@/lib/api";

const QUERY_KEY = ["admin-settings"];

export function useAdminSettings() {
  const queryClient = useQueryClient();

  const { data, error } = useQuery({
    queryKey: QUERY_KEY,
    queryFn: getAdminSettings,
  });

  const updateMutation = useMutation({
    mutationFn: updateAdminSettings,
    onSuccess: (data) => {
      queryClient.setQueryData(QUERY_KEY, data);
    },
  });

  return {
    settings: data,
    loadError: error,
    update: updateMutation.mutate,
    isUpdating: updateMutation.isPending,
    updateError: updateMutation.error,
  };
}
