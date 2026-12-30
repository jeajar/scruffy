import { CalendarClock, Clock, Mail, Server } from "lucide-react";

export const settingsNav = [
  { to: "/admin/settings/schedules", label: "Schedules", icon: CalendarClock },
  { to: "/admin/settings/services", label: "Services", icon: Server },
  { to: "/admin/settings/notifications", label: "Notifications", icon: Mail },
  { to: "/admin/settings/retention", label: "Retention", icon: Clock },
] as const;
