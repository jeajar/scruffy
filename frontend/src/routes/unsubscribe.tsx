import { createFileRoute } from "@tanstack/react-router";
import { Footer } from "@/components/layout/Footer";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useDigestSubscription } from "@/hooks/useDigestSubscription";

export const Route = createFileRoute("/unsubscribe")({
  component: UnsubscribePage,
  validateSearch: (search: Record<string, unknown>) => ({
    token: typeof search.token === "string" ? search.token : "",
  }),
});

/** Works signed out. Opening it changes nothing: mail scanners open links too. */
function UnsubscribePage() {
  const { token } = Route.useSearch();
  const { subscribed, error, save } = useDigestSubscription(token);

  const [title, description] = error
    ? ["Something went wrong", error.message]
    : subscribed === undefined
      ? ["Digest", "Loading..."]
      : subscribed
        ? save.isSuccess
          ? ["You're subscribed", "You'll get the next digest."]
          : [
              "Unsubscribe from the digest?",
              "You'll still get reminders before your own requests are deleted.",
            ]
        : [
            "You're unsubscribed",
            "You won't get the digest anymore. You'll still get reminders about your own requests.",
          ];

  return (
    <div className="flex min-h-full flex-col">
      <main className="flex flex-1 flex-col justify-center px-4 py-12">
        <Card className="mx-auto w-full max-w-md border-gray-700 bg-scruffy-dark">
          <CardHeader role="status" className="text-center">
            <CardTitle className="text-white">{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </CardHeader>
          {!error && (
            <CardContent>
              {subscribed === undefined ? (
                <Skeleton className="h-10" />
              ) : (
                <Button
                  variant={subscribed ? "plex" : "outline"}
                  className="h-10 w-full"
                  disabled={save.isPending}
                  onClick={() => save.mutate(!subscribed)}
                >
                  {save.isPending
                    ? "Saving..."
                    : subscribed
                      ? "Unsubscribe"
                      : "Subscribe again"}
                </Button>
              )}
              {save.error && (
                <p role="alert" className="mt-2 text-sm text-red-400">
                  {save.error.message}
                </p>
              )}
            </CardContent>
          )}
        </Card>
      </main>
      <Footer />
    </div>
  );
}
