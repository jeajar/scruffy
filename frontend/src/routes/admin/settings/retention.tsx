import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Clock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SettingsCard } from "@/components/SettingsCard";
import { Field } from "@/components/ui/field";
import { useAdminSettings } from "@/hooks/useAdminSettings";
import type { AdminSettings } from "@/lib/api";

export const Route = createFileRoute("/admin/settings/retention")({
  component: RetentionPage,
});

interface RetentionForm {
  retention: string;
  reminder: string;
  extension: string;
  appBaseUrl: string;
}

const isValidDays = (days: number) => days >= 1 && days <= 365;

function RetentionPage() {
  return (
    <SettingsCard
      title="Retention"
      icon={Clock}
      description="How long media is kept, when reminders go out and how much time an extension adds."
    >
      {(settings) => <RetentionFields settings={settings} />}
    </SettingsCard>
  );
}

function RetentionFields({ settings }: { settings: AdminSettings }) {
  const { update, isUpdating, updateError } = useAdminSettings();
  // Unsaved edits, layered over the server values
  const [draft, setDraft] = useState<Partial<RetentionForm>>({});

  const form: RetentionForm = {
    retention: String(settings.retention_days),
    reminder: String(settings.reminder_days),
    extension: String(settings.extension_days),
    appBaseUrl: settings.app_base_url,
    ...draft,
  };
  const body = {
    retention_days: parseInt(form.retention, 10),
    reminder_days: parseInt(form.reminder, 10),
    extension_days: parseInt(form.extension, 10),
    app_base_url: form.appBaseUrl.trim(),
  };

  const isValid =
    isValidDays(body.retention_days) &&
    isValidDays(body.reminder_days) &&
    isValidDays(body.extension_days) &&
    body.reminder_days < body.retention_days;
  const hasChanges =
    body.retention_days !== settings.retention_days ||
    body.reminder_days !== settings.reminder_days ||
    body.extension_days !== settings.extension_days ||
    body.app_base_url !== settings.app_base_url;

  const field = (name: keyof RetentionForm) => ({
    value: form[name],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) =>
      setDraft((d) => ({ ...d, [name]: e.target.value })),
  });
  const daysField = (name: keyof RetentionForm) => ({
    ...field(name),
    type: "number",
    min: 1,
    max: 365,
    className: "w-24",
  });

  return (
    <>
      <Field
        label="Retention days"
        help="Days to keep media before deletion (1–365)"
        {...daysField("retention")}
      />
      <Field
        label="Reminder days before deletion"
        help="Send reminder when this many days remain (must be less than retention days)"
        {...daysField("reminder")}
      />
      <Field
        label="Extension days"
        help="Days to add when a user requests an extension (1–365)"
        {...daysField("extension")}
      />
      <Field
        label="Instance URL"
        help='Public URL of this app. Used for the "I need more time!" link in reminder emails. Leave empty to use the value from environment (APP_BASE_URL).'
        type="url"
        placeholder="https://scruffy.example.com"
        className="max-w-md"
        {...field("appBaseUrl")}
      />
      {updateError && (
        <p className="text-sm text-red-400">{updateError.message}</p>
      )}
      <Button
        onClick={() => update(body, { onSuccess: () => setDraft({}) })}
        disabled={isUpdating || !isValid || !hasChanges}
      >
        {isUpdating ? "Saving..." : "Save"}
      </Button>
    </>
  );
}
