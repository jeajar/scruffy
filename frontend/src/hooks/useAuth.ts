import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getAuthStatus, logout } from "@/lib/api";

export function useAuth() {
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["auth"],
    queryFn: getAuthStatus,
    staleTime: 1000 * 60 * 5, // 5 minutes
    retry: false,
  });

  const logoutMutation = useMutation({
    mutationFn: logout,
    onSuccess: () => {
      queryClient.setQueryData(["auth"], { authenticated: false });
      queryClient.invalidateQueries({ queryKey: ["media"] });
    },
  });

  return {
    user: data?.user,
    isAuthenticated: data?.authenticated ?? false,
    isAdmin: data?.isAdmin ?? false,
    isLoading,
    logout: logoutMutation.mutate,
    isLoggingOut: logoutMutation.isPending,
  };
}
