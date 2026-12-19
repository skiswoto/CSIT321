import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { isDemo } from "../api";
import { useAuth } from "../context/useAuth";
import { Icon } from "../components/Icon";

export function AuthPage({ registration = false }: { registration?: boolean }) {
  const { session, login, register } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (registration && password !== confirm) {
      setError("The passwords do not match.");
      return;
    }
    if (busy || isDemo) return;
    setBusy(true);
    setError("");
    try {
      if (registration) await register(name, email, password);
      else await login(email, password);
      navigate("/", { replace: true });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }
  if (session.user)
    return (
      <section className="panel auth-already">
        <Icon name="shield" size={32} />
        <h1>You’re signed in</h1>
        <p>
          {session.user.name} · {session.user.email}
        </p>
        <Link className="button primary" to="/">
          Open your workspace
        </Link>
      </section>
    );
  return (
    <div className="account-layout">
      <section className="account-intro">
        <span className="eyebrow">YOUR SECURITY WORKSPACE</span>
        <h1>
          A closer look.
          <br />A clearer next step.
        </h1>
        <p>
          Assess your Android app’s biometric authentication, follow the
          evidence and keep track of what to improve.
        </p>
        <div className="account-plan">
          <Icon name="file" />
          <div>
            <h2>Try it as a guest</h2>
            <p>
              Static analysis, this browser’s history and reports kept for 24
              hours. No account needed.
            </p>
          </div>
        </div>
        <div className="account-plan">
          <Icon name="layers" />
          <div>
            <h2>Register your workspace</h2>
            <p>
              Your assessments across devices, source uploads and reports kept
              for {session.registered_retention_days} days by default.
            </p>
          </div>
        </div>
        <div className="account-plan">
          <Icon name="shield" />
          <div>
            <h2>Admin access</h2>
            <p>
              Team members sign in with an administrator account to manage
              users, all assessments and retention.
            </p>
          </div>
        </div>
        <p className="account-limit-note">
          Runtime and timing tests use a configured Android emulator. AI navigation and test-account automation are not available yet.
          Current reports explain which stages were skipped.
        </p>
      </section>
      <section className="panel account-card">
        <div className="account-card-icon">
          <Icon name="lock" size={25} />
        </div>
        <h2>{registration ? "Create your account" : "Welcome back"}</h2>
        <p>
          {registration
            ? "A personal workspace for your app assessments."
            : "Sign in to your registered or admin workspace."}
        </p>
        {isDemo && (
          <div className="account-notice" role="status">
            Account login requires the backend. Start it, then run{" "}
            <code>npm.cmd run dev:real</code>. You can explore this preview as a
            guest.
          </div>
        )}
        <form onSubmit={submit}>
          {registration && (
            <label className="account-field">
              Name
              <input
                name="name"
                autoComplete="name"
                maxLength={80}
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
          )}
          <label className="account-field">
            Email address
            <input
              name="email"
              type="email"
              autoComplete="username"
              maxLength={254}
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <div className="account-field">
            <label htmlFor="account-password">Password</label>
            <div className="password-field">
              <input
                id="account-password"
                aria-describedby={registration ? "password-help" : undefined}
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete={
                  registration ? "new-password" : "current-password"
                }
                minLength={registration ? 12 : undefined}
                maxLength={128}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-pressed={showPassword}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            {registration && (
              <small id="password-help">
                Use 12 to 128 characters. A long, unique passphrase works well.
              </small>
            )}
          </div>
          {registration && (
            <label className="account-field">
              Confirm password
              <input
                name="confirm"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
              />
            </label>
          )}
          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}
          <button
            className="button primary account-submit"
            type="submit"
            disabled={busy || isDemo}
          >
            {busy
              ? "Please wait…"
              : registration
                ? "Create account"
                : "Sign in"}
          </button>
        </form>
        <p className="account-switch">
          {registration ? "Already have an account? " : "New to Touchstone? "}
          <Link to={registration ? "/login" : "/register"}>
            {registration ? "Sign in" : "Create an account"}
          </Link>
        </p>
        <div className="account-divider">
          <span>or explore first</span>
        </div>
        <Link className="button secondary account-submit" to="/">
          Continue as guest
        </Link>
        <p className="account-footnote">
          Guest assessments stay separate from account assessments. Signing in
          never exposes another user’s workspace.
        </p>
      </section>
    </div>
  );
}
