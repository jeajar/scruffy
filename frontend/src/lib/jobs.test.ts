import assert from "node:assert/strict";
import { test } from "node:test";
import type { JobRun } from "@/lib/api";
import { DEFAULT_SCHEDULE, describeRun, SCHEDULE_PRESETS } from "./jobs.ts";

const run = (changes: Partial<JobRun>): JobRun => ({
  id: 1,
  job_type: "process",
  finished_at: "2026-01-01T00:00:00Z",
  success: true,
  error_message: null,
  ...changes,
});
const person = { email: "a@b.c", title: "Movie" };

test("describes what a run did in one line", () => {
  assert.equal(
    describeRun(run({ summary: { items_checked: 1, needing_attention: 2 } })),
    "1 request checked · 2 need attention"
  );
  assert.equal(
    describeRun(
      run({
        summary: {
          reminders_sent: [{ ...person, days_left: 3 }],
          deletions: [person, person],
          failures: [{ ...person, action: "delete", error: "down" }],
        },
      })
    ),
    "1 reminder sent · 2 deleted · 1 failed"
  );
});

test("describes a digest", () => {
  const digest = (summary: JobRun["summary"]) =>
    describeRun(run({ job_type: "digest", summary }));
  assert.equal(
    digest({ leaving: 3, deleted: 5, sent: 12, failures: [] }),
    "3 leaving · 5 deleted · 12 emails sent"
  );
  assert.equal(digest({ leaving: 0, deleted: 0, sent: 0 }), "Nothing to send");
});

test("every default schedule is one of the job's presets", () => {
  for (const [job, cron] of Object.entries(DEFAULT_SCHEDULE)) {
    assert.ok(cron in SCHEDULE_PRESETS[job as JobRun["job_type"]]);
  }
});

test("describes empty, failed and old runs", () => {
  assert.equal(
    describeRun(run({ summary: { deletions: [] } })),
    "Nothing to do"
  );
  assert.equal(describeRun(run({ error_message: "Seerr down" })), "Seerr down");
  assert.equal(
    describeRun(run({ summary: { reminders: [{ ...person, days_left: 1 }] } })),
    "1 reminder sent"
  );
});
