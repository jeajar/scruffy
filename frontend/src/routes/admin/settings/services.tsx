import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Server } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAdminSettings } from "@/hooks/useAdminSettings";
import {
  testServiceConnection,
  type ServiceName,
  type ServicesConfig,
} from "@/lib/api";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/admin/settings/services")({
  component: ServicesPage,
});

function ServicesPage() {
  const { settings } = useAdminSettings();

  return (
    <Card className="bg-scruffy-dark border-gray-700 w-full">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Server className="h-5 w-5" />
          Services
        </CardTitle>
        <CardDescription>
          Configure Seerr, Radarr, and Sonarr URLs and API keys.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {settings ? (
          <ServicesForm saved={settings.services} />
        ) : (
          <div className="plex-spinner" />
        )}
      </CardContent>
    </Card>
  );
}

function ServicesForm({ saved }: { saved: ServicesConfig }) {
  const { update, isUpdating, updateError } = useAdminSettings();
  // Unsaved edits, layered over the server values
  const [urls, setUrls] = useState<Partial<Record<ServiceName, string>>>({});
  const [apiKeys, setApiKeys] = useState<Partial<Record<ServiceName, string>>>(
    {}
  );

  const urlOf = (service: ServiceName) => urls[service] ?? saved[service].url;
  const changesFor = (service: ServiceName) => ({
    url: urlOf(service),
    api_key: apiKeys[service] || undefined,
  });

  const handleSave = () =>
    update(
      {
        services: {
          overseerr: changesFor("overseerr"),
          radarr: changesFor("radarr"),
          sonarr: changesFor("sonarr"),
        },
      },
      { onSuccess: () => setUrls({}) }
    );

  const rowProps = (service: ServiceName) => ({
    service,
    url: urlOf(service),
    onUrlChange: (url: string) => setUrls((u) => ({ ...u, [service]: url })),
    apiKey: apiKeys[service] ?? "",
    onApiKeyChange: (key: string) =>
      setApiKeys((k) => ({ ...k, [service]: key })),
    apiKeySet: saved[service].api_key_set,
  });

  return (
    <>
      <ServiceRow label="Seerr" {...rowProps("overseerr")} />
      <ServiceRow label="Radarr" {...rowProps("radarr")} />
      <ServiceRow label="Sonarr" {...rowProps("sonarr")} />
      {updateError && (
        <p className="text-sm text-red-400">{updateError.message}</p>
      )}
      <Button
        onClick={handleSave}
        disabled={isUpdating}
        className="bg-scruffy-teal hover:bg-scruffy-teal/90"
      >
        {isUpdating ? "Saving..." : "Save Services"}
      </Button>
    </>
  );
}

function ServiceRow({
  label,
  service,
  url,
  onUrlChange,
  apiKey,
  onApiKeyChange,
  apiKeySet,
}: {
  label: string;
  service: ServiceName;
  url: string;
  onUrlChange: (url: string) => void;
  apiKey: string;
  onApiKeyChange: (apiKey: string) => void;
  apiKeySet: boolean;
}) {
  const test = useMutation({
    mutationFn: () => testServiceConnection(service),
  });
  const testMessage = test.error?.message ?? test.data?.message;

  return (
    <div className="space-y-2">
      <span className="block text-sm font-medium text-gray-300">{label}</span>
      <div className="flex gap-2">
        <Input
          type="url"
          value={url}
          onChange={(e) => onUrlChange(e.target.value)}
          placeholder={`${label} URL`}
          aria-label={`${label} URL`}
        />
        <Input
          type="password"
          value={apiKey}
          onChange={(e) => onApiKeyChange(e.target.value)}
          placeholder={apiKeySet ? "••••••••" : "API key"}
          aria-label={`${label} API key`}
          autoComplete="off"
        />
        <Button
          variant="outline"
          size="sm"
          onClick={() => test.mutate()}
          className="shrink-0 border-gray-600 text-gray-300 hover:bg-gray-700"
        >
          Test
        </Button>
      </div>
      {testMessage && (
        <p
          className={cn(
            "text-sm",
            test.data?.status === "ok" ? "text-green-400" : "text-red-400"
          )}
        >
          {testMessage}
        </p>
      )}
    </div>
  );
}
