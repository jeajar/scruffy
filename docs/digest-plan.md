# Digest plan

Target: 0.10.0, in one PR. Nothing is sent until an admin sets a schedule.
Terms are defined in [GLOSSARY.md](../GLOSSARY.md).

## Decisions

| Topic | Decision |
|---|---|
| Content | Library-wide, one email with two sections: leaving, then deleted. The reader's own requests are marked "Your request". No requester names. |
| Subscribers | Every Seerr user with an email address, until they unsubscribe. |
| Schedule | One cron schedule, like the other jobs. Presets: every Monday at 8:00, the 1st of the month at 8:00. Custom stays available. |
| Unsubscribing | The link in a digest affects the digest only. |
| Other emails | Reminders and deletion notices can be turned off in `/settings` only, since missing a reminder has consequences. |
| Without reminders | Deletion no longer waits for one: media goes when its retention period ends, as for people without an address. A date already announced by a reminder, or gained by an extension, still holds. |
| Unsubscribe link | Signed, no login, no expiry. Opens a page with a confirm button. One-click headers for mail apps. |
| Subscribing again | `/settings` for signed-in users. The unsubscribe page also offers it, for people without Plex. |
| Empty | No email if both sections are empty. An empty section is left out. |
| Failures | The period moves on once one email is delivered. No retry. If all fail, the next digest covers the period. |
| Run now | Asks first, sends to every subscriber, starts a new period. |
| Preview | Emails the admin only. Not recorded, period unchanged. |
| Length | 25 rows per section, then "and N more". |
| Extending | No button in the digest, only "See all requests". Anyone may still extend any request in the web UI, as decided for 0.8.0. |
| Duplicates | One row per request. Seerr blocks duplicate active requests, so nothing is merged. |

Out of scope: per-user frequency, retries, several digest schedules, a CLI command, deletions from before the upgrade.

## What a digest includes

At the time of a run, `now`:

- **Next digest**: the schedule's next fire time after `now` plus one minute. The minute stops a run that starts slightly early from finding itself.
- **Leaving**: requests whose expected deletion date (`today + max(days_left, 0)`) is on or before the next digest's date. `days_left` comes from `execute_with_retention`, so extensions and reminder notice already count. Soonest first, shown as "on or after <date>".
- **Deleted**: log entries from the period start up to `now`, newest first.
- **Period start**: the `period_end` saved by the last digest run that delivered at least one email. If there is none, `now` minus one schedule interval (the gap between the next two fire times).

`period_end` is the time the run started, not finished, so a deletion made while emails go out lands in the next digest.

The leaving range includes the next digest's own date, because a clean-up may run before the digest that day. A title due that day can therefore appear in both digests, but is never missed. Changed retention settings, or an extension, also move titles between digests.

Examples, with a digest every Monday at 8:00:

| Case | Result |
|---|---|
| Expected deletion on Thursday | Leaving this Monday, deleted next Monday |
| Extended by 7 days on Tuesday | Leaving again next Monday, with the new date |
| Server down for two Mondays | Next digest lists three weeks of deletions |
| Weekly changed to monthly | Leaving covers up to the 1st; deleted starts at the last digest |

## Backend

### 1. Deletion log

- `DeletionLogRepositoryInterface`: `add(deletion: PendingDeletionDTO)` and `list_between(start, end)`.
- Table `deletionlogmodel`: `request_id` primary key, `deleted_at` (indexed), `payload` JSON in the same format as `pendingdeletionmodel`. `create_all` adds it, so no migration.
- `DeleteMediaUseCase._delete` writes it after `delete_request` and **before** `discard`. A crash between the two is then retried, and the primary key makes the retry harmless.
- `payload` already holds the requester's email, which is enough for "Your request".

### 2. Subscribers

- `UserRepositoryInterface.list_users() -> list[UserDTO]` (`id`, `email`), implemented by `SeerrGateway`. Move the paging loop repeated in `user_imported_by_plex_id` and `get_user_by_plex_id` into one helper that all three use, keeping their current error behaviour.
- Skip addresses without an `@`. If Seerr returns users but none has an email field, fail with "the Seerr API key cannot read user emails"; Seerr hides them from keys that cannot manage users.
- `EmailOptOutRepositoryInterface`: `opted_out(kind) -> set[int]` and `set_subscribed(user_id, kind, subscribed)`. Table `emailoptoutmodel`, keyed by Seerr user ID and kind: `reminder`, `deletion` or `digest`.
- `RetentionCalculator.evaluate` gains `notice_waived`, for people who turned reminders off.

