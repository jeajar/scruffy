import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Server } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SettingsCard } from "@/components/SettingsCard";
import { Field } from "@/components/ui/field";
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
  return (
    <SettingsCard
      title="Services"
      icon={Server}
      description="Where Scruffy finds Seerr, Radarr and Sonarr. Save before testing: Test uses the saved values."
    >
      {(settings) => <ServicesForm saved={settings.services} />}
    </SettingsCard>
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
      {
        onSuccess: () => {
          setUrls({});
          setApiKeys({});
        },
      }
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
      <Button onClick={handleSave} disabled={isUpdating}>
        {isUpdating ? "Saving..." : "Save"}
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
    <fieldset className="space-y-2">
      <legend className="font-medium text-white">{label}</legend>
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <Field
          label="URL"
          type="url"
          value={url}
          onChange={(e) => onUrlChange(e.target.value)}
        />
        <Field
          label="API key"
          type="password"
          value={apiKey}
          onChange={(e) => onApiKeyChange(e.target.value)}
          placeholder={apiKeySet ? "Leave blank to keep" : undefined}
          autoComplete="off"
        />
        <Button
          variant="outline"
          onClick={() => test.mutate()}
          disabled={test.isPending}
          className="h-10 border-gray-600"
        >
          {test.isPending ? "Testing..." : "Test"}
        </Button>
      </div>
      {testMessage && (
        <p
          role="status"
          className={cn(
            "wrap-anywhere text-sm",
            test.data?.status === "ok" ? "text-green-400" : "text-red-400"
          )}
        >
          {testMessage}
        </p>
      )}
    </fieldset>
  );
}
