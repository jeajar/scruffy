import {
  createFileRoute,
  Link,
  Outlet,
  useNavigate,
  useRouterState,
} from "@tanstack/react-router";
import { Layout } from "@/components/layout";

export const Route = createFileRoute("/admin/settings")({
  component: SettingsLayoutPage,
});

const TABS = [
  { to: "/admin/settings/services", label: "Services" },
  { to: "/admin/settings/notifications", label: "Notifications" },
  { to: "/admin/settings/retention", label: "Retention" },
] as const;

function SettingsLayoutPage() {
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (s) => s.location.pathname });

  return (
    <Layout>
      <div className="px-4 sm:px-0">
        <h1 className="text-2xl font-semibold text-white">Settings</h1>

        <select
          aria-label="Settings section"
          className="mt-4 h-10 w-full rounded-md border border-gray-600 bg-scruffy-darker px-3 text-white sm:hidden"
          value={pathname}
          onChange={(e) =>
            navigate({ to: e.target.value as (typeof TABS)[number]["to"] })
          }
        >
          {TABS.map(({ to, label }) => (
            <option key={to} value={to}>
              {label}
            </option>
          ))}
        </select>
        <nav
          aria-label="Settings"
          className="mt-4 hidden gap-8 border-b border-gray-600 sm:flex"
        >
          {TABS.map(({ to, label }) => (
            <Link
              key={to}
              to={to}
              className="-mb-px border-b-2 border-transparent px-1 py-3 text-sm font-medium text-gray-400 transition-colors hover:border-gray-400 hover:text-gray-200 data-[status=active]:border-primary data-[status=active]:text-white"
            >
              {label}
            </Link>
          ))}
        </nav>

        <div className="mt-6">
          <Outlet />
        </div>
      </div>
    </Layout>
  );
}
