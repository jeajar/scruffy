import {
  createFileRoute,
  Outlet,
  useNavigate,
  useRouterState,
} from "@tanstack/react-router";
import { useState, useEffect, useCallback, useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  createPin,
  checkPin,
  getAuthStatus,
  type PinResponse,
} from "@/lib/api";
import { Footer } from "@/components/layout/Footer";

export const Route = createFileRoute("/login")({
  component: LoginPage,
  validateSearch: (
    search: Record<string, unknown>
  ): { return_url?: string; error?: string } => ({
    return_url:
      typeof search.return_url === "string" ? search.return_url : undefined,
    error: typeof search.error === "string" ? search.error : undefined,
  }),
});

const MAX_POLLS = 120; // 2 minutes at 1 second intervals

const NOT_IMPORTED =
  "Your Plex account is not imported on this server. Ask an admin to import users from Plex in Seerr.";

/** Message for the `error` param set by the auth callback redirect. */
function callbackErrorMessage(error: string): string {
  if (error === "not_claimed") return "Please complete the Plex sign-in first.";
  if (error === "not_imported") return NOT_IMPORTED;
  return "Authentication failed.";
}

type LoginState = "idle" | "waiting" | "success" | "error";

function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const { return_url, error: errorParam } = Route.useSearch();
  const [state, setState] = useState<LoginState>(errorParam ? "error" : "idle");
  const [pinData, setPinData] = useState<PinResponse | null>(null);
  const [error, setError] = useState(
    errorParam ? callbackErrorMessage(errorParam) : null
  );
  const [pollCount, setPollCount] = useState(0);
  const authPopupRef = useRef<Window | null>(null);

  const closePopup = useCallback(() => {
    authPopupRef.current?.close();
    authPopupRef.current = null;
  }, []);

  const fail = useCallback(
    (message: string) => {
      closePopup();
      setError(message);
      setState("error");
    },
    [closePopup]
  );

  const finishLogin = useCallback(async () => {
    setState("success");
    // Refetch auth so cache is updated before we navigate (avoids root redirecting back to /login)
    await queryClient.refetchQueries({ queryKey: ["auth"] });
    // Rewrite /extend?request_id=X to /?extend=X so user lands on home with modal
    const requestId = return_url?.match(/^\/extend\?request_id=(\d+)$/)?.[1];
    if (requestId) {
      navigate({
        to: "/",
        search: { extend: Number(requestId) },
        replace: true,
      });
    } else {
      navigate({ to: return_url || "/", replace: true });
    }
  }, [navigate, queryClient, return_url]);

  const createPinMutation = useMutation({
    mutationFn: createPin,
    onSuccess: (data) => {
      setPinData(data);
      setState("waiting");
      // On mobile (touch or narrow) or when popups are blocked, use full-window redirect so Plex sends user back to our callback
      const isMobile =
        window.innerWidth < 768 ||
        "ontouchstart" in window ||
        navigator.maxTouchPoints > 0;
      const popup = isMobile
        ? null
        : window.open(data.auth_url, "_blank", "width=600,height=700");
      if (!popup || popup.closed) {
        window.location.href = data.auth_url;
        return;
      }
      authPopupRef.current = popup;
    },
    onError: (err) => fail(err.message),
  });

  const handleLogin = () => {
    setError(null);
    setPollCount(0);
    createPinMutation.mutate();
  };

  const handleCancel = () => {
    closePopup();
    setState("idle");
    setPinData(null);
  };

  // Poll for PIN claim
  useEffect(() => {
    if (state !== "waiting" || !pinData) return;

    let active = true; // responses arriving after cancel or success are ignored
    let polls = 0;
    const pollInterval = setInterval(async () => {
      if (polls >= MAX_POLLS) {
        clearInterval(pollInterval);
        fail("Authentication timed out. Please try again.");
        return;
      }
      setPollCount(++polls);

      try {
        const result = await checkPin(pinData.pin_id);
        if (!active) return;
        if (result.authenticated) {
          clearInterval(pollInterval);
          // The popup stays on Plex's "Thanks!" page; we close it from the opener
          closePopup();
          await finishLogin();
        } else if (result.error) {
          clearInterval(pollInterval);
          fail(result.error === "not_imported" ? NOT_IMPORTED : result.error);
        }
      } catch {
        // Ignore poll errors, will retry
      }
    }, 1000);

    return () => {
      active = false;
      clearInterval(pollInterval);
    };
  }, [state, pinData, closePopup, fail, finishLogin]);

  // When popup closes (e.g. after callback + /auth/close), check auth and redirect if logged in
  useEffect(() => {
    if (state !== "waiting" || !pinData || !authPopupRef.current) return;

    let active = true;
    const checkClosedInterval = setInterval(async () => {
      if (!authPopupRef.current?.closed) return;
      clearInterval(checkClosedInterval);
      authPopupRef.current = null;
      try {
        const status = await getAuthStatus();
        if (active && status.authenticated) await finishLogin();
      } catch {
        // Ignore; polling will keep running
      }
    }, 500);

    return () => {
      active = false;
      clearInterval(checkClosedInterval);
    };
  }, [state, pinData, finishLogin]);

  // When on /login/complete (child route), render Outlet so LoginCompletePage mounts and runs goHome
  if (pathname === "/login/complete") {
    return <Outlet />;
  }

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
            Scruffy
          </h2>
          <p className="mt-2 text-center text-sm text-gray-400">
            Media Retention Manager
          </p>
        </div>

        <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md space-y-6">
          {state === "idle" && (
            <Button
              variant="plex"
              className="w-full"
              size="lg"
              onClick={handleLogin}
              disabled={createPinMutation.isPending}
            >
              <svg
                className="w-5 h-5 mr-2"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z" />
              </svg>
              {createPinMutation.isPending
                ? "Connecting..."
                : "Sign in with Plex"}
            </Button>
          )}

          {state === "waiting" && (
            <div className="text-center space-y-4">
              <div className="flex justify-center">
                <div className="plex-spinner" />
              </div>
              <p className="text-gray-300">
                Waiting for Plex authentication...
              </p>
              <p className="text-sm text-gray-500">
                Complete the sign-in in the Plex window that opened.
                {pollCount > 0 && (
                  <span className="block mt-1">({pollCount}s elapsed)</span>
                )}
              </p>
              <Button
                variant="ghost"
                onClick={handleCancel}
                className="text-gray-400 hover:text-white"
              >
                Cancel
              </Button>
            </div>
          )}

          {state === "success" && (
            <div className="text-center space-y-4">
              <div className="flex justify-center">
                <CheckCircle2 className="w-12 h-12 text-green-500" />
              </div>
              <p className="text-gray-300">Authentication successful!</p>
              <p className="text-sm text-gray-500">Redirecting...</p>
            </div>
          )}

          {state === "error" && (
            <div className="text-center space-y-4">
              <div className="flex justify-center">
                <AlertCircle className="w-12 h-12 text-red-500" />
              </div>
              <p className="text-gray-300">{error}</p>
              <Button
                variant="plex"
                onClick={() => {
                  setState("idle");
                  setError(null);
                }}
              >
                Try again
              </Button>
            </div>
          )}
        </div>
      </div>
      <Footer />
    </div>
  );
}