### 3. `SendDigestUseCase`

- `execute()` builds the digest once, then sends one message per subscriber, one after another.
- `preview(user)` builds the same digest for one person.
- Returns the run summary: `period_end`, `leaving`, `deleted`, `sent`, `failures`.
- Reads the period start from job history through the existing `JobRunRepositoryInterface.list_runs(job_type="digest")`.
- Fails with a clear message if email is off or no schedule exists. Failed lookups go to `failures`.
- `NotificationServiceInterface` and `IEmailClient` gain `send_digest(...)`.

### 4. Job type `digest`

- Add it to `JOB_TYPES`, both patterns in `routes/schedules.py` and the `job_type` filter in `routes/jobs.py`.
- `SendDigestUseCase` gets a provider for the schedule's next two fire times, wired in the container. It reads the stored cron even when the schedule is disabled, so "Run now" still works.
- A digest already in progress refuses a second one, so a double click cannot email everyone twice.
- Raise the scheduler's `misfire_grace_time`. The default is one second, so a busy server could skip a whole month.
- `POST /api/admin/digest/preview`, admin only.

### 5. Unsubscribe

- Move `_sign_data` and `_verify_signature` out of `api/auth.py` so the email client can use them. Token: `<user_id>.<HMAC of "digest:<user_id>">`.
- `GET` and `PUT /api/digest/subscription`: for the link in a digest, token only.
- `GET` and `PATCH /api/email-preferences`: session only. The session maps to a Seerr user through `get_user_by_plex_id`.
- `POST /unsubscribe?token=`: one-click, token only. `GET` on the same path serves the web page, which must never change anything because mail scanners open links.
- Headers: `List-Unsubscribe: <https://.../unsubscribe?token=...>` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click`. Only sent when `APP_BASE_URL` is https, which one-click requires.

### 6. Email

- Turn the content, preview line and "why you got this" parts of `base.html.j2` and `base.txt.j2` into blocks. `digest.html.j2` and `digest.txt.j2` override them. Reminder and deletion emails only gain a link to the email preferences.
- Subject: "Scruffy's digest: 3 leaving, 5 deleted", leaving out an empty section.
- Footer: why the reader gets it, the unsubscribe link, and that other emails are separate.

### 7. Tests

- Period: first digest, normal, after downtime, after a schedule change, after a run where every email failed.
- Leaving: both sides of the date limit, extended, overdue without a reminder yet.
- Deletion log: written once when a deletion is retried.
- Sending: opted-out and address-less users skipped, one failure does not stop the rest, nothing sent when empty.
- Tokens: tampered, another user's, a login PIN proof used as a token.
- `GET /unsubscribe` changes nothing; `POST` unsubscribes.
- Existing emails unchanged, compared with their current output.

## Frontend

- `JobType` gains `digest`; a third card on the Jobs page. Presets become per job, since hourly makes no sense for a digest.
- "Run now" confirmation says it emails every subscriber. "Send me a preview" sits next to it, shown once a schedule exists.
- `describeRun`: "3 leaving · 5 deleted · 12 emails sent", or "Nothing to send".
- `/settings`: a checkbox each for reminders, deletion notices and the digest, with a warning when reminders are off. Linked from the account menu on desktop and from the phone menu.
- `/unsubscribe`: confirm, done with "Subscribe again", and invalid link. Works signed out.
- Tests for `describeRun` and the presets.

Then README, CHANGELOG and version 0.10.0.

## Known limits

- **Several workers**: each API worker runs its own scheduler, so `API_WORKERS` above 1 sends every digest that many times. Clean-up already has this problem. Document it; fix it for all jobs if anyone needs several workers.
- **Server off at send time**: that digest is skipped. The next one still lists every deletion, but not what was leaving in between.
- **Changing `API_SECRET_KEY`** breaks unsubscribe links in emails already sent.
- **Mail provider limits**: a large user list may exceed a provider's hourly or daily cap. Those sends show as failed.

## Check before starting

Confirm that `GET /api/v1/user` returns emails with the production API key. One user report says Seerr 3.2.0 refuses API keys there. Scruffy's sign-in uses the same endpoint, so if people can sign in, only the email field needs checking.
