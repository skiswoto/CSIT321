import { Link } from "react-router";
import { useWorkspace } from "../context/useWorkspace";
import { Icon } from "../components/Icon";
import {
  EmptyState,
  JobBadge,
  LoadingState,
  PageHeading,
} from "../components/Ui";
import { appName, elapsed, saveJson, shortDate } from "../lib/format";
import { isDemo } from "../api";

export function ReportsPage() {
  const { reports, loading } = useWorkspace();
  const rows = Object.values(reports).sort(
    (a, b) => Date.parse(b.created_at) - Date.parse(a.created_at),
  );
  return (
    <>
      <PageHeading
        eyebrow="YOUR ASSESSMENT LIBRARY"
        title="Security reports"
        description="Evidence, recommended fixes and an honest view of what was assessed."
      />
      {loading ? (
        <LoadingState />
      ) : !rows.length ? (
        <section className="panel">
          <EmptyState
            icon="file"
            title="Your reports will appear here"
            description="Complete an assessment to review and export its report."
          >
            <Link className="button primary" to="/new">
              New assessment
            </Link>
          </EmptyState>
        </section>
      ) : (
        <div className="report-library">
          {rows.map((r) => (
            <article className="panel report-library-card" key={r.job_id}>
              <div className="report-card-top">
                <span className="report-file-icon">
                  <Icon name="file" size={28} />
                </span>
                <JobBadge status={r.status} />
              </div>
              <p className="eyebrow">
                {isDemo ? "DEMONSTRATION REPORT" : "SECURITY ASSESSMENT"}
              </p>
              <h2>{appName(r.apk.package ?? "Unreadable application")}</h2>
              <p className="report-card-id">{r.job_id}</p>
              <div className="report-card-metrics">
                <div>
                  <strong>{r.summary.by_status.DETECTED}</strong>
                  <span>Detected findings</span>
                </div>
                <div>
                  <strong>{elapsed(r)}</strong>
                  <span>Assessment duration</span>
                </div>
              </div>
              <div className="report-card-date">
                <Icon name="clock" size={15} />
                {shortDate(r.created_at)}
              </div>
              <div className="report-card-actions">
                <Link className="button primary" to={`/jobs/${r.job_id}`}>
                  Open report
                </Link>
                <button
                  className="button secondary"
                  onClick={() => saveJson(r)}
                  aria-label={`Export ${r.job_id} as JSON`}
                >
                  <Icon name="download" size={16} />
                  JSON
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      <div className="export-note">
        <Icon name="info" size={19} />
        <div>
          <strong>Share the full picture.</strong>
          <p>
            Open a report to print or save it as PDF. Exports include the
            evidence, analysis coverage and limitations alongside the findings.
          </p>
        </div>
      </div>
    </>
  );
}
