import { useState } from "react";
import { milliseconds as ms } from "../../lib/runtimeFormat";
import {
  isTimingEvidence,
  type Environment,
  type Finding,
  type Stage,
  type TimingResult,
} from "../../api/types";
import { TimingEvidenceView } from "../FindingCard";
import { SeverityBadge, StatusBadge } from "../SeverityBadge";
import { STAGE_STATE_LABELS } from "../labels";

interface TimingTabProps {
  findings: Finding[];
  environment: Environment | null;
  timingStage: Stage | undefined;
  result?: TimingResult | null;
}

// Timing results (report section F): each timing test with its measured
// interval, numbers and the limitation statement.
// Compatibility renderer for existing reports and explicitly simulated demos.
// New real-service reports use the measured results below.
function LegacyTimingTab({
  findings,
  environment,
  timingStage,
}: TimingTabProps) {
  const timing = findings.filter(
    (f) => f.evidence && isTimingEvidence(f.evidence),
  );

  if (timing.length === 0 || !environment) {
    // Say why there are no timing results, rather than showing an empty tab.
    const why =
      timingStage && timingStage.state !== "SUCCESS"
        ? `Timing analysis: ${STAGE_STATE_LABELS[timingStage.state].toLowerCase()}. ${timingStage.reason ?? ""}`
        : "No timing test produced a result for this job.";
    return <p>{why}</p>;
  }

  return (
    <>
      <p className="finding-note">
        Measured on{" "}
        {environment.type === "emulator" ? "an emulator" : "a device"} (API{" "}
        {environment.api_level}, {environment.abi}). Emulator timing does not
        reproduce hardware sensor timing, and instrumentation (
        {environment.instrumentation}) can change timing. A difference is a
        reason to investigate, not proof of a vulnerability.
      </p>
      {timing.map((f) => (
        <article key={f.rule_id} className="finding-card">
          <header className="finding-header">
            {f.severity && <SeverityBadge severity={f.severity} />}
            <StatusBadge status={f.status} />
            <h3>
              {f.rule_id}: {f.title}
            </h3>
          </header>
          {f.evidence && isTimingEvidence(f.evidence) && (
            <TimingEvidenceView evidence={f.evidence} />
          )}
          <p className="hint">
            Confidence {f.confidence} · validation level {f.validation_level}
          </p>
        </article>
      ))}
    </>
  );
}

const stateLabel = (value: string) =>
  ({
    difference_observed: "Timing difference observed",
    no_difference_observed: "No difference observed",
    inconclusive: "Inconclusive",
    insufficient_data: "Insufficient data",
    difference: "Difference in this batch",
    inconsistent: "Tests disagree",
  })[value] ?? value;

