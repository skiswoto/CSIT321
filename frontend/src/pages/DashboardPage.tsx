import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate } from "react-router";
import { isDemo, MAX_UPLOAD_MB } from "../api";
import { useWorkspace } from "../context/useWorkspace";
import { AssessmentTable } from "../components/AssessmentTable";
import { Icon, type IconName } from "../components/Icon";
import { EmptyState, LoadingState, PageHeading } from "../components/Ui";
import { recentJobs } from "../lib/format";
import { SEVERITY_ORDER } from "../components/labels";

export function DashboardPage() {
  const { jobs, reports, loading, error, refresh, selectApk } = useWorkspace();
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [fileError, setFileError] = useState("");
  const navigate = useNavigate();
  const allReports = Object.values(reports);
  const totalFindings = allReports.reduce(
    (n, r) => n + r.summary.by_status.DETECTED,
    0,
  );
  const confirm = allReports.reduce(
    (n, r) => n + r.summary.by_status.NEEDS_DYNAMIC_CONFIRMATION,
    0,
  );
  const severity = SEVERITY_ORDER.map((name) => ({
    name,
    count: allReports.reduce((n, r) => n + r.summary.by_severity[name], 0),
  }));
  const stats: {
    label: string;
    value: number;
    hint: string;
    icon: IconName;
    color: string;
    to: string;
  }[] = [
    {
      label: "Total assessments",
      value: jobs.length,
      hint: "Applications in your workspace",
      icon: "layers",
      color: "blue",
      to: "/assessments",
    },
    {
      label: "Completed assessments",
      value: jobs.filter((j) => j.status === "SUCCESS").length,
      hint: "All seven stages completed",
      icon: "shield",
      color: "green",
      to: "/assessments?status=SUCCESS",
    },
    {
      label: "Detected findings",
      value: totalFindings,
      hint: "Across available reports",
      icon: "warning",
      color: "amber",
      to: "/findings",
    },
    {
      label: "Needs confirmation",
      value: confirm,
      hint: "Findings awaiting runtime evidence",
      icon: "activity",
      color: "purple",
      to: "/findings?status=NEEDS_DYNAMIC_CONFIRMATION",
    },
  ];
  function choose(file?: File) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".apk")) {
      setFileError("Choose a single .apk file to continue.");
      return;
    }
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setFileError(`The APK exceeds the ${MAX_UPLOAD_MB} MB limit.`);
      return;
    }
    selectApk(file);
    navigate("/new");
  }
  function drop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    choose(e.dataTransfer.files[0]);
  }
  if (loading) return <LoadingState />;
  return (
    <>
      <PageHeading
        eyebrow="YOUR SECURITY WORKSPACE"
        title="Assessment overview"
        description="Understand your biometric security. Know what to fix next."
        action={
          <Link className="button primary" to="/new">
            <Icon name="plus" size={18} />
            New assessment
          </Link>
        }
      />
      {error && (
        <div className="inline-error" role="alert">
          {error}
          <button className="text-link" onClick={() => void refresh()}>
            Try again
          </button>
        </div>
      )}
      {isDemo && (
        <div className="demo-notice">
          <span className="demo-notice-icon">
            <Icon name="info" size={17} />
          </span>
          <p>
            <strong>Explore your workspace.</strong> This interactive prototype
            uses demonstration data. Uploaded files are not analysed.
          </p>
          <Link to="/guide">How it works</Link>
        </div>
      )}
      <div className="stats-grid">
        {stats.map((s) => (
          <Link className="stat-card" key={s.label} to={s.to}>
            <div className="stat-top">
              <span>{s.label}</span>
              <span className={`stat-icon ${s.color}`}>
                <Icon name={s.icon} size={19} />
              </span>
            </div>
            <strong className="stat-value">
              {s.value.toString().padStart(2, "0")}
            </strong>
            <small>{s.hint}</small>
          </Link>
        ))}
      </div>
      <div className="dashboard-middle">
        <section className="panel new-scan-panel">
          <div className="panel-heading">
            <div>
              <h2>Start a new assessment</h2>
              <p>A closer look at your Android application's authentication.</p>
            </div>
            <span className="panel-kicker">APK ANALYSIS</span>
          </div>
          <input
            ref={input}
            className="sr-only"
            type="file"
            accept=".apk"
            aria-label="Choose an APK"
            onChange={(e) => choose(e.target.files?.[0])}
          />
          <button
            className={`dashboard-dropzone ${dragging ? "dragging" : ""}`}
            onClick={() => input.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
          >
            <span className="upload-art">
              <Icon name="file" size={34} />
              <span>
                <Icon name="plus" size={13} />
              </span>
            </span>
            <strong>Drop your APK here</strong>
            <span>
              or <b>browse files</b> to get started
            </span>
            <small>Single universal APK · Up to {MAX_UPLOAD_MB} MB</small>
          </button>
          {fileError && (
            <p className="error" role="alert">
              {fileError}
            </p>
          )}
          <div className="upload-panel-foot">
            <Icon name="lock" size={15} />
            <span>
              Only assess applications you own or are authorised to test.
            </span>
          </div>
        </section>
        <section className="panel workflow-panel">
          <div className="panel-heading">
            <div>
              <h2>From app to insight</h2>
              <p>One assessment. Seven transparent stages.</p>
            </div>
            <span className="icon-surface">
              <Icon name="fingerprint" size={21} />
            </span>
          </div>
          <ol className="mini-workflow">
            {[
              ["Validate submission", "Check the APK and your authorisation"],
              [
                "Static inspection",
                "Inspect biometric APIs and configurations",
              ],
              ["Prepare the environment", "Set up a controlled test device"],
              ["Runtime authentication", "Observe the authentication flow"],
              ["Timing analysis", "Compare authentication measurements"],
              [
                "Findings & recommendations",
                "Connect evidence with suggested fixes",
              ],
              [
                "Your security report",
                "Review results, coverage and limitations",
              ],
            ].map(([title, text], i) => (
              <li key={title}>
                <span>{i + 1}</span>
                <div>
                  <strong>{title}</strong>
                  <small>{text}</small>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </div>
      <div className="dashboard-bottom">
        <section className="panel recent-panel">
          <div className="panel-heading">
            <div>
              <h2>Recent assessments</h2>
              <p>Your latest applications, all in one place.</p>
            </div>
            <Link className="text-link" to="/assessments">
              View all
            </Link>
          </div>
          {jobs.length ? (
            <AssessmentTable
              jobs={recentJobs(jobs, reports).slice(0, 4)}
              reports={reports}
            />
          ) : (
            <EmptyState
              title="Your first assessment starts here"
              description="Upload an APK to see it in this workspace."
            >
              <Link className="button primary" to="/new">
                New assessment
              </Link>
            </EmptyState>
          )}
        </section>
        <section className="panel severity-panel">
          <div className="panel-heading">
            <div>
              <h2>Finding severity</h2>
              <p>Detected findings across reports</p>
            </div>
            <Icon name="shield" size={19} />
          </div>
          <div className="severity-total">
            <strong>{totalFindings}</strong>
            <span>total findings</span>
          </div>
          <div
            className="severity-bar"
            role="img"
            aria-label={severity
              .map((s) => `${s.count} ${s.name.toLowerCase()}`)
              .join(", ")}
          >
            {severity
              .filter((s) => s.count > 0)
              .map((s) => (
                <span
                  key={s.name}
                  className={`segment-${s.name.toLowerCase()}`}
                  style={{ flex: s.count }}
                />
              ))}
          </div>
          <div className="severity-legend">
            {severity.map((s) => (
              <div key={s.name}>
                <span
                  className={`severity-swatch segment-${s.name.toLowerCase()}`}
                />
                <span>{s.name.charAt(0) + s.name.slice(1).toLowerCase()}</span>
                <strong>{s.count}</strong>
              </div>
            ))}
          </div>
          <p className="severity-note">
            Severity describes impact. Confidence describes the strength of the
            evidence.
          </p>
        </section>
      </div>
    </>
  );
}
