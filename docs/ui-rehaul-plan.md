# UI rehaul plan

Branch: `ui-rehaul`. Two PRs: 0.8.0 (backend and request list), then 0.9.0 (admin and navigation).
Terms are defined in [GLOSSARY.md](../GLOSSARY.md).

## Decisions

| Topic | Decision |
|---|---|
| Visibility | Everyone sees every request, with the requester's name. Emails are no longer sent to the browser. |
| Requests shown | Approved only: available, or Processing. |
| Processing | Any approved request not fully available, including seasons with missing episodes. |
| Paging | Server returns the full list; the browser filters, sorts and pages. 25 per page, options 50 and 100. |
| Card | Collapsed summary, expands in place, one open at a time. No legend or three-dot menu. |
| Extending | Any user, any request, once, through the confirmation dialog. Disabled when extended or Processing. |
| Look | Seerr's layout and components in Scruffy's colours, with faded backdrop art. |
| Default view | Everyone's requests, soonest deletion first, Processing last. |

Out of scope: download progress, delete now, keep forever, undoing an extension, 4K requests.

## PR 1: request list (0.8.0)

### 1. Read Seerr statuses correctly

- Add `FAILED` and `COMPLETED` to `RequestStatus`; add `BLOCKLISTED` and `DELETED` to `MediaStatus`.
  Today `COMPLETED` and `FAILED` are read as pending approval, and `DELETED` as unknown.
- "Approved" means `APPROVED` or `COMPLETED`. Put this rule on the `MediaRequest` entity.
- Accept a missing `externalServiceId`. Read `createdAt`, the requester's Plex ID and display name.
- Seerr falls back to the email address as display name. In that case show only the part before the `@`.

This step comes first: filtering on approval before `COMPLETED` is understood would stop all clean-up.

### 2. Include Processing requests

- Give `CheckMediaRequestsUseCase` a listing method that returns tracked requests, Processing requests and
  lookup failures from one pass. `execute_with_retention` keeps returning available media only, so
  Processing requests can never reach the process job.
- Processing: approved, media not `DELETED` or `BLOCKLISTED`, and not fully available in Radarr/Sonarr.
- Count episodes present and total in `SonarrGateway`. It currently stops at the first incomplete season.
- Requests not in Radarr/Sonarr yet get their title and poster from Seerr, through a new method on
  `RequestRepositoryInterface`.
- Read backdrops from the `fanart` image Radarr/Sonarr already return, so no extra lookup is needed.
- Request small TMDB poster and backdrop sizes instead of originals. Other image hosts are left as is.

### 3. Fast API response

- `/api/media` returns the last list immediately. If it is older than 60 seconds, one background refresh starts.
- An extension or process run discards the list. A refresh already running at that moment must not save its result.
- Response changes: `retention` is null for Processing; add `mine`, requester name, requested date, episode
  counts, backdrop and the number of failed lookups. Remove `user_email`. `mine` is worked out per user,
  outside the shared list.
- `/check/sync` keeps its current format.

### 4. Request list page

- Card, collapsed: poster, title, season badges ("Specials" for season 0), requester, "Extended" badge, and one
  retention badge: green "N days left", yellow in the reminder window, red "Due for deletion", or "Processing".
- Card, expanded: deletion date, available since, requested date, size, reminder and extension status, episode
  count if Processing, "Open in Seerr" and "Extend" buttons.
- The card header is a real button with `aria-expanded`, usable by keyboard.
- Filters: search, type, show (All, Leaving soon, Extended, Processing), "My requests", sort by days left, title,
  size or recently requested. All combine, and changing one returns to page 1.
- Filters, sort and page live in the URL. Page size stays in local storage. The email link's `?extend=` still works.
- On phones, search stays visible and the rest sits behind a "Filters" button.
- Totals: disk space for all requests and for Leaving soon.
- Lookup failure banner: "Unable to check 3 requests. Some information may be missing."
- Separate messages for "no requests", "no matches" (with a clear button) and a failed load (with retry).
- Images are lazy-loaded.

### 5. Loading

- Delete `LoadingScreen` and its CSS. The page frame renders at once with skeleton cards, including during the
  sign-in check. Admin pages get a plain skeleton until PR 2.

### PR 1 is done when

- Nothing scrolls sideways at 320, 375 and 768 px.
- Tests cover: status parsing; Processing requests never reminded or deleted; unapproved requests ignored;
  requests without an external ID; partial seasons; no emails in the response; stale list returned while refreshing;
  a refresh overtaken by an extension.
- Filter, sort and page logic is a pure function with one small check. The frontend has no test runner, so use
  Node's built-in one instead of adding a dependency.
- `scripts/lint.sh`, `pytest` and `frontend/scripts/lint.sh` pass.

## PR 2: admin and navigation (0.9.0)

1. **Jobs page:** merge Schedules into it. One card per job with schedule, last result, "Run now" and "Edit"; run
   history below as expandable cards. The old Schedules URLs redirect here.
2. **Job names:** "Check (dry run)" and "Clean up". Stored values stay `check` and `process`.
3. **Schedule editor:** presets for hourly, every 6 hours, daily and weekly, plus "Custom" for cron. An existing
   expression that matches no preset opens as Custom.
4. **Settings:** Seerr-style tabs for Services, Notifications and Retention, shown as a dropdown on phones. Fields
   stack on narrow screens. Services is the default tab.
5. **Navigation:** visible Requests, Jobs and Settings links for admins on desktop; the existing menu on mobile.
6. **Clean-up:** skeletons replace spinners and "Loading..." text; remove `table.tsx` if nothing uses it.

Done when the same width checks and lint/test commands pass on every admin page.

## Unapproved requests

The process job ignores unapproved requests too, so the list always matches what gets deleted. Previously a
declined or pending request could trigger reminders and deletion, bypassing an extension on someone else's
approved request for the same media. Consequence: media whose only request is pending, declined or failed is no
longer cleaned up.
