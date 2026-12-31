import { createFileRoute, Navigate } from "@tanstack/react-router";
import { Layout } from "@/components/layout";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useDigestSubscription } from "@/hooks/useDigestSubscription";

export const Route = createFileRoute("/settings")({
  component: SettingsPage,
});

function SettingsPage() {
  const { isAuthenticated, isLoading } = useAuth();

  if (!isLoading && !isAuthenticated) {
    return (
      <Navigate to="/login" search={{ return_url: "/settings" }} replace />
    );
  }
  return (
    <Layout>
      <div className="max-w-2xl px-4 sm:px-0">
        <h1 className="text-2xl font-semibold text-white">Email preferences</h1>
        <Card className="mt-4 border-gray-700 bg-scruffy-dark">
          <CardHeader className="p-4 sm:p-6">
            <CardTitle className="text-white">Digest</CardTitle>
            <CardDescription>
              A periodic email listing what is leaving the library and what was
              deleted. Reminders about your own requests are always sent.
            </CardDescription>
          </CardHeader>
          <CardContent className="p-4 pt-0 sm:p-6 sm:pt-0">
            {isLoading ? <Skeleton className="h-6" /> : <DigestSwitch />}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}

function DigestSwitch() {
  const { subscribed, error, save } = useDigestSubscription();
  const problem = error ?? save.error;

  return (
    <>
      {subscribed !== undefined ? (
        <Checkbox
          label="Email me the digest"
          // Shows the new value while saving, and goes back if that fails
          checked={save.isPending ? save.variables : subscribed}
          onChange={(checked) => save.mutate(checked)}
        />
      ) : (
        !error && <Skeleton className="h-6" />
      )}
      {problem && (
        <p role="alert" className="mt-2 text-sm text-red-400">
          {problem.message}
        </p>
      )}
      <p role="status" className="mt-2 text-sm text-gray-400 empty:hidden">
        {save.isSuccess && "Saved"}
      </p>
    </>
  );
}
