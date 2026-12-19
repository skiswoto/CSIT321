import { ApiError } from "./errors";
import type { CreateJobRequest, Job, JobSummary, Report } from "./types";

export { ApiError } from "./errors";
export const isDemo = false;
export const DEMO_JOB_IDS: string[] = [];
export const MAX_UPLOAD_MB = 100;

import { request } from "./http";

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
  if (input.runtime_options) form.append("runtime_options", JSON.stringify(input.runtime_options));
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
