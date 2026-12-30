import { createFileRoute, Navigate, Outlet } from "@tanstack/react-router";
import { LoadingScreen } from "@/components/ui/loading-screen";
import { useAuth } from "@/hooks/useAuth";

export const Route = createFileRoute("/admin")({
  component: AdminGuard,
});

/** Guards every /admin route, so child routes can assume an admin user. */
function AdminGuard() {
  const { isAuthenticated, isAdmin, isLoading } = useAuth();

  if (isLoading) return <LoadingScreen />;
  if (!isAuthenticated) return <Navigate to="/login" search={{}} replace />;
  if (!isAdmin) {
    return <Navigate to="/" search={{ extend: undefined }} replace />;
  }
  return <Outlet />;
}
