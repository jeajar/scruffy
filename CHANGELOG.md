# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.10.3] - 2026-12-31

### Fixed
- Emails show their formatting and images in Gmail again. Since 0.9.1, Gmail showed the plain-text version.

## [0.10.2] - 2026-12-30

### Fixed
- Missing specials no longer keep a request in "Processing" forever. When regular seasons were requested too, only their episodes decide when the retention period starts. Requests that were stuck this way may be due right away: people who get reminders are reminded first, but anyone who does not has theirs deleted at the next clean-up.

## [0.10.1] - 2026-12-30

### Changed
- `GET /api/media` returns `leaving_soon` for each request.
- A clean-up, check or digest reads the retention settings once, so changing them during a run no longer applies to part of it.

### Fixed
- When Seerr cannot be reached, admin pages and extensions say so. They used to answer "Admin access required" and "Request not found".
- Creating the same schedule twice at the same moment no longer causes a server error.

## [0.10.0] - 2026-12-30

### Added
- A digest: an optional periodic email listing what is leaving the library before the next digest and what was deleted since the last one. Everyone in Seerr with an email address gets it once an admin sets its schedule on the Jobs page (weekly, monthly, or a cron expression). Nothing is sent until then. It needs a Seerr API key that can read user emails, which the main one can.
- "Send me a preview" on the Jobs page emails the current digest to you only.
- Digests have an unsubscribe link that works without signing in, and one-click unsubscribe in mail apps when `APP_BASE_URL` uses HTTPS. This does not change other emails.
- An "Email preferences" page, in the account menu, to turn reminders, deletion notices and the digest on or off separately. Reminders and deletion notices link to it. Without reminders, a request is deleted when its retention period ends, without warning, but never before a date already announced.
- Deletions are kept in the database with their date. Digests do not list deletions from before this version.

### Changed
- A scheduled job that is up to an hour late, for example on a busy server, now runs instead of being skipped.

## [0.9.1] - 2026-12-30

### Added
- Reminder emails show the deletion date, how many days an extension adds, and why the user is getting the email.
- Deletion emails link to the media in Seerr to request it again.
- Emails have a plain-text version and an inbox preview line.
- A second reminder is sent when a request was extended after its first one. The media is then kept for a full reminder window after that second email, so a request extended before upgrading may be kept a few days longer.

### Changed
- Emails and the README use the icon without its dark tile.
- Emails match the look of the web UI. Subjects name the title, seasons and deletion date.
- The extension button is left out of reminders for requests that are already extended.

### Fixed
- Reminder and deletion emails name the seasons concerned.
- Emails no longer show a broken image when there is no poster, or "1 days".

## [0.9.0] - 2026-12-30

### Security
- A Plex sign-in now only works in the browser that started it. Before, anyone who guessed the number of a sign-in in progress could get that user's session. Open Scruffy at the address set in `APP_BASE_URL`: on phones, a sign-in started at another address no longer completes.
- The session token is no longer included in the `/auth/check-pin` response, where scripts could read it.
- Titles are escaped in emails.

### Added
- Schedule presets (hourly, every 6 hours, daily, weekly), with "Custom" for a cron expression.
- Requests, Jobs and Settings links in the top bar for admins.
- "Run now" shows when the job is running and then its result. Running the clean-up asks for confirmation first.
- `GET /api/admin/jobs` accepts `job_type` to list the runs of one job.

### Changed
- Schedules moved to the Jobs page: one card per job with its schedule and last result, and the run history below. Old Schedules links redirect there.
- The jobs are now called "Check (dry run)" and "Clean up". The API still uses `check` and `process`.
- Settings has tabs, or a dropdown on phones, and opens on Services. Fields stack on narrow screens.
- New mustache icon in the app, browser tab, emails and README, replacing the cartoon image and the mop. The mop loading animation on `/auth/login` is gone too. Emails load it from this repository.
- Admin pages show placeholders while loading, and a message when settings cannot be loaded instead of loading forever.

### Fixed
- Cron expressions that the scheduler cannot run are rejected. They used to be saved and never run.
- Job run times are shown in the browser's time zone instead of being off by its UTC offset.

## [0.8.1] - 2026-12-30

### Security
- **Action required:** the server no longer starts unless `API_SECRET_KEY` is set to a private value. It used to fall back to a default published in this repository, which let anyone forge a login on instances that had not set it. Generate one with `openssl rand -hex 32`. If you were using the default, everyone will have to sign in again.
- Upgraded all frontend dependencies, fixing 26 known vulnerabilities (3 critical, 11 high).
- The Docker image builds the frontend with Node 24, replacing Node 20, which no longer gets security fixes.

