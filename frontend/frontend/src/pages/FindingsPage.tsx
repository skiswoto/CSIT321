import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useWorkspace } from "../context/useWorkspace";
import { FindingCard } from "../components/FindingCard";
import { SeverityBadge, StatusBadge } from "../components/SeverityBadge";
import { Icon } from "../components/Icon";
import { EmptyState, LoadingState, PageHeading } from "../components/Ui";
import {
  SEVERITY_ORDER,
  STATUS_LABELS,
  STATUS_ORDER,
} from "../components/labels";
import { appName } from "../lib/format";

export function FindingsPage() {
  const { reports, loading } = useWorkspace();
  const [params] = useSearchParams();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState(params.get("status") ?? "all");
  const [severity, setSeverity] = useState("all");
  const [selected, setSelected] = useState<string | null>(null);
  const entries = Object.values(reports).flatMap((report) =>
    report.findings.map((finding) => ({
      report,
      finding,
      id: `${report.job_id}-${finding.rule_id}`,
    })),
  );
  const shown = entries
    .filter(
      ({ finding: f }) =>
        `${f.rule_id} ${f.title}`.toLowerCase().includes(query.toLowerCase()) &&
        (status === "all" || f.status === status) &&
        (severity === "all" || f.severity === severity),
    )
    .sort(
      (a, b) =>
        STATUS_ORDER.indexOf(a.finding.status) -
        STATUS_ORDER.indexOf(b.finding.status),
    );
  const detail = shown.find((e) => e.id === selected);
  return (
    <>
      <PageHeading
        eyebrow="EVIDENCE YOU CAN REVIEW"
        title="Security findings"
        description="Review the evidence, understand the impact and find your next fix."
      />
      <div className="findings-info">
        <Icon name="info" size={18} />
        <p>
          A finding's severity and confidence tell different stories. Review
          both, together with its evidence and validation level.
        </p>
      </div>
      <section className="panel">
        <div className="collection-toolbar">
          <div className="table-search">
            <Icon name="search" size={18} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Search findings"
              placeholder="Search findings or rule IDs"
            />
          </div>
          <div className="toolbar-right">
            <label>
              <span className="sr-only">Finding severity</span>
              <select
                aria-label="Finding severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
              >
                <option value="all">All severities</option>
                {SEVERITY_ORDER.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span className="sr-only">Finding status</span>
              <select
                aria-label="Finding status"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
              >
                <option value="all">All statuses</option>
                {STATUS_ORDER.map((s) => (
                  <option key={s} value={s}>
                    {STATUS_LABELS[s]}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
        {loading ? (
          <LoadingState />
        ) : !shown.length ? (
          <EmptyState
            icon="shield"
            title="No matching findings"
            description="Change your filters to explore the available evidence."
          />
        ) : (
          <div className="table-scroll">
            <table className="data-table global-findings">
              <thead>
                <tr>
                  <th>FINDING</th>
                  <th>APPLICATION</th>
                  <th>SEVERITY</th>
                  <th>STATUS</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(({ report, finding: f, id }) => (
                  <tr key={id} className={id === selected ? "selected" : ""}>
                    <td>
                      <button
                        className="finding-title-button"
                        onClick={() => setSelected(selected === id ? null : id)}
                        aria-expanded={id === selected}
                      >
                        <span className="rule-label">{f.rule_id}</span>
                        <strong>{f.title}</strong>
                      </button>
                    </td>
                    <td>
                      <Link
                        className="table-app-link"
                        to={`/jobs/${report.job_id}?tab=findings`}
                      >
                        {appName(report.apk.package ?? "Unreadable APK")}
                      </Link>
                    </td>
                    <td>
                      {f.severity ? (
                        <SeverityBadge severity={f.severity} />
                      ) : (
                        <span className="muted">Not assigned</span>
                      )}
                    </td>
                    <td>
                      <StatusBadge status={f.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="table-footer">
          {shown.length} findings shown
          <span>Select a finding to inspect the evidence.</span>
        </div>
      </section>
      {detail && (
        <FindingCard
          finding={detail.finding}
          remediation={
            detail.finding.remediation_id
              ? detail.report.remediations[detail.finding.remediation_id]
              : undefined
          }
        />
      )}
    </>
  );
}
