import { useState } from "react";
import { Pencil, Play } from "lucide-react";
import { RunBadge } from "@/components/JobRunCard";
import { ScheduleDialog } from "@/components/ScheduleDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useJobRuns, useRunJob } from "@/hooks/useJobRuns";
import type { JobType, Schedule } from "@/lib/api";
import { JOBS, SCHEDULE_PRESETS } from "@/lib/jobs";
import { formatDateTime } from "@/lib/utils";

const CONFIRM_CLEAN_UP =
  "Run the clean-up now? This sends reminders and deletes all media that is due for deletion.";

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
              ? (SCHEDULE_PRESETS[schedule.cron_expression] ?? (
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
              if (jobType === "check" || confirm(CONFIRM_CLEAN_UP)) {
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
