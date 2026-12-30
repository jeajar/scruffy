import { createFileRoute, Navigate, useNavigate } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/useAuth";
import { Footer } from "@/components/layout/Footer";

export const Route = createFileRoute("/extend")({
  component: ExtendPage,
  validateSearch: (search: Record<string, unknown>) => ({
    request_id: Number(search.request_id) || undefined,
  }),
});

function ExtendPage() {
  const { request_id } = Route.useSearch();
  const { isAuthenticated, isLoading } = useAuth();

  if (!request_id) return <InvalidLink />;

  if (isLoading) {
    return (
      <div className="min-h-full flex flex-col items-center justify-center">
        <div className="plex-spinner" />
        <p className="mt-4 text-gray-400">Redirecting...</p>
      </div>
    );
  }

  // The home page opens the extension modal for the `extend` param
  return isAuthenticated ? (
    <Navigate to="/" search={{ extend: request_id }} replace />
  ) : (
    <Navigate
      to="/login"
      search={{ return_url: `/extend?request_id=${request_id}` }}
      replace
    />
  );
}

function InvalidLink() {
  const navigate = useNavigate();

  return (
    <div className="min-h-full flex flex-col">
      <div className="flex flex-1 flex-col justify-center py-12 sm:px-6 lg:px-8">
        <div className="sm:mx-auto sm:w-full sm:max-w-md">
          <Card className="bg-scruffy-dark border-gray-700">
            <CardHeader>
              <CardTitle className="text-center text-white">
                Invalid Link
              </CardTitle>
              <CardDescription className="text-center">
                This extension link is invalid. Please use the link from your
                reminder email.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button
                variant="plex"
                className="w-full"
                onClick={() =>
                  navigate({ to: "/", search: { extend: undefined } })
                }
              >
                Go to Media Requests
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
      <Footer />
    </div>
  );
}
