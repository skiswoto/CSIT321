import { useState } from "react";
import type { Report } from "../../api/types";
import { STAGE_STATE_LABELS } from "../labels";

import { milliseconds as ms } from "../../lib/runtimeFormat";

export function RuntimeTab({ report }: { report: Report }) {
  const [showAll, setShowAll] = useState(false);
  const result = report.runtime;
  if (!result) {
    const stage = report.stages.find((s) => s.name === "runtime_tests");
    return (
      <>
        <h3>Runtime tests</h3>
        <p>
          {stage ? STAGE_STATE_LABELS[stage.state] : "Not run"}.{" "}
          {stage?.reason ?? "No runtime measurements were collected."}
        </p>
      </>
    );
  }
  const valid = result.trials.filter((t) => !t.warmup && !t.discard_reason);
  const rows = showAll ? result.trials : result.trials.slice(-15);
  return (
    <>
      <div className="runtime-row">
        <div>
          <h3>
            {valid.length
              ? "Observed fingerprint behaviour"
              : "Fingerprint test attempts"}
          </h3>
          <p>
            {valid.length
              ? "Real app callbacks, recorded inside the target process."
              : "No valid non-warm-up callback measurements were collected. Review the trial errors and stage reason."}
          </p>
        </div>
        <span className="optional-pill">Emulator · fingerprint</span>
      </div>
      {!result.trials.length && (
        <p className="finding-note">
          {report.stages.find((s) => s.name === "runtime_tests")?.reason ??
            "Collection did not start."}
        </p>
      )}
      {result.stopped_reason && (
        <p className="finding-note">{result.stopped_reason}</p>
      )}
      {result.validation_checks?.map((check) => (
        <p className="finding-note" key={check.session}>
          Batch {check.session} enrolled-finger check: {check.discard_reason ?? "success observed"}.
          This separate check is excluded from timing summaries.
        </p>
      ))}
      <div className="runtime-stat-grid">
        {[
          "success",
          "failure",
          ...(result.options.include_error ? ["error"] : []),
        ].map((condition) => (
          <div key={condition}>
            <span>{condition} callbacks</span>
            <strong>
              {valid.filter((t) => t.outcome === condition).length}
            </strong>
            <small>Valid, excluding warm-ups</small>
          </div>
        ))}
      </div>
      <dl className="details">
        <dt>Trial design</dt>
        <dd>
          {result.options.trials_per_condition} trials +{" "}
          {result.options.warmup_trials} warm-ups per condition / batch;{" "}
          {result.options.sessions} batches
        </dd>
        <dt>Random order seed</dt>
        <dd>{result.seed}</dd>
        <dt>Prompt activity</dt>
        <dd>{result.route?.activity ?? "Not reached"}</dd>
        <dt>Prompt button</dt>
        <dd>{result.route?.button ?? "Automatic on launch"}</dd>
        <dt>Recovery after nonmatch</dt>
        <dd>{result.route?.failure_recovery ?? "Not performed"}</dd>
        <dt>Cleanup</dt>
        <dd>{result.cleanup ?? "No app installed"}</dd>
      </dl>
      <h3>Trial evidence</h3>
      <p>
        Missing events remain missing. Durations are milliseconds; full
        timestamps and all trial records are included in the JSON export.
      </p>
      <div
        className="runtime-table-wrap"
        tabIndex={0}
        role="region"
        aria-label="Trial evidence; scroll horizontally for all columns"
      >
        <table className="runtime-table">
          <thead>
            <tr>
              <th>Batch / trial</th>
              <th>Requested</th>
              <th>Observed</th>
              <th>M1 (ms)</th>
              <th>M2 (ms)</th>
              <th>Callback (ms)</th>
              <th>Use</th>
              <th>Recovery</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={`${t.session}-${t.index}`}>
                <td>
                  {t.session} / {t.index}
                </td>
                <td>{t.condition}</td>
                <td>{t.outcome ?? "No callback"}</td>
                <td>{ms(t.m1_ms)}</td>
                <td>{ms(t.m2_ms)}</td>
                <td>{ms(t.callback_ms)}</td>
                <td>
                  {t.warmup ? "Warm-up" : (t.discard_reason ?? "Recorded")}
                </td>
                <td>{t.recovery === "verified" ? "Success verified" : t.recovery === "unverified" ? "Unverified · stopped" : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.trials.length > 15 && (
        <button
          className="button secondary"
          onClick={() => setShowAll(!showAll)}
        >
          {showAll
            ? "Show last 15 trials"
            : `Show all ${result.trials.length} trials`}
        </button>
      )}
      <h3>Coverage & limits</h3>
      <ul>
        {result.limitations.map((limit) => (
          <li key={limit}>{limit}</li>
        ))}
      </ul>
    </>
  );
}
