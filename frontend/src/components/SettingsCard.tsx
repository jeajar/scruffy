import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminSettings } from "@/hooks/useAdminSettings";
import type { AdminSettings } from "@/lib/api";

/** Frame of a settings tab. Renders its form once the settings are loaded. */
export function SettingsCard({
  title,
  icon: Icon,
  description,
  children,
}: {
  title: string;
  icon: LucideIcon;
  description: string;
  children: (settings: AdminSettings) => ReactNode;
}) {
  const { settings, loadError } = useAdminSettings();

  return (
    <Card className="border-gray-700 bg-scruffy-dark">
      <CardHeader className="p-4 sm:p-6">
        <CardTitle className="flex items-center gap-2 text-white">
          <Icon className="h-5 w-5" aria-hidden />
          {title}
        </CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6 p-4 pt-0 sm:p-6 sm:pt-0">
        {settings ? (
          children(settings)
        ) : loadError ? (
          <p role="alert" className="text-sm text-red-400">
            Unable to load settings: {loadError.message}
          </p>
        ) : (
          <>
            <Skeleton className="h-16" />
            <Skeleton className="h-16" />
            <Skeleton className="h-16" />
          </>
        )}
      </CardContent>
    </Card>
  );
}
