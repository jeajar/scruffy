import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Mail, Pencil, Play } from "lucide-react";
import { RunBadge } from "@/components/JobRunCard";
import { ScheduleDialog } from "@/components/ScheduleDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useJobRuns, useRunJob } from "@/hooks/useJobRuns";
import { previewDigest, type JobType, type Schedule } from "@/lib/api";
import { JOBS, SCHEDULE_PRESETS } from "@/lib/jobs";
import { cn, formatDateTime } from "@/lib/utils";

/** Asked before running a job that has effects. */
const CONFIRM: Partial<Record<JobType, string>> = {
  process:
    "Run the clean-up now? This sends reminders and deletes all media that is due for deletion.",
  digest:
    "Send the digest now? This emails every subscriber. The next digest will only list deletions from now on.",
};

export function JobCard({
  jobType,
  schedule,
}: {
  jobType: JobType;
  schedule?: Schedule;
}) {
  const [editing, setEditing] = useState(false);
  const { data, error } = useJobRuns(1, 1, jobType);
  const run = useRunJob();
  const lastRun = data?.items[0];
  const { label, description } = JOBS[jobType];

  return (
    <section
      aria-label={label}
      className="flex min-w-0 flex-col rounded-xl bg-scruffy-dark p-4 shadow-md ring-1 ring-gray-700"
    >
      <h2 className="text-lg font-bold text-white">{label}</h2>
      <p className="mt-1 text-sm text-gray-400">{description}</p>

      <dl className="my-4 space-y-3 text-sm">
        <div>
          <dt className="text-gray-400">Schedule</dt>
          <dd className="flex min-h-6 flex-wrap items-center gap-2 font-medium text-gray-100">
            {schedule
              ? (SCHEDULE_PRESETS[jobType][schedule.cron_expression] ?? (
                  <code className="wrap-anywhere">
                    {schedule.cron_expression}
                  </code>
                ))
              : "Not scheduled"}
            {schedule && !schedule.enabled && (
              <Badge variant="warning">Disabled</Badge>
            )}
          </dd>
        </div>
        <div>
          <dt className="text-gray-400">Last result</dt>
          <dd className="flex min-h-6 flex-wrap items-center gap-2 font-medium text-gray-100">
            {run.isPending ? (
              <Badge variant="processing">Running</Badge>
            ) : lastRun ? (
              <>
                <RunBadge run={lastRun} />
                {formatDateTime(lastRun.finished_at)}
              </>
            ) : data ? (
              "Never run"
            ) : error ? (
              "Unknown"
            ) : (
              <Skeleton className="h-5 w-40" />
            )}
          </dd>
        </div>
      </dl>

      {run.error && (
        <p role="alert" className="mb-4 text-sm text-red-400">
          {run.error.message}
        </p>
      )}

      <div className="mt-auto flex flex-wrap gap-2">
        {schedule && (
          <Button
            className="h-10"
            disabled={run.isPending}
            onClick={() => {
              const question = CONFIRM[jobType];
              if (!question || confirm(question)) {
                run.mutate(schedule);
              }
            }}
          >
            <Play aria-hidden />
            {run.isPending ? "Running..." : "Run now"}
          </Button>
        )}
        <Button
          variant={schedule ? "outline" : "default"}
          className="h-10 border-gray-600"
          onClick={() => setEditing(true)}
        >
          <Pencil aria-hidden />
          {schedule ? "Edit" : "Set schedule"}
        </Button>
        {schedule && jobType === "digest" && <PreviewButton />}
      </div>

      {editing && (
        <ScheduleDialog
          jobType={jobType}
          schedule={schedule}
          onClose={() => setEditing(false)}
        />
      )}
    </section>
  );
}

function PreviewButton() {
  const preview = useMutation({ mutationFn: previewDigest });
  return (
    <>
      <Button
        variant="outline"
        className="h-10 border-gray-600"
        disabled={preview.isPending}
        onClick={() => preview.mutate()}
      >
        <Mail aria-hidden />
        {preview.isPending ? "Sending..." : "Send me a preview"}
      </Button>
      <p
        role="status"
        className={cn(
          "w-full text-sm wrap-anywhere empty:hidden",
          preview.error ? "text-red-400" : "text-gray-300"
        )}
      >
        {preview.error?.message ??
          (preview.data &&
            (preview.data.sent
              ? `Sent to ${preview.data.email}`
              : "Nothing to send right now"))}
      </p>
    </>
  );
}
