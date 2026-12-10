import { isDemo } from "./index";
import { jsonBody, request } from "./http";
import { ApiError } from "./errors";

export type Role = "guest" | "registered" | "admin";
export interface Account {
  id: string;
  email: string;
  name: string;
  role: "registered" | "admin";
  disabled: boolean | number;
  created_at: string;
}
export interface Session {
  role: Role;
  user: Account | null;
  workspace_key: string;
  csrf_token: string;
  permissions: {
    source_upload: boolean;
    delete_jobs: boolean;
    rerun_jobs: boolean;
    admin: boolean;
    analysis: "static" | "full";
  };
  usage: {
    used: number;
    limit: number | null;
    remaining: number | null;
    resets_at: string;
  };
  retention_days: number;
  registered_retention_days: number;
  runtime_available: boolean;
  agent_available: boolean;
}
const demo: Session = {
  role: "guest",
  user: null,
  workspace_key: "demo-guest",
  csrf_token: "",
  permissions: {
    source_upload: false,
    delete_jobs: false,
    rerun_jobs: false,
    admin: false,
    analysis: "static",
  },
  usage: { used: 0, limit: 3, remaining: 3, resets_at: "" },
  retention_days: 1,
  registered_retention_days: 30,
  runtime_available: false,
  agent_available: false,
};
let pendingSession: Promise<Session> | null = null;
export function getSession(): Promise<Session> {
  if (isDemo) return Promise.resolve(demo);
  // React StrictMode and tab-focus events can request the session together.
  // Share bootstrap requests so two guest cookies cannot race each other.
  pendingSession ??= loadSession().finally(() => {
    pendingSession = null;
  });
  return pendingSession;
}
async function loadSession(): Promise<Session> {
  if (isDemo) return demo;
  try {
    return await request<Session>("/api/auth/session");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401)
      return await request<Session>("/api/auth/session");
    throw error;
  }
}
export async function signIn(email: string, password: string) {
  return request<Session>("/api/auth/login", {
    method: "POST",
    ...jsonBody({ email, password }),
  });
}
export async function signUp(name: string, email: string, password: string) {
  return request<Session>("/api/auth/register", {
    method: "POST",
    ...jsonBody({ name, email, password }),
  });
}
export async function signOut() {
  return request<Session>("/api/auth/logout", { method: "POST" });
}
export const rerunJob = (id: string) =>
  request<{ job_id: string }>(`/api/jobs/${encodeURIComponent(id)}/rerun`, {
    method: "POST",
  });
export interface AuditEvent {
  id: number;
  created_at: string;
  actor: string;
  action: string;
  target: string;
  detail: string;
}
export interface Retention {
  guest_hours: number;
  registered_days: number;
  admin_days: number;
  audit_days: number;
  cleanup_interval_minutes: number;
}
export const listUsers = () => request<Account[]>("/api/admin/users");
export const listAudit = (offset = 0) =>
  request<AuditEvent[]>(`/api/admin/audit?offset=${offset}&limit=100`);
export const getRetention = () => request<Retention>("/api/admin/retention");
export const applyRetention = () =>
  request<{ deleted: number }>("/api/admin/retention/apply", {
    method: "POST",
  });
export const setUserDisabled = (id: string, disabled: boolean) =>
  request<Account>(`/api/admin/users/${encodeURIComponent(id)}`, {
    method: "PATCH",
    ...jsonBody({ disabled }),
  });
