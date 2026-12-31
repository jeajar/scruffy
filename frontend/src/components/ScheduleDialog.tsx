import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Checkbox, Field } from "@/components/ui/field";
import { useEditSchedule } from "@/hooks/useSchedules";
import type { JobType, Schedule } from "@/lib/api";
import { DEFAULT_SCHEDULE, JOBS, SCHEDULE_PRESETS } from "@/lib/jobs";

const CUSTOM = "custom";

/** Mount it to open it, so each opening starts from the saved schedule. */
export function ScheduleDialog({
  jobType,
  schedule,
  onClose,
}: {
  jobType: JobType;
  schedule?: Schedule;
  onClose: () => void;
}) {
  const selectId = useId();
  const { save, remove } = useEditSchedule(jobType, schedule);
  const presets = SCHEDULE_PRESETS[jobType];
  const [cron, setCron] = useState(
    schedule?.cron_expression ?? DEFAULT_SCHEDULE[jobType]
  );
  const [isCustom, setIsCustom] = useState(!(cron in presets));
  const [enabled, setEnabled] = useState(schedule?.enabled ?? true);

  const busy = save.isPending || remove.isPending;
  const error = save.error ?? remove.error;

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{JOBS[jobType].label} schedule</DialogTitle>
          <DialogDescription>
            Times are in the server&apos;s time zone.
          </DialogDescription>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(
              { cron_expression: cron, enabled },
              { onSuccess: onClose }
            );
          }}
        >
          <div>
            <label
              htmlFor={selectId}
              className="mb-1 block text-sm font-medium text-gray-300"
            >
              Run
            </label>
            <select
              id={selectId}
              className="h-10 w-full rounded-md border border-gray-600 bg-scruffy-darker px-3 text-white"
              value={isCustom ? CUSTOM : cron}
              onChange={(e) => {
                const custom = e.target.value === CUSTOM;
                setIsCustom(custom);
                if (!custom) setCron(e.target.value);
              }}
            >
              {Object.entries(presets).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
              <option value={CUSTOM}>Custom</option>
            </select>
          </div>
          {isCustom && (
            <Field
              label="Cron expression"
              help="Minute, hour, day, month, weekday. Name the weekdays (mon to sun): as numbers they count from Monday = 0."
              className="font-mono"
              value={cron}
              onChange={(e) => setCron(e.target.value)}
              autoComplete="off"
              required
            />
          )}
          <Checkbox label="Enabled" checked={enabled} onChange={setEnabled} />
          {error && (
            <p role="alert" className="text-sm text-red-400">
              {error.message}
            </p>
          )}
          <div className="flex gap-2">
            {schedule && (
              <Button
                type="button"
                variant="ghost"
                className="h-10 text-red-300"
                disabled={busy}
                onClick={() => {
                  if (confirm("Remove this schedule?")) {
                    remove.mutate(schedule.id, { onSuccess: onClose });
                  }
                }}
              >
                Remove
              </Button>
            )}
            <Button type="submit" className="ml-auto h-10" disabled={busy}>
              {save.isPending ? "Saving..." : "Save"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
