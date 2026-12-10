import { useState } from "react";
import { useSearchParams } from "react-router";
import type { Report } from "../../api/types";
import { isDemo } from "../../api";
import { appName, elapsed, saveJson, shortDate } from "../../lib/format";
import { Icon, type IconName } from "../Icon";
import { JobBadge } from "../Ui";
import { DemoTag } from "../DemoBanner";
import { FindingCard } from "../FindingCard";
import { SummaryTab } from "./SummaryTab";
import { FindingsTab } from "./FindingsTab";
import { TimingTab } from "./TimingTab";
import { RuntimeTab } from "./RuntimeTab";
import { RunDetailsTab } from "./RunDetailsTab";

const tabs: { id: string; label: string; icon: IconName }[] = [
  { id: "summary", label: "Summary", icon: "grid" },
  { id: "findings", label: "Findings", icon: "shield" },
  { id: "runtime", label: "Runtime", icon: "fingerprint" },
  { id: "timing", label: "Timing", icon: "activity" },
  { id: "run-details", label: "Run details", icon: "layers" },
];

export function ReportView({ report }: { report: Report }) {
  const [params, setParams] = useSearchParams();
  const [copied, setCopied] = useState(false);
  const active = tabs.some((t) => t.id === params.get("tab"))
    ? params.get("tab")!
    : "summary";
  function selectTab(id: string) {
    const next = new URLSearchParams(params);
    next.set("tab", id);
    setParams(next, { replace: true });
  }
  async function copyId() {
    try {
      await navigator.clipboard.writeText(report.job_id);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  const high =
    report.summary.by_severity.CRITICAL + report.summary.by_severity.HIGH;
  const limited = report.stages.filter(
    (s) =>
      s.state === "SKIPPED" || s.state === "FAILED" || s.state === "PARTIAL",
  );
  return (
    <div className="report">
      <div className="report-heading">
        <div className="report-app-heading">
          <span className="app-tile large">
            <Icon name="android" size={32} />
          </span>
          <div>
            <p className="eyebrow">
              SECURITY ASSESSMENT REPORT <DemoTag />
            </p>
            <h1>{appName(report.apk.package ?? "Unreadable APK")}</h1>
            <p>
              {report.apk.package ?? "Package metadata unavailable"}
              <span>·</span>
              {shortDate(report.created_at)}
            </p>
          </div>
        </div>
        <div className="report-actions no-print">
          <button className="button secondary" onClick={() => saveJson(report)}>
            <Icon name="download" size={17} />
            Export JSON
          </button>
          <button className="button primary" onClick={() => window.print()}>
            <Icon name="file" size={17} />
            Save as PDF
          </button>
        </div>
      </div>
      <div className="report-meta">
        <JobBadge status={report.status} />
        <button
          className="copy-id"
          onClick={() => void copyId()}
          title="Copy assessment ID"
        >
          <span>{report.job_id}</span>
          <Icon name={copied ? "check" : "copy"} size={14} />
          {copied && <span>Copied</span>}
        </button>
        <span>
          <Icon name="clock" size={15} />
          {elapsed(report)} total
        </span>
        <span>
          <Icon name="layers" size={15} />
          {report.environment
            ? `Android API ${report.environment.api_level}`
            : "Static assessment"}
        </span>
      </div>
      {isDemo && (
        <div className="demo-notice">
          <Icon name="info" size={18} />
          <p>
            <strong>Demonstration report.</strong> This is example evidence for
            exploring the interface, not an assessment of your APK.
          </p>
        </div>
      )}
      {report.status !== "SUCCESS" && (
        <div
          className={`coverage-notice ${report.status === "FAILED" ? "failed" : ""}`}
          role="status"
        >
          <Icon name="warning" size={22} />
          <div>
            <strong>
              {report.status === "FAILED"
                ? "The assessment could not be completed."
                : "Completed with analysis limitations."}
            </strong>
            <p>
              {limited
                .map((s) => s.reason)
                .filter(
                  (reason, i, reasons) =>
                    reason && reasons.indexOf(reason) === i,
                )
                .join(" ") ||
                "Review the stage details before interpreting these results."}
            </p>
          </div>
        </div>
      )}
      <div className="report-stat-grid">
        <div className="report-stat">
          <span className="report-stat-icon red">
            <Icon name="warning" size={21} />
          </span>
          <div>
            <strong>{high}</strong>
            <span>High & critical</span>
          </div>
        </div>
        <div className="report-stat">
          <span className="report-stat-icon amber">
            <Icon name="shield" size={21} />
          </span>
          <div>
            <strong>{report.summary.by_severity.MEDIUM}</strong>
            <span>Medium severity</span>
          </div>
        </div>
        <div className="report-stat">
          <span className="report-stat-icon green">
            <Icon name="check" size={21} />
          </span>
          <div>
            <strong>{report.summary.by_status.NOT_DETECTED}</strong>
            <span>Checks not detected</span>
          </div>
        </div>
        <div className="report-stat">
          <span className="report-stat-icon purple">
            <Icon name="activity" size={21} />
          </span>
          <div>
            <strong>
              {report.summary.by_status.NEEDS_DYNAMIC_CONFIRMATION +
                report.summary.by_status.INCONCLUSIVE}
            </strong>
            <span>Need further evidence</span>
          </div>
        </div>
      </div>
      <section className="panel report-content">
        <div
          className="report-tabs no-print"
          role="tablist"
          aria-label="Report sections"
        >
          {tabs.map((tab, index) => (
            <button
              id={`tab-${tab.id}`}
              key={tab.id}
              role="tab"
              aria-selected={active === tab.id}
              aria-controls={`panel-${tab.id}`}
              tabIndex={active === tab.id ? 0 : -1}
              className={active === tab.id ? "active" : ""}
              onClick={() => selectTab(tab.id)}
              onKeyDown={(e) => {
                if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key))
                  return;
                e.preventDefault();
                const next =
                  e.key === "Home"
                    ? 0
                    : e.key === "End"
                      ? tabs.length - 1
                      : (index +
                          (e.key === "ArrowRight" ? 1 : -1) +
                          tabs.length) %
                        tabs.length;
                selectTab(tabs[next].id);
                document.getElementById(`tab-${tabs[next].id}`)?.focus();
              }}
            >
              <Icon name={tab.icon} size={18} />
              {tab.label}
              {tab.id === "findings" && <span>{report.findings.length}</span>}
            </button>
          ))}
        </div>
        <div
          className="report-tab-panel"
          role="tabpanel"
          id="panel-summary"
          aria-labelledby="tab-summary"
          hidden={active !== "summary"}
        >
          <h2 className="print-only">Assessment summary</h2>
          <SummaryTab report={report} />
        </div>
        <div
          className="report-tab-panel"
          role="tabpanel"
          id="panel-findings"
          aria-labelledby="tab-findings"
          hidden={active !== "findings"}
        >
          <h2 className="print-only">Security findings</h2>
          <div className="no-print">
            <FindingsTab
              findings={report.findings}
              remediations={report.remediations}
            />
          </div>
          <div className="print-only">
            {report.findings.map((finding) => (
              <FindingCard
                key={finding.rule_id}
                finding={finding}
                remediation={
                  finding.remediation_id
                    ? report.remediations[finding.remediation_id]
                    : undefined
                }
              />
            ))}
          </div>
        </div>
        <div
          className="report-tab-panel"
          role="tabpanel"
          id="panel-runtime"
          aria-labelledby="tab-runtime"
          hidden={active !== "runtime"}
        >
          <h2 className="print-only">Runtime tests</h2>
          <RuntimeTab report={report} />
        </div>
        <div
          className="report-tab-panel"
          role="tabpanel"
          id="panel-timing"
          aria-labelledby="tab-timing"
          hidden={active !== "timing"}
        >
          <h2 className="print-only">Timing analysis</h2>
          <TimingTab
            result={report.timing}
            findings={report.findings}
            environment={report.environment}
            timingStage={report.stages.find(
              (s) => s.name === "timing_analysis",
            )}
          />
        </div>
        <div
          className="report-tab-panel"
          role="tabpanel"
          id="panel-run-details"
          aria-labelledby="tab-run-details"
          hidden={active !== "run-details"}
        >
          <h2 className="print-only">Run details</h2>
          <RunDetailsTab report={report} />
        </div>
      </section>
    </div>
  );
}
