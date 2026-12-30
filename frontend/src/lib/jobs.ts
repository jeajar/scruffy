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
};

/** Cron expression to label. Weekdays are named because the scheduler counts from Monday. */
export const SCHEDULE_PRESETS: Record<string, string> = {
  "0 * * * *": "Every hour",
  "0 */6 * * *": "Every 6 hours",
  "0 4 * * *": "Every day at 4:00",
  "0 4 * * sun": "Every Sunday at 4:00",
};

const count = (n: number, one: string, many = one) =>
  `${n} ${n === 1 ? one : many}`;

/** One line saying what a run did. */
export function describeRun({ summary, error_message }: JobRun): string {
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
    failures && `${failures} failed`,
  ].filter(Boolean);
  return parts.join(" · ") || "Nothing to do";
}
