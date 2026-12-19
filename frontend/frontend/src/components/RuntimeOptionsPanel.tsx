import { useEffect, useState } from "react";
import type { RuntimeOptions, RuntimeReadiness } from "../api/types";
import { getRuntimeStatus } from "../api/runtime";
import { Icon } from "./Icon";

export function RuntimeOptionsPanel({
  value,
  onChange,
}: {
  value: RuntimeOptions;
  onChange: (value: RuntimeOptions) => void;
}) {
  const [status, setStatus] = useState<RuntimeReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    getRuntimeStatus()
      .then((s) => {
        if (active) setStatus(s);
      })
      .catch((e: Error) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);
  async function check() {
    setLoading(true);
    setError("");
    try {
      setStatus(await getRuntimeStatus());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Setup check failed.");
    } finally {
      setLoading(false);
    }
  }
  function update<K extends keyof RuntimeOptions>(
    key: K,
    next: RuntimeOptions[K],
  ) {
    onChange({ ...value, [key]: next });
  }
  const hasDecisionEndpoint = Boolean(value.decision_class && value.decision_method);
  return (
    <section
      className="runtime-options"
      aria-labelledby="runtime-options-title"
    >
      <div className="section-heading">
        <span className="step-token">
          <Icon name="activity" size={18} />
        </span>
        <div>
          <h2 id="runtime-options-title">Runtime & timing tests</h2>
          <p>Available to registered users and admins.</p>
        </div>
      </div>
      <label className="runtime-check">
        <input
          type="checkbox"
          checked={value.enabled}
          onChange={(e) => update("enabled", e.target.checked)}
        />{" "}
        Run fingerprint tests after static analysis
      </label>
      {value.enabled && (
        <>
          <div className="runtime-readiness" aria-live="polite">
            <div className="runtime-row">
              <strong>
                {loading
                  ? "Checking test emulator…"
                  : status?.ready
                    ? "Emulator connected"
                    : "Emulator setup needed"}
              </strong>
              <button
                className="button secondary small"
                type="button"
                disabled={loading}
                onClick={() => void check()}
              >
                <Icon name="refresh" size={15} /> Check again
              </button>
            </div>
            {error && <p role="alert">{error}</p>}
            {status?.checks.map((item) => (
              <p key={item.name}>
                <strong>
                  {item.ok === true ? "✓" : item.ok === false ? "!" : "○"}{" "}
                  {item.name}.
                </strong>{" "}
                {item.detail}
              </p>
            ))}
            <p className="hint">
              Setup instructions are in <code>docs/RUNTIME_SETUP.md</code> in
              your project folder. Static analysis still runs if the emulator is
              unavailable.
            </p>
          </div>
          <div className="runtime-fields">
            <label>
              Trials per condition / batch
              <select
                aria-label="Trials per condition / batch"
                value={value.trials_per_condition}
                onChange={(e) =>
                  onChange({
                    ...value,
                    trials_per_condition: Number(e.target.value),
                    warmup_trials: Number(e.target.value) === 10 ? 2 : 10,
                  })
                }
              >
                <option value={10}>10 · quick connection check</option>
                <option value={100}>100 · PRD minimum</option>
                <option value={150}>150 · extended run</option>
              </select>
            </label>
            <label>
              Batches
              <select
                aria-label="Batches"
                value={value.sessions}
                onChange={(e) => update("sessions", Number(e.target.value))}
              >
                <option value={2}>2 · repeated comparison</option>
                <option value={1}>1 · exploratory only</option>
              </select>
            </label>
          </div>
          <label className="runtime-check">
            <input
              type="checkbox"
              checked={value.include_error}
              onChange={(e) => update("include_error", e.target.checked)}
            />{" "}
            Include cancellation / error callbacks
          </label>
          <p className="hint">
            {value.warmup_trials} warm-ups per condition are excluded in each batch. A 100-trial,
            two-batch run collects 440 planned attempts, plus separate enrollment
            checks and recovery touches. Duration depends on your emulator.
            Start with 10 trials and one batch. A lockout or unverified recovery
            stops collection. Leave your dedicated emulator open.
          </p>
          <div className="runtime-readiness">
            <p aria-live="polite">
              <strong>{hasDecisionEndpoint ? "M2 endpoint configured." : "M2 endpoint not configured."}</strong>{" "}
              {hasDecisionEndpoint
                ? `${value.decision_class}.${value.decision_method}`
                : "This run will collect M1 and callback duration only. Configure the common decision endpoint to compare M2."}
            </p>
            <button
              className="button secondary small"
              type="button"
              onClick={() => onChange({
                ...value,
                include_error: false,
                prompt_activity: "",
                prompt_button: "",
                decision_class: "com.fyp2608.timing.MainActivity",
                decision_method: "finishAuthDecision",
              })}
            >
              Use supplied timing test app settings
            </button>
            <p className="hint">
              For the supplied control, delayed and smallDelay test apps. This
              sets their M2 endpoint and turns cancellation/error testing off.
              Other apps need their own endpoint.
            </p>
          </div>
          <details className="runtime-advanced">
            <summary>Prompt navigation & app decision event</summary>
            <p>
              Leave navigation fields empty if the fingerprint prompt opens on
              launch. The test app must be uninstalled on the dedicated emulator
              before this assessment; Touchstone removes its test installation
              afterwards.
            </p>
            <label>
              Prompt activity (optional)
              <input
                value={value.prompt_activity}
                maxLength={200}
                placeholder="com.example.app.BiometricActivity"
                onChange={(e) => update("prompt_activity", e.target.value)}
              />
            </label>
            <label>
              Prompt button label (optional)
              <input
                value={value.prompt_button}
                maxLength={100}
                placeholder="Use fingerprint"
                onChange={(e) => update("prompt_button", e.target.value)}
              />
            </label>
            <p>
              For M2, choose one app method that completes the decision in both
              success and failure paths. Ask the app developer for its class and
              method. Without this endpoint, M1 and callback duration are
              collected; the primary M2 comparison stays inconclusive.
            </p>
            <div className="runtime-fields">
              <label>
                Common decision class
                <input
                  value={value.decision_class}
                  maxLength={200}
                  placeholder="com.example.app.AuthController"
                  onChange={(e) => update("decision_class", e.target.value)}
                />
              </label>
              <label>
                Decision method
                <input
                  value={value.decision_method}
                  maxLength={100}
                  placeholder="finishAuthDecision"
                  onChange={(e) => update("decision_method", e.target.value)}
                />
              </label>
            </div>
            <p className="hint">
              Password-first apps need a dedicated biometric test activity
              reachable without account setup. This version replays an activity
              and one button; it does not automate app logins.
            </p>
          </details>
        </>
      )}
    </section>
  );
}
