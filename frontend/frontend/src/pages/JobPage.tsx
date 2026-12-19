import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { ApiError, getJob, getReport, isDemo } from "../api";
import type { Job, Report } from "../api/types";
import { useWorkspace } from "../context/useWorkspace";
import { Icon } from "../components/Icon";
import {
  EmptyState,
  JobBadge,
  LoadingState,
  PageHeading,
} from "../components/Ui";
import { StageList } from "../components/StageList";
import { STAGE_LABELS } from "../components/labels";
import { ReportView } from "../components/report/ReportView";
import { jobName } from "../lib/format";
import { stopRuntime } from "../api/runtime";
import { useAuth } from "../context/useAuth";

export function JobPage() {
  const { jobId = "" } = useParams();
  return <JobView key={jobId} jobId={jobId} />;
}
function JobView({ jobId }: { jobId: string }) {
  const [job, setJob] = useState<Job | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const { jobs, refresh } = useWorkspace();
  const { session } = useAuth();
  const [stopMessage, setStopMessage] = useState("");
  const [stopping, setStopping] = useState(false);
  async function stop() {
    setStopping(true);
    try {
      setStopMessage((await stopRuntime(jobId)).message);
    } catch (e) {
      setStopMessage(
        e instanceof Error ? e.message : "Could not stop runtime testing.",
      );
      setStopping(false);
    }
  }
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const latest = await getJob(jobId);
        if (cancelled) return;
        setJob(latest);
        if (latest.status === "PENDING" || latest.status === "RUNNING")
          timer = setTimeout(poll, 1500);
        else {
          const result = await getReport(jobId);
          if (!cancelled) {
            setReport(result);
            void refresh();
          }
        }
      } catch (e) {
        if (!cancelled)
          setError(
            e instanceof ApiError
              ? e.message
              : "The assessment could not be loaded.",
          );
      }
    }
    void poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [jobId, refresh]);
  if (error)
    return (
      <section className="panel">
        <EmptyState
          icon="warning"
          title="Assessment unavailable"
          description={error}
        >
          <Link className="button primary" to="/assessments">
            View assessments
          </Link>
        </EmptyState>
      </section>
    );
  if (!job) return <LoadingState />;
  if (report) return <ReportView report={report} />;
  const completed = job.stages.filter((s) => s.state === "SUCCESS").length;
  const current = job.stages.find((s) => s.state === "RUNNING");
  const row = jobs.find((j) => j.job_id === jobId);
  return (
    <>
      <PageHeading
        eyebrow="ASSESSMENT IN PROGRESS"
        title={
          isDemo ? "Previewing your assessment" : "Assessing your application"
        }
        description="Follow each stage as the assessment builds a clearer picture."
        action={
          <Link className="button secondary" to="/assessments">
            All assessments
          </Link>
        }
      />
      {isDemo && (
        <div className="demo-notice">
          <Icon name="info" size={18} />
          <p>
            <strong>Simulated workflow.</strong> These stages and findings are
            demonstration data. Your APK is not being analysed.
          </p>
        </div>
      )}
      <div className="progress-layout">
        <section className="panel progress-panel">
          <div className="progress-panel-heading">
            <span className="progress-app-icon">
              <Icon name="android" size={28} />
            </span>
            <div>
              <h2>{row ? jobName(row) : "Android application"}</h2>
              <p>{jobId}</p>
            </div>
            <JobBadge status={job.status} />
          </div>
          <div className="scan-progress-label">
            <strong>
              {current ? STAGE_LABELS[current.name] : "Preparing the report"}
            </strong>
            <span>{completed} of 7 stages complete</span>
          </div>
          <div
            className="scan-progress-track"
            role="progressbar"
            aria-label="Assessment stages completed"
            aria-valuemin={0}
            aria-valuemax={7}
            aria-valuenow={completed}
          >
            <span style={{ width: `${(completed / 7) * 100}%` }} />
          </div>
          <StageList stages={job.stages} />
          {job.runtime_progress && (
            <div className="runtime-readiness" role="status">
              <h3>{job.runtime_progress.message}</h3>
              <p>
                {job.runtime_progress.completed} / {job.runtime_progress.total}{" "}
                attempts
                {job.runtime_progress.session
                  ? ` · Batch ${job.runtime_progress.session}`
                  : ""}
                {job.runtime_progress.condition
                  ? ` · ${job.runtime_progress.condition}`
                  : ""}
              </p>
              <progress
                className="runtime-progress"
                max={job.runtime_progress.total || 1}
                value={job.runtime_progress.completed}
                aria-label="Runtime trials collected"
              />
            </div>
          )}
          {!isDemo &&
            session.role !== "guest" &&
            job.stages.some(
              (s) => s.name === "runtime_tests" && s.state === "RUNNING",
            ) && (
              <button
                className="button secondary"
                disabled={stopping}
                onClick={() => void stop()}
              >
                Stop runtime tests & keep report
              </button>
            )}
          {stopMessage && <p role="status">{stopMessage}</p>}
        </section>
        <aside>
          <section className="panel progress-info">
            <span className="progress-fingerprint">
              <Icon name="fingerprint" size={40} />
            </span>
            <h2>Clear at every stage.</h2>
            <p>
              The report records what ran, what was skipped and what the
              evidence can support.
            </p>
            <div>
              <Icon name="check" size={17} />
              <span>Findings linked to evidence</span>
            </div>
            <div>
              <Icon name="check" size={17} />
              <span>Recommended fixes and re-tests</span>
            </div>
            <div>
              <Icon name="check" size={17} />
              <span>Transparent coverage and limitations</span>
            </div>
          </section>
          <p className="progress-help">
            <Icon name="info" size={17} />
            You can return to this assessment from your workspace.
          </p>
        </aside>
      </div>
    </>
  );
}
