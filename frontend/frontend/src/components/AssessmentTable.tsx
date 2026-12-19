import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { isDemo } from "../api";
import { rerunJob } from "../api/accounts";
import { useAuth } from "../context/useAuth";
import { useWorkspace } from "../context/useWorkspace";
import type { JobSummary, Report } from "../api/types";
import { elapsed, jobName, saveJson, shortDate } from "../lib/format";
import { Icon } from "./Icon";
import { JobBadge } from "./Ui";

export function AssessmentTable({
  jobs,
  reports,
  onDelete,
}: {
  jobs: JobSummary[];
  reports: Record<string, Report>;
  onDelete?: (job: JobSummary) => void;
}) {
  const { session, refreshSession } = useAuth();
  const { refresh } = useWorkspace();
  const navigate = useNavigate();
  const [rerunning, setRerunning] = useState<string | null>(null);
  const [error, setError] = useState("");
  async function rerun(job: JobSummary) {
    if (rerunning) return;
    setRerunning(job.job_id);
    setError("");
    try {
      const result = await rerunJob(job.job_id);
      await Promise.all([refresh(), refreshSession()]);
      navigate(`/jobs/${result.job_id}`);
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not re-run the assessment.",
      );
    } finally {
      setRerunning(null);
    }
  }
  return (
    <div className="table-scroll">
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <table className="assessment-table">
        <thead>
          <tr>
            <th>APPLICATION</th>
            <th>STATUS</th>
            <th>FINDINGS</th>
            <th>ASSESSED</th>
            <th>
              <span className="sr-only">Assessment actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((job, index) => {
            const report = reports[job.job_id];
            const high = report
              ? report.summary.by_severity.CRITICAL +
                report.summary.by_severity.HIGH
              : 0;
            const medium = report?.summary.by_severity.MEDIUM ?? 0;
            return (
              <tr key={job.job_id}>
                <td>
                  <Link className="application-cell" to={`/jobs/${job.job_id}`}>
                    <span className={`app-tile tile-${index % 3}`}>
                      <Icon name="android" size={23} />
                    </span>
                    <span>
                      <strong>{jobName(job)}</strong>
                      <small>
                        {job.app_name.includes(".apk")
                          ? job.app_name
                          : (report?.apk.package ?? job.job_id)}
                      </small>
                      {job.owner_label && (
                        <small>Owner: {job.owner_label}</small>
                      )}
                    </span>
                  </Link>
                </td>
                <td>
                  <JobBadge status={job.status} />
                </td>
                <td>
                  <div className="finding-counts">
                    {!report ? (
                      <span className="muted">In progress</span>
                    ) : job.status === "FAILED" ? (
                      <span className="muted">Not assessed</span>
                    ) : (
                      <>
                        <span
                          className="count-high"
                          title="High and critical findings"
                        >
                          {high} high
                        </span>
                        <span className="count-medium" title="Medium findings">
                          {medium} medium
                        </span>
                      </>
                    )}
                  </div>
                </td>
                <td>
                  <span className="table-date">
                    {shortDate(report?.created_at)}
                  </span>
                  <small className="table-duration">
                    {report ? `${elapsed(report)} total` : "Assessment running"}
                  </small>
                </td>
                <td>
                  <div className="row-actions">
                    <Link className="text-link" to={`/jobs/${job.job_id}`}>
                      View
                    </Link>
                    {!isDemo &&
                      session.permissions.rerun_jobs &&
                      !["PENDING", "RUNNING"].includes(job.status) && (
                        <button
                          className="text-link"
                          type="button"
                          disabled={rerunning !== null}
                          onClick={() => void rerun(job)}
                        >
                          {rerunning === job.job_id ? "Starting…" : "Re-run"}
                        </button>
                      )}
                    {report && (
                      <button
                        className="icon-button subtle"
                        onClick={() => saveJson(report)}
                        title="Export report JSON"
                        aria-label={`Export ${jobName(job)} report`}
                      >
                        <Icon name="download" size={17} />
                      </button>
                    )}
                    {onDelete && session.permissions.delete_jobs && (
                      <button
                        type="button"
                        className="icon-button delete-action"
                        onClick={() => onDelete(job)}
                        title="Delete assessment"
                        aria-label={`Delete ${jobName(job)} assessment`}
                      >
                        <Icon name="trash" size={17} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
