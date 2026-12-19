import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError, createJob, isDemo, MAX_UPLOAD_MB } from "../api";
import { useWorkspace } from "../context/useWorkspace";
import { Icon } from "../components/Icon";
import { fileSize } from "../lib/format";
import { PageHeading } from "../components/Ui";
import { useAuth } from "../context/useAuth";
import { defaultRuntimeOptions } from "../api/runtime";
import { RuntimeOptionsPanel } from "../components/RuntimeOptionsPanel";

function FileField({
  kind,
  file,
  onSelect,
  error,
}: {
  kind: "apk" | "source";
  file: File | null;
  onSelect: (file: File | null) => void;
  error: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  return (
    <div
      className={`file-field ${kind === "source" ? "source-field" : ""} ${file ? "has-file" : ""} ${drag ? "dragging" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        onSelect(e.dataTransfer.files[0] ?? null);
      }}
    >
      <input
        ref={input}
        type="file"
        className="sr-only"
        accept={kind === "apk" ? ".apk" : ".zip"}
        aria-label={kind === "apk" ? "Choose APK file" : "Choose source ZIP"}
        onChange={(e) => onSelect(e.target.files?.[0] ?? null)}
      />
      <button
        className="file-field-button"
        type="button"
        onClick={() => input.current?.click()}
      >
        <span className="file-field-icon">
          <Icon
            name={file ? "android" : kind === "apk" ? "upload" : "code"}
            size={kind === "apk" ? 29 : 22}
          />
        </span>
        <strong>
          {file
            ? file.name
            : kind === "apk"
              ? "Drag and drop your APK here"
              : "Add your source code"}
        </strong>
        <span>
          {file
            ? `${fileSize(file.size)} · Click to replace`
            : kind === "apk"
              ? "or browse files on your computer"
              : "Optional ZIP archive attached to this assessment"}
        </span>
        {kind === "apk" && !file && (
          <small>.apk format · Up to {MAX_UPLOAD_MB} MB</small>
        )}
      </button>
      {file && (
        <button
          type="button"
          className="remove-file icon-button"
          aria-label={`Remove ${kind === "apk" ? "APK" : "source ZIP"}`}
          onClick={() => {
            onSelect(null);
            if (input.current) input.current.value = "";
          }}
        >
          <Icon name="close" size={17} />
        </button>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export function UploadPage() {
  const { session, refreshSession } = useAuth();
  const { selectedApk, selectApk, refresh } = useWorkspace();
  const [apk, setApk] = useState<File | null>(selectedApk);
  const [source, setSource] = useState<File | null>(null);
  const [apkError, setApkError] = useState("");
  const [sourceError, setSourceError] = useState("");
  const [authorised, setAuthorised] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [runtime, setRuntime] = useState(defaultRuntimeOptions);
  const navigate = useNavigate();
  function chooseApk(file: File | null) {
    setError("");
    if (file && !file.name.toLowerCase().endsWith(".apk")) {
      setApk(null);
      setApkError(
        "Choose a single universal .apk file. Bundles and split APK sets are not supported.",
      );
      return;
    }
    if (file && (file.size > MAX_UPLOAD_MB * 1024 * 1024 || file.size === 0)) {
      setApk(null);
      setApkError(
        file.size === 0
          ? "This APK is empty."
          : `The APK exceeds the ${MAX_UPLOAD_MB} MB limit.`,
      );
      return;
    }
    setApk(file);
    setApkError("");
  }
  function chooseSource(file: File | null) {
    setError("");
    if (file && !file.name.toLowerCase().endsWith(".zip")) {
      setSource(null);
      setSourceError("Source code must be a .zip archive.");
      return;
    }
    setSource(file);
    setSourceError("");
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!apk || !authorised || apkError || sourceError || submitting) return;
    if (
      session.permissions.analysis === "full" &&
      runtime.enabled &&
      Boolean(runtime.decision_class) !== Boolean(runtime.decision_method)
    ) {
      setError(
        "Enter both the common decision class and method, or leave both empty for descriptive timing only.",
      );
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const { job_id } = await createJob({
        apk,
        source: session.permissions.source_upload
          ? (source ?? undefined)
          : undefined,
        authorised,
        runtime_options:
          session.permissions.analysis === "full"
            ? runtime
            : { ...runtime, enabled: false },
      });
      selectApk(null);
      await refreshSession();
      void refresh();
      navigate(`/jobs/${encodeURIComponent(job_id)}`);
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : "The assessment could not be started. Please try again.",
      );
      setSubmitting(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="A CLOSER LOOK STARTS HERE"
        title="New assessment"
        description="Upload your Android application to understand its biometric authentication."
        action={
          <Link className="button secondary" to="/assessments">
            <Icon name="layers" size={17} />
            View assessments
          </Link>
        }
      />
      <div className="account-plan-banner">
        <strong>
          {session.role === "guest"
            ? "Free guest"
            : session.role === "admin"
              ? "Admin"
              : "Registered"}{" "}
          workspace
        </strong>
        <span>
          {session.usage.limit === null
            ? "Unlimited daily uploads"
            : `${session.usage.remaining} of ${session.usage.limit} uploads remaining today (UTC)`}
        </span>
        <span>
          Reports kept for{" "}
          {session.retention_days === 1
            ? "24 hours"
            : `${session.retention_days} days`}
        </span>
      </div>
      {!isDemo && (
        <p className="account-notice">
          {session.permissions.analysis === "static"
            ? "Your free plan runs static analysis only."
            : "Your account includes runtime and timing tests on a configured Android emulator."}{" "}
          AI navigation and test-account automation are not available in this
          version.
        </p>
      )}
      <div className="submission-layout">
        <form className="panel submission-form" onSubmit={submit}>
          <div className="section-heading">
            <span className="step-token">1</span>
            <div>
              <h2>Application files</h2>
              <p>
                Submit the APK you want to assess.
                {session.permissions.source_upload
                  ? " You may also add its source ZIP."
                  : " Sign in to add source code."}
              </p>
            </div>
            <span className="required-label">* Required</span>
          </div>
          <label className="input-label">
            Android application <span>*</span>
          </label>
          <FileField
            kind="apk"
            file={apk}
            onSelect={chooseApk}
            error={apkError}
          />
          {isDemo && (
            <div className="sample-input">
              <span>Just exploring the prototype?</span>
              <button
                type="button"
                className="text-link"
                onClick={() =>
                  chooseApk(
                    new File(
                      ["Touchstone demo workflow input"],
                      "sample-biometric.apk",
                      { type: "application/vnd.android.package-archive" },
                    ),
                  )
                }
              >
                Use demo input
              </button>
            </div>
          )}
          {session.permissions.source_upload ? (
            <>
              <div className="source-label">
                <label className="input-label">Source code</label>
                <span className="optional-pill">Optional</span>
              </div>
              <FileField
                kind="source"
                file={source}
                onSelect={chooseSource}
                error={sourceError}
              />
            </>
          ) : (
            <p className="account-upgrade">
              <Icon name="lock" size={17} />
              Source ZIP upload requires an account.{" "}
              <Link to="/login">Sign in</Link> or{" "}
              <Link to="/register">register</Link>.
            </p>
          )}
          {!isDemo && session.permissions.analysis === "full" && (
            <RuntimeOptionsPanel value={runtime} onChange={setRuntime} />
          )}
          <div className="section-heading authorisation-heading">
            <span className="step-token">2</span>
            <div>
              <h2>Authorisation</h2>
              <p>
                Confirm that you have permission to assess this application.
              </p>
            </div>
          </div>
          <label className={`consent-box ${authorised ? "checked" : ""}`}>
            <input
              type="checkbox"
              checked={authorised}
              onChange={(e) => setAuthorised(e.target.checked)}
            />
            <span>
              <strong>
                I own this application or am authorised to test it.
              </strong>
              <small>
                Assess only your own apps, licensed open-source apps or builds
                you have permission to test.
              </small>
            </span>
          </label>
          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}
          <div className="submission-actions">
            <p>
              <Icon name="lock" size={15} />
              {isDemo
                ? "Demo input stays in your browser. No analysis is performed."
                : "Your submission will be processed by the assessment service."}
            </p>
            <button
              className="button primary"
              type="submit"
              disabled={
                !apk ||
                !authorised ||
                !!apkError ||
                !!sourceError ||
                submitting ||
                (!isDemo && session.usage.remaining === 0)
              }
            >
              {submitting ? (
                <>
                  <span className="spinner small" />
                  Starting…
                </>
              ) : (
                <>
                  <Icon name="shield" size={18} />
                  {isDemo ? "Start demo assessment" : "Start assessment"}
                </>
              )}
            </button>
          </div>
        </form>
        <aside className="submission-aside">
          <section className="panel included-panel">
            <div className="included-heading">
              <span className="icon-surface">
                <Icon name="fingerprint" size={24} />
              </span>
              <h2>What your report includes</h2>
            </div>
            {[
              {
                icon: "code" as const,
                title: "Implementation checks",
                text: "Biometric APIs, cryptographic binding, Keystore configuration and component exposure.",
              },
              {
                icon: "activity" as const,
                title: "Runtime & timing evidence",
                text: "Authentication behaviour and timing comparisons where the environment supports them.",
              },
              {
                icon: "shield" as const,
                title: "Clear next steps",
                text: "Severity, confidence, supporting evidence and recommended fixes for each finding.",
              },
            ].map((s) => (
              <div className="included-item" key={s.title}>
                <Icon name={s.icon} size={20} />
                <div>
                  <strong>{s.title}</strong>
                  <p>{s.text}</p>
                </div>
              </div>
            ))}
          </section>
          <section className="submission-tip">
            <Icon name="info" size={21} />
            <div>
              <strong>A good starting point</strong>
              <p>
                Use an unminified debug APK for clearer code evidence. An APK is
                required; a source ZIP alone cannot be assessed.
              </p>
              <Link to="/guide">Read the workspace guide</Link>
            </div>
          </section>
          {isDemo && (
            <div className="example-report-link">
              <Icon name="file" size={21} />
              <span>
                See what the results look like
                <Link to="/jobs/job_0001">Open an example report</Link>
              </span>
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
