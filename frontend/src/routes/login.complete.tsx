import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Footer } from "@/components/layout/Footer";

export const Route = createFileRoute("/login/complete")({
  component: LoginCompletePage,
});

const REDIRECT_DELAY_MS = 1500;

function LoginCompletePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showFallbackLink, setShowFallbackLink] = useState(false);
  const isPopup = !!window.opener;

  const goHome = useCallback(
    () => navigate({ to: "/", search: { extend: undefined }, replace: true }),
    [navigate]
  );

  useEffect(() => {
    if (isPopup) {
      window.close();
      return;
    }

    let cancelled = false;
    // Refetch failures don't reject, so home always gets to decide what to show
    queryClient.refetchQueries({ queryKey: ["auth"] }).then(() => {
      if (!cancelled) goHome();
    });
    const timeout = setTimeout(
      () => setShowFallbackLink(true),
      REDIRECT_DELAY_MS
    );

    return () => {
      cancelled = true;
      clearTimeout(timeout);
    };
  }, [goHome, queryClient, isPopup]);

  return (
    <div className="min-h-full flex flex-col">
      <div className="flex flex-1 flex-col justify-center py-12 sm:px-6 lg:px-8">
        <div className="sm:mx-auto sm:w-full sm:max-w-md">
          <img
            className="mx-auto h-24 w-auto"
            src="/static/scruffy.png"
            alt="Scruffy"
          />
          <h2 className="mt-6 text-center text-3xl font-bold tracking-tight text-white">
            Signed in
          </h2>
        </div>
        <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md text-center">
          <div className="flex justify-center">
            <CheckCircle2 className="w-12 h-12 text-green-500" />
          </div>
          <p className="mt-4 text-gray-300">
            {isPopup ? "You can close this window." : "Redirecting..."}
          </p>
          {showFallbackLink && (
            <Button variant="plex" onClick={goHome}>
              Continue to app
            </Button>
          )}
        </div>
      </div>
      <Footer />
    </div>
  );
}
