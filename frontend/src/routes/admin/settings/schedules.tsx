import { createFileRoute, Navigate } from "@tanstack/react-router";

export const Route = createFileRoute("/admin/settings/schedules")({
  component: () => <Navigate to="/admin/jobs" replace />,
});
