import { ChevronDown } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { JobRun, JobRunSummaryReminder } from "@/lib/api";
import { describeRun, JOBS } from "@/lib/jobs";
import { cn, formatDateTime } from "@/lib/utils";

export function RunBadge({ run }: { run: JobRun }) {
  return (
    <Badge variant={run.success ? "safe" : "danger"}>
      {run.success ? "Success" : "Failed"}
    </Badge>
  );
}

const reminderText = (r: JobRunSummaryReminder) =>
  `${r.title} → ${r.email} (${r.days_left} days left)`;

export function JobRunCard({
  run,
  expanded,
  onToggle,
}: {
  run: JobRun;
  expanded: boolean;
  onToggle: () => void;
}) {
  const detailsId = `run-${run.id}-details`;
  const { summary } = run;
  const lists = [
    {
      label: "Failed",
      items: summary?.failures?.map(
        (f) => `${f.title} (${f.action}): ${f.error}`
      ),
    },
    {
      label: "Deleted",
      items: summary?.deletions?.map(
        (d) => `${d.title} (requested by ${d.email})`
      ),
    },
    {
      label: "Reminders sent",
      // Old runs only have `reminders`
      items: (summary?.reminders_sent ?? summary?.reminders)?.map(reminderText),
    },
    {
      label: "Needs attention",
      items: summary?.needs_attention?.map(reminderText),
    },
  ].filter(({ items }) => items?.length);
  // The error of a run with failures only repeats the first one
  const error = summary?.failures?.length ? null : run.error_message;
  const hasDetails = lists.length > 0 || !!error;

  return (
    <li className="overflow-hidden rounded-xl bg-scruffy-dark shadow-md ring-1 ring-gray-700">
      <button
        type="button"
        className="flex w-full items-center gap-3 p-3 text-left focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
        disabled={!hasDetails}
        aria-expanded={hasDetails ? expanded : undefined}
        aria-controls={hasDetails ? detailsId : undefined}
        onClick={onToggle}
      >
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-bold text-white">
              {JOBS[run.job_type].label}
            </span>
            <RunBadge run={run} />
            <span className="text-sm text-gray-400">
              {formatDateTime(run.finished_at)}
            </span>
          </span>
          <span className="truncate text-sm text-gray-300">
            {describeRun(run)}
          </span>
        </span>
        {hasDetails && (
          <ChevronDown
            aria-hidden
            className={cn(
              "h-5 w-5 shrink-0 text-gray-400 transition-transform",
              expanded && "rotate-180"
            )}
          />
        )}
      </button>

      {hasDetails && (
        <div
          id={detailsId}
          hidden={!expanded}
          className="space-y-3 border-t border-gray-700 p-3 text-sm wrap-anywhere text-gray-300 sm:p-4"
        >
          {error && <p className="text-red-300">{error}</p>}
          {lists.map(({ label, items }) => (
            <div key={label}>
              <h3 className="font-medium text-gray-400">{label}</h3>
              <ul className="mt-1 list-disc pl-5 space-y-0.5">
                {items?.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </li>
  );
}