export function TimingTab(props: TimingTabProps) {
  return props.result ? (
    <MeasuredTiming result={props.result} />
  ) : (
    <LegacyTimingTab {...props} />
  );
}
function MeasuredTiming({ result }: { result: TimingResult }) {
  const [metric, setMetric] = useState<"m1_ms" | "m2_ms" | "callback_ms">(
    "m2_ms",
  );
  const [batch, setBatch] = useState(1);
  const groups = result.summaries.filter((g) => g.session === batch);
  const values = groups.flatMap((g) => g[metric].values_ms);
  const low = values.length ? Math.min(...values) : 0;
  const high = values.length ? Math.max(...values) : 1;
  const span = high - low || 1;
  const bins = groups.map((g) => {
    const counts = Array<number>(16).fill(0);
    g[metric].values_ms.forEach((v) => {
      counts[Math.min(15, Math.floor(((v - low) / span) * 16))]++;
    });
    return { condition: g.condition, counts };
  });
  const maxCount = Math.max(1, ...bins.flatMap((g) => g.counts));
  return (
    <>
      <div className="runtime-row">
        <div>
          <h3>{stateLabel(result.state)}</h3>
          <p>
            Observations only · confidence {result.confidence} · detection floor
            not calibrated
          </p>
        </div>
        <span className="optional-pill">M2 primary</span>
      </div>
      {!result.decision_endpoint && (
        <p className="finding-note">
          <strong>M2 needs an app decision event.</strong> Configure a common
          decision class and method on New assessment, then run again. Callback
          duration below covers synchronous handler execution and cannot replace
          the app's decision-complete event.
        </p>
      )}
      <dl className="details">
        <dt>Primary</dt>
        <dd>{result.primary_interval}</dd>
        <dt>Context only</dt>
        <dd>{result.context_interval}</dd>
        <dt>Diagnostic only</dt>
        <dd>{result.callback_interval}</dd>
        <dt>Decision endpoint</dt>
        <dd>{result.decision_endpoint ?? "Not configured"}</dd>
        <dt>Minimum kept samples</dt>
        <dd>{result.minimum_samples} per condition per batch</dd>
        <dt>Detection floor</dt>
        <dd>
          {result.detection_floor_ms == null
            ? "Not established on this emulator"
            : `${ms(result.detection_floor_ms)} ms`}
        </dd>
      </dl>
      <div className="runtime-fields runtime-chart-controls">
        <label>
          Interval
          <select
            aria-label="Interval"
            value={metric}
            onChange={(e) => setMetric(e.target.value as typeof metric)}
          >
            <option value="m2_ms">M2 · common app decision event</option>
            <option value="m1_ms">M1 · OS / presentation context</option>
            <option value="callback_ms">Callback duration · diagnostic</option>
          </select>
        </label>
        <label>
          Batch
          <select
            aria-label="Batch"
            value={batch}
            onChange={(e) => setBatch(Number(e.target.value))}
          >
            {[...new Set(result.summaries.map((g) => g.session))].map((n) => (
              <option key={n} value={n}>
                Batch {n}
              </option>
            ))}
          </select>
        </label>
      </div>
      <h3>Measured distribution</h3>
      {values.length ? (
        <figure className="timing-chart">
          <svg
            viewBox="0 0 640 220"
            role="img"
            aria-label={`Histogram of ${metric} for batch ${batch}; sample counts by duration in milliseconds`}
          >
            <line
              x1="40"
              y1="180"
              x2="620"
              y2="180"
              stroke="currentColor"
              opacity=".25"
            />
            {bins.map((g, gi) =>
              g.counts.map((n, bi) => (
                <rect
                  key={`${g.condition}-${bi}`}
                  x={44 + bi * 35.5 + gi * 9}
                  y={180 - (n / maxCount) * 150}
                  width="8"
                  height={(n / maxCount) * 150}
                  fill={["#5279ef", "#de9c39", "#be6fd7"][gi]}
                >
                  <title>
                    {g.condition}: {n} samples, {ms(low + (bi * span) / 16)}–
                    {ms(low + ((bi + 1) * span) / 16)} ms
                  </title>
                </rect>
              )),
            )}
            <text x="40" y="205" fill="currentColor" fontSize="12">
              {ms(low)} ms
            </text>
            <text
              x="620"
              y="205"
              textAnchor="end"
              fill="currentColor"
              fontSize="12"
            >
              {ms(high)} ms
            </text>
          </svg>
          <figcaption>
            {bins.map((g, i) => (
              <span key={g.condition}>
                <i
                  style={{ background: ["#5279ef", "#de9c39", "#be6fd7"][i] }}
                />
                {g.condition}
              </span>
            ))}{" "}
            · Warm-ups and invalid trials excluded
          </figcaption>
        </figure>
      ) : (
        <p>
          No valid samples for this interval. Missing measurements are never
          shown as zero.
        </p>
      )}
      <div
        className="runtime-table-wrap"
        tabIndex={0}
        role="region"
        aria-label="Timing summaries; scroll horizontally for all columns"
      >
        <table className="runtime-table">
          <thead>
            <tr>
              <th>Condition</th>
              <th>Kept</th>
              <th>Discarded</th>
              <th>Mean (ms)</th>
              <th>Median (ms)</th>
              <th>SD (ms)</th>
              <th>Range (ms)</th>
              <th>IQR (ms)</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <tr key={g.condition}>
                <td>{g.condition}</td>
                <td>{g[metric].n}</td>
                <td>
                  <details>
                    <summary>
                      {Object.values(g[metric].discarded).reduce(
                        (a, b) => a + b,
                        0,
                      )}
                    </summary>
                    {Object.entries(g[metric].discarded).map(([reason, n]) => (
                      <p key={reason}>
                        {n}: {reason}
                      </p>
                    ))}
                  </details>
                </td>
                <td>{ms(g[metric].mean_ms)}</td>
                <td>{ms(g[metric].median_ms)}</td>
                <td>{ms(g[metric].sd_ms)}</td>
                <td>
                  {ms(g[metric].min_ms)}–{ms(g[metric].max_ms)}
                </td>
                <td>{ms(g[metric].iqr_ms)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>M2 comparisons</h3>
      <p>
        {result.decision_rule} Difference values are left condition minus right
        condition. P values below include Holm correction across the measured
        comparisons.
      </p>
      {result.comparisons.map((c) => (
        <article
          className="runtime-comparison"
          key={`${c.session}-${c.left}-${c.right}`}
        >
          <div className="runtime-row">
            <strong>
              Batch {c.session} · {c.left} vs {c.right}
            </strong>
            <span>{stateLabel(c.state)}</span>
          </div>
          {c.reason && <p>{c.reason}</p>}
          <dl className="details">
            <dt>Welch t</dt>
            <dd>{ms(c.t_statistic)}</dd>
            <dt>Welch p / Mann–Whitney p</dt>
            <dd>
              {c.welch_p_adjusted?.toExponential(3) ?? "—"} /{" "}
              {c.mann_whitney_p_adjusted?.toExponential(3) ?? "—"}
            </dd>
            <dt>Mean difference / 95% CI (ms)</dt>
            <dd>
              {ms(c.mean_difference_ms)} /{" "}
              {c.ci95_ms ? `${ms(c.ci95_ms[0])} to ${ms(c.ci95_ms[1])}` : "—"}
            </dd>
            <dt>Cohen's d / median difference (ms)</dt>
            <dd>
              {ms(c.cohens_d)} / {ms(c.median_difference_ms)}
            </dd>
          </dl>
        </article>
      ))}
      <h3>Interpretation limits</h3>
      <ul>
        {result.limitations.map((limit) => (
          <li key={limit}>{limit}</li>
        ))}
      </ul>
    </>
  );
}
