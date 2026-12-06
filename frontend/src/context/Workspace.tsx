import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { deleteJob, getReport, listJobs, restoreJob } from "../api";
import type { JobSummary, Report } from "../api/types";
import { WorkspaceContext } from "./useWorkspace";

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [reports, setReports] = useState<Record<string, Report>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedApk, selectApk] = useState<File | null>(null);
  const refreshVersion = useRef(0);
  const refresh = useCallback(async () => {
    const version = ++refreshVersion.current;
    try {
      const rows = await listJobs();
      const results = await Promise.allSettled(
        rows
          .filter((j) => !["PENDING", "RUNNING"].includes(j.status))
          .map((j) => getReport(j.job_id)),
      );
      const next: Record<string, Report> = {};
      for (const result of results)
        if (result.status === "fulfilled")
          next[result.value.job_id] = result.value;
      if (version === refreshVersion.current) {
        setJobs(rows);
        setReports(next);
        setError("");
      }
    } catch (e) {
      if (version === refreshVersion.current)
        setError(
          e instanceof Error ? e.message : "Could not load the workspace.",
        );
    } finally {
      if (version === refreshVersion.current) setLoading(false);
    }
  }, []);
  const deleteAssessment = useCallback(async (jobId: string) => {
    await deleteJob(jobId);
    // Invalidate a refresh that began before the deletion completed, so an old
    // response cannot put the row or its findings back into the workspace.
    refreshVersion.current += 1;
    setJobs((previous) => previous.filter((job) => job.job_id !== jobId));
    setReports((previous) => {
      const next = { ...previous };
      delete next[jobId];
      return next;
    });
  }, []);
  const restoreAssessment = useCallback(
    async (jobId: string) => {
      if (!restoreJob)
        throw new Error(
          "Restoring an assessment is not available for this service.",
        );
      await restoreJob(jobId);
      await refresh();
    },
    [refresh],
  );
  useEffect(() => {
    void Promise.resolve().then(refresh);
  }, [refresh]);
  const hasActiveJobs = jobs.some(
    (job) => job.status === "PENDING" || job.status === "RUNNING",
  );
  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => {
      void refresh();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, refresh]);
  const value = useMemo(
    () => ({
      jobs,
      reports,
      loading,
      error,
      refresh,
      deleteAssessment,
      restoreAssessment,
      selectedApk,
      selectApk,
    }),
    [
      jobs,
      reports,
      loading,
      error,
      refresh,
      deleteAssessment,
      restoreAssessment,
      selectedApk,
    ],
  );
  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}
