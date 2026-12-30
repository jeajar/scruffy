import { createFileRoute, Navigate } from "@tanstack/react-router";

export const Route = createFileRoute("/admin/schedules")({
  component: () => <Navigate to="/admin/jobs" replace />,
});
