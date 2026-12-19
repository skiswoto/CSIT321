import * as demo from "./mockApi";
import * as real from "./realApi";

const api = import.meta.env.VITE_API_MODE === "real" ? real : demo;
export { ApiError } from "./errors";
export const {
  createJob,
  getJob,
  getReport,
  listJobs,
  deleteJob,
  isDemo,
  DEMO_JOB_IDS,
  MAX_UPLOAD_MB,
} = api;
// Only the browser-local demo currently supports restoring a deleted job.
export const restoreJob = api.isDemo ? demo.restoreJob : undefined;
