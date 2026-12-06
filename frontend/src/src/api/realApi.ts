import { ApiError } from "./errors";
import type { CreateJobRequest, Job, JobSummary, Report } from "./types";

export { ApiError } from "./errors";
export const isDemo = false;
export const DEMO_JOB_IDS: string[] = [];
export const MAX_UPLOAD_MB = 100;
const base = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

async function request<T>(
  path: string,
  options?: RequestInit,
  allowEmpty = false,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      credentials: "include",
      ...options,
    });
  } catch {
    throw new ApiError(
      "The assessment service could not be reached. Please try again.",
    );
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body ? body.detail : null;
    const reason =
      typeof detail === "string"
        ? detail
        : `The service returned an error (${response.status}).`;
    throw new ApiError(reason);
  }
  if (allowEmpty && response.status === 204) return undefined as T;
  if (body === null)
    throw new ApiError("The service returned an unreadable response.");
  return body as T;
}

export async function createJob(
  input: CreateJobRequest,
): Promise<{ job_id: string }> {
  if (!input.authorised)
    throw new ApiError(
      "Confirm that you own this app or are authorised to test it.",
    );
  const form = new FormData();
  form.append("apk", input.apk);
  if (input.source) form.append("source", input.source);
  form.append("authorised", "true");
  return request("/api/jobs", { method: "POST", body: form });
}
export const getJob = (id: string) =>
  request<Job>(`/api/jobs/${encodeURIComponent(id)}`);
export const getReport = (id: string) =>
  request<Report>(`/api/jobs/${encodeURIComponent(id)}/report`);
export const listJobs = () => request<JobSummary[]>("/api/jobs");

// Requires the backend to implement this additional endpoint. A failed request
// must leave the assessment visible; never simulate a real-service deletion.
export const deleteJob = (id: string) =>
  request<void>(
    `/api/jobs/${encodeURIComponent(id)}`,
    { method: "DELETE" },
    true,
  );
