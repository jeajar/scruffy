import { createFileRoute, Navigate, Outlet } from "@tanstack/react-router";
import { Layout } from "@/components/layout";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/hooks/useAuth";

export const Route = createFileRoute("/admin")({
  component: AdminGuard,
});

/** Guards every /admin route, so child routes can assume an admin user. */
function AdminGuard() {
  const { isAuthenticated, isAdmin, isLoading } = useAuth();

  if (isLoading) {
    return (
      <Layout>
        <div className="px-4 sm:px-0">
          <Skeleton className="h-96" />
        </div>
      </Layout>
    );
  }
  if (!isAuthenticated) return <Navigate to="/login" search={{}} replace />;
  if (!isAdmin) {
    return <Navigate to="/" search={{ extend: undefined }} replace />;
  }
  return <Outlet />;
}
