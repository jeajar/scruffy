/** Base URL for API requests. Use VITE_API_BASE (or VITE_API_URL) when frontend and API are on different origins. */
const API_BASE = (
  import.meta.env.VITE_API_BASE ??
  import.meta.env.VITE_API_URL ??
  ""
).replace(/\/$/, "");

function errorDetail(data: { detail?: unknown }): string | undefined {
  if (typeof data.detail === "string") return data.detail;
  // FastAPI validation errors: [{ msg, loc, ... }]
  if (Array.isArray(data.detail)) {
    return data.detail[0]?.msg?.replace(/^Value error, /, "");
  }
}

async function request<T>(
  path: string,
  errorMessage: string,
  { method, body }: { method?: string; body?: unknown } = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: "include",
    ...(body !== undefined && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
  if (response.status === 401) throw new Error("Unauthorized");
  if (response.status === 403) throw new Error("Forbidden");
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(errorDetail(data) || errorMessage);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export interface User {
  id: number;
  username: string;
  email: string;
  thumb: string | null;
}

export interface AuthStatusResponse {
  authenticated: boolean;
  user?: User;
  isAdmin?: boolean;
}

export interface PinResponse {
  pin_id: number;
  code: string;
  auth_url: string;
}

export interface CheckPinResponse {
  authenticated: boolean;
  error?: string;
}

export interface MediaItem {
  request: {
    id: number;
    type: "movie" | "tv";
    tmdb_id: number | null;
    requester: string | null;
    requested_at: string | null;
  };
  media: {
    id: number;
    title: string;
    poster: string | null;
    backdrop: string | null;
    seasons: number[] | null;
    size_on_disk: number | null;
    available_since: string | null;
    available: boolean;
    episodes_available: number;
    episodes_total: number;
  };
  /** Null while the request is still processing. */
  retention: {
    days_left: number;
    /** In its reminder window, or already due for deletion. */
    leaving_soon: boolean;
    extended: boolean;
    reminder_sent: boolean;
  } | null;
  mine: boolean;
}

export interface MediaListResponse {
  media: MediaItem[];
  count: number;
  failed_lookups: number;
  /** The server is preparing a newer list. */
  refreshing: boolean;
  overseerr_url: string | null;
  extension_days: number;
}

export const getAuthStatus = () =>
  request<AuthStatusResponse>("/auth/status", "Failed to check auth status");

export const createPin = () =>
  request<PinResponse>("/auth/pin", "Failed to create Plex PIN", {
    method: "POST",
  });

/** Check if a PIN has been claimed. The server sets the session cookie once it is. */
export const checkPin = (pinId: number) =>
  request<CheckPinResponse>(
    `/auth/check-pin?pin_id=${pinId}`,
    "Failed to check PIN",
    { method: "POST" }
  );

export const logout = () =>
  request<unknown>("/auth/logout", "Failed to logout", { method: "POST" });

export const requestExtend = (requestId: number) =>
  request<{ status: string; request_id: number }>(
    `/api/requests/${requestId}/extend`,
    "Failed to request extension",
    { method: "POST" }
  );

export const getMediaList = () =>
  request<MediaListResponse>("/api/media", "Failed to fetch media list");

// --- Admin Schedules ---

export type JobType = "check" | "process" | "digest";

export interface Schedule {
  id: number;
  job_type: JobType;
  cron_expression: string;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ScheduleCreate {
  job_type: JobType;
  cron_expression: string;
  enabled?: boolean;
}

export type ScheduleUpdate = Partial<ScheduleCreate>;

const SCHEDULES = "/api/admin/schedules";

export const getSchedules = () =>
  request<Schedule[]>(SCHEDULES, "Failed to fetch schedules");

export const createSchedule = (body: ScheduleCreate) =>
  request<Schedule>(SCHEDULES, "Failed to create schedule", {
    method: "POST",
    body,
  });

export const updateSchedule = (id: number, body: ScheduleUpdate) =>
  request<Schedule>(`${SCHEDULES}/${id}`, "Failed to update schedule", {
    method: "PATCH",
    body,
  });

export const deleteSchedule = (id: number) =>
  request<void>(`${SCHEDULES}/${id}`, "Failed to delete schedule", {
    method: "DELETE",
  });

export const runScheduleNow = (id: number) =>
  request<{ status: string; job_type: JobType }>(
    `${SCHEDULES}/${id}/run`,
    "Failed to run schedule",
    { method: "POST" }
  );

// --- Emails ---

/** Emails a person can turn off. */
export type EmailKind = "reminder" | "deletion" | "digest";

export type EmailPreferences = Record<EmailKind, boolean>;

export const getEmailPreferences = () =>
  request<EmailPreferences>(
    "/api/email-preferences",
    "Failed to load your preferences"
  );

export const updateEmailPreferences = (body: Partial<EmailPreferences>) =>
  request<EmailPreferences>(
    "/api/email-preferences",
    "Failed to save your preferences",
    { method: "PATCH", body }
  );

/** The token comes from a digest's unsubscribe link. */
const subscriptionPath = (token: string) =>
  `/api/digest/subscription?token=${encodeURIComponent(token)}`;

export const getDigestSubscription = (token: string) =>
  request<{ subscribed: boolean }>(
    subscriptionPath(token),
    "Failed to load your subscription"
  );

export const setDigestSubscription = (subscribed: boolean, token: string) =>
  request<{ subscribed: boolean }>(
    subscriptionPath(token),
    "Failed to change your subscription",
    { method: "PUT", body: { subscribed } }
  );

/** Emails the current digest to the signed-in admin only. */
export const previewDigest = () =>
  request<{ sent: boolean; email: string }>(
    "/api/admin/digest/preview",
    "Failed to send the preview",
    { method: "POST" }
  );

// --- Admin Job Runs ---

export interface JobRunSummaryReminder {
  email: string;
  title: string;
  days_left: number;
}

export interface JobRunSummaryDeletion {
  email: string;
  title: string;
}

export interface JobRunSummary {
  /** Items for which an email was actually sent this run (new format) */
  reminders_sent?: JobRunSummaryReminder[];
  /** Items below threshold but already reminded - no email this run (new format) */
  needs_attention?: JobRunSummaryReminder[];
  deletions?: JobRunSummaryDeletion[];
  failures?: (JobRunSummaryDeletion & { action: string; error: string })[];
  /** Legacy: combined reminders (before we distinguished sent vs attention) */
  reminders?: JobRunSummaryReminder[];
  items_checked?: number;
  needing_attention?: number;
  /** Digest only: how many titles it listed, and how many people got it. */
  leaving?: number;
  deleted?: number;
  sent?: number;
}

export interface JobRun {
  id: number;
  job_type: JobType;
  finished_at: string;
  success: boolean;
  error_message: string | null;
  summary?: JobRunSummary | null;
}

export interface PaginatedJobRunResponse {
  items: JobRun[];
  total: number;
  page: number;
  page_size: number | null;
}

/** A null page size means all runs; the API spells that as 0. */
export const getJobRuns = (
  page: number,
  pageSize: number | null,
  jobType?: JobType
) =>
  request<PaginatedJobRunResponse>(
    `/api/admin/jobs?page=${page}&page_size=${pageSize ?? 0}${jobType ? `&job_type=${jobType}` : ""}`,
    "Failed to fetch job runs"
  );

// --- Admin Settings ---

export interface ServiceConfig {
  url: string;
  api_key_set: boolean;
}

export interface ServicesConfig {
  overseerr: ServiceConfig;
  radarr: ServiceConfig;
  sonarr: ServiceConfig;
}

export type ServiceName = keyof ServicesConfig;

export interface EmailConfig {
  enabled: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string | null;
  smtp_password_set: boolean;
  smtp_from_email: string;
  smtp_ssl_tls: boolean;
  smtp_starttls: boolean;
}

export interface AdminSettings {
  retention_days: number;
  reminder_days: number;
  extension_days: number;
  app_base_url: string;
  services: ServicesConfig;
  notifications: {
    email: EmailConfig;
  };
}

export interface ServiceConfigUpdate {
  url?: string;
  api_key?: string;
}

export type ServicesUpdate = Partial<Record<ServiceName, ServiceConfigUpdate>>;

export interface EmailConfigUpdate {
  enabled?: boolean;
  smtp_host?: string;
  smtp_port?: number;
  smtp_username?: string;
  smtp_password?: string;
  smtp_from_email?: string;
  smtp_ssl_tls?: boolean;
  smtp_starttls?: boolean;
}

export interface AdminSettingsUpdate {
  retention_days?: number;
  reminder_days?: number;
  extension_days?: number;
  app_base_url?: string;
  services?: ServicesUpdate;
  notifications?: {
    email?: EmailConfigUpdate;
  };
}

const SETTINGS = "/api/admin/settings";

export const getAdminSettings = () =>
  request<AdminSettings>(SETTINGS, "Failed to fetch settings");

export const updateAdminSettings = (body: AdminSettingsUpdate) =>
  request<AdminSettings>(SETTINGS, "Failed to update settings", {
    method: "PATCH",
    body,
  });

export const testServiceConnection = (service: ServiceName) =>
  request<{ service: string; status: string; message: string }>(
    `${SETTINGS}/services/test/${service}`,
    "Failed to test connection",
    { method: "POST" }
  );
