import { useState } from "react";
import { useSearchParams, Link } from "react-router";
import { isDemo } from "../api";
import type { JobSummary } from "../api/types";
import { useWorkspace } from "../context/useWorkspace";
import { AssessmentTable } from "../components/AssessmentTable";
import { Icon } from "../components/Icon";
import { DeleteAssessmentDialog } from "../components/DeleteAssessmentDialog";
import { EmptyState, LoadingState, PageHeading } from "../components/Ui";
import { jobName, recentJobs } from "../lib/format";

export function AssessmentsPage() {
  const {
    jobs,
    reports,
    loading,
    error,
    refresh,
    deleteAssessment,
    restoreAssessment,
  } = useWorkspace();
  const [pendingDelete, setPendingDelete] = useState<JobSummary | null>(null);
  const [deleted, setDeleted] = useState<JobSummary[]>([]);
  const [restoring, setRestoring] = useState<string | null>(null);
  const [restoreError, setRestoreError] = useState("");
  async function confirmDelete(job: JobSummary) {
    await deleteAssessment(job.job_id);
    setDeleted((previous) => [...previous, job]);
    setPendingDelete(null);
  }
  async function undo(job: JobSummary) {
    setRestoring(job.job_id);
    setRestoreError("");
    try {
      await restoreAssessment(job.job_id);
      setDeleted((previous) =>
        previous.filter((item) => item.job_id !== job.job_id),
      );
    } catch (reason) {
      setRestoreError(
        reason instanceof Error
          ? reason.message
          : "The assessment could not be restored.",
      );
    } finally {
      setRestoring(null);
    }
  }
  const [params, setParams] = useSearchParams();
  const query = params.get("q") ?? "";
  const status = params.get("status") ?? "all";
  const update = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    next.set(key, value);
    setParams(next, { replace: true });
  };
  const shown = recentJobs(jobs, reports).filter(
    (j) =>
      (status === "all" || j.status === status) &&
      `${jobName(j)} ${j.app_name} ${j.job_id}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <>
      <PageHeading
        eyebrow="YOUR APPLICATIONS"
        title="Assessments"
        description="Follow every application from submission to its security report."
        action={
          <Link className="button primary" to="/new">
            <Icon name="plus" size={18} />
            New assessment
          </Link>
        }
      />
      {deleted.map((job) => (
        <div className="deletion-notice" key={job.job_id}>
          <Icon name="check" size={18} />
          <p role="status">
            <strong>{jobName(job)}</strong> was deleted from the workspace.
          </p>
          {isDemo && (
            <button
              className="text-link"
              type="button"
              disabled={restoring !== null}
              onClick={() => void undo(job)}
            >
              {restoring === job.job_id ? "Restoring…" : "Undo"}
            </button>
          )}
          <button
            className="icon-button"
            type="button"
            disabled={restoring === job.job_id}
            aria-label={`Dismiss deletion notice for ${jobName(job)}`}
            onClick={() =>
              setDeleted((previous) =>
                previous.filter((item) => item.job_id !== job.job_id),
              )
            }
          >
            <Icon name="close" size={17} />
          </button>
        </div>
      ))}
      {restoreError && (
        <p className="inline-error" role="alert">
          {restoreError}
        </p>
      )}
      <section className="panel">
        <div className="collection-toolbar">
          <div className="table-search">
            <Icon name="search" size={18} />
            <input
              value={query}
              onChange={(e) => update("q", e.target.value)}
              placeholder="Search applications or assessment IDs"
              aria-label="Search applications"
            />
          </div>
          <div className="toolbar-right">
            <label className="filter-label">
              <Icon name="filter" size={16} />
              <span className="sr-only">Filter by status</span>
              <select
                aria-label="Filter by status"
                value={status}
                onChange={(e) => update("status", e.target.value)}
              >
                <option value="all">All statuses</option>
                <option value="SUCCESS">Completed</option>
                <option value="PARTIAL">Partial</option>
                <option value="FAILED">Failed</option>
                <option value="RUNNING">Running</option>
                <option value="PENDING">Queued</option>
              </select>
            </label>
            <button
              className="icon-button"
              onClick={() => void refresh()}
              aria-label="Refresh assessments"
            >
              <Icon name="refresh" size={18} />
            </button>
          </div>
        </div>
        {error && (
          <p className="inline-error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <LoadingState />
        ) : shown.length ? (
          <AssessmentTable
            jobs={shown}
            reports={reports}
            onDelete={setPendingDelete}
          />
        ) : (
          <EmptyState
            icon="search"
            title="No assessments found"
            description="Try another search or upload an application to get started."
          />
        )}
        <div className="table-footer">
          Showing {shown.length} of {jobs.length} assessments
          <span>Results include their analysis coverage and limitations.</span>
        </div>
      </section>
      {pendingDelete && (
        <DeleteAssessmentDialog
          key={pendingDelete.job_id}
          job={pendingDelete}
          onDelete={confirmDelete}
          onClose={() => setPendingDelete(null)}
        />
      )}
    </>
  );
}
