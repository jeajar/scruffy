import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
import {
  getEmailPreferences,
  updateEmailPreferences,
  type EmailKind,
} from "@/lib/api";
import { cn } from "@/lib/utils";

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
            <CardTitle className="text-white">Email me</CardTitle>
            <CardDescription>
              Changes are saved right away and only affect you.
            </CardDescription>
          </CardHeader>
          <CardContent className="p-4 pt-0 sm:p-6 sm:pt-0">
            {isLoading ? <Skeleton className="h-40" /> : <Preferences />}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}

const EMAILS: { kind: EmailKind; label: string; help: string }[] = [
  {
    kind: "reminder",
    label: "Reminders",
    help: "Before one of your requests is deleted, while you can still extend it.",
  },
  {
    kind: "deletion",
    label: "Deletion notices",
    help: "When one of your requests has been deleted.",
  },
  {
    kind: "digest",
    label: "Digest",
    help: "Now and then, what is leaving the whole library and what was deleted.",
  },
];

function Preferences() {
  const queryClient = useQueryClient();
  const queryKey = ["email-preferences"];
  const { data, error } = useQuery({ queryKey, queryFn: getEmailPreferences });
  const save = useMutation({
    mutationFn: updateEmailPreferences,
    onSuccess: (saved) => {
      queryClient.setQueryData(queryKey, saved);
      // Turning reminders off can bring deletion dates forward
      queryClient.invalidateQueries({ queryKey: ["media"] });
    },
  });

  if (!data) {
    return error ? (
      <p role="alert" className="text-sm text-red-400">
        {error.message}
      </p>
    ) : (
      <Skeleton className="h-40" />
    );
  }

  // Shows the new value while saving, and goes back if that fails
  const shown = save.isPending ? { ...data, ...save.variables } : data;
  return (
    <fieldset disabled={save.isPending} className="space-y-4">
      <legend className="sr-only">Email me</legend>
      {EMAILS.map(({ kind, label, help }) => (
        <div key={kind}>
          <Checkbox
            label={label}
            checked={shown[kind]}
            onChange={(checked) => save.mutate({ [kind]: checked })}
          />
          <p className="ml-6 text-sm text-gray-400">{help}</p>
          {kind === "reminder" && !shown.reminder && (
            <p role="status" className="ml-6 mt-1 text-sm text-yellow-300">
              Your requests will be deleted on their date without warning. You
              can still see the dates and extend them on the Requests page.
            </p>
          )}
        </div>
      ))}
      <p
        role={save.error ? "alert" : "status"}
        className={cn(
          "text-sm empty:hidden",
          save.error ? "text-red-400" : "text-gray-400"
        )}
      >
        {save.error?.message ?? (save.isSuccess && "Saved")}
      </p>
    </fieldset>
  );
}
