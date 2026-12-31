import type { JobRun, JobType } from "@/lib/api";

export const JOBS: Record<JobType, { label: string; description: string }> = {
  check: {
    label: "Check (dry run)",
    description:
      "Counts the requests a clean-up would act on. Sends and deletes nothing.",
  },
  process: {
    label: "Clean up",
    description: "Sends reminders and deletes media that is due for deletion.",
  },
  digest: {
    label: "Digest",
    description:
      "Emails every subscriber what is leaving before the next digest and what was deleted since the last one.",
  },
};

const FREQUENT_PRESETS = {
  "0 * * * *": "Every hour",
  "0 */6 * * *": "Every 6 hours",
  "0 4 * * *": "Every day at 4:00",
  "0 4 * * sun": "Every Sunday at 4:00",
};

/** Cron expression to label. Weekdays are named because the scheduler counts from Monday. */
export const SCHEDULE_PRESETS: Record<JobType, Record<string, string>> = {
  check: FREQUENT_PRESETS,
  process: FREQUENT_PRESETS,
  digest: {
    "0 8 * * mon": "Every Monday at 8:00",
    "0 8 1 * *": "The 1st of the month at 8:00",
  },
};

export const DEFAULT_SCHEDULE: Record<JobType, string> = {
  check: "0 4 * * *",
  process: "0 4 * * *",
  digest: "0 8 * * mon",
};

const count = (n: number, one: string, many = one) =>
  `${n} ${n === 1 ? one : many}`;

/** One line saying what a run did. */
export function describeRun({
  job_type,
  summary,
  error_message,
}: JobRun): string {
  if (!summary) return error_message ?? "No details recorded";

  const reminders = (summary.reminders_sent ?? summary.reminders ?? []).length;
  const deletions = summary.deletions?.length ?? 0;
  const failures = summary.failures?.length ?? 0;
  const parts = [
    summary.items_checked !== undefined &&
      `${count(summary.items_checked, "request", "requests")} checked`,
    summary.needing_attention &&
      count(summary.needing_attention, "needs attention", "need attention"),
    reminders && `${count(reminders, "reminder", "reminders")} sent`,
    deletions && `${deletions} deleted`,
    summary.leaving && `${summary.leaving} leaving`,
    summary.deleted && `${summary.deleted} deleted`,
    summary.sent && `${count(summary.sent, "email", "emails")} sent`,
    failures && `${failures} failed`,
  ].filter(Boolean);
  const nothing = job_type === "digest" ? "Nothing to send" : "Nothing to do";
  return parts.join(" · ") || nothing;
}