### Changed
- Frontend moved to React 19, Vite 8, Tailwind CSS 4, TypeScript 6 and ESLint 10. Tailwind CSS 4 needs Safari 16.4, Chrome 111 or Firefox 128, or newer.

## [0.8.0] - 2026-12-30

### Added
- Approved requests that are not fully available yet are now listed as "Processing", with episode progress for shows.
- Search, filters (type, leaving soon, extended, processing, my requests), sorting and pages on the request list. They are kept in the URL.
- Requester names, and disk space used in total and by requests leaving soon.
- A warning when some requests could not be checked, instead of silently leaving them out.

### Changed
- The request list uses expandable cards that fit on phones, replacing the table. Season numbers are badges.
- The page appears at once with placeholders, replacing the full-screen loading animation.
- The last known list is served immediately and refreshed in the background, and images are smaller and loaded as needed.
- Requests that are not approved in Seerr are ignored everywhere. They no longer trigger reminders or deletion, so media whose only request is pending, declined or failed is no longer cleaned up.

### Fixed
- Seerr's "completed", "failed", "blocklisted" and "deleted" statuses are now recognised.
- Requesters' email addresses are no longer sent to every signed-in user.

## [0.7.2] - 2026-12-30

### Fixed
- Failed saves on the Notifications settings page now show an error.
- Validation errors on the settings pages now show the reason.
- Cancelling a Plex sign-in is no longer overridden by a late response.
- The extension dialog can no longer be dismissed while its request is running.

### Changed
- Refactored the admin frontend: one API client and one admin guard, shared components instead of copies, and lint warnings now fail CI.

## [0.7.1] - 2026-12-30

### Fixed
- Expiring a request no longer removes the other requests for the same show. Scruffy deleted the show's media record in Seerr, which deletes every request attached to it, so the remaining seasons were never cleaned up. Only the expired request is deleted now. Seerr marks the deleted media as removed in its daily availability sync, so requesting it again can take up to a day.
- A series is removed from Sonarr only when no episode files are left. Previously, unmonitored seasons could be left on disk with no series.

## [0.7.0] - 2026-12-29

### Changed
- With email enabled, media is deleted only after a full reminder window has passed since its reminder was sent, however overdue it already is. A reminder that fails to send now postpones deletion. A reminder counts only for the current retention period, so re-downloaded media gets a new one. Reminders recorded by earlier versions are ignored: media already in its reminder window is emailed once more and gets a new window. With email disabled, deletion stays on schedule and no reminder is recorded.
- A check or process run with any failed action or media lookup is recorded as failed, with the failures listed in its summary. The CLI and sync task endpoints report it as failed.
- Process runs started within one server no longer overlap.
- The settings API rejects `reminder_days` that is not less than `retention_days`, and applies each update as a whole.

### Fixed
- A deletion that fails part-way (media manager or Seerr) is now recorded and finished by a later process run.
- Media or requests that are already gone no longer make a deletion fail.
- The media list cache is cleared after a process run.
- The database is opened and migrated once per process instead of on every read.

## [0.6.3] - 2026-08-09

### Fixed
- Corrected the "Seer" rename from 0.6.2 to "Seerr" (the actual name of Overseerr's successor). `SEER_URL`/`SEER_API_KEY` environment variables are now `SEERR_URL`/`SEERR_API_KEY`; existing `services.seer_*` admin settings are migrated to `services.seerr_*` on upgrade.
- Console and file logs now include the fields passed via `extra=` on log calls (e.g. the underlying error on a failed request), instead of silently dropping them. Previously only the optional Loki handler surfaced this context, so failures were hard to diagnose without it enabled.

## [0.6.2] - 2026-08-08

### Changed
- Renamed the Overseerr integration to Seer (Overseerr's successor project) throughout the codebase, config, and docs. `OVERSEERR_URL`/`OVERSEERR_API_KEY` environment variables are now `SEER_URL`/`SEER_API_KEY`.
- Moved the extension/reminder DB stores out of `interface_adapters/gateways` into `frameworks_and_drivers/database` to match their role as SQLModel-backed stores rather than external-service gateways.
- `EmailNotificationService` now depends on an `IEmailClient` interface instead of the concrete FastMail-based client.

### Fixed
- Added a database migration so existing `services.overseerr_*` admin settings are renamed to `services.seer_*` on upgrade, instead of silently falling back to defaults.

## [0.6.1] - 2026-02-26

### Fixed
- Fixed and issue with an empty array when loading the jobs page and returning i.map is not a function.

## [0.6.0] - 2026-02-26

### Added
- Pagination for Jobs endpoint. We'll likely hit a limit with sqlite in the future, in the meantime, delay this issue with pagination...
- This changelog.

### Changed
- Settings config dict ignores extra keys
