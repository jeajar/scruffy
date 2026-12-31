import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getDigestSubscription, setDigestSubscription } from "@/lib/api";

/** Digest subscription of an email link's owner, or of the signed-in user. */
export function useDigestSubscription(token?: string) {
  const queryClient = useQueryClient();
  const queryKey = ["digest-subscription", token ?? null];

  const { data, error } = useQuery({
    queryKey,
    queryFn: () => getDigestSubscription(token),
    retry: false,
  });
  const save = useMutation({
    mutationFn: (subscribed: boolean) =>
      setDigestSubscription(subscribed, token),
    onSuccess: (saved) => queryClient.setQueryData(queryKey, saved),
  });

  return { subscribed: data?.subscribed, error, save };
}
