import { Link } from "react-router";
import { Icon, type IconName } from "../components/Icon";
import { PageHeading } from "../components/Ui";
import { isDemo } from "../api";

export function GuidePage() {
  const steps: { icon: IconName; title: string; text: string }[] = [
    {
      icon: "upload",
      title: "Submit your application",
      text: "Choose a single universal APK, optionally add a ZIP of its source, and confirm that you are authorised to assess it.",
    },
    {
      icon: "code",
      title: "Inspect the implementation",
      text: "Static checks inspect biometric API use, cryptographic binding, Keystore settings, authenticator choices and component exposure.",
    },
    {
      icon: "fingerprint",
      title: "Observe the authentication flow",
      text: "Where a supported test environment is available, runtime tests observe authentication and collect timing measurements.",
    },
    {
      icon: "file",
      title: "Understand the results",
      text: "Review each finding with its evidence, confidence, validation level and suggested fix. Check coverage before interpreting an absence of findings.",
    },
  ];
  return (
    <>
      <PageHeading
        eyebrow="A CLEARER PATH TO UNDERSTANDING"
        title="Workspace guide"
        description="How Touchstone turns authentication evidence into useful decisions."
      />
      {isDemo && (
        <div className="guide-demo-banner">
          <Icon name="info" size={23} />
          <div>
            <h2>You are exploring an interactive prototype</h2>
            <p>
              Every report uses demonstration data. Selecting an APK simulates
              the assessment workflow; it does not analyse the file. The
              prototype stores demo assessment metadata in this browser, never
              APK or source file contents.
            </p>
          </div>
        </div>
      )}
      <div className="guide-steps">
        {steps.map((s, i) => (
          <article className="panel guide-step" key={s.title}>
            <span className="guide-step-icon">
              <Icon name={s.icon} size={24} />
            </span>
            <span className="guide-step-count">STEP {i + 1}</span>
            <h2>{s.title}</h2>
            <p>{s.text}</p>
          </article>
        ))}
      </div>
      <div className="guide-columns">
        <section className="panel guide-panel">
          <h2>Reading a finding</h2>
          <dl className="guide-definitions">
            <dt>Severity</dt>
            <dd>
              The potential impact of the issue, from informational to critical.
            </dd>
            <dt>Confidence</dt>
            <dd>The strength of the evidence supporting the finding.</dd>
            <dt>Validation level</dt>
            <dd>
              Whether the concern is potential, needs validation, is confirmed
              or was not assessed.
            </dd>
            <dt>Recommended fix</dt>
            <dd>
              An explanation, a secure pattern, a reference and a way to
              re-test.
            </dd>
          </dl>
        </section>
        <section className="panel guide-panel">
          <h2>Coverage matters</h2>
          <p>
            <strong>Completed</strong> means all stages finished.{" "}
            <strong>Partial</strong> means the report has results, together with
            stages that were skipped or limited. <strong>Failed</strong> reports
            still explain what happened.
          </p>
          <p>
            A missing finding is meaningful only when the relevant check
            actually ran. Emulator timing is indicative and does not reproduce
            physical sensor timing.
          </p>
          <p>
            Touchstone supports focused research and assessment. A report is not
            a security certification.
          </p>
          <Link className="button secondary" to="/new">
            <Icon name="upload" size={17} />
            Start an assessment
          </Link>
        </section>
      </div>
    </>
  );
}
