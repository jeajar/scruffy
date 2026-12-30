import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { useAdminSettings } from "@/hooks/useAdminSettings";
import type { EmailConfig } from "@/lib/api";

export const Route = createFileRoute("/admin/settings/notifications")({
  component: NotificationsPage,
});

function NotificationsPage() {
  const { settings } = useAdminSettings();

  return (
    <Card className="bg-scruffy-dark border-gray-700 w-full">
      <CardHeader>
        <CardTitle className="text-white flex items-center gap-2">
          <Mail className="h-5 w-5" />
          Notifications
        </CardTitle>
        <CardDescription>
          Configure email notifications for reminders and deletion notices.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {settings ? (
          <EmailForm saved={settings.notifications.email} />
        ) : (
          <div className="plex-spinner" />
        )}
      </CardContent>
    </Card>
  );
}

function EmailForm({ saved }: { saved: EmailConfig }) {
  const { update, isUpdating, updateError } = useAdminSettings();
  // Unsaved edits, layered over the server values
  const [draft, setDraft] = useState<Partial<EmailConfig>>({});
  const [smtpPassword, setSmtpPassword] = useState("");

  const email = { ...saved, ...draft };
  const edit = (patch: Partial<EmailConfig>) =>
    setDraft((d) => ({ ...d, ...patch }));

  const handleSave = () =>
    update(
      {
        notifications: {
          email: {
            enabled: email.enabled,
            smtp_host: email.smtp_host,
            smtp_port: email.smtp_port,
            smtp_username: email.smtp_username || undefined,
            smtp_password: smtpPassword || undefined,
            smtp_from_email: email.smtp_from_email,
            smtp_ssl_tls: email.smtp_ssl_tls,
            smtp_starttls: email.smtp_starttls,
          },
        },
      },
      { onSuccess: () => setDraft({}) }
    );

  return (
    <>
      <Checkbox
        label="Enable email notifications"
        checked={email.enabled}
        onChange={(enabled) => edit({ enabled })}
      />
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field
          label="SMTP Host"
          type="text"
          value={email.smtp_host}
          onChange={(e) => edit({ smtp_host: e.target.value })}
        />
        <Field
          label="SMTP Port"
          type="number"
          value={email.smtp_port}
          onChange={(e) =>
            edit({ smtp_port: parseInt(e.target.value, 10) || 25 })
          }
        />
      </div>
      <Field
        label="SMTP Username"
        type="text"
        value={email.smtp_username ?? ""}
        onChange={(e) => edit({ smtp_username: e.target.value })}
        autoComplete="off"
      />
      <Field
        label="SMTP Password"
        type="password"
        value={smtpPassword}
        onChange={(e) => setSmtpPassword(e.target.value)}
        placeholder={
          email.smtp_password_set ? "••••••••" : "Leave blank to keep"
        }
        autoComplete="new-password"
      />
      <Field
        label="From Email"
        type="email"
        value={email.smtp_from_email}
        onChange={(e) => edit({ smtp_from_email: e.target.value })}
      />
      <div className="flex gap-4">
        <Checkbox
          label="SSL/TLS"
          checked={email.smtp_ssl_tls}
          onChange={(smtp_ssl_tls) => edit({ smtp_ssl_tls })}
        />
        <Checkbox
          label="STARTTLS"
          checked={email.smtp_starttls}
          onChange={(smtp_starttls) => edit({ smtp_starttls })}
        />
      </div>
      {updateError && (
        <p className="text-sm text-red-400">{updateError.message}</p>
      )}
      <Button
        onClick={handleSave}
        disabled={isUpdating}
        className="bg-scruffy-teal hover:bg-scruffy-teal/90"
      >
        {isUpdating ? "Saving..." : "Save Email"}
      </Button>
    </>
  );
}

function Checkbox({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="flex items-center gap-2 text-sm text-gray-300">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="rounded border-gray-600 bg-scruffy-darker"
      />
      {label}
    </label>
  );
}
